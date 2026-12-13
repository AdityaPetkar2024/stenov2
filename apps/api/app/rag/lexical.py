"""Shared lexical scoring for the offline path: IDF-weighted term coverage, section-title boost, and a
quantity-intent signal. Used by the local reranker and the extractive quote picker. Not used when a
cross-encoder (Cohere / Jina) is configured, except for picking which clause to quote."""
from __future__ import annotations

import math
import re
from functools import lru_cache

from .embeddings import keywords

NUM_WORD = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|thirty|sixty|ninety|forty five|twenty four|thirty-five)"
QUANTITY_RE = re.compile(rf"\b{NUM_WORD}\b[\s\-()0-9]*(?:clear |working )?(?:days?|months?|hours?|years?|kilograms?|"
                         r"percent|per cent|billing cycles?|weeks?)|\bhalf of\b|\bone-third\b|\btwice\b", re.I)
QUANT_INTENT = re.compile(r"how (?:many|long|much|soon|quickly)|within|by when|what time|kitn|ಎಷ್ಟು|कितन|कब तक|deadline|period days time limit",
                          re.I)

# light normalisation so that "over charged" ~ "overcharged", "repaid" ~ "refund" and so on
CANON = {"overcharg": "overcharg", "charged": "charg", "repaid": "refund", "repay": "refund", "refunded": "refund",
         "reconnected": "reconnect", "reconnection": "reconnect", "restored": "restor", "restoration": "restor",
         "disconnected": "disconnect", "disconnection": "disconnect", "unauthorized": "unauthoris",
         "unauthorised": "unauthoris", "photo": "pictur", "picture": "pictur", "orally": "oral", "rebate": "rebat",
         "grievances": "grievanc", "grievance": "grievanc", "complaints": "complaint", "complain": "complaint",
         "meters": "meter", "bills": "bill", "billing": "bill", "tested": "test", "testing": "test"}


def stem(w: str) -> str:
    if w in CANON:
        return CANON[w]
    w = w.replace("over charg", "overcharg")
    for suf in ("ations", "ation", "ables", "able", "ments", "ment", "ings", "ing", "ies", "ied", "ed", "es", "s", "e"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


NUMW = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
        "nine": "9", "ten": "10", "fifteen": "15", "thirty": "30", "sixty": "60", "ninety": "90"}

# words that only say "the citizen wants a time limit"; they steer the quantity bonus, not term matching
INTENT = {"period", "day", "days", "time", "limit", "within", "how", "long", "soon", "quickly", "hour", "hours", "much"}
# department markers: the department filter already did their job, so they count for little in ranking
MARKERS = {"electricity", "foodgrain", "entitlement", "priority", "household", "bill", "supply", "power", "current"}
# question filler that the shared stop list keeps (it is also used for statute text)
QFILL = set("after before must they them their there should would could get got any all also about your you we our "
            "his her ok what when where who whom why which very more then so just still now need want tell please "
            "kya hai hain kaise kitna kitne".split())


def terms(text: str) -> list[str]:
    text = re.sub(r"over\s+charg", "overcharg", text.lower())
    out = []
    for w in keywords(text):
        if w in NUMW:
            out.append("num" + NUMW[w])
        elif w.isdigit():
            out.append("num" + str(int(w)))
        else:
            out.append(stem(w))
    out += ["num" + str(int(d)) for d in re.findall(r"\b\d\b", text)]  # single digits ("4 days") that keywords() drops
    return out


def query_weights(question: str, canonical: str, glossary_terms: list[str]) -> dict[str, float]:
    """Citizen's own words (and an LLM rewrite) weigh 1.0, glossary expansions 0.7, department markers 0.25,
    pure intent words 0."""
    w: dict[str, float] = {}
    gl = set(terms(" ".join(glossary_terms)))
    # In "I was assessed for X. How many days do I have to appeal?" the last sentence is the question and the
    # first is context: context words count 0.6.
    sents = [x for x in re.split(r"(?<=[.!?।])\s+", (question or "").strip()) if x]
    context = set(terms(" ".join(sents[:-1]))) if len(sents) > 1 else set()
    focus = set(terms(sents[-1])) if sents else set()
    own = set(terms(question))
    # glossary words are translations or close statutory synonyms of what the citizen said
    exp_w = 0.7
    for t in terms(canonical):
        w[t] = exp_w if t in gl else 1.0
    for t in gl:
        w.setdefault(t, exp_w)
    for t in own:
        w[t] = 0.6 if (t in context and t not in focus) else 1.0
    intent, markers = {stem(x) for x in INTENT}, {stem(x) for x in MARKERS}
    for t in list(w):
        if t in QFILL or t in {stem(x) for x in QFILL}:
            w[t] = 0.0
            continue
        if t in markers:
            w[t] = 0.25
        if t in intent:
            w[t] = 0.0
    return {t: v for t, v in w.items() if v > 0}


@lru_cache(maxsize=1)
def _idf_table(sig: int, docs: tuple[str, ...]) -> dict[str, float]:
    n = len(docs)
    df: dict[str, int] = {}
    for d in docs:
        for t in set(terms(d)):
            df[t] = df.get(t, 0) + 1
    return {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}


def idf_for(docs: list[str]) -> dict[str, float]:
    tup = tuple(docs)
    return _idf_table(hash(tup), tup)


def coverage(q, doc_terms: set[str], idf: dict[str, float]) -> float:
    """q: a set of terms or a {term: weight} dict."""
    qw = q if isinstance(q, dict) else {t: 1.0 for t in q}
    known = [t for t in qw if t in idf]
    tot = sum(idf[t] * qw[t] for t in known)
    if not tot:
        return 0.0
    return sum(idf[t] * qw[t] for t in known if t in doc_terms) / tot


def wants_quantity(question: str) -> bool:
    return bool(QUANT_INTENT.search(question or ""))


def has_quantity(text: str) -> bool:
    return bool(QUANTITY_RE.search(text or ""))
