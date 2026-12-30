"""Cron run marks: each KeyBrain cron line records its last run in the state
folder, and kb cron status / kb doctor report a failed, stalled or never-run
job, also when cron could not open the script."""
import os
import shlex
import subprocess
import time
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
CRON = REPO_ROOT / "bin" / "kb-cron"
DOCTOR = REPO_ROOT / "bin" / "kb-doctor"
MIGRATE = REPO_ROOT / "bin" / "kb-migrate"


def make_vault(tmp_path):
    vault = tmp_path / "Knowledge"
    for d in ("inbox", "wiki", "raw"):
        (vault / d).mkdir(parents=True)
    (vault / "wiki" / "nota.md").write_text("conocimiento\n")
    return vault


def env_for(vault, **extra):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env.update(extra)
    Path(env["KB_CRONTAB_FILE"]).parent.mkdir(parents=True, exist_ok=True)
    return env


def cron(vault, *args, **extra):
    return subprocess.run(["bash", str(CRON), *args], capture_output=True, text=True, env=env_for(vault, **extra))


def doctor(vault):
    return subprocess.run(["bash", str(DOCTOR)], capture_output=True, text=True, env=env_for(vault))


def keybrain_lines(vault):
    text = Path(os.environ["KB_CRONTAB_FILE"]).read_text()
    return [ln for ln in text.splitlines() if "process-inbox.sh" in ln or "kb-dream" in ln]


