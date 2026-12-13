"""Which procedure card fits what the citizen said.

decide() is the entry point (v21.2):
  * with an LLM, the LLM's complaint_type (with its confidence and the citizen's own words that justify it) leads;
    the keyword reading is a cross-check. If they disagree, or the LLM is unsure, Steno asks one short question
    ("was your connection cut, or was the bill wrong?") instead of guessing;
  * without an LLM, keywords and concept pairs decide (classify()), and a sentence that names no problem gets the
    question too.
The transcript is cleaned first (asr_fix: "फस" -> "फ्यूज़").
"""
from __future__ import annotations

import re

from . import asr_fix

DEFAULT = "elec_billing_bescom_ka"

KEYWORDS = {
    "elec_disconnection_bescom_ka": [
        "without notice", "no notice", "without any notice", "without warning", "disconnected", "disconnect",
        "cut my connection", "cut the connection", "cut my line", "line cut", "connection cut",
        "bina notice", "notice ke bina", "बिना नोटिस", "कनेक्शन काट", "कनेक्शन कट", "connection kaat", "connection kat",
        "ನೋಟಿಸ್ ಇಲ್ಲದೆ", "ನೋಟಿಸ್ ಕೊಡದೆ", "ಸಂಪರ್ಕ ಕಡಿತ", "ಕನೆಕ್ಷನ್ ಕಟ್", "connection cut madidare", "fuse tegedu",
        # the lineman pulling the fuse is a disconnection, in every language
        "fuse nikal", "fuse nikaal", "fuse remove", "removed the fuse", "removed my fuse", "pulled the fuse",
        "took the fuse", "took out the fuse", "fuse taken", "fuse removed", "fuse pulled",
        "फ्यूज़ निकाल", "फ्यूज निकाल", "फ्यूज़ ले गया", "फ्यूज ले गया", "fuse निकाल", "fuse ले गया", "fuse काट",
        "ಫ್ಯೂಸ್ ತೆಗೆದ", "ಫ್ಯೂಸ್ ತೆಗೆದು", "ಫ್ಯೂಸ್ ಕಿತ್ತ", "fuse ತೆಗೆದ", "fuse kittu", "fuse tegedru",
        "बिजली काट", "लाइन काट", "line काट", "ಲೈನ್ ಕಟ್", "ಕರೆಂಟ್ ಕಟ್ ಮಾಡಿ"],
    "elec_no_supply_bescom_ka": [
        "no power", "no electricity", "no current", "no supply", "power cut", "power outage", "outage",
        "power is off", "power has been off", "electricity is off", "no light", "light gone", "light illa",
        "current illa", "karent illa", "बिजली नहीं", "बिजली नहीं है", "बिजली गुल", "लाइट नहीं", "bijli nahi", "light nahi",
        "ಕರೆಂಟ್ ಇಲ್ಲ", "ವಿದ್ಯುತ್ ಇಲ್ಲ", "ಲೈಟ್ ಇಲ್ಲ", "ಕರೆಂಟ್ ಹೋಗಿದೆ", "transformer"],
    "elec_meter_fault_bescom_ka": [
        "meter is fast", "meter running fast", "fast meter", "faulty meter", "meter faulty", "meter is faulty",
        "meter not working", "meter stopped", "meter burnt", "meter burned", "meter jumping", "meter is wrong",
        "defective meter", "meter defective", "meter kharab", "मीटर खराब", "मीटर तेज़", "मीटर तेज", "मीटर जल",
        "मीटर बंद", "ಮೀಟರ್ ಸರಿಯಿಲ್ಲ", "ಮೀಟರ್ ಕೆಟ್ಟಿದೆ", "ಮೀಟರ್ ಸುಟ್ಟ", "ಮೀಟರ್ ವೇಗ", "meter sariyilla", "meter kettide"],
    "elec_new_connection_bescom_ka": [
        "new connection", "applied for connection", "applied for a connection", "connection application",
        "application number", "naya connection", "नया कनेक्शन", "नए कनेक्शन", "ಹೊಸ ಸಂಪರ್ಕ", "ಹೊಸ ಕನೆಕ್ಷನ್",
        "hosa connection"],
    DEFAULT: ["bill", "billing", "overcharg", "excess amount", "ಬಿಲ್", "बिल", "rupees", "ರೂಪಾಯಿ", "रुपये"],
}
# "I have paid my bill" / "the neighbour did not pay" is the reason for a disputed disconnection,
# not a billing complaint: these phrases are taken out before the bill words are counted.
PAID = [
    r"(?:paid|cleared|settled)\s+(?:my|the|all)?\s*(?:electricity\s+)?bills?", r"bills?\s+(?:is|was|are)?\s*(?:already\s+)?paid",
    r"(?:did ?n[o']?t|not|never|has ?n[o']?t|have ?n[o']?t)\s+(?:paid|pay)\s+(?:the|their|his|her)?\s*bills?",
    r"bill\s*(?:bhi\s+)?(?:bhar|bhara|bhar diya|jama|pay kar|bhugtan)\w*", r"bill\s+nahi\s+bhar\w*",
    r"(?:बिल|bill)\s*(?:भी\s+)?(?:भर|भरा|भरी|भर दिया|जमा|चुका|पे कर|का भुगतान)\S*",
    r"(?:बिल|bill)\s+(?:नहीं|नही)\s+(?:भर|भरा|भरी|चुका|जमा)\S*",
    r"(?:ಬಿಲ್|bill)\s*(?:ಅನ್ನು\s+)?(?:ಕಟ್ಟಿ|ಪಾವತಿ|ಕಟ್ಟಿದ|ಕಟ್ಟಿಲ್ಲ|ಕಟ್ಟಿದ್ದೇನೆ|ಕಟ್ಟಿದ್ದೀನಿ)\S*", r"bill\s+katt\w*",
]
_PAID_RE = re.compile("|".join(PAID), re.IGNORECASE)

