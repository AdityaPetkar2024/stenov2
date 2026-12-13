from datetime import date

from app.engine import claim_checker, closure_guard, correction, evidence_auditor

FIELDS = {"account_id": "4812093384", "disputed_amount": "₹4,200", "previous_avg_amount": "700",
          "bill_date": "2026-11-28", "due_date": "2026-12-05", "consumer_name": "Lakshmamma", "taluk": "Doddaballapur"}


def test_auditor_flags_spike_and_due_date():
    a = evidence_auditor.audit(FIELDS)
    codes = {f["code"] for f in a["flags"]}
    assert codes == {"high_bill_discrepancy", "due_date_violation_15d"}
    assert a["metrics"] == {"spike_ratio": 6.0, "clear_days": 7}


def test_auditor_no_flags_when_normal():
    a = evidence_auditor.audit({**FIELDS, "disputed_amount": "900", "due_date": "2026-12-20"})
    assert a["flags"] == []


def test_auditor_arrears_two_years():
    a = evidence_auditor.audit({**FIELDS, "arrears_since": "2023-01-01"}, today=date(2026, 12, 10))
    assert "arrears_beyond_2y" in {f["code"] for f in a["flags"]}


AUDIT = evidence_auditor.audit(FIELDS)


def test_closure_blocks_checked_and_closed():
    d = closure_guard.evaluate(AUDIT, "Checked and closed.")
    assert not d.allowed and d.risk_level == "blocked"
    assert d.checklist.model_dump() == {"addresses_discrepancy": False, "has_supporting_proof": False,
                                        "not_mechanical_boilerplate": False}
    assert "CGRF" in d.officer_warning


def test_closure_blocks_long_note_without_proof():
    d = closure_guard.evaluate(AUDIT, "Meter reading was re-checked at the premises by the lineman today.")
    assert not d.allowed and not d.checklist.has_supporting_proof and d.checklist.not_mechanical_boilerplate


def test_closure_allows_revised_bill_with_explanation():
    note = "Meter re-read on 12-12-2026: previous reading was estimated. Bill revised to Rs 710 for 98 units. New due date set 15 days from the revised bill."
    d = closure_guard.evaluate(AUDIT, note, revised_amount=710)
    assert d.allowed, d


def test_boilerplate_word_boundaries():
    assert closure_guard.layer2_boilerplate("Book of meter readings was rechecked, estimated reading corrected")


def test_correction_amount():
    r = correction.apply_correction("No, 4,200 rupees, not 420", {"disputed_amount": "420", "account_id": "4812093384"})
    assert r["applied"] and r["field"] == "disputed_amount" and r["new"] == "4200"


def test_correction_suffix():
    r = correction.apply_correction("last two digits are 48, not 84", {"account_id": "4812093384"})
    assert r["applied"] and r["new"] == "4812093348"


def test_correction_kannada_digits_focus():
    r = correction.apply_correction("ಇಲ್ಲ, ೪೨೦೦", {"disputed_amount": "420"}, focus_field="disputed_amount")
    assert r["applied"] and r["new"] == "4200"


def test_claim_checker_parity_and_invented_rules():
    ok = claim_checker.check(FIELDS, "Account 4812093384 bill 4200 avg 700 dated 2026-11-28 due 2026-12-05")
    assert ok["passed"], ok
    bad = claim_checker.check(FIELDS, "Account 4812093384 bill 4300 avg 700", narrative="This is illegal within 30 days")
    assert not bad["passed"] and bad["invented_rules"] and {"field": "disputed_amount", "value": "4200"} in bad["missing_numbers"]
