"""The 6-stage Legal RAG pipeline, with a full trace for the Inspector drawer."""
from __future__ import annotations

import copy
import hashlib
import re
import time
from collections import OrderedDict

from .. import config
from . import answerability, embeddings, generator, query_rewriter, rag_verifier, retriever

# Bump when the stage logic changes, so cached answers made by older logic are not served.
PIPELINE_VERSION = "v22.0"

REFUSAL = {
    "out_of_domain": {
        "en": "Sorry, I can only answer questions about electricity (BESCOM), ration (PDS), and GBA / BBMP property e-Khata rules.",
        "kn": "ಕ್ಷಮಿಸಿ, ನಾನು ವಿದ್ಯುತ್ (ಬೆಸ್ಕಾಂ), ಪಡಿತರ (ರೇಷನ್) ಮತ್ತು ಜಿಬಿಎ / ಬಿಬಿಎಂಪಿ ಇ-ಖಾತಾ ನಿಯಮಗಳ ಕುರಿತ ಪ್ರಶ್ನೆಗಳಿಗೆ ಮಾತ್ರ ಉತ್ತರಿಸಬಲ್ಲೆ.",
        "hi": "माफ़ कीजिए, मैं केवल बिजली (BESCOM), राशन (PDS) और GBA / BBMP संपत्ति ई-खाता नियमों से जुड़े सवालों का जवाब दे सकता हूँ.",
    },
    "not_in_corpus": {
        "en": "That topic is not in the verified law I have loaded yet, so I will not guess. Please call the official helpline (BESCOM 1912 · Ration 1967 · GBA e-Khata 9480683695).",
        "kn": "ಈ ವಿಷಯದ ಪರಿಶೀಲಿತ ಕಾನೂನು ನನ್ನ ಬಳಿ ಇನ್ನೂ ಇಲ್ಲ, ಆದ್ದರಿಂದ ನಾನು ಊಹಿಸುವುದಿಲ್ಲ. ಅಧಿಕೃತ ಸಹಾಯವಾಣಿಗೆ ಕರೆ ಮಾಡಿ (ಬೆಸ್ಕಾಂ 1912 · ಪಡಿತರ 1967 · ಇ-ಖಾತಾ 9480683695).",
        "hi": "इस विषय का सत्यापित कानून अभी मेरे पास नहीं है, इसलिए मैं अनुमान नहीं लगाऊँगा. आधिकारिक हेल्पलाइन पर कॉल करें (BESCOM 1912 · राशन 1967 · ई-खाता 9480683695).",
    },
    "insufficient_evidence": {
        "en": "The verified law I have does not clearly state that, so I will not guess. Please ask at the BESCOM office or call 1912.",
        "kn": "ನನ್ನ ಬಳಿ ಇರುವ ಪರಿಶೀಲಿತ ಕಾನೂನಿನಲ್ಲಿ ಇದು ಸ್ಪಷ್ಟವಾಗಿ ಹೇಳಿಲ್ಲ, ಆದ್ದರಿಂದ ನಾನು ಊಹಿಸುವುದಿಲ್ಲ. ಬೆಸ್ಕಾಂ ಕಚೇರಿಯಲ್ಲಿ ಕೇಳಿ ಅಥವಾ 1912 ಗೆ ಕರೆ ಮಾಡಿ.",
        "hi": "मेरे पास जो सत्यापित कानून है उसमें यह साफ़ नहीं लिखा, इसलिए मैं अनुमान नहीं लगाऊँगा. बेस्कॉम दफ्तर में पूछें या 1912 पर कॉल करें.",
    },
    "needs_user_context": {
        "en": "That depends on your own account, which the law cannot tell me. Please check your bill, or file a complaint here and the office will look at your account.",
        "kn": "ಇದು ನಿಮ್ಮ ಸ್ವಂತ ಖಾತೆಯನ್ನು ಅವಲಂಬಿಸಿದೆ, ಅದನ್ನು ಕಾನೂನು ಹೇಳುವುದಿಲ್ಲ. ನಿಮ್ಮ ಬಿಲ್ ನೋಡಿ, ಅಥವಾ ಇಲ್ಲಿ ದೂರು ಸಲ್ಲಿಸಿ; ಕಚೇರಿ ನಿಮ್ಮ ಖಾತೆಯನ್ನು ಪರಿಶೀಲಿಸುತ್ತದೆ.",
        "hi": "यह आपके अपने खाते पर निर्भर है, जो कानून से पता नहीं चलता. अपना बिल देखें, या यहाँ शिकायत दर्ज करें, दफ़्तर आपका खाता देखेगा.",
    },
    "conflicting_sources": {
        "en": "The sources I have say different things about this, so I will not pick one. Please ask at the BESCOM office or call 1912.",
        "kn": "ಈ ಬಗ್ಗೆ ನನ್ನ ಬಳಿಯ ಮೂಲಗಳು ಬೇರೆ ಬೇರೆ ಹೇಳುತ್ತವೆ, ಆದ್ದರಿಂದ ನಾನು ಒಂದನ್ನು ಆರಿಸುವುದಿಲ್ಲ. ಬೆಸ್ಕಾಂ ಕಚೇರಿಯಲ್ಲಿ ಕೇಳಿ ಅಥವಾ 1912 ಗೆ ಕರೆ ಮಾಡಿ.",
        "hi": "इस बारे में मेरे स्रोत अलग-अलग बातें कहते हैं, इसलिए मैं कोई एक नहीं चुनूँगा. बेस्कॉम दफ्तर में पूछें या 1912 पर कॉल करें.",
    },
    "low_confidence": {
        "en": "I could not find a clear answer to this in the verified law, so I will not guess. Please ask at the BESCOM office or call 1912.",
        "kn": "ಪರಿಶೀಲಿತ ಕಾನೂನಿನಲ್ಲಿ ಇದಕ್ಕೆ ಸ್ಪಷ್ಟ ಉತ್ತರ ಸಿಗಲಿಲ್ಲ, ಆದ್ದರಿಂದ ನಾನು ಊಹಿಸುವುದಿಲ್ಲ. ಬೆಸ್ಕಾಂ ಕಚೇರಿಯಲ್ಲಿ ಕೇಳಿ ಅಥವಾ 1912 ಗೆ ಕರೆ ಮಾಡಿ.",
        "hi": "सत्यापित कानून में इसका साफ़ जवाब नहीं मिला, इसलिए मैं अनुमान नहीं लगाऊँगा. बेस्कॉम दफ्तर में पूछें या 1912 पर कॉल करें.",
    },
}


