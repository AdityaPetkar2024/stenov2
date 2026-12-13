import datetime as _dt
TODAY_DMY = _dt.date.today().strftime("%d-%m-%Y")
TODAY_YMD = _dt.date.today().isoformat()
"""The four non-billing complaint types: detection, per-type fields and checks, draft parity, proof gate."""
import pytest
from fastapi.testclient import TestClient

from app.main import app

c = TestClient(app)
c.headers['Authorization'] = 'Bearer ' + c.post('/auth/officer', json={'officer_id': 'aee1', 'pin': 'test-pin'}).json()['token']

FORMS = {
    "elec_disconnection_bescom_ka": {"reason_found": "Disconnected in error during a dues drive", "notice_status": "no notice served",
                                     "reconnected": "yes", "reconnected_at": f"{TODAY_YMD} 10:00"},
    "elec_no_supply_bescom_ka": {"cause": "Transformer fuse blown", "action_taken": "Crew replaced the HT fuse at the area transformer",
                                 "supply_restored": "yes", "restored_at": f"{TODAY_YMD} 16:00"},
    "elec_meter_fault_bescom_ka": {"test_action": "meter replaced", "test_result": "Old meter 9% fast; new meter installed",
                                   "test_date": f"{TODAY_YMD}"},
    "elec_new_connection_bescom_ka": {"connection_status": "connection released", "released_on": f"{TODAY_YMD}",
                                      "delay_reason": "Line extension work was pending"},
}

CASES = [
    ("en", "My power was disconnected 3 days ago without any notice. Account 4812093384.",
     "elec_disconnection_bescom_ka", {"notice_received": "no"}, "disconnection_without_notice",
     f"Supply reconnected on {TODAY_DMY}. Disconnection notice was not served; lineman instructed.", "RC-5521"),
    ("kn", "ಎರಡು ದಿನದಿಂದ ಕರೆಂಟ್ ಇಲ್ಲ, 2 ದಿನದಿಂದ. ಅಕೌಂಟ್ 7712345678",
     "elec_no_supply_bescom_ka", {}, "supply_interruption",
     f"Transformer fuse replaced on {TODAY_DMY} and supply restored at 4 pm.", "TR-0912"),
    ("hi", "मेरा मीटर बहुत तेज़ चल रहा है, मीटर खराब है. account 5512340987",
     "elec_meter_fault_bescom_ka", {"meter_problem": "तेज़"}, "meter_fault_reported",
     f"Meter tested on {TODAY_DMY}, found 9% fast, replaced; test report copy given.", "MT-3310"),
    ("en", "I applied for a new connection in my village, application number 2024-5531, 45 days ago, still no connection.",
     "elec_new_connection_bescom_ka", {"area_type": "rural", "application_number": "2024-5531"}, "new_connection_delay",
     f"Connection released and energised on {TODAY_DMY} after line extension; meter installed.", "NC-7781"),
]


@pytest.mark.parametrize("lang,text,card,expect,flag,note,ref", CASES)
def test_complaint_type_flow(lang, text, card, expect, flag, note, ref):
    r = c.post("/cases", json={"language": lang, "text": text}).json()
    cid = r["id"]
    assert r["card_id"] == card, r["card_id"]
    f = {x["field_key"]: x["field_value"] for x in r["fields"]}
    for k, v in expect.items():
        assert f.get(k) == v, (k, f)
    assert r["interview"]["ready"] and not r["interview"]["needs_bill_photo"]
    assert "disputed_amount" not in r["interview"]["show_missing"]
    d = c.post(f"/cases/{cid}/draft").json()
    assert d["draft"]["claim_check"]["passed"], d["draft"]["claim_check"]
    assert flag in {x["code"] for x in d["audit"]["flags"]}
    assert "—" not in d["summary_text"].split(":")[1][:5]  # summary filled from fields
    assert c.post(f"/cases/{cid}/approve").json()["status"] == "submitted"
    blocked = c.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": "Checked and closed."}).json()
    assert blocked["decision"]["allowed"] is False
    form = {**FORMS[card], ("test_report_ref" if card == "elec_meter_fault_bescom_ka" else "reference"): ref}
    ok = c.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": note, "form": form}).json()
    assert ok["decision"]["allowed"], ok["decision"]
    assert ok["case"]["status"] == "resolved" and ref in ok["case"]["voice_update_text"]


def test_bill_complaint_stays_billing():
    r = c.post("/cases", json={"language": "en", "text": "My bill came 4200 rupees, usually 700 rupees, account 4812093384"}).json()
    assert r["card_id"] == "elec_billing_bescom_ka" and r["interview"]["needs_bill_photo"]


FUSE = [
    ("hi", "line man मेरा भी fuse निकाल देता है लेकिन मैंने अपना bill भरा है बस मेरे ऊपर वाले जो घर में रहते हैं "
           "उन्होंने bill नहीं भरा है"),
    ("hi", "lineman ne mera fuse nikal diya, maine bill bhar diya hai, upar wale ne bill nahi bhara"),
    ("kn", "ಲೈನ್‌ಮ್ಯಾನ್ ನನ್ನ ಫ್ಯೂಸ್ ತೆಗೆದುಕೊಂಡು ಹೋದ, ನಾನು ಬಿಲ್ ಕಟ್ಟಿದ್ದೇನೆ, ಮೇಲಿನ ಮನೆಯವರು ಬಿಲ್ ಕಟ್ಟಿಲ್ಲ"),
    ("en", "The lineman removed my fuse even though I paid my bill. My upstairs neighbour did not pay theirs."),
]


@pytest.mark.parametrize("lang,text", FUSE)
def test_fuse_pulled_despite_payment_is_disconnection(lang, text):
    r = c.post("/cases", json={"language": lang, "text": text}).json()
    assert r["card_id"] == "elec_disconnection_bescom_ka", r["card_id"]
    f = {x["field_key"]: x["field_value"] for x in r["fields"]}
    assert f.get("bill_paid") == "yes", f
    assert "disputed_amount" not in f
    assert not r["interview"]["needs_bill_photo"]
    assert "disputed_amount" not in r["interview"]["show_missing"]
    r = c.post(f"/cases/{r['id']}/speak", json={"text": "account 4812093384"}).json()
    d = c.post(f"/cases/{r['id']}/draft").json()
    assert "disconnected_despite_payment" in {x["code"] for x in d["audit"]["flags"]}
    assert d["draft"]["claim_check"]["passed"], d["draft"]["claim_check"]
