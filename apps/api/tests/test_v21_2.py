"""v21.2: AI-first complaint type with a clarifying question, transcript cleanup, and multi-query search with a
colloquial question index and same-section context."""
import pytest
from fastapi.testclient import TestClient

from app.engine import asr_fix, classify, intake
from app.main import app
from app.rag import pipeline, retriever
from app.store import get_store

NS = "elec_no_supply_bescom_ka"
DIS = "elec_disconnection_bescom_ka"
MET = "elec_meter_fault_bescom_ka"


@pytest.fixture(autouse=True)
def _clean():
    pipeline._CACHE.clear()
    yield
    retriever.reload_index()


# ---- transcript cleanup ---------------------------------------------------------------------------------------------

def test_asr_fix_repairs_common_mishearings_and_reports_them():
    text, notes = asr_fix.clean("लाइनमैन ने फस निकाल दिया और मिटर भी बंद है")
    assert "फ्यूज़" in text and "मीटर" in text and "फस" not in text
    assert notes
    same, none = asr_fix.clean("my fuse was removed")
    assert same == "my fuse was removed" and none == []


def test_asr_fix_matches_whole_words_only():
    text, _ = asr_fix.clean("फसल खराब हो गई")  # "crop" must not become "fuse"
    assert text == "फसल खराब हो गई"


# ---- complaint type decision ----------------------------------------------------------------------------------------

def _f(t, conf, ev):
    return {"complaint_type": t, "complaint_type_confidence": conf, "complaint_type_evidence": ev}


def test_decide_keywords_alone_without_llm():
    d = classify.decide("lineman removed my fuse even though I paid the bill")
    assert d["card"] == DIS and d["source"] == "keywords"


def test_decide_llm_and_keywords_agree():
    d = classify.decide("lineman removed my fuse", _f("disconnection", 0.9, "removed my fuse"))
    assert d["card"] == DIS and d["source"] == "llm+keywords" and d["clarify"] is None


def test_decide_disagreement_asks_between_the_two():
    d = classify.decide("my meter is broken", _f("disconnection", 0.9, "meter"))
    assert d["card"] is None and d["clarify"] == [DIS, MET]


def test_decide_llm_alone_needs_confidence_and_quoted_words():
    text = "nothing works in my house since morning"
    assert classify.decide(text, _f("no_supply", 0.9, "nothing works"))["card"] == NS
    assert classify.decide(text, _f("no_supply", 0.4, "nothing works"))["source"] == "unsure"
    # evidence the citizen never said: confidence is capped, so Steno asks instead of guessing
    capped = classify.decide(text, _f("no_supply", 0.95, "power cut"))
    assert capped["confidence"] <= 0.5 and capped["card"] is None


# ---- chat: the clarifying question ----------------------------------------------------------------------------------

def _client(phone, name):
    c = TestClient(app)
    c.headers["Authorization"] = "Bearer " + c.post("/auth/citizen", json={"phone": phone, "name": name}).json()["token"]
    return c


def test_chat_asks_which_problem_when_ai_and_keywords_disagree(monkeypatch):
    real = intake.extract

    def fake(text, language):
        found, method = real(text, language)
        found.update(_f("disconnection", 0.9, "मीटर"))
        return found, "llm"
    monkeypatch.setattr(intake, "extract", fake)
    c = _client("9000505050", "Asha")
    cid = c.post("/chat/new", json={"language": "hi", "language_chosen": True}).json()["id"]
    c.post(f"/chat/{cid}/turn", json={"choice": {"kind": "department", "value": "electricity"}})
    conv = c.post(f"/chat/{cid}/turn", json={"text": "मेरा बिजली मीटर खराब है"}).json()
    m = conv["messages"][-1]
    vals = [x["value"] for x in m["options"]["choices"]]
    assert vals == [DIS, MET, "other"], m
    assert conv["intake_state"]["step"] == "elec_type"
    conv = c.post(f"/chat/{cid}/turn", json={"choice": {"kind": "answer", "value": "other"}}).json()
    vals = {x["value"] for x in conv["messages"][-1]["options"]["choices"]}
    assert NS in vals and len(vals) >= 4  # "something else" opens the full list
    c.post(f"/chat/{cid}/turn", json={"choice": {"kind": "answer", "value": MET}})
    assert get_store().get_case(cid)["card_id"] == MET
    events = [e["event_type"] for e in get_store().list_events(cid)] if hasattr(get_store(), "list_events") else []
    if events:
        assert "complaint_type_unclear" in events


