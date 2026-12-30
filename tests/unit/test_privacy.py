"""Private mode: telemetry is off by default, and kb status says where your
notes go when KeyBrain files the inbox or answers kb ask."""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "bin"))
import kb_paths  # noqa: E402


def run_py(code, **env):
    base = {k: v for k, v in os.environ.items()
            if k not in ("ORT_DISABLE_TELEMETRY", "ANONYMIZED_TELEMETRY")}
    base.update(env)
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          env=base, cwd=str(REPO_ROOT / "bin"))


def test_telemetry_is_off_before_chromadb_or_onnxruntime_load():
    out = run_py("import kb_paths, os; print(os.environ['ORT_DISABLE_TELEMETRY'], os.environ['ANONYMIZED_TELEMETRY'])")
    assert out.stdout.split() == ["1", "False"]
    out = run_py("import kb_embed, os; print(os.environ['ORT_DISABLE_TELEMETRY'])")
    assert out.stdout.strip() == "1"


def test_a_value_you_set_wins():
    out = run_py("import kb_paths, os; print(os.environ['ORT_DISABLE_TELEMETRY'])", ORT_DISABLE_TELEMETRY="0")
    assert out.stdout.strip() == "0"


def test_ollama_is_local_and_claude_is_not():
    off = {"ORT_DISABLE_TELEMETRY": "1", "ANONYMIZED_TELEMETRY": "False"}
    info = kb_paths.privacy({**off, "KB_PROCESS_AGENT": "opencode", "KB_PROCESS_MODEL": "ollama/qwen3:8b"})
    assert info["private"] is True and info["process"]["local"] is True and info["ask"]["local"] is True
    info = kb_paths.privacy({**off, "KB_PROCESS_AGENT": "claude"})
    assert info["private"] is False and info["process"]["provider"] == "anthropic"
    info = kb_paths.privacy({**off, "KB_PROCESS_MODEL": "openrouter/x"})
    assert info["process"] == {"agent": "opencode", "model": "openrouter/x", "local": False, "provider": "openrouter"}
    info = kb_paths.privacy(off)
    assert info["process"]["local"] is None and info["private"] is False
    # kb ask can use another model, and then it decides too.
    info = kb_paths.privacy({**off, "KB_PROCESS_MODEL": "ollama/a", "KB_ASK_MODEL": "anthropic/claude"})
    assert info["process"]["local"] is True and info["ask"]["local"] is False and not info["private"]
    # Telemetry turned back on by you: not private.
    info = kb_paths.privacy({"KB_PROCESS_MODEL": "ollama/a", "ORT_DISABLE_TELEMETRY": "0"})
    assert info["private"] is False and info["telemetry_off"] is False


def kb(tmp_path, *args, **extra):
    vault = tmp_path / "Knowledge"
    (vault / "inbox").mkdir(parents=True, exist_ok=True)
    (vault / "bin").mkdir(exist_ok=True)
    for name in ("kb_cli.py", "kb_paths.py", "kb-lib.sh"):
        (vault / "bin" / name).write_text((REPO_ROOT / "bin" / name).read_text())
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("KB_", "ORT_", "ANONYMIZED_")) and k not in ("LANG", "LC_ALL", "LC_MESSAGES")}
    env.update(HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path / ".config"),
               XDG_DATA_HOME=str(tmp_path / ".share"), KB_VAULT=str(vault), KB_VENV=str(tmp_path / "novenv"),
               KB_UPDATE_SKILLS="false", KB_MIGRATE="false", KB_BACKGROUND_PROCESS="false",
               KB_DEPS_SYNC="false", LANG="en_US.UTF-8")
    env.update(extra)
    return subprocess.run(["bash", str(REPO_ROOT / "bin" / "kb"), *args], capture_output=True, text=True, env=env)


def test_kb_status_says_where_notes_go(tmp_path):
    out = kb(tmp_path, "status", KB_PROCESS_AGENT="opencode", KB_PROCESS_MODEL="ollama/qwen3").stdout
    assert "Privacy: everything stays on this computer" in out
    assert "Filing the inbox: ollama/qwen3, on this computer" in out
    out = kb(tmp_path, "status", KB_PROCESS_AGENT="claude").stdout
    assert "sends the notes to anthropic" in out
    assert "kb init --model ollama/<model>" in out
    out = kb(tmp_path, "status", KB_PROCESS_AGENT="claude", LANG="es_CL.UTF-8").stdout
    assert "envía las notas a anthropic" in out


def test_kb_turns_telemetry_off_for_the_commands_it_runs(tmp_path):
    out = kb(tmp_path, "status")
    assert "Search: on this computer" in out.stdout
    assert "telemetry is on" not in out.stdout
    out = kb(tmp_path, "status", ORT_DISABLE_TELEMETRY="0")
    assert "telemetry is on" in out.stdout and "Fix: unset ORT_DISABLE_TELEMETRY" in out.stdout


def test_status_json_has_privacy(tmp_path):
    out = kb(tmp_path, "status", "--json", KB_PROCESS_MODEL="ollama/qwen3")
    data = json.loads(out.stdout)
    assert data["privacy"]["private"] is True
    assert data["privacy"]["search"] == "local"


def test_ask_settings_saved_in_config_count(tmp_path, monkeypatch):
    """kb ask reads the config file, so status must too (Codex review on PR 28)."""
    off = {"ORT_DISABLE_TELEMETRY": "1", "ANONYMIZED_TELEMETRY": "False"}
    saved = {"KB_ASK_MODEL": "anthropic/claude-sonnet-4"}
    info = kb_paths.privacy({**off, "KB_PROCESS_MODEL": "ollama/qwen3"}, config=saved.get)
    assert info["process"]["local"] is True
    assert info["ask"]["provider"] == "anthropic"
    assert info["private"] is False
    # the environment still wins over the file, as in kb ask
    info = kb_paths.privacy({**off, "KB_PROCESS_MODEL": "ollama/qwen3", "KB_ASK_MODEL": "ollama/qwen3"},
                            config=saved.get)
    assert info["private"] is True


def test_status_reads_the_config_file(tmp_path, monkeypatch):
    cfg = tmp_path / "cfg"
    (cfg / "keybrain").mkdir(parents=True)
    (cfg / "keybrain" / "config").write_text("KB_ASK_AGENT=claude\n", encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg))
    monkeypatch.setenv("KB_PROCESS_MODEL", "ollama/qwen3")
    for key in ("KB_ASK_AGENT", "KB_ASK_MODEL", "KB_PROCESS_AGENT", "KB_CONFIG"):
        monkeypatch.delenv(key, raising=False)
    info = kb_paths.privacy()
    assert info["ask"]["agent"] == "claude"
    assert info["ask"]["provider"] == "anthropic"
    assert info["private"] is False
