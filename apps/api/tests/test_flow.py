from fastapi.testclient import TestClient

from app.main import app

c = TestClient(app)
c.headers['Authorization'] = 'Bearer ' + c.post('/auth/officer', json={'officer_id': 'aee1', 'pin': 'test-pin'}).json()['token']


def _make_case():
    r = c.post("/cases", json={"language": "kn", "text": "My BESCOM account 4812093384 bill came 420 rupees, usually 700 rupees. Bill date 28-11-2026 due date 05-12-2026", "taluk": "Doddaballapur"})
    assert r.status_code == 200, r.text
    return r.json()


def test_full_text_loop():
    case = _make_case()
    cid = case["id"]
    f = {x["field_key"]: x["field_value"] for x in case["fields"]}
    assert f["account_id"] == "4812093384" and f["disputed_amount"] == "420"
    r = c.post(f"/cases/{cid}/fields/correct", json={"utterance": "No, 4,200 rupees, not 420"}).json()
    assert r["correction"]["new"] == "4200"
    d = c.post(f"/cases/{cid}/draft").json()
    assert d["draft"]["claim_check"]["passed"], d["draft"]["claim_check"]
    assert {x["code"] for x in d["audit"]["flags"]} == {"high_bill_discrepancy", "due_date_violation_15d"}
    a = c.post(f"/cases/{cid}/approve").json()
    assert a["status"] == "submitted" and a["docket_number"].startswith("BESCOM-")
    assert any(x["id"] == cid for x in c.get("/admin/cases").json())
    blocked = c.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": "Checked and closed."}).json()
    assert blocked["decision"]["allowed"] is False
    ok = c.post(f"/admin/cases/{cid}/resolve", json={
        "resolution_note": "Meter re-read on 12-12-2026; earlier reading was estimated. Bill revised to Rs 710. New due date set 15 days from the revised bill.",
        "form": {"discrepancy_checked": "Bill of Rs 4200 against usual Rs 700; reading compared with last 6 months",
                 "verification": "meter re-read", "outcome": "bill corrected", "revised_amount": "710",
                 "revised_bill_ref": "RB-77120", "reference": "INSP-4410"}}).json()
    assert ok["decision"]["allowed"], ok
    assert ok["case"]["status"] == "resolved" and ok["case"]["next_actor"] == "citizen"
    assert "710" in ok["case"]["voice_update_text"]
    ra = c.get(f"/cases/{cid}/read-aloud").json()
    assert "710" in ra["text"]
    fb = c.post(f"/cases/{cid}/feedback", json={"decision": "dispute"}).json()
    assert fb["status"] == "reopened"
    assert any(x["id"] == cid for x in c.get("/admin/cases", params={"scope": "new"}).json())


def test_demo_clock_escalates():
    cid = _make_case()["id"]
    c.post(f"/cases/{cid}/draft")
    c.post(f"/cases/{cid}/approve")
    r = c.post(f"/admin/cases/{cid}/demo-clock", json={"days": 16}).json()
    assert r["status"] == "escalated"
    assert any(e["event_source"] == "demo_simulation" for e in r["events"])
