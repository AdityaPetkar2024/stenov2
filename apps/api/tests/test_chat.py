from datetime import date
"""V2 step-by-step chat: login roles, language -> department -> one question at a time, inline RAG, read-back
correction, WhatsApp pack, filing, officer update pushed into the chat, ration department."""
from fastapi.testclient import TestClient

from app.main import app

citizen = TestClient(app)
tok = citizen.post("/auth/citizen", json={"phone": "+91 98450 12345", "name": "Ramesh"}).json()["token"]
citizen.headers["Authorization"] = f"Bearer {tok}"
officer = TestClient(app)
officer.headers["Authorization"] = "Bearer " + officer.post(
    "/auth/officer", json={"officer_id": "aee1", "pin": "test-pin"}).json()["token"]


def last(conv, sender="assistant"):
    return [m for m in conv["messages"] if m["sender"] == sender][-1]


def turn(cid, text=None, **choice):
    body = {"text": text} if text else {"choice": choice}
    r = citizen.post(f"/chat/{cid}/turn", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_login_roles():
    assert citizen.post("/auth/citizen", json={"phone": "12345"}).status_code == 422
    assert TestClient(app).post("/auth/officer", json={"officer_id": "x", "pin": "nope"}).status_code == 401
    assert TestClient(app).get("/admin/cases").status_code == 401
    assert citizen.get("/admin/cases").status_code == 401  # a citizen token is not an officer token
    assert officer.get("/admin/cases").status_code == 200


def test_hindi_disconnection_end_to_end_with_inline_rag_and_officer_update():
    conv = citizen.post("/chat/new", json={"language": "kn"}).json()
    cid = conv["id"]
    assert last(conv)["options"]["choices"][0]["kind"] == "language"
    conv = turn(cid, kind="language", value="hi", label="हिंदी")
    assert conv["language"] == "hi" and conv["intake_state"]["step"] == "department"
    conv = turn(cid, kind="department", value="electricity")
    assert conv["intake_state"]["step"] == "describe"
    conv = turn(cid, "line man मेरा fuse निकाल देता है लेकिन मैंने अपना bill भरा है, ऊपर वालों ने bill नहीं भरा")
    assert conv["card_id"] == "elec_disconnection_bescom_ka"
    assert conv["intake_state"]["asked"] == "account_id"
    # a rights question in the middle: answered inline, then the same question is asked again
    conv = turn(cid, "बिना नोटिस बिजली काट सकते हैं क्या?")
    kinds = [m["message_type"] for m in conv["messages"][-2:]]
    assert kinds == ["rag_answer", "intake"], kinds
    rag = conv["messages"][-2]
    assert rag["options"]["can_answer"] and rag["citations"][0]["section_ref"].startswith("Section 56")
    assert conv["intake_state"]["asked"] == "account_id"
    conv = turn(cid, "खाता 4812093384")
    assert conv["intake_state"]["asked"] == "disconnection_date"
    conv = turn(cid, "3 दिन पहले")
    assert conv["intake_state"]["asked"] == "notice_received"
    conv = turn(cid, kind="answer", value="no", label="नहीं")
    conv = turn(cid, kind="skip", value="skip")          # taluk
    assert conv["intake_state"]["step"] == "readback"
    # spoken correction during read-back, then yes
    conv = turn(cid, "नहीं, 4812093348")
    f = {x["field_key"]: x["field_value"] for x in conv["fields"]}
    assert f["account_id"] == "4812093348"
    assert "4 8 1 2 0 9 3 3 4 8" in last(conv)["content"]
    conv = turn(cid, "हाँ सही है")
    assert conv["intake_state"]["step"] == "done" and conv["status"] == "awaiting_consent"
    done = last(conv)
    assert done["options"]["actions"] == ["whatsapp", "file"] and done["options"]["claim_check_passed"]
    wa = citizen.get(f"/chat/{cid}/whatsapp").json()
    assert wa["url"].startswith("https://wa.me/?text=") and "4812093348" in wa["text"]
    conv = citizen.post(f"/chat/{cid}/file").json()
    assert conv["status"] == "submitted" and conv["docket_number"].startswith("BESCOM-")
    hist = citizen.get("/chat").json()
    assert hist[0]["id"] == cid and hist[0]["next_actor"] == "officer"
    # officer: no proof -> blocked; with proof -> resolved and pushed into the chat
    blocked = officer.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": "Checked and closed."}).json()
    assert not blocked["decision"]["allowed"]
    ok = officer.post(f"/admin/cases/{cid}/resolve", json={
        "resolution_note": f"Supply reconnected on {date.today():%d-%m-%Y}; the fuse was refitted and dues verified as paid.",
        "form": {"reason_found": "Disconnected by mistake during arrears drive", "notice_status": "no notice served",
                 "reconnected": "yes", "reconnected_at": f"{date.today():%Y-%m-%d} 00:01", "reference": "RC-5521"}}).json()
    assert ok["decision"]["allowed"], ok["decision"]
    assert ok["case"]["status"] == "resolved"
    conv = citizen.get(f"/chat/{cid}").json()
    upd = last(conv)
    assert upd["message_type"] == "status_update" and [c["value"] for c in upd["options"]["choices"]] == ["accept", "dispute"]
    assert conv["next_actor"] == "citizen"
    conv = turn(cid, kind="feedback", value="accept", label="स्वीकार")
    assert conv["status"] == "closed"


def test_kannada_ration_shortfall():
    cid = citizen.post("/chat/new", json={"language": "kn"}).json()["id"]
    turn(cid, "ಕನ್ನಡ")
    conv = turn(cid, "ರೇಷನ್")
    assert conv["department"] == "ration" and conv["card_id"] == "ration_pds_ka"
    conv = turn(cid, "ಈ ತಿಂಗಳು ಅಕ್ಕಿ ಕಡಿಮೆ ಕೊಟ್ಟರು")
    assert conv["intake_state"]["asked"] == "ration_card_number"
    turn(cid, "123456789012")
    conv = turn(cid, "ಐದು ಜನ")
    assert conv["intake_state"]["asked"] == "ration_card_type"
    turn(cid, kind="answer", value="phh")
    conv = turn(cid, "10 ಕೆಜಿ")
    while conv["intake_state"]["step"] == "fields":
        conv = turn(cid, kind="skip", value="skip")
    conv = turn(cid, "ಹೌದು")
    assert conv["intake_state"]["step"] == "done"
    flags = last(conv)["options"]["flags"]
    assert any("10 kg against an entitlement of 25 kg" in f for f in flags), flags
    conv = citizen.post(f"/chat/{cid}/file").json()
    assert conv["docket_number"].startswith("PDS-")


def test_itr_is_not_supported_yet_and_english_flow_asks_one_by_one():
    cid = citizen.post("/chat/new", json={"language": "en"}).json()["id"]
    turn(cid, "English")
    conv = turn(cid, "income tax")
    assert conv["intake_state"]["step"] == "department" and "coming soon" in last(conv)["content"]
    conv = turn(cid, "electricity")
    conv = turn(cid, "My bill came 8000 rupees, usually it is 900")
    assert conv["card_id"] == "elec_billing_bescom_ka"
    assert conv["intake_state"]["asked"] == "account_id"
    assert last(conv)["options"].get("photo")  # bill photo can be added any time


def test_other_citizen_cannot_open_my_chat():
    cid = citizen.post("/chat/new", json={"language": "en"}).json()["id"]
    other = TestClient(app)
    other.headers["Authorization"] = "Bearer " + other.post("/auth/citizen", json={"phone": "9000000001"}).json()["token"]
    assert other.get(f"/chat/{cid}").status_code == 403
    assert other.post(f"/cases/{cid}/approve").status_code == 403
    assert all(h["id"] != cid for h in other.get("/chat").json())


def test_answer_parsing_edges():
    from app.engine import answers as a
    assert a.parse_for_field("taluk", "हाँ सही है") is None      # yes is never a place
    assert a.yes_no("ಹೌದು") == "yes" and a.yes_no("ಇಲ್ಲ") == "no"
    assert a.parse_for_field("family_members", "ಐದು ಜನ") == "5"
    assert a.parse_for_field("account_id", "mera account 48120 93384 hai") == "4812093384"
    assert a.is_question("kitne din ka notice milna chahiye?") and not a.is_question("मेरा बिल 8000 आया है")


def test_questions_are_answered_in_chat_and_never_written_into_the_letter():
    cid = citizen.post("/chat/new", json={"language": "en"}).json()["id"]
    turn(cid, "English")
    turn(cid, "electricity")
    # mixed message: the fact goes to the complaint, the question is answered inline
    conv = turn(cid, "My power was disconnected without any notice. Can they do that?")
    types = [m["message_type"] for m in conv["messages"] if m["sender"] == "assistant"][-2:]
    assert types == ["rag_answer", "intake"], types
    assert conv["card_id"] == "elec_disconnection_bescom_ka"
    turn(cid, "account 4812093384")
    # a question in place of an answer: answered, then the same field is asked again
    conv = turn(cid, "how many days notice must BESCOM give?")
    assert conv["messages"][-2]["message_type"] == "rag_answer"
    asked = conv["intake_state"]["asked"]
    turn(cid, "2 days ago")
    while conv["intake_state"]["step"] == "fields":
        conv = turn(cid, kind="skip", value="skip")
    conv = turn(cid, "yes")
    assert conv["intake_state"]["step"] == "done", asked
    # after the summary, a question is answered and the letter is unchanged
    before = citizen.get(f"/chat/{cid}/whatsapp").json()["text"]
    conv = turn(cid, "mujhe kitna fine bharna padega agar maine late bill bhara toh")
    assert last(conv)["message_type"] == "rag_answer"
    after = citizen.get(f"/chat/{cid}/whatsapp").json()["text"]
    assert after == before and "fine" not in after.lower() and "can they" not in after.lower()
    # once filed, questions are still answered (not a "waiting" reply)
    citizen.post(f"/chat/{cid}/file")
    conv = turn(cid, "mujhe kitna fine bharna padega agar maine late bill bhara toh")
    assert last(conv)["message_type"] == "rag_answer"


def test_intent_split():
    from app.engine.intent import split
    assert split("mujhe kitna fine bharna padega agar maine late bill bhara toh") == (
        "", "mujhe kitna fine bharna padega agar maine late bill bhara toh")
    assert split("ಬಿಲ್ 8000 ಬಂದಿದೆ. ಇದಕ್ಕೆ ದಂಡ ಕಟ್ಟಬೇಕಾ?") == ("ಬಿಲ್ 8000 ಬಂದಿದೆ.", "ಇದಕ್ಕೆ ದಂಡ ಕಟ್ಟಬೇಕಾ?")
    assert split("mera bill 8000 aaya hai")[1] == ""
    assert split("3 din pehle", asked_field="disconnection_date") == ("3 din pehle", "")