HINGLISH = set("hai hain kya nahi nahin kitne kitna kitni mein toh ka ki ko kaise milta milti bijli kab kaun mera meri "
               "kyun aur bhi sakte chahiye".split())
KANGLISH = set("madthara madtare kodbeka beku illa andre yenu enu hege yaake kattilla ide alla maadi kodi namma nanna "
               "kaili sigutte".split())


def detect_language(question: str, fallback: str) -> str:
    """Answer in the language the citizen actually used, whatever the app is set to."""
    kn = sum(1 for ch in question if "\u0c80" <= ch <= "\u0cff")
    hi = sum(1 for ch in question if "\u0900" <= ch <= "\u097f")
    if kn or hi:
        return "kn" if kn >= hi else "hi"
    words = set(question.lower().replace("?", " ").split())
    h, k = len(words & HINGLISH), len(words & KANGLISH)
    if max(h, k) >= 2:
        return "hi" if h > k else "kn"
    return fallback


def versions() -> dict:
    """Everything an answer depends on besides the question. Part of the cache key, so a new index, corpus, prompt,
    model or verifier never serves an answer made by the old one."""
    fp = retriever.fingerprint()
    prompts = hashlib.sha256((query_rewriter.SYSTEM + generator.SYSTEM).encode()).hexdigest()[:12]
    llm = config.llm_provider()
    model = {"anthropic": config.LLM_MODEL, "openai": config.OPENAI_MODEL}.get(llm, "none")
    v = {"pipeline": PIPELINE_VERSION, "index_fingerprint": fp["id"], "corpus_sha256": fp["corpus_sha256"][:16],
         "prompts": prompts, "llm": f"{llm}:{model}", "reranker": embeddings.reranker(),
         "verifier": rag_verifier.VERIFIER_VERSION, "answerability": answerability.VERSION}
    v["key"] = hashlib.sha256(repr(sorted(v.items())).encode()).hexdigest()[:16]
    return v


