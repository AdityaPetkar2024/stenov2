"""Stage 6: deterministic post-verifier. Fail closed."""
from __future__ import annotations

import re
import unicodedata

from ..engine.common import numbers_in

VERIFIER_VERSION = "quote+numbers+span/v2"

NUM_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
             "nine": "9", "ten": "10", "fifteen": "15", "thirty": "30", "sixty": "60"}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("—", "-").replace("–", "-").replace("“", '"').replace("”", '"') \
        .replace("‘", "'").replace("’", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def _nums_with_words(text: str) -> set[str]:
    out = numbers_in(text)
    for w, d in NUM_WORDS.items():
        if re.search(rf"\b{w}\b", text.lower()):
            out.add(d)
    return out


def evidence_span(quote: str, content: str) -> dict | None:
    """Character offsets of the quote in the source text, so the UI can highlight exactly what was relied on."""
    q = (quote or "").strip()
    i = content.find(q)
    if i >= 0:
        return {"start": i, "end": i + len(q)}
    # whitespace or quote-mark differences only: map back through a normalised copy
    nq, nc = norm(q), norm(content)
    j = nc.find(nq)
    return {"start": j, "end": j + len(nq), "normalised": True} if j >= 0 else None


def verify(resp: dict, retrieved: list[dict]) -> dict:
    whitelist = {r["chunk_id"]: r for r in retrieved}
    kept, dropped = [], []
    for cl in resp.get("claims", []):
        cid = cl.get("chunk_id")
        reasons = []
        if cid not in whitelist:
            reasons.append("chunk_not_in_top5")
        else:
            src = whitelist[cid]
            q = norm(cl.get("verbatim_quote", ""))
            if len(q) < 12 or q not in norm(src["content"]):
                reasons.append("quote_not_verbatim")
            if cl.get("section_ref") and norm(cl["section_ref"]) != norm(src["section_ref"]):
                cl["section_ref"] = src["section_ref"]  # deterministic correction, never trust LLM labels
            quote_nums = _nums_with_words(cl.get("verbatim_quote", "")) | numbers_in(src["section_ref"]) | \
                numbers_in(src.get("doc_title", ""))
            stmt_nums = numbers_in(cl.get("statement_en", "")) | numbers_in(cl.get("statement_user_lang", ""))
            extra = stmt_nums - quote_nums
            if extra:
                reasons.append(f"numbers_not_in_quote:{sorted(extra)}")
        checks = {"quote_found_in_source": "quote_not_verbatim" not in reasons and cid in whitelist,
                  "numbers_match_quote": not any(r.startswith("numbers_not_in_quote") for r in reasons),
                  # wording of a paraphrase is not checked by a model here: only the quote and its numbers are
                  "paraphrase_meaning_checked": False}
        span = evidence_span(cl.get("verbatim_quote", ""), whitelist[cid]["content"]) if cid in whitelist else None
        (dropped if reasons else kept).append({**cl, "verified": not reasons, "fail_reasons": reasons,
                                               "checks": checks, "evidence_span": span,
                                               "verification_label": "quote_matches_official_text" if not reasons
                                               else "not_supported"})
    summary_ok = True
    if resp.get("spoken_summary_user_lang"):
        allowed = set().union(*[_nums_with_words(c["verbatim_quote"]) | numbers_in(c.get("section_ref", "")) |
                                numbers_in(whitelist[c["chunk_id"]].get("doc_title", "")) for c in kept]) if kept else set()
        if numbers_in(resp["spoken_summary_user_lang"]) - allowed:
            summary_ok = False
    can_answer = bool(kept) and bool(resp.get("can_answer", True))
    return {"can_answer": can_answer, "claims": kept, "dropped_claims": dropped, "summary_numbers_ok": summary_ok,
            "quote_match_rate": round(len(kept) / max(1, len(kept) + len(dropped)), 3)}
