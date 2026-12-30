#!/usr/bin/env python3
"""Agent-facing KeyBrain commands with machine-readable output.

Called by `kb` (Bash) and `kb.ps1` (PowerShell); only the standard library.

  kb_cli.py status --json
  kb_cli.py get-note <path> [--max-tokens N] [--json]

<path> is relative to the vault (as `kb-search-semantic --json` prints it) or
an absolute path inside the vault. Only .md files inside the vault are read.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import kb_paths
except ImportError:  # pragma: no cover - only if bin/ is incomplete
    kb_paths = None

CHARS_PER_TOKEN = 4  # same estimate as kb-search-semantic --max-tokens


def vault_path() -> Path:
    return Path(os.environ.get("KB_VAULT", str(Path.home() / "Knowledge")))


def estimate_tokens(text: str) -> int:
    return (len(text) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN


def pending_inbox(vault: Path) -> int:
    inbox = vault / "inbox"
    if not inbox.is_dir():
        return 0
    count = 0
    for root, dirs, files in os.walk(inbox):
        if Path(root) == inbox and ".archive" in dirs:
            dirs.remove(".archive")
        count += sum(1 for f in files if f != ".gitkeep")
    return count


def state_dir(vault: Path):
    """This computer's state folder for the vault, if it exists (never created here)."""
    return kb_paths.state_dir(vault, create=False) if kb_paths else None


def archived_runs(vault: Path) -> int:
    """Copies of the inbox kept before processing: in the state folder since
    0.6.0, and in inbox/.archive/ for those an earlier version made."""
    folders = [vault / "inbox" / ".archive"]
    state = state_dir(vault)
    if state:
        folders.append(state / "inbox-archive")
    return sum(1 for archive in folders if archive.is_dir()
               for p in archive.iterdir() if p.is_dir())


