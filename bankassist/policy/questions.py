"""Short, fixed training prompts. Labels are separate from machine-readable answer codes."""

LANGUAGES = ("en", "hi", "hinglish")
PROMPTS = {
    "product": (
        "Which service is involved?",
        "किस सेवा में समस्या है?",
        "Kaunsi service mein problem hai?",
    ),
    "channel_upi": (
        "Was this UPI payment to a person or a merchant?",
        "यूपीआई से किसी व्यक्ति को पैसे भेजे थे या दुकानदार को भुगतान किया था?",
        "UPI se kisi ko paise bheje the ya dukaan par payment ki thi?",
    ),
    "channel_cards": ("How was the card used?", "कार्ड का इस्तेमाल कैसे हुआ?", "Card kaise use hua tha?"),
    "authorised": (
        "Did you authorise this transaction?",
        "क्या आपने इस लेनदेन की अनुमति दी थी?",
        "Kya aapne is transaction ki permission di thi?",
    ),
    "debit": (
        "Does the account show a debit?",
        "क्या खाते से पैसे कटे हैं?",
        "Kya account se paise kate hain?",
    ),
    "cash": (
        "How much cash came out of the ATM?",
        "एटीएम से कितना नकद निकला?",
        "ATM se kitna cash nikla?",
    ),
    "goal": (
        "What do you need help with after the failed withdrawal?",
        "असफल निकासी के बाद किस बारे में जानकारी चाहिए?",
        "Withdrawal fail hone ke baad kis baare mein help chahiye?",
    ),
    "outcome_person": (
        "What did the recipient report?",
        "पैसे पाने वाले ने क्या बताया?",
        "Jise paise bheje the unhone kya bataya?",
    ),
    "outcome_merchant": (
        "What did the merchant report?",
        "दुकानदार ने क्या बताया?",
        "Merchant ne kya bataya?",
    ),
    "domestic": (
        "Was this a domestic transaction in India?",
        "क्या यह भारत में घरेलू लेनदेन था?",
        "Kya yeh India mein domestic transaction tha?",
    ),
    "incident": (
        "When did this happen? Use YYYY-MM-DD.",
        "यह किस तारीख को हुआ? YYYY-MM-DD में लिखें।",
        "Yeh kis date ko hua? YYYY-MM-DD use karein.",
    ),
    "kyc": (
        "Which individual KYC task do you need help with?",
        "व्यक्तिगत केवाईसी के किस काम में सहायता चाहिए?",
        "Individual KYC mein kis cheez ki help chahiye?",
    ),
    "posted": (
        "Are both card charges posted?",
        "क्या दोनों कार्ड शुल्क खाते में दर्ज हो चुके हैं?",
        "Kya dono card charges post ho gaye hain?",
    ),
}
LABELS = {
    "yes": ("Yes", "हाँ", "Haan"),
    "no": ("No", "नहीं", "Nahi"),
    "unsure": ("Cannot confirm", "पता नहीं", "Pata nahi"),
    "atm": ("ATM", "एटीएम", "ATM"),
    "upi": ("UPI", "यूपीआई", "UPI"),
    "cards": ("Card", "कार्ड", "Card"),
    "kyc": ("KYC", "केवाईसी", "KYC"),
    "upi-person": ("Person", "व्यक्ति", "Person"),
    "upi-merchant": ("Merchant", "दुकानदार", "Merchant"),
    "card-pos": ("Shop terminal", "दुकान की मशीन", "Shop ki machine"),
    "card-online": ("Online purchase", "ऑनलाइन खरीदारी", "Online payment"),
    "card-transfer": ("Card to card", "कार्ड से कार्ड", "Card se card"),
    "no-credit": ("No credit", "पैसे नहीं मिले", "Paise nahi mile"),
    "no-confirmation": ("No confirmation", "पुष्टि नहीं मिली", "Confirmation nahi mila"),
    "pending": ("Pending", "लंबित", "Pending"),
    "complete": ("Successful", "सफल", "Successful"),
    "none": ("No cash", "कुछ भी नहीं", "Cash nahi mila"),
    "partial": ("Some cash", "कुछ नकद", "Thoda cash mila"),
    "full": ("Full amount", "पूरी राशि", "Poora cash mila"),
    "failure": ("No cash after debit", "पैसे कटे पर नकद नहीं मिला", "Paise kate, cash nahi mila"),
    "timing": ("Time to recredit", "पैसे वापस आने की समय सीमा", "Paise kab wapas aayenge"),
    "compensation": ("Compensation for delay", "देरी का मुआवजा", "Delay ka compensation"),
    "complaint": ("Lodging a complaint", "शिकायत दर्ज करना", "Complaint karna"),
    "contact": ("Finding contact details", "संपर्क जानकारी", "Contact details"),
    "escalate": ("Unresolved complaint", "अनसुलझी शिकायत", "Complaint unresolved hai"),
    "address": ("Address change", "पता बदलना", "Address change"),
    "unchanged": ("No changes", "कोई बदलाव नहीं", "Koi change nahi"),
    "receipt": ("Acknowledgement", "रसीद", "Acknowledgement"),
    "other": ("Something else", "कुछ और", "Kuch aur"),
}
OPTIONS = {
    "product": ("upi", "atm", "cards", "kyc"),
    "channel_upi": ("upi-person", "upi-merchant"),
    "channel_cards": ("card-pos", "card-online", "card-transfer"),
    "authorised": ("yes", "no"),
    "debit": ("yes", "no"),
    "domestic": ("yes", "no"),
    "posted": ("yes", "no"),
    "outcome_person": ("no-credit", "pending", "complete"),
    "outcome_merchant": ("no-confirmation", "pending", "complete"),
    "cash": ("none", "partial", "full"),
    "goal": ("failure", "timing", "compensation", "complaint", "contact", "escalate"),
    "kyc": ("address", "unchanged", "receipt", "other"),
    "incident": (),
}


def question(key: str, language: str) -> dict:
    i = LANGUAGES.index(language)
    return {
        "field": key.split("_")[0],
        "text": PROMPTS[key][i],
        "options": [{"value": v, "label": LABELS[v][i]} for v in (*OPTIONS[key], "unsure")],
    }
