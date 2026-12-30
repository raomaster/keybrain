"""After `kb update` brings a new requirements.txt, the first kb command installs
it once in KeyBrain's venv, so no manual pip step is needed; kb doctor names
the command that fixes each problem, and kb doctor --fix repairs the venv."""
import os
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent

# A stand-in for the venv's Python: records each call and, for
# "-m pip install ... -r FILE", succeeds unless KB_TEST_PIP_FAIL is set.
FAKE_PYTHON = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$KB_TEST_RECORD"
if [ "$1" = "-c" ]; then
  [ -f "$KB_TEST_RECORD.chromadb" ] && exit 0
  exit 1
fi
if [ "$1 $2 $3" = "-m pip install" ]; then
  [ -n "${KB_TEST_PIP_FAIL:-}" ] && { echo "pip: no network" >&2; exit 1; }
  : > "$KB_TEST_RECORD.chromadb"
  exit 0
fi
exit 0
"""


def make_vault(tmp_path, with_venv=True):
    vault = tmp_path / "Knowledge"
    (vault / "inbox").mkdir(parents=True)
    (vault / "bin").mkdir()
    for name in ("kb-lib.sh", "kb-doctor"):
        shutil.copy(REPO_ROOT / "bin" / name, vault / "bin" / name)
    (vault / "requirements.txt").write_text("chromadb>=1.5.9\n")
    (vault / "CLAUDE.md").write_text("# KeyBrain\n")
    venv = tmp_path / "venv"
    if with_venv:
        (venv / "bin").mkdir(parents=True)
        py = venv / "bin" / "python3"
        py.write_text(FAKE_PYTHON)
        py.chmod(0o755)
    return vault, venv


def env_for(tmp_path, vault, venv, **extra):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    env = {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "KB_VAULT": str(vault),
        "KB_VENV": str(venv),
        "KB_CHROMADB": str(tmp_path / "chroma"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "KB_TEST_RECORD": str(tmp_path / "calls"),
        "KB_MIGRATE": "false",
        "KB_UPDATE_SKILLS": "false",
        "KB_BACKGROUND_PROCESS": "false",
        "LANG": "en_US.UTF-8",
    }
    env.update(extra)
    return env


def sync(vault, venv, env, *flags):
    cmd = f'. "{vault}/bin/kb-lib.sh" && kb_deps_sync "{vault}" "{venv}" {" ".join(flags)}'
    return subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, env=env)


def pip_calls(tmp_path):
    record = tmp_path / "calls"
    if not record.exists():
        return []
    return [line for line in record.read_text().splitlines() if line.startswith("-m pip install")]


def test_installs_once_then_only_when_requirements_change(tmp_path):
    vault, venv = make_vault(tmp_path)
    env = env_for(tmp_path, vault, venv)
    first = sync(vault, venv, env, "--if-needed")
    assert first.returncode == 0, first.stderr
    assert "installing KeyBrain's Python parts" in first.stderr
    assert len(pip_calls(tmp_path)) == 1
    assert pip_calls(tmp_path)[0].endswith(f"-r {vault}/requirements.txt")

    again = sync(vault, venv, env, "--if-needed")
    assert again.returncode == 0
    assert again.stderr == ""
    assert len(pip_calls(tmp_path)) == 1

    (vault / "requirements.txt").write_text("chromadb>=1.5.9\ntokenizers<1\n")
    sync(vault, venv, env, "--if-needed")
    assert len(pip_calls(tmp_path)) == 2


def test_failure_names_the_fix_and_is_not_retried_on_every_command(tmp_path):
    vault, venv = make_vault(tmp_path)
    env = env_for(tmp_path, vault, venv, KB_TEST_PIP_FAIL="1")
    failed = sync(vault, venv, env, "--if-needed")
    assert failed.returncode == 1
    assert "Fix: kb doctor --fix" in failed.stderr
    assert len(pip_calls(tmp_path)) == 1

    quiet = sync(vault, venv, env, "--if-needed")
    assert quiet.returncode == 0 and quiet.stderr == ""
    assert len(pip_calls(tmp_path)) == 1

    env.pop("KB_TEST_PIP_FAIL")
    forced = sync(vault, venv, env)
    assert forced.returncode == 0, forced.stderr
    assert len(pip_calls(tmp_path)) == 2
    assert sync(vault, venv, env, "--if-needed").stderr == ""


def test_never_installs_into_the_system_python_or_when_turned_off(tmp_path):
    vault, venv = make_vault(tmp_path, with_venv=False)
    env = env_for(tmp_path, vault, venv)
    result = sync(vault, venv, env, "--if-needed")
    assert result.returncode == 0 and result.stderr == ""

    vault2, venv2 = make_vault(tmp_path / "b")
    env2 = env_for(tmp_path / "b", vault2, venv2, KB_DEPS_SYNC="false")
    assert sync(vault2, venv2, env2, "--if-needed").stderr == ""
    assert pip_calls(tmp_path / "b") == []


def run_kb(args, vault, env):
    return subprocess.run(["bash", str(REPO_ROOT / "bin/kb")] + args,
                          capture_output=True, text=True, env=env, cwd=str(vault))


def test_first_kb_command_after_an_update_installs_them(tmp_path):
    vault, venv = make_vault(tmp_path)
    env = env_for(tmp_path, vault, venv)
    result = run_kb(["a note"], vault, env)
    assert result.returncode == 0, result.stderr
    assert len(pip_calls(tmp_path)) == 1
    run_kb(["another note"], vault, env)
    assert len(pip_calls(tmp_path)) == 1


def test_kb_doctor_only_looks(tmp_path):
    vault, venv = make_vault(tmp_path)
    env = env_for(tmp_path, vault, venv)
    result = subprocess.run(["bash", str(vault / "bin/kb-doctor")],
                            capture_output=True, text=True, env=env)
    assert pip_calls(tmp_path) == []
    assert "Python parts may be older than this version" in result.stdout
    assert "Fix: kb doctor --fix" in result.stdout
    assert "Fix: kb index" in result.stdout
    assert "To repair everything that is safe to repair at once: kb doctor --fix" in result.stdout


def test_kb_doctor_fix_creates_the_venv_and_installs(tmp_path):
    vault, venv = make_vault(tmp_path, with_venv=False)
    # A python3 on PATH whose "-m venv DIR" creates DIR with the fake Python.
    tools = tmp_path / "tools"
    tools.mkdir()
    fake_venv_maker = tools / "python3"
    fake_venv_maker.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1 $2" = "-m venv" ]; then mkdir -p "$3/bin"; '
        f'cp "{tmp_path}/fake-py" "$3/bin/python3"; exit 0; fi\nexit 1\n'
    )
    fake_venv_maker.chmod(0o755)
    shutil.copy(fake_venv_maker, tools / "python3.12")
    (tmp_path / "fake-py").write_text(FAKE_PYTHON)
    (tmp_path / "fake-py").chmod(0o755)
    env = env_for(tmp_path, vault, venv, PATH=f"{tools}:{os.environ['PATH']}")
    result = subprocess.run(["bash", str(vault / "bin/kb-doctor"), "--fix"],
                            capture_output=True, text=True, env=env)
    assert "[FIXED] created KeyBrain's Python environment" in result.stdout, result.stdout
    assert "[FIXED] installed KeyBrain's Python parts" in result.stdout
    assert (venv / "bin/python3").exists()
    assert len(pip_calls(tmp_path)) == 1
    assert "Python parts match this version's requirements.txt" in result.stdout


def test_search_without_chromadb_says_how_to_fix_it(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    blocker = tmp_path / "block"
    blocker.mkdir()
    (blocker / "chromadb.py").write_text("raise ImportError('no chromadb here')\n")
    env = os.environ.copy()
    env.update({"KB_VAULT": str(vault), "PYTHONPATH": str(blocker)})
    for script in ("kb-search-semantic.py", "kb-index.py"):
        args = ["anything"] if script.startswith("kb-search") else []
        result = subprocess.run(["python3", str(REPO_ROOT / "bin" / script)] + args,
                                capture_output=True, text=True, env=env)
        assert result.returncode == 1, (script, result.stderr)
        assert "Fix: kb doctor --fix" in result.stderr, (script, result.stderr)
        assert "Traceback" not in result.stderr


def test_another_venv_gets_its_own_install(tmp_path):
    vault, venv = make_vault(tmp_path)
    env = env_for(tmp_path, vault, venv)
    assert sync(vault, venv, env, "--if-needed").returncode == 0
    other = tmp_path / "other-venv"
    (other / "bin").mkdir(parents=True)
    shutil.copy(venv / "bin" / "python3", other / "bin" / "python3")
    assert sync(vault, other, env, "--if-needed").returncode == 0
    assert len(pip_calls(tmp_path)) == 2
    assert sync(vault, other, env, "--if-needed").returncode == 0
    assert len(pip_calls(tmp_path)) == 2


def test_kb_doctor_creates_no_state_for_a_new_vault(tmp_path):
    vault, venv = make_vault(tmp_path)
    env = env_for(tmp_path, vault, venv)
    subprocess.run(["bash", str(vault / "bin" / "kb-doctor")], capture_output=True, text=True, env=env)
    assert not (vault / ".keybrain" / "id").exists()
    assert not (tmp_path / "home" / ".local/share/keybrain").exists()
    assert pip_calls(tmp_path) == []
