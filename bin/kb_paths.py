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
import hashlib
import os
import re
import sys
from pathlib import Path

# Telemetry off before ChromaDB or onnxruntime load. onnxruntime's official
# builds send usage events to Microsoft unless ORT_DISABLE_TELEMETRY=1 is set
# before it starts (its Privacy.md); ChromaDB reads ANONYMIZED_TELEMETRY.
# setdefault: a value you set yourself wins.
TELEMETRY_OFF = {"ORT_DISABLE_TELEMETRY": "1", "ANONYMIZED_TELEMETRY": "False"}
for _key, _value in TELEMETRY_OFF.items():
    os.environ.setdefault(_key, _value)

# Model providers that run on this computer, as OpenCode names them.
LOCAL_PROVIDERS = ("ollama", "lmstudio", "llama.cpp", "llamacpp", "llama-cpp", "local")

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


def config_set(key: str, value) -> Path:
    """Save key=value in this computer's config file (None removes it), keeping
    the other lines. The file is replaced in one step."""
    path = config_file()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    lines = [line for line in lines if not line.startswith(key + "=")]
    if value is not None:
        lines.append(f"{key}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(".config.kb-tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


TRUE_VALUES = ("true", "1", "yes", "on")


def read_only() -> bool:
    """True when this computer only reads the vault (KB_READ_ONLY in the
    environment or the config file): nothing is saved to the inbox, filed or
    processed from here, and kb connect sets agents up without the save tool."""
    return str(setting("KB_READ_ONLY", "") or "").strip().lower() in TRUE_VALUES


def setting(key: str, default=None):
    """Environment variable, else config file, else default."""
    return os.environ.get(key) or config_get(key) or default


def chromadb_path(vault) -> Path:
    """The one place that says where the search index is.

    With no KB_CHROMADB the index is <vault>/.chromadb, so each vault has its
    own. KB_CHROMADB names one folder for the whole computer, and the indexer
    keeps no vault in it, so a second vault (kb use, or KB_VAULT changed by
    hand) would find the first vault's notes there and overwrite them when it
    indexes. So the folder serves the vault whose id is in its vault-id file,
    written by claim_chromadb when that vault indexes. Any other vault gets
    its own index in its state folder. A folder from before 0.8 has no
    vault-id yet: it stays the usual vault's, so a vault chosen with kb use
    (KB_VAULT_POINTER=1, set by kb) never takes it."""
    configured = setting("KB_CHROMADB")
    if not configured:
        return Path(vault) / ".chromadb"
    shared = Path(configured)
    vid = vault_id(vault, create=False)
    try:
        owner = (shared / "vault-id").read_text(encoding="utf-8").split()[0]
    except (OSError, IndexError):
        owner = None
    if (vid and owner == vid) or (owner is None and not os.environ.get("KB_VAULT_POINTER")):
        return shared
    # A vault with no id yet (KeyBrain writes one on its first run) is told
    # apart by its folder.
    key = vid or "path-" + hashlib.sha256(str(Path(vault).resolve()).encode()).hexdigest()[:16]
    return state_root() / "vaults" / key / "chromadb"


def claim_chromadb(vault) -> None:
    """Record that the shared index folder belongs to this vault, the first
    time a vault that may use it indexes there."""
    configured = setting("KB_CHROMADB")
    vid = vault_id(vault, create=False)
    if not configured or not vid or chromadb_path(vault) != Path(configured):
        return
    marker = Path(configured) / "vault-id"
    if marker.exists():
        return
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(vid + "\n", encoding="utf-8")
    except OSError:
        pass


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


def privacy(env=None, config=None) -> dict:
    """Where your notes go when KeyBrain files the inbox or answers kb ask.

    Search and the index always run on this computer. Filing and answering go
    to the agent from kb init, and from it to the model's provider: on this
    computer for Ollama, LM Studio or llama.cpp, the provider's servers
    otherwise.
    """
    if env is None:
        env = os.environ
        config = config_get if config is None else config
    config = config or (lambda key: None)
    agent = (env.get("KB_PROCESS_AGENT") or "opencode").strip().lower()
    model = (env.get("KB_PROCESS_MODEL") or "").strip()

    def where(agent, model):
        provider = model.split("/", 1)[0].lower() if "/" in model else ""
        if agent == "claude":
            return {"local": False, "provider": "anthropic"}
        if provider in LOCAL_PROVIDERS:
            return {"local": True, "provider": provider}
        if provider:
            return {"local": False, "provider": provider}
        return {"local": None, "provider": None}  # the agent's own default model

    # kb ask reads each setting from the environment, then the config file,
    # in this order (kb_ask.main); filing the inbox reads only the environment.
    def ask_setting(key):
        return env.get(key) or config(key)
    ask_agent = (ask_setting("KB_ASK_AGENT") or ask_setting("KB_PROCESS_AGENT")
                 or "opencode").strip().lower()
    ask_model = (ask_setting("KB_ASK_MODEL") or ask_setting("KB_PROCESS_MODEL") or "").strip()
    process = dict(agent=agent, model=model or None, **where(agent, model))
    ask = dict(agent=ask_agent, model=ask_model or None, **where(ask_agent, ask_model))
    telemetry_off = (env.get("ORT_DISABLE_TELEMETRY") == "1"
                     and str(env.get("ANONYMIZED_TELEMETRY", "")).lower() in ("false", "0"))
    return {
        "private": bool(process["local"] and ask["local"] and telemetry_off),
        "search": "local",
        "telemetry_off": telemetry_off,
        "process": process,
        "ask": ask,
    }


def privacy_lines(lang: str = "en") -> list:
    """kb status lines for privacy(), each problem with the command that fixes it."""
    info = privacy()
    es = lang == "es"
    lines = []

    def describe(part, label_en, label_es):
        label = label_es if es else label_en
        name = part["model"] or (f"modelo por defecto de {part['agent']}" if es
                                 else f"{part['agent']}'s default model")
        if part["local"]:
            return f"{label}: {name}, en este equipo" if es else f"{label}: {name}, on this computer"
        if part["local"] is False:
            return (f"{label}: {name}, envía las notas a {part['provider']}" if es
                    else f"{label}: {name}, sends the notes to {part['provider']}")
        return (f"{label}: {name} (no sé si es local)" if es
                else f"{label}: {name} (can't tell if it is local)")

    head = ("Privacidad: todo en este equipo" if es else "Privacy: everything stays on this computer") \
        if info["private"] else ("Privacidad:" if es else "Privacy:")
    lines.append(head)
    lines.append("  " + ("Búsqueda: en este equipo" if es else "Search: on this computer"))
    lines.append("  " + describe(info["process"], "Filing the inbox", "Procesar el inbox"))
    if (info["ask"]["agent"], info["ask"]["model"]) != (info["process"]["agent"], info["process"]["model"]):
        lines.append("  " + describe(info["ask"], "kb ask", "kb ask"))
    if not info["telemetry_off"]:
        lines.append("  " + ("Telemetría de onnxruntime o ChromaDB encendida por tu entorno."
                             if es else "onnxruntime or ChromaDB telemetry is on in your environment."))
        lines.append("    " + ("Arreglo: unset ORT_DISABLE_TELEMETRY ANONYMIZED_TELEMETRY" if es
                               else "Fix: unset ORT_DISABLE_TELEMETRY ANONYMIZED_TELEMETRY"))
    if not info["private"] and (info["process"]["local"] is not True or info["ask"]["local"] is not True):
        lines.append("    " + ("Para no sacar notas del equipo: kb init --model ollama/<modelo>  (con OpenCode y Ollama)"
                               if es else "To keep notes on this computer: kb init --model ollama/<model>  (OpenCode with Ollama)"))
    return lines
