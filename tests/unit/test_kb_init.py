"""kb init: guided setup that asks first and changes only what it shows."""
import importlib.util
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
SCRIPT = REPO_ROOT / "bin" / "kb_init.py"

PROFILE = """# my settings
alias ll='ls -l'

# KeyBrain
export KB_VAULT="/somewhere"
export KB_PROCESS_AGENT="opencode"
export KB_PROCESS_MODEL="old/model"
export PATH="$KB_VAULT/bin:$PATH"
"""


def make_vault(tmp_path):
    vault = tmp_path / "Knowledge"
    (vault / "bin").mkdir(parents=True)
    (vault / "inbox").mkdir()
    shutil.copy(SCRIPT, vault / "bin" / "kb_init.py")
    # Stand-in for the real processor: records the agent and model it got.
    (vault / "bin" / "process-inbox.sh").write_text(
        '#!/usr/bin/env bash\necho "$KB_PROCESS_AGENT ${KB_PROCESS_MODEL:-none}" > "$KB_VAULT/processed.txt"\n')
    return vault


def make_env(tmp_path, vault, profile=PROFILE):
    home = tmp_path / "home"
    home.mkdir()
    if profile is not None:
        (home / ".zshrc").write_text(profile)
    env = {k: v for k, v in os.environ.items() if not k.startswith("KB_")}
    env.update({"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"),
                "KB_VAULT": str(vault), "SHELL": "/bin/zsh"})
    return env, home


def run(env, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                          text=True, env=env, stdin=subprocess.DEVNULL)


def test_without_a_terminal_it_asks_for_yes_and_changes_nothing(tmp_path):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    r = run(env)
    assert r.returncode == 1
    assert "--yes" in r.stdout
    assert (home / ".zshrc").read_text() == PROFILE
    assert not (home / ".config").exists()


def test_yes_saves_agent_model_and_vault_with_backup(tmp_path, kb_state):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    r = run(env, "--agent", "claude", "--model", "anthropic/some-model", "--yes")
    assert r.returncode == 0, r.stdout + r.stderr
    profile = (home / ".zshrc").read_text()
    assert 'export KB_PROCESS_AGENT="claude"' in profile
    assert 'export KB_PROCESS_MODEL="anthropic/some-model"' in profile
    assert "alias ll='ls -l'" in profile and 'export KB_VAULT="/somewhere"' in profile
    assert profile.count("KB_PROCESS_AGENT") == 1
    # The copy goes to this computer's state folder, not to the vault.
    assert not (vault / "logs").exists()
    backups = list((kb_state(vault) / "init-backup").rglob(".zshrc"))
    assert backups and backups[0].read_text() == PROFILE
    assert (home / ".config/keybrain/vault").read_text().strip() == str(vault)
    assert not [p for p in (vault / "inbox").iterdir()]  # no example unless asked


def test_default_model_removes_the_pin(tmp_path):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    assert run(env, "--model", "default", "--yes").returncode == 0
    profile = (home / ".zshrc").read_text()
    assert "KB_PROCESS_MODEL" not in profile
    assert 'export KB_PROCESS_AGENT="opencode"' in profile


def test_default_model_says_to_unset_a_model_the_shell_still_has(tmp_path):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    env["KB_PROCESS_MODEL"] = "old/model"  # exported by the profile in the current shell
    r = run(env, "--model", "default", "--yes")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "unset KB_PROCESS_MODEL" in r.stdout


def test_changing_the_model_does_not_say_unset(tmp_path):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    r = run(env, "--model", "new/model", "--yes")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "unset" not in r.stdout


def test_nothing_to_change(tmp_path):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    (home / ".config/keybrain").mkdir(parents=True)
    (home / ".config/keybrain/vault").write_text(f"{vault}\n")
    r = run(env, "--agent", "opencode", "--model", "old/model", "--yes")
    assert r.returncode == 0
    assert "Nothing to change" in r.stdout
    assert (home / ".zshrc").read_text() == PROFILE
    assert not (vault / "logs").exists()


