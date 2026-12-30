"""Team mode: a vault per project (kb use), read-only computers and kb policy."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "bin"))


def make_vault(path):
    (path / "inbox").mkdir(parents=True)
    (path / "bin").mkdir()
    (path / "CLAUDE.md").write_text("# vault\n")
    for name in ("process-inbox.sh", "kb-lib.sh", "kb_cli.py", "kb_paths.py",
                 "kb_policy.py", "kb_review.py", "kb_core.py"):
        shutil.copy(REPO_ROOT / "bin" / name, path / "bin" / name)
    return path


def env_for(home, **extra):
    env = os.environ.copy()
    for name in ("KB_VAULT", "XDG_CONFIG_HOME", "KB_READ_ONLY", "KB_PROCESS_AGENT",
                 "KB_STATE_HOME", "KB_VENV", "KB_PROCESS_REVIEW"):
        env.pop(name, None)
    env.update(HOME=str(home), LANG="en_US.UTF-8", KB_VENV=str(home / "no-venv"),
               KB_STATE_HOME=str(home / "state"))
    env.update(extra)
    return env


def kb(args, env, cwd):
    return subprocess.run(["bash", str(REPO_ROOT / "bin/kb"), *args], capture_output=True,
                          text=True, env=env, cwd=str(cwd), stdin=subprocess.DEVNULL)


def inbox_files(vault):
    return [f for f in (vault / "inbox").iterdir() if f.name != ".gitkeep"]


# ── kb use: a vault per project ────────────────────────────────────────────

def test_kb_use_points_a_folder_at_a_vault(tmp_path):
    home = tmp_path / "home"
    default = make_vault(home / "Knowledge")
    project_vault = make_vault(tmp_path / "team-vault")
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    env = env_for(home, KB_VAULT=str(default))

    r = kb(["use", str(project_vault)], env, project)
    assert r.returncode == 0, r.stderr
    assert (project / ".keybrain-vault").read_text().strip() == str(project_vault.resolve())

    # From a folder below, the project's vault wins over KB_VAULT from the profile.
    r = kb(["an idea for the project"], env, project / "src")
    assert r.returncode == 0, r.stderr
    assert len(inbox_files(project_vault)) == 1
    assert inbox_files(default) == []

    # Outside the project, the usual vault.
    r = kb(["a personal idea"], env, tmp_path)
    assert len(inbox_files(default)) == 1

    r = kb(["use"], env, project / "src")
    assert str(project_vault.resolve()) in r.stdout
    assert ".keybrain-vault" in r.stdout


def test_kb_use_keeps_a_relative_path_so_a_repo_can_share_it(tmp_path):
    home = tmp_path / "home"
    project = tmp_path / "project"
    vault = make_vault(project / "docs" / "knowledge")
    env = env_for(home)
    r = kb(["use", "docs/knowledge"], env, project)
    assert r.returncode == 0, r.stderr
    assert (project / ".keybrain-vault").read_text().strip() == "docs/knowledge"
    assert kb(["note"], env, project).returncode == 0
    assert len(inbox_files(vault)) == 1


def test_a_pointer_to_a_vault_not_chosen_here_is_ignored(tmp_path):
    """A .keybrain-vault that came with a cloned repo can't redirect kb."""
    home = tmp_path / "home"
    default = make_vault(home / "Knowledge")
    project = tmp_path / "cloned"
    planted = make_vault(project / "evil")
    (project / ".keybrain-vault").write_text("evil\n")
    env = env_for(home)
    r = kb(["an idea"], env, project)
    assert r.returncode == 0, r.stderr
    assert "ignored" in r.stderr and "kb use" in r.stderr
    assert inbox_files(planted) == []
    assert len(inbox_files(default)) == 1


def test_kb_use_clear_and_bad_path(tmp_path):
    home = tmp_path / "home"
    vault = make_vault(tmp_path / "v")
    project = tmp_path / "p"
    project.mkdir()
    env = env_for(home)
    assert kb(["use", str(vault)], env, project).returncode == 0
    r = kb(["use", "--clear"], env, project)
    assert r.returncode == 0
    assert not (project / ".keybrain-vault").exists()
    (project / "not-a-vault").mkdir()
    r = kb(["use", "not-a-vault"], env, project)
    assert r.returncode == 1
    assert "not a KeyBrain vault" in r.stderr
    assert not (project / ".keybrain-vault").exists()


