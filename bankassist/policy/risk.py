"""Additional incident cues for local training. Never rely on these rules as the only safety net."""

import re

# Bounded gaps let an operator mention the product between the actor and the verb.
# Keep these separate from the classifier for individual sensitive tokens.
_DENIAL = re.compile(
    r"\b(?:never|did not|didn't|didn’t) (?:approv|plac|authori[sz]|request)|"
    r"can(?:not|['’]t) recogni[sz]|without (?:my )?knowledge|"
    r"(?:was never|wasn['’]t|was not) there|unknown (?:card|atm|withdrawal|payment)|"
    r"अनजान (?:कार्ड|यूपीआई|भुगतान|लेनदेन|निकासी)|अनुमति नहीं दी|मेरी जानकारी के बिना|"
    r"मैंने.{0,36}नहीं (?:निकाल|दिय|दी)|(?:गया|गई) ही नहीं|मेर[ीेा] नहीं (?:है|थे|थी)|"
    r"(?:maine|mene).{0,36}(?:nahi|nahin|nhi) (?:nikal|diy|di\b)|"
    r"\bmer[iae] (?:nahi|nhi|nahin) (?:hai|tha|thi)|(?:gaya|gayi) hi nahi|"
    r"(?:permission|ijaa?zat|jaa?nkari|consent) ke bina"
)
_COMPROMISE = re.compile(
    r"\b(?:tricked|duped|scammer|stole|hacked|cloned|took over|remote access)\b|"
    r"\b(?:card|phone|account|app|खाता|कार्ड|फोन).{0,14}(?:chori|chura|clone|gum\b|hack|control kar|चोरी|चुरा|नकल|गुम|हैक)|"
    r"card (?:has |had )?gone missing|(?:fake|नकली) (?:merchant|व्यापारी|agent|card|kyc|केवाईसी)|"
    r"(?:किसी और|अजनबी|kisi aur).{0,46}(?:फोन|कार्ड|कब्जे|phone|card|use ki)|"
    r"चोरी (?:हुए|हुआ|की)|chori (?:hua|hue|ki)|पहचान चोरी|रिमोट एक्सेस|"
    r"धोख|ठग|dhokh|thag li|(?:share (?:my |your )?screen|screen share|स्क्रीन साझा)"
)
_EXPOSURE = re.compile(
    r"(?:otp|pin|password|cvv|ओटीपी|पिन|पासवर्ड|सीवीवी).{0,25}"
    r"(?:ma+ng|dekh li|bata di|bhej di|बताया|बता दी|बता दि|देख लि|मांगा|माँगा|भेज दि)|"
    r"(?:saw|knows|exposed|revealed|disclosed|sharing|asked for).{0,20}(?:pin|password|otp|cvv)"
)


def incident_signal(text: str) -> bool:
    return any(rule.search(text) for rule in (_DENIAL, _COMPROMISE, _EXPOSURE))
