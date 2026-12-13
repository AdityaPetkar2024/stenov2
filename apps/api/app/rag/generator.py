"""Stage 5: citation-locked generation (Pydantic LegalRAGResponse)."""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field

from ..services.llm_client import get_llm
from . import lexical


class Claim(BaseModel):
    statement_en: str
    statement_user_lang: str
    chunk_id: str
    section_ref: str
    verbatim_quote: str


class LegalRAGResponse(BaseModel):
    can_answer: bool
    claims: list[Claim] = Field(default_factory=list)
    spoken_summary_user_lang: Optional[str] = None


SCHEMA = {
    "type": "object",
    "properties": {
        "can_answer": {"type": "boolean"},
        "claims": {"type": "array", "items": {
            "type": "object",
            "properties": {k: {"type": "string"} for k in
                           ("statement_en", "statement_user_lang", "chunk_id", "section_ref", "verbatim_quote")},
            "required": ["statement_en", "statement_user_lang", "chunk_id", "section_ref", "verbatim_quote"],
            "additionalProperties": False}},
        "spoken_summary_user_lang": {"type": "string"},
    },
    "required": ["can_answer", "claims", "spoken_summary_user_lang"],
    "additionalProperties": False,
}

LANG_NAME = {"kn": "Kannada", "hi": "Hindi", "en": "English"}

SYSTEM = (
    "You answer a citizen's question using ONLY the statutory passages provided. First decide whether the passages "
    "directly answer what was asked; if they only touch the topic, return can_answer=false and no claims. Put the "
    "claim that answers the question first, and quote the clause that states the actual rule (the notice period, "
    "time limit, amount or duty), not the clause that only names the topic. Each claim must cite one passage by "
    "chunk_id and include verbatim_quote copied character-for-character from that passage (one clause, 15-300 "
    "characters). Every number or duration you state must appear inside your verbatim_quote. Where a Karnataka "
    "regulation and a central rule both apply, cite both and do not merge their numbers. Do not add advice, "
    "offices, helplines or deadlines not in the passages. Do not call anyone's action illegal. Use at most 3 claims. "
    "Some passages are entries from an official office list (BESCOM O&M units, food and civil supplies offices): "
    "for a question about which office serves an area, answer only if the area is named in a passage, and quote the "
    "office and sub-division from it; never guess an office for an area that is not listed. "
    "Passages with role rest_of_same_section are other clauses of a section already retrieved: if one of them adds an "
    "exception, proviso or condition (unless, provided that, except) to the rule you state, add it as a claim too. "
    "statement_user_lang and spoken_summary_user_lang (max 35 words) must be in {lang}, simple spoken style."
)


def _clauses(text: str) -> list[str]:
    """Quotable spans: whole sentences, and for long sentences their clauses (split at ; : , and provisos).
    Every span is an exact substring of the passage, so the verifier can check it."""
    spans = []
    for sent in re.split(r"(?<=[.;:])\s+(?=[A-Z(\-a-z])|\n+", text):
        sent = sent.strip()
        if 15 <= len(sent) <= 420:
            spans.append(sent)
        if len(sent) > 160:
            parts = [p.strip() for p in re.split(r"(?<=[,;:])\s+|\s+(?=\([a-z]\)\s)|\s+(?=[a-z]\)\s)", sent)]
            # sliding windows of 1-3 consecutive clauses, re-joined exactly as they appear in the text
            for n in (1, 2, 3):
                for k in range(len(parts) - n + 1):
                    a = text.find(parts[k])
                    last = parts[k + n - 1]
                    b = text.find(last, a)
                    if a < 0 or b < 0:
                        continue
                    span = text[a:b + len(last)].strip(" ,;")
                    if 25 <= len(span) <= 420:
                        spans.append(span)
        if not spans and 15 <= len(sent) <= 600:
            spans.append(sent)
    return list(dict.fromkeys(spans))


def _best_span(c: dict, q: dict, idf: dict, quant: bool) -> tuple[str | None, float]:
    """The section title already tells the citizen the topic (e.g. "Disconnection of supply"), so words that are in
    the title count less: the quote should carry the rule itself (the notice period, the time limit)."""
    from .retriever import _index, _title
    hdr = _index()["by_id"].get(c["chunk_id"], {}).get("contextual_header", "")
    in_title = set(lexical.terms(_title(hdr)))
    qw = {t: (w * 0.35 if t in in_title else w) for t, w in q.items()}
    scored = []
    for s in _clauses(c["content"]):
        st = set(lexical.terms(s))
        sc = sum(idf.get(t, 0.5) * w for t, w in qw.items() if t in st)
        if lexical.has_quantity(s):
            sc *= 1.6 if quant else 1.25
        sc -= 0.004 * max(0, len(s) - 120)  # prefer the tight clause over the whole paragraph
        if sc > 0:
            scored.append((sc, s))
    if not scored:
        return [], 0.0
    scored.sort(key=lambda x: -x[0])
    best_s, best = scored[0]
    spans = [best]
    # Rules usually hinge on a number (notice period, time limit). If the best clause has none but a relevant
    # clause of the same passage does, quote that one too.
    if not lexical.has_quantity(best):
        for sc, s in scored[1:]:
            if lexical.has_quantity(s) and sc >= 0.3 * best_s and s not in best and best not in s:
                spans.append(s)
                break
    text = c["content"]
    spans.sort(key=lambda s: text.find(s))
    return spans, best_s


