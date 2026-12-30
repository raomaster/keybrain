"""kb connect adds KeyBrain's MCP server to the agents found on this computer,
with each agent's own command where it has one, and keeps a copy of any file
it edits. Running it twice changes nothing; --remove takes it out again."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
SCRIPT = REPO_ROOT / "bin" / "kb_connect.py"

pytestmark = pytest.mark.skipif(sys.version_info < (3, 11), reason="kb mcp needs 3.11")

FAKE_CLI = r'''#!/usr/bin/env bash
printf '%s\0' "$@" >> "$KB_TEST_DIR/{name}-calls"
printf '\n' >> "$KB_TEST_DIR/{name}-calls"
'''


def setup(tmp_path, clis=(), dirs=()):
    home = tmp_path / "home"
    home.mkdir()
    vault = tmp_path / "Knowledge"
    (vault / "bin").mkdir(parents=True)
    (vault / "bin" / "kb_mcp.py").write_text("# server\n")
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    for name in clis:
        path = bindir / name
        path.write_text(FAKE_CLI.replace("{name}", name))
        path.chmod(0o755)
    for rel in dirs:
        (home / rel).mkdir(parents=True, exist_ok=True)
    env = {
        "HOME": str(home), "KB_VAULT": str(vault), "KB_TEST_DIR": str(tmp_path),
        "PATH": f"{bindir}{os.pathsep}/usr/bin{os.pathsep}/bin",
        "KB_MCP_PYTHON": "/opt/kb/python",
        "KB_STATE_HOME": os.environ["KB_STATE_HOME"],
        "XDG_DATA_HOME": os.environ["XDG_DATA_HOME"],
    }
    return home, vault, env


def connect(env, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                          text=True, env=env, timeout=60)


def calls(tmp_path, name):
    path = tmp_path / f"{name}-calls"
    if not path.exists():
        return []
    return [line.strip("\0").split("\0") for line in path.read_text().splitlines() if line]


def test_no_agents_prints_the_snippet(tmp_path):
    home, vault, env = setup(tmp_path)
    done = connect(env)
    assert done.returncode == 0
    assert "No agents found" in done.stdout
    assert '"command": "/opt/kb/python"' in done.stdout


def test_cursor_gets_a_server_entry(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".cursor"])
    done = connect(env)
    assert done.returncode == 0, done.stdout + done.stderr
    data = json.loads((home / ".cursor" / "mcp.json").read_text())
    assert data["mcpServers"]["keybrain"] == {
        "type": "stdio", "command": "/opt/kb/python",
        "args": [str(vault / "bin" / "kb_mcp.py")], "env": {"KB_VAULT": str(vault)}}
    assert "Cursor: added" in done.stdout


def test_keeps_other_servers_and_makes_a_copy(tmp_path, kb_state):
    home, vault, env = setup(tmp_path, dirs=[".gemini"])
    settings = home / ".gemini" / "settings.json"
    settings.write_text(json.dumps({"theme": "dark", "mcpServers": {"other": {"command": "x"}}}))
    done = connect(env)
    assert done.returncode == 0, done.stdout
    data = json.loads(settings.read_text())
    assert data["theme"] == "dark"
    assert data["mcpServers"]["other"] == {"command": "x"}
    assert "keybrain" in data["mcpServers"]
    copies = list(kb_state(vault).glob("connect-backup/*/settings.json"))
    assert len(copies) == 1
    assert "keybrain" not in copies[0].read_text()


def test_second_run_changes_nothing(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".cursor"])
    connect(env)
    before = (home / ".cursor" / "mcp.json").read_text()
    done = connect(env)
    assert "Cursor: already set up" in done.stdout
    assert (home / ".cursor" / "mcp.json").read_text() == before


def test_read_only_adds_the_flag(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".cursor"])
    connect(env, "--read-only")
    entry = json.loads((home / ".cursor" / "mcp.json").read_text())["mcpServers"]["keybrain"]
    assert entry["args"][-1] == "--read-only"


def test_remove_takes_it_out(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".cursor"])
    connect(env)
    done = connect(env, "--remove")
    assert "Cursor: removed" in done.stdout
    assert json.loads((home / ".cursor" / "mcp.json").read_text())["mcpServers"] == {}


def test_dry_run_writes_nothing(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".cursor"])
    done = connect(env, "--dry-run")
    assert "Cursor: added (dry run" in done.stdout
    assert not (home / ".cursor" / "mcp.json").exists()


def test_file_with_comments_is_left_alone(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".gemini"])
    settings = home / ".gemini" / "settings.json"
    settings.write_text('{\n  // my comment\n  "theme": "dark"\n}\n')
    done = connect(env)
    assert done.returncode == 1
    assert "Gemini CLI: not changed" in done.stdout
    assert "// my comment" in settings.read_text()


def test_claude_code_uses_its_own_command(tmp_path):
    home, vault, env = setup(tmp_path, clis=["claude"])
    done = connect(env)
    assert done.returncode == 0, done.stdout
    (call,) = calls(tmp_path, "claude")
    assert call[:4] == ["mcp", "add", "--scope", "user"]
    assert ["--env", f"KB_VAULT={vault}"] == call[4:6]
    assert call[call.index("--") - 1] == "keybrain"
    assert call[call.index("--") + 1:] == ["/opt/kb/python", str(vault / "bin" / "kb_mcp.py")]


def test_claude_code_without_its_command_edits_claude_json(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".claude"])
    (home / ".claude.json").write_text(json.dumps({"numStartups": 3}))
    connect(env, "--agent", "claude-code")
    data = json.loads((home / ".claude.json").read_text())
    assert data["numStartups"] == 3
    assert data["mcpServers"]["keybrain"]["type"] == "stdio"


def test_codex_uses_its_own_command(tmp_path):
    home, vault, env = setup(tmp_path, clis=["codex"])
    connect(env)
    (call,) = calls(tmp_path, "codex")
    assert call[:3] == ["mcp", "add", "keybrain"]
    assert call[call.index("--") + 1:] == ["/opt/kb/python", str(vault / "bin" / "kb_mcp.py")]


def test_codex_without_its_command_appends_the_table(tmp_path):
    import tomllib
    home, vault, env = setup(tmp_path, dirs=[".codex"])
    config = home / ".codex" / "config.toml"
    config.write_text('model = "gpt-5"\n\n[mcp_servers.other]\ncommand = "x"\n')
    connect(env)
    data = tomllib.loads(config.read_text())
    assert data["model"] == "gpt-5"
    assert data["mcp_servers"]["other"] == {"command": "x"}
    assert data["mcp_servers"]["keybrain"]["env"] == {"KB_VAULT": str(vault)}
    assert "already set up" in connect(env).stdout
    connect(env, "--remove")
    data = tomllib.loads(config.read_text())
    assert "keybrain" not in data["mcp_servers"]
    assert data["mcp_servers"]["other"] == {"command": "x"}


def test_opencode_follows_the_file_format(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".config/opencode"])
    connect(env)
    data = json.loads((home / ".config/opencode/opencode.json").read_text())
    entry = data["mcp"]["keybrain"]
    assert entry["type"] == "local"
    assert entry["command"] == ["/opt/kb/python", str(vault / "bin" / "kb_mcp.py")]
    assert entry["environment"] == {"KB_VAULT": str(vault)}


def test_opencode_newer_format(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".config/opencode"])
    path = home / ".config/opencode/opencode.json"
    path.write_text(json.dumps({"mcp": {"servers": {}}}))
    connect(env)
    assert "keybrain" in json.loads(path.read_text())["mcp"]["servers"]


def test_copilot_entry(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".copilot"])
    connect(env)
    entry = json.loads((home / ".copilot/mcp-config.json").read_text())["mcpServers"]["keybrain"]
    assert entry["type"] == "local"
    assert entry["tools"] == ["*"]


def test_hermes_uses_its_own_command(tmp_path):
    home, vault, env = setup(tmp_path, clis=["hermes"])
    connect(env)
    (call,) = calls(tmp_path, "hermes")
    assert call[:5] == ["mcp", "add", "keybrain", "--command", "/opt/kb/python"]
    assert call[-2:] == ["--args", str(vault / "bin" / "kb_mcp.py")]


def test_only_the_named_agent(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".cursor", ".gemini"])
    connect(env, "--agent", "gemini")
    assert (home / ".gemini" / "settings.json").exists()
    assert not (home / ".cursor" / "mcp.json").exists()


def test_unknown_agent(tmp_path):
    home, vault, env = setup(tmp_path)
    done = connect(env, "--agent", "nope")
    assert done.returncode == 2
    assert "Known:" in done.stderr


def test_without_kb_mcp_says_kb_update(tmp_path):
    home, vault, env = setup(tmp_path, dirs=[".cursor"])
    (vault / "bin" / "kb_mcp.py").unlink()
    done = connect(env)
    assert done.returncode == 1
    assert "Fix: kb update" in done.stderr
    assert not (home / ".cursor" / "mcp.json").exists()


def test_codex_table_with_a_comment_on_its_header_is_replaced(tmp_path):
    import tomllib
    home, vault, env = setup(tmp_path, dirs=[".codex"])
    config = home / ".codex" / "config.toml"
    config.write_text('[mcp_servers.keybrain] # personal notes\ncommand = "old"\nargs = []\n\n'
                      '[mcp_servers."keybrain".env]\nKB_VAULT = "/old"\n\n'
                      '[mcp_servers.other]\ncommand = "x"\n')
    done = connect(env, "--read-only")
    assert done.returncode == 0, done.stderr
    data = tomllib.loads(config.read_text())
    assert data["mcp_servers"]["keybrain"]["args"][-1] == "--read-only"
    assert data["mcp_servers"]["keybrain"]["env"] == {"KB_VAULT": str(vault)}
    assert data["mcp_servers"]["other"] == {"command": "x"}
    connect(env, "--remove")
    data = tomllib.loads(config.read_text())
    assert "keybrain" not in data["mcp_servers"]


def test_hermes_entry_that_differs_is_replaced(tmp_path):
    """kb connect --read-only after a plain kb connect must take save away."""
    home, vault, env = setup(tmp_path, clis=["hermes"])
    (home / ".hermes").mkdir()
    (home / ".hermes" / "config.yaml").write_text(
        "mcp_servers:\n  keybrain:\n    command: /opt/kb/python\n"
        f"    args: [{vault / 'bin' / 'kb_mcp.py'}]\n    env:\n      KB_VAULT: {vault}\n")
    done = connect(env, "--read-only")
    assert done.returncode == 0, done.stderr
    assert "updated" in done.stdout
    remove, add = calls(tmp_path, "hermes")
    assert remove == ["mcp", "remove", "keybrain"]
    assert add[-1] == "--read-only"


def test_hermes_entry_that_matches_is_left_alone(tmp_path):
    home, vault, env = setup(tmp_path, clis=["hermes"])
    (home / ".hermes").mkdir()
    (home / ".hermes" / "config.yaml").write_text(
        "mcp_servers:\n  keybrain:\n    command: /opt/kb/python\n"
        f"    args: [{vault / 'bin' / 'kb_mcp.py'}]\n    env:\n      KB_VAULT: {vault}\n")
    done = connect(env)
    assert "already set up" in done.stdout
    assert calls(tmp_path, "hermes") == []


def test_codex_server_with_a_dot_in_its_quoted_name_is_kept(tmp_path):
    import tomllib
    home, vault, env = setup(tmp_path, dirs=[".codex"])
    config = home / ".codex" / "config.toml"
    config.write_text('[mcp_servers.keybrain]\ncommand = "old"\n\n'
                      '[mcp_servers."keybrain.extra"]\ncommand = "keep me"\n')
    connect(env, "--read-only")
    data = tomllib.loads(config.read_text())
    assert data["mcp_servers"]["keybrain.extra"] == {"command": "keep me"}
    connect(env, "--remove")
    data = tomllib.loads(config.read_text())
    assert "keybrain" not in data["mcp_servers"]
    assert data["mcp_servers"]["keybrain.extra"] == {"command": "keep me"}


def test_a_vault_from_kb_use_keeps_its_own_index_in_the_agent(tmp_path):
    """Agents start kb_mcp.py without kb, so the entry carries what kb knew."""
    home, vault, env = setup(tmp_path, dirs=[".cursor", ".gemini"])
    connect(dict(env, KB_VAULT_POINTER="1"), "--agent", "cursor")
    entry = json.loads((home / ".cursor" / "mcp.json").read_text())["mcpServers"]["keybrain"]
    assert entry["env"] == {"KB_VAULT": str(vault), "KB_VAULT_POINTER": "1"}
    connect(env, "--agent", "gemini")
    gemini = json.loads((home / ".gemini" / "settings.json").read_text())["mcpServers"]["keybrain"]
    assert gemini["env"] == {"KB_VAULT": str(vault)}
