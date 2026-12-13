"""Master prompt Phase 2: the citizen's own space (My Grievances, Notifications, Directory) and its isolation."""
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.store import get_store

config.DEPARTMENT_PINS.update({"electricity": "elec-pin", "ration": "ration-pin"})


def client(**login):
    c = TestClient(app)
    r = c.post("/auth/officer", json=login) if login.get("officer_id") else c.post("/auth/citizen", json=login)
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    return c


asha = client(phone="9000033333", name="Asha")
ravi = client(phone="9000044444", name="Ravi")
food = client(officer_id="fcs-2", pin="ration-pin", department="ration")


def ration_case(c):
    cid = c.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    c.post(f"/chat/{cid}/turn", json={"choice": {"kind": "department", "value": "ration"}})
    c.post(f"/chat/{cid}/turn", json={"text": "The shop gave only 5 kg rice instead of 10 kg this month"})
    return cid


def test_grievances_are_only_mine_and_carry_history():
    mine, theirs = ration_case(asha), ration_case(ravi)
    ids = {g["id"] for g in asha.get("/me/grievances").json()}
    assert mine in ids and theirs not in ids
    get_store().update_case(mine, {"status": "submitted", "next_actor": "officer", "docket_number": "FCS-P2-1"})
    assert food.post(f"/admin/cases/{mine}/action", json={"action": "take"}).status_code == 200
    g = next(g for g in asha.get("/me/grievances").json() if g["id"] == mine)
    assert g["status"] == "in_progress" and g["department"] == "ration" and g["assigned_to"]
    assert g["history"][-1]["to"] == "in_progress" and g["card_label"]["en"]
    # another citizen can't read it through the chat either
    assert ravi.get(f"/chat/{mine}").status_code in (403, 404)


def test_notifications_follow_officer_updates_and_stay_private():
    cid = ration_case(asha)
    get_store().update_case(cid, {"status": "submitted", "next_actor": "officer", "docket_number": "FCS-P2-2"})
    r = food.post(f"/admin/cases/{cid}/action", json={"action": "request_info", "note": "Please tell us the name of the ration shop and its number."})
    assert r.status_code == 200, r.text
    notes = asha.get("/me/notifications").json()
    assert notes and notes[0]["case_id"] == cid and notes[0]["status"] == "awaiting_info"
    assert all(n["case_id"] != cid for n in ravi.get("/me/notifications").json())


def test_me_needs_a_citizen_token():
    assert TestClient(app).get("/me/grievances").status_code == 401
    assert food.get("/me/grievances").status_code in (401, 403)


def test_directory_lists_official_offices_without_personal_contacts():
    d = TestClient(app).get("/directory").json()
    assert {h["phone"] for h in d["helplines"]} == {"1912", "1967", "9480683695"}
    assert d["bescom"] and all(u["unit"] and u["source_url"] for u in d["bescom"])
    assert d["food"] and all(o["source_url"] for o in d["food"])
    assert d["khata"] and all(a["aro"] and a["source_url"] for a in d["khata"])
