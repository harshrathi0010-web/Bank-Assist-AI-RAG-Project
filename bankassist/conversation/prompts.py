"""Only these phrasings can surround a retrieved customer guide step."""

from ..policy.questions import LANGUAGES

OPENINGS = (
    (
        "I understand why that would be concerning.",
        "मैं आपकी चिंता समझता हूँ।",
        "Aapki pareshani samajh sakta hoon.",
    ),
    (
        "Thanks for confirming the details.",
        "जानकारी की पुष्टि के लिए धन्यवाद।",
        "Details confirm karne ke liye shukriya.",
    ),
)


def allowed(context):
    i = LANGUAGES.index(context.language)
    return tuple(row[i] + " [STEP]" for row in OPENINGS) + ("[STEP]",)
