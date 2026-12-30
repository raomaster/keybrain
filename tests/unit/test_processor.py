"""One computer processes a vault that syncs between computers, and kb
processes the inbox in the background where cron can't reach the vault."""
import os
import subprocess
import time
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
BIN = REPO_ROOT / "bin"


def make_vault(tmp_path, files=0):
    vault = tmp_path / "Knowledge"
    for d in ("inbox", "wiki", "raw", "bin"):
        (vault / d).mkdir(parents=True)
    (vault / "CLAUDE.md").write_text("# rules\n")
    (vault / "wiki" / "nota.md").write_text("conocimiento\n")
    for name in ("process-inbox.sh", "kb-lib.sh", "kb-processor", "kb-migrate", "kb-cron", "kb-doctor"):
        (vault / "bin" / name).write_bytes((BIN / name).read_bytes())
        (vault / "bin" / name).chmod(0o755)
    for i in range(files):
        (vault / "inbox" / f"2026-{i:03d}.md").write_text(f"nota {i}\n")
    return vault


def fake_agent(tmp_path):
    """An opencode that records its prompt and deletes the files it was given."""
    fake = tmp_path / "fakebin"
    fake.mkdir()
    log = tmp_path / "prompt.txt"
    (fake / "opencode").write_text(
        "#!/usr/bin/env bash\n"
        "[ \"$1\" = run ] && [ \"$2\" = --help ] && exit 0\n"
        f"printf '%s\\n' \"${{@: -1}}\" > '{log}'\n"
        "if grep -q '^- inbox/' <<<\"${@: -1}\"; then\n"
        "  grep '^- inbox/' <<<\"${@: -1}\" | sed 's/^- //' | while read -r f; do rm -f \"$KB_VAULT/$f\"; done\n"
        "else find \"$KB_VAULT/inbox\" -type f ! -name .gitkeep -delete; fi\n")
    (fake / "opencode").chmod(0o755)
    return fake, log


def env_for(vault, fake=None, **extra):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_VENV"] = str(vault / "novenv")
    if fake:
        env["PATH"] = f"{fake}:{env['PATH']}"
    env.update(extra)
    return env


def process(vault, fake, **extra):
    return subprocess.run(["bash", str(vault / "bin" / "process-inbox.sh")],
                          capture_output=True, text=True, env=env_for(vault, fake, **extra))


def other_computer(tmp_path):
    """Environment of a second computer that shares the vault."""
    base = tmp_path / "_other"
    return {"KB_STATE_HOME": str(base / "state"), "XDG_DATA_HOME": str(base / "data"),
            "XDG_CONFIG_HOME": str(base / "config")}


def test_first_computer_with_files_takes_the_inbox(tmp_path, kb_state):
    vault = make_vault(tmp_path, files=2)
    fake, _ = fake_agent(tmp_path)
    r = process(vault, fake)
    assert r.returncode == 0, r.stderr
    text = (vault / ".keybrain" / "processor").read_text()
    assert "id=" in text and "name=" in text
    assert not list((vault / "inbox").glob("*.md"))
    assert (vault / "wiki" / "nota.md").read_text() == "conocimiento\n"


def test_empty_inbox_does_not_take_the_role(tmp_path):
    vault = make_vault(tmp_path)
    fake, _ = fake_agent(tmp_path)
    assert process(vault, fake).returncode == 0
    assert not (vault / ".keybrain" / "processor").exists()


def test_other_computer_leaves_the_inbox_alone(tmp_path, kb_state):
    vault = make_vault(tmp_path, files=1)
    fake, prompt = fake_agent(tmp_path)
    assert process(vault, fake).returncode == 0
    (vault / "inbox" / "nueva.md").write_text("otra\n")
    prompt.unlink()
    r = process(vault, fake, **other_computer(tmp_path))
    assert r.returncode == 0
    assert not prompt.exists()
    assert (vault / "inbox" / "nueva.md").exists()
    # It can still be told to process just this once.
    r = process(vault, fake, KB_PROCESS_FORCE="true", **other_computer(tmp_path))
    assert r.returncode == 0 and prompt.exists()
    assert not (vault / "inbox" / "nueva.md").exists()


