"""Candidate field extraction from a citizen's words. LLM proposes, regex backs it up; the citizen confirms."""
from __future__ import annotations

import re

from datetime import date, timedelta

from .common import normalize_digits, parse_date
from ..services.llm_client import get_llm

FIELD_SCHEMA = {
    "type": "object",
    "properties": {
        "consumer_name": {"type": ["string", "null"]},
        "account_id": {"type": ["string", "null"]},
        "taluk": {"type": ["string", "null"]},
        "disputed_amount": {"type": ["string", "null"]},
        "previous_avg_amount": {"type": ["string", "null"]},
        "bill_date": {"type": ["string", "null"]},
        "due_date": {"type": ["string", "null"]},
        "issue_summary_en": {"type": ["string", "null"]},
        "complaint_type": {"type": ["string", "null"],
                           "enum": ["billing", "no_supply", "disconnection", "meter_fault", "new_connection", None]},
        "complaint_type_confidence": {"type": ["number", "null"]},
        "complaint_type_evidence": {"type": ["string", "null"]},
        "outage_since": {"type": ["string", "null"]},
        "disconnection_date": {"type": ["string", "null"]},
        "notice_received": {"type": ["string", "null"], "enum": ["yes", "no", None]},
        "bill_paid": {"type": ["string", "null"], "enum": ["yes", None]},
        "meter_problem": {"type": ["string", "null"]},
        "complaint_date": {"type": ["string", "null"]},
        "application_number": {"type": ["string", "null"]},
        "application_date": {"type": ["string", "null"]},
        "area_type": {"type": ["string", "null"], "enum": ["metro", "municipal", "rural", None]},
    },
    "required": ["consumer_name", "account_id", "taluk", "disputed_amount", "previous_avg_amount", "bill_date",
                 "due_date", "issue_summary_en", "complaint_type", "complaint_type_confidence", "complaint_type_evidence", "outage_since", "disconnection_date",
                 "notice_received", "bill_paid", "meter_problem", "complaint_date", "application_number", "application_date",
                 "area_type"],
    "additionalProperties": False,
}

SYSTEM = (
    "You extract candidate fields from a citizen's spoken electricity complaint (Kannada, Hindi, English, or "
    "code-mixed). complaint_type: billing (wrong or high bill), no_supply (power off / outage), disconnection "
    "(connection cut, e.g. without notice), meter_fault (meter fast, stopped, burnt) or new_connection (applied, "
    "not yet connected); null if the citizen has not said which problem (e.g. only 'electricity complaint'). "
    "complaint_type_confidence: 0 to 1, how sure you are. complaint_type_evidence: the citizen's own words, copied "
    "exactly, that show the type (e.g. 'फ्यूज़ ले लिया'); null if none. A passing mention of the bill does not make it "
    "billing when the citizen says the connection was cut or the fuse taken. Speech recognition may write "
    "'फस' for 'फ्यूज़' (fuse). Copy numbers exactly as spoken, digits only for amounts, account id and application number. "
    "Dates as YYYY-MM-DD only if clearly stated. notice_received: yes/no only if the citizen says whether a written "
    "notice came. bill_paid: yes only if the citizen says they themselves paid their bill (not a neighbour). "
    "A lineman removing the fuse is a disconnection. meter_problem: a few English words (e.g. 'running fast'). Use null for anything not said. "
    "issue_summary_en: one short, formal, first-person English sentence describing the problem itself, e.g. "
    "'My electricity supply was disconnected when my neighbour's connection was cut.'; do not mention laws, deadlines, "
    "offices, or judge anyone. Use null when this message does not describe the problem (it only gives an address, "
    "a name, a number, a date, a department or a yes/no)."
)


# the citizen says they paid; a "did not pay" in the same sentence is about someone else
_PAID_YES = re.compile(
    r"(?<!not )(?<!n't )(?<!never )(?:paid|cleared|settled)\s+(?:my|the|all|our)?\s*(?:electricity\s+)?(?:bills?|dues)"
    r"|bills?\s+(?:is|was|are|has been)\s+(?:already\s+)?paid"
    r"|bill\s*(?:bhi\s+)?(?:bhar diya|bhara|bhar chuka|jama kar|pay kar)"
    r"|(?:बिल|bill)\s*(?:भी\s+)?(?:भर दिया|भरा|भरी|भर चुका|जमा कर|चुका दिया|पे कर)"
    r"|(?:ಬಿಲ್|bill)\s*(?:ಅನ್ನು\s+)?(?:ಕಟ್ಟಿದ್ದೇನೆ|ಕಟ್ಟಿದ್ದೀನಿ|ಕಟ್ಟಿದೆ|ಪಾವತಿಸಿದ್ದೇನೆ|ಕಟ್ಟಿದ್ದೀವಿ)"
    r"|bill\s+kattidd?(?:ini|ene|ivi)", re.I)


def _paid_by_citizen(low: str) -> bool:
    return _PAID_YES.search(low) is not None


