"""Optional multilingual embedding model (KB_EMBED_MODEL)."""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from test_search_index_real import FAKES, LONG, REPO_ROOT, make_vault, write

sys.path.insert(0, str(REPO_ROOT / "bin"))
import kb_embed  # noqa: E402

MODEL = "multilingual-e5-small"
TINY = Path(__file__).parent / "fixtures" / "tiny-embed"
HAVE_RUNTIME = all(importlib.util.find_spec(m) for m in ("onnxruntime", "tokenizers", "numpy"))
needs_runtime = pytest.mark.skipif(not HAVE_RUNTIME,
                                   reason="onnxruntime, tokenizers and numpy come with chromadb")


def base_env(tmp_path, vault, **extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("KB_EMBED") and k not in ("KB_MODEL_CACHE", "KB_MODEL_BASE_URL")}
    env.update({
        "KB_VAULT": str(vault),
        "KB_CHROMADB": str(vault / ".chromadb"),
        "PYTHONPATH": str(FAKES),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_CACHE_HOME": str(tmp_path / "cache"),
    })
    env.update(extra)
    return env


def run(script, args, env):
    return subprocess.run([sys.executable, str(REPO_ROOT / "bin" / script)] + args,
                          capture_output=True, text=True, env=env)


def fake_db(vault):
    path = vault / ".chromadb" / "fake-chromadb.json"
    return json.loads(path.read_text()) if path.exists() else {}


# --- choosing the model ---------------------------------------------------

