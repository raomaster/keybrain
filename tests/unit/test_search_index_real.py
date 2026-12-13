"""Run the real kb-index.py and kb-search-semantic.py against a fake chromadb.

Unlike test_index.py, these tests execute the shipped scripts, so a change
to indexing or search behavior is caught here.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
FAKES = Path(__file__).parent / "fakes"

LONG = "This sentence makes the note long enough to be indexed by KeyBrain. "


def run(script, args, vault):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_CHROMADB"] = str(vault / ".chromadb")
    env["PYTHONPATH"] = str(FAKES)
    return subprocess.run(
        [sys.executable, str(REPO_ROOT / "bin" / script)] + args,
        capture_output=True, text=True, env=env,
    )


def write(vault, rel, body, title=None):
    path = vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    fm = f'---\ntitle: "{title}"\n---\n\n' if title else ""
    path.write_text(fm + body)
    return path


def make_vault(tmp_path):
    vault = tmp_path / "Knowledge"
    write(vault, "raw/articles/rag.md",
          "Retrieval augmented generation uses a vector database for search.\n\n" + LONG,
          title="RAG basics")
    write(vault, "wiki/concepts/vectors.md",
          "A vector database stores embeddings for similarity search.\n\n" + LONG,
          title="Vector databases")
    return vault


def test_index_counts_new_then_unchanged(tmp_path):
    vault = make_vault(tmp_path)
    first = run("kb-index.py", [], vault)
    assert first.returncode == 0, first.stderr
    assert "Indexed: 2 new, 0 updated, 0 unchanged" in first.stdout
    second = run("kb-index.py", [], vault)
    assert "Indexed: 0 new, 0 updated, 2 unchanged" in second.stdout
    assert "Removed" not in second.stdout


def test_index_counts_changed_file_as_updated(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    write(vault, "wiki/concepts/vectors.md", "Changed text about vectors.\n\n" + LONG)
    result = run("kb-index.py", [], vault)
    assert "Indexed: 0 new, 1 updated, 1 unchanged" in result.stdout


def test_index_removes_deleted_file(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    (vault / "wiki/concepts/vectors.md").unlink()
    result = run("kb-index.py", [], vault)
    assert "Removed: 1 deleted or excluded file(s)" in result.stdout
    assert "Total chunks in ChromaDB: 1" in result.stdout
    search = run("kb-search-semantic.py", ["vector", "--json"], vault)
    paths = [r["path"] for r in json.loads(search.stdout)["results"]]
    assert paths == ["raw/articles/rag.md"]
    state = json.loads((vault / ".chromadb/index_state.json").read_text())
    assert "wiki/concepts/vectors.md" not in state


def test_index_removes_file_that_became_too_short(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    (vault / "wiki/concepts/vectors.md").write_text("tiny")
    result = run("kb-index.py", [], vault)
    assert "Total chunks in ChromaDB: 1" in result.stdout


def test_index_skips_rejected_status(tmp_path):
    vault = make_vault(tmp_path)
    write(vault, "decisions/old.md", "---\nstatus: rejected\n---\n\n" + LONG)
    result = run("kb-index.py", [], vault)
    assert "Total chunks in ChromaDB: 2" in result.stdout


def test_search_default_output_format_unchanged(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    result = run("kb-search-semantic.py", ["vector", "database"], vault)
    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert out.startswith('\nResults for: "vector database"\n   (2 most relevant chunks)\n')
    assert "  RAG basics  [article]  100.0% relevant\n   raw/articles/rag.md\n" in out
    assert "Source files: raw/articles/rag.md, wiki/concepts/vectors.md" in out
    assert out.rstrip().endswith("Total indexed: 2 chunks")


def test_search_default_preview_is_600_chars(tmp_path):
    vault = tmp_path / "Knowledge"
    write(vault, "raw/articles/long.md", "vector " + "x" * 1000, title="Long")
    run("kb-index.py", [], vault)
    out = run("kb-search-semantic.py", ["vector"], vault).stdout
    assert ("vector " + "x" * 593 + "…") in out


def test_search_json(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    data = json.loads(run("kb-search-semantic.py", ["vector", "--json"], vault).stdout)
    assert data["query"] == "vector"
    assert data["total_indexed"] == 2
    first = data["results"][0]
    assert set(first) == {"path", "title", "type", "chunk", "total_chunks", "relevance", "text"}


def test_search_min_score_filters(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    # "embeddings" only appears in vectors.md: rag.md scores 50% for this query.
    data = json.loads(run("kb-search-semantic.py",
                          ["embeddings", "retrieval", "--json", "--min-score", "60"], vault).stdout)
    assert len(data["results"]) == 0
    data = json.loads(run("kb-search-semantic.py",
                          ["embeddings", "retrieval", "--json", "--min-score", "40"], vault).stdout)
    assert len(data["results"]) == 2


def test_search_unique_files(tmp_path):
    vault = tmp_path / "Knowledge"
    paragraphs = "\n\n".join(f"vector paragraph {i} " + "y" * 400 for i in range(6))
    write(vault, "raw/articles/big.md", paragraphs, title="Big")
    write(vault, "raw/articles/small.md", "vector small note. " + LONG, title="Small")
    run("kb-index.py", [], vault)
    all_hits = json.loads(run("kb-search-semantic.py", ["vector", "--json"], vault).stdout)["results"]
    assert len({h["path"] for h in all_hits}) < len(all_hits)
    unique = json.loads(run("kb-search-semantic.py",
                            ["vector", "--json", "--unique-files"], vault).stdout)["results"]
    assert sorted(h["path"] for h in unique) == ["raw/articles/big.md", "raw/articles/small.md"]


def test_search_max_tokens_limits_total_text(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    data = json.loads(run("kb-search-semantic.py",
                          ["vector", "--json", "--max-tokens", "10"], vault).stdout)
    total_chars = sum(len(r["text"].rstrip("…")) for r in data["results"])
    assert total_chars <= 40


def test_search_without_index_fails_cleanly(tmp_path):
    vault = tmp_path / "Knowledge"
    vault.mkdir()
    result = run("kb-search-semantic.py", ["anything"], vault)
    assert result.returncode == 1
    assert "ChromaDB not initialized" in result.stdout


def test_index_skips_inbox_archive_copies(tmp_path):
    vault = make_vault(tmp_path)
    write(vault, "inbox/pending.md", "A pending inbox note about vector search.\n\n" + LONG)
    write(vault, "inbox/.archive/20260101-000000/rag.md", "Archived copy of the RAG note.\n\n" + LONG)
    result = run("kb-index.py", [], vault)
    assert result.returncode == 0, result.stderr
    assert "Indexed: 3 new" in result.stdout
