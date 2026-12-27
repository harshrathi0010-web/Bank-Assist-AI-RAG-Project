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


def test_lesson_uses_real_pooling_and_one_based_columns(monkeypatch):
    np = pytest.importorskip("numpy")
    from bankassist.lab.lesson import column_report, trace
    from bankassist.lab.models import Encoder

    encoder = Encoder.__new__(Encoder)
    tokens = SimpleNamespace(tokens=["a", "b", "pad"], ids=[3, 4, 0])
    encoder.tokenizer = SimpleNamespace(encode=lambda _: tokens)

    def batch(inputs):
        assert inputs == ["query: test"]
        return np.array([[[3, 0], [0, -4], [99, 99]]]), np.array([[1, 1, 0]])

    monkeypatch.setattr(encoder, "_run", batch)
    data = trace(encoder, "test")
    report = column_report(data, 2, True)
    assert report["shape"] == [2, 2]
    assert report["tokens"] == [["a", 3, 0], ["b", 4, -4]]
    assert report["column_mean"] == -2 and report["length_before_normalization"] == 2.5
    assert report["coordinate"] == pytest.approx(-0.8)
    assert report["vector"] == encoder.embed(["test"], query=True)[0]
    for number in (0, 3):
        with pytest.raises(ValueError, match="column"):
            column_report(data, number, False)
    with pytest.raises(ValueError, match="Empty"):
        encoder.pool(np.ones((1, 1, 2)), np.array([[0]]))


def test_export_uses_fixed_examples_and_escapes_script_end(tmp_path, monkeypatch):
    np = pytest.importorskip("numpy")
    from bankassist.lab import lesson
    from bankassist.lab.models import Encoder

    encoder = Encoder.__new__(Encoder)
    row = SimpleNamespace(tokens=["</script>"], ids=[5])
    encoder.tokenizer = SimpleNamespace(encode=lambda _: row)
    monkeypatch.setattr(
        encoder, "_run", lambda inputs: (np.ones((len(inputs), 1, 384)), np.ones((len(inputs), 1)))
    )
    path = tmp_path / "embedding.html"
    lesson.export_lesson(encoder, path)
    html = path.read_text(encoding="utf-8")
    assert html.count("</script>") == 1 and "/*EXAMPLES*/" not in html
    assert all(text in html for text in lesson.EXAMPLES)


def test_attention_toy_and_independent_head_axes():
    np = pytest.importorskip("numpy")
    from bankassist.lab.attention import attention, example

    data = example()
    assert data["weights"][0] == pytest.approx([0.24825508, 0.24825508, 0.50348984])
    assert data["output"][0] == pytest.approx([1.50348984, 0.75174492])
    q, k, v = [np.array([data[key], data[key]]) for key in ("Q", "K", "V")]
    q[1] *= 1_000_000
    _, weights, output = attention(q, k, v)
    np.testing.assert_allclose(weights.sum(-1), 1)
    np.testing.assert_allclose(output[0], data["output"])
    assert np.isfinite(output).all()


