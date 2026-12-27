"""Fixed training translations. Policy and language approval for live use are out of scope."""

from ..lab.draft import OPENINGS, RULES, review_case
from ..lab.intake import Language

# The en response always comes from the original intake workflow.
GREETING = {
    "en": OPENINGS,
    "hi": ("जानकारी देने के लिए धन्यवाद।", "आपकी चिंता समझ में आती है।"),
    "hinglish": ("Details batane ke liye shukriya.", "Aapki chinta samajh mein aati hai."),
}

STEPS = {
    "ATM-01": (
        "अगर खाते से पैसे कट गए और नकद नहीं मिला, तो एटीएम सहायता टीम से इस निकासी की जाँच करने को कहें।",
        "Account se paise kat gaye aur cash nahi mila. ATM support se is withdrawal ki jaanch karne ko kahein.",
    ),
    "UPI-01": (
        "जिस व्यक्ति को आपने यूपीआई से पैसे भेजे थे, उन्हें पैसे नहीं मिले। कृपया ट्रांसफर टीम से भुगतान की जाँच करने को कहें।",
        "Jise aapne UPI se paise bheje the, unhe paise nahi mile. Transfers team se payment check karne ko kahein.",
    ),
    "UPI-02": (
        "व्यापारी को यूपीआई भुगतान की पुष्टि नहीं मिली। कृपया मर्चेंट पेमेंट्स टीम से इसकी जाँच करने को कहें।",
        "Merchant ko UPI payment ka confirmation nahi mila. Merchant payments team se iski jaanch karne ko kahein.",
    ),
    "CARD-02": (
        "कृपया कार्ड सहायता टीम से उस खरीदारी की जाँच करने को कहें जिसके लिए कार्ड भुगतान अस्वीकार हुआ था।",
        "Card support se us purchase ki jaanch karne ko kahein jiske liye card decline hua tha.",
    ),
    "KYC-01": (
        "कृपया केवाईसी सहायता टीम से पूछें कि आपके लिए पता बदलने की कौन सी प्रक्रिया लागू होती है।",
        "KYC support se poochhein ki address badalne ka kaunsa process aap par lagu hota hai.",
    ),
}
QUESTIONS = {
    "authorised": (
        "क्या आपने इस लेनदेन की अनुमति दी थी?",
        "Kya aapne is transaction ki permission di thi?",
    ),
    "recipient": (
        "यह यूपीआई भुगतान किसी व्यक्ति को किया था या व्यापारी को?",
        "UPI payment kisi person ko ki thi ya merchant ko?",
    ),
    "outcome": (
        "व्यक्ति या व्यापारी ने भुगतान के बारे में क्या बताया?",
        "Recipient ya merchant ne payment ke baare mein kya bataya?",
    ),
    "debit": (
        "क्या इस लेनदेन के लिए आपके खाते से पैसे कटे हैं?",
        "Kya is transaction ke liye aapke account se paise kate hain?",
    ),
    "incident": ("यह किस तारीख को हुआ था?", "Yeh kis date ko hua tha?"),
}


def _never(*args):
    raise RuntimeError("Urgent script cannot depend on retrieval")


URGENT = {
    "en": review_case("fraud", _never, urgent=True)["draft"],
    "hi": "वित्तीय धोखाधड़ी की तुरंत रिपोर्ट करें। 1930 पर कॉल करें या cybercrime.gov.in पर जाएँ। पिन, पासवर्ड और ओटीपी किसी को न बताएँ।",
    "hinglish": "Financial fraud turant report karein. 1930 par call karein ya cybercrime.gov.in par jaayein. PIN, password aur OTP kisi ko na batayein.",
}


def locked_step(key: str, language: Language) -> str:
    """Use the same training action in both the desk and the optional wording experiment."""
    if language == "en":
        return RULES[key].step
    return STEPS[key][0 if language == "hi" else 1]


def render(result: dict, language: Language, opening: str) -> str | None:
    """Only prewritten clauses can appear in the training copy."""
    route, notes = result["route"], result["review"]
    if route == "refer":
        return None
    if route == "urgent":
        return URGENT[language]
    variant = 0 if language == "hi" else 1
    if route == "clarify":
        return result["draft"] if language == "en" else QUESTIONS[notes["missing"]][variant]
    if route != "guide" or not notes["evidence"].get("handbook"):
        raise ValueError("Evidence is required")
    key = notes["top_match"]
    step = locked_step(key, language)
    empathetic = opening == "empathetic" or (
        opening == "local" and notes["wording"] == "local_choice_B"
    )
    return f"{GREETING[language][int(empathetic)]} {step}"
