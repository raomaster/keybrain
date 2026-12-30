"""An update from 0.4.1 must need nothing but `kb update`.

0.4.1's own updater performs that update: it replaces bin/ and the other
framework files and writes VERSION, and nothing else. These tests copy the
files the way it does and check that the rest happens on its own.
"""
import os
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
OLD_UPDATER_ITEMS = ["bin", "setup", "templates", "CLAUDE.md", "README.md",
                     "INSTALL-PROMPT.md", "CONTRIBUTING.md", "CHANGELOG.md", "requirements.txt"]


def old_041_vault(tmp_path):
    """A vault as 0.4.1 left it, with a Windows wrapper the installer wrote."""
    vault = tmp_path / "Knowledge"
    for name in ("inbox", "raw", "wiki", "logs"):
        (vault / name).mkdir(parents=True)
    (vault / "bin").mkdir()
    (vault / "bin" / "kb.ps1").write_text("installer wrapper\n")
    (vault / "VERSION").write_text("0.4.1\n")
    return vault


def update_like_041(vault):
    """What 0.4.1's kb-update does after downloading the new release."""
    for item in OLD_UPDATER_ITEMS:
        src = REPO_ROOT / item
        if src.exists():
            target = vault / item
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
            if src.is_dir():
                shutil.copytree(src, target)
            else:
                shutil.copy(src, target)
    (vault / "VERSION").write_text((REPO_ROOT / "VERSION").read_text().strip() + "\n")


def installed_skill(home):
    skill = home / ".claude" / "skills" / "keybrain" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("old KeyBrain skill, uses kb-search-semantic\n")
    return skill


def env_for(vault, home, **extra):
    env = {k: v for k, v in os.environ.items() if k != "KB_UPDATE_SKILLS"}
    env.update(KB_VAULT=str(vault), KB_SKILLS_HOME=str(home), HOME=str(home))
    env.update(extra)
    return env


def test_windows_wrapper_comes_back_after_041_update(tmp_path):
    vault = old_041_vault(tmp_path)
    update_like_041(vault)
    wrapper = vault / "bin" / "kb.ps1"
    assert wrapper.exists()
    text = wrapper.read_text(encoding="ascii")  # Windows PowerShell 5.1 misreads non-ASCII
    assert "param([string]$Command" in text
    assert "Split-Path -Parent $PSScriptRoot" in text  # finds the vault without the installer


def test_first_kb_command_after_041_update_refreshes_skills_once(tmp_path, kb_state):
    vault = old_041_vault(tmp_path)
    home = tmp_path / "home"
    skill = installed_skill(home)
    update_like_041(vault)
    env = env_for(vault, home)

    first = subprocess.run(["bash", str(vault / "bin" / "kb"), "status"],
                           capture_output=True, text=True, env=env)
    assert first.returncode == 0, first.stderr
    assert skill.read_text() == (REPO_ROOT / "setup/skills/keybrain/SKILL.md").read_text()
    assert "updating the skills in your agents once" in first.stderr
    assert "skills" not in first.stdout.lower()  # normal output stays clean
    version = (REPO_ROOT / "VERSION").read_text().strip()
    assert (kb_state(vault) / "skills-version").read_text().strip() == version

    skill.write_text("old KeyBrain skill, uses kb-search-semantic\n")
    second = subprocess.run(["bash", str(vault / "bin" / "kb"), "status"],
                            capture_output=True, text=True, env=env)
    assert second.stderr == ""
    assert skill.read_text().startswith("old KeyBrain skill")  # only once per version


def test_inbox_job_refreshes_skills_when_nobody_ran_kb(tmp_path, kb_state):
    vault = old_041_vault(tmp_path)
    home = tmp_path / "home"
    skill = installed_skill(home)
    update_like_041(vault)
    result = subprocess.run(["bash", str(vault / "bin" / "process-inbox.sh")],
                            capture_output=True, text=True, env=env_for(vault, home))
    assert result.returncode == 0, result.stderr
    assert skill.read_text() == (REPO_ROOT / "setup/skills/keybrain/SKILL.md").read_text()
    log = (kb_state(vault) / "process.log").read_text()
    assert "updating the skills in your agents once" in log


def test_skill_refresh_can_be_turned_off(tmp_path):
    vault = old_041_vault(tmp_path)
    home = tmp_path / "home"
    skill = installed_skill(home)
    update_like_041(vault)
    result = subprocess.run(["bash", str(vault / "bin" / "kb"), "status"],
                            capture_output=True, text=True,
                            env=env_for(vault, home, KB_UPDATE_SKILLS="false"))
    assert result.returncode == 0
    assert skill.read_text().startswith("old KeyBrain skill")
    assert not (vault / "logs" / "skills-version").exists()
    assert not list(vault.parent.rglob("skills-version"))


def test_vault_without_version_file_is_left_alone(tmp_path):
    vault = old_041_vault(tmp_path)
    home = tmp_path / "home"
    skill = installed_skill(home)
    update_like_041(vault)
    (vault / "VERSION").unlink()
    result = subprocess.run(["bash", str(vault / "bin" / "kb-update-skills"), "--if-needed"],
                            capture_output=True, text=True, env=env_for(vault, home))
    assert result.returncode == 0
    assert result.stdout == ""
    assert skill.read_text().startswith("old KeyBrain skill")
