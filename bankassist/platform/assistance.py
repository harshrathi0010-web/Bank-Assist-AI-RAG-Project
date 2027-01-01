"""Local-only topic matching and evidence-backed suggestions for fictional cases."""

import math
import re
from collections import Counter
from dataclasses import replace

from ..desk.templates import GREETING, URGENT, locked_step
from ..lab import ollama, selection
from ..lab.evidence import HANDBOOK
from ..lab.fixtures import BY_ID
from ..lab.intake import PROMPTS, Intake, assess
from ..lab.qwen import CONTEXT
from ..lab.ranking import Experiment
from ..policy.complaints import hints
from ..policy.questions import LANGUAGES, question
from ..policy.retrieval import normalize, scope, screen, unsafe_instruction

# Customer confirmation, never a model prediction, determines the persisted issue.
ISSUES = {
    "atm": ("ATM", "No cash dispensed", "ATM-01"),
    "partial": ("ATM", "Only part of the cash received", None),
    "person": ("UPI", "Recipient did not get the transfer", "UPI-01"),
    "merchant": ("UPI", "Merchant did not get confirmation", "UPI-02"),
    "pending": ("UPI", "Payment still pending", None),
    "card": ("Cards", "Card payment declined", "CARD-02"),
    "duplicate": ("Cards", "Charged more than once", None),
    "billing": ("Cards", "Statement or billing date", None),
    "kyc": ("KYC", "Update my address", "KYC-01"),
    "receipt": ("KYC", "Missing acknowledgement", None),
    "fraud": ("Safety", "Unrecognised activity or suspected fraud", None),
    "other": ("Other", "Other support request", None),
}
EXAMPLES = {
    "pending": ("UPI pending payment stuck", "UPI atka hai", "यूपीआई भुगतान लंबित है"),
    "duplicate": ("charged twice for a card purchase", "card se do baar", "कार्ड से दो बार"),
    "receipt": ("KYC receipt proof of submission", "KYC ki parchi", "केवाईसी रसीद"),
}
CHOICES = {
    "ATM": "cash",
    "UPI": "channel_upi",
    "Cards": "channel_cards",
    "KYC": "kyc",
}


def grams(text):
    words = normalize(text)
    return Counter(words[i : i + 3] for i in range(len(words) - 2))


class Topics:
    """Character TF-IDF tolerates spelling differences without a model download."""

    def __init__(self):
        docs = {}
        for issue, (group, title, code) in ISSUES.items():
            if issue in ("other", "fraud"):
                continue
            examples = [group + " " + title, *PROMPTS.get(issue, ()), *EXAMPLES.get(issue, ())]
            if code:
                examples.append(BY_ID[code].section.text)
            for text in examples:
                docs[text] = issue
        df = Counter(g for text in docs for g in grams(text))
        self.idf = {g: math.log((1 + len(docs)) / (1 + n)) + 1 for g, n in df.items()}
        self.rows = [(issue, self.vector(text)) for text, issue in docs.items()]

    def vector(self, text):
        parts = {g: tf * self.idf.get(g, 1) for g, tf in grams(text).items()}
        norm = math.sqrt(sum(v * v for v in parts.values())) or 1
        return {k: v / norm for k, v in parts.items()}

    def rank(self, text):
        query = self.vector(text)
        scores = {}
        for key, row in self.rows:
            score = sum(v * row.get(g, 0) for g, v in query.items())
            scores[key] = max(scores.get(key, 0), score)
        return sorted(scores.items(), key=lambda row: -row[1])


TOPICS = Topics()


