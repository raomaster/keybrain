"""Vault selection and clear errors when the vault or the agent is wrong (issue #12)."""
import os
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent


def clean_env(home):
    env = os.environ.copy()
    for name in ("KB_VAULT", "XDG_CONFIG_HOME", "KB_PROCESS_AGENT", "OPENCODE_BIN", "CLAUDE_BIN"):
        env.pop(name, None)
    env["HOME"] = str(home)
    return env


def make_vault(path):
    (path / "inbox").mkdir(parents=True)
    (path / "bin").mkdir()
    (path / "logs").mkdir()
    (path / "CLAUDE.md").write_text("# vault\n")
    shutil.copy(REPO_ROOT / "bin/process-inbox.sh", path / "bin/process-inbox.sh")
    return path


def lone_kb(tmp_path):
    """A copy of kb outside any vault, so the script-location fallback finds nothing."""
    d = tmp_path / "tools"
    d.mkdir()
    shutil.copy(REPO_ROOT / "bin/kb", d / "kb")
    return d / "kb"


def run(cmd, env, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd)


def test_kb_without_vault_stops_with_clear_error(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    r = run(["bash", str(lone_kb(tmp_path)), "add-text-note"], clean_env(home))
    assert r.returncode == 1
    assert "no KeyBrain vault found" in r.stderr
    assert "KB_VAULT" in r.stderr
    assert not (home / "Knowledge").exists()


def test_kb_uses_home_knowledge_when_it_is_a_vault(tmp_path):
    home = tmp_path / "home"
    vault = make_vault(home / "Knowledge")
    r = run(["bash", str(lone_kb(tmp_path)), "una idea"], clean_env(home))
    assert r.returncode == 0, r.stderr
    assert len([f for f in (vault / "inbox").iterdir() if f.name != ".gitkeep"]) == 1


def test_kb_uses_config_file(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    vault = make_vault(tmp_path / "MiVault")
    cfg = home / ".config" / "keybrain"
    cfg.mkdir(parents=True)
    (cfg / "vault").write_text(f"{vault}\n")
    r = run(["bash", str(lone_kb(tmp_path)), "status"], clean_env(home))
    assert r.returncode == 0, r.stderr
    assert f"Vault: {vault}" in r.stdout


def test_kb_falls_back_to_its_own_vault(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    vault = make_vault(tmp_path / "Otro")
    shutil.copy(REPO_ROOT / "bin/kb", vault / "bin/kb")
    r = run(["bash", str(vault / "bin/kb"), "status"], clean_env(home))
    assert r.returncode == 0, r.stderr
    assert f"Vault: {vault}" in r.stdout


def test_kb_vault_env_still_wins(tmp_path):
    home = tmp_path / "home"
    make_vault(home / "Knowledge")
    other = tmp_path / "custom"
    (other / "inbox").mkdir(parents=True)
    env = clean_env(home)
    env["KB_VAULT"] = str(other)
    r = run(["bash", str(lone_kb(tmp_path)), "nota"], env)
    assert r.returncode == 0, r.stderr
    assert len(list((other / "inbox").iterdir())) == 1


def test_kb_doctor_works_without_a_vault(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    r = run(["bash", str(lone_kb(tmp_path)), "doctor"], clean_env(home))
    assert r.returncode == 1
    assert "KeyBrain quick check" in r.stdout
    assert "KB_VAULT: not set" in r.stdout
    assert "missing CLAUDE.md" in r.stdout


def test_kb_process_explains_missing_script(tmp_path):
    vault = tmp_path / "v"
    (vault / "inbox").mkdir(parents=True)
    env = clean_env(tmp_path)
    env["KB_VAULT"] = str(vault)
    r = run(["bash", str(lone_kb(tmp_path)), "process"], env)
    assert r.returncode == 1
    assert "has no bin/process-inbox.sh" in r.stderr


def test_process_inbox_rejects_folder_without_inbox(tmp_path):
    wrong = tmp_path / "wrong"
    wrong.mkdir()
    env = clean_env(tmp_path)
    env["KB_VAULT"] = str(wrong)
    r = run(["bash", str(REPO_ROOT / "bin/process-inbox.sh")], env)
    assert r.returncode == 1
    assert "doesn't look like a KeyBrain vault" in r.stderr
    assert not (wrong / "logs").exists()


def test_process_inbox_without_any_vault(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    tools = tmp_path / "tools"
    tools.mkdir()
    shutil.copy(REPO_ROOT / "bin/process-inbox.sh", tools / "process-inbox.sh")
    r = run(["bash", str(tools / "process-inbox.sh")], clean_env(home))
    assert r.returncode == 1
    assert "no KeyBrain vault found" in r.stderr


def test_process_inbox_explains_missing_agent(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    (vault / "inbox" / "note.md").write_text("hola")
    env = clean_env(tmp_path)
    env["KB_VAULT"] = str(vault)
    env["OPENCODE_BIN"] = str(tmp_path / "nope" / "opencode")
    r = run(["bash", str(vault / "bin/process-inbox.sh")], env)
    assert r.returncode == 127
    out = r.stdout + r.stderr
    assert "opencode not found" in out
    assert "KB_PROCESS_AGENT=claude" in out
    assert (vault / "inbox" / "note.md").exists()
