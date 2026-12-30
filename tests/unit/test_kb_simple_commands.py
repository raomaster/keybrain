"""kb search, kb index and the shorter help: the commands a new user needs
first, without having to learn kb-search-semantic and kb-index."""
import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent

RECORDER = """#!/usr/bin/env bash
printf '%s\\n' "$0" "$@" > "$KB_TEST_RECORD"
"""


def make_vault(tmp_path):
    vault = tmp_path / "Knowledge"
    (vault / "inbox").mkdir(parents=True)
    (vault / "bin").mkdir()
    for name in ("kb-search-semantic", "kb-index"):
        script = vault / "bin" / name
        script.write_text(RECORDER)
        script.chmod(0o755)
    for name in ("kb-search-semantic.py", "kb-index.py"):
        (vault / "bin" / name).write_text("")
    return vault


def run_kb(args, vault, lang="en_US.UTF-8", record=None):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["LANG"] = lang
    env.pop("LC_ALL", None)
    env.pop("LC_MESSAGES", None)
    env.pop("KB_LANG", None)
    if record:
        env["KB_TEST_RECORD"] = str(record)
    return subprocess.run(
        ["bash", str(REPO_ROOT / "bin/kb")] + args,
        capture_output=True, text=True, cwd=str(REPO_ROOT), env=env,
    )


def test_search_runs_semantic_search_with_every_option(tmp_path):
    vault = make_vault(tmp_path)
    record = tmp_path / "called"
    result = run_kb(["search", "puerto 8443", "--json", "-n", "3"], vault, record=record)
    assert result.returncode == 0, result.stderr
    called = record.read_text().splitlines()
    assert called[0].endswith("bin/kb-search-semantic")
    assert called[1:] == ["puerto 8443", "--json", "-n", "3"]
    assert list((vault / "inbox").glob("*.md")) == []


def test_search_without_query_says_how(tmp_path):
    vault = make_vault(tmp_path)
    result = run_kb(["search"], vault)
    assert result.returncode == 1
    assert "kb search <query>" in result.stderr
    assert list((vault / "inbox").glob("*.md")) == []


def test_index_runs_kb_index(tmp_path):
    vault = make_vault(tmp_path)
    record = tmp_path / "called"
    result = run_kb(["index", "--force"], vault, record=record)
    assert result.returncode == 0, result.stderr
    called = record.read_text().splitlines()
    assert called[0].endswith("bin/kb-index")
    assert called[1:] == ["--force"]


def test_no_arguments_shows_the_short_list(tmp_path):
    vault = make_vault(tmp_path)
    result = run_kb([], vault)
    assert result.returncode == 1
    assert "Usage:" in result.stdout
    assert "kb search <query>" in result.stdout
    assert "kb help" in result.stdout
    assert len(result.stdout.splitlines()) <= 12


def test_help_lists_every_command_and_saves_nothing(tmp_path):
    vault = make_vault(tmp_path)
    for flag in ("help", "-h", "--help"):
        result = run_kb([flag], vault)
        assert result.returncode == 0, flag
        for command in ("kb search", "kb index", "kb init", "kb cron", "kb doctor",
                        "kb update", "kb get-note", "kb hermes-memory", "kb eval", "kb open"):
            assert command in result.stdout, (flag, command)
    assert list((vault / "inbox").glob("*.md")) == []


def test_help_with_more_words_is_still_a_note(tmp_path):
    vault = make_vault(tmp_path)
    result = run_kb(["help", "mom", "with", "the", "move"], vault)
    assert result.returncode == 0
    notes = list((vault / "inbox").glob("*.md"))
    assert len(notes) == 1
    assert "help mom with the move" in notes[0].read_text()


def test_quoted_text_starting_with_search_is_still_a_note(tmp_path):
    vault = make_vault(tmp_path)
    result = run_kb(["search for a new apartment"], vault)
    assert result.returncode == 0
    notes = list((vault / "inbox").glob("*.md"))
    assert len(notes) == 1


def test_help_in_spanish(tmp_path):
    vault = make_vault(tmp_path)
    result = run_kb([], vault, lang="es_CL.UTF-8")
    assert "Uso:" in result.stdout
    assert "buscar en tus notas" in result.stdout
    result = run_kb(["help"], vault, lang="es_CL.UTF-8")
    assert "Lo de todos los días" in result.stdout


PY_RECORDER = """import os, sys
open(os.environ["KB_TEST_RECORD"], "w").write("\\n".join([sys.argv[0]] + sys.argv[1:]))
"""


def test_connect_and_mcp_run_their_scripts(tmp_path):
    vault = make_vault(tmp_path)
    for name in ("kb_connect.py", "kb_mcp.py"):
        (vault / "bin" / name).write_text(PY_RECORDER)
    record = tmp_path / "called"
    for args, script in ((["connect", "--agent", "cursor", "--read-only"], "kb_connect.py"),
                         (["mcp", "--read-only"], "kb_mcp.py")):
        result = run_kb(args, vault, record=record)
        assert result.returncode == 0, result.stderr
        called = record.read_text().splitlines()
        assert called[0].endswith(f"bin/{script}")
        assert called[1:] == args[1:]
    assert list((vault / "inbox").glob("*.md")) == []


def test_connect_with_other_words_is_still_a_note(tmp_path):
    vault = make_vault(tmp_path)
    result = run_kb(["connect", "with", "Ana", "tomorrow"], vault)
    assert result.returncode == 0
    (note,) = (vault / "inbox").glob("*.md")
    assert note.read_text().strip() == "connect with Ana tomorrow"


def test_review_runs_its_script(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "bin" / "kb_review.py").write_text(PY_RECORDER)
    record = tmp_path / "called"
    for args in (["review"], ["review", "ok", "--all"], ["review", "on"], ["review", "--json"]):
        result = run_kb(args, vault, record=record)
        assert result.returncode == 0, result.stderr
        called = record.read_text().splitlines()
        assert called[0].endswith("bin/kb_review.py")
        assert called[1:] == args[1:]
    assert list((vault / "inbox").glob("*.md")) == []


def test_review_with_other_words_is_still_a_note(tmp_path):
    vault = make_vault(tmp_path)
    result = run_kb(["review", "the", "Q3", "numbers"], vault)
    assert result.returncode == 0
    (note,) = (vault / "inbox").glob("*.md")
    assert note.read_text().strip() == "review the Q3 numbers"
