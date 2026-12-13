"""Intent router: which part of a citizen's message is a fact for the complaint letter, and which part is a
question to answer in the chat. Questions are answered inline and never written into the letter.

Deterministic first (sentence split + question markers in kn / hi / en / Hinglish / Kanglish); when an LLM is
configured it settles unclear messages, and its output is only accepted if it quotes the message verbatim."""
from __future__ import annotations

import re
from typing import Optional

from ..services.llm_client import get_llm
from . import answers

# romanised Hindi / Kannada question words, English wh-words and modal questions
_ROMAN_Q = re.compile(
    r"\b(kitna|kitni|kitne|kab tak|kab|kaun|kaunsa|kahan|kahaan|kaise|kyun|kyon|kya main|kya mai|kya mujhe|kya hum|"
    r"kya woh|kya ve|kya bescom|eshtu|yaake|yaavaga|hege|yaaru|enu)\b|"
    r"\b(padega|padegi|milega|milegi|sakta hai|sakte hai|sakti hai|sakte hain|chahiye kya|hoga kya|hai kya|kya\s*$)|"
    r"^\s*(what|how|why|when|which|who|whom|where|can|could|should|would|is|are|am|does|do|did|will|may|must|shall)\b|"
    r"\b(can they|can bescom|is it legal|is that legal|is this legal|am i entitled|do i have to|do i need to|"
    r"what happens|how much|how many|how long|what are my rights|my rights|tell me about|explain)\b", re.I)
_SCRIPT_Q = re.compile(
    r"(^\s*क्या|क्या\s*[?।.]?\s*$|कितना|कितनी|कितने|कैसे|क्यों|कब तक|कौन|कहाँ|पड़ेगा|पड़ेगी|मिलेगा|मिलेगी|"
    r"सकते हैं क्या|सकता है क्या|ಎಷ್ಟು|ಹೇಗೆ|ಯಾಕೆ|ಏಕೆ|ಯಾವಾಗ|ಯಾರು|ಏನು ಮಾಡ|ಬಹುದೇ|ಬಹುದಾ|ಬೇಕಾ|ಬೇಕೇ|ಆಗುತ್ತಾ|ಆಗುತ್ತದೆಯೇ|"
    r"ಇದೆಯಾ|ಇದೆಯೇ|ಸಿಗುತ್ತಾ|ಸಿಗುತ್ತದೆಯೇ|ಕೊಡಬೇಕಾ)")
_RIGHTS_TOPIC = re.compile(
    r"\b(fine|penalty|jurmana|surcharge|late fee|interest|rule|rules|law|section|right|rights|adhikar|niyam|kanoon|"
    r"compensation|refund|deadline|time limit|notice period|entitled|hakku|niyama)\b|"
    r"(जुर्माना|नियम|कानून|अधिकार|मुआवजा|धारा|ದಂಡ|ನಿಯಮ|ಕಾನೂನು|ಹಕ್ಕು|ಪರಿಹಾರ|ಸೆಕ್ಷನ್)", re.I)


def is_question(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if t.endswith("?") or t.endswith("？"):
        return True
    if _ROMAN_Q.search(t) or _SCRIPT_Q.search(t):
        return True
    return False


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[?？.!।])\s+|\s+(?:aur|and|but|lekin|par|ಆದರೆ|लेकिन|और)\s+(?=(?:kya|is|can|what|how|"
                     r"क्या|ಏನು|ಹೇಗೆ|kitna|mujhe|मुझे)\b)", text.strip())
    return [p.strip() for p in parts if p and p.strip()]


def _llm_split(text: str, context: str) -> Optional[tuple[str, str]]:
    llm = get_llm()
    if not llm.available:
        return None
    try:
        res = llm.json(
            "A citizen is talking to Steno, a complaint-writing assistant for electricity (BESCOM) and ration (PDS) "
            "grievances in Karnataka. Split their message into two verbatim parts. complaint_part: facts about "
            "their own problem that belong in the complaint letter (what happened, amounts, dates, account numbers, "
            "names, places). question_part: anything they ask about rules, rights, penalties, fees, deadlines, "
            "procedure or what will happen; it is answered in the chat and must NOT go in the letter. Copy words "
            "exactly from the message; use an empty string for a part that is absent.",
            {"message": text, "steno_just_asked": context},
            schema={"type": "object", "properties": {"complaint_part": {"type": "string"},
                                                     "question_part": {"type": "string"}},
                    "required": ["complaint_part", "question_part"], "additionalProperties": False},
            max_tokens=400)
        cp, qp = (res.get("complaint_part") or "").strip(), (res.get("question_part") or "").strip()
        norm = re.sub(r"\s+", " ", text)
        # accept only verbatim pieces of the message: the LLM may not add words to a letter
        if (cp and re.sub(r"\s+", " ", cp) not in norm) or (qp and re.sub(r"\s+", " ", qp) not in norm):
            return None
        if not cp and not qp:
            return None
        return cp, qp
    except Exception:
        return None


def split(text: str, context: str = "", asked_field: Optional[str] = None) -> tuple[str, str]:
    """(complaint_part, question_part). Either may be empty."""
    t = (text or "").strip()
    if not t:
        return "", ""
    # a direct answer to the question Steno asked is never a rights question
    if asked_field and not t.endswith("?") and answers.parse_for_field(asked_field, t) is not None \
            and not (_RIGHTS_TOPIC.search(t) and is_question(t)):
        return t, ""
    sents = _sentences(t)
    qs = [s for s in sents if is_question(s)]
    cs = [s for s in sents if s not in qs]
    unclear = bool(qs) and bool(cs) or (not qs and _RIGHTS_TOPIC.search(t) is not None)
    if unclear:
        got = _llm_split(t, context)
        if got:
            return got
    return " ".join(cs), " ".join(qs)
