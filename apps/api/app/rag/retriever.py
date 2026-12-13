"""Stage 3 (pre-filtered hybrid search + RRF) and stage 4 (cross-encoder rerank)."""
from __future__ import annotations

import json
import math
import re
import time
from datetime import date
from functools import lru_cache

from rank_bm25 import BM25Okapi

from .. import config
from . import embeddings, providers
from . import lexical as lexical_mod
from .ingest_laws import INDEX_PATH

RRF_K = 60
MATCH_COUNT = 20
TOP_K = 5


_RETRIED_FALLBACK = False


def check_index(data: dict) -> list[str]:
    """Why this index must not be searched with the current configuration and corpus ([] = fine)."""
    from .ingest_laws import CHUNKING_VERSION, INDEX_SCHEMA_VERSION, corpus_hash
    fp = data.get("fingerprint")
    if not fp:
        return ["no_fingerprint"]
    problems = []
    if fp.get("index_schema_version") != INDEX_SCHEMA_VERSION:
        problems.append("schema_version_changed")
    if fp.get("chunking_version") != CHUNKING_VERSION:
        problems.append("chunking_version_changed")
    if fp.get("corpus_sha256") != corpus_hash():
        problems.append("corpus_changed")
    want = embeddings.spec()
    if fp.get("embedding") != embeddings.spec(fp.get("embedding", {}).get("provider", "local_hash")) or (
            fp["embedding"]["provider"] != want["provider"] and fp.get("fallback_from") != want["provider"]):
        problems.append("embedding_spec_changed")
    chunks = data.get("chunks", [])
    if fp.get("vector_count") != len(chunks):
        problems.append("vector_count_mismatch")
    dim = fp.get("embedding", {}).get("dimensions")
    for c in chunks:
        v = c.get("embedding") or []
        if len(v) != dim or not all(math.isfinite(x) for x in v):
            problems.append(f"bad_vector:{c.get('id')}")
            break
    for q in data.get("questions", []):
        if q.get("embedding") is not None and (len(q["embedding"]) != dim or not all(math.isfinite(x) for x in q["embedding"])):
            problems.append("bad_question_vector")
            break
    if len(data.get("questions", [])) != fp.get("question_count", 0):
        problems.append("question_count_mismatch")
    return problems


@lru_cache
def _index() -> dict:
    """Load the index, rebuilding it (atomically) when its fingerprint does not match the configuration and the
    corpus. A fallback index (configured provider failed at build time) is retried once per process."""
    global _RETRIED_FALLBACK
    from .ingest_laws import build
    data = json.loads(INDEX_PATH.read_text(encoding="utf-8")) if INDEX_PATH.exists() else {}
    problems = check_index(data) if data else ["missing"]
    if not problems and data["fingerprint"].get("fallback_from"):
        if data["fingerprint"]["fallback_from"] != embeddings.provider():
            problems = ["fallback_no_longer_configured"]
        elif not _RETRIED_FALLBACK:
            problems = ["retry_after_fallback"]
    if problems:
        _RETRIED_FALLBACK = True
        build(push_supabase=False)
        data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        left = check_index(data)
        if left:
            raise RuntimeError(f"law index failed its checks after a rebuild: {left}")
        data["rebuilt_because"] = problems
    data["by_id"] = {c["id"]: c for c in data["chunks"]}
    data["docs_by_id"] = {d["id"]: d for d in data["docs"]}
    return data


def reload_index():
    _index.cache_clear()


def fingerprint() -> dict:
    return _index()["fingerprint"]


def _eligible(dept: str | None, jurisdiction: str = "karnataka") -> list[dict]:
    idx = _index()
    today = date.today().isoformat()
    out = []
    for c in idx["chunks"]:
        d = idx["docs_by_id"][c["doc_id"]]
        if d["jurisdiction"] not in ("india", jurisdiction):
            continue
        if dept and d["department"] not in ("general", dept):
            continue
        if d.get("effective_until") and d["effective_until"] < today:
            continue
        out.append(c)
    return out


_NATIVE = re.compile(r"[a-z0-9]+|[\u0900-\u097F]+|[\u0C80-\u0CFF]+")


def native_tokens(text: str) -> list[str]:
    """Words in any of the three scripts (the English-only keyword tokenizer drops Hindi and Kannada)."""
    return [w for w in _NATIVE.findall((text or "").lower()) if w not in embeddings.STOP and len(w) > 1]


def _ranks(scored: list[tuple[float, str]]) -> dict[str, int]:
    """Best rank per chunk id from (score, chunk_id) pairs; a chunk with several questions keeps its best one."""
    out: dict[str, int] = {}
    for s, cid in sorted(scored, key=lambda x: -x[0]):
        if s > 0 and cid not in out:
            out[cid] = len(out) + 1
            if len(out) >= MATCH_COUNT:
                break
    return out


