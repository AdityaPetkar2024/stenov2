"""v21: RAG Blueprint Phase 1 + P0 (index integrity, provider reliability, refusal reasons, answerability) and the
voice/chat fixes from the Hindi test run."""
import json
import math

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.rag import answerability, embeddings, ingest_laws, pipeline, providers, retriever
from app.services.speech_text import speakable
from app.store import get_store

pub = TestClient(app)


@pytest.fixture(autouse=True)
def _clean():
    providers.reset()
    pipeline._CACHE.clear()
    yield
    providers.reset()
    retriever.reload_index()


# ---- index integrity ----------------------------------------------------------------------------------------------

def test_index_has_fingerprint_and_passes_checks():
    retriever.reload_index()
    fp = retriever.fingerprint()
    assert fp["index_schema_version"] == ingest_laws.INDEX_SCHEMA_VERSION
    assert fp["corpus_sha256"] == ingest_laws.corpus_hash()
    assert fp["embedding"]["provider"] == "local_hash" and fp["embedding"]["dimensions"] == embeddings.DIM
    assert fp["vector_count"] == len(retriever._index()["chunks"])
    assert retriever.check_index(json.loads(ingest_laws.INDEX_PATH.read_text())) == []
    assert not list(ingest_laws.INDEX_PATH.parent.glob(".law_index.json.*.tmp"))  # atomic write left nothing behind


def test_fingerprint_id_changes_with_model_or_corpus():
    spec = embeddings.spec("local_hash")
    a = ingest_laws.fingerprint(spec, "abc", 10)["id"]
    assert ingest_laws.fingerprint(spec, "abd", 10)["id"] != a
    assert ingest_laws.fingerprint({**spec, "model": "other"}, "abc", 10)["id"] != a
    assert ingest_laws.fingerprint(spec, "abc", 10)["id"] == a


def test_bad_index_is_detected_and_rebuilt():
    retriever.reload_index()
    data = json.loads(ingest_laws.INDEX_PATH.read_text())
    data["chunks"][3]["embedding"][5] = float("nan")
    data["fingerprint"]["corpus_sha256"] = "0" * 64
    probs = retriever.check_index(data)
    assert "corpus_changed" in probs and any(p.startswith("bad_vector") for p in probs)
    ingest_laws.write_atomic(ingest_laws.INDEX_PATH, data)
    retriever.reload_index()
    idx = retriever._index()
    assert "corpus_changed" in idx["rebuilt_because"]
    assert all(math.isfinite(x) for x in idx["chunks"][3]["embedding"])


def test_vector_validation_rejects_wrong_shape():
    with pytest.raises(embeddings.EmbeddingUnavailable):
        embeddings.validate([[0.1] * 10], 1, embeddings.DIM)
    with pytest.raises(embeddings.EmbeddingUnavailable):
        embeddings.validate([[float("inf")] + [0.1] * (embeddings.DIM - 1)], 1, embeddings.DIM)
    with pytest.raises(embeddings.EmbeddingUnavailable):
        embeddings.validate([], 1, embeddings.DIM)


def test_failed_provider_build_is_labelled_fallback(monkeypatch):
    monkeypatch.setattr(config, "OPENAI_API_KEY", "test")
    monkeypatch.setattr(config, "LLM_PROVIDER", "none")  # no LLM calls leave the test
    monkeypatch.setattr(config, "COHERE_API_KEY", "")
    monkeypatch.setattr(config, "JINA_API_KEY", "")

    def boom(texts):
        raise providers.ProviderError("openai_embed", "http_429: insufficient_quota")
    monkeypatch.setattr(embeddings, "_openai_embed", boom)
    out = ingest_laws.build(push_supabase=False)
    assert out["embedding_provider"] == "local_hash" and out["embedding_fallback"]["from"] == "openai"
    fp = json.loads(ingest_laws.INDEX_PATH.read_text())["fingerprint"]
    assert fp["fallback_from"] == "openai"
    assert providers.state("openai_embed")["state"] == "fallback_active"
    retriever.reload_index()
    rag = pub.get("/health/rag").json()
    assert rag["status"] == "degraded" and "index_built_with_fallback" in rag["degraded"]
    # queries use the index's own provider (local_hash), never OpenAI query vectors against hash vectors
    r = pipeline.ask("Can BESCOM disconnect my power without notice?", "en")
    assert r["can_answer"]
    assert any(x.startswith("index_is_local_hash_fallback_for_openai") for x in r["trace"]["fallback_reasons"])


