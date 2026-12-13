import datetime as _dt
TODAY_DMY = _dt.date.today().strftime("%d-%m-%Y")
TODAY_YMD = _dt.date.today().isoformat()
"""Master prompt Phase 1: lifecycle (Test D, H), issue-specific resolution (Test E), department isolation (Test F)."""
import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app

config.DEPARTMENT_PINS.update({"electricity": "elec-pin", "ration": "ration-pin"})


def client(**login):
    c = TestClient(app)
    r = c.post("/auth/officer", json=login) if login.get("officer_id") else c.post("/auth/citizen", json=login)
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    return c


central = client(officer_id="dc-central", pin="test-pin", department="all")
bescom = client(officer_id="aee-bescom", pin="elec-pin", department="electricity")
food = client(officer_id="fcs-officer", pin="ration-pin", department="ration")
pub = TestClient(app)


def filed(text):
    r = pub.post("/cases", json={"language": "en", "text": text}).json()
    cid = r["id"]
    pub.post(f"/cases/{cid}/draft")
    assert pub.post(f"/cases/{cid}/approve").json()["status"] == "submitted"
    return cid


def outage():
    return filed("No power for two days in my house, account 7712345678")


citizen = client(phone="9000022222", name="Lakshmi")


def ration():
    """A ration complaint started in the chat (the department is picked there), then filed."""
    from app.store import get_store
    cid = citizen.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    citizen.post(f"/chat/{cid}/turn", json={"choice": {"kind": "department", "value": "ration"}})
    citizen.post(f"/chat/{cid}/turn", json={"text": "The shop gave only 5 kg rice instead of 10 kg this month"})
    c = get_store().get_case(cid)
    assert c["card_id"] == "ration_pds_ka"
    get_store().update_case(cid, {"status": "submitted", "docket_number": "FCS-TEST-1"})
    return cid


OUTAGE_FORM = {"cause": "Transformer fuse blown", "action_taken": "Crew replaced the HT fuse at the area transformer",
               "supply_restored": "yes", "restored_at": f"{TODAY_YMD} 16:00", "reference": "TR-0912"}
NOTE = f"Transformer fuse replaced at 4 pm on {TODAY_DMY} and supply restored; checked at the premises."


def test_department_pin_decides_not_the_dropdown():
    assert pub.post("/auth/officer", json={"officer_id": "x", "pin": "elec-pin", "department": "ration"}).status_code == 401
    assert pub.post("/auth/officer", json={"officer_id": "x", "pin": "elec-pin", "department": "all"}).status_code == 401
    r = pub.post("/auth/officer", json={"officer_id": "x", "pin": "test-pin", "department": "ration"}).json()
    assert r["department"] == "ration"  # the central PIN may open any department
    assert "electricity" in pub.get("/health").json()["providers"]["officer_departments"]


def test_F_department_isolation():
    e, r = outage(), ration()
    assert bescom.get(f"/admin/cases/{r}").status_code == 403
    assert bescom.post(f"/admin/cases/{r}/resolve", json={"resolution_note": NOTE, "form": OUTAGE_FORM}).status_code == 403
    assert bescom.post(f"/admin/cases/{r}/action", json={"action": "take"}).status_code == 403
    assert bescom.get(f"/chat/{r}/letter").status_code == 403
    ids = {c["id"] for c in bescom.get("/admin/cases", params={"department": "ration"}).json()}
    assert r not in ids and e in ids  # the token's department wins over the request's filter
    assert all(c["department"] == "electricity" for c in bescom.get("/admin/cases").json())
    assert food.get(f"/admin/cases/{r}").status_code == 200 and food.get(f"/admin/cases/{e}").status_code == 403
    assert bescom.get("/admin/facets").json()["department"] == "electricity"
    assert central.get(f"/admin/cases/{r}").status_code == 200


