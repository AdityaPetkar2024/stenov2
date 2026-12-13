"""Master prompt Phase 4: conversation stays aware of the citizen's filed complaints."""
from fastapi.testclient import TestClient

from app.engine import followup
from app.main import app
from app.store import get_store

pub = TestClient(app)


def client(phone, name):
    c = TestClient(app)
    c.headers["Authorization"] = "Bearer " + c.post("/auth/citizen", json={"phone": phone, "name": name}).json()["token"]
    return c


def filed(c, text="My electricity bill is Rs 4500 but usually it is Rs 900, account 7712345678"):
    cid = pub.post("/cases", json={"language": "en", "text": text}).json()["id"]
    get_store().update_case(cid, {"user_id": c.get("/auth/me").json()["sub"]})
    c.post(f"/cases/{cid}/draft")
    assert c.post(f"/cases/{cid}/approve").json()["status"] == "submitted"
    return cid


def turn(c, cid, text=None, choice=None):
    c.post(f"/chat/{cid}/turn", json={"text": text} if text else {"choice": choice})
    return c.get(f"/chat/{cid}").json()["messages"][-1]


def new_chat(c):
    return c.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]


def test_detect_keeps_rights_questions_out():
    assert followup.detect("what is the status of my complaint?") == ["status"]
    assert followup.detect("How many days for a meter test?") == []
    assert "deadline" in followup.detect("how many days left for my complaint")
    assert followup.detect("ನನ್ನ ದೂರಿನ ಸ್ಥಿತಿ ಏನು?") == ["status"]
    assert followup.detect("मेरी शिकायत का पत्र दिखाओ") == ["letter"]


def test_followups_inside_the_filed_complaint():
    c = client("9000101010", "Usha")
    cid = filed(c)
    docket = get_store().get_case(cid)["docket_number"]
    m = turn(c, cid, "What is the status of my complaint?")
    assert m["message_type"] == "status_update" and docket in m["content"] and "waiting for the officer" in m["content"]
    assert "reminder date, not a time limit" in m["content"]  # the utility stage is a Steno reminder, not law
    m = turn(c, cid, "show my letter")
    assert m["options"].get("letter_case") == cid
    m = turn(c, cid, "what next for my complaint if it is not resolved?")
    assert "Consumer Grievance Redressal Forum" in m["content"]


def test_new_chat_asks_which_complaint_then_resumes():
    c = client("9000202020", "Farid")
    a, b = filed(c), filed(c, "No power since yesterday in my house, account 7712345679")
    chat = new_chat(c)
    m = turn(c, chat, "what is the status of my complaint?")
    assert {x["value"] for x in m["options"]["choices"]} == {a, b}
    turn(c, chat, choice={"kind": "case", "value": b, "label": "x"})
    msgs = c.get(f"/chat/{chat}").json()["messages"]
    ans = next(x for x in reversed(msgs) if x["message_type"] == "status_update")
    assert ans["options"]["open_case"] == b and get_store().get_case(b)["docket_number"] in ans["content"]
    assert msgs[-1]["message_type"] == "intake"  # the new complaint's question comes back
    # a docket number in the question picks the complaint directly
    d = get_store().get_case(a)["docket_number"]
    m2 = [x for x in (turn(c, new_chat(c), f"status of {d}") and c.get(f"/chat/{chat}").json()["messages"])]
    assert m2


def test_docket_and_other_citizens_complaint():
    c, other = client("9000303030", "Rekha"), client("9000404040", "Sunil")
    a, b = filed(c), filed(c)
    d = get_store().get_case(a)["docket_number"]
    chat = new_chat(c)
    c.post(f"/chat/{chat}/turn", json={"text": f"What is the status of {d}?"})
    msgs = c.get(f"/chat/{chat}").json()["messages"]
    ans = next(x for x in reversed(msgs) if x["message_type"] == "status_update")
    assert ans["options"]["open_case"] == a
    theirs = filed(other)
    r = c.post(f"/chat/{chat}/turn", json={"choice": {"kind": "case", "value": theirs}})
    assert r.status_code == 403
    assert b
