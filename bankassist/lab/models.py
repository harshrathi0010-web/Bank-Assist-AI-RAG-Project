"""Small CPU models. Only the explicit setup operation can fetch weights."""

import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


@dataclass(frozen=True)
class Asset:
    name: str
    size: int
    digest: str

    def valid(self, path: Path) -> bool:
        if not path.is_file() or path.stat().st_size != self.size:
            return False
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == self.digest


@dataclass(frozen=True)
class Model:
    repository: str
    revision: str
    tokenizer: Asset
    network: Asset

    def paths(self, root: Path, *, download: bool = False) -> tuple[Path, Path]:
        folder = root / "models" / self.revision
        paths = []
        for asset in (self.tokenizer, self.network):
            path = folder / Path(asset.name).name
            if not asset.valid(path):
                if not download:
                    raise ValueError("Missing or changed model file. Run 'lab setup'.")
                folder.mkdir(parents=True, exist_ok=True)
                print(f"Fetching {self.repository}/{asset.name}", file=sys.stderr)
                url = (
                    f"https://huggingface.co/{self.repository}/resolve/{self.revision}/{asset.name}"
                )
                with TemporaryDirectory(dir=folder) as temp:
                    staging = Path(temp) / "download"
                    with urlopen(url, timeout=120) as stream, staging.open("wb") as file:
                        while block := stream.read(1024 * 1024):
                            if file.tell() + len(block) > asset.size:
                                raise ValueError("Model exceeded the registered size")
                            file.write(block)
                    if not asset.valid(staging):
                        raise ValueError(f"Unexpected model bytes for {asset.name}")
                    staging.replace(path)
            paths.append(path)
        return paths[0], paths[1]


E5 = Model(
    "Xenova/multilingual-e5-small",
    "761b726dd34fb83930e26aab4e9ac3899aa1fa78",
    Asset(
        "tokenizer.json",
        17082730,
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
    Asset(
        "onnx/model_quantized.onnx",
        118308185,
        "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    ),
)
CROSS = Model(
    "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
    "1427fd652930e4ba29e8149678df786c240d8825",
    Asset(
        "tokenizer.json",
        17082660,
        "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
    ),
    Asset(
        "onnx/model_quint8_avx2.onnx",
        118620016,
        "6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b",
    ),
)


def cpu_session(network: str | bytes):
    """Require ONNX Runtime's telemetry opt-out before constructing any model session."""
    import onnxruntime as ort

    try:
        ort.disable_telemetry_events()
    except (AttributeError, RuntimeError, OSError, TypeError) as exc:
        raise ValueError(
            "Could not disable ONNX Runtime telemetry. Model session cancelled."
        ) from exc
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(network, sess_options=options, providers=["CPUExecutionProvider"])


class Inference:
    """One independent tokenizer and ONNX session per model."""

    def __init__(self, root: Path, model: Model, *, download: bool = False):
        from tokenizers import Tokenizer

        tokenizer, network = model.paths(root, download=download)
        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("<pad>"), pad_token="<pad>")
        self.tokenizer.no_truncation()
        self.session = cpu_session(str(network))

    def _run(self, inputs):
        import numpy as np

        encoded = self.tokenizer.encode_batch(inputs)
        if any(len(row.ids) > 512 for row in encoded):
            raise ValueError("Use a shorter synthetic question")
        mask = np.array([row.attention_mask for row in encoded], dtype=np.int64)
        features = {
            "input_ids": np.array([row.ids for row in encoded], dtype=np.int64),
            "attention_mask": mask,
            "token_type_ids": np.array([row.type_ids for row in encoded], dtype=np.int64),
        }
        feeds = {item.name: features[item.name] for item in self.session.get_inputs()}
        result = self.session.run(None, feeds)[0]
        if not np.isfinite(result).all():
            raise ValueError("Model returned non-finite values")
        return result, mask


class Encoder(Inference):
    def __init__(self, root: Path, *, download: bool = False):
        super().__init__(root, E5, download=download)

    def embed(self, texts: list[str], *, query: bool) -> list[list[float]]:
        prefix = "query: " if query else "passage: "
        states, mask = self._run([prefix + text for text in texts])
        return self.pool(states, mask)[2].tolist()

    @staticmethod
    def pool(states, mask):
        """Keep the intermediate values so the lesson uses the actual retrieval calculation."""
        import numpy as np

        # Remove padding from the mean. Use identical pooling for both branches.
        weights = mask[:, :, None].astype(np.float32)
        counts = weights.sum(axis=1)
        if np.any(counts == 0):
            raise ValueError("Empty embedding input")
        vectors = (states * weights).sum(axis=1) / counts
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if np.any(norms == 0):
            raise ValueError("Zero embedding")
        return vectors, norms, vectors / norms


class CrossEncoder(Inference):
    def __init__(self, root: Path, *, download: bool = False):
        super().__init__(root, CROSS, download=download)

    def score(self, query: str, texts: list[str]) -> list[float]:
        logits, _ = self._run([(query, text) for text in texts])
        return logits[:, 0].tolist()
