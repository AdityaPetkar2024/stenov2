"""Text as it should be *spoken*: the screen keeps '/', '2nd', '2026-11-02' and 'Rs 2304', but a voice reads them
letter by letter ('slash', '2 N D'). Only the audio text changes; numbers are never altered, only worded around."""
from __future__ import annotations

import re

OR = {"en": " or ", "hi": " अथवा ", "kn": " ಅಥವಾ "}
MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "kn": ["ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ", "ಆಗಸ್ಟ್", "ಸೆಪ್ಟೆಂಬರ್", "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"],
}
EN_ORD = ["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh",
          "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth",
          "twentieth", "twenty-first", "twenty-second", "twenty-third", "twenty-fourth", "twenty-fifth", "twenty-sixth",
          "twenty-seventh", "twenty-eighth", "twenty-ninth", "thirtieth", "thirty-first"]
HI_ORD = {1: "पहला", 2: "दूसरा", 3: "तीसरा", 4: "चौथा", 6: "छठा"}
CUR = {"en": "rupees", "hi": "रुपये", "kn": "ರೂಪಾಯಿ"}


def _ordinal(n: int, lang: str) -> str:
    if lang == "en":
        return EN_ORD[n] if 0 < n < len(EN_ORD) else f"{n}th"
    if lang == "hi":
        return HI_ORD.get(n, f"{n}वाँ")
    return f"{n}ನೇ"


def _date(d: int, m: int, y: str, lang: str) -> str:
    if not (1 <= m <= 12 and 1 <= d <= 31):
        return ""
    return f"{d} {MONTHS[lang][m - 1]} {y}"


def speakable(text: str, lang: str) -> str:
    lang = lang if lang in OR else "en"
    t = text or ""
    # dates: 2026-11-02 and 02-11-2026 / 02/11/2026
    t = re.sub(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", lambda m: _date(int(m[3]), int(m[2]), m[1], lang) or m[0], t)
    t = re.sub(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b", lambda m: _date(int(m[1]), int(m[2]), m[3], lang) or m[0], t)
    # ordinals: 2nd, 21st
    t = re.sub(r"\b(\d{1,2})\s?(st|nd|rd|th)\b", lambda m: _ordinal(int(m[1]), lang), t, flags=re.I)
    # currency before the number: 'Rs 2304', 'रु 2304', 'ರೂ 2304', '₹2304' -> '2304 rupees'
    t = re.sub(r"(?:\bRs\.?|₹|रु\.?|ರೂ\.?)\s*(\d+(?:,\d{2,3})*(?:\.\d+)?)", lambda m: f"{m[1]} {CUR[lang]}", t)
    # a slash between words is 'or' (not inside numbers like 12/2026, not in URLs)
    t = re.sub(r"(?<=[^\d\s/:])\s*/\s*(?=[^\d\s/])", OR[lang], t)
    t = re.sub(r"(?<=[^\d/:])\s+/\s+(?=[^\d/])", OR[lang], t)
    return re.sub(r"[ \t]{2,}", " ", t)
