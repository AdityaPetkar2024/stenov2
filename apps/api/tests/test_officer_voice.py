"""The officer speaks once and every field of the issue's form is filled; the closure gate then accepts it."""
from datetime import datetime

from fastapi.testclient import TestClient

from app.engine import officer_voice as V, resolution_forms as RF
from app.main import app

NOW = datetime(2026, 12, 13, 14, 0)
SAID = {
    "elec_no_supply_bescom_ka": "The transformer fuse had blown because of overload. Our lineman crew replaced the fuse at "
                                "the Jayanagar 4th block transformer. Supply has been restored today at 1:30 pm. Job card number JC 4521.",
    "elec_billing_bescom_ka": "We re-read the meter and compared it with the last six months of readings. The previous reading "
                              "was wrongly entered as 4520 units. The bill was corrected and the revised amount is Rs 1,240. "
                              "Revised bill number RB-2291. Reference number INS 7781.",
    "elec_disconnection_bescom_ka": "Supply was disconnected due to arrears from the previous owner. No notice was served. "
                                    "The connection was reconnected yesterday at 6 pm. Service reference SR 3310.",
    "elec_meter_fault_bescom_ka": "The meter was replaced today. The old meter was running 12 percent fast, new meter serial "
                                  "88213 installed. Report number TR-5520.",
    "ration_pds_ka": "I checked the complaint at fair price shop 112. The dealer was refusing rice. 35 kg rice was issued "
                     "to the family today. Reference RC 9001.",
}


def test_one_utterance_fills_every_field():
    for card, said in SAID.items():
        r = V.fill(card, said, now=NOW)
        assert not r["missing"], (card, r)
        assert RF.validate(card, r["values"]) == {}, (card, r["values"])
    r = V.fill("elec_no_supply_bescom_ka", SAID["elec_no_supply_bescom_ka"], now=NOW)["values"]
    assert r["reference"] == "JC 4521" and r["supply_restored"] == "yes" and r["restored_at"] == "2026-12-13T13:30"
    assert "fuse had blown" in r["cause"] and "replaced the fuse" in r["action_taken"]
    assert V.fill("elec_meter_fault_bescom_ka", SAID["elec_meter_fault_bescom_ka"], now=NOW)["values"]["test_report_ref"] == "TR-5520"


def test_nothing_is_invented():
    r = V.fill("elec_no_supply_bescom_ka", "We are looking into it.", now=NOW)
    assert "reference" not in r["values"] and "supply_restored" not in r["values"] and "restored_at" not in r["values"]
    assert r["missing"]
    assert V.fill("elec_no_supply_bescom_ka", "Supply is not yet restored.", now=NOW)["values"]["supply_restored"] == "no"


def test_voice_fill_endpoint_needs_officer():
    c = TestClient(app)
    assert c.post("/admin/cases/x/voice-fill", json={"text": "hi"}).status_code in (401, 403)


def test_spoken_update_resolves_a_real_case():
    c = TestClient(app)
    c.headers["Authorization"] = "Bearer " + c.post("/auth/officer", json={"officer_id": "aee1", "pin": "test-pin"}).json()["token"]
    cid = c.post("/cases", json={"language": "kn", "text": "ಎರಡು ದಿನದಿಂದ ಕರೆಂಟ್ ಇಲ್ಲ, 2 ದಿನದಿಂದ. ಅಕೌಂಟ್ 7712345678"}).json()["id"]
    c.post(f"/cases/{cid}/draft")
    assert c.post(f"/cases/{cid}/approve").json()["status"] == "submitted"
    said = ("The transformer fuse had blown because of overload. Our lineman crew replaced the fuse at the area "
            "transformer. Supply has been restored today. Job card number JC 4521.")
    r = c.post(f"/admin/cases/{cid}/voice-fill", json={"text": said}).json()
    assert not r["missing"], r
    ok = c.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": r["note"], "form": r["values"]}).json()
    assert ok["decision"]["allowed"], ok["decision"]
    assert ok["case"]["status"] == "resolved"