def _local_hybrid(query_text: str, qvec: list[float] | None, dept: str | None,
                  variants: list[tuple[str, list[float] | None]] = ()) -> list[dict]:
    """Hybrid search with reciprocal-rank fusion over several ranked lists:
       dense + BM25 for the main query; dense + BM25 for each extra phrasing (the citizen's own words, a plain-English
       rewrite, a sample answer); and, when corpus/questions/ exists, the same against colloquial questions written
       for each section (a colloquial question then meets a colloquial question, in its own script)."""
    pool = _eligible(dept)
    if not pool:
        return []
    ids = {c["id"] for c in pool}
    # qvec None: the query could not be embedded with the index's model, so dense search is skipped (never mixed)
    dense = sorted(pool, key=lambda c: -embeddings.cosine(qvec, c["embedding"]))[:MATCH_COUNT] if qvec else []
    dense_rank = {c["id"]: i + 1 for i, c in enumerate(dense)}
    toks = [embeddings.keywords(f"{c['section_ref']} {c['contextual_header']} {c['content']}") for c in pool]
    bm = BM25Okapi(toks)
    q = embeddings.keywords(query_text)
    scores = bm.get_scores(q) if q else [0] * len(pool)
    sparse = [c for s, c in sorted(zip(scores, pool), key=lambda x: -x[0]) if s > 0][:MATCH_COUNT]
    sparse_rank = {c["id"]: i + 1 for i, c in enumerate(sparse)}
    lists: list[tuple[str, dict[str, int], float]] = [("dense", dense_rank, 1.0), ("sparse", sparse_rank, 1.0)]

    idx = _index()
    for text, vec in variants:
        if vec:
            lists.append(("variant_dense", _ranks([(embeddings.cosine(vec, c["embedding"]), c["id"]) for c in pool]), 0.7))
        vq = embeddings.keywords(text)
        if vq:
            lists.append(("variant_sparse", _ranks(list(zip(bm.get_scores(vq), [c["id"] for c in pool]))), 0.7))
    qs = [x for x in idx.get("questions", []) if x["chunk_id"] in ids]
    if qs:
        qbm = BM25Okapi([native_tokens(x["text"]) for x in qs])
        for text, vec in [(query_text, qvec), *variants]:
            nt = native_tokens(text)
            if nt:
                lists.append(("question_sparse", _ranks(list(zip(qbm.get_scores(nt), [x["chunk_id"] for x in qs]))), 0.8))
            if vec and qs[0].get("embedding"):
                lists.append(("question_dense", _ranks([(embeddings.cosine(vec, x["embedding"]), x["chunk_id"])
                                                         for x in qs]), 0.8))
    fused: dict[str, float] = {}
    via: dict[str, set] = {}
    for name, ranks, w in lists:
        for cid, r in ranks.items():
            fused[cid] = fused.get(cid, 0.0) + w / (RRF_K + r)
            via.setdefault(cid, set()).add(name)
    res = []
    for cid, rrf in fused.items():
        c = idx["by_id"][cid]
        d = idx["docs_by_id"][c["doc_id"]]
        res.append({"chunk_id": cid, "doc_id": c["doc_id"], "section_ref": c["section_ref"], "doc_title": d["title"],
                    "source_url": d["source_url"], "verified_at": d["verified_at"], "content": c["content"],
                    "rrf_score": round(rrf, 6), "dense_rank": dense_rank.get(cid), "sparse_rank": sparse_rank.get(cid),
                    "found_by": sorted(via[cid]),
                    "dense_score": round(embeddings.cosine(qvec, c["embedding"]), 4) if qvec else None})
    return sorted(res, key=lambda r: -r["rrf_score"])[:MATCH_COUNT]


def siblings(chunk_id: str, limit: int = 3) -> list[dict]:
    """Other sub-sections of the same section (provisos, 'unless' conditions, the time limit in the next clause)."""
    idx = _index()
    c = idx["by_id"].get(chunk_id)
    if not c or not c.get("parent_section_id"):
        return []
    out = []
    for x in idx["chunks"]:
        if x.get("parent_section_id") == c["parent_section_id"] and x["id"] != chunk_id:
            d = idx["docs_by_id"][x["doc_id"]]
            out.append({"chunk_id": x["id"], "doc_id": x["doc_id"], "section_ref": x["section_ref"],
                        "doc_title": d["title"], "source_url": d["source_url"], "verified_at": d["verified_at"],
                        "content": x["content"], "context_for": chunk_id})
    return out[:limit]