def test_profile_without_keybrain_lines_gets_a_block(tmp_path):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault, profile="alias g=git\n")
    assert run(env, "--agent", "claude", "--yes").returncode == 0
    assert (home / ".zshrc").read_text() == 'alias g=git\n\n# KeyBrain\nexport KB_PROCESS_AGENT="claude"\n'


def test_example_note_and_processing(tmp_path):
    vault = make_vault(tmp_path)
    env, _ = make_env(tmp_path, vault)
    r = run(env, "--agent", "claude", "--model", "default", "--process-example", "--yes")
    assert r.returncode == 0, r.stdout + r.stderr
    notes = list((vault / "inbox").glob("*-keybrain-example.md"))
    assert len(notes) == 1 and "Example note from kb init" in notes[0].read_text()
    assert (vault / "processed.txt").read_text().strip() == "claude none"


def test_example_without_processing(tmp_path):
    vault = make_vault(tmp_path)
    env, _ = make_env(tmp_path, vault)
    r = run(env, "--example", "--yes")
    assert r.returncode == 0
    assert len(list((vault / "inbox").glob("*-keybrain-example.md"))) == 1
    assert not (vault / "processed.txt").exists()
    assert "kb process" in r.stdout


@pytest.mark.parametrize("args", [["--agent", "codex", "--yes"], ["--model", "a b;rm", "--yes"], ["--bogus"]])
def test_bad_options_change_nothing(tmp_path, args):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    r = run(env, *args)
    assert r.returncode == 2
    assert (home / ".zshrc").read_text() == PROFILE


def load_module():
    spec = importlib.util.spec_from_file_location("kb_init", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def interactive(monkeypatch, env, answers):
    for key in list(os.environ):
        if key.startswith("KB_"):
            monkeypatch.delenv(key)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    replies = iter(answers)
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda _prompt: next(replies))
    monkeypatch.setattr(shutil, "which", lambda _name: None)


def test_interactive_answers(tmp_path, monkeypatch):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    # vault: keep, agent: 2 (claude), model, example: yes, process: no, go ahead: yes
    interactive(monkeypatch, env, ["", "2", "my/model", "y", "n", ""])
    assert load_module().run([]) == 0
    profile = (home / ".zshrc").read_text()
    assert 'export KB_PROCESS_AGENT="claude"' in profile
    assert 'export KB_PROCESS_MODEL="my/model"' in profile
    assert len(list((vault / "inbox").glob("*-keybrain-example.md"))) == 1
    assert not (vault / "processed.txt").exists()


def test_interactive_no_at_the_end_changes_nothing(tmp_path, monkeypatch):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    interactive(monkeypatch, env, ["", "claude", "", "n", "n"])
    assert load_module().run([]) == 0
    assert (home / ".zshrc").read_text() == PROFILE
    assert not (home / ".config").exists()


def test_interactive_other_vault_points_to_installer(tmp_path, monkeypatch, capsys):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    interactive(monkeypatch, env, ["n"])
    assert load_module().run([]) == 0
    assert "--vault-path" in capsys.readouterr().out
    assert (home / ".zshrc").read_text() == PROFILE


def run_kb(env, *args):
    env = dict(env, KB_VENV=str(Path(env["HOME"]) / "no-venv"), KB_UPDATE_SKILLS="false")
    return subprocess.run(["bash", str(REPO_ROOT / "bin" / "kb"), *args], capture_output=True,
                          text=True, env=env, stdin=subprocess.DEVNULL)


def test_kb_init_with_words_is_still_a_note(tmp_path):
    vault = make_vault(tmp_path)
    env, _ = make_env(tmp_path, vault)
    r = run_kb(env, "init", "the", "repo", "notes")
    assert r.returncode == 0, r.stderr
    notes = [p for p in (vault / "inbox").iterdir()]
    assert len(notes) == 1 and notes[0].read_text().strip() == "init the repo notes"


def test_kb_init_runs_setup(tmp_path):
    vault = make_vault(tmp_path)
    env, home = make_env(tmp_path, vault)
    r = run_kb(env, "init", "--agent", "claude", "--yes")
    assert r.returncode == 0, r.stdout + r.stderr
    assert 'export KB_PROCESS_AGENT="claude"' in (home / ".zshrc").read_text()
    assert not list((vault / "inbox").iterdir())
