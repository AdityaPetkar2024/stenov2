"""v11: language chosen up front, language switch mid-chat, the formal letter, verified office lookup."""
from fastapi.testclient import TestClient

from app.engine import offices
from app.engine.drafting import compile_draft
from app.main import app

citizen = TestClient(app)
citizen.headers["Authorization"] = "Bearer " + citizen.post(
    "/auth/citizen", json={"phone": "9845012345", "name": "Lakshmi"}).json()["token"]


def last(conv):
    return [m for m in conv["messages"] if m["sender"] == "assistant"][-1]


def turn(cid, text=None, **choice):
    r = citizen.post(f"/chat/{cid}/turn", json={"text": text} if text else {"choice": choice})
    assert r.status_code == 200, r.text
    return r.json()


def test_language_chosen_skips_the_language_question():
    conv = citizen.post("/chat/new", json={"language": "hi", "language_chosen": True}).json()
    assert conv["intake_state"]["step"] == "department"
    assert last(conv)["options"]["choices"][0]["kind"] == "department"


def test_language_switch_mid_chat_resumes_the_same_question():
    cid = citizen.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    turn(cid, kind="department", value="electricity")
    conv = turn(cid, "My bill came 8000 rupees, usually it is 900")
    asked = conv["intake_state"]["asked"]
    conv = citizen.post(f"/chat/{cid}/language", json={"language": "kn"}).json()
    assert conv["language"] == "kn" and conv["intake_state"]["asked"] == asked
    assert last(conv)["message_type"] == "intake"


def test_office_lookup_uses_only_the_official_list():
    o = offices.lookup("elec_billing_bescom_ka", "Jayanagar")
    assert o["office"] == "BESCOM O&M Sub-division S-1" and o["chunk_id"].startswith("bescom_blr_om_")
    assert offices.lookup("elec_billing_bescom_ka", "Mysuru") is None
    assert offices.lookup("ration_pds_ka", "Bengaluru South")["office"].startswith("Deputy Director")
    assert offices.lookup("ration_pds_ka", "Jayanagar") is None   # the list does not map localities to zones


def test_formal_letter_structure_and_number_parity():
    fields = {"consumer_name": "Lakshmi", "account_id": "4812093348", "taluk": "Koramangala",
              "disputed_amount": "8000", "previous_avg_amount": "900", "bill_date": "02-11-2026",
              "due_date": "16-11-2026"}
    audit = {"flags": [{"code": "spike", "detail": "The bill is 8.9 times the previous average."}]}
    meta = {"phone": "+91 9845012345", "ref": "STENO/AB12CD34", "date": "11 December 2026",
            "office": offices.lookup("elec_billing_bescom_ka", "Koramangala")}
    d = compile_draft(fields, audit, "", "elec_billing_bescom_ka", meta=meta)
    L, t = d["letter"], d["text_en"]
    assert d["claim_check"]["passed"], d["claim_check"]
    assert L["from"][0] == "Lakshmi" and "+91 9845012345" in L["from"][-1]
    assert L["to"][1] == "BESCOM O&M Sub-division S-4"
    assert L["subject"].endswith("Account ID / RR No. 4812093348")
    assert any("02-11-2026" in f and "8000" in f for f in L["facts"])
    assert "within 15 days" in " ".join(L["prayer"]) and "CGRF" in " ".join(L["prayer"])
    order = ["From:", "Date: 11 December 2026", "Ref: STENO/AB12CD34", "To:", "Subject:", "Sir / Madam,",
             "Facts of the case:", "Key figures:", "Relief requested:", "Enclosures:", "Declaration:", "Yours faithfully,"]
    pos = [t.index(x) for x in order]
    assert pos == sorted(pos), pos


def test_narrative_with_invented_numbers_is_dropped_not_the_letter():
    fields = {"consumer_name": "A", "account_id": "1234567890", "outage_since": "01-12-2026"}
    d = compile_draft(fields, {"flags": []}, "They owe me Rs 99999 under section 43.", "elec_no_supply_bescom_ka",
                      meta={"date": "11 December 2026", "ref": "STENO/X"})
    assert d["claim_check"]["passed"] and "99999" not in d["text_en"]
    assert d["claim_check"]["narrative_dropped"]["unexpected_numbers"]


def test_letter_endpoint_after_filing_carries_the_docket():
    cid = citizen.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    turn(cid, kind="department", value="electricity")
    conv = turn(cid, "No power at my house since 01-12-2026")
    for _ in range(12):
        st = conv["intake_state"]
        if st["step"] != "fields" and st["step"] != "describe":
            break
        a = st.get("asked")
        conv = turn(cid, {"account_id": "4812093348", "consumer_name": "Lakshmi", "taluk": "Whitefield",
                          "outage_since": "01-12-2026"}.get(a, "skip"))
    if conv["intake_state"]["step"] == "readback":
        conv = turn(cid, "yes")
    assert conv["intake_state"]["step"] == "done", conv["intake_state"]
    citizen.post(f"/chat/{cid}/file")
    r = citizen.get(f"/chat/{cid}/letter").json()
    assert r["letter"]["ref"] == r["docket_number"] and r["claim_check"]["passed"]
    assert "E-4" in r["letter"]["to"][1]
    assert TestClient(app).get(f"/chat/{cid}/letter").status_code in (401, 403)
