"""Lesson 10. Compare hand calculations with one real layer from our pinned E5 export."""

import json
from pathlib import Path

from ..collection import write_atomic
from .fixtures import BY_ID, document_text
from .lesson import ATM
from .models import E5, Encoder


def attention(q, k, v):
    """Scaled dot-product attention on unpadded rows. Leading axes can represent heads."""
    import numpy as np

    scores = (q @ k.swapaxes(-1, -2)) / np.sqrt(float(q.shape[-1]))
    weights = np.exp(scores - scores.max(axis=-1, keepdims=True))
    weights /= weights.sum(axis=-1, keepdims=True)
    return scores, weights, weights @ v


def example() -> dict:
    import numpy as np

    x = np.array([[1, 0], [0, 1], [1, 1]])
    q = x @ np.eye(2)
    k = x @ np.array([[1, 0], [1, 1]])
    v = x @ np.array([[2, 0], [0, 1]])
    scores, weights, output = attention(q, k, v)
    return {
        "tokens": ["ATM", "cash", "missing"],
        "Q": q.tolist(),
        "K": k.tolist(),
        "V": v.tolist(),
        "scores": scores.tolist(),
        "weights": weights.tolist(),
        "output": output.tolist(),
    }


def inspect_layer(root: Path) -> dict:
    """Expose first-layer activations on an in-memory copy. The cached network stays unchanged."""
    import numpy as np
    import onnxruntime as ort

    try:
        import onnx
    except ImportError as exc:
        raise ValueError(
            "To regenerate the optional HTML install onnx==1.20.1 in the lab environment."
        ) from exc

    encoder = Encoder(root)
    row = encoder.tokenizer.encode("query: " + ATM)
    inputs = {
        "input_ids": np.array([row.ids], dtype=np.int64),
        "attention_mask": np.array([row.attention_mask], dtype=np.int64),
        "token_type_ids": np.array([row.type_ids], dtype=np.int64),
    }
    if not all(row.attention_mask):
        raise ValueError("This exercise expects one unpadded sequence")

    model = onnx.load(E5.paths(root)[1])
    base = "/encoder/layer.0/attention/self/"
    # The pinned export presents K transposed for the first matrix product.
    taps = ("Transpose_1", "Transpose_2", "Transpose", "Softmax", "MatMul_1")
    outputs = [base + name + "_output_0" for name in taps]
    for name in outputs:
        model.graph.output.append(
            onnx.helper.make_tensor_value_info(name, onnx.TensorProto.FLOAT, [None] * 4)
        )
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(
        model.SerializeToString(), sess_options=options, providers=["CPUExecutionProvider"]
    )
    q, kt, v, weights, context = [a[0] for a in session.run(outputs, inputs)]
    k = kt.swapaxes(-1, -2)
    _, calculated, mixed = attention(q, k, v)
    if not (np.allclose(calculated, weights, atol=2e-6) and np.allclose(mixed, context, atol=2e-5)):
        raise ValueError("Reconstructed attention disagrees with the model")
    query = encoder.embed([ATM], query=True)[0]
    passages = encoder.embed([document_text(key) for key in BY_ID], query=False)
    return {
        "sentence": ATM,
        "tokens": row.tokens,
        "revision": E5.revision,
        "Q": q.tolist(),
        "K": k.tolist(),
        "V": v.tolist(),
        "query": query,
        "passages": [
            {"id": key, "title": BY_ID[key].title, "vector": vector}
            for key, vector in zip(BY_ID, passages, strict=True)
        ],
    }


def export(root: Path) -> None:
    data = {"toy": example(), "real": inspect_layer(root)}
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    write_atomic(root / "attention.html", template.replace("/*LESSON*/", payload).encode("utf-8"))