# a disconnection complaint usually also says "power cut"/"no power": the more specific type wins
PRIORITY = ["elec_new_connection_bescom_ka", "elec_disconnection_bescom_ka", "elec_meter_fault_bescom_ka",
            "elec_no_supply_bescom_ka", DEFAULT]
LLM_TYPES = {"billing": DEFAULT, "no_supply": "elec_no_supply_bescom_ka",
             "disconnection": "elec_disconnection_bescom_ka", "meter_fault": "elec_meter_fault_bescom_ka",
             "new_connection": "elec_new_connection_bescom_ka"}


def _hit(low: str, v: str) -> bool:
    if re.fullmatch(r"[a-z ]+", v):
        return re.search(rf"(?<![a-z]){re.escape(v)}", low) is not None
    return v in low


# Concept pairs: a subject word and a state word in the same complaint. These generalise past fixed phrases
# ("light chali gayi", "current hogide", "meter odtide") without listing every sentence.
_P = lambda *alts: re.compile("|".join(alts), re.I)  # noqa: E731
POWER = _P(r"\b(?:light|lite|current|karent|bijli|batti|power|electricity|supply)\b", "बिजली", "बत्ती", "लाइट", "करंट",
           "ಕರೆಂಟ್", "ಪವರ್", "ವಿದ್ಯುತ್", "ಲೈಟ್")
GONE = _P(r"\b(?:nahi|nahin|illa|gone|gayi|gaya|chali|gul|hogide|hogi|banilla|bandilla|off|outage|ja rahi|"
          r"jaa rahi|keeps going|goes off|low voltage|voltage|andhera|dark|cut since)\b",
          "नहीं", "गुल", "चली गई", "चला गया", "जा रही", "अंधेरा", "वोल्टेज", "ಇಲ್ಲ", "ಹೋಗಿ", "ಬಂದಿಲ್ಲ", "ಕತ್ತಲು", "ವೋಲ್ಟೇಜ್",
          r"no (?:power|electricity|light|current|supply)")
TOOK = _P(r"\b(?:le gay\w*|le liya|le gaye|nikal\w*|took|taken|removed|pulled|tegedu\w*|tegedr\w*|kittu\w*|cut\w*|"
          r"kaat\w*|kat diya)\b", "ले गए", "ले गया", "ले लिया", "निकाल", "काट", "ತೆಗೆ", "ಕಿತ್ತ", "ಕಟ್ ಮಾಡ")
FUSE = _P(r"\bfuse\b", "फ्यूज़", "फ्यूज", "ಫ್ಯೂಸ್")
CUT_OBJ = _P(r"\b(?:connection|line|wire|house|ghar|supply)\b", "कनेक्शन", "लाइन", "घर", "ಕನೆಕ್ಷನ್", "ಮನೆ", "ಸಂಪರ್ಕ",
             "ಲೈನ್", "ಕರೆಂಟ್ ಕಟ್")
METER = _P(r"\bmeter\b", "मीटर", "ಮೀಟರ್")
METER_BAD = _P(r"\b(?:fast|tez|running|runs|odt\w*|burnt|burned|burning|jal\w*|band|stopped|stuck|blank|display|"
               r"kharab|faulty|defective|broken|damaged|dead|jump\w*|spark\w*|not working|kettide|sariyilla|smell|ulta)\b",
               "तेज़", "तेज", "जल", "बंद", "खराब", "डिस्प्ले", "चिंगारी", "उल्टा", "ಓಡ", "ಸುಟ್ಟ", "ಡಿಸ್ಪ್ಲೇ", "ಕೆಲಸ ಮಾಡ್ತಿಲ್ಲ",
               "ಕೆಟ್ಟ", "ಜೋರ")