def test_pdf_qdrant_roundtrip_filtering_and_staleness(tmp_path):
    pytest.importorskip("qdrant_client")
    from bankassist.lab.index import local_index
    from bankassist.layouts import SectionText
    from bankassist.passages import Passage
    from bankassist.policy import evidence, index

    class Encoder:
        calls = 0

        def embed(self, texts, *, query):
            assert not query
            self.calls += 1
            return [[1.0] + [0.0] * 383 for _ in texts]

    encoder = Encoder()
    advisory = Passage(
        id="S3:test:advisory",
        source_id="S3",
        publisher="RBI",
        title="Test",
        edition="fixture",
        sha256="a" * 64,
        url="https://example.invalid",
        scope_note="fixture",
        review_status="candidate",
        section=SectionText("advisory", ("kyc", "fraud"), (1,), "Intro", "A Do’s B Don’ts C"),
    )
    atm = advisory.model_copy(
        update={
            "id": "S9:test:Q19",
            "source_id": "S9",
            "section": SectionText("Q19", ("atm",), (3,), "Demo", "Sample"),
        }
    )
    # Tied vectors exercise deterministic parent ordering beyond the old five.
    parents = tuple(atm.model_copy(update={"id": f"S9:test:row{i}"}) for i in range(11))
    wide = evidence.snapshot(parents)
    with local_index(tmp_path / "wide") as db:
        index.build(db, wide, Encoder())
        keys = {p.id for p in parents}
        vector = [1.0] + [0.0] * 383
        assert index.nearest(db, wide, keys, vector) == sorted(keys)[:5]
        assert index.nearest(db, wide, keys, vector, limit=10) == sorted(keys)[:10]
        with pytest.raises(ValueError, match="candidate limit"):
            index.nearest(db, wide, keys, vector, limit=11)
    snap = evidence.snapshot((advisory, atm))
    vector = [1.0] + [0.0] * 383
    with local_index(tmp_path) as db:
        index.build(db, snap, encoder)
        index.build(db, snap, encoder)
        assert db.count(index.name(snap)).count == 3 and encoder.calls == 1
    with local_index(tmp_path) as db:
        index.verify(db, snap)
        assert set(index.nearest(db, snap, {advisory.id, atm.id}, vector)) == {advisory.id, atm.id}
        assert index.nearest(db, snap, {atm.id}, vector) == [atm.id]
        assert not index.nearest(db, snap, set(), vector)
        with pytest.raises(ValueError, match="stale"):
            index.verify(db, evidence.snapshot((atm,)))
        db.set_payload(index.name(snap), {"kind": "synthetic"}, points=[0])
        with pytest.raises(ValueError, match="metadata"):
            index.verify(db, snap)
        db.delete(index.name(snap), points_selector=[1])
        with pytest.raises(ValueError, match="point set"):
            index.verify(db, snap)


def test_lookups_cannot_fall_back_to_another_row(monkeypatch, tmp_path):
    from contextlib import contextmanager
    from types import SimpleNamespace

    from bankassist import policy
    from bankassist.layouts import SectionText
    from bankassist.passages import Passage
    from bankassist.policy import evidence, lookup
    from bankassist.policy.lookup import REQUESTS

    index = pytest.importorskip("bankassist.policy.index")

    def row(number):
        return Passage(
            id="S9:demo:" + number,
            source_id="S9",
            publisher="RBI",
            title="Synthetic",
            url="https://example.invalid",
            edition="Test",
            review_status="candidate",
            sha256="a" * 64,
            scope_note="Test",
            section=SectionText(number, ("atm",), (3,), "Demo", "ATM example"),
        )

    timing, delay = row("Q20"), row("Q21")
    queries = []

    class Encoder:
        def embed(self, texts, *, query):
            assert query
            queries.extend(texts)
            return [[1.0]]

    @contextmanager
    def runtime(root, snap):
        yield None, Encoder()

    monkeypatch.setattr(lookup, "STORE", tmp_path)
    monkeypatch.setattr(
        lookup, "read_corpus", lambda *a: SimpleNamespace(passages=(timing, delay), rejected={})
    )
    monkeypatch.setattr(policy, "runtime", runtime)
    monkeypatch.setattr(
        index,
        "nearest",
        lambda db, snap, allowed, vector, *, limit: [
            p.id for p in (delay, timing) if p.id in allowed
        ][:limit],
    )
    with lookup.research_session() as run:
        with pytest.raises(RuntimeError, match="busy"):
            lookup.locate("timing")
        assert run("timing", checked_only=True) is None
        assert queries == []
        result = run("timing")
        assert result.rank == 2 and result.passage.section.locator == "Q20"
        assert result.revision == evidence.fingerprint(timing)
        evidence.record(tmp_path / "policy", timing, evidence.fingerprint(timing), "withdrawn")
        assert run("timing") is None
        assert queries == [REQUESTS["timing"].query] * 2
