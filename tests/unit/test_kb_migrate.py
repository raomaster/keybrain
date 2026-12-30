"""kb-migrate: per-computer state moves out of the vault, settings and crontab
follow from the terminal, and notes are never touched."""
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
MIGRATE = REPO_ROOT / "bin" / "kb-migrate"
sys.path.insert(0, str(REPO_ROOT / "bin"))


def make_vault(tmp_path, name="Knowledge"):
    vault = tmp_path / name
    for d in ("inbox", "wiki", "raw"):
        (vault / d).mkdir(parents=True)
    (vault / "wiki" / "nota.md").write_text("conocimiento\n")
    return vault


def run(vault, *args, **extra):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env.update(extra)
    return subprocess.run(["bash", str(MIGRATE), *args], capture_output=True, text=True, env=env)


def test_nothing_to_move_creates_nothing(tmp_path):
    vault = make_vault(tmp_path)
    r = run(vault)
    assert r.returncode == 0, r.stderr
    assert not (vault / ".keybrain").exists()
    assert not Path(os.environ["KB_STATE_HOME"]).exists()


def test_can_be_turned_off(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "logs" / "update-backup" / "x").mkdir(parents=True)
    assert run(vault, KB_MIGRATE="false").returncode == 0
    assert (vault / "logs" / "update-backup" / "x").is_dir()


