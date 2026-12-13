import pytest
import subprocess
import os
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent

def run_kb(args, vault_path):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault_path)
    result = subprocess.run(
        ["bash", str(REPO_ROOT / "bin/kb")] + args,
        capture_output=True, text=True, cwd=str(REPO_ROOT),
        env=env
    )
    return result

def test_kb_text_saves_to_inbox(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    result = run_kb(["test content here"], vault)
    assert result.returncode == 0
    md_files = list((vault / "inbox").glob("*.md"))
    assert len(md_files) == 1
    assert "test content here" in md_files[0].read_text()

def test_kb_add_copies_file(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    source = tmp_path / "article.md"
    source.write_text("# Test Article")
    result = run_kb(["add", str(source)], vault)
    assert result.returncode == 0
    assert (vault / "inbox" / "article.md").exists()

def test_kb_add_missing_file_fails(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    result = run_kb(["add", "/nonexistent/file.md"], vault)
    assert result.returncode != 0

def test_kb_status_shows_count(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "inbox" / "test.md").write_text("content")
    result = run_kb(["status"], vault)
    assert result.returncode == 0
    assert "1" in result.stdout

@pytest.mark.parametrize("vault_name", ["Knowledge", "Knowledge [personal]"])
def test_kb_status_ignores_inbox_archive(tmp_path, vault_name):
    vault = tmp_path / vault_name
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "inbox" / "active.md").write_text("content")
    archive = vault / "inbox" / ".archive" / "20260617-120000"
    archive.mkdir(parents=True)
    (archive / "old.md").write_text("archived")
    result = run_kb(["status"], vault)
    assert result.returncode == 0
    assert "Inbox: 1 pending file(s)" in result.stdout


def test_kb_no_args_shows_usage(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    result = run_kb([], vault)
    assert result.returncode == 1
    assert "Usage:" in result.stdout

def test_kb_uses_kb_vault_env(tmp_path):
    """KB_VAULT env var overrides default $HOME/Knowledge path"""
    vault = tmp_path / "MyVault"
    vault.mkdir()
    (vault / "inbox").mkdir()
    result = run_kb(["hello from custom vault"], vault)
    assert result.returncode == 0
    md_files = list((vault / "inbox").glob("*.md"))
    assert len(md_files) == 1
    assert "hello from custom vault" in md_files[0].read_text()


def test_kb_cron_status_delegates_to_kb_cron(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "bin").mkdir()
    (vault / "bin" / "kb-cron").symlink_to(REPO_ROOT / "bin/kb-cron")
    crontab_file = tmp_path / "crontab"
    crontab_file.write_text("")

    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_CRONTAB_FILE"] = str(crontab_file)
    result = subprocess.run(
        ["bash", str(REPO_ROOT / "bin/kb"), "cron", "status"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=env,
    )

    assert result.returncode == 0
    assert "KeyBrain cron status" in result.stdout
    assert "process-inbox: missing" in result.stdout


def test_kb_add_never_overwrites_waiting_file(tmp_path):
    vault = tmp_path / "Knowledge"
    (vault / "inbox").mkdir(parents=True)
    (vault / "inbox" / "article.md").write_text("first version")
    source = tmp_path / "article.md"
    source.write_text("second version")
    result = run_kb(["add", str(source)], vault)
    assert result.returncode == 0
    assert (vault / "inbox" / "article.md").read_text() == "first version"
    assert (vault / "inbox" / "article-1.md").read_text() == "second version"
    assert "Added: article-1.md" in result.stdout
    result = run_kb(["add", str(source)], vault)
    assert (vault / "inbox" / "article-2.md").exists()


def test_kb_add_file_without_extension(tmp_path):
    vault = tmp_path / "Knowledge"
    (vault / "inbox").mkdir(parents=True)
    (vault / "inbox" / "notes").write_text("old")
    source = tmp_path / "notes"
    source.write_text("new")
    run_kb(["add", str(source)], vault)
    assert (vault / "inbox" / "notes-1").read_text() == "new"


def test_kb_text_twice_in_same_second_keeps_both(tmp_path):
    vault = tmp_path / "Knowledge"
    (vault / "inbox").mkdir(parents=True)
    # A file already holds the name of the current second: the new note must
    # get another name instead of replacing it.
    import datetime
    for delta in range(0, 3):
        stamp = (datetime.datetime.now() + datetime.timedelta(seconds=delta)).strftime("%Y%m%d-%H%M%S")
        (vault / "inbox" / f"{stamp}.md").write_text("existing\n")
    result = run_kb(["new note"], vault)
    assert result.returncode == 0
    name = result.stdout.strip().split(": ", 1)[1]
    assert name.endswith("-1.md")
    assert (vault / "inbox" / name).read_text() == "new note\n"
    assert sorted(p.read_text() for p in (vault / "inbox").glob("*.md")).count("existing\n") == 3