def _supabase_hybrid(query_text: str, qvec: list[float], dept: str | None) -> list[dict]:
    from supabase import create_client
    sb = create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
    r = sb.rpc("hybrid_search_law", {"query_text": query_text, "query_embedding": "[" + ",".join(f"{x:.6f}" for x in qvec) + "]", "filter_dept": dept,
                                     "filter_jurisdiction": "karnataka", "match_count": MATCH_COUNT,
                                     "rrf_k": RRF_K}).execute()
    return r.data or []


_REMOTE = {"checked": 0.0, "id": None}


def remote_index_ok(fp: dict) -> bool:
    """Search Supabase only when its vectors carry the same fingerprint as the local index (checked once a minute)."""
    if time.time() - _REMOTE["checked"] > 60:
        _REMOTE["checked"] = time.time()
        try:
            from supabase import create_client
            sb = create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
            rows = sb.table("rag_index_meta").select("fingerprint_id").eq("id", "law_index").execute().data or []
            _REMOTE["id"] = rows[0]["fingerprint_id"] if rows else None
        except Exception:  # noqa: BLE001  (table missing before migrate_v21.sql, or Supabase down)
            _REMOTE["id"] = None
    return _REMOTE["id"] == fp["id"]


def hybrid_search(query_text: str, dept: str | None, variants: list[str] = ()) -> tuple[list[dict], str, list[str]]:
    """Returns (candidates, backend, fallback_reasons). The query is embedded with the provider the index was built
    with, never another; if that fails, retrieval is keyword-only and says so."""
    fp = fingerprint()
    qprov = fp["embedding"]["provider"]
    reasons: list[str] = []
    if fp.get("fallback_from"):
        reasons.append(f"index_is_local_hash_fallback_for_{fp['fallback_from']}")
    variants = [v for v in dict.fromkeys(v.strip() for v in variants) if v and v != query_text][:4]
    vvecs: list = [None] * len(variants)
    try:
        allv = embeddings.embed([query_text, *variants], "search_query", qprov)  # one call for every phrasing
        qvec, vvecs = allv[0], allv[1:]
        if qprov != "local_hash":
            providers.clear_fallback(f"{qprov}_embed")
    except embeddings.EmbeddingUnavailable as e:
        qvec = None
        reasons.append(f"query_embedding_unavailable:{qprov}")
        providers.mark_fallback(f"{qprov}_embed", f"keyword-only search: {e}")
    # Supabase holds the section vectors only; several phrasings and the question index run on the local index
    if config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY and qvec is not None and not variants \
            and not _index().get("questions"):
        if remote_index_ok(fp):
            try:
                return _supabase_hybrid(query_text, qvec, dept), "supabase_rpc", reasons
            except Exception as e:  # noqa: BLE001
                reasons.append(f"supabase_search_failed:{type(e).__name__}")
        else:
            reasons.append("supabase_index_fingerprint_mismatch")
    return (_local_hybrid(query_text, qvec, dept, list(zip(variants, vvecs))),
            ("local_hybrid" if qvec else "local_sparse_only") + ("+multi" if variants else ""), reasons)


def _title(header: str) -> str:
    parts = [p.strip(" []") for p in header.split("|")]
    return " ".join(parts[5:]) if len(parts) > 5 else ""


# words every BESCOM O&M-unit entry is about, whatever its areas
OFFICE_WORDS = {"bescom", "electricity", "power", "supply", "office", "complaint", "grievance", "unit", "sub", "division",
                "subdivision", "service", "station", "area", "serves", "aee", "lineman"}


