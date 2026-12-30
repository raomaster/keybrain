import pytest
import json
import subprocess
import os
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent

def test_process_empty_inbox_exits_clean(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "logs").mkdir()
    subprocess.run(["git", "init"], cwd=vault, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=vault, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=vault, capture_output=True)
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    result = subprocess.run(
        ["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
        capture_output=True, text=True,
        cwd=str(REPO_ROOT),
        env=env
    )
    assert result.returncode == 0

def test_process_inbox_skips_gitkeep(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "logs").mkdir()
    (vault / "inbox" / ".gitkeep").write_text("")
    subprocess.run(["git", "init"], cwd=vault, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=vault, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=vault, capture_output=True)
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    result = subprocess.run(
        ["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
        capture_output=True, text=True,
        cwd=str(REPO_ROOT),
        env=env
    )
    assert result.returncode == 0


def test_process_inbox_uses_opencode_by_default(tmp_path, kb_state):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "logs").mkdir()
    (vault / "bin").mkdir()
    (vault / "bin" / "kb-index.py").write_text("print('indexed')")
    (vault / "inbox" / "note.md").write_text("test")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_venv_bin = tmp_path / "venv" / "bin"
    fake_venv_bin.mkdir(parents=True)
    opencode_log = tmp_path / "opencode.log"
    (fake_bin / "opencode").write_text(
        "#!/usr/bin/env bash\n"
        f"printf '%s\\n' \"$@\" > {opencode_log}\n"
        "rm -f \"$KB_VAULT/inbox/note.md\"\n"
    )
    (fake_bin / "opencode").chmod(0o755)
    (fake_venv_bin / "python3").write_text("#!/usr/bin/env bash\nexit 0\n")
    (fake_venv_bin / "python3").chmod(0o755)

    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_VENV"] = str(tmp_path / "venv")
    env["PATH"] = f"{fake_bin}:{env['PATH']}"

    result = subprocess.run(
        ["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=env,
    )

    assert result.returncode == 0
    assert opencode_log.exists()
    assert "run" in opencode_log.read_text()
    assert not (vault / "inbox" / "note.md").exists()
    # The copy goes to this computer's state folder, not into the vault.
    assert not (vault / "inbox" / ".archive").exists()
    archived = list((kb_state(vault) / "inbox-archive").glob("*/note.md"))
    assert len(archived) == 1
    assert archived[0].read_text() == "test"


def test_process_inbox_can_use_claude_when_requested(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "logs").mkdir()
    (vault / "bin").mkdir()
    (vault / "bin" / "kb-index.py").write_text("print('indexed')")
    (vault / "inbox" / "note.md").write_text("test")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_venv_bin = tmp_path / "venv" / "bin"
    fake_venv_bin.mkdir(parents=True)
    claude_log = tmp_path / "claude.log"
    (fake_bin / "claude").write_text(
        "#!/usr/bin/env bash\n"
        f"printf '%s\\n' \"$@\" > {claude_log}\n"
        "rm -f \"$KB_VAULT/inbox/note.md\"\n"
    )
    (fake_bin / "claude").chmod(0o755)
    (fake_venv_bin / "python3").write_text("#!/usr/bin/env bash\nexit 0\n")
    (fake_venv_bin / "python3").chmod(0o755)

    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_VENV"] = str(tmp_path / "venv")
    env["KB_PROCESS_AGENT"] = "claude"
    env["PATH"] = f"{fake_bin}:{env['PATH']}"

    result = subprocess.run(
        ["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=env,
    )

    assert result.returncode == 0
    assert claude_log.exists()
    assert "--print" in claude_log.read_text()
    assert not (vault / "inbox" / "note.md").exists()


def test_process_inbox_passes_model_to_opencode(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "logs").mkdir()
    (vault / "bin").mkdir()
    (vault / "bin" / "kb-index.py").write_text("print('indexed')")
    (vault / "inbox" / "note.md").write_text("test")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_venv_bin = tmp_path / "venv" / "bin"
    fake_venv_bin.mkdir(parents=True)
    opencode_log = tmp_path / "opencode.log"
    (fake_bin / "opencode").write_text(
        "#!/usr/bin/env bash\n"
        f"printf '%s\\n' \"$@\" > {opencode_log}\n"
        "rm -f \"$KB_VAULT/inbox/note.md\"\n"
    )
    (fake_bin / "opencode").chmod(0o755)
    (fake_venv_bin / "python3").write_text("#!/usr/bin/env bash\nexit 0\n")
    (fake_venv_bin / "python3").chmod(0o755)

    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_VENV"] = str(tmp_path / "venv")
    env["KB_PROCESS_MODEL"] = "anthropic/claude-sonnet-4-5"
    env["KB_PROCESS_VARIANT"] = "minimal"
    env["PATH"] = f"{fake_bin}:{env['PATH']}"

    result = subprocess.run(
        ["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=env,
    )

    assert result.returncode == 0
    args = opencode_log.read_text()
    assert "--model" in args
    assert "anthropic/claude-sonnet-4-5" in args
    assert "--variant" in args
    assert "minimal" in args


def test_process_inbox_passes_model_to_claude(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "logs").mkdir()
    (vault / "bin").mkdir()
    (vault / "bin" / "kb-index.py").write_text("print('indexed')")
    (vault / "inbox" / "note.md").write_text("test")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_venv_bin = tmp_path / "venv" / "bin"
    fake_venv_bin.mkdir(parents=True)
    claude_log = tmp_path / "claude.log"
    (fake_bin / "claude").write_text(
        "#!/usr/bin/env bash\n"
        f"printf '%s\\n' \"$@\" > {claude_log}\n"
        "rm -f \"$KB_VAULT/inbox/note.md\"\n"
    )
    (fake_bin / "claude").chmod(0o755)
    (fake_venv_bin / "python3").write_text("#!/usr/bin/env bash\nexit 0\n")
    (fake_venv_bin / "python3").chmod(0o755)

    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_VENV"] = str(tmp_path / "venv")
    env["KB_PROCESS_AGENT"] = "claude"
    env["KB_PROCESS_MODEL"] = "sonnet"
    env["KB_PROCESS_EFFORT"] = "low"
    env["KB_PROCESS_MAX_BUDGET_USD"] = "0.25"
    env["PATH"] = f"{fake_bin}:{env['PATH']}"

    result = subprocess.run(
        ["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=env,
    )

    assert result.returncode == 0
    args = claude_log.read_text()
    assert "--model" in args
    assert "sonnet" in args
    assert "--effort" in args
    assert "low" in args
    assert "--max-budget-usd" in args
    assert "0.25" in args


# ── Phase 0: agent flags, lock and safe profile ────────────────────────────

def _vault_with_note(tmp_path, vault_name="Knowledge"):
    vault = tmp_path / vault_name
    for d in ("inbox", "logs", "bin"):
        (vault / d).mkdir(parents=True)
    (vault / "inbox" / "note.md").write_text("test")
    return vault


def _fake_agent(tmp_path, name, help_text="", deletes=True):
    """Fake agent CLI: records argv, cwd and OPENCODE_PERMISSION of the real run."""
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir(exist_ok=True)
    log = tmp_path / f"{name}.log"
    script = (
        "#!/usr/bin/env bash\n"
        "if [ \"$1\" = run ] && [ \"$2\" = --help ]; then\n"
        f"  printf '%s\\n' '{help_text}'\n"
        "  exit 0\n"
        "fi\n"
        f"printf '%s\\n' \"$@\" > {log}\n"
        f"printf 'CWD=%s\\n' \"$PWD\" >> {log}\n"
        f"printf 'PERM=%s\\n' \"${{OPENCODE_PERMISSION:-}}\" >> {log}\n"
        f"if [ ! -t 0 ]; then printf 'STDIN=%s\\n' \"$(cat)\" >> {log}; fi\n"
    )
    if deletes:
        script += "rm -f \"$KB_VAULT/inbox/note.md\"\n"
    (fake_bin / name).write_text(script)
    (fake_bin / name).chmod(0o755)
    return fake_bin, log


def _run_process(vault, fake_bin, tmp_path, **extra):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_VENV"] = str(tmp_path / "no-venv")
    env["PATH"] = f"{fake_bin}:{env['PATH']}"
    env.pop("KB_PROCESS_PROFILE", None)
    env.pop("KB_OPENCODE_PERMISSION_FLAG", None)
    env.pop("OPENCODE_PERMISSION", None)
    env.update(extra)
    return subprocess.run(
        ["bash", str(REPO_ROOT / "bin/process-inbox.sh")],
        capture_output=True, text=True, cwd=str(REPO_ROOT), env=env,
    )


def test_claude_is_not_passed_cwd_and_runs_in_vault(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "claude")
    result = _run_process(vault, fake_bin, tmp_path, KB_PROCESS_AGENT="claude")
    assert result.returncode == 0, result.stderr
    args = log.read_text().splitlines()
    assert "--cwd" not in args
    assert "--print" in args
    assert "Read,Write,Edit,Bash,Glob,Grep,WebFetch" in args
    assert f"CWD={vault}" in args
    # Prompt arrives on stdin, never as an argument that --allowedTools could swallow.
    assert any(a.startswith("STDIN=Process the active files in inbox/") for a in args)
    assert not any(a.startswith("Process the files") for a in args)


def test_opencode_keeps_legacy_flag_when_help_lists_it(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode",
                                help_text="--dangerously-skip-permissions  skip prompts")
    result = _run_process(vault, fake_bin, tmp_path)
    assert result.returncode == 0, result.stderr
    args = log.read_text().splitlines()
    assert args[:3] == ["run", "--dir", str(vault)]
    assert "--dangerously-skip-permissions" in args
    assert "--auto" not in args


def test_opencode_uses_auto_when_only_auto_is_listed(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode",
                                help_text="--auto  Auto-approve permissions that are not explicitly denied")
    _run_process(vault, fake_bin, tmp_path)
    args = log.read_text().splitlines()
    assert "--auto" in args
    assert "--dangerously-skip-permissions" not in args


def test_opencode_falls_back_to_legacy_flag_when_help_is_unreadable(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode", help_text="")
    _run_process(vault, fake_bin, tmp_path)
    assert "--dangerously-skip-permissions" in log.read_text().splitlines()


def test_opencode_permission_flag_override(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode", help_text="--auto")
    _run_process(vault, fake_bin, tmp_path, KB_OPENCODE_PERMISSION_FLAG="")
    args = log.read_text().splitlines()
    assert "--auto" not in args and "--dangerously-skip-permissions" not in args


def test_second_run_skips_while_lock_is_held(tmp_path, kb_state):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode")
    assert _run_process(vault, fake_bin, tmp_path).returncode == 0  # creates the state folder
    log.unlink()
    (vault / "inbox" / "note.md").write_text("test")
    lock = kb_state(vault) / ".process-inbox.lock"
    lock.mkdir()
    (lock / "pid").write_text(str(os.getpid()))  # a live process holds it
    result = _run_process(vault, fake_bin, tmp_path)
    assert result.returncode == 0
    assert not log.exists()
    assert (vault / "inbox" / "note.md").exists()
    assert "still active" in (kb_state(vault) / "process.log").read_text()


def test_run_of_an_older_version_still_holds_the_lock(tmp_path, kb_state):
    """A 0.5.x run keeps its lock in the vault: wait for it, and move nothing."""
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode")
    lock = vault / "logs" / ".process-inbox.lock"
    lock.mkdir()
    (lock / "pid").write_text(str(os.getpid()))
    (vault / "logs" / "process.log").write_text("old log\n")
    result = _run_process(vault, fake_bin, tmp_path)
    assert result.returncode == 0
    assert not log.exists()
    assert (vault / "inbox" / "note.md").exists()
    assert (vault / "logs" / "process.log").read_text() == "old log\n"
    assert "still active" in (kb_state(vault) / "process.log").read_text()


def test_stale_lock_is_replaced_and_released(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode")
    lock = vault / "logs" / ".process-inbox.lock"
    lock.mkdir()
    (lock / "pid").write_text("999999")  # no such process
    result = _run_process(vault, fake_bin, tmp_path)
    assert result.returncode == 0, result.stderr
    assert log.exists()
    assert not lock.exists()


def test_lock_released_when_agent_fails(tmp_path, kb_state):
    vault = _vault_with_note(tmp_path)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "opencode").write_text("#!/usr/bin/env bash\nexit 3\n")
    (fake_bin / "opencode").chmod(0o755)
    result = _run_process(vault, fake_bin, tmp_path)
    assert result.returncode == 3
    assert not (vault / "logs" / ".process-inbox.lock").exists()
    assert not (kb_state(vault) / ".process-inbox.lock").exists()


def test_unknown_profile_is_rejected(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode")
    result = _run_process(vault, fake_bin, tmp_path, KB_PROCESS_PROFILE="yolo")
    assert result.returncode == 1
    assert not log.exists()


def test_safe_profile_claude_has_no_shell_or_web(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "claude", deletes=False)
    result = _run_process(vault, fake_bin, tmp_path,
                          KB_PROCESS_AGENT="claude", KB_PROCESS_PROFILE="safe")
    assert result.returncode == 0, result.stderr
    args = log.read_text().splitlines()
    allowed = args[args.index("--allowedTools") + 1]
    assert "Bash" not in allowed and "WebFetch" not in allowed
    assert args[args.index("--disallowedTools") + 1] == "Bash,WebFetch,WebSearch"
    assert "do NOT delete files from inbox/" in log.read_text().split("STDIN=", 1)[1]


def test_safe_profile_opencode_denies_shell_and_web(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin, log = _fake_agent(tmp_path, "opencode", help_text="--auto", deletes=False)
    _run_process(vault, fake_bin, tmp_path, KB_PROCESS_PROFILE="safe")
    text = log.read_text()
    assert "--auto" not in text.splitlines()
    assert "--dangerously-skip-permissions" not in text.splitlines()
    perm_line = next(line for line in text.splitlines() if line.startswith("PERM="))
    perm = json.loads(perm_line[len("PERM="):])
    assert perm["bash"] == "deny" and perm["webfetch"] == "deny"
    assert perm["external_directory"] == "deny"


def test_safe_profile_archives_processed_inbox_files(tmp_path, kb_state):
    vault = _vault_with_note(tmp_path)
    (vault / "inbox" / ".gitkeep").write_text("")
    (vault / "inbox" / "sub").mkdir()
    (vault / "inbox" / "sub" / "clip.md").write_text("clip")
    fake_bin, _ = _fake_agent(tmp_path, "claude", deletes=False)
    result = _run_process(vault, fake_bin, tmp_path,
                          KB_PROCESS_AGENT="claude", KB_PROCESS_PROFILE="safe")
    assert result.returncode == 0, result.stderr
    active = [p for p in (vault / "inbox").rglob("*")
              if p.is_file() and ".archive" not in p.relative_to(vault / "inbox").parts]
    assert sorted(p.name for p in active) == [".gitkeep"]
    processed = kb_state(vault) / "inbox-processed"
    archived = sorted(str(p.relative_to(processed)) for p in processed.rglob("*") if p.is_file())
    assert len(archived) == 2
    assert archived[0].endswith("/note.md") and archived[1].endswith("/sub/clip.md")


def test_safe_profile_keeps_inbox_when_agent_fails(tmp_path):
    vault = _vault_with_note(tmp_path)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "claude").write_text("#!/usr/bin/env bash\nexit 2\n")
    (fake_bin / "claude").chmod(0o755)
    result = _run_process(vault, fake_bin, tmp_path,
                          KB_PROCESS_AGENT="claude", KB_PROCESS_PROFILE="safe")
    assert result.returncode == 2
    assert (vault / "inbox" / "note.md").exists()


# ── Inbox copy before processing (inbox-archive/ in the state folder) ───────

def test_inbox_copy_keeps_original_even_if_agent_rewrites_it(tmp_path, kb_state):
    vault = _vault_with_note(tmp_path)
    (vault / "inbox" / "sub").mkdir()
    (vault / "inbox" / "sub" / "clip.md").write_text("clip")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "claude").write_text(
        "#!/usr/bin/env bash\ncat >/dev/null\n"
        "echo broken > \"$KB_VAULT/inbox/note.md\"\nrm -f \"$KB_VAULT/inbox/sub/clip.md\"\n")
    (fake_bin / "claude").chmod(0o755)
    result = _run_process(vault, fake_bin, tmp_path, KB_PROCESS_AGENT="claude")
    assert result.returncode == 0, result.stderr
    runs = list((kb_state(vault) / "inbox-archive").iterdir())
    assert len(runs) == 1
    assert (runs[0] / "note.md").read_text() == "test"
    assert (runs[0] / "sub" / "clip.md").read_text() == "clip"


@pytest.mark.parametrize("vault_name", ["Knowledge", "Knowledge [personal]"])
def test_old_archive_moves_out_and_is_not_copied_again(tmp_path, vault_name, kb_state):
    vault = _vault_with_note(tmp_path, vault_name)
    old = vault / "inbox" / ".archive" / "20260101-000000"
    old.mkdir(parents=True)
    (old / "old.md").write_text("old")
    fake_bin, log = _fake_agent(tmp_path, "claude")
    result = _run_process(vault, fake_bin, tmp_path, KB_PROCESS_AGENT="claude")
    assert result.returncode == 0, result.stderr
    state = kb_state(vault)
    assert "Processing 1 file(s)" in (state / "process.log").read_text()
    assert "inbox/.archive/" in log.read_text()  # the prompt tells the agent to ignore it
    # The copies that 0.5.x kept in the vault moved to the state folder first.
    assert not (vault / "inbox" / ".archive").exists()
    runs = sorted(p.name for p in (state / "inbox-archive").iterdir())
    assert len(runs) == 2
    assert (state / "inbox-archive" / "20260101-000000" / "old.md").read_text() == "old"
    new = [r for r in runs if r != "20260101-000000"][0]
    copied = sorted(p.name for p in (state / "inbox-archive" / new).rglob("*") if p.is_file())
    assert copied == ["note.md"]


@pytest.mark.parametrize("vault_name", ["Knowledge", "Knowledge [personal]"])
def test_only_archive_left_means_nothing_to_process(tmp_path, vault_name):
    vault = tmp_path / vault_name
    old = vault / "inbox" / ".archive" / "20260101-000000"
    old.mkdir(parents=True)
    (vault / "logs").mkdir()
    (old / "old.md").write_text("old")
    fake_bin, log = _fake_agent(tmp_path, "claude")
    result = _run_process(vault, fake_bin, tmp_path, KB_PROCESS_AGENT="claude")
    assert result.returncode == 0
    assert not log.exists()


def test_inbox_copy_can_be_turned_off(tmp_path, kb_state):
    vault = _vault_with_note(tmp_path)
    fake_bin, _ = _fake_agent(tmp_path, "claude")
    result = _run_process(vault, fake_bin, tmp_path,
                          KB_PROCESS_AGENT="claude", KB_PROCESS_ARCHIVE="false")
    assert result.returncode == 0, result.stderr
    assert not (vault / "inbox" / ".archive").exists()
    assert not (kb_state(vault) / "inbox-archive").exists()


@pytest.mark.parametrize("vault_name", ["Knowledge", "Knowledge [personal]"])
def test_safe_profile_leaves_archive_in_place(tmp_path, vault_name, kb_state):
    vault = _vault_with_note(tmp_path, vault_name)
    fake_bin, _ = _fake_agent(tmp_path, "claude", deletes=False)
    result = _run_process(vault, fake_bin, tmp_path,
                          KB_PROCESS_AGENT="claude", KB_PROCESS_PROFILE="safe")
    assert result.returncode == 0, result.stderr
    state = kb_state(vault)
    assert list((state / "inbox-archive").glob("*/note.md"))
    moved = [p for p in (state / "inbox-processed").rglob("*") if p.is_file()]
    assert [p.name for p in moved] == ["note.md"]
