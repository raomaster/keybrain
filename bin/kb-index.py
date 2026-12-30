#!/usr/bin/env python3
"""
kb-index — Index all vault files in ChromaDB for semantic search.
Usage: kb-index [--force] [--model NAME]
  --force  Re-index all files even if unchanged
  --model  Embedding model: default (ChromaDB's built-in) or multilingual-e5-small.
           Also set with KB_EMBED_MODEL or ~/.config/keybrain/embed-model.
"""

import sys
import os
import re
import json
import hashlib
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import kb_keyword
except ImportError:  # keyword index is optional
    kb_keyword = None
try:
    import kb_embed
except ImportError:  # optional multilingual model
    kb_embed = None

VAULT = Path(os.environ.get("KB_VAULT", str(Path.home() / "Knowledge")))
try:
    import kb_paths
except ImportError:  # pragma: no cover - only if bin/ is incomplete
    kb_paths = None
DB_PATH = (kb_paths.chromadb_path(VAULT) if kb_paths
           else Path(os.environ.get("KB_CHROMADB", str(VAULT / ".chromadb"))))
STATE_FILE = DB_PATH / "index_state.json"

SKIP_DIRS = {".git", ".obsidian", ".venv", ".chromadb", ".keybrain", "logs", "bin", "setup", "templates"}
SKIP_FILES = {"INSTALL-PROMPT.md"}
EXCLUDED_PATHS = {"memory", "MEMORY.md"}
# KeyBrain's own documentation, shipped at the top of the vault by the
# installer. Searching it would put KeyBrain's guide and changelog among your
# notes, and kb ask would cite them. Only these exact top-level names.
PRODUCT_DOCS = {"README.md", "README.es.md", "CHANGELOG.md", "CONTRIBUTING.md",
                "CODE_OF_CONDUCT.md", "SECURITY.md", "AGENT_SAFETY.md",
                "ROADMAP.md", "CLAUDE.md", "AGENTS.md", "tests"}
PRODUCT_DOC_PREFIXES = {("docs", "superpowers"), ("docs", "use-cases"), ("docs", "guide.md"),
                        ("docs", "guide.es.md"), ("docs", "assets"), ("docs", "launch"),
                        ("docs", "README.md"), ("docs", "README.es.md")}
# Safety copies kept by kb process; the processed notes are indexed instead.
EXCLUDED_PREFIXES = {("inbox", ".archive")}


def should_index(path: Path, vault_root: Path) -> bool:
    rel = path.relative_to(vault_root)
    if rel.parts[0] in EXCLUDED_PATHS or rel.parts[0] in PRODUCT_DOCS:
        return False
    if any(rel.parts[:len(p)] == p for p in PRODUCT_DOC_PREFIXES):
        return False
    if any(rel.parts[:len(p)] == p for p in EXCLUDED_PREFIXES):
        return False
    return True


def parse_frontmatter(text: str) -> tuple:
    match = re.match(r'^---\n(.*?)\n---\n?', text, re.DOTALL)
    if not match:
        return {}, text
    content = text[match.end():]
    meta = {}
    for line in match.group(1).splitlines():
        if ':' in line:
            key, _, val = line.partition(':')
            meta[key.strip()] = val.strip().strip('"').strip("'")
    return meta, content


def chunk_text(text: str, max_size: int = 1200, overlap: int = 150) -> list:
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
    chunks, current, current_len = [], [], 0
    for para in paragraphs:
        para_len = len(para)
        if current_len + para_len > max_size and current:
            chunks.append('\n\n'.join(current))
            tail = [current[-1]] if len(current[-1]) < overlap * 2 else []
            current, current_len = tail, sum(len(p) for p in tail)
        current.append(para)
        current_len += para_len
    if current:
        chunks.append('\n\n'.join(current))
    return chunks or [text[:max_size]]


def file_hash(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def load_state(state_file: Path = None) -> dict:
    state_file = state_file or STATE_FILE
    if state_file.exists():
        return json.loads(state_file.read_text())
    return {}


def save_state(state: dict, state_file: Path = None):
    state_file = state_file or STATE_FILE
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2))


def get_doc_type(path: Path) -> str:
    parts = path.parts
    if "memory-derived" in parts: return "memory-derived"
    if "articles" in parts:       return "article"
    if "courses" in parts:        return "course"
    if "research" in parts:       return "research"
    if "projects" in parts:       return "project"
    if "decisions" in parts:      return "decision"
    if "conversations" in parts:  return "conversation"
    if "wiki" in parts:           return "wiki"
    return "note"


def delete_chunks(col, rel_path: str) -> None:
    """Remove every chunk indexed for one vault file."""
    try:
        existing = col.get(where={"source_path": rel_path})
        if existing["ids"]:
            col.delete(ids=existing["ids"])
    except Exception as exc:  # index stays usable even if one delete fails
        print(f"  WARNING: could not remove old chunks of {rel_path}: {exc}", file=sys.stderr)