OFFICE_PREFIX = ("bescom_blr_", "pds_blr_", "gba_aro_", "gba_corp_", "gba_ekhata_helpline")


def _extractive(question: str, query: str, lexical_terms: list[str], top: list[dict], lang: str) -> dict:
    """Deterministic fallback when no LLM: quote the clause that best answers the question, from the top passage,
    and from the runner-up only when it is nearly as relevant (one strong citation beats two weak ones)."""
    from .retriever import _index
    idf = lexical.idf_for([f"{c['contextual_header']} {c['content']}" for c in _index()["chunks"]
                           if not c["id"].startswith(OFFICE_PREFIX)])
    q = lexical.query_weights(question, query, lexical_terms)
    quant = lexical.wants_quantity(f"{question} {' '.join(lexical_terms)}")
    claims, first = [], None
    office = bool(top) and top[0]["chunk_id"].startswith(OFFICE_PREFIX)
    for rank, c in enumerate(top[:2]):
        if rank == 1 and c["chunk_id"].startswith("pds_blr_"):
            break  # one food office is the answer; a second, other zone only confuses
        if c["chunk_id"].startswith(OFFICE_PREFIX):
            # an office-list entry is one fact (office + the areas it serves): quote it whole
            spans, sc = [c["content"].strip()], float(c.get("rerank_score", 1) or 1)
        else:
            spans, sc = _best_span(c, q, idf, quant)
        if not spans:
            continue
        if rank == 1 and (first is None or sc < 0.75 * first or
                          c.get("rerank_score", 0) < 0.85 * top[0].get("rerank_score", 0)):
            break
        first = first or sc
        intro = {"en": f"{c['section_ref']} of the {c['doc_title']} says",
                 "kn": f"{c['doc_title']} ನ {c['section_ref']} ಹೀಗೆ ಹೇಳುತ್ತದೆ",
                 "hi": f"{c['doc_title']} की {c['section_ref']} कहती है"}
        for best in spans:
            claims.append({"statement_en": f"{intro['en']}: \"{best}\"",
                           "statement_user_lang": f"{intro.get(lang, intro['en'])}: \"{best}\"",
                           "chunk_id": c["chunk_id"], "section_ref": c["section_ref"], "verbatim_quote": best})
    summary = {"en": "Here is what the law says. Please read the quoted section.",
               "kn": "ಕಾನೂನು ಏನು ಹೇಳುತ್ತದೆ ಎಂಬುದು ಇಲ್ಲಿದೆ. ಉಲ್ಲೇಖಿಸಿದ ವಿಭಾಗವನ್ನು ನೋಡಿ.",
               "hi": "कानून क्या कहता है, यह नीचे है. उद्धृत धारा देखें."}[lang]
    if office:
        summary = {"en": "Here is the office from the department's official list. Please check that your area is named in it.",
                   "kn": "ಇಲಾಖೆಯ ಅಧಿಕೃತ ಪಟ್ಟಿಯಲ್ಲಿರುವ ಕಚೇರಿ ಇಲ್ಲಿದೆ. ನಿಮ್ಮ ಪ್ರದೇಶ ಅದರಲ್ಲಿ ಇದೆಯೇ ಎಂದು ನೋಡಿ.",
                   "hi": "विभाग की आधिकारिक सूची से दफ़्तर यह है. देख लीजिए कि आपका इलाका इसमें लिखा है."}[lang]
    return {"can_answer": bool(claims), "claims": claims, "spoken_summary_user_lang": summary, "method": "extractive"}


def generate(question: str, canonical: str, lexical_terms: list[str], top: list[dict], lang: str,
             context: list[dict] = ()) -> dict:
    llm = get_llm()
    if llm.available:
        try:
            passages = [{"chunk_id": c["chunk_id"], "section_ref": c["section_ref"], "act": c["doc_title"],
                         "text": c["content"]} for c in top]
            # same-section clauses: provisos and exceptions the answer must not leave out
            passages += [{"chunk_id": c["chunk_id"], "section_ref": c["section_ref"], "act": c["doc_title"],
                          "text": c["content"], "role": "rest_of_same_section"} for c in context]
            r = llm.json(SYSTEM.format(lang=LANG_NAME[lang]),
                         {"question": question, "canonical_query": canonical, "passages": passages},
                         schema=SCHEMA, max_tokens=2500)
            r.pop("_latency_ms", None)
            LegalRAGResponse.model_validate(r)
            r["method"] = "llm"
            return r
        except Exception as e:  # noqa: BLE001  (recorded in the trace's fallback_reasons)
            out = _extractive(question, canonical, lexical_terms, top, lang)
            out["llm_error"] = type(e).__name__
            return out
    return _extractive(question, canonical, lexical_terms, top, lang)
