"""
kb_keyword — exact-word index for hybrid search, built on SQLite FTS5.

FTS5 ships with Python's sqlite3, so this adds no dependency. The index lives
next to ChromaDB in keyword.sqlite and keeps its own record of which file
version it holds, so it fills itself in on the first kb-index run after an
update without re-embedding anything.

If this Python's SQLite was built without FTS5, every function here reports
that the index is unavailable and callers fall back to vector search only.
"""

import re
import sqlite3
from pathlib import Path

FILE_NAME = "keyword.sqlite"
WORD = re.compile(r"\w+", re.UNICODE)


def db_path(chromadb_dir: Path) -> Path:
    return Path(chromadb_dir) / FILE_NAME


def connect(chromadb_dir: Path, create: bool = False):
    """Open the index, or return None when it doesn't exist or FTS5 is missing."""
    path = db_path(chromadb_dir)
    if not create and not path.exists():
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        con = sqlite3.connect(str(path))
        con.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5("
            "path UNINDEXED, title, type UNINDEXED, chunk UNINDEXED, "
            "total_chunks UNINDEXED, body, "
            "tokenize = 'unicode61 remove_diacritics 2')"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, hash TEXT)"
        )
        return con
    except sqlite3.OperationalError:
        return None


def known_hash(con, rel_path: str):
    row = con.execute("SELECT hash FROM files WHERE path = ?", (rel_path,)).fetchone()
    return row[0] if row else None


def remove_file(con, rel_path: str) -> None:
    con.execute("DELETE FROM chunks WHERE path = ?", (rel_path,))
    con.execute("DELETE FROM files WHERE path = ?", (rel_path,))


def put_file(con, rel_path: str, fhash: str, title: str, doc_type: str, chunks: list) -> None:
    """Replace every chunk of one file. chunks is a list of (index, text)."""
    remove_file(con, rel_path)
    total = len(chunks)
    con.executemany(
        "INSERT INTO chunks (path, title, type, chunk, total_chunks, body) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [(rel_path, title, doc_type, i, total, text) for i, text in chunks],
    )
    con.execute("INSERT INTO files (path, hash) VALUES (?, ?)", (rel_path, fhash))


def mark_skipped(con, rel_path: str, fhash: str) -> None:
    """Remember a file version that has no searchable chunks (too short, rejected)."""
    remove_file(con, rel_path)
    con.execute("INSERT INTO files (path, hash) VALUES (?, ?)", (rel_path, fhash))


def known_paths(con) -> set:
    return {row[0] for row in con.execute("SELECT path FROM files")}


def match_query(query: str) -> str:
    """Turn free text into a safe FTS5 query: any of the words, each quoted."""
    words = [w for w in WORD.findall(query) if len(w) > 1]
    return " OR ".join('"' + w.replace('"', '') + '"' for w in words)


def search(con, query: str, limit: int, doc_type: str = None) -> list:
    """Best keyword matches first, as dicts shaped like vector hits."""
    expr = match_query(query)
    if not expr:
        return []
    sql = ("SELECT path, title, type, chunk, total_chunks, body, bm25(chunks) "
           "FROM chunks WHERE chunks MATCH ?")
    params = [expr]
    if doc_type:
        sql += " AND type = ?"
        params.append(doc_type)
    sql += " ORDER BY bm25(chunks) LIMIT ?"
    params.append(limit)
    try:
        rows = con.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []
    return [{
        "path": path,
        "title": title or path,
        "type": typ or "",
        "chunk": int(chunk),
        "total_chunks": int(total),
        "text": (body or "").strip(),
        "bm25": score,
    } for path, title, typ, chunk, total, body, score in rows]
