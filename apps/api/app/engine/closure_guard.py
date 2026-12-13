"""3-layer Proof of Resolution gate (blueprint section 7A)."""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel

from .common import fmt_amount, numbers_in

MECHANICAL_PHRASES = ("checked and closed", "bill is correct", "resolved", "no issue found",
                      "closed", "done", "ok", "issue resolved", "verified and closed")
PROOF_FLAGS = ("high_bill_discrepancy", "due_date_violation_15d", "supply_interruption",
               "disconnection_without_notice", "disconnection_disputed", "meter_fault_reported",
               "meter_test_overdue_30d", "new_connection_delay", "new_connection_pending",
               "disconnected_despite_payment", "ration_not_given", "ration_short_supply",
               "ration_biometric_denial", "ration_card_modification_issue", "ration_grievance",
               "khata_sakala_delay_30d", "khata_mutation_rejected", "khata_record_mismatch",
               "khata_b_to_a_pending", "khata_final_pending")


class ClosureChecklist(BaseModel):
    addresses_discrepancy: bool
    has_supporting_proof: bool
    not_mechanical_boilerplate: bool


class ClosureDecision(BaseModel):
    allowed: bool
    risk_level: Literal["pass", "blocked"]
    checklist: ClosureChecklist
    officer_warning: str
    next_escalation_preview: Optional[str] = None
    coverage: list[dict] = []
    field_errors: dict[str, str] = {}
    missing: list[str] = []


def _has_number_or_date(text: str) -> bool:
    return bool(numbers_in(text))


def layer1_proof(flags: list[str], revised_amount, inspection_ref) -> bool:
    if any(f in PROOF_FLAGS for f in flags):
        return revised_amount is not None or bool((inspection_ref or "").strip())
    return True


APOLOGY_PROMISE = re.compile(r"\b(sorry|apolog\w*|regret\w*|inconvenience|we will|we shall|will be (?:done|solved|resolved|fixed)|"
                             r"make sure|going to|soon|shortly|as early as possible|asap|within \d+ ?(?:hours?|hrs?|days?|mins?))\b")
DONE_WORDS = re.compile(r"\b(restored|replaced|repaired|corrected|revised|recalculated|tested|supplied|issued|distributed|"
                        r"reconnected|inspected|found|checked|verified|re-?read|released|energi[sz]ed|updated|refunded|"
                        r"credited|waived|changed|installed|completed)\b")


def layer2_boilerplate(note: str) -> bool:
    n = (note or "").strip()
    if len(n) < 25:
        return False
    low_n = n.lower()
    if APOLOGY_PROMISE.search(low_n) and not DONE_WORDS.search(low_n):
        return False  # an apology or a promise ("we will solve it within 2 hours") records nothing that was done
    low = re.sub(r"[^a-z ]", " ", n.lower())
    low = re.sub(r"\s+", " ", low).strip()
    if any(re.search(rf"\b{re.escape(p)}\b", low) for p in MECHANICAL_PHRASES) and not _has_number_or_date(n):
        return False
    return True


# Deterministic keywords per flag used when the LLM is unavailable, and as a floor for the LLM.
FLAG_KEYWORDS = {
    "high_bill_discrepancy": ["meter", "reading", "revised", "excess", "spike", "estimated", "average", "recalculat",
                              "inspection", "faulty", "wrong", "correct", "rs", "₹"],
    "due_date_violation_15d": ["due date", "extended", "15", "notice", "deadline"],
    "arrears_beyond_2y": ["arrear", "waived", "two year", "2 year", "section 56"],
    "supply_interruption": ["restored", "restore", "transformer", "fault", "line", "fuse", "repaired", "cable",
                            "supply resumed", "power back"],
    "disconnection_without_notice": ["reconnected", "reconnect", "notice", "restored", "served on"],
    "disconnected_despite_payment": ["reconnected", "reconnect", "receipt", "paid", "payment", "restored",
                                     "dues", "fuse"],
    "ration_not_given": ["supplied", "distributed", "given", "issued", "kg", "allowance", "stock"],
    "ration_short_supply": ["supplied", "balance", "kg", "given", "issued", "distributed", "stock"],
    "ration_biometric_denial": ["otp", "override", "manual", "supplied", "given", "authenticat", "kg"],
    "ration_card_modification_issue": ["updated", "added", "corrected", "restored", "card", "modified", "approved"],
    "ration_grievance": ["supplied", "given", "kg", "issued", "action", "shop", "card"],
    "khata_sakala_delay_30d": ["issued", "approved", "disposed", "signed", "ekhata", "e-khata", "khata", "sakala", "order"],
    "khata_mutation_rejected": ["mutation", "approved", "recorded", "reason", "endorsement", "deed", "transfer", "ekhata", "e-khata"],
    "khata_record_mismatch": ["corrected", "rectified", "name", "area", "dimension", "updated", "draft", "final", "ekhata", "e-khata"],
    "khata_b_to_a_pending": ["converted", "approved", "a-khata", "a khata", "issued", "endorsement", "order"],
    "khata_final_pending": ["issued", "approved", "signed", "final", "ekhata", "e-khata", "order"],
    "disconnection_disputed": ["reconnected", "reconnect", "notice", "restored", "dues"],
    "meter_fault_reported": ["meter", "tested", "test report", "replaced", "accuracy", "calibrat"],
    "meter_test_overdue_30d": ["tested", "test report", "replaced", "test"],
    "new_connection_delay": ["released", "connection given", "energised", "energized", "sanctioned", "meter installed",
                             "reason for delay"],
    "new_connection_pending": ["released", "connection given", "energised", "energized", "sanctioned", "meter installed"],
}


