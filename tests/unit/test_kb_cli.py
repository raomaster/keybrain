"""kb status --json and kb get-note: output for agents."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent


def make_vault(tmp_path, name="Knowledge"):
    vault = tmp_path / name
    for d in ("inbox", "wiki", "bin"):
        (vault / d).mkdir(parents=True)
    shutil.copy(REPO_ROOT / "bin" / "kb_cli.py", vault / "bin" / "kb_cli.py")
    (vault / "VERSION").write_text("0.5.1\n")
    return vault


def run_kb(args, vault, **env_extra):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_VENV"] = str(vault / "no-venv")
    env.update(env_extra)
    return subprocess.run(["bash", str(REPO_ROOT / "bin" / "kb"), *args],
                          capture_output=True, text=True, env=env, cwd=str(vault))


def test_status_json(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "inbox" / "a.md").write_text("pending")
    (vault / "inbox" / ".gitkeep").write_text("")
    (vault / "inbox" / ".archive" / "20261213-000000").mkdir(parents=True)
    (vault / "inbox" / ".archive" / "20261213-000000" / "old.md").write_text("old")
    r = run_kb(["status", "--json"], vault, KB_PROCESS_AGENT="claude")
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["version"] == "0.5.1"
    assert data["vault"] == str(vault)
    assert data["vault_source"] == "KB_VAULT"
    assert data["inbox"] == {"pending": 1, "archived_runs": 1}
    assert data["last_commit"] is None
    assert data["search_index"]["exists"] is False
    assert data["process_agent"] == "claude"


def test_status_json_reads_last_commit(tmp_path):
    vault = make_vault(tmp_path)
    for cmd in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "T"],
                ["add", "-A"], ["commit", "-qm", "kb: first note"]):
        subprocess.run(["git", *cmd], cwd=vault, check=True, capture_output=True)
    data = json.loads(run_kb(["status", "--json"], vault).stdout)
    assert data["last_commit"]["subject"] == "kb: first note"
    assert data["last_commit"]["date"]


def test_plain_status_is_unchanged(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "inbox" / "a.md").write_text("pending")
    r = run_kb(["status"], vault)
    assert r.returncode == 0
    assert r.stdout.splitlines()[:2] == [f"Vault: {vault}", "Inbox: 1 pending file(s)"]


NOTE = """---
title: "Postgres: backups"
type: wiki
---

# Backups

line one
line two
"""


def test_get_note_prints_the_note(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "wiki" / "backups.md").write_text(NOTE)
    r = run_kb(["get-note", "wiki/backups.md"], vault)
    assert r.returncode == 0, r.stderr
    assert r.stdout == NOTE


def test_get_note_json_and_budget(tmp_path):
    vault = make_vault(tmp_path)
    body = NOTE + "".join(f"extra line {i}\n" for i in range(200))
    (vault / "wiki" / "backups.md").write_text(body)
    r = run_kb(["get-note", "wiki/backups.md", "--max-tokens", "40", "--json"], vault)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["path"] == "wiki/backups.md"
    assert data["title"] == "Postgres: backups"
    assert data["truncated"] is True
    assert data["returned_tokens"] <= 40
    assert data["tokens"] > 40
    assert body.startswith(data["content"])
    assert data["content"].endswith("\n")


def test_get_note_budget_in_text_mode_warns_on_stderr(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "wiki" / "long.md").write_text("word " * 1000)
    r = run_kb(["get-note", "wiki/long.md", "--max-tokens", "10"], vault)
    assert r.returncode == 0
    assert len(r.stdout) <= 41
    assert "cut to about 10" in r.stderr


def test_get_note_accepts_absolute_and_windows_paths(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "wiki" / "backups.md").write_text(NOTE)
    assert run_kb(["get-note", str(vault / "wiki" / "backups.md")], vault).stdout == NOTE
    assert run_kb(["get-note", "wiki\\backups.md"], vault).stdout == NOTE


@pytest.mark.parametrize("path, reason", [
    ("../outside.md", "not inside the vault"),
    ("wiki/missing.md", "note not found"),
    ("VERSION", "only .md notes"),
])
def test_get_note_refuses(tmp_path, path, reason):
    vault = make_vault(tmp_path)
    (tmp_path / "outside.md").write_text("secret")
    r = run_kb(["get-note", path], vault)
    assert r.returncode == 1
    assert r.stdout == ""
    assert reason in r.stderr
    rj = run_kb(["get-note", path, "--json"], vault)
    assert rj.returncode == 1
    assert reason in json.loads(rj.stdout)["error"]


def test_get_note_refuses_symlink_out_of_the_vault(tmp_path):
    vault = make_vault(tmp_path)
    (tmp_path / "secret.md").write_text("secret")
    (vault / "wiki" / "link.md").symlink_to(tmp_path / "secret.md")
    r = run_kb(["get-note", "wiki/link.md"], vault)
    assert r.returncode == 1
    assert "not inside the vault" in r.stderr


def test_get_note_in_vault_with_brackets(tmp_path):
    vault = make_vault(tmp_path, "Knowledge [personal]")
    (vault / "wiki" / "a.md").write_text(NOTE)
    assert run_kb(["get-note", "wiki/a.md"], vault).stdout == NOTE


def test_get_note_drops_bom_and_survives_a_narrow_console(tmp_path):
    """Windows PowerShell 5.1 saves notes with a UTF-8 BOM, and its pipes
    may use a code page that can't hold every character."""
    vault = make_vault(tmp_path)
    (vault / "wiki" / "bom.md").write_bytes("﻿# Título → nota\n".encode("utf-8"))
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault), KB_VENV=str(vault / "no-venv"), PYTHONIOENCODING="cp1252")
    r = subprocess.run(["bash", str(REPO_ROOT / "bin" / "kb"), "get-note", "wiki/bom.md"],
                       capture_output=True, env=env, cwd=str(vault))
    assert r.returncode == 0, r.stderr
    out = r.stdout.decode("cp1252")
    assert "\ufeff" not in out and not out.startswith("\u00ef\u00bb\u00bf")
    assert out.startswith("# Título ? nota")
