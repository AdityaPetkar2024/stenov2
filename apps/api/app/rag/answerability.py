"""Question type and required-fact gate (Blueprint P0).

Retrieval can find the right *topic* and still not hold the *fact* asked for: "How much security deposit do I need?"
retrieves the new-connection rules, which never state an amount. Reading those out would sound like an answer.
So each question gets a type, the type names the fact a correct answer must contain, and the verified quotes must
contain that fact; otherwise the pipeline abstains with `insufficient_evidence`.

Deterministic on purpose: it runs the same with or without an LLM, and the extractive fallback can never claim more
than its quotes show.
"""
from __future__ import annotations

import re

VERSION = "qtype/v1"

# what the question asks for --------------------------------------------------------------------------------------
OWN_ACCOUNT = re.compile(
    r"\b(?:how much|what) (?:is|was) my (?:bill|balance|due amount|dues|arrears?|outstanding)\b|"
    r"\bhow much do i (?:owe|have to pay this month)\b|\bwhat is my (?:consumer|account|rr|ration card) (?:no|number)\b|"
    r"\bmera bill kitna\b|\bmere bill (?:me|mein) kitna\b|मेरा बिल कितना|मेरा खाता संख्या|ನನ್ನ ಬಿಲ್ ಎಷ್ಟು", re.I)
OFFICE_HOLDER = re.compile(
    r"\bwho is (?:the )?(?:current|present|new|now)\b|\bname of (?:the )?(?:current |present )?(?:chairman|chairperson|"
    r"ombudsman|minister|commissioner|md|managing director|officer|aee|ee)\b|"
    r"(?:अभी|वर्तमान).{0,20}कौन है|ಈಗಿನ.{0,20}ಯಾರು", re.I)
DURATION = re.compile(
    r"\bhow (?:long|soon|quickly|fast)\b|\bhow many (?:days|months|hours|weeks|years)\b|\bwithin how\b|\bby when\b|"
    r"\btime limit\b|\bdeadline\b|\bkitne din\b|\bkab tak\b|कितने दिन|कब तक|कितने समय|ಎಷ್ಟು ದಿನ|ಎಷ್ಟು ಹೊತ್ತ|ಎಷ್ಟು ಸಮಯ|"
    r"\byes?htu dina\b", re.I)
MONEY = re.compile(
    r"\bhow much (?:money|deposit|security deposit|fee|fees|charge|charges|fine|penalty|compensation|interest|tariff|"
    r"do i (?:have to )?(?:pay|deposit))\b|\bwhat is the (?:fee|charge|fine|penalty|tariff|rate)\b|"
    r"\bhow much .{0,30}\b(?:deposit|fee|charge|fine|penalty|compensation)\b|कितना (?:पैसा|जुर्माना|शुल्क)|"
    r"ಎಷ್ಟು (?:ಹಣ|ದಂಡ|ಶುಲ್ಕ)", re.I)

# what a quote must contain ---------------------------------------------------------------------------------------
NUM = (r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|"
       r"forty[- ]five|sixty|ninety|hundred)")
PERIOD_RE = re.compile(
    rf"\b{NUM}\b[\s\-()0-9]*(?:clear |working |calendar )?(?:days?|months?|hours?|years?|weeks?|billing cycles?)\b|"
    r"\bforthwith\b|\bimmediately\b|\bwithout delay\b|\bsame day\b|\bnext (?:working )?day\b", re.I)
MONEY_RE = re.compile(
    rf"(?:rs\.?|₹|inr|rupees?)\s*\d|\b\d[\d,]*(?:\.\d+)?\s*(?:rupees?|/-)|\b{NUM}\b\s*(?:per ?cent|percent|%)|"
    r"\bhalf of\b|\bone-third\b|\btwice the\b|\bequal to\b.{0,40}\b(?:amount|charges?|tariff)\b|\bfree of (?:cost|charge)\b|"
    r"\bno (?:fee|charge)s?\b|\bas (?:approved|specified|determined) by the commission\b", re.I)

REQUIRES = {"duration": PERIOD_RE, "amount": MONEY_RE}


def question_type(question: str, canonical: str = "") -> dict:
    q = f"{question} || {canonical}"
    if OWN_ACCOUNT.search(question):
        return {"type": "own_account", "requires": "user_account"}
    if OFFICE_HOLDER.search(q):
        return {"type": "named_office_holder", "requires": "person_name"}
    if MONEY.search(q):
        return {"type": "amount", "requires": "amount"}
    if DURATION.search(q):
        return {"type": "duration", "requires": "duration"}
    return {"type": "general", "requires": None}


def check(qtype: dict, claims: list[dict]) -> dict:
    """claims: verified claims (their verbatim_quote is in the source). Answerable when at least one quote states the
    required kind of fact. Also flags two documents stating different periods (recorded, not used to refuse: a later
    regulation often changes an older one, and both are quoted with their dates)."""
    need = qtype.get("requires")
    rx = REQUIRES.get(need)
    if rx is None:
        return {"answerable": True, "required_fact": None}
    hits = [c for c in claims if rx.search(c.get("verbatim_quote", ""))]
    out: dict = {"answerable": bool(hits), "required_fact": need,
                 "supporting_claims": [c["chunk_id"] for c in hits]}
    if need == "duration" and len({c["chunk_id"].rsplit("_", 2)[0] for c in hits}) > 1:
        periods = {c["chunk_id"]: sorted({m.group(0).lower() for m in PERIOD_RE.finditer(c["verbatim_quote"])})
                   for c in hits}
        if len({tuple(v) for v in periods.values()}) > 1:
            out["conflict"] = periods
    return out