def test_second_run_is_a_no_op_and_same_names_do_not_overwrite(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    (vault / "logs" / "update-backup" / "20261201-100000").mkdir(parents=True)
    (vault / "logs" / "update-backup" / "20261201-100000" / "VERSION").write_text("a\n")
    assert run(vault).returncode == 0
    state = kb_state(vault)
    # A copy of the vault on another computer brings the same name again.
    (vault / "logs" / "update-backup" / "20261201-100000").mkdir(parents=True)
    (vault / "logs" / "update-backup" / "20261201-100000" / "VERSION").write_text("b\n")
    assert run(vault).returncode == 0
    names = sorted(p.name for p in (state / "update-backup").iterdir())
    assert names == ["20261201-100000", "20261201-100000-1"]
    assert (state / "update-backup" / "20261201-100000" / "VERSION").read_text() == "a\n"
    assert (state / "update-backup" / "20261201-100000-1" / "VERSION").read_text() == "b\n"
    assert run(vault).returncode == 0
    assert (vault / "wiki" / "nota.md").read_text() == "conocimiento\n"


def test_gitkeep_keeps_its_folder(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    archive = vault / "inbox" / ".archive"
    (archive / "20261202-090000").mkdir(parents=True)
    (archive / "20261202-090000" / "n.md").write_text("n\n")
    (archive / ".gitkeep").write_text("")
    assert run(vault).returncode == 0
    assert sorted(p.name for p in archive.iterdir()) == [".gitkeep"]
    assert (kb_state(vault) / "inbox-archive" / "20261202-090000" / "n.md").read_text() == "n\n"


def test_cron_logs_stay_while_cron_still_writes_them(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    (vault / "logs").mkdir()
    (vault / "logs" / "cron-process.log").write_text("cron\n")
    (vault / "logs" / "process.log").write_text("process\n")
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    crontab.write_text(f"*/15 * * * * KB_VAULT='{vault}' '{vault}/bin/process-inbox.sh' >> '{vault}/logs/cron-process.log' 2>&1\n")
    assert run(vault).returncode == 0
    assert (vault / "logs" / "cron-process.log").read_text() == "cron\n"
    assert (kb_state(vault) / "process.log").read_text() == "process\n"
    # Without a terminal the crontab is left alone.
    assert "logs/cron-process.log" in crontab.read_text()


def test_interactive_saves_settings_and_points_crontab_at_the_state_folder(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    (vault / "logs").mkdir()
    (vault / "logs" / "cron-process.log").write_text("cron\n")
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    other = "0 9 * * * /usr/bin/backup >> /tmp/backup.log 2>&1"
    crontab.write_text(
        "# BEGIN KEYBRAIN CRON\n"
        f"*/15 * * * * KB_VAULT='{vault}' KB_PROCESS_AGENT='opencode' '{vault}/bin/process-inbox.sh' >> '{vault}/logs/cron-process.log' 2>&1\n"
        f"0 2 * * * KB_VAULT='{vault}' '{vault}/bin/kb-dream' --days 30 >> '{vault}/logs/cron-dream.log' 2>&1\n"
        "# END KEYBRAIN CRON\n" + other + "\n")
    original = crontab.read_text()
    r = run(vault, "--interactive", KB_VENV="/opt/kb venv", KB_CHROMADB="/opt/chroma")
    assert r.returncode == 0, r.stderr
    state = kb_state(vault)
    text = crontab.read_text()
    assert f"'{state}/cron-process.log'" in text and f"'{state}/cron-dream.log'" in text
    assert f"{vault}/logs/" not in text
    assert "KB_VENV='/opt/kb venv' KB_CHROMADB='/opt/chroma' KB_VAULT=" in text
    assert other in text  # lines that aren't KeyBrain's stay as they were
    backups = list((state / "crontab-backup").iterdir())
    assert len(backups) == 1 and backups[0].read_text().rstrip("\n") == original.rstrip("\n")
    assert "before:" in r.stderr and "after:" in r.stderr
    assert "notes were not touched" in r.stderr
    # The cron log followed once nothing wrote it in the vault.
    assert (state / "cron-process.log").read_text() == "cron\n"
    assert not (vault / "logs").exists()
    config = Path(os.environ["XDG_CONFIG_HOME"]) / "keybrain" / "config"
    assert "KB_VENV=/opt/kb venv\n" in config.read_text()
    assert "KB_CHROMADB=/opt/chroma\n" in config.read_text()
    # Running again changes nothing.
    r = run(vault, "--interactive", KB_VENV="/opt/kb venv", KB_CHROMADB="/opt/chroma")
    assert crontab.read_text() == text
    assert len(list((state / "crontab-backup").iterdir())) == 1


def test_saved_settings_never_overwrite_and_env_wins(tmp_path):
    import kb_paths
    config = Path(os.environ["XDG_CONFIG_HOME"]) / "keybrain" / "config"
    config.parent.mkdir(parents=True)
    config.write_bytes(b"# mine\nKB_VENV='/saved/venv'\r\nOTHER=1\n")
    vault = make_vault(tmp_path)
    assert run(vault, "--interactive", KB_VENV="/new/venv").returncode == 0
    assert config.read_bytes().startswith(b"# mine\nKB_VENV='/saved/venv'\r\nOTHER=1\n")
    assert b"/new/venv" not in config.read_bytes()
    assert kb_paths.setting("KB_VENV", "x") == "/saved/venv"
    os.environ["KB_VENV"] = "/env/venv"
    try:
        assert kb_paths.setting("KB_VENV", "x") == "/env/venv"
    finally:
        del os.environ["KB_VENV"]
    assert kb_paths.setting("KB_CHROMADB", "/default") == "/default"


def test_kb_cron_writes_logs_to_the_state_folder_and_passes_settings(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault), KB_VENV="/opt/venv")
    r = subprocess.run(["bash", str(REPO_ROOT / "bin" / "kb-cron"), "print"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    state = kb_state(vault)
    assert f"'{state}/cron-process.log'" in r.stdout
    assert f"'{state}/cron-dream.log'" in r.stdout
    assert "KB_VENV='/opt/venv'" in r.stdout
    assert "/logs/" not in r.stdout


def test_doctor_reports_state_and_leftovers_without_changing_anything(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "bin").mkdir()
    for name in ("kb-doctor", "kb-lib.sh"):
        (vault / "bin" / name).write_bytes((REPO_ROOT / "bin" / name).read_bytes())
    (vault / "logs" / "update-backup" / "x").mkdir(parents=True)
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    r = subprocess.run(["bash", str(vault / "bin" / "kb-doctor")], capture_output=True, text=True, env=env)
    assert "State (this computer)" in r.stdout
    assert "logs/update-backup" in r.stdout
    assert (vault / "logs" / "update-backup" / "x").is_dir()
    assert not (vault / ".keybrain").exists()


def test_doctor_warns_about_a_copied_vault(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "logs" / "update-backup" / "x").mkdir(parents=True)
    assert run(vault).returncode == 0
    copy = tmp_path / "Knowledge copy"
    subprocess.run(["cp", "-R", str(vault), str(copy)], check=True)
    (copy / "logs" / "process.log").parent.mkdir(parents=True, exist_ok=True)
    (copy / "logs" / "process.log").write_text("x\n")
    assert run(copy).returncode == 0  # the copy uses the same state folder now
    (vault / "bin").mkdir()
    for name in ("kb-doctor", "kb-lib.sh"):
        (vault / "bin" / name).write_bytes((REPO_ROOT / "bin" / name).read_bytes())
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    r = subprocess.run(["bash", str(vault / "bin" / "kb-doctor")], capture_output=True, text=True, env=env)
    assert "looks like a copy of this vault" in r.stdout


def test_waits_while_another_migration_is_working(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    (vault / "logs" / "update-backup" / "a").mkdir(parents=True)
    (vault / "logs" / "process.log").write_text("x\n")
    assert run(vault).returncode == 0  # creates the id and the state folder
    state = kb_state(vault)
    (vault / "logs" / "update-backup" / "b").mkdir(parents=True)
    lock = state / ".migrate.lock"
    lock.mkdir()
    (lock / "pid").write_text(f"{os.getpid()}\n")  # a live process holds it
    assert run(vault).returncode == 0
    assert (vault / "logs" / "update-backup" / "b").is_dir()
    assert lock.is_dir()
    # A lock left by a process that is gone does not block the next run.
    (lock / "pid").write_text("999999\n")
    assert run(vault).returncode == 0
    assert (state / "update-backup" / "b").is_dir()
    assert not lock.exists()


def test_parallel_migrations_lose_nothing(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    for i in range(30):
        d = vault / "logs" / "update-backup" / f"2026120{i:02d}"
        d.mkdir(parents=True)
        (d / "VERSION").write_text(f"{i}\n")
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    procs = [subprocess.Popen(["bash", str(MIGRATE)], env=env) for _ in range(4)]
    for p in procs:
        assert p.wait() == 0
    assert run(vault).returncode == 0
    state = kb_state(vault)
    got = sorted((d / "VERSION").read_text() for d in (state / "update-backup").iterdir())
    assert got == sorted(f"{i}\n" for i in range(30))


def test_unreadable_log_stays_in_the_vault(tmp_path, kb_state):
    if os.geteuid() == 0:
        import pytest
        pytest.skip("root can read any file")
    vault = make_vault(tmp_path)
    log = vault / "logs" / "process.log"
    log.parent.mkdir()
    log.write_text("old lines\n")
    log.chmod(0)
    try:
        assert run(vault).returncode == 0
        assert log.exists()
        state = kb_state(vault)
        assert not (state / "process.log").exists() or (state / "process.log").read_text() == ""
    finally:
        log.chmod(0o644)
    assert log.read_text() == "old lines\n"
