"""Local integration tests with optional packages. No model downloads in pytest."""

from types import SimpleNamespace

import pytest


def test_qdrant_rebuild_and_exclusions(tmp_path):
    pytest.importorskip("qdrant_client")
    from bankassist.lab import index

    class LocalEncoder:
        def embed(self, texts, *, query):
            assert not query
            return [[1.0, float(i)] for i in range(len(texts))]

    with index.local_index(tmp_path) as db:
        with pytest.raises(ValueError, match="setup"):
            index.verify_index(db)
        index.build(db, LocalEncoder())
        index.build(db, LocalEncoder())
        assert db.count(index.COLLECTION).count == 15
    with index.local_index(tmp_path) as db:
        index.verify_index(db)
        assert index.nearest(db, [1.0, 0.0], None)[0] == "ATM-01"
        assert set(index.nearest(db, [1.0, 0.0], "upi")) == {"UPI-01", "UPI-02", "UPI-03"}
        for field in ("access", "revision", "kind"):
            db.set_payload(index.COLLECTION, {field: "other"}, points=[0])
            assert "ATM-01" not in index.nearest(db, [1.0, 0.0], "atm")
            with pytest.raises(ValueError, match="Unexpected"):
                index.verify_index(db)
            index.build(db, LocalEncoder())


def test_encoder_excludes_padding_and_applies_role_prefixes(monkeypatch):
    np = pytest.importorskip("numpy")
    from bankassist.lab.models import Encoder

    enc = Encoder.__new__(Encoder)

    def fake_batch(texts):
        assert texts == ["query: test"] or texts == ["passage: test"]
        return np.array([[[3, 0], [0, 4], [900, 999]]]), np.array([[1, 1, 0]])

    monkeypatch.setattr(enc, "_run", fake_batch)
    for query in (True, False):
        assert enc.embed(["test"], query=query)[0] == pytest.approx([0.6, 0.8])


def test_session_uses_only_declared_inputs():
    np = pytest.importorskip("numpy")
    from bankassist.lab.models import CrossEncoder

    ce = CrossEncoder.__new__(CrossEncoder)

    def run(_, features):
        assert set(features) == {"input_ids", "attention_mask"}
        return [np.array([[3.0]])]

    row = SimpleNamespace(ids=[1, 2], attention_mask=[1, 1], type_ids=[0, 0])
    ce.tokenizer = SimpleNamespace(encode_batch=lambda _: [row])
    ce.session = SimpleNamespace(
        get_inputs=lambda: [SimpleNamespace(name=n) for n in ("input_ids", "attention_mask")],
        run=run,
    )
    assert ce.score("question", ["passage"]) == [3.0]