def _local_rerank(query: str, question: str, cands: list[dict], lexical: list[str]) -> list[float]:
    """Offline reranker, score in [0, 1]: IDF-weighted coverage of the query terms (body 0.55, section title 0.30)
    plus 0.15 when the question asks for a number and the clause states one. Long multi-topic clauses no longer win
    just by containing every common word."""
    idx = _index()
    corpus = [f"{c['contextual_header']} {c['content']}" for c in idx["chunks"]]
    idf_all = lexical_mod.idf_for(corpus)
    # statutes are weighed against statutes only, so adding office lists does not shift how laws rank
    idf_law = lexical_mod.idf_for([f"{c['contextual_header']} {c['content']}" for c in idx["chunks"]
                                   if not c["id"].startswith(("bescom_blr_", "pds_blr_", "gba_aro_", "gba_corp_"))])
    q = lexical_mod.query_weights(question, query, lexical)
    quant = lexical_mod.wants_quantity(f"{question} {' '.join(lexical)}")
    semantic = idx["fingerprint"]["embedding"]["provider"] != "local_hash"
    out = []
    for c in cands:
        hdr = idx["by_id"].get(c["chunk_id"], {}).get("contextual_header", "")
        bonus = 0.0
        place_miss = False
        body = set(lexical_mod.terms(f"{c['section_ref']} {c['content']}"))
        title = set(lexical_mod.terms(_title(hdr)))
        if c["chunk_id"].startswith("bescom_blr_om_") and "serves these areas:" in c["content"]:
            # an O&M-unit entry matches on the unit's own name and the areas it serves, not on the division /
            # circle names every sibling unit shares ("HSR Layout" is Agara's area; "HSR Division" is all 17)
            areas = c["content"].split("serves these areas:", 1)[1].split(" Service station number:")[0]
            body = set(lexical_mod.terms(f"{c['section_ref'].split(',')[0]} {areas} {' '.join(sorted(OFFICE_WORDS))}"))
            title = set()
            # a place the citizen named, found in this unit's own area list (phrase match: "Vijaya Nagar", not
            # "Vijaya Bank Colony")
            al = " " + re.sub(r"[^a-z0-9 ]", " ", f"{c['section_ref'].split(',')[0][9:]} {areas}".lower()) + " "
            al = re.sub(r"\s+", " ", al)
            for term in lexical:
                w = [x for x in re.sub(r"[^a-z0-9 ]", " ", term.lower()).split() if len(x) > 1]
                grams = [" ".join(w[i:i + 2]) for i in range(len(w) - 1)] + [x for x in w if len(x) >= 8 or (len(w) == 1 and len(x) >= 5)]
                if any(f" {g} " in al for g in grams if g not in OFFICE_WORDS):
                    bonus += 0.2
                    break
            else:
                place_miss = True  # no place the citizen named is in this unit's list: never the answer
        if c["chunk_id"] == "pds_blr_which_office" and any(
                t[:1].isupper() and not t.startswith("Bengaluru") for t in lexical):
            # a ration question naming a locality: the honest answer is that the list does not map localities
            bonus += 0.3
        idf = idf_all if c["chunk_id"].startswith(("bescom_blr_", "pds_blr_", "gba_aro_", "gba_corp_")) else idf_law
        cov = lexical_mod.coverage(q, body | title, idf)
        tcov = lexical_mod.coverage(q, title, idf)
        bonus += 0.15 if quant and lexical_mod.has_quantity(c["content"]) else 0.0
        # a definition ("Due date" means ...) of a term the citizen asked about is the most direct answer
        m = re.match(r"\s*[“\"]([^”\"]{2,40})[”\"]\s+means\b", c["content"])
        if m and set(lexical_mod.terms(m.group(1))) <= set(q) and lexical_mod.terms(m.group(1)):
            bonus += 0.25
        score = 0.55 * cov + 0.30 * min(1.0, tcov * 2) + bonus
        if place_miss:
            score *= 0.4
        if semantic and c.get("dense_score") is not None:
            # real embeddings (OpenAI) catch paraphrases ("photo" ~ "picture") that word overlap misses
            sem = min(1.0, max(0.0, (c["dense_score"] - 0.25) / 0.35))
            score = 0.6 * score + 0.4 * sem
        out.append(round(score, 4))
    return out


def rerank(query: str, cands: list[dict], lexical: list[str], question: str = "") -> tuple[list[dict], str, list[str]]:
    """Returns (top candidates, reranker model, fallback_reasons). A failing cross-encoder falls back to the local
    reranker, and the abstention threshold follows the model that actually scored."""
    idx = _index()
    reasons: list[str] = []
    scores = None
    if embeddings.has_cross_encoder():
        docs = []
        for c in cands:
            hdr = idx["by_id"].get(c["chunk_id"], {}).get("contextual_header", "")
            docs.append(f"{hdr}\n{c['content']}")
        try:
            # the cross-encoder sees the citizen's own words too, not only the rewrite
            scores, model = embeddings.rerank(f"{query}\n{question}".strip(), docs, lexical)
            providers.clear_fallback(f"{embeddings.reranker()}_rerank")
        except providers.ProviderError as e:
            reasons.append(f"reranker_unavailable:{embeddings.reranker()}")
            providers.mark_fallback(f"{embeddings.reranker()}_rerank", f"local reranker used: {e}")
    elif embeddings.reranker() != "local":
        reasons.append(f"reranker_circuit_open:{embeddings.reranker()}")
    if scores is None:
        scores, model = _local_rerank(query, question, cands, lexical), "local_idf_lexical"
    for c, s in zip(cands, scores):
        c["rerank_score"] = round(float(s), 4)
    return sorted(cands, key=lambda c: (-c["rerank_score"], -c.get("rrf_score", 0)))[:TOP_K], model, reasons
