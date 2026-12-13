"""Deterministic BESCOM bill audit. Zero LLM math.

Rules (from the verified procedure card / blueprint section 7B):
  * spike_ratio = disputed_amount / previous_avg_amount -> high_bill_discrepancy if >= 2.0
  * clear_days = (due_date - bill_date).days -> due_date_violation_15d if < 15
  * Section 56(2): arrears older than 2 years -> arrears_beyond_2y (only if arrears_since is known)
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from .common import fmt_amount, parse_amount, parse_date

SPIKE_THRESHOLD = 2.0
MIN_CLEAR_DAYS = 15
ARREARS_YEARS = 2


NEW_CONNECTION_DAYS = {"metro": 7, "municipal": 15, "rural": 30}  # Consumer Rules 2020, r.4(11) maximums
METER_TEST_DAYS = 30  # Consumer Rules 2020, r.5(7)


def audit(fields: dict[str, str], today: Optional[date] = None, card_id: str = "elec_billing_bescom_ka") -> dict:
    today = today or date.today()
    if card_id != "elec_billing_bescom_ka":
        return _audit_other(fields, today, card_id)
    disputed = parse_amount(fields.get("disputed_amount"))
    avg = parse_amount(fields.get("previous_avg_amount"))
    bill_date = parse_date(fields.get("bill_date"))
    due_date = parse_date(fields.get("due_date"))
    arrears_since = parse_date(fields.get("arrears_since"))

    flags: list[dict] = []
    inputs_used: dict = {}
    notes: list[str] = []

    spike_ratio = None
    if disputed is not None and avg:
        spike_ratio = round(disputed / avg, 2)
        inputs_used.update(disputed_amount=disputed, previous_avg_amount=avg)
        if spike_ratio >= SPIKE_THRESHOLD:
            flags.append({
                "code": "high_bill_discrepancy",
                "detail": f"Bill of Rs {fmt_amount(disputed)} is {spike_ratio}x the previous average of Rs {fmt_amount(avg)}.",
                "rule": f"spike_ratio >= {SPIKE_THRESHOLD}",
            })
            notes.append("Observed discrepancy against previous average; review recommended.")
    else:
        notes.append("Spike check skipped: disputed amount or previous average not confirmed.")

    clear_days = None
    if bill_date and due_date:
        clear_days = (due_date - bill_date).days
        inputs_used.update(bill_date=bill_date.isoformat(), due_date=due_date.isoformat())
        if clear_days < MIN_CLEAR_DAYS:
            flags.append({
                "code": "due_date_violation_15d",
                "detail": f"Only {clear_days} days between bill date and due date.",
                "rule": f"clear_days < {MIN_CLEAR_DAYS}",
            })
            notes.append("Due date appears shorter than the 15-day window; review recommended.")
    else:
        notes.append("Due-date check skipped: bill date or due date not confirmed.")

    if arrears_since:
        age_days = (today - arrears_since).days
        inputs_used["arrears_since"] = arrears_since.isoformat()
        if age_days > 365 * ARREARS_YEARS:
            flags.append({
                "code": "arrears_beyond_2y",
                "detail": f"Arrears first due {age_days} days ago (over two years).",
                "rule": "Electricity Act s.56(2) two-year limit",
            })

    return {
        "inputs_used": inputs_used,
        "confirmed_fields": {k: v for k, v in fields.items() if v not in (None, "")},
        "metrics": {"spike_ratio": spike_ratio, "clear_days": clear_days},
        "flags": flags,
        "summary_note": " ".join(notes) if notes else "No discrepancy observed in the confirmed fields.",
    }


def _result(fields, inputs, metrics, flags, notes):
    return {"inputs_used": inputs, "confirmed_fields": {k: v for k, v in fields.items() if v not in (None, "")},
            "metrics": metrics, "flags": flags,
            "summary_note": " ".join(notes) if notes else "No discrepancy observed in the confirmed fields."}


def _audit_other(fields: dict, today: date, card_id: str) -> dict:
    flags, inputs, metrics, notes = [], {}, {}, []
    if card_id == "elec_no_supply_bescom_ka":
        since = parse_date(fields.get("outage_since"))
        detail = "Citizen reports no electricity supply"
        if since:
            days = (today - since).days
            inputs["outage_since"] = since.isoformat()
            metrics["days_without_supply"] = days
            detail += f" since {since.isoformat()} ({days} day{'' if days == 1 else 's'})"
        flags.append({"code": "supply_interruption", "detail": detail + ".",
                      "rule": "Electricity Act s.57 standards of performance"})
    elif card_id == "elec_disconnection_bescom_ka":
        notice = (fields.get("notice_received") or "").lower()
        dd = parse_date(fields.get("disconnection_date"))
        if dd:
            inputs["disconnection_date"] = dd.isoformat()
        if (fields.get("bill_paid") or "").lower() == "yes":
            inputs["bill_paid"] = "yes"
            flags.append({"code": "disconnected_despite_payment",
                          "detail": "Citizen says their own bill was paid, yet the supply (fuse) was cut.",
                          "rule": "Electricity Act s.56(1): disconnection only for the consumer's own unpaid dues"})
        if notice == "no":
            inputs["notice_received"] = "no"
            flags.append({"code": "disconnection_without_notice",
                          "detail": "Citizen reports the supply was disconnected without written notice"
                                    + (f" on {dd.isoformat()}." if dd else "."),
                          "rule": "Electricity Act s.56(1): not less than 15 clear days written notice"})
        else:
            flags.append({"code": "disconnection_disputed", "detail": "Citizen disputes the disconnection of supply.",
                          "rule": "Electricity Act s.56(1)"})
            notes.append("Notice status not confirmed by the citizen.")
    elif card_id == "elec_meter_fault_bescom_ka":
        cd = parse_date(fields.get("complaint_date"))
        problem = fields.get("meter_problem") or "fault"
        flags.append({"code": "meter_fault_reported", "detail": f"Citizen reports a meter problem: {problem}.",
                      "rule": "Consumer Rules 2020 r.5(7): test within 30 days of complaint"})
        if cd:
            days = (today - cd).days
            inputs["complaint_date"] = cd.isoformat()
            metrics["days_since_complaint"] = days
            if days > METER_TEST_DAYS:
                flags.append({"code": "meter_test_overdue_30d",
                              "detail": f"Meter complaint made {days} days ago; test not done within 30 days.",
                              "rule": "Consumer Rules 2020 r.5(7)"})
    elif card_id == "ration_pds_ka":
        _audit_ration(fields, inputs, metrics, flags, notes)
    elif card_id == "ekhata_gba_ka":
        _audit_khata(fields, today, inputs, metrics, flags, notes)
    elif card_id == "elec_new_connection_bescom_ka":
        ad = parse_date(fields.get("application_date"))
        area = (fields.get("area_type") or "rural").lower()
        limit = NEW_CONNECTION_DAYS.get(area, 30)
        if ad:
            days = (today - ad).days
            inputs.update(application_date=ad.isoformat(), area_type=area)
            metrics.update(days_since_application=days, limit_days=limit)
            if days > limit:
                flags.append({"code": "new_connection_delay",
                              "detail": f"Applied {days} days ago; the limit for a {area} area is {limit} days.",
                              "rule": "Consumer Rules 2020 r.4(11)"})
        else:
            notes.append("Delay check skipped: application date not confirmed.")
        if not flags:
            flags.append({"code": "new_connection_pending", "detail": "Citizen reports the new connection is not released.",
                          "rule": "Electricity Act s.43(1)"})
    return _result(fields, inputs, metrics, flags, notes)


RATION_KG_PER_PERSON = 5   # NFSA s.3(1), priority households
RATION_KG_AAY = 35         # NFSA s.3(1) proviso, Antyodaya households


def _audit_ration(fields, inputs, metrics, flags, notes):
    problem = (fields.get("ration_problem") or "").lower()
    ctype = (fields.get("ration_card_type") or "phh").lower()
    members = parse_amount(fields.get("family_members"))
    got = parse_amount(fields.get("ration_received_kg"))
    entitled = None
    if ctype == "aay":
        entitled = RATION_KG_AAY
    elif members:
        entitled = int(members) * RATION_KG_PER_PERSON
    if entitled is not None:
        metrics["entitled_kg"] = entitled
        inputs.update(ration_card_type=ctype, **({"family_members": int(members)} if members else {}))
    if problem == "not_given" or (got is not None and got == 0):
        flags.append({"code": "ration_not_given",
                      "detail": "Citizen reports the entitled foodgrains were not given"
                                + (f" (entitled {entitled} kg per month)." if entitled else "."),
                      "rule": "NFSA s.3(1) entitlement; s.8 food security allowance on non-supply"})
    elif problem == "biometric":
        flags.append({"code": "ration_biometric_denial",
                      "detail": "Citizen reports ration was refused because fingerprint authentication failed"
                                + (f" (entitled {entitled} kg per month)." if entitled else "."),
                      "rule": "NFSA s.3(1) entitlement; Aadhaar Act s.7 alternate identification"})
    elif problem == "card_modification":
        flags.append({"code": "ration_card_modification_issue",
                      "detail": "Citizen reports an unresolved ration card modification, addition, or cancellation grievance.",
                      "rule": "TPDS (Control) Order 2015 cl.4(8) modification & cl.15 appeal within 30 days"})
    if got is not None and entitled is not None and 0 < got < entitled:
        inputs["ration_received_kg"] = got
        metrics["shortfall_kg"] = entitled - got
        flags.append({"code": "ration_short_supply",
                      "detail": f"Received {fmt_amount(got)} kg against an entitlement of {entitled} kg "
                                f"({'Antyodaya household' if ctype == 'aay' else f'{int(members)} persons x 5 kg'}).",
                      "rule": "NFSA s.3(1)"})
    elif problem == "less_given" and entitled is None:
        notes.append("Shortfall check skipped: family size or quantity received not confirmed.")
        flags.append({"code": "ration_short_supply", "detail": "Citizen reports less foodgrains than entitled.",
                      "rule": "NFSA s.3(1)"})
    if not flags:
        flags.append({"code": "ration_grievance", "detail": "Citizen reports a problem with ration distribution.",
                      "rule": "NFSA s.15 District Grievance Redressal Officer"})


SAKALA_KHATA_DAYS = 30
SAKALA_COST_PER_DAY = 20
SAKALA_MAX_COST = 500


def _audit_khata(fields, today: date, inputs, metrics, flags, notes):
    problem = (fields.get("khata_problem") or "").lower()
    ad = parse_date(fields.get("khata_applied_date"))
    if ad:
        days = (today - ad).days
        inputs["khata_applied_date"] = ad.isoformat()
        metrics["days_since_application"] = days
        metrics["sakala_limit_days"] = SAKALA_KHATA_DAYS
        if days > SAKALA_KHATA_DAYS:
            delay = days - SAKALA_KHATA_DAYS
            comp = min(SAKALA_MAX_COST, delay * SAKALA_COST_PER_DAY)
            metrics["sakala_delay_days"] = delay
            metrics["sakala_compensatory_cost_rs"] = comp
            flags.append({
                "code": "khata_sakala_delay_30d",
                "detail": (f"e-Khata / mutation application submitted {days} days ago ({delay} days past the "
                           f"{SAKALA_KHATA_DAYS}-day Sakala limit; accrued compensatory cost Rs {comp} at Rs 20/day)."),
                "rule": "Karnataka Sakala Act 2011 s.5 & s.9 (Rs 20/day up to Rs 500)",
            })
    else:
        notes.append("Sakala delay check skipped: application date not confirmed.")
    if problem == "mutation_rejected":
        flags.append({
            "code": "khata_mutation_rejected",
            "detail": "Citizen reports Khata transfer / mutation was rejected or stalled; written reasons and appeal authority details are mandatory.",
            "rule": "BBMP Act 2020 s.149; Karnataka Sakala Act 2011 s.5(2)",
        })
    elif problem == "name_area_mismatch":
        flags.append({
            "code": "khata_record_mismatch",
            "detail": "Citizen reports owner name, spelling, or property area mismatch on the digitized Draft e-Khata requiring ARO correction.",
            "rule": "GBA e-Aasthi Draft-to-Final Correction & BBMP Act 2020 s.149",
        })
    elif problem == "b_to_a_pending":
        flags.append({
            "code": "khata_b_to_a_pending",
            "detail": "Citizen reports B-Khata to A-Khata conversion or New Khata application is pending.",
            "rule": "BBMP Act 2020 s.144(6) & GBA e-Aasthi B-to-A Guidelines",
        })
    elif not flags:
        flags.append({
            "code": "khata_final_pending",
            "detail": "Citizen reports Final e-Khata issuance is pending on GBA e-Aasthi.",
            "rule": "Karnataka Sakala Act 2011 s.3 & s.5",
        })
