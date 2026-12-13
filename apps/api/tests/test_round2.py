"""Round 2: photo flow, no repeated questions, location check, central admin with location filter."""
from fastapi.testclient import TestClient

from app.engine import locations
from app.main import app
from app.services import sarvam_vision

citizen = TestClient(app)
citizen.headers["Authorization"] = "Bearer " + citizen.post(
    "/auth/citizen", json={"phone": "9000011111", "name": "Meena"}).json()["token"]
officer = TestClient(app)
officer.headers["Authorization"] = "Bearer " + officer.post(
    "/auth/officer", json={"officer_id": "aee9", "pin": "test-pin"}).json()["token"]


def last(conv):
    return [m for m in conv["messages"] if m["sender"] == "assistant"][-1]


def turn(cid, text=None, **choice):
    r = citizen.post(f"/chat/{cid}/turn", json={"text": text} if text else {"choice": choice})
    assert r.status_code == 200, r.text
    return r.json()


def start_billing():
    cid = citizen.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    turn(cid, kind="department", value="electricity")
    return cid, turn(cid, "My bill came 8000 rupees, usually it is 900")


def test_location_checked_against_working_area():
    assert locations.check("Koramangala 5th Block")["ok"]
    assert locations.check("ಜಯನಗರ")["value"] == "Jayanagar"
    assert locations.check("Tumkur")["district"] == "Tumakuru"
    assert locations.check("Mysuru", "electricity")["reason"] == "outside_bescom"
    assert locations.check("Mysuru", "ration")["ok"]
    assert locations.check("Chennai", "ration")["reason"] == "outside_karnataka"
    assert not locations.check("main road")["ok"]


def test_bad_location_is_not_saved_and_is_asked_again_politely():
    cid, conv = start_billing()
    for _ in range(10):
        if conv["intake_state"].get("asked") == "taluk":
            break
        conv = turn(cid, {"account_id": "4812093348", "consumer_name": "Meena"}.get(conv["intake_state"]["asked"], "skip"))
    assert conv["intake_state"]["asked"] == "taluk"
    conv = turn(cid, "Mysuru")
    assert "outside BESCOM" in last(conv)["content"] and conv["intake_state"]["asked"] == "taluk"
    conv = turn(cid, "near the temple")
    assert "could not find" in last(conv)["content"]
    assert "taluk" not in {f["field_key"] for f in conv["fields"]}
    conv = turn(cid, "HSR Layout sector 2")
    assert {f["field_key"]: f["field_value"] for f in conv["fields"]}["taluk"] == "HSR Layout sector 2"
    assert conv["intake_state"].get("asked") != "taluk"


def test_answered_fields_are_never_asked_again():
    cid, conv = start_billing()
    asked = []
    for _ in range(14):
        st = conv["intake_state"]
        if st["step"] != "fields":
            break
        asked.append(st["asked"])
        conv = turn(cid, {"account_id": "4812093348", "consumer_name": "Meena", "taluk": "Jayanagar",
                          "bill_date": "02-11-2026", "due_date": "16-11-2026"}.get(st["asked"], "skip"))
    assert len(asked) == len(set(asked)), asked


def test_rights_question_at_department_step_is_answered_not_taken_as_the_choice():
    cid = citizen.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    conv = turn(cid, "Can BESCOM disconnect my power without notice?")
    kinds = [m["message_type"] for m in conv["messages"] if m["sender"] == "assistant"][-2:]
    assert kinds[0] == "rag_answer"
    assert conv["intake_state"]["step"] == "department"


def test_photo_reports_what_was_read_and_does_not_reask(monkeypatch):
    cid, conv = start_billing()
    monkeypatch.setattr(sarvam_vision, "extract_bill", lambda *a, **k: {
        "fields": {"account_id": "RR No 4812093348", "bill_date": "02-NOV-2026", "taluk": "Koramangala"},
        "engine": "test"})
    conv = citizen.post(f"/chat/{cid}/photo", files={"photo": ("bill.jpg", b"\xff\xd8fake", "image/jpeg")}).json()
    f = {x["field_key"]: x["field_value"] for x in conv["fields"]}
    assert f["account_id"] == "4812093348" and f["bill_date"] == "2026-11-02" and f["taluk"] == "Koramangala"
    msg = last(conv)["content"]
    assert "I read your bill photo" in msg and "4812093348" in msg
    assert "photo" not in last(conv)["options"] and "camera" not in msg.split(".")[-2]
    assert conv["intake_state"].get("asked") not in ("account_id", "bill_date", "taluk")


