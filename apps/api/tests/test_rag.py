from app.rag import pipeline, rag_verifier

TOP = [{"chunk_id": "elec_act_2003_s56_1", "section_ref": "Section 56(1)", "doc_title": "The Electricity Act, 2003",
        "content": "the licensee may, after giving not less than fifteen clear days’ notice in writing, to such person"}]


def test_verifier_accepts_verbatim():
    r = rag_verifier.verify({"can_answer": True, "claims": [{"chunk_id": "elec_act_2003_s56_1", "section_ref": "Section 56(1)",
        "statement_en": "They must give 15 clear days notice", "statement_user_lang": "x",
        "verbatim_quote": "after giving not less than fifteen clear days’ notice in writing"}]}, TOP)
    assert r["can_answer"] and len(r["claims"]) == 1


def test_verifier_rejects_paraphrase_wrong_chunk_and_invented_number():
    bad = [
        {"chunk_id": "elec_act_2003_s56_1", "section_ref": "s", "statement_en": "x", "statement_user_lang": "x",
         "verbatim_quote": "they must give two weeks notice before cutting"},
        {"chunk_id": "made_up_chunk", "section_ref": "s", "statement_en": "x", "statement_user_lang": "x",
         "verbatim_quote": "after giving not less than fifteen clear days"},
        {"chunk_id": "elec_act_2003_s56_1", "section_ref": "s", "statement_en": "You get 30 days", "statement_user_lang": "x",
         "verbatim_quote": "after giving not less than fifteen clear days’ notice"},
    ]
    r = rag_verifier.verify({"can_answer": True, "claims": bad}, TOP)
    assert not r["can_answer"] and len(r["dropped_claims"]) == 3


def test_pipeline_refuses_out_of_domain_and_cites_in_domain():
    assert not pipeline.ask("Who won the IPL final?", "en")["can_answer"]
    r = pipeline.ask("Can BESCOM disconnect my power without giving notice?", "en")
    assert r["can_answer"] and all(c["verified"] for c in r["claims"])
    assert any(c["chunk_id"].startswith("elec_act_2003_s56") or c["chunk_id"].startswith("kerc_supply_code") for c in r["claims"])


def test_scope_gates_refuse_instead_of_quoting_a_neighbour():
    for q, reason in [("How do I pay my mobile phone bill online?", "out_of_domain"),
                      ("How do I file an RTI application with BESCOM?", "not_in_corpus"),
                      ("What is the punishment for electricity theft under section 135?", "not_in_corpus")]:
        r = pipeline.ask(q, "en")
        assert not r["can_answer"] and r["refusal_reason"] == reason, q


def test_quote_carries_the_rule_not_just_the_topic():
    r = pipeline.ask("BESCOM cut my line without any warning, is that ok?", "en")
    assert r["can_answer"]
    assert any("fifteen clear days" in c["verbatim_quote"] for c in r["claims"])


def test_answers_in_the_language_the_citizen_used():
    assert pipeline.ask("ಬಿಲ್ ಕಟ್ಟದಿದ್ದರೆ ಕರೆಂಟ್ ಕಟ್ ಮಾಡುವ ಮೊದಲು ಎಷ್ಟು ದಿನ ನೋಟಿಸ್ ಕೊಡಬೇಕು?", "en")["language"] == "kn"
    assert pipeline.ask("बिल नहीं भरा तो बिजली काटने से पहले कितने दिन का नोटिस चाहिए?", "en")["language"] == "hi"
    assert pipeline.ask("bijli ka bill nahi bhara toh kitne din mein connection kaat sakte hain", "en")["language"] == "hi"
    assert pipeline.ask("Can BESCOM disconnect my power without notice?", "kn")["language"] == "kn"