def test_query_embedding_failure_means_keyword_only_not_mixed(monkeypatch):
    retriever.reload_index()
    assert not retriever.fingerprint().get("fallback_from")
    real = embeddings.embed

    def flaky(texts, input_type, name=None):
        if input_type == "search_query":
            raise embeddings.EmbeddingUnavailable("timeout")
        return real(texts, input_type, name)
    monkeypatch.setattr(embeddings, "embed", flaky)
    cands, backend, why = retriever.hybrid_search("disconnection notice fifteen days", "electricity")
    assert backend == "local_sparse_only" and cands
    assert all(c["dense_rank"] is None and c["dense_score"] is None for c in cands)
    assert why == ["query_embedding_unavailable:local_hash"]


# ---- provider reliability -----------------------------------------------------------------------------------------

class _Resp:
    def __init__(self, code, body=None, text=""):
        self.status_code, self._body, self.text, self.headers = code, body or {}, text, {}

    def json(self):
        return self._body


def test_retry_then_success_and_no_retry_on_client_error(monkeypatch):
    seq = [_Resp(503, text="busy"), _Resp(200, {"ok": 1})]
    monkeypatch.setattr(httpx, "post", lambda *a, **k: seq.pop(0))
    assert providers.call("x", "u", headers={}, json={}, sleep=lambda s: None) == {"ok": 1}
    assert providers.state("x")["state"] == "healthy"
    calls = []
    monkeypatch.setattr(httpx, "post", lambda *a, **k: calls.append(1) or _Resp(400, text="bad"))
    with pytest.raises(providers.ProviderError):
        providers.call("y", "u", headers={}, json={}, sleep=lambda s: None)
    assert len(calls) == 1 and providers.state("y")["state"] == "degraded"


def test_circuit_opens_after_repeated_failures(monkeypatch):
    def down(*a, **k):
        raise httpx.ConnectTimeout("slow")
    monkeypatch.setattr(httpx, "post", down)
    for _ in range(providers.FAIL_LIMIT):
        with pytest.raises(providers.ProviderError):
            providers.call("z", "u", headers={}, json={}, attempts=1, sleep=lambda s: None)
    assert providers.state("z")["state"] == "unavailable"
    with pytest.raises(providers.ProviderError, match="circuit_open"):
        providers.call("z", "u", headers={}, json={})


def test_reranker_failure_falls_back_to_local_with_matching_threshold(monkeypatch):
    retriever.reload_index()
    monkeypatch.setattr(config, "COHERE_API_KEY", "test")
    monkeypatch.setattr(embeddings, "provider", lambda: "local_hash")  # keep the offline index

    def down(*a, **k):
        raise providers.ProviderError("cohere_rerank", "http_503")
    monkeypatch.setattr(embeddings, "rerank", down)
    cands, _, _ = retriever.hybrid_search("disconnection notice", "electricity")
    top, model, why = retriever.rerank("disconnection notice", cands, [], "")
    assert model == "local_idf_lexical" and why == ["reranker_unavailable:cohere"]
    assert embeddings.threshold(model) != config.RERANK_THRESHOLD or \
        config.LOCAL_RERANK_THRESHOLD == config.RERANK_THRESHOLD
    assert providers.state("cohere_rerank")["state"] == "fallback_active"


def test_health_endpoints():
    assert pub.get("/health/live").json() == {"ok": True}
    assert pub.get("/health/ready").json()["ok"] is True
    p = pub.get("/health/providers").json()
    assert {"embeddings", "reranker", "llm"} <= set(p)
    rag = pub.get("/health/rag").json()
    assert rag["index"]["id"] == rag["versions"]["index_fingerprint"]


# ---- refusals and answerability -----------------------------------------------------------------------------------

def test_question_types():
    qt = answerability.question_type
    assert qt("How much is my bill this month?")["type"] == "own_account"
    assert qt("Who is the current chairman of KERC?")["type"] == "named_office_holder"
    assert qt("How much security deposit do I need?")["type"] == "amount"
    assert qt("बिजली कनेक्शन कितने दिन में मिलना चाहिए?")["type"] == "duration"
    assert qt("Can I pay my bill under protest?")["type"] == "general"
    assert qt("Who monitors the food security act in the state?")["type"] == "general"