def test_unreadable_photo_says_so(monkeypatch):
    cid, conv = start_billing()
    monkeypatch.setattr(sarvam_vision, "extract_bill", lambda *a, **k: {"fields": {}, "engine": "none"})
    conv = citizen.post(f"/chat/{cid}/photo", files={"photo": ("bill.jpg", b"\xff\xd8fake", "image/jpeg")}).json()
    assert "could not read" in last(conv)["content"]
    assert "bill_photo" not in conv["missing_evidence"]


def test_admin_is_central_with_location_filter():
    cid, _ = start_billing()
    citizen.post(f"/chat/{cid}/turn", json={"text": "skip"})
    from app.store import get_store
    get_store().upsert_field(cid, "taluk", "Whitefield", "typed")
    allc = officer.get("/admin/cases").json()
    row = next(c for c in allc if c["id"] == cid)
    assert row["stage"] == "drafting" and row["department"] == "electricity" and "E-4" in (row["office"] or "")
    by_loc = officer.get("/admin/cases", params={"location": "whitefield"}).json()
    assert cid in {c["id"] for c in by_loc} and all("whitefield" in (c["location"] + (c["office"] or "")).lower() for c in by_loc)
    assert cid not in {c["id"] for c in officer.get("/admin/cases", params={"location": "jayanagar"}).json()}
    assert cid not in {c["id"] for c in officer.get("/admin/cases", params={"department": "ration"}).json()}
    assert cid not in {c["id"] for c in officer.get("/admin/cases", params={"scope": "filed"}).json()}
    fac = officer.get("/admin/facets").json()
    assert fac["departments"]["electricity"] >= 1 and any(l["label"] == "Whitefield" for l in fac["locations"])


def test_hindi_transcript_regression(monkeypatch):
    """The reported chat: RR number with letters, average bill read back as an account number, Hindi place name."""
    cid = citizen.post("/chat/new", json={"language": "hi", "language_chosen": True}).json()["id"]
    turn(cid, kind="department", value="electricity")
    turn(cid, "bill बहुत ज़्यादा आया है।")
    monkeypatch.setattr(sarvam_vision, "extract_bill", lambda *a, **k: {"engine": "test", "fields": {
        "account_id": "MS6SH52309", "disputed_amount": "2304", "previous_avg_amount": "154.67",
        "bill_date": "02/11/2026", "due_date": "18/11/2026"}})
    conv = citizen.post(f"/chat/{cid}/photo", files={"photo": ("bill.jpg", b"\xff\xd8x", "image/jpeg")}).json()
    f = {x["field_key"]: x["field_value"] for x in conv["fields"]}
    assert f["account_id"] == "MS6SH52309" and f["previous_avg_amount"] == "154.67"
    assert "MS6SH52309" in last(conv)["content"] and "2026-11-02" in last(conv)["content"]
    assert conv["intake_state"]["asked"] == "taluk"
    conv = turn(cid, "मैं bank.")
    assert "नहीं मिला" in last(conv)["content"]
    conv = turn(cid, "गोपीनगर।")
    assert "बेंगलुरु में है" in last(conv)["content"]          # not on the list: asks, does not reject
    conv = turn(cid, "हाँ")
    f = {x["field_key"]: x["field_value"] for x in conv["fields"]}
    assert f["taluk"] == "Gopinagar, Bengaluru"
    seen = []
    for _ in range(8):
        st = conv["intake_state"]
        if st["step"] == "fields":
            conv = turn(cid, kind="skip", value="skip"); continue
        if st["step"] != "readback":
            break
        seen.append((st["readback"], last(conv)["content"]))
        conv = turn(cid, "हाँ")
    keys = [k for k, _ in seen]
    assert keys == ["account_id", "disputed_amount", "previous_avg_amount"], keys
    assert "M S 6 S H 5 2 3 0 9" in seen[0][1]
    assert "154.67" in seen[2][1] and "खाता" not in seen[2][1]   # the average is read as an amount, not an account
    assert conv["intake_state"]["step"] == "done"
    letter = citizen.get(f"/chat/{cid}/letter").json()
    assert letter["claim_check"]["passed"] and "MS6SH52309" in letter["letter"]["subject"]


def test_real_photo_is_read_on_device():
    """No mocks: a bill image goes through the photo endpoint and the on-device OCR reads it."""
    from pathlib import Path
    import pytest
    from app.services import local_ocr
    img = Path(__file__).parent / "fixtures" / "bill_sample.jpg"
    if not local_ocr.available() or not img.exists():
        pytest.skip("on-device OCR not installed")
    cid = citizen.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    turn(cid, kind="department", value="electricity")
    turn(cid, "My electricity bill is too high")
    conv = citizen.post(f"/chat/{cid}/photo", files={"photo": ("bill.jpg", img.read_bytes(), "image/jpeg")}).json()
    f = {x["field_key"]: x["field_value"] for x in conv["fields"]}
    assert f["account_id"] == "4812093348" and f["disputed_amount"].startswith("2304")
    assert f["bill_date"] == "2026-11-02" and f["due_date"] == "2026-11-18" and f["taluk"] == "Koramangala"
    assert "4812093348" in last(conv)["content"]