def regex_extract(text: str) -> dict:
    t = normalize_digits(text)
    out: dict = {}
    m = re.search(r"(?:account|acct|rr|a/c|khata|ಖಾತೆ|ಅಕೌಂಟ್|ಅಕೌಂಟ|ಆರ್‌ಆರ್|खाता|अकाउंट|एकाउंट)[^\d]{0,20}(\d[\d\s-]{4,14}\d)", t, re.I)
    if m:
        out["account_id"] = re.sub(r"[\s-]", "", m.group(1))
    else:
        m = re.search(r"\b(\d{10})\b", t)
        if m:
            out["account_id"] = m.group(1)
    amounts = [a.replace(",", "") for a in re.findall(
        r"(?:₹|rs\.?|rupees?|ರೂ|रुपये|रुपए)\s*(\d[\d,]*)|(\d[\d,]*)\s*(?:₹|rs\.?|rupees?|ರೂಪಾಯಿ|रुपये|रुपए|रुपया)",
        t, re.I) for a in a if a]
    if amounts:
        out["disputed_amount"] = amounts[0]
        if len(amounts) > 1:
            out["previous_avg_amount"] = amounts[1]
    low = t.lower()
    if re.search(r"without (?:any )?(?:written )?notice|no notice|bina notice|notice (?:nahi|nahin|nahi diya)|"
                 r"बिना नोटिस|नोटिस नहीं|ನೋಟಿಸ್ ಇಲ್ಲದೆ|ನೋಟಿಸ್ ಕೊಡದೆ|ನೋಟಿಸ್ ಬಂದಿಲ್ಲ|ನೋಟಿಸ್ ಕೊಟ್ಟಿಲ್ಲ", low):
        out["notice_received"] = "no"
    elif re.search(r"(?:got|received|gave|given) (?:a |the )?(?:written )?notice|notice (?:mila|diya tha|aaya)|"
                   r"नोटिस मिला|नोटिस दिया|ನೋಟಿಸ್ ಬಂದಿತ್ತು|ನೋಟಿಸ್ ಕೊಟ್ಟಿದ್ದರು", low):
        out["notice_received"] = "yes"
    if _paid_by_citizen(low):
        out["bill_paid"] = "yes"
    if re.search(r"village|rural|gaon|gaanv|गांव|गाँव|ग्रामीण|ಹಳ್ಳಿ|ಗ್ರಾಮ", low):
        out["area_type"] = "rural"
    elif re.search(r"bengaluru|bangalore|metro|ಬೆಂಗಳೂರು|बेंगलुरु", low):
        out["area_type"] = "metro"
    elif re.search(r"\btown\b|municipal|nagar|ನಗರ|पट्टण|शहर", low):
        out["area_type"] = "municipal"
    m = re.search(r"application[^\d]{0,25}(\d[\d/-]{3,20}\d)|ಅರ್ಜಿ[^\d]{0,20}(\d[\d/-]{3,20}\d)|आवेदन[^\d]{0,20}(\d[\d/-]{3,20}\d)", low)
    if m:
        out["application_number"] = re.sub(r"[\s]", "", next(g for g in m.groups() if g))
    mp = re.search(r"(running fast|very fast|fast|stopped|not working|burnt|burned|jumping|sparking|faulty|defective|"
                   r"तेज़|तेज|बंद|जल गया|खराब|ವೇಗ|ನಿಂತಿದೆ|ಸುಟ್ಟು|ಕೆಟ್ಟಿದೆ|ಸರಿಯಿಲ್ಲ)", low)
    if mp and re.search(r"meter|मीटर|ಮೀಟರ್", low):
        out["meter_problem"] = mp.group(1)
    rel = None
    mm = re.search(r"(\d{1,3})\s*(?:days?|din|दिन|ದಿನ)", low)
    if mm and re.search(r"since|ago|from|se\b|से|ದಿನದಿಂದ|ದಿನಗಳಿಂದ|ದಿನ ಆಯ್ತು|ಹಿಂದೆ|पहले|back", low):
        rel = date.today() - timedelta(days=int(mm.group(1)))
    elif re.search(r"yesterday|kal se|ನಿನ್ನೆ|कल से", low):
        rel = date.today() - timedelta(days=1)
    elif re.search(r"since (?:this )?morning|today|aaj|आज|ಇಂದು|ಇವತ್ತು", low):
        rel = date.today()
    if rel:
        out["_relative_date"] = rel.isoformat()
    dates = re.findall(r"\b(\d{1,2}[-/.]\d{1,2}[-/.]\d{4}|\d{4}-\d{2}-\d{2})\b", t)
    parsed = [parse_date(d) for d in dates]
    parsed = [p.isoformat() for p in parsed if p]
    if parsed:
        out["bill_date"] = parsed[0]
        if len(parsed) > 1:
            out["due_date"] = parsed[1]
    return out


def extract(text: str, language: str) -> tuple[dict, str]:
    base = regex_extract(text)
    llm = get_llm()
    if llm.available:
        try:
            res = llm.json(SYSTEM, {"language": language, "utterance": text}, schema=FIELD_SCHEMA, max_tokens=800)
            res.pop("_latency_ms", None)
            merged = {k: v for k, v in res.items() if v not in (None, "")}
            # Guard: LLM numbers must literally occur in the utterance (no invented digits).
            norm_t = normalize_digits(text).replace(",", "")
            for k in ("account_id", "disputed_amount", "previous_avg_amount", "application_number"):
                if k in merged and re.sub(r"\D", "", str(merged[k])) not in re.sub(r"[\s-]", "", norm_t):
                    merged.pop(k)
            for k, v in base.items():
                merged.setdefault(k, v)
            return merged, "llm+regex"
        except Exception:
            pass
    return base, "regex"