def test_separate_refusal_reasons():
    r = pipeline.ask("How much is my bill this month?", "en")
    assert r["refusal_reason"] == "needs_user_context" and "your own account" in r["answer_text"]
    r = pipeline.ask("Who is the current chairman of KERC?", "en")
    assert r["refusal_reason"] == "not_in_corpus"
    r = pipeline.ask("How much security deposit do I need for a new domestic connection?", "en")
    assert r["refusal_reason"] == "insufficient_evidence" and r["refusal_detail"] == "required_fact_missing:amount"
    r = pipeline.ask("Who won the IPL final in 2025?", "en")
    assert r["refusal_reason"] == "out_of_domain"
    for reason in ("insufficient_evidence", "needs_user_context", "conflicting_sources"):
        assert set(pipeline.REFUSAL[reason]) == {"en", "kn", "hi"}


def test_answer_has_evidence_span_and_precise_label():
    r = pipeline.ask("Within how many days must the meter be tested after I complain?", "en")
    assert r["can_answer"]
    c = r["claims"][0]
    src = retriever._index()["by_id"][c["chunk_id"]]["content"]
    assert src[c["evidence_span"]["start"]:c["evidence_span"]["end"]] == c["verbatim_quote"]
    assert c["verification_label"] == "quote_matches_official_text"
    assert c["checks"]["quote_found_in_source"] and c["checks"]["paraphrase_meaning_checked"] is False
    assert c["applicability"]["jurisdiction"] in ("india", "karnataka")
    ans = [s for s in r["trace"]["stages"] if s["stage"] == "answerability"][0]
    assert ans["required_fact"] == "duration" and ans["answerable"]


def test_cache_key_follows_versions(monkeypatch):
    q = "Can BESCOM disconnect my power without notice?"
    pipeline.ask(q, "en")
    assert pipeline.ask(q, "en")["trace"].get("cache_hit")
    monkeypatch.setattr(pipeline, "PIPELINE_VERSION", "test-bump")
    assert not pipeline.ask(q, "en")["trace"].get("cache_hit")


# ---- voice text -----------------------------------------------------------------------------------------------------

def test_speakable_reads_slash_ordinals_dates_and_rupees():
    assert speakable("गलत / ज़्यादा बिल", "hi") == "गलत अथवा ज़्यादा बिल"
    assert "ಅಥವಾ" in speakable("ತಪ್ಪು/ಹೆಚ್ಚು ಬಿಲ್", "kn")
    assert "2nd" not in speakable("2nd stage", "en") and "second" in speakable("2nd stage", "en")
    assert "दूसरा" in speakable("2nd", "hi")
    out = speakable("due 2026-11-02", "en")
    assert "November" in out and "2026" in out
    assert speakable("Rs 2,304", "hi").startswith("2,304 रुपये") or "रुपये" in speakable("Rs 2,304", "hi")


# ---- chat fixes -----------------------------------------------------------------------------------------------------

def _client(phone, name):
    c = TestClient(app)
    c.headers["Authorization"] = "Bearer " + c.post("/auth/citizen", json={"phone": phone, "name": name}).json()["token"]
    return c


def _turn(c, cid, text=None, choice=None):
    c.post(f"/chat/{cid}/turn", json={"text": text} if text else {"choice": choice})
    return c.get(f"/chat/{cid}").json()["messages"][-1]


def test_bijli_alone_asks_which_problem_instead_of_guessing():
    c = _client("9000303030", "Ravi")
    cid = c.post("/chat/new", json={"language": "hi", "language_chosen": True}).json()["id"]
    m = _turn(c, cid, "बिजली")  # department only: Steno asks for the problem, it does not pick "wrong bill"
    assert "बिल" not in m["content"].split("जैसे")[0]
    m = _turn(c, cid, "बिजली की शिकायत है")  # still no problem named: offer the electricity problem types
    vals = {x["value"] for x in (m.get("options") or {}).get("choices", [])}
    assert "elec_no_supply_bescom_ka" in vals and "elec_billing_bescom_ka" in vals, m["content"]
    _turn(c, cid, choice={"kind": "answer", "value": "elec_no_supply_bescom_ka"})
    assert get_store().get_case(cid)["card_id"] == "elec_no_supply_bescom_ka"


def test_show_complaint_before_filing_opens_the_letter():
    c = _client("9000404040", "Meena")
    cid = pub.post("/cases", json={"language": "hi",
                                   "text": "My electricity bill is Rs 4500 but usually it is Rs 900, account 7712345678"}).json()["id"]
    get_store().update_case(cid, {"user_id": c.get("/auth/me").json()["sub"]})
    c.post(f"/cases/{cid}/draft")
    m = _turn(c, cid, "शिकायत दिखा दो")
    assert m["options"].get("letter_case") == cid
