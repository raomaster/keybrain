"""kb obsidian puts KeyBrain's plugin in Obsidian: installed once where Obsidian
is used, refreshed by kb update, and never turned back on or reinstalled after
the user turned it off or removed it. Its settings (data.json) are kept."""
import json
import os
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
PLUGIN = REPO_ROOT / "setup" / "obsidian-plugin"


def make_vault(tmp_path, obsidian=True):
    vault = tmp_path / "Knowledge"
    (vault / "bin").mkdir(parents=True)
    for name in ("kb-lib.sh", "kb-obsidian"):
        shutil.copy(REPO_ROOT / "bin" / name, vault / "bin" / name)
    shutil.copytree(PLUGIN, vault / "setup" / "obsidian-plugin")
    if obsidian:
        (vault / ".obsidian").mkdir()
    return vault


def env_for(tmp_path, vault, **extra):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    env = {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "KB_VAULT": str(vault),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "LANG": "en_US.UTF-8",
    }
    env.update(extra)
    return env


def kbo(vault, env, *args):
    return subprocess.run(["bash", str(vault / "bin" / "kb-obsidian"), *args],
                          capture_output=True, text=True, env=env)


def plugins(vault):
    return json.loads((vault / ".obsidian" / "community-plugins.json").read_text())


def dest(vault):
    return vault / ".obsidian" / "plugins" / "keybrain"


def bump_version(vault, version):
    manifest = vault / "setup" / "obsidian-plugin" / "manifest.json"
    data = json.loads(manifest.read_text())
    data["version"] = version
    manifest.write_text(json.dumps(data))
    (vault / "setup" / "obsidian-plugin" / "main.js").write_text(f"// {version}\n")


def test_install_keeps_other_plugins_and_settings(tmp_path):
    vault = make_vault(tmp_path)
    (vault / ".obsidian" / "community-plugins.json").write_text('["dataview", "calendar"]')
    dest(vault).mkdir(parents=True)
    (dest(vault) / "data.json").write_text('{"results": 3}')
    result = kbo(vault, env_for(tmp_path, vault), "install")
    assert result.returncode == 0, result.stderr
    assert plugins(vault) == ["dataview", "calendar", "keybrain"]
    for name in ("main.js", "manifest.json", "styles.css"):
        assert (dest(vault) / name).read_bytes() == (PLUGIN / name).read_bytes()
    assert (dest(vault) / "data.json").read_text() == '{"results": 3}'
    assert "Community plugins" in result.stdout


def test_install_leaves_an_unreadable_list_alone(tmp_path):
    vault = make_vault(tmp_path)
    (vault / ".obsidian" / "community-plugins.json").write_text("{broken")
    result = kbo(vault, env_for(tmp_path, vault), "install")
    assert result.returncode == 0
    assert (vault / ".obsidian" / "community-plugins.json").read_text() == "{broken"
    assert "Community plugins" in result.stderr


def test_kb_update_adds_it_once_where_obsidian_is_used(tmp_path):
    vault = make_vault(tmp_path)
    env = env_for(tmp_path, vault)
    first = kbo(vault, env, "--if-needed")
    assert first.returncode == 0
    assert plugins(vault) == ["keybrain"]
    assert "added the KeyBrain plugin" in first.stderr
    second = kbo(vault, env, "--if-needed")
    assert second.stderr == ""


def test_kb_update_skips_vaults_obsidian_never_opened_or_when_turned_off(tmp_path):
    vault = make_vault(tmp_path, obsidian=False)
    assert kbo(vault, env_for(tmp_path, vault), "--if-needed").returncode == 0
    assert not (vault / ".obsidian").exists()
    other = make_vault(tmp_path / "b")
    assert kbo(other, env_for(tmp_path, other, KB_OBSIDIAN_PLUGIN="false"), "--if-needed").returncode == 0
    assert not dest(other).exists()


def test_new_version_refreshes_files_but_never_turns_it_back_on(tmp_path):
    vault = make_vault(tmp_path)
    env = env_for(tmp_path, vault)
    kbo(vault, env, "--if-needed")
    # The user turns it off in Obsidian.
    (vault / ".obsidian" / "community-plugins.json").write_text('["dataview"]')
    bump_version(vault, "9.9.9")
    result = kbo(vault, env, "--if-needed")
    assert "updated the KeyBrain plugin for Obsidian to 9.9.9" in result.stderr
    assert (dest(vault) / "main.js").read_text() == "// 9.9.9\n"
    assert plugins(vault) == ["dataview"]


def test_never_reinstalls_after_remove(tmp_path):
    vault = make_vault(tmp_path)
    env = env_for(tmp_path, vault)
    kbo(vault, env, "install")
    (dest(vault) / "data.json").write_text("{}")
    result = kbo(vault, env, "remove")
    assert result.returncode == 0
    assert plugins(vault) == []
    assert not (dest(vault) / "main.js").exists()
    assert (dest(vault) / "data.json").exists()
    bump_version(vault, "9.9.9")
    kbo(vault, env, "--if-needed")
    assert not (dest(vault) / "main.js").exists()
    assert plugins(vault) == []


def test_deleting_the_folder_by_hand_counts_as_removed(tmp_path):
    vault = make_vault(tmp_path)
    env = env_for(tmp_path, vault)
    kbo(vault, env, "--if-needed")
    shutil.rmtree(dest(vault))
    bump_version(vault, "9.9.9")
    kbo(vault, env, "--if-needed")
    assert not dest(vault).exists()


def test_status_says_what_to_do(tmp_path):
    vault = make_vault(tmp_path)
    env = env_for(tmp_path, vault)
    assert "Fix: kb obsidian install" in kbo(vault, env).stdout
    kbo(vault, env, "install")
    out = kbo(vault, env).stdout
    assert ", on." in out
    (vault / ".obsidian" / "community-plugins.json").write_text("[]")
    assert ", off." in kbo(vault, env).stdout


def test_kb_update_skills_runs_it(tmp_path):
    vault = make_vault(tmp_path)
    shutil.copy(REPO_ROOT / "bin" / "kb-update-skills", vault / "bin" / "kb-update-skills")
    (vault / "VERSION").write_text("0.8.0\n")
    (vault / "setup" / "skills").mkdir()
    env = env_for(tmp_path, vault, KB_SKILLS_HOME=str(tmp_path / "home"), KB_MIGRATE="false")
    result = subprocess.run(["bash", str(vault / "bin" / "kb-update-skills")],
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stderr
    assert plugins(vault) == ["keybrain"]


def test_manifest_follows_obsidian_rules():
    manifest = json.loads((PLUGIN / "manifest.json").read_text())
    assert manifest["id"] == "keybrain"
    assert "obsidian" not in manifest["id"]
    assert len(manifest["description"]) <= 250
    assert manifest["description"].endswith(".")
    main = (PLUGIN / "main.js").read_text()
    # Command ids must not repeat the plugin id (Obsidian adds it).
    assert "id: 'keybrain" not in main
    # No network requests of its own.
    for call in ("requestUrl(", "fetch(", "XMLHttpRequest"):
        assert call not in main