def index_vault(force: bool = False, model: str = None):
    if kb_paths is not None:
        # A shared KB_CHROMADB folder belongs to the first vault indexed there.
        kb_paths.claim_chromadb(VAULT)
        chromadb = kb_paths.import_chromadb()
    else:
        import chromadb
    embedder = None
    state_file = STATE_FILE
    if model:
        # Separate collection and state, so the default index stays as it was.
        if not kb_embed.is_downloaded(model):
            kb_embed.download(model)
        embedder = kb_embed.Embedder(model)
        state_file = DB_PATH / kb_embed.state_file_name(model)
    client = chromadb.PersistentClient(path=str(DB_PATH))
    if embedder:
        col = client.get_or_create_collection(
            name=kb_embed.collection_name(model),
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )
    else:
        col = client.get_or_create_collection(
            name="knowledge",
            metadata={"hnsw:space": "cosine"}
        )
    state = load_state(state_file)
    if embedder and not state:
        print(f"Building the {model} index for the first time; this can take a while.",
              file=sys.stderr, flush=True)
    indexed, skipped, updated, removed = 0, 0, 0, 0
    seen = set()
    # Exact-word index for hybrid search (no extra dependency; None if FTS5 is missing).
    kw = kb_keyword.connect(DB_PATH, create=True) if kb_keyword else None

    for md_file in sorted(VAULT.rglob("*.md")):
        if any(skip in md_file.parts for skip in SKIP_DIRS):
            continue
        if md_file.name in SKIP_FILES or md_file.name.startswith('.'):
            continue
        if not should_index(md_file, VAULT):
            continue

        rel_path = str(md_file.relative_to(VAULT))
        seen.add(rel_path)
        fhash = file_hash(md_file)

        need_vec = force or state.get(rel_path) != fhash
        need_kw = kw is not None and (force or kb_keyword.known_hash(kw, rel_path) != fhash)

        if not need_vec:
            skipped += 1
        if not need_vec and not need_kw:
            continue

        is_new = rel_path not in state
        text = md_file.read_text(encoding='utf-8', errors='ignore')
        if len(text.strip()) < 50:
            # Too short to index; drop chunks left from a longer earlier version.
            if need_vec and not is_new:
                delete_chunks(col, rel_path)
                state.pop(rel_path, None)
            if need_kw:
                kb_keyword.mark_skipped(kw, rel_path, fhash)
            continue

        meta, content = parse_frontmatter(text)

        if meta.get("status") in ("rejected", "superseded"):
            if need_vec:
                delete_chunks(col, rel_path)
                state[rel_path] = fhash
            if need_kw:
                kb_keyword.mark_skipped(kw, rel_path, fhash)
            continue

        doc_type = get_doc_type(md_file)
        chunks = chunk_text(content)
        title = meta.get("title", md_file.stem)

        if need_kw:
            kb_keyword.put_file(kw, rel_path, fhash, str(title), doc_type,
                                [(i, c) for i, c in enumerate(chunks) if c.strip()])

        if not need_vec:
            continue

        delete_chunks(col, rel_path)

        if embedder:
            keep = [(i, c) for i, c in enumerate(chunks) if c.strip()]
            texts = [kb_embed.context_text(title, kb_embed.section_for(content, c), c)
                     for _i, c in keep]
            vectors = embedder.embed_documents(texts) if texts else []
            if keep:
                col.upsert(
                    documents=[c for _i, c in keep],
                    embeddings=vectors,
                    ids=[f"{rel_path}::chunk_{i}" for i, _c in keep],
                    metadatas=[{
                        "source_path": rel_path,
                        "type": doc_type,
                        "title": title,
                        "date": meta.get("date", ""),
                        "tags": str(meta.get("tags", "")),
                        "chunk": i,
                        "total_chunks": len(chunks),
                    } for i, _c in keep],
                )
            chunks = []  # already stored

        for i, chunk in enumerate(chunks):
            if not chunk.strip():
                continue
            chunk_id = f"{rel_path}::chunk_{i}"
            col.upsert(
                documents=[chunk],
                ids=[chunk_id],
                metadatas=[{
                    "source_path": rel_path,
                    "type": doc_type,
                    "title": title,
                    "date": meta.get("date", ""),
                    "tags": str(meta.get("tags", "")),
                    "chunk": i,
                    "total_chunks": len(chunks),
                }]
            )

        state[rel_path] = fhash
        if is_new:
            indexed += 1
        else:
            updated += 1

    # Files that were indexed before but no longer exist (deleted, moved, or now
    # excluded) must not keep answering searches.
    for rel_path in sorted(set(state) - seen):
        delete_chunks(col, rel_path)
        del state[rel_path]
        removed += 1

    if kw is not None:
        for rel_path in sorted(kb_keyword.known_paths(kw) - seen):
            kb_keyword.remove_file(kw, rel_path)
        kw.commit()
        kw.close()

    save_state(state, state_file)
    total = col.count()
    print(f"Indexed: {indexed} new, {updated} updated, {skipped} unchanged")
    if removed:
        print(f"  Removed: {removed} deleted or excluded file(s)")
    print(f"  Total chunks in ChromaDB: {total}")
    print(f"  DB: {DB_PATH}")
    if model:
        print(f"  Model: {model}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Index vault in ChromaDB")
    parser.add_argument("--force", action="store_true", help="Re-index everything")
    parser.add_argument("--model", default=None,
                        help="Embedding model: default or multilingual-e5-small "
                             "(also KB_EMBED_MODEL)")
    args = parser.parse_args()
    selected = None
    if kb_embed is not None:
        try:
            selected = kb_embed.configured_model(args.model)
        except kb_embed.EmbedError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(2)
    elif args.model not in (None, "default"):
        print("ERROR: bin/kb_embed.py is missing; run kb update.", file=sys.stderr)
        sys.exit(2)
    try:
        index_vault(force=args.force, model=selected)
    except Exception as exc:
        if kb_embed is not None and isinstance(exc, kb_embed.EmbedError):
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)
        raise
