"""kb policy: rules a team keeps in the vault about which models may see its notes."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "bin"))
import kb_policy  # noqa: E402

POLICY = REPO_ROOT / "bin" / "kb_policy.py"


def run_policy(vault, *args, env=None):
    e = os.environ.copy()
    e["KB_VAULT"] = str(vault)
    for key in ("KB_PROCESS_AGENT", "KB_PROCESS_MODEL", "KB_ASK_AGENT", "KB_ASK_MODEL"):
        e.pop(key, None)
    e["XDG_CONFIG_HOME"] = str(Path(vault).parent / "config")
    e.update(env or {})
    return subprocess.run([sys.executable, str(POLICY), *args],
                          capture_output=True, text=True, env=e, cwd=str(vault))


@pytest.fixture
def vault(tmp_path):
    v = tmp_path / "Knowledge"
    (v / ".keybrain").mkdir(parents=True)
    return v


def write_policy(vault, text):
    (vault / ".keybrain" / "policy").write_text(text, encoding="utf-8")


def test_no_policy_allows_everything(vault):
    rules = kb_policy.load(vault)
    assert rules["exists"] is False
    assert kb_policy.check(vault, "claude", "")[0] is True
    assert kb_policy.check(vault, "opencode", "openai/gpt-5")[0] is True


def test_local_only_allows_ollama_and_refuses_cloud(vault):
    write_policy(vault, "# team rules\nlocal_only=true\n")
    assert kb_policy.check(vault, "opencode", "ollama/llama3.2")[0] is True
    ok, reason = kb_policy.check(vault, "opencode", "openai/gpt-5")
    assert ok is False and "local_only" in reason
    assert kb_policy.check(vault, "claude", "sonnet")[0] is False
    # No model: the agent's default model may not be local, so it is refused.
    assert kb_policy.check(vault, "opencode", "")[0] is False


def test_allowed_and_denied_models(vault):
    write_policy(vault, "allowed_models=ollama/*, anthropic/claude-sonnet-*\n"
                        "denied_models=ollama/big-*\n")
    assert kb_policy.check(vault, "opencode", "ollama/llama3.2")[0] is True
    assert kb_policy.check(vault, "claude", "claude-sonnet-4-5")[0] is True
    ok, reason = kb_policy.check(vault, "opencode", "ollama/big-model")
    assert ok is False and "denied_models" in reason
    ok, reason = kb_policy.check(vault, "opencode", "openai/gpt-5")
    assert ok is False and "allowed_models" in reason


def test_claude_model_id_has_anthropic_prefix(vault):
    assert kb_policy.model_id("claude", "opus") == "anthropic/opus"
    assert kb_policy.model_id("claude", "") == "anthropic/default"
    assert kb_policy.model_id("opencode", "") == "default"
    assert kb_policy.model_id("opencode", "ollama/x") == "ollama/x"


def test_review_rule(vault):
    write_policy(vault, "review=true\n")
    assert kb_policy.load(vault)["review"] is True


def test_unknown_keys_are_reported_not_fatal(vault):
    write_policy(vault, "local_only=yes\nfrobnicate=1\nnot a rule\n")
    rules = kb_policy.load(vault)
    assert rules["local_only"] is True
    assert any("frobnicate" in w for w in rules["warnings"])
    assert any("not a rule" in w for w in rules["warnings"])


def test_cli_check_exit_codes(vault):
    write_policy(vault, "local_only=true\n")
    ok = run_policy(vault, "check", "--agent", "opencode", "--model", "ollama/llama3.2")
    assert ok.returncode == 0, ok.stderr
    refused = run_policy(vault, "check", "--agent", "opencode", "--model", "openai/gpt-5")
    assert refused.returncode == 3
    assert "kb policy" in refused.stderr


def test_cli_check_uses_process_settings(vault):
    write_policy(vault, "local_only=true\n")
    r = run_policy(vault, "check", "--for", "process",
                   env={"KB_PROCESS_AGENT": "opencode", "KB_PROCESS_MODEL": "ollama/qwen3"})
    assert r.returncode == 0, r.stderr
    r = run_policy(vault, "check", "--for", "ask",
                   env={"KB_PROCESS_AGENT": "opencode", "KB_ASK_MODEL": "openai/gpt-5"})
    assert r.returncode == 3


def test_cli_show_json(vault):
    write_policy(vault, "local_only=true\nallowed_models=ollama/*\n")
    r = run_policy(vault, "--json")
    data = json.loads(r.stdout)
    assert data["exists"] is True
    assert data["local_only"] is True
    assert data["allowed_models"] == ["ollama/*"]


def test_cli_show_without_policy(vault):
    r = run_policy(vault)
    assert r.returncode == 0
    assert "no rules" in r.stdout.lower()


def test_cli_set_and_unset(vault):
    r = run_policy(vault, "set", "local_only=true")
    assert r.returncode == 0, r.stderr
    assert kb_policy.load(vault)["local_only"] is True
    r = run_policy(vault, "set", "allowed_models=ollama/*,lmstudio/*")
    assert kb_policy.load(vault)["allowed_models"] == ["ollama/*", "lmstudio/*"]
    r = run_policy(vault, "unset", "local_only")
    assert kb_policy.load(vault)["local_only"] is False
    assert "allowed_models=ollama/*,lmstudio/*" in (vault / ".keybrain" / "policy").read_text()


def test_cli_set_refuses_unknown_key(vault):
    r = run_policy(vault, "set", "frobnicate=1")
    assert r.returncode == 2
    assert not (vault / ".keybrain" / "policy").exists()


# ── kb ask and the inbox processor follow the rules ────────────────────────

import shutil  # noqa: E402

import test_kb_ask  # noqa: E402


def test_ask_refuses_a_model_the_rules_deny(tmp_path):
    vault, agents = test_kb_ask.setup(tmp_path)
    shutil.copy(REPO_ROOT / "bin" / "kb_policy.py", vault / "bin" / "kb_policy.py")
    (vault / ".keybrain").mkdir()
    write_policy(vault, "local_only=true\n")
    result = test_kb_ask.ask(tmp_path, vault, "cron", agents=agents,
                             KB_PROCESS_AGENT="opencode", KB_ASK_MODEL="openai/gpt-5")
    assert result.returncode == 1
    assert "local_only" in result.stdout
    assert "kb policy" in result.stdout
    assert "wiki/launchd.md" in result.stdout  # the notes are still shown
    assert not (tmp_path / "agent-args").exists()  # the agent never ran


def test_ask_uses_a_model_the_rules_allow(tmp_path):
    vault, agents = test_kb_ask.setup(tmp_path)
    shutil.copy(REPO_ROOT / "bin" / "kb_policy.py", vault / "bin" / "kb_policy.py")
    (vault / ".keybrain").mkdir()
    write_policy(vault, "local_only=true\n")
    result = test_kb_ask.ask(tmp_path, vault, "cron", agents=agents,
                             KB_PROCESS_AGENT="opencode", KB_ASK_MODEL="ollama/qwen3")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (tmp_path / "agent-args").exists()


def _process(tmp_path, vault, model):
    (vault / "bin").mkdir(exist_ok=True)
    for name in ("kb_policy.py", "kb_paths.py", "kb-lib.sh", "kb_review.py"):
        shutil.copy(REPO_ROOT / "bin" / name, vault / "bin" / name)
    (vault / "bin" / "kb-index.py").write_text("")
    venv_bin = tmp_path / "venv" / "bin"
    venv_bin.mkdir(parents=True)
    (venv_bin / "python3").symlink_to(sys.executable)
    fake_bin = tmp_path / "fakebin"
    fake_bin.mkdir()
    (fake_bin / "opencode").write_text(
        "#!/usr/bin/env bash\n"
        "[ \"$2\" = --help ] && exit 0\n"
        "touch \"$KB_VAULT/agent-ran\"\n"
        "rm -f \"$KB_VAULT/inbox/note.md\"\n")
    (fake_bin / "opencode").chmod(0o755)
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault), KB_VENV=str(tmp_path / "venv"), KB_PROCESS_AGENT="opencode",
               KB_PROCESS_MODEL=model, PATH=f"{fake_bin}:{env['PATH']}",
               XDG_CONFIG_HOME=str(tmp_path / "cfg"), KB_STATE_HOME=str(tmp_path / "state"))
    env.pop("KB_PROCESS_REVIEW", None)
    return subprocess.run(["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
                          capture_output=True, text=True, env=env, cwd=str(REPO_ROOT))


def _process_vault(tmp_path):
    v = tmp_path / "Knowledge"
    for d in ("inbox", "raw/articles", "wiki", ".keybrain"):
        (v / d).mkdir(parents=True)
    (v / "CLAUDE.md").write_text("# rules\n")
    (v / "inbox/note.md").write_text("an idea")
    return v


def _log(tmp_path, result):
    logs = list((tmp_path / "state").rglob("*.log"))
    return result.stdout + result.stderr + "".join(p.read_text() for p in logs)


def test_processor_stops_before_a_model_the_rules_deny(tmp_path):
    vault = _process_vault(tmp_path)
    write_policy(vault, "local_only=true\n")
    result = _process(tmp_path, vault, "openai/gpt-5")
    assert result.returncode != 0
    assert not (vault / "agent-ran").exists()
    assert (vault / "inbox/note.md").exists()
    assert "local_only" in _log(tmp_path, result)


def test_processor_runs_a_model_the_rules_allow(tmp_path):
    vault = _process_vault(tmp_path)
    write_policy(vault, "local_only=true\n")
    result = _process(tmp_path, vault, "ollama/qwen3")
    assert result.returncode == 0, _log(tmp_path, result)
    assert (vault / "agent-ran").exists()


def test_review_rule_turns_review_on_for_the_vault(vault):
    import kb_review
    write_policy(vault, "review=true\n")
    assert kb_review.enabled(vault) is True


def test_set_shares_the_rules_in_a_git_vault_that_ignored_them(vault):
    subprocess.run(["git", "init", "-q", str(vault)], check=True)
    (vault / ".gitignore").write_text(".keybrain/*\n!.keybrain/processor\n")
    r = run_policy(vault, "set", "local_only=true")
    assert r.returncode == 0, r.stderr
    assert "!.keybrain/policy" in (vault / ".gitignore").read_text()
    check = subprocess.run(["git", "-C", str(vault), "check-ignore", "-q", ".keybrain/policy"])
    assert check.returncode == 1  # not ignored any more
    r = run_policy(vault, "set", "review=true")
    assert (vault / ".gitignore").read_text().count("!.keybrain/policy") == 1


def test_scheduled_processor_files_nothing_on_a_read_only_computer(tmp_path):
    """cron runs process-inbox.sh directly, so it checks kb read-only itself."""
    vault = _process_vault(tmp_path)
    cfg = tmp_path / "cfg" / "keybrain"
    cfg.mkdir(parents=True)
    (cfg / "config").write_text("KB_READ_ONLY=true\n")
    result = _process(tmp_path, vault, "ollama/qwen3")
    assert result.returncode == 0, result.stderr
    assert "only reads the vault" in result.stderr
    assert not (vault / "agent-ran").exists()
    assert (vault / "inbox/note.md").exists()
