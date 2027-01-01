"""Process-local choice reuse for the portal. Call inside the existing model lock."""

import hashlib
import json
from collections import OrderedDict
from time import monotonic

from . import memory, ollama

CAPACITY = 64
TTL_SECONDS = 300
RETRY_SECONDS = 30


class Selector:
    """Keep only an opaque key, expiry and index. Never cache an answer or authority."""

    def __init__(self, *, timings=None):
        self._entries = OrderedDict()
        self._retry_at = 0.0
        self._timings = timings

    def select(self, topic, language, step, patterns, scope):
        key = hashlib.sha256(
            json.dumps(
                (ollama.MODEL, scope, topic, language, step, patterns),
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        ).digest()
        now = monotonic()
        if key in self._entries:
            expires, index = self._entries.pop(key)
            if now < expires:
                self._entries[key] = (expires, index)
                return patterns[index], "cached"
        if now < self._retry_at:
            raise ollama.Unavailable("cooldown")
        sample = memory.read()
        if sample and sample.available < memory.RESERVE_MIB:
            raise ollama.Unavailable("low_memory")

        try:
            value = ollama.compose(
                topic, language, step, patterns, compact=True, timings=self._timings
            )
        except ollama.Unavailable as exc:
            if str(exc) in {
                "timeout",
                "ollama_unavailable",
                "ollama_error",
                "model_or_endpoint_missing",
            }:
                self._retry_at = monotonic() + RETRY_SECONDS
            raise
        if type(value) is not str or value not in patterns:
            raise ollama.Unavailable("unapproved_wording")
        index = patterns.index(value)
        self._entries[key] = (monotonic() + TTL_SECONDS, index)
        if len(self._entries) > CAPACITY:
            self._entries.popitem(last=False)
        return patterns[index], "used"


def select(choose, topic, language, step, patterns, *, scope):
    """Allow direct uncached selectors for regression tests and reference measurements."""
    if isinstance(choose, Selector):
        return choose.select(topic, language, step, patterns, scope)
    return choose(topic, language, step, patterns), "used"
