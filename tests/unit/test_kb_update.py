import os
import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).parent.parent.parent


def run_kb_update(vault_path, user_input, extra_env=None):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault_path)
    env["KB_UPDATE_LATEST"] = "v9.9.9"
    if extra_env:
        env.update(extra_env)

    return subprocess.run(
        ["bash", str(REPO_ROOT / "bin/kb-update")],
        input=user_input,
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=env,
    )


def init_git_repo(path):
    subprocess.run(["git", "init"], cwd=path, capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=path, capture_output=True, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=path, capture_output=True, check=True)


def make_vault(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "VERSION").write_text("0.0.1")
    (vault / "inbox").mkdir()
    (vault / "inbox" / ".gitkeep").write_text("")
    return vault


def test_kb_update_warns_and_aborts_when_inbox_and_git_dirty(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "inbox" / "pending.md").write_text("unprocessed")
    (vault / "README.md").write_text("original")
    init_git_repo(vault)
    subprocess.run(["git", "add", "README.md", "VERSION", "inbox/.gitkeep"], cwd=vault, capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=vault, capture_output=True, check=True)
    (vault / "README.md").write_text("dirty")

    result = run_kb_update(vault, "2\n")

    assert result.returncode == 0
    assert "Data safety check" in result.stdout
    assert "inbox/ has 1 pending file(s)" in result.stdout
    assert "git has" in result.stdout
    assert "Abort update (recommended)" in result.stdout
    assert "Update cancelled." in result.stdout
    assert (vault / "README.md").read_text() == "dirty"
    assert (vault / "inbox" / "pending.md").exists()


def test_kb_update_ignores_inbox_archive_during_safety_check(tmp_path):
    vault = make_vault(tmp_path)
    archive_dir = vault / "inbox" / ".archive" / "20260617-120000"
    archive_dir.mkdir(parents=True)
    (archive_dir / "old.md").write_text("archived")

    result = run_kb_update(vault, "cancel\n")

    assert result.returncode == 0
    assert "Data safety check" not in result.stdout
    assert "Update cancelled." in result.stdout


def test_kb_update_can_create_safety_backup_before_cancel(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "inbox" / "pending.md").write_text("unprocessed")
    (vault / "bin").mkdir()
    (vault / "bin" / "kb").write_text("# local script")
    backup_root = tmp_path / "backups"

    result = run_kb_update(
        vault,
        "1\nbackup\ncancel\n",
        {"KB_UPDATE_BACKUP_ROOT": str(backup_root)},
    )

    assert result.returncode == 0
    backups = list(backup_root.glob("Knowledge.backup.*"))
    assert len(backups) == 1
    assert (backups[0] / "inbox" / "pending.md").read_text() == "unprocessed"
    assert (backups[0] / "framework" / "bin" / "kb").read_text() == "# local script"
    assert "Safety backup created" in result.stdout
    assert "Update cancelled." in result.stdout
