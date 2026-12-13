"""Master prompt acceptance run, tests A-H, as one Kannada citizen's ration complaint from first word to closure,
plus the Phase 5 security checks. A: role separation, B: citizen's language throughout, C: issue-specific intake
and number validation, D: lifecycle, E: issue-specific resolution (generic apology refused), F: department
isolation, G: stored documents and PDF, H: full status history kept."""
from fastapi.testclient import TestClient

from app import config
from app.main import app

config.DEPARTMENT_PINS.update({"electricity": "elec-pin", "ration": "ration-pin"})


def login(**body):
    c = TestClient(app)
    r = c.post("/auth/officer", json=body) if body.get("officer_id") else c.post("/auth/citizen", json=body)
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    return c


def test_A_to_H_kannada_ration_complaint():
    me = login(phone="9000909090", name="Savitha")
    food = login(officer_id="fcs-e2e", pin="ration-pin", department="ration")
    bescom = login(officer_id="aee-e2e", pin="elec-pin", department="electricity")

    def turn(cid, text=None, **choice):
        r = me.post(f"/chat/{cid}/turn", json={"text": text} if text else {"choice": choice})
        assert r.status_code == 200, r.text
        return r.json()

    # A: each role only on its own side
    assert food.get("/me/grievances").status_code == 401 and me.get("/admin/cases").status_code == 401

    # C: issue-specific intake in Kannada; a short ration card number is refused with the expected length
    cid = me.post("/chat/new", json={"language": "kn", "language_chosen": True}).json()["id"]
    turn(cid, kind="department", value="ration")
    conv = turn(cid, "ಈ ತಿಂಗಳು ಅಕ್ಕಿ ಕಡಿಮೆ ಕೊಟ್ಟರು")
    assert conv["card_id"] == "ration_pds_ka" and conv["intake_state"]["asked"] == "ration_card_number"
    conv = turn(cid, "12345")
    assert conv["intake_state"]["asked"] == "ration_card_number"  # asked again
    turn(cid, "123456789012")
    turn(cid, "ಐದು ಜನ")
    turn(cid, kind="answer", value="phh")
    conv = turn(cid, "10 ಕೆಜಿ")
    while conv["intake_state"]["step"] == "fields":
        conv = turn(cid, kind="skip", value="skip")
    conv = turn(cid, "ಹೌದು")
    assert conv["intake_state"]["step"] == "done"
    conv = me.post(f"/chat/{cid}/file").json()
    assert conv["status"] == "submitted" and conv["docket_number"]

    # A: the officer can't file, speak or accept on the citizen's behalf
    assert food.post(f"/chat/{cid}/turn", json={"text": "accept"}).status_code == 403
    assert food.post(f"/cases/{cid}/feedback", json={"decision": "accept"}).status_code == 403

    # F: the electricity desk can't see or act on it; the food desk can
    assert bescom.get(f"/admin/cases/{cid}").status_code == 403
    assert cid not in {c["id"] for c in bescom.get("/admin/cases").json()}
    assert food.get(f"/admin/cases/{cid}").status_code == 200

    # D: lifecycle, with an illegal jump refused
    assert food.post(f"/admin/cases/{cid}/action", json={"action": "close"}).status_code in (409, 422)
    assert food.post(f"/admin/cases/{cid}/action", json={"action": "review"}).status_code == 200
    assert food.post(f"/admin/cases/{cid}/action", json={"action": "take"}).status_code == 200

    # E: a generic apology is refused; the issue-specific form is required
    bad = food.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": "Sorry for the inconvenience, we will look into it soon."}).json()
    assert not bad["decision"]["allowed"]
    form = {"issue_investigated": "Checked the shop's stock register and the e-PoS log for this card",
            "action_taken": "Dealer told to supply the balance rice; warning notice issued to the shop",
            "outcome": "balance supplied", "quantity_kg": "15", "reference": "FCS-ACT-2026-31"}
    ok = food.post(f"/admin/cases/{cid}/resolve", json={
        "resolution_note": "Balance 15 kg rice supplied to the card holder on 12-12-2026 after checking the stock register.",
        "form": form}).json()
    if not ok["decision"]["allowed"]:  # the ration form's choice wording, read from the server
        opts = next(f for f in food.get(f"/admin/cases/{cid}").json()["resolution_form"] if f["key"] == "outcome")["options"]
        form["outcome"] = opts[0]
        ok = food.post(f"/admin/cases/{cid}/resolve", json={
            "resolution_note": "Balance 15 kg rice supplied to the card holder on 12-12-2026 after checking the stock register.",
            "form": form}).json()
    assert ok["decision"]["allowed"], ok["decision"]

    # B: the update reaches the citizen in Kannada, in the chat and in notifications
    note = me.get("/me/notifications").json()[0]
    assert note["case_id"] == cid and note["status"] == "resolved"
    assert any("ಀ" <= ch <= "೿" for ch in note["text"])  # Kannada script

    # follow-up question about this complaint is answered from its record
    m = turn(cid, "ನನ್ನ ದೂರಿನ ಸ್ಥಿತಿ ಏನು?")["messages"][-1]
    assert m["message_type"] == "status_update" and conv["docket_number"] in m["content"]

    # citizen accepts: closed
    assert me.post(f"/cases/{cid}/feedback", json={"decision": "accept"}).json()["status"] == "closed"

    # G: stored letter (English official + Kannada copy) and resolution notice, PDFs render
    docs = me.get(f"/cases/{cid}/documents").json()
    kinds = {(d["doc_type"], d["language"]) for d in docs}
    assert {("complaint_letter", "en"), ("complaint_letter", "kn"), ("resolution_notice", "kn")} <= kinds
    for d in docs:
        assert me.get(f"/documents/{d['id']}/pdf").content[:4] == b"%PDF"

    # H: every step is in the history, in order, and My Grievances shows it
    g = next(x for x in me.get("/me/grievances").json() if x["id"] == cid)
    steps = [h["to"] for h in g["history"]]
    for want in ("submitted", "under_review", "in_progress", "resolved", "closed"):
        assert want in steps
    assert steps.index("submitted") < steps.index("under_review") < steps.index("resolved") < steps.index("closed")


def test_security_pin_lockout_upload_limit_and_headers():
    c = TestClient(app)
    for _ in range(5):
        assert c.post("/auth/officer", json={"officer_id": "guesser", "pin": "0000", "department": "ration"}).status_code == 401
    assert c.post("/auth/officer", json={"officer_id": "guesser", "pin": "ration-pin", "department": "ration"}).status_code == 429
    assert c.post("/auth/officer", json={"officer_id": "honest", "pin": "ration-pin", "department": "ration"}).status_code == 200
    r = c.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    me = login(phone="9000919191", name="Arun")
    cid = me.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    big = b"\0" * (config.MAX_PHOTO_BYTES + 1)
    r = me.post(f"/chat/{cid}/photo", files={"photo": ("bill.jpg", big, "image/jpeg")})
    assert r.status_code == 413, r.status_code