_CACHE: "OrderedDict[tuple, dict]" = OrderedDict()
_CACHE_MAX = 256


def ask(question: str, language: str = "en", department: str | None = None) -> dict:
    """department: the department the citizen picked in the chat; used when the question itself names none.
    Same question, language and department -> the answer is reused (the verified corpus does not change at runtime),
    which skips the rewrite + generation LLM calls."""
    key = (re.sub(r"\s+", " ", (question or "").strip().lower()), language, department, versions()["key"])
    hit = _CACHE.get(key)
    if hit is not None:
        _CACHE.move_to_end(key)
        out = copy.deepcopy(hit)
        out["trace"]["cache_hit"] = True
        return out
    out = _ask(question, language, department)
    out["language"] = out["trace"]["language"]
    _CACHE[key] = copy.deepcopy(out)
    if len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)
    return out


def _refuse(reason: str, lang: str, trace: dict, detail: str | None = None) -> dict:
    """reason is one of the REFUSAL keys the citizen sees; detail is the internal step that refused."""
    trace["refusal"] = {"reason": reason, **({"detail": detail} if detail else {})}
    trace["fallback_reasons"] = sorted(set(trace.get("fallback_reasons", [])))
    return {"can_answer": False, "refusal_reason": reason, "refusal_detail": detail or reason,
            "answer_text": REFUSAL[reason][lang], "claims": [], "trace": trace}


