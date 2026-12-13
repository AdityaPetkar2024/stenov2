"""1:1 number parity between confirmed fields and generated draft + no LLM-invented rules."""
from __future__ import annotations

import re

from .common import numbers_in, parse_amount, fmt_amount, normalize_digits

DATE_FIELDS = ("bill_date", "due_date", "outage_since", "disconnection_date", "complaint_date", "application_date",
               "khata_applied_date")
NUMERIC_FIELDS = ("account_id", "disputed_amount", "previous_avg_amount", "revised_amount", "application_number",
                  "ration_card_number", "family_members", "ration_received_kg", "epid",
                  *DATE_FIELDS)

# Phrases an LLM-written narrative may not introduce unless the verified card supplies them.
RULE_PATTERNS = [
    r"\bsection\s+\d+", r"\bregulation\s+\d+", r"\bwithin\s+\d+\s+days\b", r"\b\d+\s+days\b",
    r"\bombudsman\b", r"\bcgrf\b", r"\bhelpline\b", r"\billegal\b", r"\bfraud\b",
]


def _field_tokens(key: str, value: str) -> set[str]:
    if key in ("disputed_amount", "previous_avg_amount", "revised_amount"):
        a = parse_amount(value)
        return {fmt_amount(a)} if a is not None else set()
    return numbers_in(value)


def check(confirmed: dict[str, str], draft_text: str, allowed_text: str = "", narrative: str = "") -> dict:
    """
    confirmed: confirmed case fields.
    draft_text: the full generated draft (templated + narrative).
    allowed_text: text taken verbatim from the verified procedure card (its numbers/rules are allowed).
    narrative: the LLM-written portion only (checked for invented rules).
    """
    draft_nums = numbers_in(draft_text)
    allowed_nums = numbers_in(allowed_text)
    expected: dict[str, set[str]] = {}
    missing: list[dict] = []
    for k in NUMERIC_FIELDS:
        if confirmed.get(k):
            toks = _field_tokens(k, confirmed[k])
            expected[k] = toks
            # account ids must appear exactly as one contiguous token
            for t in toks:
                if t not in draft_nums:
                    missing.append({"field": k, "value": t})
    expected_all = set().union(*expected.values()) if expected else set()
    # allow date fragments (e.g. 2026, 11) by also accepting their parts
    date_parts = set()
    for k in DATE_FIELDS:
        if confirmed.get(k):
            date_parts |= set(re.findall(r"\d+", normalize_digits(confirmed[k])))
    unexpected = sorted(n for n in draft_nums - expected_all - allowed_nums - date_parts)

    invented = []
    low_narr = (narrative or "").lower()
    low_allowed = allowed_text.lower()
    for pat in RULE_PATTERNS:
        for m in re.finditer(pat, low_narr):
            if m.group(0) not in low_allowed:
                invented.append(m.group(0))

    passed = not missing and not unexpected and not invented
    return {
        "passed": passed,
        "missing_numbers": missing,
        "unexpected_numbers": unexpected,
        "invented_rules": invented,
        "parity": f"{sum(len(v) for v in expected.values()) - len(missing)}/{sum(len(v) for v in expected.values())}",
    }
