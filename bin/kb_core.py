"""KeyBrain's core actions as plain functions: search, read a note, save, status.

`kb mcp` (bin/kb_mcp.py) calls these. They return dicts and raise CoreError
with a message that says which command fixes the problem. They never print
to stdout, because over stdio that channel belongs to the MCP protocol.
"""
import importlib.util
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb_cli  # noqa: E402

DEFAULT_RESULTS = 6
MAX_RESULTS = 20
DEFAULT_SEARCH_TOKENS = 1500
DEFAULT_NOTE_TOKENS = 4000
MAX_SAVE_CHARS = 200_000


class CoreError(Exception):
    """The action could not run; the message says why and how to fix it."""


_search_module = None


def _search():
    """bin/kb-search-semantic.py, loaded once (its name has dashes)."""
    global _search_module
    if _search_module is None:
        path = Path(__file__).resolve().parent / "kb-search-semantic.py"
        spec = importlib.util.spec_from_file_location("kb_search_semantic", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _search_module = module
    return _search_module


def _env_true(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def vault() -> Path:
    return kb_cli.vault_path()


def search(query: str, limit: int = DEFAULT_RESULTS, max_tokens: int = DEFAULT_SEARCH_TOKENS,
           note_type: str = None) -> dict:
    query = (query or "").strip()
    if not query:
        raise CoreError("The search needs some words to look for.")
    limit = max(1, min(int(limit or DEFAULT_RESULTS), MAX_RESULTS))
    max_tokens = max(50, int(max_tokens or DEFAULT_SEARCH_TOKENS))
    try:
        import chromadb  # noqa: F401
    except ImportError:
        raise CoreError("KeyBrain's search tools are not installed for "
                        f"{sys.executable}. Fix: kb doctor --fix") from None
    module = _search()
    model = None
    if module.kb_embed is not None:
        try:
            model = module.kb_embed.configured_model(None)
        except module.kb_embed.EmbedError as exc:
            raise CoreError(str(exc)) from None
    try:
        return module.run_search(query, n_results=limit, doc_type=note_type,
                                 unique_files=True, max_tokens=max_tokens,
                                 hybrid=_env_true("KB_SEARCH_HYBRID"), model=model)
    except module.SearchError as exc:
        raise CoreError(str(exc)) from None


def read_note(path: str, max_tokens: int = DEFAULT_NOTE_TOKENS) -> dict:
    try:
        return kb_cli.note_data(vault(), path or "", max_tokens or DEFAULT_NOTE_TOKENS)
    except ValueError as exc:
        raise CoreError(str(exc)) from None


def _unique(folder: Path, name: str) -> Path:
    """Same rule as kb's unique_name: never overwrite, add -1, -2, ..."""
    target = folder / name
    stem, ext = os.path.splitext(name)
    n = 1
    while target.exists():
        target = folder / f"{stem}-{n}{ext}"
        n += 1
    return target


def save(text: str) -> dict:
    """Save text or a link to the inbox, as `kb "text"` does."""
    text = (text or "").strip()
    if not text:
        raise CoreError("There is nothing to save: the text is empty.")
    if len(text) > MAX_SAVE_CHARS:
        raise CoreError(f"The text is too long to save ({len(text)} characters, "
                        f"at most {MAX_SAVE_CHARS}). Save it as a file with kb add.")
    if kb_cli.kb_paths is not None and kb_cli.kb_paths.read_only():
        raise CoreError("This computer only reads the vault (KB_READ_ONLY), so nothing was "
                        "saved. Fix: kb read-only off")
    root = vault()
    if not root.is_dir():
        raise CoreError(f"The vault was not found at {root}. Fix: kb init")
    inbox = root / "inbox"
    inbox.mkdir(exist_ok=True)
    name = datetime.now().strftime("%Y%m%d-%H%M%S") + ".md"
    while True:
        target = _unique(inbox, name)
        try:
            with open(target, "x", encoding="utf-8") as handle:
                handle.write(text + "\n")
            break
        except FileExistsError:  # another save took the name a moment ago
            continue
    return {"saved": True, "file": f"inbox/{target.name}",
            "note": "KeyBrain files it the next time the inbox is processed."}


def status(read_only: bool = False) -> dict:
    data = kb_cli.status_data(vault())
    data["read_only"] = read_only or bool(data.get("read_only"))
    return data
