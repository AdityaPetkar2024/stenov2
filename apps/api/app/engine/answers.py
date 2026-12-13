"""Deterministic reading of one-by-one answers: which language, which department, a question or an answer,
yes / no / skip, and the value for the field Steno just asked about. No LLM."""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Optional

from .common import normalize_digits, parse_date

NUMBER_WORDS = {
    # en / hinglish / kanglish / hi / kn, 1..12
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "ondu": 1, "eradu": 2, "mooru": 3, "naalku": 4,
    "aidu": 5, "aaru": 6, "elu": 7, "entu": 8, "ombattu": 9, "hattu": 10,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5, "ಆರು": 6, "ಏಳು": 7, "ಎಂಟು": 8, "ಒಂಬತ್ತು": 9, "ಹತ್ತು": 10,
}

MONTHS = {
    1: ["jan", "january", "जनवरी", "ಜನವರಿ"], 2: ["feb", "february", "फरवरी", "ಫೆಬ್ರವರಿ"],
    3: ["mar", "march", "मार्च", "ಮಾರ್ಚ್"], 4: ["apr", "april", "अप्रैल", "ಏಪ್ರಿಲ್"], 5: ["may", "मई", "ಮೇ"],
    6: ["jun", "june", "जून", "ಜೂನ್"], 7: ["jul", "july", "जुलाई", "ಜುಲೈ"], 8: ["aug", "august", "अगस्त", "ಆಗಸ್ಟ್"],
    9: ["sep", "sept", "september", "सितंबर", "सितम्बर", "ಸೆಪ್ಟೆಂಬರ್"], 10: ["oct", "october", "अक्टूबर", "ಅಕ್ಟೋಬರ್"],
    11: ["nov", "november", "नवंबर", "नवम्बर", "ನವೆಂಬರ್"], 12: ["dec", "december", "दिसंबर", "दिसम्बर", "ಡಿಸೆಂಬರ್"],
}

_END = r"(?![\w\u0900-\u0963\u0966-\u097F\u0C80-\u0CFF])"  # a danda (।) ends a word
_YES = re.compile(r"^\W*(yes|yeah|yep|yup|haan|haa|han|ha|ji|ji haan|sahi|sahi hai|correct|right|ok|okay|theek|"
                  r"houdu|howdu|hudu|sari|ಹೌದು|ಹೂಂ|ಹೂ|ಸರಿ|ಸರಿಯಿದೆ|हाँ|हां|हा|जी|जी हाँ|सही|सही है|ठीक|ठीक है)" + _END, re.I)
_NO = re.compile(r"^\W*(no|nope|nahi|nahin|nai|galat|wrong|illa|alla|ಇಲ್ಲ|ಅಲ್ಲ|ತಪ್ಪು|नहीं|नही|ना|गलत)" + _END, re.I)
_SKIP = re.compile(r"(?<![\w\u0900-\u097F\u0C80-\u0CFF])(skip|don'?t know|dont know|not sure|no idea|later|pata nahi|nahi pata|maloom nahi|malum nahi|"
                   r"gottilla|gotilla|ಗೊತ್ತಿಲ್ಲ|ನಂತರ|ಬಿಡಿ|पता नहीं|मालूम नहीं|बाद में|छोड़ो|छोड़ें)" + _END, re.I)


def yes_no(text: str) -> Optional[str]:
    t = (text or "").strip()
    if _YES.search(t):
        return "yes"
    if _NO.search(t):
        return "no"
    return None


def is_skip(text: str) -> bool:
    return bool(_SKIP.search(text or ""))


def pick_language(text: str) -> Optional[str]:
    t = (text or "").lower()
    if re.search(r"kannada|kannad|ಕನ್ನಡ|कन्नड़|कन्नड", t):
        return "kn"
    if re.search(r"hindi|हिंदी|हिन्दी|ಹಿಂದಿ", t):
        return "hi"
    if re.search(r"english|angrezi|inglish|ಇಂಗ್ಲಿಷ್|अंग्रेज़ी|अंग्रेजी|इंग्लिश", t):
        return "en"
    if re.search(r"[ಀ-೿]", t):
        return "kn"
    if re.search(r"[ऀ-ॿ]", t):
        return "hi"
    return None


