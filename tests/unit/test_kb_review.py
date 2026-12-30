"""kb review: notes the inbox processor files wait for review when it is on."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "bin"))
import kb_review  # noqa: E402

REVIEW = REPO_ROOT / "bin" / "kb_review.py"


def run_review(vault, *args, env=None):
    e = os.environ.copy()
    e["KB_VAULT"] = str(vault)
    e.pop("KB_PROCESS_REVIEW", None)
    e.update(env or {})
    return subprocess.run([sys.executable, str(REVIEW), *args],
                          capture_output=True, text=True, env=e, cwd=str(vault))


@pytest.fixture
def vault(tmp_path):
    v = tmp_path / "Knowledge"
    for d in ("inbox", "raw/articles", "wiki", "decisions"):
        (v / d).mkdir(parents=True)
    return v


# ── frontmatter ────────────────────────────────────────────────────────────

def test_pending_is_added_to_existing_frontmatter():
    text = "---\ntitle: \"A\"\ntags: [x]\n---\n\nBody\n"
    out = kb_review.with_pending(text)
    assert out == "---\ntitle: \"A\"\ntags: [x]\nreview: pending\n---\n\nBody\n"
    assert kb_review.review_value(out) == "pending"


def test_note_without_frontmatter_gets_one():
    out = kb_review.with_pending("Just text\n")
    assert out == "---\nreview: pending\n---\nJust text\n"
    assert kb_review.without_review(out) == "Just text\n"


def test_existing_review_value_is_replaced_not_duplicated():
    out = kb_review.with_pending("---\nreview: done\n---\nx")
    assert out.count("review:") == 1
    assert kb_review.review_value(out) == "pending"


def test_removing_review_keeps_the_rest_and_crlf():
    text = "---\r\ntitle: A\r\nreview: pending\r\n---\r\nBody\r\n"
    out = kb_review.without_review(text)
    assert out == "---\r\ntitle: A\r\n---\r\nBody\r\n"


def test_review_inside_body_or_nested_is_not_touched():
    text = "---\ntitle: A\nmeta:\n  review: pending\n---\nreview: pending in the body\n"
    assert kb_review.review_value(text) is None
    assert kb_review.without_review(text) == text


# ── marking after a run ────────────────────────────────────────────────────

def test_mark_marks_new_and_changed_notes_only(vault):
    old = vault / "raw/articles/old.md"
    old.write_text("---\ntitle: old\n---\nx")
    same = vault / "decisions/same.md"
    same.write_text("---\ntitle: same\n---\nx")
    index = vault / "wiki/_index.md"
    index.write_text("# Index\n")
    snap = vault.parent / "snap.json"
    assert run_review(vault, "snapshot", str(snap)).returncode == 0

    new = vault / "raw/articles/new.md"
    new.write_text("---\ntitle: new\n---\nbody")
    old.write_text("---\ntitle: old\n---\nchanged by the agent")
    index.write_text("# Index\n- new\n")
    (vault / "inbox/left.md").write_text("still in inbox")

    r = run_review(vault, "mark", str(snap))
    assert r.returncode == 0, r.stderr
    assert "2 note(s)" in r.stdout
    assert kb_review.review_value(new.read_text()) == "pending"
    assert kb_review.review_value(old.read_text()) == "pending"
    assert kb_review.review_value(same.read_text()) is None
    assert "review" not in index.read_text()
    assert "review" not in (vault / "inbox/left.md").read_text()


def test_mark_without_snapshot_marks_nothing(vault):
    (vault / "raw/articles/a.md").write_text("x")
    r = run_review(vault, "mark", str(vault.parent / "missing.json"))
    assert r.returncode == 1
    assert "nothing was marked" in r.stdout
    assert (vault / "raw/articles/a.md").read_text() == "x"


# ── list, ok, on/off ───────────────────────────────────────────────────────

def test_list_and_approve(vault):
    a = vault / "raw/articles/a.md"
    b = vault / "decisions/b.md"
    a.write_text("---\ntitle: a\nreview: pending\n---\nA")
    b.write_text("---\ntitle: b\nreview: pending\n---\nB")
    (vault / "wiki/c.md").write_text("---\ntitle: c\n---\nC")

    r = run_review(vault)
    assert "2 note(s) wait" in r.stdout
    assert "raw/articles/a.md" in r.stdout and "decisions/b.md" in r.stdout

    data = json.loads(run_review(vault, "--json").stdout)
    assert data == {"enabled": False, "pending": ["decisions/b.md", "raw/articles/a.md"]}

    r = run_review(vault, "ok", "raw/articles/a")
    assert r.returncode == 0, r.stderr
    assert "Reviewed 1 note(s)" in r.stdout
    assert a.read_text() == "---\ntitle: a\n---\nA"
    assert kb_review.review_value(b.read_text()) == "pending"

    r = run_review(vault, "ok", "--all")
    assert "Reviewed 1 note(s)" in r.stdout
    assert "No notes wait for review" in run_review(vault).stdout


def test_ok_refuses_paths_outside_the_vault(vault, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("---\nreview: pending\n---\nx")
    r = run_review(vault, "ok", str(outside))
    assert r.returncode == 1
    assert "not inside the vault" in r.stderr
    assert "review: pending" in outside.read_text()


def test_on_and_off_are_saved_in_the_config_file(vault, tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path / "cfg")}
    cfg = tmp_path / "cfg" / "keybrain" / "config"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("KB_VENV=/opt/venv\n")
    assert run_review(vault, "enabled", env=env).returncode == 1
    r = run_review(vault, "on", env=env)
    assert r.returncode == 0 and "Review is on" in r.stdout
    assert cfg.read_text() == "KB_VENV=/opt/venv\nKB_PROCESS_REVIEW=true\n"
    assert run_review(vault, "enabled", env=env).returncode == 0
    run_review(vault, "off", env=env)
    assert cfg.read_text() == "KB_VENV=/opt/venv\nKB_PROCESS_REVIEW=false\n"
    assert run_review(vault, "enabled", env=env).returncode == 1


def test_environment_turns_it_on(vault):
    assert run_review(vault, "enabled", env={"KB_PROCESS_REVIEW": "true"}).returncode == 0


def test_status_brief_is_silent_when_off_and_nothing_waits(vault):
    assert run_review(vault, "status", "--brief").stdout == ""
    (vault / "raw/articles/a.md").write_text("---\nreview: pending\n---\nA")
    out = run_review(vault, "status", "--brief").stdout
    assert "1 filed note(s) wait for your review (kb review)" in out


# ── the inbox processor ────────────────────────────────────────────────────

def _process(tmp_path, vault, review):
    for name in ("kb_review.py", "kb_paths.py", "kb-lib.sh"):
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
        "printf -- '---\\ntitle: n\\n---\\nfiled\\n' > \"$KB_VAULT/raw/articles/filed.md\"\n"
        "rm -f \"$KB_VAULT/inbox/note.md\"\n")
    (fake_bin / "opencode").chmod(0o755)
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault), KB_VENV=str(tmp_path / "venv"),
               PATH=f"{fake_bin}:{env['PATH']}", XDG_CONFIG_HOME=str(tmp_path / "cfg"))
    env.pop("KB_PROCESS_REVIEW", None)
    if review:
        env["KB_PROCESS_REVIEW"] = "true"
    return subprocess.run(["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
                          capture_output=True, text=True, env=env, cwd=str(REPO_ROOT))


def test_processor_marks_filed_notes_when_review_is_on(tmp_path, vault):
    (vault / "bin").mkdir()
    (vault / "inbox/note.md").write_text("an idea")
    r = _process(tmp_path, vault, review=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert kb_review.review_value((vault / "raw/articles/filed.md").read_text()) == "pending"


def test_processor_leaves_notes_alone_when_review_is_off(tmp_path, vault):
    (vault / "bin").mkdir()
    (vault / "inbox/note.md").write_text("an idea")
    r = _process(tmp_path, vault, review=False)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (vault / "raw/articles/filed.md").read_text() == "---\ntitle: n\n---\nfiled\n"
