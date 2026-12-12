"""kb-eval: search quality report on the user's own questions."""
import json

from test_search_index_real import LONG, make_vault, run, write


def setup_vault(tmp_path):
    vault = make_vault(tmp_path)
    write(vault, "decisions/firewall.md",
          "Opened port 8443 for the ingress controller after review.\n\n" + LONG,
          title="Ingress rule")
    run("kb-index.py", [], vault)
    (vault / "eval").mkdir()
    (vault / "eval" / "questions.json").write_text(json.dumps([
        {"question": "8443", "expected": ["decisions/firewall.md"]},
        {"question": "vector database embeddings", "expected": "wiki/concepts/vectors.md"},
    ]))
    return vault


def test_eval_reports_both_modes(tmp_path):
    vault = setup_vault(tmp_path)
    out = run("kb-eval.py", ["--json", "-n", "3"], vault)
    assert out.returncode == 0, out.stderr
    reports = {r["mode"]: r for r in json.loads(out.stdout)}
    assert set(reports) == {"vector", "hybrid"}
    assert reports["hybrid"]["questions"] == 2
    # The exact port number is found once exact words count.
    assert "8443" not in reports["hybrid"]["missed"]
    assert reports["hybrid"]["found_top_k"] >= reports["vector"]["found_top_k"]
    assert reports["hybrid"]["avg_tokens"] > 0


def test_eval_text_output(tmp_path):
    vault = setup_vault(tmp_path)
    out = run("kb-eval.py", ["--mode", "hybrid"], vault)
    assert out.returncode == 0, out.stderr
    assert "Search evaluation: 2 question(s)" in out.stdout
    assert "hybrid" in out.stdout


def test_eval_without_questions_explains_format(tmp_path):
    vault = make_vault(tmp_path)
    out = run("kb-eval.py", [], vault)
    assert out.returncode == 1
    assert "No questions file" in out.stdout


def test_eval_rejects_item_without_expected(tmp_path):
    vault = make_vault(tmp_path)
    (vault / "eval").mkdir()
    (vault / "eval" / "questions.json").write_text('[{"question": "x"}]')
    out = run("kb-eval.py", [], vault)
    assert out.returncode == 1
    assert "needs a question and at least one expected file" in out.stdout