def pick_department(text: str) -> Optional[str]:
    t = (text or "").lower()
    if re.search(r"ration|rashan|ration card|pds|ಪಡಿತರ|ರೇಷನ್|राशन|अनाज|ಅಕ್ಕಿ|rice|chawal|चावल|food grain", t):
        return "ration"
    # property records (GBA / BBMP e-Khata). Plain "खाता" is left out: in Hindi it also means a bank account.
    if re.search(r"e-?\s?kh?atha?\b|\bkhatha\b|\b[ab][- ]khata\b|\bkhata\b|ಖಾತಾ|ಖಾತೆ|ई-?\s?खाता|property tax|"
                 r"\bbbmp\b|\bgba\b|e-?aasthi|\bepid\b|mutation|ಆಸ್ತಿ ತೆರಿಗೆ|संपत्ति कर|प्रॉपर्टी टैक्स", t):
        return "khata"
    if re.search(r"electric|bescom|bijli|current|karent|power|light|meter|ವಿದ್ಯುತ್|ಕರೆಂಟ್|ಬೆಸ್ಕಾಂ|ಲೈಟ್|बिजली|"
                 r"बेस्कॉम|लाइट|करंट|fuse|ಫ್ಯೂಸ್|फ्यूज", t):
        return "electricity"
    # property records (GBA / BBMP e-Khata). Plain "खाता"/"ಖಾತೆ" are left out:
    # they also mean a bank or BESCOM account. Checked after electricity for the same reason.
    if re.search(r"e-?\s?kh?atha?\b|\bkhatha\b|\b[ab][- ]khata\b|\bkhata\b|ಖಾತಾ|ಇ-ಖಾತೆ|ई-?\s?खाता|property tax|"
                 r"\bbbmp\b|\bgba\b|e-?aasthi|\bepid\b|mutation|ಆಸ್ತಿ ತೆರಿಗೆ|संपत्ति कर|प्रॉपर्टी टैक्स", t):
        return "khata"
    if re.search(r"\bitr\b|income tax|tax return|aaykar|आयकर|ಆದಾಯ ತೆರಿಗೆ|इनकम टैक्स", t):
        return "itr"
    if re.search(r"other|something else|kuch aur|aur kuch|ಬೇರೆ|कुछ और|दूसरा", t):
        return "other"
    return None


# a citizen asking about the rules, not answering Steno's question
_Q_WORDS = re.compile(
    r"^\s*(what|how|why|when|which|who|can|could|should|is|are|does|do|will|may|tell me about|explain)\b|"
    r"\b(my rights?|the law|rules?|section|act says|kya hai|kya hota|kya kar sakte|kitne din|kitna din|kab tak|kaise|kyun|"
    r"kyon|adhikar|niyam|kanoon|eshtu dina|yaake|hege|enu niyama|hakku)\b|"
    r"(क्या|कितने दिन|कितना|कैसे|क्यों|कब तक|अधिकार|नियम|कानून|ಎಷ್ಟು ದಿನ|ಹೇಗೆ|ಯಾಕೆ|ಏಕೆ|ಏನು ನಿಯಮ|ಹಕ್ಕು|ನಿಯಮ|ಕಾನೂನು|ಬಹುದೇ|ಬಹುದಾ|ಮಾಡಬಹುದು)", re.I)


