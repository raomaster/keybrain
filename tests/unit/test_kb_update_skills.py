"""kb-update-skills refreshes only KeyBrain skills that are already installed."""
import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent


def run(home, *args):
    env = os.environ.copy()
    env["KB_VAULT"] = str(REPO_ROOT)  # setup/ from this checkout is the source
    env["KB_SKILLS_HOME"] = str(home)
    try:
        return subprocess.run(
            ["bash", str(REPO_ROOT / "bin/kb-update-skills"), *args],
            capture_output=True, text=True, env=env,
        )
    finally:
        # The refresh records the version it ran for; keep the checkout clean.
        (REPO_ROOT / "logs" / "skills-version").unlink(missing_ok=True)


def install_old(path, text="old KeyBrain skill, uses kb-search-semantic"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def cleanup_backups():
    backups = REPO_ROOT / "logs" / "skills-backup"
    if backups.exists():
        subprocess.run(["rm", "-rf", str(backups)], check=True)


def test_updates_installed_universal_skill_and_keeps_backup(tmp_path):
    home = tmp_path / "home"
    skill = home / ".claude/skills/keybrain/SKILL.md"
    install_old(skill)
    try:
        result = run(home)
        assert result.returncode == 0, result.stderr
        assert skill.read_text() == (REPO_ROOT / "setup/skills/keybrain/SKILL.md").read_text()
        assert "Updated 1 skill(s)" in result.stdout
        backups = list((REPO_ROOT / "logs/skills-backup").rglob("SKILL.md"))
        assert any(b.read_text().startswith("old KeyBrain skill") for b in backups)
    finally:
        cleanup_backups()


def test_never_installs_into_agents_without_the_skill(tmp_path):
    home = tmp_path / "home"
    (home / ".codex/skills").mkdir(parents=True)
    result = run(home)
    assert result.returncode == 0
    assert not (home / ".codex/skills/keybrain").exists()
    assert "Nothing to update" in result.stdout


def test_leaves_unrelated_skill_with_same_name(tmp_path):
    home = tmp_path / "home"
    skill = home / ".cursor/skills/keybrain/SKILL.md"
    install_old(skill, text="someone else's skill")
    result = run(home)
    assert result.returncode == 0
    assert skill.read_text() == "someone else's skill"
    assert "skip (not a KeyBrain skill)" in result.stdout


def test_updates_hermes_and_openclaw(tmp_path):
    home = tmp_path / "home"
    hermes = home / ".hermes/skills/keybrain/hermes-keybrain/SKILL.md"
    openclaw = home / ".openclaw/workspace/skills/kb-search/SKILL.md"
    install_old(hermes)
    install_old(openclaw)
    try:
        result = run(home)
        assert result.returncode == 0, result.stderr
        assert hermes.read_text() == (REPO_ROOT / "setup/integrations/hermes/hermes-keybrain/SKILL.md").read_text()
        assert openclaw.read_text() == (REPO_ROOT / "setup/skills/kb-search/skill.md").read_text()
        # Compare real names: macOS file systems ignore case in exists().
        assert sorted(f.name for f in openclaw.parent.iterdir()).count("skill.md") == 0
        assert "SKILL.md" in [f.name for f in openclaw.parent.iterdir()]
        # OpenClaw skills that were never installed stay absent.
        assert not (home / ".openclaw/workspace/skills/kb-add").exists()
    finally:
        cleanup_backups()


def test_dry_run_changes_nothing(tmp_path):
    home = tmp_path / "home"
    skill = home / ".gemini/skills/keybrain/SKILL.md"
    install_old(skill)
    result = run(home, "--dry-run")
    assert result.returncode == 0
    assert "would update" in result.stdout
    assert skill.read_text().startswith("old KeyBrain skill")


def test_kb_update_skills_subcommand(tmp_path):
    home = tmp_path / "home"
    env = os.environ.copy()
    env["KB_VAULT"] = str(REPO_ROOT)
    env["KB_SKILLS_HOME"] = str(home)
    result = subprocess.run(["bash", str(REPO_ROOT / "bin/kb"), "update-skills", "--dry-run"],
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0
    assert "Refreshing installed KeyBrain skills" in result.stdout


def test_updates_legacy_claude_commands_from_03x(tmp_path):
    # KeyBrain 0.3.x copied its skills to ~/.claude/commands/kb-*/skill.md.
    home = tmp_path / "home"
    command = home / ".claude/commands/kb-search/skill.md"
    install_old(command)
    try:
        result = run(home)
        assert result.returncode == 0, result.stderr
        assert command.read_text() == (REPO_ROOT / "setup/skills/kb-search/skill.md").read_text()
        assert "updated:" in result.stdout and ".claude/commands/kb-search" in result.stdout
        # Keeps the 0.3.x file name (skill.md), so no second copy appears.
        assert sorted(f.name for f in command.parent.iterdir()) == ["skill.md"]
    finally:
        cleanup_backups()


def test_legacy_commands_never_installed_or_overwritten_when_foreign(tmp_path):
    home = tmp_path / "home"
    (home / ".claude/commands").mkdir(parents=True)
    foreign = home / ".claude/commands/kb-add/skill.md"
    install_old(foreign, text="my own kb-add command")
    result = run(home)
    assert result.returncode == 0
    assert foreign.read_text() == "my own kb-add command"
    assert not (home / ".claude/commands/kb-search").exists()
