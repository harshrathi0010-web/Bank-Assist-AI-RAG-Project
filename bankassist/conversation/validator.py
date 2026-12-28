"""Final allowlist validation is independent of the optional wording service."""

from ..policy.questions import LANGUAGES
from .context_builder import GUIDE
from .prompts import allowed


def valid(context, answer, documents):
    record = documents.get(context.key)
    article = GUIDE.get(context.key)
    return bool(
        article
        and record
        and record["active"]
        and record["version"] == context.revision
        and context.title == article.title
        and context.step == article.steps[LANGUAGES.index(context.language)]
        and answer in {pattern.replace("[STEP]", context.step) for pattern in allowed(context)}
    )