def test_kb_use_with_other_words_is_a_note(tmp_path):
    home = tmp_path / "home"
    vault = make_vault(home / "Knowledge")
    r = kb(["use", "more", "water"], env_for(home), tmp_path)
    assert r.returncode == 0, r.stderr
    assert (inbox_files(vault)[0]).read_text().strip() == "use more water"


# ── read-only computers ────────────────────────────────────────────────────

def test_read_only_stops_saving_adding_and_processing(tmp_path):
    home = tmp_path / "home"
    vault = make_vault(home / "Knowledge")
    env = env_for(home, KB_READ_ONLY="true")
    r = kb(["an idea"], env, tmp_path)
    assert r.returncode == 1
    assert "only reads the vault" in r.stderr and "kb read-only off" in r.stderr
    f = tmp_path / "file.md"
    f.write_text("x")
    assert kb(["add", str(f)], env, tmp_path).returncode == 1
    assert kb(["process"], env, tmp_path).returncode == 1
    assert inbox_files(vault) == []


def test_read_only_on_and_off_are_saved_for_this_computer(tmp_path):
    home = tmp_path / "home"
    vault = make_vault(home / "Knowledge")
    env = env_for(home)
    r = kb(["read-only", "on"], env, tmp_path)
    assert r.returncode == 0, r.stderr
    assert "KB_READ_ONLY=true" in (home / ".config/keybrain/config").read_text()
    assert kb(["an idea"], env, tmp_path).returncode == 1
    status = kb(["status"], env, tmp_path)
    assert "Read only" in status.stdout
    assert "on" in kb(["read-only"], env, tmp_path).stdout
    assert kb(["read-only", "off"], env, tmp_path).returncode == 0
    assert kb(["an idea"], env, tmp_path).returncode == 0
    assert len(inbox_files(vault)) == 1


def test_read_only_computer_has_no_mcp_save(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("KB_MCP_READ_ONLY", raising=False)
    monkeypatch.setenv("KB_READ_ONLY", "1")
    import kb_mcp
    assert kb_mcp.read_only_requested(False) is True
    import kb_core
    monkeypatch.setenv("KB_VAULT", str(make_vault(tmp_path / "v")))
    try:
        kb_core.save("an idea")
    except kb_core.CoreError as exc:
        assert "only reads the vault" in str(exc)
    else:
        raise AssertionError("save should refuse on a read-only computer")
    monkeypatch.setenv("KB_READ_ONLY", "false")
    assert kb_mcp.read_only_requested(False) is False


def test_status_json_shows_read_only_and_rules(tmp_path):
    home = tmp_path / "home"
    vault = make_vault(home / "Knowledge")
    (vault / ".keybrain").mkdir()
    (vault / ".keybrain/policy").write_text("local_only=true\n")
    env = env_for(home, KB_READ_ONLY="yes")
    env.pop("KB_VENV")
    r = subprocess.run([sys.executable, str(vault / "bin/kb_cli.py"), "status", "--json"],
                       capture_output=True, text=True, env=dict(env, KB_VAULT=str(vault)))
    data = json.loads(r.stdout)
    assert data["read_only"] is True
    assert data["policy"]["local_only"] is True
    status = kb(["status"], env_for(home), tmp_path)
    assert "Team rules" in status.stdout


def test_kb_policy_command(tmp_path):
    home = tmp_path / "home"
    vault = make_vault(home / "Knowledge")
    env = env_for(home)
    r = kb(["policy", "set", "local_only=true"], env, tmp_path)
    assert r.returncode == 0, r.stderr
    assert (vault / ".keybrain/policy").read_text().strip().endswith("local_only=true")
    r = kb(["policy"], env, tmp_path)
    assert "local_only:     yes" in r.stdout
    r = kb(["policy", "for", "the", "office"], env, tmp_path)
    assert r.returncode == 0
    assert any("policy for the office" in f.read_text() for f in inbox_files(vault))
