"""Build the tiny stand-in model used by test_embed_model.py.

It has the same inputs and output as the real multilingual-e5-small ONNX
export (input_ids, attention_mask -> last_hidden_state), but each token is a
fixed random vector, so the files are a few kilobytes. Needs the onnx,
numpy and tokenizers packages; the tests only need onnxruntime, numpy and
tokenizers, which ChromaDB installs.

Run: python tests/unit/fixtures/make_tiny_embed_model.py
"""
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper
from tokenizers import Tokenizer, models, normalizers, pre_tokenizers

OUT = Path(__file__).parent / "tiny-embed"
WORDS = """query passage : retrieval augmented generation vector database search
stores embeddings similarity cooking pasta recipe tomato sauce garlic olive oil
note long enough indexed keybrain sentence this makes the to be by a for uses
basics databases kubernetes ingress firewall port decision rag""".split()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    vocab = {"<pad>": 0, "<unk>": 1}
    for w in WORDS:
        vocab.setdefault(w, len(vocab))
    tok = Tokenizer(models.WordLevel(vocab=vocab, unk_token="<unk>"))
    tok.normalizer = normalizers.Lowercase()
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    tok.save(str(OUT / "tokenizer.json"))

    dim = 16
    rng = np.random.default_rng(7)
    table = rng.normal(size=(len(vocab), dim)).astype(np.float32)
    table[0] = 0.0
    graph = helper.make_graph(
        [
            helper.make_node("Gather", ["table", "input_ids"], ["emb"]),
            helper.make_node("Cast", ["attention_mask"], ["maskf"], to=TensorProto.FLOAT),
            helper.make_node("Unsqueeze", ["maskf", "axes"], ["mask3"]),
            helper.make_node("Mul", ["emb", "mask3"], ["last_hidden_state"]),
        ],
        "tiny-embed",
        [helper.make_tensor_value_info("input_ids", TensorProto.INT64, ["batch", "seq"]),
         helper.make_tensor_value_info("attention_mask", TensorProto.INT64, ["batch", "seq"])],
        [helper.make_tensor_value_info("last_hidden_state", TensorProto.FLOAT,
                                       ["batch", "seq", dim])],
        [numpy_helper.from_array(table, "table"),
         numpy_helper.from_array(np.array([2], dtype=np.int64), "axes")],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    model.ir_version = 7
    onnx.checker.check_model(model)
    onnx.save(model, str(OUT / "model.onnx"))


if __name__ == "__main__":
    main()
