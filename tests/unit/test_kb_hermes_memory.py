"""kb hermes-memory: asks before turning KeyBrain's Hermes memory on, and undoes it."""
import importlib.util
import os
import subprocess
import sys
import types
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
SCRIPT = REPO_ROOT / "bin" / "kb_hermes_memory.py"

FAKE_HERMES = """#!/usr/bin/env bash
# Records each call and saves memory.provider like `hermes config set` would.
echo "$*" >> "$HERMES_HOME/calls.log"
if [ "$1 $2 $3" = "config set memory.provider" ]; then
  printf 'model: test\\nmemory:\\n  provider: %s\\n' "$4" > "$HERMES_HOME/config.yaml"
fi
"""


def setup_env(tmp_path, provider=None, with_hermes=True):
    hermes_home = tmp_path / ".hermes"
    hermes_home.mkdir()
    if provider is not None:
        (hermes_home / "config.yaml").write_text(
            f"model: test\nmemory:\n  memory_enabled: true\n  provider: {provider}  # chosen\n")
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    if with_hermes:
        hermes = bin_dir / "hermes"
        hermes.write_text(FAKE_HERMES)
        hermes.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("KB_", "HERMES_"))}
    env.update({
        "HOME": str(tmp_path),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "HERMES_HOME": str(hermes_home),
        "KB_VAULT": str(REPO_ROOT),
        "PATH": f"{bin_dir}:/usr/bin:/bin",
    })
    return env, hermes_home


def run(env, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                          text=True, env=env, stdin=subprocess.DEVNULL)


def config_text(tmp_path):
    path = tmp_path / "config" / "keybrain" / "hermes-memory"
    return path.read_text() if path.exists() else ""


def calls(hermes_home):
    log = hermes_home / "calls.log"
    return log.read_text().splitlines() if log.exists() else []


def test_status_is_off_by_default(tmp_path):
    env, _ = setup_env(tmp_path)
    r = run(env)
    assert r.returncode == 0, r.stderr
    assert "KeyBrain switch:  off" in r.stdout
    assert "Active in Hermes: no" in r.stdout


def test_on_asks_and_changes_nothing_without_an_answer(tmp_path):
    env, hermes_home = setup_env(tmp_path)
    r = run(env, "on")
    assert r.returncode == 1
    assert "What it costs" in r.stdout
    assert "Nothing changed" in r.stdout
    assert config_text(tmp_path) == ""
    assert not (hermes_home / "plugins").exists()
    assert calls(hermes_home) == []


def test_on_with_yes_installs_and_selects_it(tmp_path):
    env, hermes_home = setup_env(tmp_path)
    r = run(env, "on", "--yes")
    assert r.returncode == 0, r.stdout + r.stderr
    plugin = hermes_home / "plugins" / "keybrain"
    assert (plugin / "__init__.py").read_text() == (
        REPO_ROOT / "setup/integrations/hermes/memory-provider/keybrain/__init__.py").read_text()
    assert "enabled=on" in config_text(tmp_path)
    assert f"vault={REPO_ROOT}" in config_text(tmp_path)
    assert calls(hermes_home) == ["config set memory.provider keybrain"]
    status = run(env)
    assert "Active in Hermes: yes" in status.stdout


def test_does_not_replace_another_provider_without_asking(tmp_path):
    env, hermes_home = setup_env(tmp_path, provider="honcho")
    r = run(env, "on", "--yes")
    assert r.returncode == 1
    assert "'honcho'" in r.stdout and "--replace" in r.stdout
    assert calls(hermes_home) == []
    assert config_text(tmp_path) == ""


def test_off_gives_hermes_back_its_previous_provider(tmp_path):
    env, hermes_home = setup_env(tmp_path, provider="honcho")
    assert run(env, "on", "--yes", "--replace").returncode == 0
    assert "previous_provider=honcho" in config_text(tmp_path)
    r = run(env, "off")
    assert r.returncode == 0, r.stdout
    assert "enabled=off" in config_text(tmp_path)
    assert calls(hermes_home)[-1] == "config set memory.provider honcho"


def test_off_with_builtin_memory_restores_builtin(tmp_path):
    env, hermes_home = setup_env(tmp_path, provider="")
    assert run(env, "on", "--yes").returncode == 0
    run(env, "off")
    assert calls(hermes_home)[-1] == "config set memory.provider builtin"


def test_off_leaves_hermes_alone_when_keybrain_is_not_selected(tmp_path):
    env, hermes_home = setup_env(tmp_path, provider="honcho")
    r = run(env, "off")
    assert r.returncode == 0
    assert calls(hermes_home) == []


def test_without_hermes_command_says_how_to_finish(tmp_path):
    env, _ = setup_env(tmp_path, with_hermes=False)
    r = run(env, "on", "--yes")
    assert r.returncode == 1
    assert "hermes config set memory.provider keybrain" in r.stdout


def test_leaves_a_foreign_plugin_folder_alone(tmp_path):
    env, hermes_home = setup_env(tmp_path)
    foreign = hermes_home / "plugins" / "keybrain"
    foreign.mkdir(parents=True)
    (foreign / "__init__.py").write_text("something else")
    r = run(env, "on", "--yes")
    assert r.returncode == 1
    assert (foreign / "__init__.py").read_text() == "something else"
    assert calls(hermes_home) == []


def test_interactive_answer_no_keeps_it_off(tmp_path, monkeypatch, capsys):
    env, hermes_home = setup_env(tmp_path)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    spec = importlib.util.spec_from_file_location("kb_hermes_memory", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda _prompt: "n")
    assert module.main(["on"]) == 0
    assert "It stays off" in capsys.readouterr().out
    assert config_text(tmp_path) == ""


def test_kb_routes_hermes_memory(tmp_path):
    env, _ = setup_env(tmp_path)
    env["KB_VENV"] = str(tmp_path / "no-venv")
    env["KB_UPDATE_SKILLS"] = "false"
    r = subprocess.run(["bash", str(REPO_ROOT / "bin" / "kb"), "hermes-memory", "status"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert "KeyBrain switch:  off" in r.stdout
    assert not list((REPO_ROOT / "inbox").glob("*hermes-memory*"))