def run_cron_line(line):
    """Run a crontab line the way cron does: the command after the schedule, with sh."""
    command = line.split(None, 5)[5]
    subprocess.run(["sh", "-c", command], env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"]})


def age(path, seconds):
    t = time.time() - seconds
    os.utime(path, (t, t))


def test_cron_lines_record_each_run(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    r = cron(vault, "print")
    assert r.returncode == 0, r.stderr
    state = kb_state(vault)
    assert f"; echo $? > '{state}/cron-process.last'" in r.stdout
    assert f"; echo $? > '{state}/cron-dream.last'" in r.stdout


def test_install_marks_jobs_as_not_run_yet(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    assert cron(vault, "install").returncode == 0
    state = kb_state(vault)
    assert (state / "cron-process.last").read_text() == "never\n"
    r = cron(vault, "status")
    assert "last run: set up" in r.stdout and "no run yet" in r.stdout


def test_a_script_cron_cannot_open_is_reported(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    (vault / "bin").mkdir()
    script = vault / "bin" / "process-inbox.sh"
    script.write_text("#!/bin/sh\necho hi\n")
    script.chmod(0o644)  # like a vault cron is not allowed to read
    assert cron(vault, "install", "--no-dream").returncode == 0
    run_cron_line(keybrain_lines(vault)[0])
    state = kb_state(vault)
    assert (state / "cron-process.last").read_text().strip() == "126"
    r = doctor(vault)
    assert "process-inbox: last run" in r.stdout and "failed (exit 126)" in r.stdout
    assert "Permission denied" in r.stdout  # the last line of its log
    assert "Cron could not run a command" in r.stdout
    r = cron(vault, "status")
    assert "failed (exit 126)" in r.stdout


def test_a_good_run_then_cron_stopping(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    (vault / "bin").mkdir()
    script = vault / "bin" / "process-inbox.sh"
    script.write_text("#!/bin/sh\necho ok\n")
    script.chmod(0o755)
    assert cron(vault, "install", "--no-dream").returncode == 0
    run_cron_line(keybrain_lines(vault)[0])
    mark = kb_state(vault) / "cron-process.last"
    assert mark.read_text().strip() == "0"
    assert "finished fine" in doctor(vault).stdout
    age(mark, 3 * 3600)  # every 15 min, nothing for 3 hours
    out = doctor(vault).stdout
    assert "cron may have stopped" in out and "should run every 15 min" in out


def test_a_job_that_never_ran(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    assert cron(vault, "install").returncode == 0
    age(kb_state(vault) / "cron-dream.last", 3 * 86400)
    out = doctor(vault).stdout
    assert "kb-dream: cron has not run this job since it was set up 3 days ago" in out


def test_reinstall_keeps_the_last_result(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    assert cron(vault, "install").returncode == 0
    mark = kb_state(vault) / "cron-process.last"
    mark.write_text("0\n")
    assert cron(vault, "install").returncode == 0
    assert mark.read_text() == "0\n"


def test_migration_adds_run_marks_to_existing_lines_once(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    other = "0 9 * * * /usr/bin/backup >> /tmp/backup.log 2>&1"
    crontab.write_text(
        f"*/15 * * * * KB_VAULT='{vault}' '{vault}/bin/process-inbox.sh' >> '/tmp/x/cron-process.log' 2>&1\n"
        f"0 2 * * * KB_VAULT='{vault}' '{vault}/bin/kb-dream' --days 30 >> '/tmp/x/cron-dream.log' 2>&1\n"
        + other + "\n")
    env = env_for(vault)
    r = subprocess.run(["bash", str(MIGRATE), "--interactive"], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    state = kb_state(vault)
    text = crontab.read_text()
    assert text.count(f"; echo $? > '{state}/cron-process.last'") == 1
    assert text.count(f"; echo $? > '{state}/cron-dream.last'") == 1
    assert other in text
    assert (state / "cron-process.last").read_text() == "never\n"
    subprocess.run(["bash", str(MIGRATE), "--interactive"], capture_output=True, text=True, env=env)
    assert crontab.read_text() == text
    assert len(list((state / "crontab-backup").iterdir())) == 1
    assert (vault / "wiki" / "nota.md").read_text() == "conocimiento\n"


def test_old_lines_without_marks_are_explained(tmp_path):
    vault = make_vault(tmp_path)
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    crontab.write_text(f"*/15 * * * * {shlex.quote(str(vault))}/bin/process-inbox.sh\n")
    out = doctor(vault).stdout
    assert "runs are not recorded yet" in out


def test_schedules_and_ages():
    lib = REPO_ROOT / "bin" / "kb-lib.sh"
    def sh(expr):
        return subprocess.run(["bash", "-c", f". {shlex.quote(str(lib))}; {expr}"],
                              capture_output=True, text=True).stdout
    assert sh("kb_cron_interval '*/15 * * * * x'") == "900"
    assert sh("kb_cron_interval '*/08 * * * * x'") == "480"
    assert sh("kb_cron_interval '0 2 * * * x'") == "86400"
    assert sh("kb_cron_interval '5 * * * * x'") == "3600"
    assert sh("kb_cron_interval '@daily x'") == "86400"
    assert sh("kb_cron_interval '0 2 * * 1 x'") == ""
    assert sh("kb_human_age 30; echo; kb_human_age 900; echo; kb_human_age 10800; echo; kb_human_age 259200") \
        == "30 s\n15 min\n3 h\n3 days"


def test_a_run_that_hangs_is_reported_even_though_skips_end_fine(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    assert cron(vault, "install", "--no-dream").returncode == 0
    state = kb_state(vault)
    (state / "cron-process.last").write_text("0\n")  # the skips keep writing 0
    lock = state / ".process-inbox.lock"
    lock.mkdir()
    (lock / "pid").write_text(f"{os.getpid()}\n")
    age(lock, 5 * 3600)
    out = doctor(vault).stdout
    assert "an inbox run has been working for 5 h" in out and "may be stuck" in out
    age(lock, 60)  # a run working for a minute is normal
    assert "finished fine" in doctor(vault).stdout


def test_migration_leaves_other_vaults_lines_alone(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    other_vault = tmp_path / "Other"
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    theirs = f"*/15 * * * * KB_VAULT='{other_vault}' '{other_vault}/bin/process-inbox.sh' >> '/tmp/o.log' 2>&1"
    crontab.write_text(
        f"*/15 * * * * KB_VAULT='{vault}' '{vault}/bin/process-inbox.sh' >> '/tmp/x.log' 2>&1\n" + theirs + "\n")
    env = env_for(vault, KB_VENV="/opt/venv")
    r = subprocess.run(["bash", str(MIGRATE), "--interactive"], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    lines = crontab.read_text().splitlines()
    assert f"'{kb_state(vault)}/cron-process.last'" in lines[0] and "KB_VENV='/opt/venv'" in lines[0]
    assert lines[1] == theirs
