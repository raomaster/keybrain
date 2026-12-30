#!/usr/bin/env python3
"""
kb-eval — Measure how well search finds the right notes, and how many tokens it costs.

Usage: kb-eval [--questions FILE] [--results N] [--mode vector|hybrid|both]
               [--max-tokens N] [--json] [--model NAME]

The questions file (default: eval/questions.json in your vault) is a JSON list:

  [
    {"question": "¿Qué puerto abrimos para el ingress?",
     "expected": ["decisions/firewall.md"]},
    ...
  ]

"expected" lists the vault files that hold the answer; a question counts as
found when any of them appears in the results. Write 30 to 50 real questions
and run kb-eval before and after any change to search.

To compare embedding models, run it once per model, for example:
  kb eval --model default
  kb eval --model multilingual-e5-small
"""

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

VAULT = Path(os.environ.get("KB_VAULT", str(Path.home() / "Knowledge")))
HERE = Path(__file__).resolve().parent


def load_search():
    spec = importlib.util.spec_from_file_location("kb_search", HERE / "kb-search-semantic.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_questions(path: Path) -> list:
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for i, item in enumerate(data, 1):
        q = str(item.get("question", "")).strip()
        expected = item.get("expected", [])
        if isinstance(expected, str):
            expected = [expected]
        if not q or not expected:
            raise ValueError(f"item {i} needs a question and at least one expected file")
        out.append({"question": q, "expected": [str(e) for e in expected]})
    return out


def evaluate(search_mod, col, questions: list, n_results: int, hybrid: bool,
             max_tokens: int = None, embedder=None) -> dict:
    found_1 = found_k = 0
    rr_total = 0.0
    tokens_total = 0
    misses = []
    for item in questions:
        hits, mode = search_mod.find(col, item["question"], n_results, hybrid=hybrid,
                                     unique_files=True, embedder=embedder)
        hits = search_mod.apply_budget(hits, 600, max_tokens)
        paths = [h["path"] for h in hits]
        tokens_total += sum(len(h["text"]) for h in hits) // 4
        rank = next((i for i, p in enumerate(paths) if p in item["expected"]), None)
        if rank is None:
            misses.append(item["question"])
            continue
        found_k += 1
        if rank == 0:
            found_1 += 1
        rr_total += 1.0 / (rank + 1)
    n = len(questions) or 1
    return {
        "mode": mode if questions else ("hybrid" if hybrid else "vector"),
        "questions": len(questions),
        "found_first": round(100 * found_1 / n, 1),
        "found_top_k": round(100 * found_k / n, 1),
        "mrr": round(rr_total / n, 3),
        "avg_tokens": round(tokens_total / n),
        "missed": misses,
    }


def main():
    parser = argparse.ArgumentParser(description="Measure search quality on your own questions")
    parser.add_argument("--questions", default=str(VAULT / "eval" / "questions.json"),
                        help="JSON file with questions and expected files")
    parser.add_argument("--results", "-n", type=int, default=5, help="Results per question (k)")
    parser.add_argument("--mode", choices=["vector", "hybrid", "both"], default="both")
    parser.add_argument("--max-tokens", type=int, default=None,
                        help="Token budget per question, as agents would use it")
    parser.add_argument("--json", action="store_true", help="Print the report as JSON")
    parser.add_argument("--model", default=None,
                        help="Embedding model to test: default or multilingual-e5-small "
                             "(also KB_EMBED_MODEL)")
    args = parser.parse_args()

    qpath = Path(args.questions)
    if not qpath.exists():
        print(f"No questions file at {qpath}.")
        print("Create it as a JSON list of {\"question\": ..., \"expected\": [\"path/in/vault.md\"]}.")
        sys.exit(1)
    try:
        questions = load_questions(qpath)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"Could not read {qpath}: {exc}")
        sys.exit(1)

    search_mod = load_search()
    model = None
    if search_mod.kb_embed is not None:
        try:
            model = search_mod.kb_embed.configured_model(args.model)
        except search_mod.kb_embed.EmbedError as exc:
            print(f"ERROR: {exc}")
            sys.exit(2)
    if search_mod.kb_paths is not None:
        chromadb = search_mod.kb_paths.import_chromadb()
    else:
        import chromadb
    if not search_mod.DB_PATH.exists():
        print("ERROR: ChromaDB not initialized: the search index is not built yet. Fix: kb index")
        sys.exit(1)
    client = chromadb.PersistentClient(path=str(search_mod.DB_PATH))
    col, embedder, model_used = search_mod.open_collection(client, model)

    modes = ["vector", "hybrid"] if args.mode == "both" else [args.mode]
    reports = [evaluate(search_mod, col, questions, args.results, m == "hybrid", args.max_tokens,
                        embedder)
               for m in modes]
    if model:
        for r in reports:
            r["model"] = model_used or "default"

    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return

    header = f"Search evaluation: {len(questions)} question(s), top {args.results}"
    if model:
        header += f", model {model_used or 'default'}"
    print(header + "\n")
    print(f"  {'mode':<8} {'1st':>6} {'top-k':>7} {'MRR':>6} {'tokens':>7}")
    for r in reports:
        print(f"  {r['mode']:<8} {r['found_first']:>5}% {r['found_top_k']:>6}% "
              f"{r['mrr']:>6} {r['avg_tokens']:>7}")
    for r in reports:
        if r["missed"]:
            print(f"\nNot found with {r['mode']}:")
            for q in r["missed"]:
                print(f"  - {q}")


if __name__ == "__main__":
    main()