def test_kb_processor_here_moves_the_role(tmp_path):
    vault = make_vault(tmp_path, files=1)
    fake, _ = fake_agent(tmp_path)
    process(vault, fake)
    other = other_computer(tmp_path)

    def run(*a, **e):
        return subprocess.run(["bash", str(vault / "bin" / "kb-processor"), *a],
                              capture_output=True, text=True, env=env_for(vault, **e))

    assert "leaves the inbox to it" in run(**other).stdout
    r = run("here", **other)
    assert r.returncode == 0 and "now processes" in r.stdout
    assert "this computer" in run(**other).stdout
    assert "leaves the inbox to it" in run().stdout


def test_batch_takes_the_oldest_files_and_leaves_the_rest(tmp_path, kb_state):
    vault = make_vault(tmp_path, files=5)
    fake, prompt = fake_agent(tmp_path)
    r = process(vault, fake, KB_PROCESS_BATCH="2")
    assert r.returncode == 0, r.stderr
    left = sorted(p.name for p in (vault / "inbox").glob("*.md"))
    assert left == ["2026-002.md", "2026-003.md", "2026-004.md"]
    assert "- inbox/2026-000.md" in prompt.read_text()
    log = (kb_state(vault) / "process.log").read_text()
    assert "batch of 2; 3 wait for the next run" in log
    copies = list((kb_state(vault) / "inbox-archive").rglob("*.md"))
    assert len(copies) == 2


def test_batch_larger_than_inbox_changes_nothing(tmp_path, kb_state):
    vault = make_vault(tmp_path, files=2)
    fake, prompt = fake_agent(tmp_path)
    assert process(vault, fake, KB_PROCESS_BATCH="20").returncode == 0
    assert "- inbox/" not in prompt.read_text()
    assert not list((vault / "inbox").glob("*.md"))


def lib(vault, script, **extra):
    return subprocess.run(["bash", "-c", f". '{BIN / 'kb-lib.sh'}'; {script}"],
                          capture_output=True, text=True, env=env_for(vault, **extra))


def cron_line(vault, mark):
    return (f"*/15 * * * * KB_VAULT='{vault}' '{vault}/bin/process-inbox.sh' >> '/tmp/x.log' 2>&1; "
            f"echo $? > '{mark}'")


def test_background_only_where_cron_cannot_run(tmp_path, kb_state):
    vault = make_vault(tmp_path, files=1)
    mark = tmp_path / "cron-process.last"
    line = cron_line(vault, mark)
    check = f"kb_background_reason '{vault}' \"$LINE\""
    mark.write_text("0\n")
    assert lib(vault, check, LINE=line).returncode == 1  # cron works
    mark.write_text("126\n")
    r = lib(vault, check, LINE=line)
    assert r.returncode == 0 and "cron can't run" in r.stdout
    assert lib(vault, check, LINE=line, KB_BACKGROUND_PROCESS="false").returncode == 1
    assert lib(vault, check, LINE="").returncode == 1  # no cron line: no automatic processing
    mark.write_text("never\n")
    assert lib(vault, check, LINE=line).returncode == 1  # set up a minute ago
    t = time.time() - 3 * 3600
    os.utime(mark, (t, t))
    assert lib(vault, check, LINE=line).returncode == 0


def test_background_waits_fifteen_minutes(tmp_path):
    state = tmp_path / "st"
    state.mkdir()
    due = f"kb_background_due '{state}'"
    vault = make_vault(tmp_path)
    assert lib(vault, due).returncode == 0
    assert lib(vault, due).returncode == 1
    t = time.time() - 16 * 60
    os.utime(state / "background.last", (t, t))
    assert lib(vault, due).returncode == 0


def test_finds_this_vaults_cron_line(tmp_path):
    vault = make_vault(tmp_path)
    other = tmp_path / "Other"
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    mine = cron_line(vault, tmp_path / "a.last")
    crontab.write_text(cron_line(other, tmp_path / "b.last") + "\n" + mine + "\n")
    assert lib(vault, f"kb_process_cron_line '{vault}'").stdout == mine


def kb_in_terminal(vault, fake, *args, **extra):
    """Run kb with stderr on a terminal, as when typed by hand. The terminal is
    read while kb runs and kept open until then: macOS drops what is still
    unread once the last writer closes it."""
    import pty
    import select
    master, slave = pty.openpty()
    (vault / "bin" / "kb").write_bytes((BIN / "kb").read_bytes())
    proc = subprocess.Popen(["bash", str(vault / "bin" / "kb"), *args], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=slave, env=env_for(vault, fake, **extra))
    err = b""
    try:
        while True:
            ready, _, _ = select.select([master], [], [], 0.1)
            if ready:
                try:
                    err += os.read(master, 4096)
                except OSError:
                    break
            elif proc.poll() is not None:
                break
        out = proc.stdout.read()
        proc.wait()
    finally:
        os.close(slave)
        os.close(master)
    return subprocess.CompletedProcess(proc.args, proc.returncode, out.decode(), ""), err.decode()


