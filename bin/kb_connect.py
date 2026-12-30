#!/usr/bin/env python3
"""kb connect — add KeyBrain's MCP server to the agents on this computer.

Usage: kb connect [--agent NAME[,NAME]] [--read-only] [--remove] [--dry-run] [--list]

For each agent found (Claude Code, Claude Desktop, Codex, Cursor, Gemini CLI,
OpenCode, GitHub Copilot CLI, Hermes) it adds a server named "keybrain" that
starts `kb mcp` over stdio. It uses the agent's own `mcp add` command where
there is one, and otherwise edits the agent's config file, after keeping a
copy in KeyBrain's state folder. Running it again changes nothing; --remove
takes the server out again. Agents not on this computer are left alone.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import kb_paths
except ImportError:  # pragma: no cover - only if bin/ is incomplete
    kb_paths = None

NAME = "keybrain"


def home() -> Path:
    return Path(os.environ.get("HOME") or os.environ.get("USERPROFILE") or Path.home())


def vault_path() -> Path:
    return Path(os.environ.get("KB_VAULT", str(home() / "Knowledge")))


def server_command(vault: Path, read_only: bool) -> dict:
    """The exact command an agent runs: KeyBrain's Python and bin/kb_mcp.py.

    Starting the Python file directly (not the kb script) keeps stdout clean for
    the protocol and gives one exact command for a company's allowlist."""
    python = os.environ.get("KB_MCP_PYTHON") or os.path.abspath(sys.executable)
    script = str(Path(vault) / "bin" / "kb_mcp.py")
    args = [script] + (["--read-only"] if read_only else [])
    env = {"KB_VAULT": str(vault)}
    # A vault chosen with kb use keeps its own search index (kb_paths.chromadb_path);
    # agents start kb_mcp.py without kb, so they need to be told too.
    if os.environ.get("KB_VAULT_POINTER"):
        env["KB_VAULT_POINTER"] = "1"
    return {"command": python, "args": args, "env": env}


# --- config files -------------------------------------------------------------

class Manual(Exception):
    """This config can't be edited safely; the message says what to add by hand."""


def backup(path: Path, vault: Path) -> None:
    if not path.exists():
        return
    root = kb_paths.state_dir(vault) if kb_paths else None
    folder = (root or path.parent) / "connect-backup" / datetime.now().strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, folder / path.name)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".kb-tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def load_json(path: Path) -> dict:
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise Manual(f"{path} is not plain JSON ({exc.msg}), so it was left as it is") from None
    if not isinstance(data, dict):
        raise Manual(f"{path} does not hold a JSON object, so it was left as it is")
    return data


def edit_json(path: Path, keys: list, entry, remove: bool, dry_run: bool, vault: Path) -> str:
    """Set or remove data[keys...][NAME] = entry; return what happened."""
    data = load_json(path)
    parent = data
    for key in keys:
        child = parent.get(key)
        if child is None:
            if remove:
                return "not set up"
            child = parent[key] = {}
        if not isinstance(child, dict):
            raise Manual(f"{path}: '{key}' is not an object, so it was left as it is")
        parent = child
    current = parent.get(NAME)
    if remove:
        if current is None:
            return "not set up"
        del parent[NAME]
        result = "removed"
    else:
        if current == entry:
            return "already set up"
        result = "updated" if current is not None else "added"
        parent[NAME] = entry
    if not dry_run:
        backup(path, vault)
        write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return result


def toml_block(cmd: dict) -> str:
    def q(value):
        return json.dumps(value, ensure_ascii=False)
    env = "".join(f"{k} = {q(v)}\n" for k, v in cmd["env"].items())
    return (f"[mcp_servers.{NAME}]\ncommand = {q(cmd['command'])}\n"
            f"args = [{', '.join(q(a) for a in cmd['args'])}]\n\n"
            f"[mcp_servers.{NAME}.env]\n{env}")


def codex_entry(text: str, path: Path):
    """The keybrain table in Codex's config.toml, or None."""
    try:
        import tomllib
    except ImportError:  # Python 3.10: still works, only less careful
        return {} if f"[mcp_servers.{NAME}]" in text else None
    try:
        return tomllib.loads(text).get("mcp_servers", {}).get(NAME)
    except tomllib.TOMLDecodeError as exc:
        raise Manual(f"{path} could not be read as TOML ({exc})") from None


