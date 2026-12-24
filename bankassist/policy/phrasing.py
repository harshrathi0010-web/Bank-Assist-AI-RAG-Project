"""Small additional diagnostic written after selecting the first Phase 4D vocabulary."""

from .probes import LANGUAGES
from .suite import canonical, development_prompts, diagnostic_rows, probe_rows


def examples(suite, allowed, *, probes=False):
    """Keep this diagnostic separate from both the public suite and reviewer files."""
    if suite.external:
        return []
    seen = development_prompts() | {canonical(q) for c in suite.cases for q in c.prompts}
    parents = {f"{p.source_id}/{p.section.locator}": p for p in allowed}
    rows = []
    if probes:
        seen.update(canonical(q) for row in diagnostic_rows() for q in row[3:])
    for key, topic, target, *texts in probe_rows() if probes else diagnostic_rows():
        if target not in parents or topic not in parents[target].section.topics:
            raise ValueError("Missing, withdrawn or incompatible diagnostic target")
        for lang, question in zip(LANGUAGES, texts, strict=True):
            token = canonical(question)
            if not token or token in seen:
                raise ValueError("Repeated diagnostic wording")
            seen.add(token)
            rows.append((key, topic, lang, question, parents[target].id))
    return rows