def wait_for(cond, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.2)
    return False


def test_kb_processes_in_the_background_where_cron_cannot(tmp_path, kb_state):
    vault = make_vault(tmp_path, files=1)
    fake, prompt = fake_agent(tmp_path)
    state = kb_state(vault) if (vault / ".keybrain" / "id").exists() else None
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    mark = tmp_path / "cron-process.last"
    mark.write_text("126\n")
    crontab.write_text(cron_line(vault, mark) + "\n")
    r, err = kb_in_terminal(vault, fake, "una idea")
    assert r.returncode == 0, err
    assert "processing the inbox in the background" in err
    assert wait_for(lambda: not list((vault / "inbox").glob("*.md")))
    state = kb_state(vault)
    assert (state / "background.log").exists()
    # A second kb right away doesn't start another run.
    (vault / "inbox" / "otra.md").write_text("x\n")
    r, err = kb_in_terminal(vault, fake, "status")
    assert "background" not in err
    assert (vault / "wiki" / "nota.md").read_text() == "conocimiento\n"


def test_kb_does_nothing_in_the_background_where_cron_works(tmp_path, kb_state):
    vault = make_vault(tmp_path, files=1)
    fake, prompt = fake_agent(tmp_path)
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    mark = tmp_path / "cron-process.last"
    mark.write_text("0\n")
    crontab.write_text(cron_line(vault, mark) + "\n")
    r, err = kb_in_terminal(vault, fake, "status")
    assert "background" not in err
    time.sleep(1)
    assert not prompt.exists()


def test_kb_process_on_another_computer_explains(tmp_path):
    vault = make_vault(tmp_path, files=1)
    fake, _ = fake_agent(tmp_path)
    process(vault, fake)
    (vault / "inbox" / "nueva.md").write_text("x\n")
    (vault / "bin" / "kb").write_bytes((BIN / "kb").read_bytes())
    r = subprocess.run(["bash", str(vault / "bin" / "kb"), "process"], capture_output=True, text=True,
                       env=env_for(vault, fake, **other_computer(tmp_path)))
    assert r.returncode == 1
    assert "kb process --here" in r.stderr and "kb processor here" in r.stderr
    assert (vault / "inbox" / "nueva.md").exists()


def test_saving_the_first_note_starts_the_background_run(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    fake, prompt = fake_agent(tmp_path)
    crontab = Path(os.environ["KB_CRONTAB_FILE"])
    crontab.parent.mkdir(parents=True, exist_ok=True)
    mark = tmp_path / "cron-process.last"
    mark.write_text("126\n")
    crontab.write_text(cron_line(vault, mark) + "\n")
    r, err = kb_in_terminal(vault, fake, "la primera idea")
    assert r.returncode == 0, err
    assert "processing the inbox in the background" in err
    assert wait_for(lambda: prompt.exists())


def test_migration_lets_git_keep_the_processor_file(tmp_path):
    vault = make_vault(tmp_path)
    (vault / ".gitignore").write_text("logs/\n# Vault id\n.keybrain/\n.env\n")
    r = subprocess.run(["bash", str(vault / "bin" / "kb-migrate")], capture_output=True, text=True,
                       env=env_for(vault))
    assert r.returncode == 0, r.stderr
    text = (vault / ".gitignore").read_text()
    assert text == "logs/\n# Vault id\n.keybrain/*\n!.keybrain/processor\n.env\n"
    subprocess.run(["git", "init", "-q"], cwd=vault)
    (vault / ".keybrain").mkdir(exist_ok=True)
    (vault / ".keybrain" / "processor").write_text("id=x\n")
    (vault / ".keybrain" / "id").write_text("abcd1234\n")
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", ".keybrain"],
                            cwd=vault, capture_output=True, text=True).stdout
    assert ".keybrain/processor" in status and ".keybrain/id" not in status
    # A second run changes nothing.
    subprocess.run(["bash", str(vault / "bin" / "kb-migrate")], env=env_for(vault))
    assert (vault / ".gitignore").read_text() == text
