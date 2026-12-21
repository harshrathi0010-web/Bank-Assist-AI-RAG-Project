"""Optional local choice between two greetings. No free text leaves the language model."""

from pathlib import Path

from .models import Asset, Model

SMOL = Model(
    "HuggingFaceTB/SmolLM2-135M-Instruct",
    "12fd25f77366fa6b3b4b768ec3050bf629380bac",
    Asset(
        "tokenizer.json",
        2104556,
        "9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c",
    ),
    Asset(
        "onnx/model_quantized.onnx",
        137147981,
        "ecc1a19eece6494e2963cf74f78ace35916e8d0b803168ddd41db00979f18e39",
    ),
)


def choose(root: Path, title: str, openings: tuple[str, str]) -> str:
    """Score exactly one A/B token. Only a fictional topic and the two openings enter the prompt."""
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer_path, network = SMOL.paths(root)
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    prompt = (
        "<|im_start|>system\nChoose a suitable opening for a support response. "
        "Respond with A or B only.<|im_end|>\n"
        f"<|im_start|>user\nTopic: {title}\nA: {openings[0]}\nB: {openings[1]}<|im_end|>\n"
        "<|im_start|>assistant\n"
    )
    ids = np.array([tokenizer.encode(prompt, add_special_tokens=False).ids], dtype=np.int64)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(
        str(network), sess_options=options, providers=["CPUExecutionProvider"]
    )
    feeds = {
        "input_ids": ids,
        "attention_mask": np.ones_like(ids),
        "position_ids": np.arange(ids.shape[1], dtype=np.int64)[None, :],
    }
    # This is the first and only inference step. The key/value cache starts empty.
    for item in session.get_inputs():
        if item.name.startswith("past_key_values."):
            feeds[item.name] = np.empty((1, item.shape[1], 0, item.shape[3]), dtype=np.float32)
    logits = session.run(["logits"], feeds)[0][0, -1]
    a, b = [logits[tokenizer.token_to_id(letter)] for letter in ("A", "B")]
    if not np.isfinite([a, b]).all():
        raise ValueError("Invalid wording scores")
    return "B" if b > a else "A"
