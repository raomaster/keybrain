#!/usr/bin/env python3
"""
kb-search-semantic — Semantic search over the vault using ChromaDB.
Usage: kb-search-semantic "query" [--results N] [--type article|decision|course|...]
                          [--json] [--min-score 0-100] [--unique-files]
                          [--max-tokens N] [--preview-chars N] [--hybrid]
Returns the most relevant chunks ready for an agent to read. Without the new
options the output is the same as in earlier versions.
"""

import sys
import os
import argparse
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import kb_keyword
except ImportError:  # keyword index is optional
    kb_keyword = None

VAULT = Path(os.environ.get("KB_VAULT", str(Path.home() / "Knowledge")))
DB_PATH = Path(os.environ.get("KB_CHROMADB", str(VAULT / ".chromadb")))


def fetch(col, query: str, n_results: int, doc_type: str = None,
          min_score: float = None, unique_files: bool = False) -> list:
    """Return up to n_results hits as dicts, best first."""
    where = {"type": doc_type} if doc_type else None
    total = col.count()
    # Ask for extra candidates when some will be dropped by the filters.
    n_query = n_results * 3 if (unique_files or min_score is not None) else n_results
    results = col.query(
        query_texts=[query],
        n_results=min(n_query, total),
        where=where,
        include=["documents", "metadatas", "distances"]
    )

    hits, seen_paths = [], set()
    for doc, meta, dist in zip(results["documents"][0], results["metadatas"][0],
                               results["distances"][0]):
        relevance = round((1 - dist) * 100, 1)
        path = meta.get("source_path", "")
        if min_score is not None and relevance < min_score:
            continue
        if unique_files and path in seen_paths:
            continue
        seen_paths.add(path)
        hits.append({
            "path": path,
            "title": meta.get("title", path),
            "type": meta.get("type", ""),
            "chunk": int(meta.get("chunk", 0)),
            "total_chunks": int(meta.get("total_chunks", 1)),
            "relevance": relevance,
            "text": doc.strip(),
        })
        if len(hits) >= n_results:
            break
    return hits


RRF_K = 60  # standard constant for reciprocal rank fusion


def fuse(vector_hits: list, keyword_hits: list, n_results: int,
         unique_files: bool = False) -> list:
    """Merge vector and exact-word results by reciprocal rank fusion."""
    merged = {}
    for source, hits in (("vector", vector_hits), ("keyword", keyword_hits)):
        for rank, hit in enumerate(hits):
            key = (hit["path"], hit["chunk"])
            entry = merged.get(key)
            if entry is None:
                entry = dict(hit, score=0.0, match=source)
                entry.setdefault("relevance", None)
                entry.pop("bm25", None)
                merged[key] = entry
            elif entry["match"] != source:
                entry["match"] = "both"
            entry["score"] += 1.0 / (RRF_K + rank + 1)
    ranked = sorted(merged.values(), key=lambda h: h["score"], reverse=True)
    out, seen_paths = [], set()
    for hit in ranked:
        if unique_files and hit["path"] in seen_paths:
            continue
        seen_paths.add(hit["path"])
        hit["score"] = round(hit["score"], 5)
        out.append(hit)
        if len(out) >= n_results:
            break
    return out


def find(col, query: str, n_results: int, doc_type: str = None,
         min_score: float = None, unique_files: bool = False,
         hybrid: bool = False) -> tuple:
    """Run one search and return (hits, mode); mode is "vector" or "hybrid"."""
    if not hybrid:
        return fetch(col, query, n_results, doc_type, min_score, unique_files), "vector"
    kw = kb_keyword.connect(DB_PATH) if kb_keyword else None
    if kw is None:
        print("Note: exact-word index not found; run kb-index to build it. "
              "Showing vector results only.", file=sys.stderr)
        return fetch(col, query, n_results, doc_type, min_score, unique_files), "vector"
    try:
        pool = max(n_results * 4, 20)
        vector_hits = fetch(col, query, pool, doc_type, min_score, False)
        keyword_hits = kb_keyword.search(kw, query, pool, doc_type)
    finally:
        kw.close()
    return fuse(vector_hits, keyword_hits, n_results, unique_files), "hybrid"


