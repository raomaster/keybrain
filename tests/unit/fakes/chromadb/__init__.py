"""Minimal stand-in for chromadb used by the unit tests.

It keeps collections in a JSON file inside the client path, so the real
kb-index.py and kb-search-semantic.py can run in subprocesses without the
chromadb package or an embedding model. Query distance is word overlap:
deterministic and good enough to test filtering, ordering and output.
"""
import json
import re
from pathlib import Path


def _words(text):
    return set(re.findall(r"\w+", text.lower()))


def _matches(meta, where):
    return not where or all(meta.get(k) == v for k, v in where.items())


class Collection:
    def __init__(self, client, name):
        self._client = client
        self._name = name

    @property
    def _rows(self):
        return self._client._data.setdefault(self._name, {})

    def count(self):
        return len(self._rows)

    def get(self, where=None):
        ids = sorted(i for i, row in self._rows.items() if _matches(row["meta"], where))
        return {"ids": ids, "metadatas": [self._rows[i]["meta"] for i in ids]}

    def delete(self, ids=None):
        for i in ids or []:
            self._rows.pop(i, None)
        self._client._save()

    def upsert(self, documents, ids, metadatas):
        for doc, i, meta in zip(documents, ids, metadatas):
            self._rows[i] = {"doc": doc, "meta": meta}
        self._client._save()

    def query(self, query_texts, n_results, where=None, include=None):
        q = _words(query_texts[0])
        scored = []
        for i, row in self._rows.items():
            if not _matches(row["meta"], where):
                continue
            overlap = len(q & _words(row["doc"])) / max(len(q), 1)
            scored.append((round(1 - overlap, 4), i))
        scored.sort()
        top = scored[:n_results]
        return {
            "ids": [[i for _, i in top]],
            "documents": [[self._rows[i]["doc"] for _, i in top]],
            "metadatas": [[self._rows[i]["meta"] for _, i in top]],
            "distances": [[d for d, _ in top]],
        }


class PersistentClient:
    def __init__(self, path):
        self._file = Path(path) / "fake-chromadb.json"
        self._file.parent.mkdir(parents=True, exist_ok=True)
        self._data = json.loads(self._file.read_text()) if self._file.exists() else {}

    def _save(self):
        self._file.write_text(json.dumps(self._data))

    def get_or_create_collection(self, name, metadata=None):
        self._data.setdefault(name, {})
        self._save()
        return Collection(self, name)