def last_commit(vault: Path):
    try:
        out = subprocess.run(
            ["git", "-C", str(vault), "log", "-1", "--format=%cI%x00%cr%x00%s"],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0 or not out.stdout.strip():
        return None
    date, relative, subject = (out.stdout.rstrip("\n").split("\x00") + ["", "", ""])[:3]
    return {"date": date, "relative": relative, "subject": subject}


def status_data(vault: Path = None) -> dict:
    """What kb status --json prints, as a dict (also used by kb mcp)."""
    vault = vault or vault_path()
    version_file = vault / "VERSION"
    version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else None
    index_dir = (kb_paths.chromadb_path(vault) if kb_paths
                 else Path(os.environ.get("KB_CHROMADB", str(vault / ".chromadb"))))
    state = state_dir(vault)
    return {
        "version": version,
        "vault": str(vault),
        "vault_source": os.environ.get("KB_VAULT_SOURCE") or None,
        "inbox": {"pending": pending_inbox(vault), "archived_runs": archived_runs(vault)},
        "last_commit": last_commit(vault),
        "search_index": {"path": str(index_dir), "exists": index_dir.is_dir()},
        "process_agent": os.environ.get("KB_PROCESS_AGENT") or "opencode",
        "privacy": kb_paths.privacy() if kb_paths else None,
        "state_dir": str(state) if state else None,
        "review": review_data(vault),
        "read_only": kb_paths.read_only() if kb_paths else False,
        "policy": policy_data(vault),
    }


def policy_data(vault: Path):
    """The vault's team rules (kb policy), or None without kb_policy.py."""
    try:
        import kb_policy
    except ImportError:
        return None
    rules = kb_policy.load(vault)
    return {k: rules[k] for k in ("exists", "local_only", "allowed_models",
                                  "denied_models", "review")}


def review_data(vault: Path):
    """Whether filed notes wait for review (kb review), or None without kb_review.py."""
    try:
        import kb_review
    except ImportError:
        return None
    return {"enabled": kb_review.enabled(vault), "pending": len(kb_review.pending(vault))}


def cmd_status(args) -> int:
    print(json.dumps(status_data(), ensure_ascii=False, indent=2))
    return 0


def resolve_note(vault: Path, raw: str) -> Path:
    """Return the note's real path, or raise ValueError with a clear reason."""
    candidate = Path(raw.replace("\\", "/"))
    if not candidate.is_absolute():
        candidate = vault / candidate
    real_vault = vault.resolve()
    real = candidate.resolve()
    try:
        real.relative_to(real_vault)
    except ValueError:
        raise ValueError(f"not inside the vault: {raw}") from None
    if real.suffix.lower() != ".md":
        raise ValueError(f"only .md notes can be read: {raw}")
    if not real.is_file():
        raise ValueError(f"note not found: {raw}")
    return real


def note_title(text: str, fallback: str) -> str:
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            if line.startswith("title:"):
                value = line[len("title:"):].strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                if value:
                    return value
    for line in lines:
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def cut_to_budget(text: str, max_tokens):
    """Cut text to about max_tokens, at a line break when one is close."""
    if not max_tokens or estimate_tokens(text) <= max_tokens:
        return text, False
    limit = max_tokens * CHARS_PER_TOKEN
    cut = text[:limit]
    newline = cut.rfind("\n")
    if newline >= limit // 2:
        cut = cut[:newline + 1]
    return cut, True


def note_data(vault: Path, raw: str, max_tokens=None) -> dict:
    """One note of the vault as a dict; raise ValueError with a clear reason."""
    path = resolve_note(vault, raw)
    # utf-8-sig: notes saved by Windows PowerShell 5.1 start with a BOM.
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    content, truncated = cut_to_budget(text, max_tokens)
    return {
        "path": path.relative_to(vault.resolve()).as_posix(),
        "title": note_title(text, path.stem),
        "tokens": estimate_tokens(text),
        "returned_tokens": estimate_tokens(content),
        "truncated": truncated,
        "content": content,
    }


def cmd_get_note(args) -> int:
    vault = vault_path()
    try:
        data = note_data(vault, args.path, args.max_tokens)
    except ValueError as err:
        if args.json:
            print(json.dumps({"error": str(err)}, ensure_ascii=False))
        else:
            print(f"kb get-note: {err}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        content = data["content"]
        sys.stdout.write(content)
        if content and not content.endswith("\n"):
            sys.stdout.write("\n")
        if data["truncated"]:
            print(f"kb get-note: cut to about {args.max_tokens} of {data['tokens']} tokens "
                  f"({data['path']}).", file=sys.stderr)
    return 0


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be a positive number")
    return number


def main(argv=None) -> int:
    # A Windows console or pipe may not hold every character of a note.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="kb", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    status = sub.add_parser("status", help="vault status")
    status.add_argument("--json", action="store_true", required=True,
                        help="print the status as JSON")
    status.set_defaults(func=cmd_status)

    priv = sub.add_parser("privacy", help="where your notes go, for kb status")
    priv.add_argument("--lang", choices=("en", "es"), default="en")
    priv.set_defaults(func=lambda a: print("\n".join(kb_paths.privacy_lines(a.lang))) or 0)

    get = sub.add_parser("get-note", help="print one note of the vault")
    get.add_argument("path", help="note path, relative to the vault or absolute inside it")
    get.add_argument("--max-tokens", type=positive_int, default=None,
                     help="cut the note to about this many tokens (~4 characters each)")
    get.add_argument("--json", action="store_true", help="print path, title, tokens and content as JSON")
    get.set_defaults(func=cmd_get_note)

    ro = sub.add_parser("read-only", help="this computer only reads the vault (on | off | status)")
    ro.add_argument("state", nargs="?", choices=("on", "off", "status"), default="status")
    ro.add_argument("--lang", choices=("en", "es"), default="en")
    ro.set_defaults(func=cmd_read_only)

    args = parser.parse_args(argv)
    return args.func(args)


READ_ONLY_TEXT = {
    "en": {
        "on": ("This computer only reads the vault now: kb \"text\", kb add and kb process stop "
               "with a message, and agents get no save tool."),
        "off": "This computer can save to the vault again.",
        "is_on": "Read only: on. Saving, adding and processing are off on this computer. Turn it off with: kb read-only off",
        "is_off": "Read only: off. Turn it on with: kb read-only on",
        "agents": "Agents you connected before keep their settings. Run kb connect again to change them.",
        "env": "KB_READ_ONLY is set in your shell, and it wins over this setting.",
    },
    "es": {
        "on": ("Este equipo ahora solo lee el vault: kb \"texto\", kb add y kb process se detienen "
               "con un aviso, y los agentes no tienen la herramienta de guardar."),
        "off": "Este equipo puede volver a guardar en el vault.",
        "is_on": "Solo lectura: activado. Guardar, agregar y procesar están apagados en este equipo. Apágalo con: kb read-only off",
        "is_off": "Solo lectura: apagado. Actívalo con: kb read-only on",
        "agents": "Los agentes que ya conectaste mantienen su configuración. Corre kb connect de nuevo para cambiarla.",
        "env": "KB_READ_ONLY está definido en tu terminal y manda sobre esta configuración.",
    },
}


def cmd_read_only(args) -> int:
    t = READ_ONLY_TEXT[args.lang]
    if args.state == "status":
        print(t["is_on"] if kb_paths.read_only() else t["is_off"])
        return 0
    path = kb_paths.config_set("KB_READ_ONLY", "true" if args.state == "on" else "false")
    print(t[args.state])
    print(t["agents"])
    if os.environ.get("KB_READ_ONLY"):
        print(t["env"])
    print(("Guardado en " if args.lang == "es" else "Saved in ") + str(path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
