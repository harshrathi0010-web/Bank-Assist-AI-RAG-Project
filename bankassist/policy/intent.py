"""Phase 5C ATM questions. Wording guides retrieval, never a confirmed fact."""

import re

from .retrieval import normalize
from .trial import trial_concepts

# A time expression can describe a past event. Look for the remedy the speaker
# is asking about before falling back to incident words such as cash or debit.
_REMEDY = re.compile(
    r"\b(?:compensat\w*|penalt\w*|recompense|damages|mu+a+w\w*|harja+n\w*)\b|"
    r"हर्जाना|हरजाना|मुआव|क्षतिपूर्ति|भरपाई|"
    r"\b(?:payable|get paid|owe[ds]?|entitled|qualify|reimburse\w*|anything extra)\b.{0,40}"
    r"\b(?:delay|late|lateness)\b|"
    r"\b(?:delay|late|deadline)\b.{0,55}\b(?:payable|get paid|entitled|owe[ds]?|anything extra)\b|"
    r"(?:deri|delay|late hone) (?:ki wajah se|ke liye|par).{0,32}(?:milta|milega|milen|paisa)|"
    r"देरी (?:के लिए|की वजह से|पर).{0,30}(?:मिल|राशि)"
)
_ESCALATE = re.compile(
    r"\b(?:appeal|disagree with|challenge (?:the|their) decision|not happy with)\b|"
    r"(?:फैसल|निर्णय).{0,32}(?:सहमत नहीं|असहमत|खुश नहीं)|"
    r"(?:decision|faisl\w*|jawa+b).{0,28}(?:khush|sehmat|sahmat) (?:nahi|nhi)"
)
_WAIT = re.compile(
    r"\b(?:maximum|longest)\b.{0,30}\b(?:wait|days|time|period)\b|"
    r"\b(?:how long|until when|by when|how soon|time limit|last date|deadline)\b|"
    r"\b(?:a+khi?r[iy]|antim) (?:date|din|taari?kh)\b|"
    r"आखि(?:र|ऱ|ऱ)ी तारीख|अंतिम तिथि|कितने दिन|समय सीमा"
)
_FILE = re.compile(
    r"\b(?:case|ticket|dispute|shika+ya+t) (?:kaise |kaha+n? )?(?:khol|darj|raise|file)|"
    r"(?:मामला|केस) (?:कैसे |कहाँ )?(?:दर्ज|खोल)"
)


def atm_request(text: str) -> str | None:
    """Return a specific goal in the intake vocabulary, or leave it open."""
    if _ESCALATE.search(text):
        return "escalate"
    if _REMEDY.search(text):
        return "compensation"
    if _FILE.search(text):
        return "complaint"
    if _WAIT.search(text):
        return "timing"
    return None


def intent_concepts(query: str, topic: str | None) -> tuple[str, ...]:
    previous = trial_concepts(query, topic)
    if topic != "atm" or previous in {("contact",), ("escalation",)}:
        return previous
    goal = atm_request(normalize(query))
    if not goal or (goal == "timing" and previous in {("complaint",), ("compensation",)}):
        return previous
    return ("escalation" if goal == "escalate" else goal,)