def assist(text, language):
    """Never echo or persist a complaint. A match only offers structured choices."""
    value = normalize(text)
    if not value or len(value) > 500:
        return {"route": "blocked", "message": "Enter a short fictional complaint."}
    reason = screen(value)
    if reason == "urgent_review":
        return {"route": "urgent", "message": URGENT[language], "issues": ["fraud"]}
    if reason == "sensitive_input" or unsafe_instruction(value):
        return {
            "route": "blocked",
            "message": "Remove private details, codes or instructions and try again.",
        }
    bounds = scope(value)
    topic = bounds["topic"] if bounds else None
    group = {"kyc": "KYC", "cards": "Cards", "atm": "ATM", "upi": "UPI"}.get(topic)
    ranked = TOPICS.rank(value)
    if not group and bounds and ranked[0][1] >= 0.32:
        group = ISSUES[ranked[0][0]][0]
    if not group:
        return {"route": "clarify", "message": question("product", language)["text"], "issues": []}
    choices = [k for k, _ in ranked if ISSUES[k][0] == group]
    # Explicit outcomes outrank shared words like "ATM gave". Keep alternative
    # choices visible. Only a customer selection can become a confirmed field.
    if group == "ATM":
        cash = hints(value).get("cash")
        if re.search(r"some cash|not (?:the )?full|kam (?:paise|paisa)|कुछ ही|पूरे पैसे नहीं", value):
            cash = "partial"
        elif not cash and re.search(
            r"didn.t (?:give|dispense)|gave nothing|got nothing|cash nahi mila", value
        ):
            cash = "none"
        if cash:
            first = "partial" if cash == "partial" else "atm"
            choices.sort(key=lambda key: key != first)
    prompt = (
        question(CHOICES[group], language)["text"]
        if group != "Cards"
        else ("What happened with your card?", "कार्ड में क्या समस्या हुई?", "Card par kya problem hui?")[
            LANGUAGES.index(language)
        ]
    )
    return {"route": "clarify", "message": prompt, "issues": choices}


def nearest(query, topic):
    return [
        ISSUES[key][2]
        for key, score in TOPICS.rank(query)
        if score > 0
        and ISSUES[key][2]
        and (not topic or topic in BY_ID[ISSUES[key][2]].section.topics)
    ][:5]


SEARCH = Experiment(nearest)


def suggestion(ticket, documents, choose=None):
    """Use only a fixed query derived from confirmed codes. Never pass ticket data to a model."""
    key = ticket["issue"]
    label = ISSUES[key][2]
    language = ticket["language"]
    if ticket["urgent"]:
        return {"route": "urgent", "message": URGENT[language]}
    if not label or not ticket["incident"] or (key != "kyc" and not ticket["domestic"]):
        return {
            "route": "refer",
            "message": "This case needs specialist review or more information.",
        }
    rows = tuple(
        replace(r, decision="withdrawn") if not documents[r.key]["active"] else r for r in HANDBOOK
    )
    form = Intake(
        issue="upi" if key in ("person", "merchant") else key,
        language=language,
        authorised=ticket["authorised"],
        debit=ticket["debit"],
        incident=ticket["incident"],
        recipient=key if key in ("person", "merchant") else "unknown",
        outcome={"person": "no-credit", "merchant": "no-confirmation"}.get(key, "unknown"),
    )
    # The English training query is stable across UI languages. Review wording remains localized.
    result = assess(form.model_copy(update={"language": "en"}), SEARCH.compare, records=rows)
    notes = result["review"]
    if result["route"] != "guide" or notes["top_match"] != label:
        return {
            "route": "refer",
            "message": "No matching active handbook entry for these confirmed details.",
        }
    evidence = notes["evidence"]
    step = locked_step(label, language)
    allowed = (
        CONTEXT[label][LANGUAGES.index(language)] + " [STEP]",
        GREETING[language][1] + " [STEP]",
        "[STEP]",
    )
    opening = allowed[0]
    method = "Local retrieval"
    if choose:
        try:
            selected, status = selection.select(
                choose,
                evidence["title"],
                language,
                step,
                allowed,
                scope=("suggestion", label, documents[label]["version"]),
            )
            if selected not in allowed:
                raise ollama.Unavailable("unapproved_wording")
            opening = selected
            method = "Local Qwen (cached)" if status == "cached" else "Local Qwen"
        except (ollama.Unavailable, OSError, ValueError):
            method = "Template fallback"
    return {
        "route": "guide",
        "key": label,
        "revision": documents[label]["version"],
        "source": evidence["handbook"]["reference"],
        "evidence": evidence["description"],
        "message": opening.replace("[STEP]", step),
        "method": method,
    }