TAMPER = _P(r"\btamper\w*", "छेड़छाड़", "ಟ್ಯಾಂಪರ್")
NEW = _P(r"\b(?:new|naya|naye|nae|hosa)\b", "नए", "नया", "नई", "ಹೊಸ")
APPLY = _P(r"\b(?:appl\w*|arji|form|pending|application)\b", "आवेदन", "फॉर्म", "ಅರ್ಜಿ")
CONN_OBJ = _P(r"\b(?:connection|meter|house|ghar|mane)\b", "कनेक्शन", "मीटर", "घर", "ಕನೆಕ್ಷನ್", "ಸಂಪರ್ಕ", "ಮೀಟರ್", "ಮನೆ")


def concepts(low: str) -> dict[str, int]:
    """Concept-pair hits per card (0/1 each)."""
    return {
        "elec_no_supply_bescom_ka": int(bool(POWER.search(low) and GONE.search(low))),
        "elec_disconnection_bescom_ka": int(bool((FUSE.search(low) and TOOK.search(low))
                                                 or (TOOK.search(low) and CUT_OBJ.search(low) and not GONE.search(low)))),
        "elec_meter_fault_bescom_ka": int(bool(METER.search(low) and METER_BAD.search(low) and not TAMPER.search(low))),
        "elec_new_connection_bescom_ka": int(bool((NEW.search(low) and CONN_OBJ.search(low) and APPLY.search(low))
                                                  or re.search(r"applied for (?:a |an )?(?:\w+ )?connection", low))),
    }


def classify(text: str, llm_type: str | None = None) -> str | None:
    """Keyword + concept reading. Returns a card id, or None when nothing points to a type."""
    text, _ = asr_fix.clean(text or "")
    low = text.lower()
    paid = len(_PAID_RE.findall(low))
    low_bill = _PAID_RE.sub(" ", low) if paid else low
    hits = {cid: sum(_hit(low_bill if cid == DEFAULT else low, v) for v in vs) for cid, vs in KEYWORDS.items()}
    for cid, n in concepts(low_bill).items():
        hits[cid] += n
    for cid in PRIORITY:
        if hits[cid] and cid != DEFAULT:
            # a bill complaint that merely mentions the meter or a cut stays billing when amounts dominate
            if hits[DEFAULT] > hits[cid] + 1:
                return DEFAULT
            return cid
    if hits[DEFAULT]:
        return DEFAULT
    return LLM_TYPES.get(llm_type or "")


TYPES = {v: k for k, v in LLM_TYPES.items()}
# an amount with a currency word is a bill complaint even without the word "bill" ("8000 rupees came this month")
BILL_FACTS = re.compile(r"\d{3,}\s*(rs|rupees|रुपये|ರೂ)|₹\s*\d|rs\.?\s*\d", re.I)
CONFIDENT = 0.7


def _evidence_in(text: str, evidence: str | None) -> bool:
    """The LLM must point at the citizen's own words; a justification that is not in the text counts for nothing."""
    if not evidence:
        return False
    norm = lambda s: re.sub(r"[\s.,!?।]+", " ", s.lower()).strip()  # noqa: E731
    return norm(evidence) in norm(text) or all(w in norm(text) for w in norm(evidence).split() if len(w) > 2)


def decide(text: str, found: dict | None = None) -> dict:
    """{"card": id | None, "source": ..., "confidence": float, "clarify": [id, id] | None, "fixes": [...]}.
    card None with clarify None means: nothing says which problem; ask with the full list."""
    found = found or {}
    clean_text, fixes = asr_fix.clean(text or "")
    kw = classify(clean_text) or (DEFAULT if BILL_FACTS.search(clean_text) else None)
    llm = LLM_TYPES.get(found.get("complaint_type") or "")
    out = {"card": kw, "source": "keywords" if kw else "none", "confidence": 0.0, "clarify": None,
           "keywords": kw, "llm": llm, "fixes": fixes}
    if not llm:
        if kw:
            out["confidence"] = 0.6
        return out
    try:
        conf = float(found.get("complaint_type_confidence") or 0.0)
    except (TypeError, ValueError):
        conf = 0.0
    if not _evidence_in(clean_text, found.get("complaint_type_evidence")) and not _evidence_in(
            text or "", found.get("complaint_type_evidence")):
        conf = min(conf, 0.5)
    out.update(confidence=round(conf, 2), evidence=found.get("complaint_type_evidence"))
    if kw == llm:
        out.update(card=llm, source="llm+keywords", confidence=max(conf, 0.8))
    elif kw is None:
        if conf >= CONFIDENT:
            out.update(card=llm, source="llm")
        else:
            out.update(card=None, source="unsure", clarify=None)  # ask with the full list
    else:
        # the two readings disagree: one short question settles it, the LLM's reading first
        out.update(card=None, source="disagree", clarify=[llm, kw])
    return out