def _deterministic_coverage(flags: list[str], note: str, revised_amount) -> list[dict]:
    low = note.lower()
    out = []
    for f in flags:
        kws = FLAG_KEYWORDS.get(f, [])
        hit = next((k for k in kws if k in low), None)
        if f == "high_bill_discrepancy" and revised_amount is not None and fmt_amount(float(revised_amount)) in numbers_in(note):
            hit = hit or fmt_amount(float(revised_amount))
        span = None
        if hit:
            i = low.find(hit)
            s, e = max(0, i - 30), min(len(note), i + len(hit) + 30)
            span = note[s:e]
        out.append({"flag": f, "covered": bool(hit), "span": span, "method": "keyword"})
    return out


def layer3_coverage(flags: list[str], note: str, revised_amount, llm=None) -> list[dict]:
    """Bounded JSON LLM: map each flag to a verbatim span in the note. Spans are verified deterministically."""
    if not flags:
        return []
    if llm is not None:
        try:
            res = llm.json(
                system=("You check whether an officer's resolution note addresses each flagged issue. "
                        "For each flag return {flag, covered, span} where span is copied VERBATIM from the note "
                        "or null. Do not judge legality. Output JSON {\"items\": [...]} only."),
                user={"flags": flags, "resolution_note": note},
            )
            items = []
            for it in res.get("items", []):
                span = it.get("span")
                ok = bool(it.get("covered")) and bool(span) and span.strip().lower() in note.lower()
                items.append({"flag": it.get("flag"), "covered": ok, "span": span if ok else None, "method": "llm"})
            if {i["flag"] for i in items} >= set(flags):
                return items
        except Exception:
            pass
    return _deterministic_coverage(flags, note, revised_amount)


def evaluate(audit_result: dict, resolution_note: str, revised_amount=None, inspection_ref: str | None = None,
             llm=None, card_id: str | None = None, form: dict | None = None, filed_at: str | None = None,
             disputed_amount=None) -> ClosureDecision:
    """form=None keeps the original generic gate (revised amount or inspection ref). With a form, the proof layer is
    the issue-specific form for the complaint type (resolution_forms), so an outage never needs a revised bill."""
    from . import resolution_forms
    flags = [f["code"] for f in (audit_result or {}).get("flags", [])]
    field_errors: dict[str, str] = {}
    if form is None:
        proof = layer1_proof(flags, revised_amount, inspection_ref)
        facts = ""
    else:
        field_errors = resolution_forms.validate(card_id, form, filed_at, disputed_amount)
        proof = not field_errors
        facts = resolution_forms.facts_text(card_id, form)
    not_mech = layer2_boilerplate(resolution_note)
    text = ((resolution_note or "") + ". " + facts).strip(". ")
    coverage = layer3_coverage(flags, text, revised_amount or (form or {}).get("revised_amount"), llm) if not_mech else \
        [{"flag": f, "covered": False, "span": None, "method": "skipped"} for f in flags]
    addresses = all(c["covered"] for c in coverage) if flags else not_mech
    checklist = ClosureChecklist(addresses_discrepancy=addresses, has_supporting_proof=proof,
                                 not_mechanical_boilerplate=not_mech)
    allowed = all([addresses, proof, not_mech])
    missing: list[str] = []
    if not proof:
        missing.append("fill the required facts for this complaint type" if form is not None
                       else "attach a revised bill amount or inspection reference")
    if not not_mech:
        missing.append("write a specific note to the citizen: what was found, what was done, with numbers or dates "
                       "(an apology or a promise is not a resolution)")
    if not addresses:
        unc = [c["flag"] for c in coverage if not c["covered"]]
        missing.append("explain how each flagged issue was resolved" + (f" (not yet covered: {', '.join(unc)})" if unc else ""))
    if allowed:
        warning = "Proof of Resolution complete. Closure allowed; citizen will be asked to accept or dispute."
        preview = None
    else:
        preview = "Consumer Grievance Redressal Forum (CGRF - Form A)"
        if card_id:
            try:
                from .interview_state import load_card
                route = load_card(card_id).get("escalation_route") or []
                if len(route) > 1:
                    preview = route[1]["forum"]
            except Exception:
                pass
        warning = ("Closure blocked: " + "; ".join(missing) +
                   f". Closing without proof may be disputed by the citizen and escalated to {preview}.")
    return ClosureDecision(allowed=allowed, risk_level="pass" if allowed else "blocked", checklist=checklist,
                           officer_warning=warning, next_escalation_preview=preview, coverage=coverage,
                           field_errors=field_errors, missing=missing)
