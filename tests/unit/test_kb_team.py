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


# ── one search index per vault ─────────────────────────────────────────────

def _vault_with_id(path, vid):
    (path / ".keybrain").mkdir(parents=True, exist_ok=True)
    (path / ".keybrain" / "id").write_text(vid + "\n")
    return path


def test_index_dir_is_the_vaults_own_when_none_is_set(tmp_path, monkeypatch):
    import kb_paths
    monkeypatch.delenv("KB_CHROMADB", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    assert kb_paths.chromadb_path(tmp_path / "v") == tmp_path / "v" / ".chromadb"


def test_a_shared_index_dir_serves_only_the_vault_that_built_it(tmp_path, monkeypatch):
    """KB_CHROMADB is one folder per computer; a second vault must not read the
    first vault's notes from it, or overwrite them when it indexes."""
    import kb_paths
    shared = tmp_path / "chromadb"
    monkeypatch.setenv("KB_CHROMADB", str(shared))
    monkeypatch.setenv("KB_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("KB_VAULT_POINTER", raising=False)
    home = _vault_with_id(tmp_path / "Knowledge", "homevault1")
    team = _vault_with_id(tmp_path / "team", "teamvault1")

    # Before anyone indexes, the usual vault uses the folder and claims it.
    assert kb_paths.chromadb_path(home) == shared
    kb_paths.claim_chromadb(home)
    assert (shared / "vault-id").read_text().strip() == "homevault1"
    assert kb_paths.chromadb_path(home) == shared

    # Another vault gets its own index in its state folder.
    other = kb_paths.chromadb_path(team)
    assert other != shared
    assert other == tmp_path / "state" / "vaults" / "teamvault1" / "chromadb"
    kb_paths.claim_chromadb(team)
    assert (shared / "vault-id").read_text().strip() == "homevault1"


def test_a_project_vault_never_takes_an_unclaimed_shared_index(tmp_path, monkeypatch):
    """An index from before 0.8 has no owner: it belongs to the usual vault,
    not to a vault chosen with kb use."""
    import kb_paths
    shared = tmp_path / "chromadb"
    shared.mkdir()
    monkeypatch.setenv("KB_CHROMADB", str(shared))
    monkeypatch.setenv("KB_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("KB_VAULT_POINTER", "1")
    team = _vault_with_id(tmp_path / "team", "teamvault1")
    assert kb_paths.chromadb_path(team) == tmp_path / "state" / "vaults" / "teamvault1" / "chromadb"
    kb_paths.claim_chromadb(team)
    assert not (shared / "vault-id").exists()


def test_kb_tells_scripts_when_the_vault_came_from_kb_use(tmp_path):
    home = tmp_path / "home"
    make_vault(home / "Knowledge")
    team = make_vault(tmp_path / "team")
    project = tmp_path / "p"
    project.mkdir()
    env = env_for(home, KB_CHROMADB=str(home / "chromadb"))
    assert kb(["use", str(team)], env, project).returncode == 0
    r = kb(["status", "--json"], env, project)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["vault"] == str(team.resolve())
    assert data["search_index"]["path"].startswith(str(home / "state" / "vaults"))
    r = kb(["status", "--json"], env, tmp_path)
    assert json.loads(r.stdout)["search_index"]["path"] == str(home / "chromadb")