# A TOML table header: [a.b] or [[a.b]], keys bare or quoted, spaces around
# the dots, and a comment after it.
_TOML_HEADER = re.compile(
    r"""^\s*\[\[?\s*(?P<keys>(?:"(?:[^"\\]|\\.)*"|'[^']*'|[^\]#"'])*?)\s*\]\]?\s*(\#.*)?$""")


def _toml_keys(spec: str) -> list:
    """Split a dotted TOML key, keeping dots inside quoted keys:
    mcp_servers."keybrain.extra" is two keys, not three."""
    keys, current, quote, i = [], "", None, 0
    while i < len(spec):
        ch = spec[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < len(spec):
                current += spec[i + 1]
                i += 2
                continue
            if ch == quote:
                quote = None
            else:
                current += ch
        elif ch in "\"'":
            quote = ch
        elif ch == ".":
            keys.append(current.strip())
            current = ""
        else:
            current += ch
        i += 1
    keys.append(current.strip())
    return keys


def without_codex_block(text: str) -> str:
    kept, skipping = [], False
    for line in text.splitlines(keepends=True):
        header = _TOML_HEADER.match(line.rstrip("\r\n"))
        if header:
            keys = _toml_keys(header.group("keys"))
            skipping = keys[:2] == ["mcp_servers", NAME]
        if not skipping:
            kept.append(line)
    return "".join(kept)


def edit_codex_toml(path: Path, cmd: dict, remove: bool, dry_run: bool, vault: Path) -> str:
    """Without the codex command: append the table, or take it out again."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    current = codex_entry(text, path)
    wanted = {"command": cmd["command"], "args": cmd["args"], "env": cmd["env"]}
    if remove and current is None:
        return "not set up"
    if not remove and current == wanted:
        return "already set up"
    if current is not None:
        text = without_codex_block(text)
        if codex_entry(text, path) is not None:
            raise Manual(f"{path} has KeyBrain's table in a form kb connect can't change "
                         "safely, so it was left as it is")
    if not remove:
        text = (text.rstrip("\n") + "\n\n" if text.strip() else "") + toml_block(cmd)
    result = "removed" if remove else ("updated" if current is not None else "added")
    if not dry_run:
        backup(path, vault)
        write_text(path, text)
    return result


# --- agents --------------------------------------------------------------------

def run_cli(argv: list, dry_run: bool) -> None:
    if dry_run:
        return
    done = subprocess.run(argv, capture_output=True, text=True, timeout=120,
                          stdin=subprocess.DEVNULL)
    if done.returncode != 0:
        reason = (done.stderr or done.stdout).strip().splitlines()
        raise Manual(f"'{' '.join(argv[:3])}' failed: {reason[-1] if reason else done.returncode}")


def json_entry(cmd: dict, **extra) -> dict:
    entry = dict(extra)
    entry.update({"command": cmd["command"], "args": cmd["args"], "env": cmd["env"]})
    return entry


def claude_code(cmd, remove, dry_run, vault):
    exe = shutil.which("claude")
    path = home() / ".claude.json"
    if exe:
        current = load_json(path).get("mcpServers", {}).get(NAME)
        wanted = json_entry(cmd, type="stdio")
        if not remove and current == wanted:
            return "already set up"
        if current is not None:
            run_cli([exe, "mcp", "remove", NAME, "--scope", "user"], dry_run)
        if remove:
            return "removed" if current is not None else "not set up"
        env = [a for k, v in cmd["env"].items() for a in ("--env", f"{k}={v}")]
        run_cli([exe, "mcp", "add", "--scope", "user", *env, "--transport", "stdio",
                 NAME, "--", cmd["command"], *cmd["args"]], dry_run)
        return "updated" if current is not None else "added"
    return edit_json(path, ["mcpServers"], json_entry(cmd, type="stdio"), remove, dry_run, vault)


def claude_desktop_config() -> Path:
    if sys.platform == "darwin":
        return home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", home() / "AppData" / "Roaming")) / "Claude" / \
            "claude_desktop_config.json"
    return home() / ".config" / "Claude" / "claude_desktop_config.json"


def claude_desktop(cmd, remove, dry_run, vault):
    return edit_json(claude_desktop_config(), ["mcpServers"], json_entry(cmd), remove,
                     dry_run, vault)


def codex(cmd, remove, dry_run, vault):
    path = Path(os.environ.get("CODEX_HOME", home() / ".codex")) / "config.toml"
    exe = shutil.which("codex")
    if not exe:
        return edit_codex_toml(path, cmd, remove, dry_run, vault)
    current = codex_entry(path.read_text(encoding="utf-8") if path.exists() else "", path)
    wanted = {"command": cmd["command"], "args": cmd["args"], "env": cmd["env"]}
    if not remove and current == wanted:
        return "already set up"
    if current is not None:
        run_cli([exe, "mcp", "remove", NAME], dry_run)
    if remove:
        return "removed" if current is not None else "not set up"
    env = [a for k, v in cmd["env"].items() for a in ("--env", f"{k}={v}")]
    run_cli([exe, "mcp", "add", NAME, *env, "--", cmd["command"], *cmd["args"]], dry_run)
    return "updated" if current is not None else "added"


def cursor(cmd, remove, dry_run, vault):
    return edit_json(home() / ".cursor" / "mcp.json", ["mcpServers"],
                     json_entry(cmd, type="stdio"), remove, dry_run, vault)


def gemini(cmd, remove, dry_run, vault):
    return edit_json(home() / ".gemini" / "settings.json", ["mcpServers"], json_entry(cmd),
                     remove, dry_run, vault)


def opencode(cmd, remove, dry_run, vault):
    folder = Path(os.environ.get("XDG_CONFIG_HOME", home() / ".config")) / "opencode"
    path = folder / "opencode.json"
    if not path.exists() and (folder / "opencode.jsonc").exists():
        raise Manual(f"{folder / 'opencode.jsonc'} may have comments, so it was left as it is")
    entry = {"type": "local", "command": [cmd["command"], *cmd["args"]],
             "environment": cmd["env"]}
    mcp = load_json(path).get("mcp")
    # Newer OpenCode keeps servers under mcp.servers; older ones under mcp.
    keys = ["mcp", "servers"] if isinstance(mcp, dict) and "servers" in mcp else ["mcp"]
    if keys == ["mcp"]:
        entry["enabled"] = True
    return edit_json(path, keys, entry, remove, dry_run, vault)


def copilot(cmd, remove, dry_run, vault):
    folder = Path(os.environ.get("COPILOT_HOME", home() / ".copilot"))
    return edit_json(folder / "mcp-config.json", ["mcpServers"],
                     json_entry(cmd, type="local", tools=["*"]), remove, dry_run, vault)


UNREADABLE = object()


def hermes_entry():
    """KeyBrain's entry in Hermes' config.yaml: a dict, None when there is
    none, or UNREADABLE when it is there but can't be read (no PyYAML)."""
    config = Path(os.environ.get("HERMES_HOME", home() / ".hermes")) / "config.yaml"
    if not config.exists():
        return None
    text = config.read_text(encoding="utf-8")
    try:
        import yaml
        servers = (yaml.safe_load(text) or {}).get("mcp_servers") or {}
        if not isinstance(servers, dict):
            return None
        entry = servers.get(NAME)
        return entry if isinstance(entry, dict) else (UNREADABLE if NAME in servers else None)
    except Exception:  # no PyYAML or an unusual file: look for the line
        present = (f"\n  {NAME}:" in "\n" + text.split("mcp_servers:", 1)[-1]
                   if "mcp_servers:" in text else False)
        return UNREADABLE if present else None


def hermes_has_server() -> bool:
    return hermes_entry() is not None


def hermes_matches(entry, cmd) -> bool:
    if not isinstance(entry, dict):
        return False
    args = entry.get("args") or []
    env = {str(k): str(v) for k, v in (entry.get("env") or {}).items()}
    return (str(entry.get("command")) == cmd["command"]
            and [str(a) for a in args] == list(cmd["args"]) and env == dict(cmd["env"]))


def hermes(cmd, remove, dry_run, vault):
    exe = shutil.which("hermes")
    if not exe:
        raise Manual("the hermes command was not found; add the server under mcp_servers "
                     "in ~/.hermes/config.yaml")
    entry = hermes_entry()
    if remove:
        if entry is None:
            return "not set up"
        run_cli([exe, "mcp", "remove", NAME], dry_run)
        return "removed"
    if entry is not None and hermes_matches(entry, cmd):
        return "already set up"
    # A different command, vault or --read-only: Hermes has no edit, so the
    # entry is removed and added again.
    if entry is not None:
        run_cli([exe, "mcp", "remove", NAME], dry_run)
    env = [a for k, v in cmd["env"].items() for a in ("--env", f"{k}={v}")]
    run_cli([exe, "mcp", "add", NAME, "--command", cmd["command"], *env, "--args", *cmd["args"]],
            dry_run)
    return "updated" if entry is not None else "added"


AGENTS = {
    "claude-code": ("Claude Code", claude_code,
                    lambda: shutil.which("claude") or (home() / ".claude").is_dir()),
    "claude-desktop": ("Claude Desktop", claude_desktop,
                       lambda: claude_desktop_config().parent.is_dir()),
    "codex": ("Codex", codex,
              lambda: shutil.which("codex") or
              Path(os.environ.get("CODEX_HOME", home() / ".codex")).is_dir()),
    "cursor": ("Cursor", cursor, lambda: (home() / ".cursor").is_dir()),
    "gemini": ("Gemini CLI", gemini,
               lambda: shutil.which("gemini") or (home() / ".gemini").is_dir()),
    "opencode": ("OpenCode", opencode,
                 lambda: shutil.which("opencode") or
                 (Path(os.environ.get("XDG_CONFIG_HOME", home() / ".config")) / "opencode").is_dir()),
    "copilot": ("GitHub Copilot CLI", copilot,
                lambda: shutil.which("copilot") or
                Path(os.environ.get("COPILOT_HOME", home() / ".copilot")).is_dir()),
    "hermes": ("Hermes", hermes,
               lambda: shutil.which("hermes") or
               Path(os.environ.get("HERMES_HOME", home() / ".hermes")).is_dir()),
}


def manual_snippet(cmd: dict) -> str:
    return json.dumps({"mcpServers": {NAME: json_entry(cmd)}}, indent=2, ensure_ascii=False)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="kb connect", description=__doc__.splitlines()[0])
    parser.add_argument("--agent", help="only these agents, separated by commas: "
                        + ", ".join(AGENTS))
    parser.add_argument("--read-only", action="store_true",
                        help="the agents can search and read, not save")
    parser.add_argument("--remove", action="store_true", help="take KeyBrain out again")
    parser.add_argument("--dry-run", action="store_true", help="show what would change")
    parser.add_argument("--list", action="store_true",
                        help="show the agents found and the exact command they run")
    args = parser.parse_args(argv)

    vault = vault_path()
    # A computer set to read only (KB_READ_ONLY) gets read-only agents too.
    read_only = args.read_only or bool(kb_paths and kb_paths.read_only())
    cmd = server_command(vault, read_only)
    if args.agent:
        names = [n.strip() for n in args.agent.split(",") if n.strip()]
        unknown = [n for n in names if n not in AGENTS]
        if unknown:
            print(f"kb connect: unknown agent {', '.join(unknown)}. "
                  f"Known: {', '.join(AGENTS)}", file=sys.stderr)
            return 2
    else:
        names = list(AGENTS)

    if not args.list and not args.remove:
        if sys.version_info < (3, 11):
            print(f"kb connect: kb mcp needs Python 3.11 or newer, and KeyBrain's Python is "
                  f"{sys.version.split()[0]}. Nothing was changed. The kb commands and the "
                  "skill keep working. Fix: install Python 3.12 and run kb doctor --fix",
                  file=sys.stderr)
            return 2
        if not (vault / "bin" / "kb_mcp.py").is_file():
            print(f"kb connect: {vault / 'bin' / 'kb_mcp.py'} was not found. Nothing was "
                  "changed. Fix: kb update", file=sys.stderr)
            return 1

    print(f"Command: {cmd['command']} {' '.join(cmd['args'])}  (KB_VAULT={vault})")
    found = 0
    failed = 0
    for name in names:
        label, action, present = AGENTS[name]
        if not present():
            if args.agent or args.list:
                print(f"  {label}: not found on this computer")
            continue
        found += 1
        if args.list:
            print(f"  {label}: found")
            continue
        try:
            result = action(cmd, args.remove, args.dry_run, vault)
        except Manual as exc:
            failed += 1
            print(f"  {label}: not changed, {exc}. Add this by hand:")
            print("    " + manual_snippet(cmd).replace("\n", "\n    "))
            continue
        except (OSError, subprocess.SubprocessError) as exc:
            failed += 1
            print(f"  {label}: not changed ({exc})")
            continue
        note = " (dry run, nothing written)" if args.dry_run and result not in (
            "already set up", "not set up") else ""
        print(f"  {label}: {result}{note}")

    if not found:
        print("No agents found on this computer. Add this to your agent's MCP settings:")
        print(manual_snippet(cmd))
    elif not args.list and not args.remove and not args.dry_run:
        print("Restart your agent so it loads KeyBrain. Check it with: kb mcp --check")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
