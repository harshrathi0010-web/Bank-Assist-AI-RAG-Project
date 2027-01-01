"""Controlled local completions for the Phase 6E.5 portal selector."""

import json

import pytest

from bankassist.lab import memory, ollama, selection

OPTIONS = ("One [STEP]", "Two [STEP]")


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    monkeypatch.setattr(memory, "read", lambda: memory.Memory(8192, 3200))
    monkeypatch.setattr(ollama, "_post", lambda _: pytest.fail("Unexpected model request"))


def response(content):
    return json.dumps(
        {
            "model": ollama.MODEL,
            "done": True,
            "done_reason": "stop",
            "message": {"role": "assistant", "content": content},
        }
    ).encode()


@pytest.mark.parametrize("patterns", [OPTIONS, OPTIONS + ("[STEP]",)])
def test_compact_schema_and_local_expansion(monkeypatch, patterns):
    def post(payload):
        labels = list("ABC"[: len(patterns)])
        assert payload["format"]["properties"]["reply"]["enum"] == labels
        assert payload["format"]["additionalProperties"] is False
        assert payload["options"]["num_predict"] == 16
        assert payload["keep_alive"] == 0
        data = json.loads(payload["messages"][1]["content"])
        assert list(data["options"].values()) == list(patterns)
        return response(json.dumps({"reply": labels[-1]}))

    monkeypatch.setattr(ollama, "_post", post)
    assert ollama.compose("ATM", "en", "Step", patterns, compact=True) == patterns[-1]


@pytest.mark.parametrize(
    "content",
    [
        '{"reply":"C"}',
        '{"reply":"B","body":"refund"}',
        '{"reply":"One [STEP]"}',
        '{"reply":"A","reply":"B"}',
        '{"reply":true}',
        "A",
        '["A"]',
    ],
)
def test_malformed_choices_are_never_reused(monkeypatch, content):
    monkeypatch.setattr(ollama, "_post", lambda _: response(content))
    selector = selection.Selector()
    with pytest.raises(ollama.Unavailable):
        selector.select("ATM", "en", "Step", OPTIONS, ("guide", 2))
    assert not selector._entries


def test_selection_scope_lifetime_and_eviction(monkeypatch):
    clock = [1]
    monkeypatch.setattr(selection, "monotonic", lambda: clock[0])
    monkeypatch.setattr(selection, "CAPACITY", 2)
    monkeypatch.setattr(ollama, "_post", lambda _: response('{"reply":"B"}'))
    selector = selection.Selector()

    def status(seq=1, lang="en", patterns=OPTIONS, step="Private"):
        return selector.select("ATM", lang, step, patterns, ("staff-pdf", "a", seq))[1]

    assert status() == status(2) == "used"
    clock[0] += 299
    assert status() == "cached"
    assert status(3) == "used"
    assert status() == "cached"
    assert status(2) == "used"  # least recently used entry was removed
    assert status() == "cached"
    clock[0] += 1
    assert status() == "used"  # reads did not extend the five-minute lifetime
    assert status(lang="hi") == status(patterns=OPTIONS[::-1]) == "used"
    assert status(patterns=OPTIONS[::-1], step="Different") == "used"
    assert len(selector._entries) == 2
    assert all(isinstance(k, bytes) and len(k) == 32 for k in selector._entries)
    assert all(v == (clock[0] + 300, 1) for v in selector._entries.values())


def test_low_memory_and_short_outage_recovery(monkeypatch):
    clock = [0]
    monkeypatch.setattr(selection, "monotonic", lambda: clock[0])
    selector = selection.Selector()

    def request(scope="guide"):
        return selector.select("ATM", "en", "Step", OPTIONS, scope)

    with monkeypatch.context() as m:
        m.setattr(memory, "read", lambda: memory.Memory(8192, memory.RESERVE_MIB - 1))
        with pytest.raises(ollama.Unavailable, match="low_memory"):
            request()

    def timeout(_):
        raise ollama.Unavailable("timeout")

    monkeypatch.setattr(ollama, "_post", timeout)
    with pytest.raises(ollama.Unavailable, match="timeout"):
        request()
    monkeypatch.setattr(ollama, "_post", lambda _: response('{"reply":"B"}'))
    clock[0] += 29
    with pytest.raises(ollama.Unavailable, match="cooldown"):
        request("another")
    clock[0] += 1
    assert request() == (OPTIONS[1], "used")
    assert request() == (OPTIONS[1], "cached")
