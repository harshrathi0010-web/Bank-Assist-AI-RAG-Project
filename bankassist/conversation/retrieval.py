"""Search the existing fictional topics. Only the customer guide can supply reply text."""

from collections import Counter
from contextlib import ExitStack
from threading import Lock

from ..lab import _experiment
from ..lab.fixtures import BY_ID, document_text
from ..lab.ranking import Experiment
from ..platform.assistance import TOPICS


def weighted_rrf(lexical, dense):
    scores = Counter()
    for weight, ranking in ((1.0, lexical), (1.2, dense)):
        for i, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] += weight / (60 + i)
    return sorted(scores, key=lambda k: (-scores[k], k))[:5]


def _local(query, topic):
    vector = TOPICS.vector(query)
    values = []
    for key, row in BY_ID.items():
        if topic in row.section.topics:
            passage = TOPICS.vector(document_text(key))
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
        self.lock = Lock()
        self.stack = ExitStack()
        self.engine = Experiment(_local) if mode == "lite" else None

    def close(self):
        with self.lock:
            self.stack.close()
            self.engine = None

    def rank(self, topic, query):
        with self.lock:
            if self.engine is None:
                self.engine = self.stack.enter_context(_experiment(rerank=self.mode == "rerank"))
            engine = self.engine
            lexical = [hit.passage.id for hit in engine.bm25.search(query, topic=topic)]
            dense = engine.dense(query, topic)
            # Require corroboration from both methods for this small guide.
            ranking = weighted_rrf(lexical, dense)
            if not ranking or not dense or not lexical:
                return []
            if engine.reranker and len(ranking) > 1:
                scores = engine.reranker.score(query, [document_text(k) for k in ranking])
                ranking = [k for _, k in sorted(zip(scores, ranking, strict=True), reverse=True)]
            if ranking[0] not in lexical or ranking[0] not in dense:
                return []
            return ranking
