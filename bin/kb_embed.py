"""Optional multilingual embeddings for KeyBrain.

Off by default. Without KB_EMBED_MODEL (or the config file below) KeyBrain
keeps using ChromaDB's built-in model and the "knowledge" collection, exactly
as before.

With a model selected, kb-index builds a separate collection for it next to
the old one, and kb-search-semantic reads from that collection. The model runs
on the CPU with onnxruntime and tokenizers, which ChromaDB already installs,
so nothing new has to be installed. The model files are downloaded once, on
the first kb-index run, and checked against a fixed SHA-256.

Choose the model in either place (the environment variable wins):
  KB_EMBED_MODEL=multilingual-e5-small
  ~/.config/keybrain/embed-model   (one line: the model name)
"default" in either place means ChromaDB's built-in model.
"""

import contextlib
import hashlib
import os
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

# onnxruntime sends usage events to Microsoft unless this is set before it
# starts (see TELEMETRY_OFF in kb_paths.py). A value you set yourself wins.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

DEFAULT = "default"
BASE_URL = "https://huggingface.co"

MODELS = {
    "multilingual-e5-small": {
        "repo": "intfloat/multilingual-e5-small",
        "revision": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
        # local name: (path in the repo, sha256, size in bytes)
        "files": {
            "model.onnx": ("onnx/model.onnx",
                           "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665",
                           470268510),
            "tokenizer.json": ("onnx/tokenizer.json",
                               "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
                               17082730),
        },
        "query_prefix": "query: ",
        "doc_prefix": "passage: ",
        "max_length": 512,
    },
}


class EmbedError(Exception):
    """A problem the user can fix; the message says how."""


def config_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "keybrain" / "embed-model"


def choices() -> str:
    return ", ".join([DEFAULT] + sorted(MODELS))


def configured_model(override: str = None):
    """Return the selected model name, or None for ChromaDB's built-in model."""
    name = override
    if name is None:
        name = os.environ.get("KB_EMBED_MODEL")
    if name is None:
        cfg = config_file()
        if cfg.is_file():
            name = cfg.read_text(encoding="utf-8", errors="ignore").strip()
    name = (name or "").strip()
    if not name or name == DEFAULT:
        return None
    if name not in MODELS:
        raise EmbedError(f"Unknown embedding model '{name}'. Use one of: {choices()}.")
    return name


def collection_name(model) -> str:
    return "knowledge" if not model else f"knowledge-{model}"


def state_file_name(model) -> str:
    return "index_state.json" if not model else f"index_state-{model}.json"


def model_dir(model) -> Path:
    custom = os.environ.get("KB_EMBED_MODEL_DIR")
    if custom:
        return Path(custom)
    cache = os.environ.get("KB_MODEL_CACHE")
    if not cache:
        base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
        cache = str(Path(base) / "keybrain" / "models")
    return Path(cache) / model


def is_downloaded(model, path: Path = None) -> bool:
    path = path or model_dir(model)
    return all((path / name).is_file() for name in MODELS[model]["files"])


def file_urls(model, base_url: str = None) -> dict:
    spec = MODELS[model]
    base = (base_url or os.environ.get("KB_MODEL_BASE_URL") or BASE_URL).rstrip("/")
    return {name: f"{base}/{spec['repo']}/resolve/{spec['revision']}/{remote}"
            for name, (remote, _sha, _size) in spec["files"].items()}


def download(model, dest: Path = None, base_url: str = None, log=sys.stderr) -> Path:
    """Fetch the model files that are missing; check each one's SHA-256."""
    spec = MODELS[model]
    dest = dest or model_dir(model)
    dest.mkdir(parents=True, exist_ok=True)
    urls = file_urls(model, base_url)
    for name, (_remote, sha, size) in spec["files"].items():
        target = dest / name
        if target.is_file():
            continue
        mb = max(1, round(size / 1_000_000))
        print(f"Downloading {model}: {name} ({mb} MB, only once)...", file=log, flush=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(dest), suffix=".part")
        tmp = Path(tmp_name)
        digest = hashlib.sha256()
        try:
            with os.fdopen(fd, "wb") as out, urllib.request.urlopen(urls[name], timeout=60) as resp:
                while True:
                    block = resp.read(1 << 20)
                    if not block:
                        break
                    digest.update(block)
                    out.write(block)
            if digest.hexdigest() != sha:
                raise EmbedError(f"{name} did not match its expected checksum, so it was not used.")
            os.replace(str(tmp), str(target))
        except EmbedError:
            if tmp.exists():
                tmp.unlink()
            raise
        except Exception as exc:
            if tmp.exists():
                tmp.unlink()
            raise EmbedError(manual_steps(model, dest, f"Could not download {name}: {exc}"))
    return dest