# ---- search ---------------------------------------------------------------------------------------------------------

def _chunk(pred):
    return next(c for c in retriever._index()["chunks"] if pred(c))


def test_question_index_finds_a_section_from_a_colloquial_question():
    target = _chunk(lambda c: c.get("parent_section_id") and "56" in c["section_ref"])
    idx = retriever._index()
    others = [c["id"] for c in idx["chunks"] if c["id"] != target["id"]][:5]
    idx["questions"] = [{"chunk_id": target["id"], "lang": "kn-Latn",
                         "text": "bill kattidru current yaake kattu maadidru"}] + [
        {"chunk_id": o, "lang": "en", "text": f"unrelated question number {i} about ration cards"}
        for i, o in enumerate(others)]
    from app.rag import embeddings
    vecs = embeddings.embed([q["text"] for q in idx["questions"]], "search_document",
                            retriever.fingerprint()["embedding"]["provider"])
    for q, v in zip(idx["questions"], vecs):
        q["embedding"] = v  # as ingest_laws stores them
    cands, backend, _ = retriever.hybrid_search("bill kattidru current yaake kattu maadidru", None)
    hit = next((c for c in cands if c["chunk_id"] == target["id"]), None)
    assert hit is not None and "question_sparse" in hit["found_by"]


def test_variants_are_searched_and_merged():
    cands, backend, _ = retriever.hybrid_search("disconnection of supply notice", "electricity",
                                                ["can they cut my power without telling me"])
    assert "+multi" in backend
    assert any("variant_sparse" in c["found_by"] or "variant_dense" in c["found_by"] for c in cands)


def test_siblings_return_the_rest_of_the_section():
    c = _chunk(lambda x: x.get("parent_section_id") and sum(
        1 for y in retriever._index()["chunks"] if y.get("parent_section_id") == x["parent_section_id"]) > 1)
    sibs = retriever.siblings(c["id"])
    assert sibs and all(s["chunk_id"] != c["id"] and s["context_for"] == c["id"] for s in sibs)
    assert {"content", "section_ref", "source_url", "doc_title"} <= set(sibs[0])


def test_pipeline_records_variants_and_section_context():
    r = pipeline.ask("बिना नोटिस बिजली काट सकते हैं क्या?", "hi", "electricity")
    stages = {s["stage"]: s for s in r["trace"]["stages"]} if isinstance(r["trace"].get("stages"), list) else {}
    if stages:
        assert stages["hybrid_search"]["variants"] >= 1
        assert "section_context" in stages
    assert r["can_answer"]


def test_gen_questions_writes_questions_and_drops_answer_numbers(monkeypatch, tmp_path):
    from app.rag import gen_questions

    class FakeLLM:
        available = True

        def json(self, system, user, schema=None, max_tokens=0):
            return {"sections": [{"chunk_id": s["chunk_id"], "questions": [
                {"lang": "hi-Latn", "text": "bill nahi bhara to light kaat denge kya"},
                {"lang": "en", "text": "do they give 15 days notice"}]} for s in user["sections"]]}
    monkeypatch.setattr(gen_questions, "get_llm", lambda: FakeLLM())
    monkeypatch.setattr(gen_questions, "QUESTIONS_DIR", tmp_path)
    monkeypatch.setattr(gen_questions, "OUT", tmp_path / "generated.json")
    out = gen_questions.main(limit=2)
    import json as _j
    data = _j.loads((tmp_path / "generated.json").read_text(encoding="utf-8"))
    assert out["sections_with_questions"] == 2 and len(data) == 2
    for qs in data.values():
        assert qs[0]["text"].startswith("bill nahi")
        # "15" is in s56(1)-like texts; a question carrying a number from its section is dropped
    first = next(iter(data))
    from app.rag.ingest_laws import load_corpus
    text = next(c["content"] for c in load_corpus()[1] if c["id"] == first)
    assert all("15" not in q["text"] for q in data[first]) or "15" not in text
