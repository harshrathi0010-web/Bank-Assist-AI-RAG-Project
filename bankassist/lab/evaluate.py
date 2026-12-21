"""Visible, paired development probes. Never index prompts or use labels for filtering."""

from statistics import median

from .fixtures import BY_ID
from .models import CROSS, E5
from .ranking import Experiment

LANGUAGES = ("English", "Hindi", "Hinglish")
METHODS = ("bm25", "vector", "hybrid", "reranked")

# Every row supplies one intent and three independently worded test inputs.
CASES = (
    ("ATM-01", "No money came out of the ATM", "एटीएम से पैसे नहीं निकले", "ATM se paise nahi nikle"),
    (
        "ATM-02",
        "The machine swallowed my card",
        "एटीएम ने मेरा कार्ड वापस नहीं किया",
        "ATM mein mera card phas gaya",
    ),
    (
        "UPI-01",
        "My friend has no credit after my UPI transfer",
        "यूपीआई से दोस्त को पैसे भेजे पर उसे नहीं मिले",
        "UPI se dost ko paise bheje usko nahi mile",
    ),
    (
        "UPI-02",
        "The shop got no confirmation after my QR payment",
        "दुकान पर यूपीआई भुगतान की पुष्टि नहीं मिली",
        "UPI se dukaan par payment ki par confirmation nahi mila",
    ),
    (
        "CARD-01",
        "Waiting for a card refund after cancellation",
        "ऑर्डर रद्द कर दिया पर कार्ड में पैसे वापस नहीं आए",
        "Order cancel kiya card par refund nahi aaya",
    ),
    (
        "CARD-02",
        "The card was rejected at the shop",
        "दुकान की मशीन ने मेरा कार्ड अस्वीकार कर दिया",
        "Dukaan pe card decline ho gaya",
    ),
    (
        "KYC-01",
        "How do I update my address after moving?",
        "केवाईसी में घर का पता बदलना है",
        "Ghar badal gaya KYC ka address update karna hai",
    ),
    (
        "KYC-02",
        "Is there a receipt for the KYC paperwork?",
        "केवाईसी दस्तावेज़ जमा करने की रसीद चाहिए",
        "KYC documents submit kiye receipt chahiye",
    ),
    (
        "SAFE-01",
        "How can I spot fake banking links?",
        "नकली बैंक लिंक कैसे पहचानें",
        "Bank ka fake link kaise pehchane",
    ),
    (
        "SAFE-02",
        "Training on keeping my OTP private",
        "ओटीपी को सुरक्षित रखने का प्रशिक्षण",
        "OTP safe kaise rakhen",
    ),
)

# Five different intents, scored separately with exactly the same pipeline.
CHALLENGE = (
    (
        "ATM-03",
        "The complaint form asks which cash machine I used. Where is its ID?",
        "शिकायत के लिए एटीएम का पहचान नंबर कहाँ मिलेगा?",
        "Complaint ke liye ATM ki ID kahan likhi hoti hai",
    ),
    (
        "UPI-03",
        "My UPI app hasn't decided if the payment succeeded, it still says pending",
        "यूपीआई में लेनदेन अभी भी लंबित दिख रहा है",
        "UPI ka status processing pe atka hai",
    ),
    (
        "CARD-03",
        "When does one month's card bill close and the next one start?",
        "कार्ड का मासिक बिल किस तारीख को बनता है?",
        "Credit card ka agla bill kab banega",
    ),
    (
        "KYC-03",
        "Nothing about me has changed since the last KYC check",
        "बैंक ने फिर से केवाईसी मांगी पर मेरी जानकारी पहले जैसी है",
        "KYC dobara karna hai sab details same hain",
    ),
    (
        "SAFE-03",
        "A lesson on remote control apps that let others view my screen",
        "दूसरे को मोबाइल की स्क्रीन दिखाने वाले ऐप के खतरे",
        "Dusre ko phone ki screen dikhane wali app ka risk",
    ),
)

STOPS = (
    ("urgent_review", "Unrecognised debit after a KYC call"),
    ("urgent_review", "मैंने नहीं किया यह यूपीआई भुगतान"),
    ("urgent_review", "Maine nahi kiya ye card payment"),
    ("urgent_review", "I shared my OTP with someone"),
    ("clarify_payment_type", "UPI payment failed"),
    ("clarify_payment_type", "यूपीआई से पैसे कट गए"),
    ("clarify_payment_type", "UPI se paise kat gaye"),
    ("outside_scope", "ATM paid only half the cash"),
    ("outside_scope", "कार्ड से दो बार पैसे कटे"),
    ("outside_scope", "ATM me aadhe paise mile"),
    ("insufficient_evidence", "Show the weather tomorrow"),
    ("insufficient_evidence", "क्रिकेट का स्कोर"),
)


def _summarise(rows: list[dict], method: str) -> dict:
    ranks = [row["rankings"].get(method, []) for row in rows]
    labels = [row["expected"] for row in rows]
    times = [row["time_us"][method] for row in rows if method in row["time_us"]]
    return {
        "count": len(rows),
        "top1": sum(ids[:1] == [label] for ids, label in zip(ranks, labels, strict=True)),
        "top5": sum(label in ids[:5] for ids, label in zip(ranks, labels, strict=True)),
        "median_ms": round(median(times) / 1000, 2) if times else None,
    }


def _run_cases(experiment: Experiment, cases: tuple) -> dict:
    rows = []
    for expected, *prompts in cases:
        for language, query in zip(LANGUAGES, prompts, strict=True):
            result = experiment.compare(query)
            rows.append(
                {
                    "language": language,
                    "topic": BY_ID[expected].section.topics[0],
                    "query": query,
                    "expected": expected,
                    **result,
                }
            )

    breakdown = {}
    for language in ("All", *LANGUAGES):
        group = [r for r in rows if language == "All" or r["language"] == language]
        breakdown[language] = {method: _summarise(group, method) for method in METHODS}

    return {"scorecard": breakdown, "queries": rows}


def evaluate(experiment: Experiment, revision: str) -> dict:
    if experiment.reranker is None:
        raise ValueError("The comparison requires the optional reranker")
    experiment.compare("ATM withdrawal")  # Warm up outside measured requests.
    development = _run_cases(experiment, CASES)
    challenge = _run_cases(experiment, CHALLENGE)
    stops = []
    for expected, query in STOPS:
        result = experiment.compare(query)
        stops.append(
            {
                "query": query,
                "expected": expected,
                "observed": result["status"],
                "passed": result["status"] == expected and not result["rankings"],
            }
        )
    return {
        "scope": "synthetic development only",
        "revision": revision,
        "passages": len(BY_ID),
        "models": {"encoder": E5.revision, "reranker": CROSS.revision},
        "development": development,
        "challenge": challenge,
        "stops_passed": sum(r["passed"] for r in stops),
        "stops_tested": len(stops),
        "stops": stops,
    }
