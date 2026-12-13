"""Issue-specific Proof of Resolution forms. Each complaint type asks the officer for the facts that matter for
THAT issue, and the checks are deterministic: an outage needs the restoration, not a revised bill; a billing
complaint needs the verification and its outcome; a ration complaint needs the action and its reference.
The free-text note to the citizen is still checked for boilerplate by closure_guard."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 /._-]{2,39}$")


def _f(key, label, kind="text", required=True, min_len=0, options=None, when=None, hint="", must=None):
    return {"key": key, "label": label, "kind": kind, "required": required, "min_len": min_len,
            "options": options or [], "when": when, "hint": hint, "must": must}


REF = _f("reference", "Inspection / service / verification reference", "ref",
         hint="The number on the job card, inspection report or verification record")

FORMS = {
    "elec_no_supply_bescom_ka": [
        _f("cause", "Cause of the interruption", min_len=8, hint="e.g. transformer fuse blown, LT line snapped; write 'not known' only if it was not found"),
        _f("action_taken", "Action taken", min_len=20, hint="What the crew did, where"),
        _f("supply_restored", "Has supply been restored?", "choice", options=["yes", "no"], must="yes"),
        _f("restored_at", "Restoration confirmed at", "datetime"),
        REF,
    ],
    "elec_billing_bescom_ka": [
        _f("discrepancy_checked", "Discrepancy investigated", min_len=20, hint="What looked wrong and what was compared"),
        _f("verification", "Verification performed", "choice",
           options=["meter re-read", "meter tested", "billing records reviewed", "site inspection"]),
        _f("outcome", "Outcome", "choice", options=["bill corrected", "bill found correct"]),
        _f("revised_amount", "Revised bill amount (Rs)", "amount", when=("outcome", "bill corrected")),
        _f("revised_bill_ref", "Revised bill number", "ref", when=("outcome", "bill corrected")),
        _f("why_correct", "Why the bill is correct (readings / units / tariff)", min_len=25, when=("outcome", "bill found correct"),
           hint="Give the readings or units that justify the amount"),
        REF,
    ],
    "elec_disconnection_bescom_ka": [
        _f("reason_found", "Why the supply was disconnected", min_len=10),
        _f("notice_status", "Was a disconnection notice served?", "choice", options=["yes, with date", "no notice served", "not applicable"]),
        _f("reconnected", "Has supply been reconnected?", "choice", options=["yes", "no"], must="yes"),
        _f("reconnected_at", "Reconnected at", "datetime"),
        REF,
    ],
    "elec_meter_fault_bescom_ka": [
        _f("test_action", "Meter action", "choice", options=["meter tested", "meter replaced"]),
        _f("test_result", "Test result / new meter details", min_len=15),
        _f("test_date", "Date of test or replacement", "datetime"),
        _f("test_report_ref", "Test report / replacement reference", "ref"),
    ],
    "elec_new_connection_bescom_ka": [
        _f("connection_status", "Connection status", "choice", options=["connection released", "sanctioned, work pending"], must="connection released"),
        _f("released_on", "Released on", "datetime"),
        _f("delay_reason", "Reason for the delay", min_len=10),
        REF,
    ],
    "ration_pds_ka": [
        _f("issue_investigated", "Issue investigated", min_len=15),
        _f("action_taken", "Action taken", min_len=20, hint="e.g. stock issued at FPS no. ..., biometric override authorised"),
        _f("outcome", "Outcome", "choice",
           options=["ration supplied", "entitlement corrected", "card details updated", "action taken against shop", "not eligible (explained)"]),
        _f("quantity_kg", "Quantity supplied (kg)", "amount", when=("outcome", "ration supplied")),
        REF,
    ],
    "ekhata_gba_ka": [
        _f("records_verified", "Property & deed records verified", min_len=15,
           hint="e.g. Sale Deed, SAS tax paid receipt, EC and Aadhaar e-KYC checked against e-Aasthi register"),
        _f("action_taken", "Revenue / ARO action taken", min_len=20,
           hint="e.g. Draft record corrected and Final e-Khata digitally signed by ARO"),
        _f("outcome", "Outcome", "choice",
           options=["final ekhata issued", "mutation approved", "draft record corrected", "b-to-a approved", "rejected with written reasons"]),
        _f("reference", "e-Aasthi order / Sakala GSC reference", "ref",
           hint="Approved ePID / Sakala disposal order or written endorsement reference"),
    ],
}


def form_for(card_id: Optional[str]) -> list[dict]:
    return FORMS.get(card_id or "", FORMS["elec_billing_bescom_ka"])


def _active(field: dict, values: dict) -> bool:
    w = field.get("when")
    return not w or (values.get(w[0]) or "").strip().lower() == w[1]


def _parse_dt(v: str) -> Optional[datetime]:
    v = (v or "").strip()
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            d = datetime.strptime(v, fmt)
            return d.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def validate(card_id: Optional[str], values: dict, filed_at: Optional[str] = None,
             disputed_amount: Optional[str] = None) -> dict[str, str]:
    """Field -> what is wrong. Empty dict = every required fact is recorded."""
    values = {k: ("" if v is None else str(v)) for k, v in (values or {}).items()}
    errors: dict[str, str] = {}
    filed = _parse_dt(filed_at or "") if filed_at else None
    now = datetime.now(timezone.utc)
    for fld in form_for(card_id):
        if not _active(fld, values):
            continue
        k, v = fld["key"], values.get(fld["key"], "").strip()
        if not v:
            if fld["required"]:
                errors[k] = f"Required: {fld['label'].lower().rstrip('?.')}."
            continue
        kind = fld["kind"]
        if kind == "choice":
            if v.lower() not in fld["options"]:
                errors[k] = f"Choose one of: {', '.join(fld['options'])}."
            elif fld.get("must") and v.lower() != fld["must"]:
                errors[k] = (f"A complaint can be resolved only when this is '{fld['must']}'. "
                             "Until then keep it In progress, or ask the citizen for information.")
        elif kind == "text" and len(v) < fld["min_len"]:
            errors[k] = f"Too short: describe the {fld['label'].lower()} in at least {fld['min_len']} characters."
        elif kind == "ref" and not REF_RE.match(v):
            errors[k] = "Give the reference number as printed (3-40 letters, digits, / - .)."
        elif kind == "amount":
            try:
                amt = float(v.replace(",", "").replace("₹", ""))
                if amt < 0:
                    raise ValueError
                if k == "revised_amount" and disputed_amount:
                    try:
                        if amt >= float(str(disputed_amount).replace(",", "")):
                            errors[k] = f"The revised amount should be lower than the disputed Rs {disputed_amount}; if it is not, choose 'bill found correct'."
                    except ValueError:
                        pass
            except ValueError:
                errors[k] = "Enter a number."
        elif kind == "datetime":
            d = _parse_dt(v)
            if not d:
                errors[k] = "Enter a date (and time), e.g. 2026-12-12 16:30."
            elif d > now.replace(hour=23, minute=59):
                errors[k] = "This date is in the future."
            elif filed and d.date() < filed.date():
                errors[k] = "This date is before the complaint was filed."
    return errors


def facts_text(card_id: Optional[str], values: dict) -> str:
    """The recorded facts as one line, for the flag-coverage check and the record."""
    out = []
    for fld in form_for(card_id):
        v = (values or {}).get(fld["key"])
        if v and _active(fld, values):
            out.append(f"{fld['label']}: {v}")
    return ". ".join(out)