def test_admin_desk_v14_sla_search_sort_csv_conversation():
    from app.store import get_store
    s = get_store()
    cid, _ = start_billing()
    s.upsert_field(cid, "taluk", "Whitefield", "typed")
    s.upsert_field(cid, "consumer_name", "Kavya Rao", "typed")
    s.upsert_field(cid, "disputed_amount", "99999", "typed")
    s.update_case(cid, {"status": "submitted", "docket_number": "STN-V14-0001", "clock_offset_days": 40})
    s.add_event(cid, "filed_pilot_govops", "steno", {"docket_number": "STN-V14-0001"})
    row = next(c for c in officer.get("/admin/cases").json() if c["id"] == cid)
    assert row["overdue"] and row["sla_days_left"] < 0 and row["citizen_name"] == "Kavya Rao"
    assert "_phone" not in row and "_f" not in row and row["phone_masked"].startswith("******")
    assert [c["id"] for c in officer.get("/admin/cases", params={"q": "kavya"}).json()] == [cid]
    assert cid in {c["id"] for c in officer.get("/admin/cases", params={"q": "STN-V14"}).json()}
    assert cid in {c["id"] for c in officer.get("/admin/cases", params={"scope": "overdue"}).json()}
    assert officer.get("/admin/cases", params={"sort": "amount"}).json()[0]["id"] == cid
    assert officer.get("/admin/cases", params={"sort": "sla"}).json()[0]["id"] == cid
    k = officer.get("/admin/facets").json()["kpis"]
    assert k["overdue"] >= 1 and k["new"] >= 1 and k["pending"] >= 1
    csv = officer.get("/admin/export.csv", params={"q": "kavya"})
    assert csv.status_code == 200 and "STN-V14-0001" in csv.text and "Kavya Rao" in csv.text
    d = officer.get(f"/admin/cases/{cid}").json()
    assert d["messages"] and d["messages"][0]["role"] and "_phone" not in d
    assert officer.get(f"/chat/{cid}/letter").status_code == 200  # officer can open the formal letter
    assert citizen.get("/admin/export.csv").status_code in (401, 403)


def test_account_number_length_is_checked():
    from app.engine.answers import check_id
    assert check_id("account_id", "4812093348") is None and check_id("account_id", "MS6SH52309") is None
    assert check_id("account_id", "52309")["kind"] == "short" and check_id("account_id", "481209334812")["kind"] == "long"
    cid, _ = start_billing()
    conv = None
    for _ in range(6):  # walk to the account question
        st = citizen.get(f"/chat/{cid}").json()["intake_state"]
        if st.get("asked") == "account_id":
            break
        conv = turn(cid, "skip")
    conv = turn(cid, "my account number is 481209")
    last = conv["messages"][-1]["content"]
    assert "6" in last and "10" in last, last
    from app.routers.common import fields_dict
    assert "account_id" not in fields_dict(cid)
    turn(cid, "4812093348")
    assert fields_dict(cid).get("account_id") == "4812093348"


def test_stt_retries_with_simpler_options(monkeypatch):
    import sys, types
    from app import config
    from app.services import sarvam_stt
    calls = []

    class FakeSTT:
        def transcribe(self, **kw):
            calls.append(kw)
            if kw.get("mode") == "codemix":
                raise ValueError("input_audio_codec not supported")
            return types.SimpleNamespace(transcript="ನಮಸ್ಕಾರ", language_code="kn-IN")

    fake = types.ModuleType("sarvamai")
    fake.SarvamAI = lambda **k: types.SimpleNamespace(speech_to_text=FakeSTT())
    monkeypatch.setitem(sys.modules, "sarvamai", fake)
    monkeypatch.setattr(config, "SARVAM_API_KEY", "test")
    r = sarvam_stt.transcribe(b"x" * 4000, "clip.webm", "kn", "audio/webm;codecs=opus")
    assert r["transcript"] == "ನಮಸ್ಕಾರ" and len(calls) == 2
    assert calls[0]["file"][2] == "audio/webm" and calls[0]["input_audio_codec"] == "webm"
    assert sarvam_stt._codec("clip.webm", "audio/mp4") == "mp4"
    import pytest
    with pytest.raises(RuntimeError, match="too short"):
        sarvam_stt.transcribe(b"x" * 100, "clip.webm", "kn")
