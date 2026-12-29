"""The only path from confirmed facts to a customer-visible training answer."""

import logging

from .context_builder import context
from .generator import generate
from .query_builder import build
from .validator import valid

log = logging.getLogger(__name__)


class Pipeline:
    def __init__(self, search, choose, model_lock):
        self.search = search
        self.choose = choose
        self.model_lock = model_lock

    def answer(self, dialogue, documents):
        request = build(dialogue)
        if request is None:
            return dialogue.refer()
        try:
            ranking = self.search.rank(*request)
        except ImportError:
            log.warning(
                "E5 dependencies missing. Install requirements-lab.txt in this environment."
            )
            return dialogue.refer()
        except (OSError, RuntimeError, ValueError):
            log.warning("Search unavailable. Stop other local index users and check 'lab setup'.")
            return dialogue.refer()
        except Exception:
            # Some optional native libraries raise their own exception classes.
            # Do not print exception bodies or a user message to application logs.
            log.warning("Customer retrieval unavailable. Check the selected local index.")
            return dialogue.refer()
        evidence = context(dialogue, ranking, documents)
        if not evidence:
            return dialogue.refer()
        message, method = generate(evidence, self.choose, self.model_lock)
        if not valid(evidence, message, documents):
            return dialogue.refer()
        return {
            "route": "guide",
            "message": message,
            "citation": evidence.citation(),
            "method": method,
            "retrieval": self.search.mode,
        }
