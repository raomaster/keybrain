"""The installer's first vault commit works on a computer where git has no
name or email yet, without changing the git config."""
import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent


def run_init(vault, home, with_identity):
    env = {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(home / ".gitconfig"),
    }
    if with_identity:
        (home / ".gitconfig").write_text("[user]\n\tname = Ana\n\temail = ana@example.com\n")
    cmd = f'source "{REPO_ROOT}/setup/install.sh" && init_vault_git "{vault}"'
    return subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, env=env)


def author(vault):
    return subprocess.run(
        ["git", "-C", str(vault), "log", "-1", "--format=%an <%ae>"],
        capture_output=True, text=True,
    ).stdout.strip()


def make(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "README.md").write_text("hi\n")
    home = tmp_path / "home"
    home.mkdir()
    return vault, home


def test_first_commit_without_git_identity(tmp_path):
    vault, home = make(tmp_path)
    result = run_init(vault, home, with_identity=False)
    assert result.returncode == 0, result.stderr
    assert author(vault) == "KeyBrain <keybrain@localhost>"
    assert "git config --global user.name" in result.stdout
    assert not (home / ".gitconfig").exists()
    local = subprocess.run(["git", "-C", str(vault), "config", "--local", "--get", "user.email"],
                           capture_output=True, text=True)
    assert local.stdout.strip() == ""


def test_first_commit_uses_the_users_identity(tmp_path):
    vault, home = make(tmp_path)
    result = run_init(vault, home, with_identity=True)
    assert result.returncode == 0, result.stderr
    assert author(vault) == "Ana <ana@example.com>"
    assert "KeyBrain" not in result.stdout


def abs_path(arg, cwd, home):
    cmd = f'source "{REPO_ROOT}/setup/install.sh" && abs_vault_path "$1"'
    out = subprocess.run(
        ["bash", "-c", cmd, "x", arg], capture_output=True, text=True,
        cwd=cwd, env={"HOME": str(home), "PATH": os.environ["PATH"]},
    )
    return out.stdout.strip()


def test_relative_vault_path_becomes_absolute(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    assert abs_path("Notes", tmp_path, home) == f"{tmp_path}/Notes"
    assert abs_path("~/My Notes/", tmp_path, home) == f"{home}/My Notes"
    assert abs_path("~", tmp_path, home) == str(home)
    assert abs_path("/srv/kb//", tmp_path, home) == "/srv/kb"