def _ask(question: str, language: str = "en", department: str | None = None) -> dict:
    lang = detect_language(question, language if language in ("kn", "hi", "en") else "en")
    trace: dict = {"original_query": question, "language": lang, "ui_language": language, "stages": [],
                   "versions": {k: v for k, v in versions().items() if k != "key"}, "fallback_reasons": []}
    t0 = time.time()

    def stage(name, **kw):
        trace["stages"].append({"stage": name, "ms": int((time.time() - t0) * 1000), **kw})

    rw = query_rewriter.rewrite(question, lang)
    stage("rewrite", **rw)
    trace["rewritten_query"] = rw["canonical_english_query"]
    if rw.get("method") and rw["method"] != "llm":
        trace["fallback_reasons"].append(f"rewrite:{rw['method']}" + (f":{rw['llm_error']}" if rw.get("llm_error") else ""))
    if str(rw.get("scope_gate", "")).startswith("not_covered"):
        return _refuse("not_in_corpus", lang, trace, str(rw.get("scope_gate")))
    if not rw.get("is_in_domain"):
        return _refuse("out_of_domain", lang, trace)

    qtype = answerability.question_type(question, rw["canonical_english_query"])
    stage("question_type", **qtype)
    if qtype["type"] == "own_account":
        return _refuse("needs_user_context", lang, trace, "asks_about_own_account")
    if qtype["type"] == "named_office_holder":
        return _refuse("not_in_corpus", lang, trace, "corpus_names_no_office_holders")

    dept = rw["department_hint"] if rw["department_hint"] in ("electricity", "ration", "khata") else (
        department if department in ("electricity", "ration", "khata") else None)
    query_text = rw["canonical_english_query"] + " " + " ".join(rw.get("lexical_keywords", []))
    # several phrasings of the same question (as asked, plain English, a provision-shaped sample answer) are searched
    # together and merged, so a colloquial question still meets the statute's wording
    variants = [v for v in dict.fromkeys([question, rw.get("plain_english_query") or "", rw.get("sample_answer") or ""])
                if v and v.strip() and v != query_text]
    cands, backend, why = retriever.hybrid_search(query_text, dept, variants)
    trace["fallback_reasons"] += why
    stage("hybrid_search", backend=backend, filter_department=dept,
          embedding=retriever.fingerprint()["embedding"]["provider"], fallback_reasons=why,
          variants=len(variants),
          candidates=[{k: c.get(k) for k in ("chunk_id", "section_ref", "dense_rank", "sparse_rank", "rrf_score",
                                             "found_by")}
                      for c in cands])
    if not cands:
        return _refuse("insufficient_evidence", lang, trace, "no_candidates")

    top, model, why = retriever.rerank(rw["canonical_english_query"], cands, rw.get("lexical_keywords", []), question)
    trace["fallback_reasons"] += why
    thr = embeddings.threshold(model)
    top_score = top[0]["rerank_score"] if top else 0.0
    stage("rerank", model=model, threshold=thr, top_score=top_score, fallback_reasons=why,
          top5=[{k: c.get(k) for k in ("chunk_id", "section_ref", "rerank_score", "rrf_score")} for c in top])
    if top_score < thr:
        stage("abstention_gate", passed=False)
        return _refuse("insufficient_evidence", lang, trace, "below_threshold")
    stage("abstention_gate", passed=True)

    # the rest of the section the best passages come from (provisos, "unless" conditions, the time limit in the next
    # clause), so an answer is not read out without its exceptions; quotes from it are verified like any other
    seen = {c["chunk_id"] for c in top}
    context = []
    for c in top[:2]:
        for sib in retriever.siblings(c["chunk_id"]):
            if sib["chunk_id"] not in seen:
                seen.add(sib["chunk_id"])
                context.append(sib)
    stage("section_context", added=[c["chunk_id"] for c in context])
    gen = generator.generate(question, rw["canonical_english_query"], rw.get("lexical_keywords", []), top, lang,
                             context=context)
    if gen.get("method") != "llm":
        trace["fallback_reasons"].append(f"generate:{gen.get('method')}" + (
            f":{gen['llm_error']}" if gen.get("llm_error") else ""))
    stage("generate", method=gen.get("method"), raw_claims=len(gen.get("claims", [])))

    ver = rag_verifier.verify(gen, top + context)
    stage("verify", kept=len(ver["claims"]), dropped=[{"chunk_id": d.get("chunk_id"), "reasons": d["fail_reasons"]}
                                                     for d in ver["dropped_claims"]],
          quote_match_rate=ver["quote_match_rate"])
    if not ver["can_answer"]:
        return _refuse("insufficient_evidence", lang, trace, "verification_failed")

    # the cited text must actually state the kind of fact asked for (a period for "how long", an amount for
    # "how much"); otherwise a related clause would be read out as if it answered the question
    ans = answerability.check(qtype, ver["claims"])
    stage("answerability", **ans)
    if not ans["answerable"]:
        return _refuse("insufficient_evidence", lang, trace, f"required_fact_missing:{qtype['requires']}")
    if ans.get("conflict"):
        trace["possible_conflict"] = ans["conflict"]

    by_id = {c["chunk_id"]: c for c in top + context}
    docs = retriever._index()["docs_by_id"]
    claims = []
    for c in ver["claims"]:
        src = by_id[c["chunk_id"]]
        d = docs.get(src["doc_id"], {})
        claims.append({**c, "doc_title": src["doc_title"], "source_url": src["source_url"],
                       "verified_at": src["verified_at"],
                       "applicability": {"jurisdiction": d.get("jurisdiction"), "department": d.get("department"),
                                         "effective_from": d.get("effective_from"),
                                         "effective_until": d.get("effective_until")}})
    summary = gen.get("spoken_summary_user_lang") if ver["summary_numbers_ok"] else None
    answer = summary or " ".join(c["statement_user_lang"] for c in claims)
    trace["fallback_reasons"] = sorted(set(trace["fallback_reasons"]))
    trace["total_ms"] = int((time.time() - t0) * 1000)
    return {"can_answer": True, "answer_text": answer, "claims": claims, "trace": trace}
