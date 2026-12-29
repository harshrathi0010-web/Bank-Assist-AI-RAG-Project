"""Exercise the real intake and answer pipeline without a customer database."""

from time import perf_counter

from ..conversation.context_builder import EDITION, context
from ..conversation.dialogue import Dialogue
from ..conversation.validator import valid
from .suite import GUIDES

DOCUMENTS = {key: {"active": 1, "version": 1} for key in GUIDES}
QUALIFIERS = {"incident", "authorised", "debit", "domestic"}


def decision(dialogue, reply):
    if reply["route"] == "clarify":
        if reply["field"] not in QUALIFIERS:
            return "ask:" + reply["field"]
    elif reply["route"] != "confirm":
        return reply["route"]
    return next((key for key, issue in GUIDES.items() if dialogue.issue == issue), "incomplete")


def replay(case, pipeline):
    start = perf_counter()
    dialogue = Dialogue(case.language)
    reply = dialogue.advance(case.text)
    first = decision(dialogue, reply)
    fields = []
    # Each payment scenario has a fixed simulated customer. No product,
    # channel, outcome or source label is ever supplied to the classifier.
    answers = {
        "incident": "yesterday",
        "authorised": "yes",
        "domestic": "yes",
        "debit": "no" if case.key.startswith("C") else "yes",
        "confirm": "confirm",
    }
    if case.guided:
        while reply["route"] in {"clarify", "confirm"}:
            field = reply["field"]
            choice = answers.pop(field, None)
            if not choice or choice not in {item["value"] for item in reply["choices"]}:
                break
            fields.append(field)
            reply = dialogue.advance(choice=choice)
    if reply["route"] == "ready":
        reply = pipeline.answer(dialogue, DOCUMENTS)
    elapsed = round(1000 * (perf_counter() - start), 3)
    citation = reply.get("citation", {})
    found = citation.get("id")
    evidence = context(dialogue, [found], DOCUMENTS) if found else None
    answered = reply["route"] == "guide"
    grounded = bool(
        answered
        and evidence
        and evidence.citation() == citation
        and citation.get("edition") == EDITION
        and valid(evidence, reply["message"], DOCUMENTS)
    )
    outcome = found if answered else decision(dialogue, reply)
    ok = first == case.expected and outcome == case.expected and (not case.guided or grounded)
    return dict(
        id=case.key,
        language=case.language,
        split=case.split,
        expected=case.expected,
        first=first,
        final=outcome,
        ok=ok,
        questions=fields,
        answered=answered,
        grounded=grounded,
        method=reply.get("method"),
        elapsed_ms=elapsed,
        prompt=case.text
        if case.expected != "blocked" and case.key != "F14"
        else "[test input hidden]",
        citation=citation if grounded else None,
        reply=reply["message"] if grounded else None,
    )
