"""OpenAI provider: request shape, strict-schema conversion, and that the verifier still fails closed."""
import json

from app import config
from app.services import llm_client
from app.rag import generator, query_rewriter, pipeline


def _schemas():
    from app.engine import intake, closure_guard
    from app.services import sarvam_vision
    out = [query_rewriter.SCHEMA, generator.SCHEMA, intake.FIELD_SCHEMA, sarvam_vision.BILL_SCHEMA]
    out += [v for k, v in vars(closure_guard).items() if k.endswith("SCHEMA") and isinstance(v, dict)]
    return out


def test_strict_schema_lists_every_property_and_forbids_extras():
    def check(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                assert set(node["required"]) == set(node["properties"])
                assert node["additionalProperties"] is False
            for v in node.values():
                check(v)
        elif isinstance(node, list):
            for v in node:
                check(v)
    for s in _schemas():
        check(llm_client._strict(s))


def _fake(monkeypatch, replies, sent):
    monkeypatch.setattr(config, "OPENAI_API_KEY", "test")
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "")
    monkeypatch.setattr(config, "LLM_PROVIDER", "auto")
    client = llm_client.OpenAIClient()

    def call(body):
        sent.append(body)
        return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(replies.pop(0))}}]}
    monkeypatch.setattr(client, "_call", call)
    monkeypatch.setattr(llm_client, "_llm", client)
    # no network in tests: keep the offline vectors (the real path calls /v1/embeddings)
    from app.rag import embeddings, retriever
    monkeypatch.setattr(embeddings, "provider", lambda: "local_hash")
    retriever.reload_index()
    return client


def test_openai_path_answers_with_verified_quote_and_drops_invented_one(monkeypatch):
    sent = []
    rewrite = {"canonical_english_query": "disconnection of supply for non-payment notice period",
               "lexical_keywords": ["disconnection", "notice"], "department_hint": "electricity", "is_in_domain": True}
    gen = {"can_answer": True, "spoken_summary_user_lang": "They must give fifteen clear days notice in writing.",
           "claims": [
               {"statement_en": "15 clear days written notice is required", "statement_user_lang": "15 clear days",
                "chunk_id": "elec_act_2003_s56_1", "section_ref": "Section 56(1)",
                "verbatim_quote": "after giving not less than fifteen clear days’ notice in writing"},
               {"statement_en": "They must give 30 days", "statement_user_lang": "30 days",
                "chunk_id": "elec_act_2003_s56_1", "section_ref": "Section 56(1)",
                "verbatim_quote": "they must give thirty days notice"}]}
    _fake(monkeypatch, [rewrite, gen], sent)
    r = pipeline.ask("Can BESCOM disconnect my power without notice?", "en")
    assert sent[0]["model"] == config.OPENAI_MODEL
    assert sent[0]["response_format"]["type"] == "json_schema" and sent[0]["response_format"]["json_schema"]["strict"]
    assert r["can_answer"] and len(r["claims"]) == 1
    assert "fifteen clear days" in r["claims"][0]["verbatim_quote"]
    gens = [s for s in r["trace"]["stages"] if s["stage"] == "generate"]
    assert gens[0]["method"] == "llm"


def test_openai_path_still_refuses_out_of_scope(monkeypatch):
    sent = []
    # even if the model wrongly says in-domain, the deterministic gate refuses a mobile bill
    _fake(monkeypatch, [{"canonical_english_query": "mobile bill payment", "lexical_keywords": ["bill"],
                         "department_hint": "electricity", "is_in_domain": True}], sent)
    r = pipeline.ask("How do I pay my mobile phone bill online?", "en")
    assert not r["can_answer"] and r["refusal_reason"] == "out_of_domain"


def test_openai_embedding_failure_is_labelled_never_silent(monkeypatch):
    """A failing provider raises instead of quietly handing back keyword-hash vectors."""
    import pytest
    from app.rag import embeddings, providers
    monkeypatch.setattr(config, "OPENAI_API_KEY", "test")
    monkeypatch.setattr(config, "COHERE_API_KEY", "")
    monkeypatch.setattr(config, "JINA_API_KEY", "")

    def boom(texts):
        raise providers.ProviderError("openai_embed", "http_429: insufficient_quota")
    monkeypatch.setattr(embeddings, "_openai_embed", boom)
    with pytest.raises(embeddings.EmbeddingUnavailable):
        embeddings.embed(["hello"], "search_query")
    assert embeddings.provider() == "openai"  # configuration is not rewritten behind anyone's back


def test_glossary_keeps_in_scope_question_the_llm_called_out_of_scope(monkeypatch):
    sent = []
    _fake(monkeypatch, [{"canonical_english_query": "refund of excess payment time limit", "lexical_keywords": ["refund"],
                         "department_hint": "none", "is_in_domain": False}, {"can_answer": False, "claims": [],
                                                                              "spoken_summary_user_lang": ""}], sent)
    r = pipeline.ask("They overcharged me. Within how much time must they return the money?", "en")
    assert r["refusal_reason"] != "out_of_domain"
    rw = [s for s in r["trace"]["stages"] if s["stage"] == "rewrite"][0]
    assert rw["is_in_domain"] and rw["department_hint"] == "electricity"
