"""Inspect E5 on a synthetic example. Only the built-in examples can be exported."""

import json
from pathlib import Path

from ..collection import write_atomic
from .fixtures import BY_ID, document_text
from .models import Encoder

ATM = "ATM se paise nahi nikle"
EXAMPLES = (ATM, "The ATM kept my card", "I moved house and need to change my KYC address")


def trace(encoder: Encoder, sentence: str) -> dict:
    if not sentence.strip() or len(sentence) > 500:
        raise ValueError("Use 1–500 characters of fictional text")
    text = "query: " + sentence
    tokens = encoder.tokenizer.encode(text)
    states, mask = encoder._run([text])
    means, lengths, unit = encoder.pool(states, mask)
    active = mask[0].astype(bool)
    rows = [
        {"token": token, "id": number, "values": values.tolist()}
        for token, number, values, keep in zip(
            tokens.tokens, tokens.ids, states[0], active, strict=True
        )
        if keep
    ]
    return {
        "text": text,
        "tokens": rows,
        "mean": means[0].tolist(),
        "length": float(lengths[0, 0]),
        "vector": unit[0].tolist(),
    }


def column_report(data: dict, column: int, full: bool) -> dict:
    size = len(data["vector"])
    if not 1 <= column <= size:
        raise ValueError(f"Choose a column from 1 to {size}")
    i = column - 1
    return {
        "input": data["text"],
        "shape": [len(data["tokens"]), size],
        "column": column,
        "tokens": [[row["token"], row["id"], round(row["values"][i], 7)] for row in data["tokens"]],
        "column_mean": data["mean"][i],
        "length_before_normalization": data["length"],
        "coordinate": data["vector"][i],
        "vector" if full else "first_eight": data["vector"] if full else data["vector"][:8],
    }


def export_lesson(encoder: Encoder, path: Path) -> None:
    import numpy as np

    examples = [trace(encoder, text) for text in EXAMPLES]
    docs = encoder.embed([document_text(key) for key in BY_ID], query=False)
    for example in examples:
        scores = np.dot(docs, example["vector"])
        ranked = sorted(zip(scores, BY_ID, strict=True), reverse=True)
        example["matches"] = [[key, BY_ID[key].title, float(score)] for score, key in ranked[:3]]
    payload = json.dumps(examples, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_name("lesson.html").read_text(encoding="utf-8")
    write_atomic(path, template.replace("/*EXAMPLES*/", payload).encode("utf-8"))
