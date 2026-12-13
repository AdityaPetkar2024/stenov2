from fastapi.testclient import TestClient
from app.main import app


def _citizen(phone: str, name: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/auth/citizen", json={"phone": phone, "name": name})
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    return c


def _officer(oid: str, dept: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/auth/officer", json={"officer_id": oid, "pin": "test-pin", "department": dept})
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    return c


def test_superapp_no_department_buttons_and_ekhata_e2e_and_admin_isolation():
    cit = _citizen("9000088801", "Meera Rao")

    # 1. Super-app entry: no Electricity / Ration / Khata buttons pushed on start
    conv = cit.post("/chat/new", json={"language": "en", "language_chosen": True}).json()
    cid = conv["id"]
    first_msg = conv["messages"][-1]
    assert not (first_msg.get("options") or {}).get("choices"), "Department buttons must be removed in super-app flow"

    # 2. Citizen speaks an e-Khata grievance directly -> auto-routes to khata / ekhata_gba_ka
    r = cit.post(
        f"/chat/{cid}/turn",
        json={"text": "My BBMP e-Khata mutation was rejected for ePID 1500234567, I applied 45 days ago in BTM Layout"},
    )
    assert r.status_code == 200, r.text
    conv = r.json()
    assert conv["department"] == "khata"
    assert conv["card_id"] == "ekhata_gba_ka"

    # Complete remaining readback / fields until awaiting_consent or draft actions appear
    for _ in range(5):
        last_opts = conv["messages"][-1].get("options") or {}
        if "file" in (last_opts.get("actions") or []):
            break
        step = conv["intake_state"].get("step")
        if step == "readback":
            conv = cit.post(f"/chat/{cid}/turn", json={"text": "yes"}).json()
        elif step == "fields":
            asked = conv["intake_state"].get("asked")
            ans = {"taluk": "BTM Layout", "consumer_name": "Meera Rao", "epid": "1500234567",
                   "khata_problem": "mutation rejected", "khata_applied_date": "45 days ago"}.get(asked, "skip")
            conv = cit.post(f"/chat/{cid}/turn", json={"text": ans}).json()

    # Check Sakala 30-day delay & mutation rejection audit flags + ARO office letter routing
    flags = {f["code"] for f in (conv.get("audit_result") or {}).get("flags", [])}
    assert "khata_sakala_delay_30d" in flags
    assert "khata_mutation_rejected" in flags

    letter_en = cit.get(f"/chat/{cid}/letter?lang=en").json()["letter"]
    assert any("Assistant Revenue Officer (ARO)" in line or "ARO Office" in line for line in letter_en["to"])
    assert "1500234567" in letter_en["subject"]
    letter_kn = cit.get(f"/chat/{cid}/letter?lang=kn").json()["letter"]
    assert "1500234567" in letter_kn["subject"]

    # File the e-Khata complaint
    filed = cit.post(f"/chat/{cid}/file", json={}).json()
    assert filed["docket_number"]

    # Also file one Electricity case and one Ration case to verify strict 3-way Admin isolation
    ec = cit.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    cit.post(f"/chat/{ec}/turn", json={"text": "My electricity bill is 9000 rupees, usually 800, account 1234567890 in Jayanagar"})
    for _ in range(6):
        cv = cit.get(f"/chat/{ec}").json()
        if "file" in ((cv["messages"][-1].get("options") or {}).get("actions") or []):
            break
        st = cv["intake_state"].get("step")
        cit.post(f"/chat/{ec}/turn", json={"text": "yes" if st == "readback" else "skip"})
    cit.post(f"/chat/{ec}/file", json={})

    rc = cit.post("/chat/new", json={"language": "en", "language_chosen": True}).json()["id"]
    cit.post(f"/chat/{rc}/turn", json={"text": "Ration shop refused rice for ration card 123456789012 because fingerprint failed"})
    for _ in range(7):
        cv = cit.get(f"/chat/{rc}").json()
        if "file" in ((cv["messages"][-1].get("options") or {}).get("actions") or []):
            break
        st = cv["intake_state"].get("step")
        cit.post(f"/chat/{rc}/turn", json={"text": "yes" if st == "readback" else "skip"})
    cit.post(f"/chat/{rc}/file", json={})

    # 3. Verify strict 3-way Admin Desk isolation: Electricity vs Ration vs Khata
    off_elec = _officer("aee_bescom", "electricity")
    off_ration = _officer("fi_pds", "ration")
    off_khata = _officer("aro_gba", "khata")
    off_central = _officer("chief_sec", "all")

    elec_ids = {c["id"] for c in off_elec.get("/admin/cases").json()}
    ration_ids = {c["id"] for c in off_ration.get("/admin/cases").json()}
    khata_ids = {c["id"] for c in off_khata.get("/admin/cases").json()}
    all_ids = {c["id"] for c in off_central.get("/admin/cases").json()}

    assert ec in elec_ids and rc not in elec_ids and cid not in elec_ids
    assert rc in ration_ids and ec not in ration_ids and cid not in ration_ids
    assert cid in khata_ids and ec not in khata_ids and rc not in khata_ids
    assert {cid, ec, rc} <= all_ids

    # Cross-department access must return 403 Forbidden
    assert off_elec.get(f"/admin/cases/{cid}").status_code == 403
    assert off_ration.get(f"/admin/cases/{cid}").status_code == 403
    assert off_khata.get(f"/admin/cases/{ec}").status_code == 403
    assert off_khata.get(f"/admin/cases/{rc}").status_code == 403

    # 4. e-Khata Officer Proof-of-Resolution gate blocks boilerplate, passes with verified ARO facts
    blocked = off_khata.post(f"/admin/cases/{cid}/resolve", json={"resolution_note": "checked and closed", "form": {}})
    assert blocked.status_code == 200
    assert blocked.json()["decision"]["allowed"] is False
    assert blocked.json()["case"]["status"] != "resolved"

    resolved = off_khata.post(
        f"/admin/cases/{cid}/resolve",
        json={
            "resolution_note": "Verified registered Sale Deed and SAS receipt on e-Aasthi; mutation approved and Final e-Khata issued on 13/12/2026 under Sakala order.",
            "form": {
                "records_verified": "Registered Sale Deed, SAS receipt, and Aadhaar e-KYC verified",
                "action_taken": "Name mismatch rectified and mutation digitally signed by ARO BTM Layout",
                "outcome": "mutation approved",
                "reference": "GBA/ARO/BTM/2026/8841",
            },
        },
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["decision"]["allowed"] is True
    assert resolved.json()["case"]["status"] == "resolved"


def test_statutory_rag_for_khata_sakala_and_tpds():
    from app.rag.pipeline import ask

    for q, expected_dept_word in [
        ("Within how many months must notice of transfer of title be given for Khata under Section 149 of the BBMP Act?", "three months"),
        ("What is the compensatory cost per day for delay under the Karnataka Sakala Act?", "twenty rupees"),
        ("Can a ration card holder draw foodgrains in more than one installment?", "installment"),
        ("Can the fair price shop owner retain my ration card after supply of foodgrains?", "shall not retain"),
        ("Within how many days can I appeal if my ration card is cancelled?", "thirty days"),
    ]:
        res = ask(q, "en")
        assert res["can_answer"] is True, f"Failed on {q}: {res}"
        quotes = " ".join(c["verbatim_quote"].lower() for c in res["claims"])
        assert expected_dept_word in quotes, f"Expected '{expected_dept_word}' in quotes for '{q}', got: {quotes}"
