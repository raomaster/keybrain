"""Where KeyBrain keeps things on this computer, for the Python commands.

The same rules as bin/kb-lib.sh:

- Settings: ~/.config/keybrain/config (XDG_CONFIG_HOME is respected), one
  KEY=value per line. An environment variable always wins over the file. The
  file is read, never run.
- Search index: KB_CHROMADB, else KB_CHROMADB in the config file, else
  <vault>/.chromadb (the default since the first release, unchanged).
- Per-computer state (backups, logs, copies of inbox files):
  ~/.local/share/keybrain/vaults/<id>/ (XDG_DATA_HOME is respected), or
  %LOCALAPPDATA%\\KeyBrain\\vaults\\<id>\\ on Windows. <id> is kept in the vault in
  .keybrain/id. KB_STATE_HOME replaces the folder that holds vaults/.

Standard library only.
"""
import os
import re
import sys
from pathlib import Path

CONFIG_KEYS = ("KB_VENV", "KB_CHROMADB")
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


def config_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "keybrain" / "config"


def config_get(key: str):
    """Value saved for key in the config file, or None."""
    path = config_file()
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    value = None
    for line in lines:
        if not line.startswith(key + "="):
            continue
        value = line[len(key) + 1:]
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
    return value or None


def setting(key: str, default=None):
    """Environment variable, else config file, else default."""
    return os.environ.get(key) or config_get(key) or default


def chromadb_path(vault) -> Path:
    """The one place that says where the search index is."""
    return Path(setting("KB_CHROMADB", str(Path(vault) / ".chromadb")))


def state_root() -> Path:
    if os.environ.get("KB_STATE_HOME"):
        return Path(os.environ["KB_STATE_HOME"])
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "KeyBrain"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "keybrain"


def vault_id(vault, create: bool = True):
    """The vault's id from .keybrain/id, created the first time when create is
    true. None when there is none and it can't (or mustn't) be created."""
    path = Path(vault) / ".keybrain" / "id"
    try:
        current = path.read_text(encoding="utf-8").split()[0]
        if _ID_RE.match(current):
            return current
    except (OSError, IndexError):
        pass
    if not create:
        return None
    new = os.urandom(8).hex()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive create: never replace an id another process just wrote.
        with open(path, "x", encoding="utf-8") as f:
            f.write(new + "\n")
        return new
    except FileExistsError:
        return vault_id(vault, create=False)
    except OSError:
        return None


def state_dir(vault, create: bool = True):
    """This computer's state folder for the vault, or None when it can't be
    found (create false) or created."""
    vid = vault_id(vault, create=create)
    if not vid:
        return None
    path = state_root() / "vaults" / vid
    if not create:
        return path if path.is_dir() else None
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    return path


def import_chromadb(as_json: bool = False):
    """ChromaDB, or a clear message with the command that fixes it.

    Without it (no venv, a venv made by hand, or a failed install) Python would
    stop with a long ModuleNotFoundError; this says what to run instead.
    """
    try:
        import chromadb
        return chromadb
    except ImportError:
        msg = (f"KeyBrain's search tools are not installed for {sys.executable}. "
               "Fix: kb doctor --fix")
        if as_json:
            import json
            print(json.dumps({"results": [], "error": msg}))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        sys.exit(1)
