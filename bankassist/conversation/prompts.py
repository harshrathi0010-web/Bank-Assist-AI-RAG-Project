"""Situation-specific wording around an immutable, retrieved customer step."""

from ..policy.questions import LANGUAGES

# These phrases describe what the customer confirmed. They never claim
# access to a live account, offer an entitlement or predict a resolution.
OPENINGS = {
    "ATM-01": (
        "You said the ATM gave you no cash but your account shows a debit.",
        "आपने बताया कि खाते से पैसे कटे लेकिन एटीएम से नकद नहीं मिला।",
        "Aapne bataya ki paise kat gaye, lekin ATM se cash nahi mila.",
    ),
    "UPI-01": (
        "You said the person you paid still hasn't received the transfer.",
        "आपने बताया कि जिसे आपने पैसे भेजे थे, उसे अभी तक पैसे नहीं मिले।",
        "Aapne bataya ki jise paise bheje the, unhe abhi tak nahi mile.",
    ),
    "UPI-02": (
        "You said the shop hasn't received a payment confirmation.",
        "आपने बताया कि दुकानदार को भुगतान की पुष्टि नहीं मिली।",
        "Aapke mutabik dukaan par payment ka confirmation nahi aaya.",
    ),
    "CARD-02": (
        "You said the card payment was declined and you see no debit.",
        "आपने बताया कि कार्ड का भुगतान अस्वीकार हुआ और पैसे नहीं कटे।",
        "Aapne bataya ki card payment decline hui aur paise nahi kate.",
    ),
    "KYC-01": (
        "You want to update the address on your KYC record.",
        "आप अपने केवाईसी रिकॉर्ड में पता बदलना चाहते हैं।",
        "Aap KYC record mein apna address badalna chahte hain.",
    ),
}
SHORT = ("Thanks for confirming.", "पुष्टि के लिए धन्यवाद।", "Confirm karne ke liye shukriya.")


def allowed(context):
    i = LANGUAGES.index(context.language)
    return (SHORT[i] + " [STEP]", OPENINGS[context.key][i] + " [STEP]", "[STEP]")
