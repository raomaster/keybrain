"""setup/git-hooks/post-commit: one valid note per commit in the inbox."""
import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
HOOK = REPO_ROOT / "setup" / "git-hooks" / "post-commit"


def _project(tmp_path, name="my-project"):
    proj = tmp_path / name
    proj.mkdir()
    for cmd in (["init", "-q", "-b", "main"], ["config", "user.email", "t@t"],
                ["config", "user.name", "T"]):
        subprocess.run(["git", *cmd], cwd=proj, check=True, capture_output=True)
    return proj


def _commit(proj, message, filename="a.txt"):
    (proj / filename).write_text(message)
    subprocess.run(["git", "add", "-A"], cwd=proj, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", message], cwd=proj, check=True, capture_output=True)


def _run_hook(proj, env_extra):
    env = os.environ.copy()
    env.pop("KB_VAULT", None)
    env.update(env_extra)
    return subprocess.run(["bash", str(HOOK)], cwd=proj, capture_output=True, text=True, env=env)


def _frontmatter(text):
    assert text.startswith("---\n")
    return text.split("---\n")[1]


def _vault(tmp_path):
    vault = tmp_path / "Knowledge"
    (vault / "inbox").mkdir(parents=True)
    return vault


def test_multiline_message_keeps_frontmatter_valid(tmp_path):
    yaml = pytest.importorskip("yaml")
    vault = _vault(tmp_path)
    proj = _project(tmp_path)
    _commit(proj, 'fix: handle "quoted" names\n\nSecond line: with colon\nThird \\ line')
    r = _run_hook(proj, {"KB_VAULT": str(vault)})
    assert r.returncode == 0, r.stderr
    notes = list((vault / "inbox").glob("*-commit-my-project.md"))
    assert len(notes) == 1
    text = notes[0].read_text()
    meta = yaml.safe_load(_frontmatter(text))
    assert meta["title"] == 'Commit: my-project — fix: handle "quoted" names'
    assert meta["project"] == "my-project"
    assert meta["branch"] == "main"
    assert meta["tags"] == ["commit", "project", "my-project"]
    assert "Second line: with colon" in text
    assert "**Files changed:** a.txt" in text


def test_title_is_one_line(tmp_path):
    vault = _vault(tmp_path)
    proj = _project(tmp_path)
    _commit(proj, "subject\n\nbody line")
    _run_hook(proj, {"KB_VAULT": str(vault)})
    note = next((vault / "inbox").glob("*.md")).read_text()
    title = [line for line in _frontmatter(note).splitlines() if line.startswith("title:")]
    assert title == ['title: "Commit: my-project — subject"']


def test_two_commits_in_the_same_second_keep_both_notes(tmp_path):
    vault = _vault(tmp_path)
    proj = _project(tmp_path)
    _commit(proj, "first")
    _run_hook(proj, {"KB_VAULT": str(vault)})
    existing = next((vault / "inbox").glob("*.md"))
    first_text = existing.read_text()
    # A note with the same name is already waiting: the hook must not overwrite it.
    _commit(proj, "second", "b.txt")
    stamp = existing.name.split("-commit-")[0]
    fake_date = tmp_path / "fakebin"
    fake_date.mkdir()
    real_date = subprocess.run(["bash", "-c", "command -v date"], capture_output=True, text=True).stdout.strip()
    (fake_date / "date").write_text(
        "#!/usr/bin/env bash\n"
        f'if [ "$1" = "+%Y%m%d-%H%M%S" ]; then echo {stamp}; else exec {real_date} "$@"; fi\n'
    )
    (fake_date / "date").chmod(0o755)
    r = _run_hook(proj, {"KB_VAULT": str(vault), "PATH": f"{fake_date}:{os.environ['PATH']}"})
    assert r.returncode == 0, r.stderr
    names = sorted(p.name for p in (vault / "inbox").glob("*.md"))
    assert names == [f"{stamp}-commit-my-project-2.md", f"{stamp}-commit-my-project.md"]
    assert existing.read_text() == first_text
    assert "second" in (vault / "inbox" / f"{stamp}-commit-my-project-2.md").read_text()


def test_uses_vault_from_config_file(tmp_path):
    vault = _vault(tmp_path)
    config_home = tmp_path / "config"
    (config_home / "keybrain").mkdir(parents=True)
    (config_home / "keybrain" / "vault").write_text(f"{vault}\n")
    proj = _project(tmp_path)
    _commit(proj, "from config")
    r = _run_hook(proj, {"XDG_CONFIG_HOME": str(config_home), "HOME": str(tmp_path / "home")})
    assert r.returncode == 0, r.stderr
    assert len(list((vault / "inbox").glob("*.md"))) == 1


def test_never_fails_the_commit_when_inbox_cannot_be_written(tmp_path):
    proj = _project(tmp_path)
    _commit(proj, "no vault")
    blocker = tmp_path / "file-not-dir"
    blocker.write_text("x")
    r = _run_hook(proj, {"KB_VAULT": str(blocker)})
    assert r.returncode == 0
