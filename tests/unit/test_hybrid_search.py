"""Exact-word index and opt-in hybrid search (phase 1)."""
import json
import sqlite3

from test_search_index_real import LONG, make_vault, run, write


def keyword_rows(vault):
    con = sqlite3.connect(str(vault / ".chromadb" / "keyword.sqlite"))
    try:
        return sorted(r[0] for r in con.execute("SELECT DISTINCT path FROM chunks"))
    finally:
        con.close()


def test_index_builds_keyword_index_without_changing_output(tmp_path):
    vault = make_vault(tmp_path)
    first = run("kb-index.py", [], vault)
    assert first.returncode == 0, first.stderr
    assert "Indexed: 2 new, 0 updated, 0 unchanged" in first.stdout
    assert keyword_rows(vault) == ["raw/articles/rag.md", "wiki/concepts/vectors.md"]


def test_keyword_index_fills_in_for_an_existing_vector_index(tmp_path):
    """After an update, the vector index exists but keyword.sqlite doesn't yet."""
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    (vault / ".chromadb" / "keyword.sqlite").unlink()
    second = run("kb-index.py", [], vault)
    assert "Indexed: 0 new, 0 updated, 2 unchanged" in second.stdout
    assert keyword_rows(vault) == ["raw/articles/rag.md", "wiki/concepts/vectors.md"]


def test_keyword_index_drops_deleted_files(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    (vault / "wiki/concepts/vectors.md").unlink()
    run("kb-index.py", [], vault)
    assert keyword_rows(vault) == ["raw/articles/rag.md"]


def test_hybrid_finds_exact_terms_the_vectors_miss(tmp_path):
    vault = make_vault(tmp_path)
    write(vault, "decisions/firewall.md",
          "Opened port 8443 for the ingress controller after review.\n\n" + LONG,
          title="Ingress rule")
    run("kb-index.py", [], vault)
    out = run("kb-search-semantic.py", ["8443", "--json", "--hybrid", "-n", "2"], vault)
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout)
    assert data["mode"] == "hybrid"
    top = data["results"][0]
    assert top["path"] == "decisions/firewall.md"
    assert top["match"] in ("keyword", "both")


def test_hybrid_ignores_accents(tmp_path):
    vault = make_vault(tmp_path)
    write(vault, "wiki/concepts/vigilancia.md",
          "La vigilancia epidemiológica usa notificación semanal.\n\n" + LONG,
          title="Vigilancia")
    run("kb-index.py", [], vault)
    out = run("kb-search-semantic.py", ["epidemiologica notificacion", "--json", "--hybrid"], vault)
    paths = [r["path"] for r in json.loads(out.stdout)["results"]]
    assert paths[0] == "wiki/concepts/vigilancia.md"


def test_hybrid_env_var_turns_it_on(tmp_path, monkeypatch):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    monkeypatch.setenv("KB_SEARCH_HYBRID", "true")
    out = run("kb-search-semantic.py", ["vector", "--json"], vault)
    assert json.loads(out.stdout)["mode"] == "hybrid"


def test_hybrid_without_keyword_index_falls_back(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    (vault / ".chromadb" / "keyword.sqlite").unlink()
    out = run("kb-search-semantic.py", ["vector", "--json", "--hybrid"], vault)
    assert out.returncode == 0
    data = json.loads(out.stdout)
    assert data["mode"] == "vector"
    assert data["results"]
    assert "run kb-index" in out.stderr


def test_default_search_has_no_mode_field(tmp_path):
    vault = make_vault(tmp_path)
    run("kb-index.py", [], vault)
    out = run("kb-search-semantic.py", ["vector", "--json"], vault)
    assert "mode" not in json.loads(out.stdout)


def test_hybrid_text_output_labels_exact_matches(tmp_path):
    vault = make_vault(tmp_path)
    write(vault, "decisions/firewall.md",
          "Opened port 8443 for the ingress controller after review.\n\n" + LONG,
          title="Ingress rule")
    run("kb-index.py", [], vault)
    out = run("kb-search-semantic.py", ["8443", "--hybrid", "-n", "3"], vault)
    assert "Ingress rule" in out.stdout
