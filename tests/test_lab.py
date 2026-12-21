"""Network-free tests for the synthetic retrieval experiment and its CLI."""

import hashlib
import io
import json

import pytest

from bankassist.__main__ import main
from bankassist.lab import evaluate, models
from bankassist.lab.fixtures import BY_ID, CARDS, document_text
from bankassist.lab.ranking import Experiment, describe, fuse, stop_reason


def test_disjoint_queries_and_fixed_corpus():
    dev = {row[0] for row in evaluate.CASES}
    other = {row[0] for row in evaluate.CHALLENGE}
    assert not (dev & other)
    assert dev | other == BY_ID.keys()
    assert all(card.source_id == "SYNTHETIC" and not card.section.pages for card in CARDS)
    prompts = [text for _, *texts in (*evaluate.CASES, *evaluate.CHALLENGE) for text in texts]
    assert len(set(prompts)) == 45
    assert not any(s in document_text(key) for key in BY_ID for s in prompts)


def test_rrf_uses_rank_not_raw_score():
    assert fuse(["a", "b"], ["c", "b"]) == ["b", "c", "a"]
    assert fuse([], ["c", "a"]) == ["c", "a"]
    assert fuse(["a", "a"], ["c"]) == ["c", "a"]
    assert len(fuse(list("abcdef"), [])) == 5


def test_gate_never_starts_models_or_catalog(monkeypatch, capsys):
    def fail(*args, **kwargs):
        pytest.fail("Attempted external processing")

    monkeypatch.setattr(models.Encoder, "__init__", fail)
    monkeypatch.setattr("bankassist.research.read_catalog", fail)
    for expected, query in evaluate.STOPS:
        assert main(["lab", "search", query]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["status"] == expected and data["rankings"] == {} and not data["candidates"]
    assert stop_reason("Duplicate transaction on my stolen card") == "urgent_review"
    for q in (" ", "ATM" * 167):
        with pytest.raises(ValueError):
            stop_reason(q)


def test_reranker_is_a_comparison_and_does_not_replace_fusion():
    def dense(query, topic):
        assert topic == "atm"
        return ["ATM-01", "ATM-02"]

    class FakeReranker:
        def score(self, query, texts):
            assert texts == [document_text("ATM-01"), document_text("ATM-02")]
            return [-1, 2]

    query = "ATM se paise nahi nikle"
    base = Experiment(dense).compare(query, "atm")
    assert "reranked" not in base["rankings"]
    result = describe(Experiment(dense, FakeReranker()).compare(query, "atm"))
    assert query not in json.dumps(result)
    assert result["rankings"]["bm25"] == []
    assert result["rankings"]["reranked"][0] == "ATM-02"
    assert result["candidates"][0]["id"] == base["rankings"]["hybrid"][0] == "ATM-01"


def test_evaluation_keeps_misses_and_no_oracle_topic():
    class FakeReranker:
        def score(self, query, texts):
            return [0] * len(texts)

    def dense(query, topic):
        assert topic is None
        return ["ATM-01"]

    report = evaluate.evaluate(Experiment(dense, FakeReranker()), "synthetic")
    assert report["stops_passed"] == report["stops_tested"] == 12
    for group, size, hits in (("development", 30, 3), ("challenge", 15, 0)):
        scores = report[group]["scorecard"]["All"]["vector"]
        assert scores["count"] == size
        assert scores["top1"] == scores["top5"] == hits
        assert scores["median_ms"] >= 0


def test_model_download_is_explicit_checked_and_reusable(monkeypatch, tmp_path):
    values = {"tokenizer.json": b"tokens", "onnx/model.onnx": b"weights"}
    assets = [models.Asset(key, len(v), hashlib.sha256(v).hexdigest()) for key, v in values.items()]
    model = models.Model("test/example", "revision", *assets)
    calls = []

    def fake_open(url, timeout):
        calls.append(url)
        return io.BytesIO(values[url.split("revision/")[1]])

    monkeypatch.setattr(models, "urlopen", fake_open)
    with pytest.raises(ValueError, match="setup"):
        model.paths(tmp_path)
    assert not calls
    paths = model.paths(tmp_path, download=True)
    assert paths == model.paths(tmp_path, download=True)
    assert len(calls) == 2
    paths[1].write_bytes(b"changed")
    with pytest.raises(ValueError, match="setup"):
        model.paths(tmp_path)
    for bad in (b"invalid", b"too long"):
        values["onnx/model.onnx"] = bad
        with pytest.raises(ValueError):
            model.paths(tmp_path, download=True)
        assert paths[1].read_bytes() == b"changed"