def is_question(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if t.endswith("?") or t.endswith("？"):
        return True
    return bool(_Q_WORDS.search(t))


def _first_int(text: str) -> Optional[int]:
    t = normalize_digits(text or "").replace(",", "")
    m = re.search(r"\d+", t)
    if m:
        return int(m.group(0))
    for w in re.findall(r"[\wऀ-ॿಀ-೿]+", t.lower()):
        if w in NUMBER_WORDS:
            return NUMBER_WORDS[w]
    return None


def spoken_date(text: str, today: Optional[date] = None) -> Optional[str]:
    today = today or date.today()
    t = normalize_digits(text or "").lower()
    m = re.search(r"\b(\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2})\b", t)
    if m:
        raw = m.group(1)
        if re.fullmatch(r"\d{1,2}[-/.]\d{1,2}[-/.]\d{2}", raw):
            raw = raw[:-2] + "20" + raw[-2:]
        d = parse_date(raw)
        if d:
            return d.isoformat()
    for mon, names in MONTHS.items():
        for n in names:
            mm = re.search(rf"(\d{{1,2}})\s*(?:st|nd|rd|th)?\s*(?:of\s+)?{re.escape(n)}\w*(?:\s*,?\s*(\d{{4}}))?", t)
            if not mm:
                mm2 = re.search(rf"{re.escape(n)}\w*\s+(\d{{1,2}})(?:\s*,?\s*(\d{{4}}))?", t)
                mm = mm2
            if mm:
                day, year = int(mm.group(1)), int(mm.group(2)) if mm.group(2) else today.year
                try:
                    d = date(year, mon, day)
                except ValueError:
                    continue
                if not mm.group(2) and d > today:
                    d = date(year - 1, mon, day)
                return d.isoformat()
    n = _first_int(t)
    if n is not None and n < 400 and re.search(r"day|din|दिन|ದಿನ|ago|pehle|पहले|ಹಿಂದೆ|since|se\b|से|ಇಂದ", t):
        return (today - timedelta(days=n)).isoformat()
    if n is not None and n < 60 and re.search(r"week|hafta|हफ्ते|हफ़्ते|ವಾರ", t):
        return (today - timedelta(days=7 * n)).isoformat()
    if re.search(r"yesterday|kal\b|कल|ನಿನ್ನೆ", t):
        return (today - timedelta(days=1)).isoformat()
    if re.search(r"today|aaj|आज|ಇಂದು|ಇವತ್ತು|this morning", t):
        return today.isoformat()
    return None


def _strip_lead(text: str) -> str:
    t = (text or "").strip().strip(".!,")
    t = re.sub(r"^(my name is|name is|i am|i'm|this is|mera naam|mera nam|naam|मेरा नाम|ನನ್ನ ಹೆಸರು|ನಾನು|"
               r"i live in|i stay in|main|mai|ನಾವು|ಊರು|हम|मैं)\s+", "", t, flags=re.I)
    t = re.sub(r"\s+(hai|hoon|hu|है|हूँ|हूं|ಇದ್ದೇನೆ|ಇದೆ|ಆಗಿದೆ)$", "", t, flags=re.I)
    return t.strip().strip(".!,")


def ration_problem(text: str) -> Optional[str]:
    t = (text or "").lower()
    if re.search(r"finger|thumb|biometric|angutha|anguta|अंगूठा|बायोमेट्रिक|ಬೆರಳಚ್ಚು|ಬೆರಳು|ಹೆಬ್ಬೆರಳು|e-?kyc|ekyc", t):
        return "biometric"
    if re.search(r"cancel|deleted|name add|add name|modification|correction|address change|update card|ತಿದ್ದುಪಡಿ|ರದ್ದು|ಹೆಸರು ಸೇರಿಸ|नाम जोड़|रद्द|संशोधन", t):
        return "card_modification"
    if re.search(r"\bless\b|kam\b|कम|ಕಡಿಮೆ|short|only \d|sirf|सिर्फ|ಮಾತ್ರ", t):
        return "less_given"
    if re.search(r"not (?:given|get|got|received)|didn'?t (?:get|give)|nahi mila|nahi diya|नहीं मिला|नहीं दिया|"
                 r"ಸಿಕ್ಕಿಲ್ಲ|ಕೊಟ್ಟಿಲ್ಲ|ಕೊಡಲಿಲ್ಲ|ಸಿಗಲಿಲ್ಲ|no ration|refused|mana kar|मना|ನಿರಾಕರಿಸ", t):
        return "not_given"
    return None


def ration_extract(text: str) -> dict:
    """Ration fields volunteered in free speech."""
    t = normalize_digits(text or "")
    low = t.lower()
    out: dict = {}
    m = re.search(r"(?:ration card|card|rc|ರೇಷನ್ ಕಾರ್ಡ್|ಪಡಿತರ ಚೀಟಿ|ಕಾರ್ಡ್|राशन कार्ड|कार्ड)[^\d]{0,20}(\d[\d\s-]{5,16}\d)", low)
    if m:
        out["ration_card_number"] = re.sub(r"[\s-]", "", m.group(1))
    p = ration_problem(low)
    if p:
        out["ration_problem"] = p
    m = re.search(r"(\d{1,2}|[\wऀ-ॿಀ-೿]+)\s*(?:members|people|persons|log|लोग|सदस्य|ಜನ|ಸದಸ್ಯರು|ಮಂದಿ)", low)
    if m:
        n = _first_int(m.group(1))
        if n and n < 30:
            out["family_members"] = str(n)
    m = re.search(r"(\d{1,3}(?:\.\d)?)\s*(?:kg|kilo|किलो|ಕೆಜಿ|ಕಿಲೋ)", low)
    if m:
        out["ration_received_kg"] = m.group(1)
    if re.search(r"antyodaya|aay|अंत्योदय|ಅಂತ್ಯೋದಯ", low):
        out["ration_card_type"] = "aay"
    elif re.search(r"\bbpl\b|priority|phh|बीपीएल|ಬಿಪಿಎಲ್|ಆದ್ಯತ", low):
        out["ration_card_type"] = "phh"
    for mon, names in MONTHS.items():
        if any(re.search(rf"(?<![a-z]){re.escape(n)}", low) for n in names if len(n) > 3):
            out["ration_month"] = names[1] if len(names) > 1 and names[1].isascii() else names[0]
            break
    return out


def khata_problem(text: str) -> Optional[str]:
    t = (text or "").lower()
    if re.search(r"b[- ]?to[- ]?a|b khata to a|new khata|ಹೊಸ ಖಾತ|ಬಿ ಇಂದ ಎ|ಬಿ ಖಾತ|नया खाता", t):
        return "b_to_a_pending"
    if re.search(r"mutation|transfer|reject|rejected|ತಿರಸ್ಕೃತ|ಮ್ಯುಟೇಶನ್|ವರ್ಗಾವಣೆ|म्यूटेशन|रिजेक्ट|ट्रांसफर", t):
        return "mutation_rejected"
    if re.search(r"mismatch|wrong name|spelling|dimension|area wrong|correction|clubbed|ಹೆಸರು ತಪ್ಪು|ತಿದ್ದುಪಡಿ|ವಿಸ್ತೀರ್ಣ|नाम गलत|स्पेलिंग", t):
        return "name_area_mismatch"
    if re.search(r"final|draft|pending|stuck|delay|not issued|ಬಾಕಿ|ವಿಳಂಬ|ಅಂತಿಮ|पेंडिंग|देरी|फाइनल|फ़ाइनल", t):
        return "final_stuck"
    return None


def khata_extract(text: str) -> dict:
    """e-Khata fields volunteered in free speech."""
    t = normalize_digits(text or "")
    low = t.lower()
    out: dict = {}
    m = re.search(r"(?:epid|e-pid|pid|sas|application|sakala|ಇಪಿಐಡಿ|ಅರ್ಜಿ|आवेदन)[^\dA-Za-z]{0,20}([A-Za-z0-9][\w/-]{6,17})", t, re.I)
    if m and sum(ch.isdigit() for ch in m.group(1)) >= 6:
        out["epid"] = re.sub(r"[\s/-]", "", m.group(1)).upper()
    else:
        m2 = re.search(r"\b(\d{10})\b", t)
        if m2:
            out["epid"] = m2.group(1)
    kp = khata_problem(low)
    if kp:
        out["khata_problem"] = kp
    dt = spoken_date(t)
    if dt:
        out["khata_applied_date"] = dt
    return out


_NOT_ID = {"RRNO", "ACCOUNT", "ACCOUNTID", "BESCOM"}


def alnum_id(text: str) -> Optional[str]:
    """An RR / account number printed with letters, e.g. "MS6SH52309" (letters and digits together, 6-15 long)."""
    for tok in re.findall(r"[A-Za-z0-9]{6,15}", text or ""):
        up = tok.upper()
        if up in _NOT_ID or not re.search(r"\d", up) or not re.search(r"[A-Z]", up):
            continue
        if re.fullmatch(r"\d+(ST|ND|RD|TH|KG|RS|INR)", up) or re.fullmatch(r"(RS|INR)\d+", up):
            continue
        if sum(c.isdigit() for c in up) >= 3:
            return up
    return None


ID_RULES = {
    # BESCOM prints a 10-digit Account ID on every bill; older bills show an RR number with letters (e.g. MS6SH52309)
    "account_id": {"digits": (10, 10), "alnum": (5, 15)},
    "ration_card_number": {"digits": (10, 15), "alnum": None},
    # GBA/BBMP ePID & SAS Property Tax ID are 10 digits; Sakala GSC / e-Aasthi application IDs can be alphanumeric (7-18 chars)
    "epid": {"digits": (8, 14), "alnum": (6, 18)},
}


def check_id(field: str, value: str) -> Optional[dict]:
    """None if the id has a plausible length, else {"kind", "got", "want"} describing what is wrong."""
    rule = ID_RULES.get(field)
    if not rule or not value:
        return None
    v = re.sub(r"[\s/-]", "", str(value)).upper()
    if v.isdigit():
        lo, hi = rule["digits"]
        if lo <= len(v) <= hi:
            return None
        return {"kind": "short" if len(v) < lo else "long", "got": len(v), "want": f"{lo}" if lo == hi else f"{lo}-{hi}"}
    if rule["alnum"] and re.fullmatch(r"[A-Z0-9]+", v):
        lo, hi = rule["alnum"]
        if lo <= len(v) <= hi:
            return None
        return {"kind": "short" if len(v) < lo else "long", "got": len(v), "want": f"{lo}-{hi}"}
    return {"kind": "format", "got": len(v), "want": ""}


def parse_for_field(field: str, text: str) -> Optional[str]:
    """The value for the field Steno asked about, or None if the answer does not fit it."""
    t = normalize_digits(text or "").strip()
    if not t:
        return None
    if field not in ("notice_received",) and yes_no(t) and len(t.split()) <= 3:
        return None  # "yes" / "no" is never a name, a place or a number
    if field in ("account_id", "epid"):
        rr = alnum_id(t)
        if rr:
            return rr
    if field in ("account_id", "ration_card_number", "application_number", "epid"):
        m = re.search(r"\d[\d\s/-]{3,20}\d", t)
        if not m:
            return None
        v = re.sub(r"[\s]", "", m.group(0))
        return v if field == "application_number" else re.sub(r"[-/]", "", v)
    if field in ("disputed_amount", "previous_avg_amount"):
        m = re.search(r"\d[\d,]*(?:\.\d+)?", t)
        if not m:
            return None
        v = m.group(0).replace(",", "")
        return None if len(v.split(".")[0]) > 7 else v  # a 10-digit account number is not a bill amount
    if field in ("family_members",):
        n = _first_int(t)
        return str(n) if n and n < 30 else None
    if field == "ration_received_kg":
        m = re.search(r"\d+(?:\.\d+)?", t)
        if m:
            return m.group(0)
        n = _first_int(t)
        return str(n) if n is not None else ("0" if re.search(r"nothing|kuch nahi|कुछ नहीं|ಏನೂ ಇಲ್ಲ|zero", t.lower()) else None)
    if field in ("bill_date", "due_date", "outage_since", "disconnection_date", "complaint_date", "application_date", "khata_applied_date"):
        return spoken_date(t)
    if field == "notice_received":
        return yes_no(t)
    if field == "area_type":
        low = t.lower()
        if re.search(r"village|rural|gaon|gaanv|गांव|गाँव|ಹಳ್ಳಿ|ಗ್ರಾಮ", low):
            return "rural"
        if re.search(r"bengaluru|bangalore|city|metro|ಬೆಂಗಳೂರು|बेंगलुरु|शहर|ನಗರ", low):
            return "metro"
        if re.search(r"town|kasba|कस्बा|ಪಟ್ಟಣ|municipal", low):
            return "municipal"
        return None
    if field == "ration_problem":
        return ration_problem(t) or ("other" if len(t) > 3 else None)
    if field == "khata_problem":
        return khata_problem(t) or ("other" if len(t) > 3 else None)
    if field == "ration_card_type":
        return ration_extract(t).get("ration_card_type")
    if field == "ration_month":
        for mon, names in MONTHS.items():
            if any(re.search(rf"(?<![a-z]){re.escape(n)}", t.lower()) for n in names):
                return names[1] if len(names) > 1 and names[1].isascii() else names[0]
        if re.search(r"this month|is mahine|इस महीने|ಈ ತಿಂಗಳು", t.lower()):
            return date.today().strftime("%B")
        return _strip_lead(t)[:30] or None
    if field == "meter_problem":
        return _strip_lead(t)[:60] or None
    if field in ("consumer_name", "taluk"):
        v = _strip_lead(t)
        return v[:60] if v and not re.search(r"\d{4,}", v) else None
    return _strip_lead(t)[:80] or None