def apply_budget(hits: list, preview_chars: int, max_tokens: int = None) -> list:
    """Cut each text to preview_chars, then stop once max_tokens (~4 chars each) is spent."""
    budget = max_tokens * 4 if max_tokens else None
    out = []
    for hit in hits:
        text = hit["text"]
        if len(text) > preview_chars:
            text = text[:preview_chars] + "…"
        if budget is not None:
            if budget <= 0:
                break
            if len(text) > budget:
                text = text[:budget] + "…"
            budget -= len(text)
        out.append(dict(hit, text=text))
    return out


def print_text(query: str, hits: list, total: int) -> None:
    print(f'\nResults for: "{query}"')
    print(f"   ({len(hits)} most relevant chunks)\n")

    seen_paths = set()
    for hit in hits:
        chunk_label = (f" (part {hit['chunk'] + 1}/{hit['total_chunks']})"
                       if hit["total_chunks"] > 1 else "")
        seen_paths.add(hit["path"])

        print(f"{'─' * 60}")
        if hit.get("relevance") is None:
            score_label = "exact-word match"
        else:
            score_label = f"{hit['relevance']}% relevant"
        print(f"  {hit['title']}{chunk_label}  [{hit['type']}]  {score_label}")
        print(f"   {hit['path']}")
        print()
        print(hit["text"])
        print()

    print(f"{'─' * 60}")
    print(f"Source files: {', '.join(sorted(seen_paths))}")
    print(f"Total indexed: {total} chunks")


def emit_json(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def search(query: str, n_results: int = 6, doc_type: str = None,
           as_json: bool = False, min_score: float = None, unique_files: bool = False,
           max_tokens: int = None, preview_chars: int = 600,
           hybrid: bool = False) -> None:
    import chromadb
    if not DB_PATH.exists():
        if as_json:
            emit_json({"query": query, "results": [], "error": "ChromaDB not initialized. Run first: kb-index"})
        else:
            print("ERROR: ChromaDB not initialized. Run first: kb-index")
        sys.exit(1)

    client = chromadb.PersistentClient(path=str(DB_PATH))
    col = client.get_or_create_collection("knowledge")
    total = col.count()

    if total == 0:
        if as_json:
            emit_json({"query": query, "results": [], "total_indexed": 0, "error": "Index is empty. Run: kb-index"})
        else:
            print("Index is empty. Run: kb-index")
        sys.exit(0)

    hits, mode = find(col, query, n_results, doc_type, min_score, unique_files, hybrid)
    hits = apply_budget(hits, preview_chars, max_tokens)

    if as_json:
        payload = {"query": query, "results": hits, "total_indexed": total}
        if hybrid:
            payload["mode"] = mode
        emit_json(payload)
        return

    if not hits:
        print(f"No results for: {query}")
        return

    print_text(query, hits, total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Semantic search in the vault")
    parser.add_argument("query", nargs="+", help="Text to search")
    parser.add_argument("--results", "-n", type=int, default=6, help="Number of results")
    parser.add_argument("--type", "-t", help="Filter by type: article, decision, course, research, project, wiki")
    parser.add_argument("--json", action="store_true", help="Print results as JSON (for agents and scripts)")
    parser.add_argument("--min-score", type=float, default=None,
                        help="Drop results below this relevance (0-100)")
    parser.add_argument("--unique-files", action="store_true",
                        help="Keep only the best chunk of each file")
    parser.add_argument("--max-tokens", type=int, default=None,
                        help="Approximate token budget for all result text together")
    parser.add_argument("--preview-chars", type=int, default=600,
                        help="Maximum characters shown per result (default: 600)")
    parser.add_argument("--hybrid", action="store_true",
                        default=os.environ.get("KB_SEARCH_HYBRID", "").lower() in ("1", "true", "yes"),
                        help="Combine meaning-based results with exact-word matches "
                             "(also on with KB_SEARCH_HYBRID=true)")
    args = parser.parse_args()

    search(
        query=" ".join(args.query),
        n_results=args.results,
        doc_type=args.type,
        as_json=args.json,
        min_score=args.min_score,
        unique_files=args.unique_files,
        max_tokens=args.max_tokens,
        preview_chars=args.preview_chars,
        hybrid=args.hybrid,
    )