def test_E_issue_specific_validation():
    cid = outage()
    d = bescom.get(f"/admin/cases/{cid}").json()
    assert [f["key"] for f in d["resolution_form"]][:3] == ["cause", "action_taken", "supply_restored"]
    assert not any(f["key"] == "revised_amount" for f in d["resolution_form"])  # an outage never needs a revised bill
    generic = bescom.post(f"/admin/cases/{cid}/resolve", json={
        "resolution_note": "Sorry for the issue which you faced. We will make sure that we solve your issue within 2 hours.",
        "form": OUTAGE_FORM}).json()["decision"]
    assert not generic["allowed"] and not generic["checklist"]["not_mechanical_boilerplate"]
    not_restored = bescom.post(f"/admin/cases/{cid}/resolve", json={
        "resolution_note": NOTE, "form": {**OUTAGE_FORM, "supply_restored": "no"}, "dry_run": True}).json()["decision"]
    assert "supply_restored" in not_restored["field_errors"]
    missing = bescom.post(f"/admin/cases/{cid}/resolve", json={
        "resolution_note": NOTE, "form": {"cause": "fuse"}, "dry_run": True}).json()["decision"]
    assert {"action_taken", "restored_at", "reference"} <= set(missing["field_errors"])
    future = bescom.post(f"/admin/cases/{cid}/resolve", json={
        "resolution_note": NOTE, "form": {**OUTAGE_FORM, "restored_at": "2030-01-01"}, "dry_run": True}).json()["decision"]
    assert "restored_at" in future["field_errors"]
    ok = bescom.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": NOTE, "form": OUTAGE_FORM}).json()
    assert ok["decision"]["allowed"], ok["decision"]
    # billing: 'bill found correct' needs the explanation, not a revised amount
    from app.engine import resolution_forms as RF
    errs = RF.validate("elec_billing_bescom_ka", {"discrepancy_checked": "Compared readings for six months closely",
                                                  "verification": "meter re-read", "outcome": "bill found correct",
                                                  "reference": "INSP-1"})
    assert set(errs) == {"why_correct"}
    errs = RF.validate("elec_billing_bescom_ka", {"discrepancy_checked": "Compared readings for six months closely",
                                                  "verification": "meter re-read", "outcome": "bill corrected",
                                                  "reference": "INSP-1"}, disputed_amount="4200")
    assert set(errs) == {"revised_amount", "revised_bill_ref"}
    errs = RF.validate("ration_pds_ka", {"issue_investigated": "Short supply at FPS 112", "action_taken": "Balance 5 kg rice issued at FPS 112",
                                         "outcome": "ration supplied", "reference": "FCS/112/88"})
    assert set(errs) == {"quantity_kg"}


def test_D_and_H_lifecycle_moves_through_every_section():
    cid = outage()
    sec = lambda s: {c["id"] for c in bescom.get("/admin/cases", params={"scope": s}).json()}
    pending0 = bescom.get("/admin/facets").json()["kpis"]["pending"]
    assert cid in sec("new")
    assert bescom.post(f"/admin/cases/{cid}/action", json={"action": "review"}).json()["status"] == "under_review"
    assert cid in sec("under_review") and cid not in sec("new")
    d = bescom.post(f"/admin/cases/{cid}/action", json={"action": "take"}).json()
    assert d["status"] == "in_progress" and d["assigned_to"] == "aee-bescom"
    assert bescom.post(f"/admin/cases/{cid}/action", json={"action": "request_info", "note": "short"}).status_code == 422
    d = bescom.post(f"/admin/cases/{cid}/action", json={"action": "request_info",
                                                        "note": "Is the whole street without power, or only your house?"}).json()
    assert d["status"] == "awaiting_info" and cid in sec("awaiting_info")
    # the citizen answers in the chat -> back to the officer
    from app.routers.chat import process
    process(cid, "Only my house, the neighbours have power")
    assert bescom.get(f"/admin/cases/{cid}").json()["status"] == "in_progress"
    ok = bescom.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": NOTE, "form": OUTAGE_FORM}).json()
    assert ok["decision"]["allowed"] and ok["case"]["status"] == "resolved"
    assert cid in sec("resolved") and cid not in sec("pending")
    assert bescom.get("/admin/facets").json()["kpis"]["pending"] == pending0 - 1
    assert bescom.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": NOTE, "form": OUTAGE_FORM}).status_code == 409
    # citizen accepts -> closed; history has every step
    assert pub.post(f"/cases/{cid}/feedback", json={"decision": "accept"}).json()["status"] == "closed"
    assert cid in sec("closed")
    h = bescom.get(f"/admin/cases/{cid}").json()["history"]
    assert [x["to"] for x in h] == ["submitted", "under_review", "in_progress", "awaiting_info", "in_progress", "resolved", "closed"]
    assert h[2]["by"] == "aee-bescom"
    msgs = [m["content"] for m in pub.get(f"/cases/{cid}").json().get("messages", [])] or []
    # the citizen's chat got the officer's question, the update and the closing
    from app.store import get_store
    texts = " ".join(m["content"] for m in get_store().list_messages(cid))
    assert "neighbours" in texts and "restored" in texts.lower()


def test_dispute_reopens_and_reject_needs_reason():
    cid = outage()
    bescom.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": NOTE, "form": OUTAGE_FORM})
    assert pub.post(f"/cases/{cid}/feedback", json={"decision": "dispute", "reason": "Power cut again"}).json()["status"] == "reopened"
    assert cid in {c["id"] for c in bescom.get("/admin/cases", params={"scope": "new"}).json()}
    assert bescom.post(f"/admin/cases/{cid}/action", json={"action": "reject", "note": "Not valid."}).status_code == 422
    r = bescom.post(f"/admin/cases/{cid}/action", json={
        "action": "reject", "note": f"Account 7712345678 belongs to HESCOM area, not BESCOM; forwarded to HESCOM on {TODAY_DMY}."}).json()
    assert r["status"] == "rejected"
    assert bescom.post(f"/admin/cases/{cid}/action", json={"action": "take"}).status_code == 409