def manual_steps(model, dest: Path, reason: str) -> str:
    lines = [reason,
             "Nothing in your index was changed. You can download these files yourself",
             f"and put them in {dest}:"]
    for name, url in file_urls(model).items():
        lines.append(f"  {name}: {url}")
    lines.append("Or go back to the built-in model with KB_EMBED_MODEL=default.")
    return "\n".join(lines)


HEADING = re.compile(r"(?m)^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$")


def section_for(content: str, chunk: str) -> str:
    """Return the last Markdown heading before the chunk, if any."""
    pos = content.find(chunk[:200])
    if pos <= 0:
        return ""
    heads = HEADING.findall(content[:pos])
    return heads[-1].strip() if heads else ""


def context_text(title: str, section: str, chunk: str) -> str:
    """Put the note's title and section in front of the chunk before embedding it."""
    lines = []
    if title and str(title).strip():
        lines.append(str(title).strip())
    if section and section not in lines:
        lines.append(section)
    lines.append(chunk)
    return "\n".join(lines)


@contextlib.contextmanager
def quiet_native_stderr():
    """Hide messages that native libraries print straight to stderr.

    onnxruntime logs hardware-discovery warnings when it starts, before its
    own log level can be set. Python errors still raise as usual.
    """
    try:
        sys.stderr.flush()
        saved = os.dup(2)
    except (OSError, ValueError):
        yield
        return
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, 2)
        yield
    finally:
        os.dup2(saved, 2)
        os.close(saved)
        os.close(devnull)


class Embedder:
    """Mean-pooled, normalized sentence embeddings from an ONNX model."""

    def __init__(self, model, path: Path = None):
        try:
            import numpy as np
            from tokenizers import Tokenizer
            with quiet_native_stderr():
                import onnxruntime as ort
        except ImportError as exc:
            raise EmbedError(
                f"{model} needs onnxruntime, tokenizers and numpy, which ChromaDB "
                f"normally installs ({exc}). Use KB_EMBED_MODEL=default to go back.")
        spec = MODELS[model]
        path = path or model_dir(model)
        if not is_downloaded(model, path):
            raise EmbedError(f"The {model} files are not in {path}. Run kb-index to download them.")
        self.model = model
        self.np = np
        self.query_prefix = spec["query_prefix"]
        self.doc_prefix = spec["doc_prefix"]
        self.tok = Tokenizer.from_file(str(path / "tokenizer.json"))
        self.tok.enable_truncation(max_length=spec["max_length"])
        pad_id = self.tok.token_to_id("<pad>")
        self.tok.enable_padding(pad_id=pad_id if pad_id is not None else 0, pad_token="<pad>")
        try:  # keep onnxruntime's hardware-discovery warnings out of the output
            ort.set_default_logger_severity(3)
        except Exception:
            pass
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        threads = os.environ.get("KB_EMBED_THREADS", "")
        if threads.isdigit() and int(threads) > 0:
            opts.intra_op_num_threads = int(threads)
        with quiet_native_stderr():
            self.sess = ort.InferenceSession(str(path / "model.onnx"), sess_options=opts,
                                             providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.sess.get_inputs()}
        outputs = [o.name for o in self.sess.get_outputs()]
        self.output = "last_hidden_state" if "last_hidden_state" in outputs else outputs[0]

    def _embed(self, texts: list, batch: int = 16) -> list:
        np = self.np
        out = []
        for start in range(0, len(texts), batch):
            enc = self.tok.encode_batch(texts[start:start + batch])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feeds = {"input_ids": ids, "attention_mask": mask,
                     "token_type_ids": np.zeros_like(ids)}
            feeds = {k: v for k, v in feeds.items() if k in self.inputs}
            hidden = self.sess.run([self.output], feeds)[0]
            weights = mask[..., None].astype(np.float32)
            pooled = (hidden * weights).sum(axis=1) / np.clip(weights.sum(axis=1), 1e-9, None)
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            pooled = pooled / np.clip(norms, 1e-12, None)
            out.extend(pooled.astype(float).tolist())
        return out

    def embed_documents(self, texts: list) -> list:
        return self._embed([self.doc_prefix + t for t in texts])

    def embed_query(self, text: str) -> list:
        return self._embed([self.query_prefix + text])[0]
