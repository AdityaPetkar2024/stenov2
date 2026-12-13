"""Master prompt Phase 3: stored documents, the letter in the citizen's language, PDF, honest share status."""
from fastapi.testclient import TestClient

from app import config
from app.engine import letter_i18n
from app.main import app
from app.store import get_store

config.DEPARTMENT_PINS.update({"electricity": "elec-pin", "ration": "ration-pin"})
pub = TestClient(app)


def client(**login):
    c = TestClient(app)
    r = c.post("/auth/officer", json=login) if login.get("officer_id") else c.post("/auth/citizen", json=login)
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    return c


owner, other = client(phone="9000066666", name="Gowri"), client(phone="9000077777", name="Imran")
bescom = client(officer_id="aee-3", pin="elec-pin", department="electricity")
food = client(officer_id="fcs-3", pin="ration-pin", department="ration")


def filed(lang: str, owner_client=None) -> str:
    cid = pub.post("/cases", json={"language": lang, "text": "My electricity bill is Rs 4500 but usually it is Rs 900, "
                                                               "account 7712345678"}).json()["id"]
    if owner_client:
        sub = owner_client.get("/auth/me").json().get("sub") or owner_client.get("/auth/me").json().get("user_id")
        get_store().update_case(cid, {"user_id": sub})
    c = owner_client or pub
    c.post(f"/cases/{cid}/draft")
    assert c.post(f"/cases/{cid}/approve").json()["status"] == "submitted"
    return cid


def docs(cid, c=pub):
    return c.get(f"/cases/{cid}/documents").json()


def test_filing_stores_official_and_kannada_copy_with_same_numbers():
    cid = filed("kn")
    d = docs(cid)
    assert sorted((x["doc_type"], x["language"], x["version"]) for x in d) == [
        ("complaint_letter", "en", 1), ("complaint_letter", "kn", 1)]
    assert next(x for x in d if x["language"] == "en")["official"]
    kn = pub.get(f"/documents/{next(x['id'] for x in d if x['language'] == 'kn')}").json()["content"]
    assert kn["labels"]["facts"] == letter_i18n.FRAME["kn"]["facts"] and kn["salutation"] == "ಮಾನ್ಯರೇ,"
    body = " ".join(kn["facts"] + kn["figures"] + [kn["subject"]])
    for n in ("7712345678", "4500", "900"):
        assert n in body
    assert "Account ID" not in kn["subject"] and "ಖಾತೆ ಸಂಖ್ಯೆ" in kn["subject"]
    # the letter endpoint serves the stored copy once filed
    r = pub.get(f"/chat/{cid}/letter", params={"lang": "kn"}).json()
    assert r["document_id"] and r["languages"] == ["en", "kn"] and r["letter"]["language"] == "kn"


def test_hindi_copy_and_english_only_case():
    cid = filed("hi")
    hi = next(x for x in docs(cid) if x["language"] == "hi")
    c = pub.get(f"/documents/{hi['id']}").json()["content"]
    assert c["labels"]["relief"] == "अनुरोध" and any("7712345678" in f for f in c["facts"])
    assert [x["language"] for x in docs(filed("en"))] == ["en"]


def test_pdf_has_indic_fonts_and_a_safe_filename():
    cid = filed("kn")
    kn = next(x for x in docs(cid) if x["language"] == "kn")
    r = pub.get(f"/documents/{kn['id']}/pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"
    assert b"NotoSansKannada" in r.content
    assert r.headers["content-disposition"].endswith('-complaint-letter-kn-v1.pdf"')


def test_documents_are_private_to_the_owner_and_the_department():
    cid = filed("en", owner)
    d = owner.get("/me/documents").json()
    mine = next(x for x in d if x["case_id"] == cid)
    assert other.get(f"/documents/{mine['id']}").status_code == 403
    assert other.get(f"/documents/{mine['id']}/pdf").status_code == 403
    assert pub.get(f"/documents/{mine['id']}").status_code == 401
    assert food.get(f"/documents/{mine['id']}").status_code == 403
    assert bescom.get(f"/documents/{mine['id']}/pdf").status_code == 200
    assert all(x["case_id"] != cid for x in other.get("/me/documents").json())


def test_resolution_notice_is_stored_and_share_status_is_honest():
    cid = filed("kn")
    form = {"discrepancy_checked": "Compared the meter photo with the billed reading of 4500 units",
            "verification": "meter re-read", "outcome": "bill corrected", "revised_amount": "1200",
            "revised_bill_ref": "RB-2026-1", "reference": "INS-2026-77"}
    bescom.post(f"/admin/cases/{cid}/action", json={"action": "take"})
    r = bescom.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": "Meter re-read on site; the bill was revised to Rs 1200 and the revised bill issued.", "form": form})
    assert r.json()["decision"]["allowed"], r.text
    notices = [x for x in docs(cid) if x["doc_type"] == "resolution_notice"]
    assert {x["language"] for x in notices} == {"en", "kn"}
    kn = pub.get(f"/documents/{next(x['id'] for x in notices if x['language'] == 'kn')}").json()["content"]
    assert kn["message"] and any(row["value"] == "1200" for row in kn["form"])
    assert pub.get(f"/documents/{notices[0]['id']}/pdf").content[:4] == b"%PDF"
    s = pub.post(f"/documents/{notices[0]['id']}/shared", json={"method": "share_sheet", "outcome": "handed_over"})
    assert s.json()["status"] == "handed_over"
    assert pub.post(f"/documents/{notices[0]['id']}/shared", json={"method": "whatsapp_api", "outcome": "delivered"}).status_code == 422
    ev = [e for e in get_store().list_events(cid) if e["event_type"] == "document_shared"]
    assert ev and ev[-1]["payload"]["outcome"] == "handed_over"