def test_default_is_the_builtin_model(tmp_path, monkeypatch):
    monkeypatch.delenv("KB_EMBED_MODEL", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert kb_embed.configured_model() is None
    assert kb_embed.collection_name(None) == "knowledge"
    assert kb_embed.state_file_name(None) == "index_state.json"


def test_model_from_env_and_config_file(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("KB_EMBED_MODEL", raising=False)
    cfg = tmp_path / "keybrain" / "embed-model"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(MODEL + "\n")
    assert kb_embed.configured_model() == MODEL
    monkeypatch.setenv("KB_EMBED_MODEL", "default")  # the variable wins
    assert kb_embed.configured_model() is None
    assert kb_embed.configured_model(MODEL) == MODEL  # and --model wins over both


def test_unknown_model_lists_the_choices(monkeypatch):
    monkeypatch.setenv("KB_EMBED_MODEL", "nope")
    with pytest.raises(kb_embed.EmbedError, match="default, multilingual-e5-small"):
        kb_embed.configured_model()


def test_context_puts_title_and_section_before_the_chunk():
    content = "# Intro\n\nHello.\n\n## Ports\n\nWe open 443 only.\n"
    assert kb_embed.section_for(content, "We open 443 only.") == "Ports"
    assert kb_embed.section_for(content, "missing text") == ""
    assert kb_embed.context_text("Firewall", "Ports", "We open 443 only.") == \
        "Firewall\nPorts\nWe open 443 only."
    assert kb_embed.context_text("Ports", "Ports", "x") == "Ports\nx"


# --- download -------------------------------------------------------------

def fake_hub(tmp_path):
    """A file:// copy of the model repo layout, holding the tiny test files."""
    spec = kb_embed.MODELS[MODEL]
    root = tmp_path / "hub"
    files = {}
    for name, (remote, _sha, _size) in spec["files"].items():
        target = root / spec["repo"] / "resolve" / spec["revision"] / remote
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TINY / name, target)
        data = target.read_bytes()
        files[name] = (remote, hashlib.sha256(data).hexdigest(), len(data))
    return root.as_uri(), files


def test_download_checks_each_file(tmp_path, monkeypatch):
    base, files = fake_hub(tmp_path)
    monkeypatch.setitem(kb_embed.MODELS[MODEL], "files", files)
    dest = tmp_path / "models" / MODEL
    kb_embed.download(MODEL, dest=dest, base_url=base, log=open(os.devnull, "w"))
    assert kb_embed.is_downloaded(MODEL, dest)
    assert sorted(p.name for p in dest.iterdir()) == ["model.onnx", "tokenizer.json"]


def test_download_refuses_a_file_with_the_wrong_checksum(tmp_path, monkeypatch):
    base, files = fake_hub(tmp_path)
    remote, _sha, size = files["model.onnx"]
    files["model.onnx"] = (remote, "0" * 64, size)
    monkeypatch.setitem(kb_embed.MODELS[MODEL], "files", files)
    dest = tmp_path / "models" / MODEL
    with pytest.raises(kb_embed.EmbedError, match="checksum"):
        kb_embed.download(MODEL, dest=dest, base_url=base, log=open(os.devnull, "w"))
    assert not (dest / "model.onnx").exists()
    assert not list(dest.glob("*.part"))


def test_failed_download_leaves_the_index_alone(tmp_path):
    vault = make_vault(tmp_path)
    env = base_env(tmp_path, vault)
    assert run("kb-index.py", [], env).returncode == 0
    before = fake_db(vault)
    env.update(KB_EMBED_MODEL=MODEL, KB_MODEL_BASE_URL=(tmp_path / "nowhere").as_uri())
    result = run("kb-index.py", [], env)
    assert result.returncode == 1
    assert "Nothing in your index was changed" in result.stderr
    assert "/intfloat/multilingual-e5-small/resolve/" in result.stderr
    assert fake_db(vault) == before
    assert not (vault / ".chromadb" / kb_embed.state_file_name(MODEL)).exists()


def test_unknown_model_stops_index_and_search(tmp_path):
    vault = make_vault(tmp_path)
    env = base_env(tmp_path, vault, KB_EMBED_MODEL="nope")
    for script, args in (("kb-index.py", []), ("kb-search-semantic.py", ["vector"])):
        result = run(script, args, env)
        assert result.returncode == 2
        assert "Unknown embedding model 'nope'" in result.stderr


# --- indexing and search with the model (tiny stand-in) --------------------

@needs_runtime
def test_model_index_is_separate_from_the_default_one(tmp_path):
    vault = make_vault(tmp_path)
    env = base_env(tmp_path, vault, KB_EMBED_MODEL=MODEL, KB_EMBED_MODEL_DIR=str(TINY))
    result = run("kb-index.py", [], env)
    assert result.returncode == 0, result.stderr
    assert "Indexed: 2 new, 0 updated, 0 unchanged" in result.stdout
    assert "Model: multilingual-e5-small" in result.stdout
    assert "for the first time" in result.stderr
    db = fake_db(vault)
    rows = db["knowledge-multilingual-e5-small"]
    assert rows and all(len(r["emb"]) == 16 for r in rows.values())
    assert not db.get("knowledge")
    assert (vault / ".chromadb" / "index_state-multilingual-e5-small.json").exists()
    assert not (vault / ".chromadb" / "index_state.json").exists()

    again = run("kb-index.py", [], env)
    assert "Indexed: 0 new, 0 updated, 2 unchanged" in again.stdout
    assert "for the first time" not in again.stderr

    env.pop("KB_EMBED_MODEL")
    default = run("kb-index.py", [], env)
    assert "Indexed: 2 new, 0 updated, 0 unchanged" in default.stdout
    assert "Model:" not in default.stdout
    assert len(fake_db(vault)["knowledge"]) == len(rows)


@needs_runtime
def test_search_reads_the_model_index(tmp_path):
    vault = make_vault(tmp_path)
    write(vault, "raw/articles/pasta.md",
          "Cooking pasta with tomato sauce, garlic and olive oil.\n\n" + LONG,
          title="Pasta recipe")
    env = base_env(tmp_path, vault, KB_EMBED_MODEL=MODEL, KB_EMBED_MODEL_DIR=str(TINY))
    assert run("kb-index.py", [], env).returncode == 0
    result = run("kb-search-semantic.py", ["tomato sauce recipe", "--json", "-n", "1"], env)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["model"] == MODEL
    assert data["results"][0]["path"] == "raw/articles/pasta.md"
    assert result.stderr == ""


@needs_runtime
def test_search_falls_back_until_the_model_index_exists(tmp_path):
    vault = make_vault(tmp_path)
    env = base_env(tmp_path, vault, KB_EMBED_MODEL_DIR=str(TINY))
    assert run("kb-index.py", [], env).returncode == 0  # default index only
    plain = run("kb-search-semantic.py", ["vector database", "--json"], env)
    assert "model" not in json.loads(plain.stdout)

    env["KB_EMBED_MODEL"] = MODEL
    result = run("kb-search-semantic.py", ["vector database", "--json"], env)
    assert result.returncode == 0, result.stderr
    assert "is not built yet; run kb-index" in result.stderr
    data = json.loads(result.stdout)
    assert data["model"] == "default"
    assert data["results"]


@needs_runtime
def test_eval_reports_the_model(tmp_path):
    vault = make_vault(tmp_path)
    env = base_env(tmp_path, vault, KB_EMBED_MODEL_DIR=str(TINY))
    assert run("kb-index.py", ["--model", MODEL], env).returncode == 0
    questions = vault / "eval" / "questions.json"
    questions.parent.mkdir()
    questions.write_text(json.dumps([
        {"question": "vector database", "expected": ["wiki/concepts/vectors.md"]}]))
    result = run("kb-eval.py", ["--model", MODEL, "--mode", "vector"], env)
    assert result.returncode == 0, result.stderr
    assert "model multilingual-e5-small" in result.stdout
    as_json = run("kb-eval.py", ["--model", MODEL, "--mode", "vector", "--json"], env)
    assert json.loads(as_json.stdout)[0]["model"] == MODEL
    plain = run("kb-eval.py", ["--mode", "vector", "--json"], env)
    assert "model" not in json.loads(plain.stdout)[0]


def test_quiet_native_stderr_hides_only_inside_the_block(tmp_path):
    script = tmp_path / "noisy.py"
    script.write_text(
        "import os, sys\n"
        f"sys.path.insert(0, {str(REPO_ROOT / 'bin')!r})\n"
        "import kb_embed\n"
        "with kb_embed.quiet_native_stderr():\n"
        "    os.write(2, b'native noise\\n')\n"
        "os.write(2, b'kept\\n')\n")
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stderr == "kept\n"
