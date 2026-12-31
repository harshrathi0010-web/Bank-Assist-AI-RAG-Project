"""Search the existing fictional topics. Only the customer guide can supply reply text."""

from collections import Counter
from contextlib import ExitStack
from functools import lru_cache
from threading import RLock

from ..lab import _experiment
from ..lab.fixtures import BY_ID, document_text
from ..lab.ranking import Experiment
from ..platform.assistance import TOPICS
from .query_builder import QUERIES


def weighted_rrf(lexical, dense):
    scores = Counter()
    for weight, ranking in ((1.0, lexical), (1.2, dense)):
        for i, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] += weight / (60 + i)
    return sorted(scores, key=lambda k: (-scores[k], k))[:5]


@lru_cache(maxsize=len(BY_ID))
def _passage_vector(key):
    return TOPICS.vector(document_text(key))


def _local(query, topic):
    vector = TOPICS.vector(query)
    values = []
    for key, row in BY_ID.items():
        if topic is None or topic in row.section.topics:
            passage = _passage_vector(key)
            score = sum(n * passage.get(g, 0) for g, n in vector.items())
            if score > 0:
                values.append((score, key))
    return [k for _, k in sorted(values, reverse=True)][:5]


class Search:
    """Use a single lazy local index. Never download models in a request."""

    def __init__(self, mode="lite"):
        if mode not in ("lite", "e5", "rerank"):
            raise ValueError("Unknown chat retrieval mode")
        self.mode = mode
        self.lock = RLock()
        self._orders = {}
        self.cache_hits = 0
        self.stack = ExitStack()
        self.engine = Experiment(_local) if mode == "lite" else None

    def close(self):
        with self.lock:
            self.stack.close()
            self.engine = None
            self._orders.clear()
            self.cache_hits = 0

    def _load(self):
        if self.engine is None:
            self.engine = self.stack.enter_context(_experiment(rerank=self.mode == "rerank"))
        return self.engine

    def prepare(self):
        """Preflight optional dependencies and validate the local index once."""
        with self.lock:
            self._load()

    def review_vectors(self, query, passages):
        """Reuse the CPU encoder, keeping staff evidence out of the chat index and cache."""
        with self.lock:
            encoder = self._load().encoder
            if encoder is None:
                raise RuntimeError("No local E5 encoder.")
            try:
                target = encoder.embed([query], query=True)[0]
                vectors = [encoder.embed([text], query=False)[0] for text in passages]
            except Exception as exc:
                # Native inference failures can use backend-specific exception classes.
                raise RuntimeError("Staff embedding unavailable.") from exc
        return target, vectors

    def rankings(self, topic, query, *, expand=None):
        """Return the component orders. Unscoped evaluation covers all topics."""
        with self.lock:
            engine = self._load()

            def lexical(text):
                return [
                    hit.passage.id
                    for hit in engine.bm25.search(text, topic=topic, infer_topic=False)
                ]

            words = lexical(query)
            dense = engine.dense(query, topic)
            fused = weighted_rrf(words, dense)
            result = {"bm25": words, "vector": dense, "hybrid": fused}
            if expand is not None:
                # The character model benefits from translated terms. Keep the
                # original language for multilingual E5.
                expanded_vector = engine.dense(expand, topic) if self.mode == "lite" else dense
                fused = weighted_rrf(lexical(expand), expanded_vector)
                result["expanded"] = fused
            if engine.reranker:
                ordered = fused
                if len(fused) > 1:
                    scores = engine.reranker.score(query, [document_text(k) for k in fused])
                    by_id = dict(zip(fused, scores, strict=True))
                    ordered = sorted(fused, key=by_id.get, reverse=True)
                result["reranked"] = ordered
            return result

    def rank(self, topic, query):
        # Only cache the five public, fixed queries. Never cache text,
        # document activation, model output, or a customer-specific decision.
        key = (topic, query)
        with self.lock:
            if key in self._orders:
                self.cache_hits += 1
                return list(self._orders[key])
            result = self._corroborate(self.rankings(topic, query))
            if result and key in QUERIES.values():
                self._orders[key] = tuple(result)
            return result

    @staticmethod
    def _corroborate(orders):
        ranking = orders.get("reranked", orders["hybrid"])
        # A shortlist alone is weak evidence. At least one ranker must put
        # the winner first, and the other must place it in the first two.
        if not ranking:
            return []
        first = ranking[0]
        lexical, dense = orders["bm25"], orders["vector"]
        if first not in lexical[:2] or first not in dense[:2]:
            return []
        if first != lexical[0] and first != dense[0]:
            return []
        return ranking
