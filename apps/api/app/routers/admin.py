"""Officer GovOps desk endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..engine import closure_guard, lifecycle as L, messages, resolution_forms
from ..engine.interview_state import load_card
from ..services import translate
from ..services.llm_client import get_llm
from ..store import get_store
from .cases import _tts, escalate
from .common import fields_dict, full_case, load_case, traced

from .. import auth

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(auth.require_officer)])
FEEDBACK = {"accept": {"en": "Accept", "kn": "ಸ್ವೀಕರಿಸಿ", "hi": "स्वीकार"},
            "dispute": {"en": "Dispute", "kn": "ಆಕ್ಷೇಪಿಸಿ", "hi": "विवाद"}}
IN_PROGRESS = L.DRAFTING  # the citizen is still preparing it
STAGE = {**{k: "drafting" for k in L.DRAFTING}, **{k: "new" for k in L.SECTIONS["new"]}, "under_review": "under_review",
         "in_progress": "in_progress", "awaiting_info": "awaiting_info", "resolved": "resolved", "closed": "closed",
         "rejected": "closed"}
SLA_RUNNING = L.OPEN + L.ACTIVE  # the clock is paused while the citizen is asked for information


def _enrich(c: dict) -> dict:
    """Location, the verified office for it, and a stage bucket, for the central desk and its filters."""
    from ..engine import locations, offices
    f = fields_dict(c["id"])
    c.setdefault("fields", f)
    loc = f.get("taluk") or c.get("taluk") or ""
    card_id = c.get("card_id") or "elec_billing_bescom_ka"
    chk = locations.check(loc, c.get("department")) if loc else {"ok": False}
    off = offices.lookup(card_id, loc) if loc else None
    c["location"] = loc
    c["place"] = chk.get("place") if chk.get("ok") else None
    c["district"] = chk.get("district") if chk.get("ok") else None
    c["office"] = (f"{off['office']} · {off['lines'][0]}" if off and off.get("lines") else off["office"]) if off else None
    c["division"] = off.get("division") if off else None
    c["stage"] = STAGE.get(c["status"], "new")
    c["assigned_to"] = (c.get("officer_action") or {}).get("assigned_to")
    c["department"] = auth.dept_of(c)
    c["citizen_name"] = f.get("consumer_name") or f.get("name") or ""
    uid = c.get("user_id") or ""
    phone = uid.split(":", 1)[1] if uid.startswith("phone:") else ""
    c["phone_masked"] = f"******{phone[-4:]}" if phone else ""
    c["_phone"] = phone  # search only; never returned
    c["_f"] = f
    c.update(_sla(c, card_id))
    return c


def _sla(c: dict, card_id: str) -> dict:
    """Days left before the first escalation stage of the verified route (counted from filing)."""
    from datetime import datetime, timezone
    if c["status"] not in SLA_RUNNING:
        return {"filed_at": None, "sla_days": None, "sla_days_left": None, "overdue": False, "demo_days": 0}
    try:
        route = load_card(card_id)["escalation_route"]
    except Exception:
        route = []
    days = next((st["days"] for st in route if st.get("stage") == "utility"), route[0]["days"] if route else 30)
    filed = next((e["created_at"] for e in get_store().list_events(c["id"])
                  if e["event_type"] in ("filed_pilot_govops", "filed_with_receipt")), None) or c.get("updated_at")
    try:
        t0 = datetime.fromisoformat(str(filed).replace("Z", "+00:00"))
        if t0.tzinfo is None:
            t0 = t0.replace(tzinfo=timezone.utc)
        elapsed = (datetime.now(timezone.utc) - t0).total_seconds() / 86400 + (c.get("clock_offset_days") or 0)
    except Exception:
        elapsed = c.get("clock_offset_days") or 0
    left = round(days - elapsed, 1)
    return {"filed_at": filed, "sla_days": days, "sla_days_left": left,
            "demo_days": c.get("clock_offset_days") or 0,  # simulated days included in this countdown (demo only)
            "overdue": left < 0 or c["status"] == "escalated"}


def _amount(c: dict) -> float:
    v = (c.get("_f") or {}).get("disputed_amount")
    try:
        return float(str(v).replace(",", "").replace("₹", ""))
    except (TypeError, ValueError):
        return 0.0


def _matches_query(c: dict, q: str) -> bool:
    q = q.strip().lower()
    digits = "".join(ch for ch in q if ch.isdigit())
    f = c.get("_f") or {}
    hay = " ".join(str(x or "") for x in (c.get("docket_number"), c.get("citizen_name"), f.get("account_id"),
                                          f.get("ration_card_number"), f.get("epid"), c.get("location"), c.get("title"))).lower()
    return q in hay or (len(digits) >= 4 and digits in (c.get("_phone") or ""))


def _public(c: dict) -> dict:
    c.pop("_phone", None)
    c.pop("_f", None)
    return c


def _matches_location(c: dict, q: str) -> bool:
    q = q.strip().lower()
    hay = " ".join(str(c.get(k) or "") for k in ("location", "place", "district", "office", "division")).lower()
    return q in hay


@router.get("/cases")
def list_cases_route(scope: str = "all", department: Optional[str] = None, location: Optional[str] = None,
                     status: Optional[str] = None, q: Optional[str] = None, sort: str = "recent", limit: int = 500,
                     user: dict = Depends(auth.require_officer)):
    return list_cases(user, scope, department, location, status, q, sort, limit)


def list_cases(user: Optional[dict], scope: str = "all", department: Optional[str] = None, location: Optional[str] = None,
               status: Optional[str] = None, q: Optional[str] = None, sort: str = "recent", limit: int = 500):
    """The desk for the officer's department (a central login sees all). scope: all | new | under_review | in_progress |
    awaiting_info | resolved | closed | drafting | pending | todo | waiting | done | overdue | filed.
    q searches docket, citizen name, account / card number, place, or phone digits. sort: recent | sla | amount | oldest."""
    mine = auth.officer_dept(user)
    if mine != "all":
        department = mine  # the token decides; a department filter from the request cannot widen it
    out = []
    for c in get_store().list_cases(limit):
        if c["status"] in IN_PROGRESS and not c.get("department"):
            continue  # an empty chat (no department picked yet) is not a case
        if scope in L.SECTIONS and c["status"] not in L.SECTIONS[scope]:
            continue
        if scope == "filed" and c["status"] in L.DRAFTING:
            continue
        if scope == "overdue" and c["status"] not in SLA_RUNNING:
            continue
        if status and c["status"] != status:
            continue
        c = _enrich(c)
        if department and c["department"] != department:
            continue
        if location and not _matches_location(c, location):
            continue
        if scope == "overdue" and not c["overdue"]:
            continue
        if q and not _matches_query(c, q):
            continue
        out.append(c)
    if sort == "sla":
        out.sort(key=lambda c: (c["sla_days_left"] is None, c["sla_days_left"] if c["sla_days_left"] is not None else 0))
    elif sort == "amount":
        out.sort(key=_amount, reverse=True)
    elif sort == "oldest":
        out.sort(key=lambda c: c.get("created_at") or "")
    return [_public(c) for c in out]


@router.get("/facets")
def facets(user: dict = Depends(auth.require_officer)):
    """Counts for the desk, all from stored cases: sections, departments and locations (place, and BESCOM division)."""
    from collections import Counter
    cases = list_cases(user, limit=500)
    places, divisions = Counter(), Counter()
    for c in cases:
        if c.get("place"):
            places[c["place"]] += 1
        elif c.get("location"):
            places[c["location"]] += 1
        if c.get("division"):
            divisions[c["division"] + " Division"] += 1
    running = [c for c in cases if c["status"] in SLA_RUNNING]
    stages = Counter(c["stage"] for c in cases)
    return {
        "department": auth.officer_dept(user),
        "kpis": {"total": sum(c["stage"] != "drafting" for c in cases), "new": stages["new"],
                 "pending": sum(c["status"] in L.SECTIONS["pending"] for c in cases),
                 "under_review": stages["under_review"], "in_progress": stages["in_progress"],
                 "awaiting_info": stages["awaiting_info"], "overdue": sum(c["overdue"] for c in running),
                 "due_soon": sum((not c["overdue"]) and c["sla_days_left"] is not None and c["sla_days_left"] <= 3 for c in running),
                 "resolved": stages["resolved"], "closed": stages["closed"], "drafting": stages["drafting"],
                 "todo": sum(c["status"] in L.SECTIONS["todo"] for c in cases),
                 "waiting": sum(c["status"] in L.SECTIONS["waiting"] for c in cases),
                 "done": sum(c["status"] in L.SECTIONS["done"] for c in cases)},
        "total": len(cases),
        "stages": stages,
        "departments": Counter(c["department"] for c in cases),
        "locations": [{"label": k, "count": v} for k, v in places.most_common()]
                     + [{"label": k, "count": v} for k, v in divisions.most_common()],
    }


CSV_COLS = ["docket_number", "status", "stage", "department", "complaint", "citizen_name", "phone_masked", "location",
            "district", "office", "division", "account_or_card", "amount", "sla_days_left", "overdue", "created_at", "updated_at"]


@router.get("/export.csv")
def export_csv(scope: str = "all", department: Optional[str] = None, location: Optional[str] = None,
               q: Optional[str] = None, sort: str = "recent", user: dict = Depends(auth.require_officer)):
    """The filtered desk as a spreadsheet (phone numbers masked)."""
    import csv
    import io
    from fastapi.responses import Response
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_COLS)
    w.writeheader()
    for c in list_cases(user, scope, department, location, None, q, sort):
        f = fields_dict(c["id"])
        w.writerow({**{k: c.get(k) for k in CSV_COLS}, "complaint": c.get("card_id"),
                    "account_or_card": f.get("account_id") or f.get("ration_card_number") or f.get("epid") or "",
                    "amount": f.get("disputed_amount") or ""})
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="steno-cases.csv"'})


def _officer_case(case_id: str, user: dict) -> dict:
    c = load_case(case_id)
    auth.check_department(c, user)
    return c


@router.get("/cases/{case_id}")
def get_case(case_id: str, user: dict = Depends(auth.require_officer)):
    _officer_case(case_id, user)
    c = _enrich(full_case(case_id))
    c["route"] = load_card(c["card_id"])["escalation_route"]
    c["traces"] = get_store().list_traces(case_id)
    c["messages"] = [{"role": m.get("sender"), "text": m.get("content") or "", "kind": m.get("message_type"),
                      "created_at": m.get("created_at")} for m in get_store().list_messages(case_id)]
    c["history"] = L.history(case_id)
    from ..engine import documents as D
    D.ensure(case_id)
    c["documents"] = [D.public(d) for d in get_store().list_documents(case_id=case_id)]
    c["resolution_form"] = resolution_forms.form_for(c["card_id"])
    c["allowed_actions"] = _allowed_actions(c["status"])
    return _public(c)


def _allowed_actions(status: str) -> list[str]:
    nxt = L.ALLOWED.get(status, set())
    acts = []
    if "under_review" in nxt:
        acts.append("review")
    if "in_progress" in nxt and status != "awaiting_info":
        acts.append("take")
    if "awaiting_info" in nxt:
        acts.append("request_info")
    if "resolved" in nxt:
        acts.append("resolve")
    if "rejected" in nxt:
        acts.append("reject")
    if status == "resolved":
        acts.append("close")
    return acts


class ActionBody(BaseModel):
    action: str  # review | take | request_info | reject | close
    note: str = ""


@router.post("/cases/{case_id}/action")
def case_action(case_id: str, body: ActionBody, user: dict = Depends(auth.require_officer)):
    """Lifecycle moves other than resolve. Each is checked against the lifecycle and recorded in the history."""
    c = _officer_case(case_id, user)
    name = user.get("name") or "officer"
    lang = c["language"]
    s = get_store()
    note = (body.note or "").strip()
    if body.action not in _allowed_actions(c["status"]):
        raise HTTPException(409, f"'{body.action}' is not possible while the complaint is '{c['status']}'")
    if body.action == "review":
        L.transition(case_id, "under_review", "officer", name, note)
    elif body.action == "take":
        oa = {**(c.get("officer_action") or {}), "assigned_to": name}
        L.transition(case_id, "in_progress", "officer", name, note or f"Assigned to {name}", {"officer_action": oa})
        s.add_message(case_id, "assistant", messages.render("status_in_progress", lang), "status_update")
    elif body.action == "request_info":
        if len(note) < 15:
            raise HTTPException(422, "write the question for the citizen (at least 15 characters)")
        q = translate.translate(note, lang)["text"]
        L.transition(case_id, "awaiting_info", "officer", name, note)
        text = messages.render("status_awaiting_info", lang, question=q)
        s.add_message(case_id, "assistant", text, "status_update", _tts(text, lang))
    elif body.action == "reject":
        if len(note) < 25 or not closure_guard.layer2_boilerplate(note):
            raise HTTPException(422, "give the specific reason for rejecting (at least 25 characters, not a stock phrase)")
        reason = translate.translate(note, lang)["text"]
        text = messages.render("status_rejected", lang, reason=reason.rstrip(". "))
        L.transition(case_id, "rejected", "officer", name, note, {"voice_update_text": text})
        s.add_message(case_id, "assistant", text, "status_update", _tts(text, lang))
    elif body.action == "close":
        L.transition(case_id, "closed", "officer", name, note or "Closed by officer after the resolution")
        s.add_message(case_id, "assistant", messages.render("status_closed", lang), "status_update")
    return get_case(case_id, user)


class ResolveBody(BaseModel):
    resolution_note: str
    form: Optional[dict] = None          # the issue-specific facts (resolution_forms)
    revised_amount: Optional[float] = None   # older clients: mapped into the form
    inspection_ref: Optional[str] = None
    officer_name: Optional[str] = None
    dry_run: bool = False  # live checklist preview: evaluate only, change nothing


def _form_from(body: ResolveBody, card_id: str) -> dict:
    form = dict(body.form or {})
    if body.inspection_ref and not form.get("reference"):
        form["reference"] = body.inspection_ref
    if body.revised_amount is not None and card_id == "elec_billing_bescom_ka":
        form.setdefault("outcome", "bill corrected")
        form.setdefault("revised_amount", str(body.revised_amount))
    return form


def _filed_at(case_id: str) -> Optional[str]:
    return next((e["created_at"] for e in get_store().list_events(case_id)
                 if e["event_type"] in ("filed_pilot_govops", "filed_with_receipt")), None)


def _voice_back(c: dict, form: dict, note: str) -> str:
    """The citizen's update, built from what the officer recorded, in the citizen's language."""
    lang = c["language"]
    card = c.get("card_id") or "elec_billing_bescom_ka"
    reason = translate.translate(note, lang)["text"].rstrip(". ")
    ref = form.get("reference") or form.get("test_report_ref") or form.get("revised_bill_ref") or "—"
    fields = fields_dict(c["id"])
    if card == "elec_no_supply_bescom_ka":
        return messages.render("voice_back_outage", lang, when=form.get("restored_at", ""), ref=ref, reason=reason)
    if card == "elec_billing_bescom_ka":
        if (form.get("outcome") or "").lower() == "bill corrected":
            return messages.render("voice_back_revised", lang, old=fields.get("disputed_amount") or "—",
                                   new=form.get("revised_amount"), reason=reason)
        return messages.render("voice_back_bill_correct", lang, ref=ref, reason=reason)
    if card == "elec_disconnection_bescom_ka":
        return messages.render("voice_back_reconnected", lang, when=form.get("reconnected_at", ""), ref=ref, reason=reason)
    if card == "elec_meter_fault_bescom_ka":
        return messages.render("voice_back_meter", lang, ref=ref, reason=reason)
    if card == "elec_new_connection_bescom_ka":
        return messages.render("voice_back_connection", lang, when=form.get("released_on", ""), ref=ref, reason=reason)
    if card.startswith("ration"):
        return messages.render("voice_back_ration", lang, ref=ref, reason=reason)
    if card.startswith(("ekhata", "khata")):
        return messages.render("voice_back_khata", lang, ref=ref, reason=reason)
    return messages.render("voice_back_inspection", lang, ref=ref, reason=reason)


@router.post("/cases/{case_id}/resolve")
def resolve(case_id: str, body: ResolveBody, user: dict = Depends(auth.require_officer)):
    s = get_store()
    c = _officer_case(case_id, user)
    if "resolved" not in L.ALLOWED.get(c["status"], set()):
        raise HTTPException(409, f"case is not open for officer action (status {c['status']})")
    card_id = c.get("card_id") or "elec_billing_bescom_ka"
    form = _form_from(body, card_id)
    fields = fields_dict(case_id)
    args = dict(card_id=card_id, form=form, filed_at=_filed_at(case_id), disputed_amount=fields.get("disputed_amount"))
    if body.dry_run:
        d = closure_guard.evaluate(c.get("audit_result") or {}, body.resolution_note, llm=None, **args)
        return {"decision": d.model_dump(), "preview": True}
    llm = get_llm() if get_llm().available else None
    with traced(case_id, "closure_guard", body.model_dump()) as tr:
        decision = closure_guard.evaluate(c.get("audit_result") or {}, body.resolution_note, llm=llm, **args)
        tr["out"] = decision.model_dump()
    if not decision.allowed:
        s.add_event(case_id, "closure_blocked", "officer", {"note": body.resolution_note, "form": form,
                                                           "checklist": decision.checklist.model_dump(),
                                                           "field_errors": decision.field_errors})
        return {"decision": decision.model_dump(), "case": full_case(case_id)}

    name = body.officer_name or user.get("name") or "officer"
    text = _voice_back(c, form, body.resolution_note)
    audio = _tts(text, c["language"])
    oa = {**(c.get("officer_action") or {}), "resolution_note": body.resolution_note, "resolution_form": form,
          "revised_amount": form.get("revised_amount"), "inspection_ref": form.get("reference"),
          "officer_name": name, "closure_decision": decision.model_dump(), "resolved_by": name}
    L.transition(case_id, "resolved", "officer", name, body.resolution_note,
                 {"officer_action": oa, "voice_update_text": text, "voice_update_audio_url": audio},
                 event="officer_resolved_voice_back", extra={"form": form})
    # pushed into the citizen's own conversation: hear it, then Accept (closes) or Dispute (reopens)
    lang = c["language"]
    s.add_message(case_id, "assistant", text, "status_update", audio, [],
                  {"choices": [{"kind": "feedback", "value": k, "label": v[lang]} for k, v in FEEDBACK.items()]})
    try:
        from ..engine import documents
        documents.snapshot_resolution(case_id)
    except Exception as e:  # noqa: BLE001
        s.add_event(case_id, "document_store_failed", "steno", {"error": str(e)[:300]})
    return {"decision": decision.model_dump(), "case": full_case(case_id)}


class VoiceFillBody(BaseModel):
    text: str


@router.post("/cases/{case_id}/voice-fill")
def voice_fill(case_id: str, body: VoiceFillBody, user: dict = Depends(auth.require_officer)):
    """The officer speaks once; Steno fills every field of this issue's resolution form and the note. Nothing is
    saved or sent: the officer reviews the filled form and presses Send, and closure_guard checks it as usual."""
    from ..engine import officer_voice
    c = _officer_case(case_id, user)
    text = (body.text or "").strip()[:4000]
    if not text:
        raise HTTPException(422, "say what you found and what you did")
    llm = get_llm() if get_llm().available else None
    out = officer_voice.fill(c.get("card_id") or "elec_billing_bescom_ka", text, llm=llm)
    get_store().add_event(case_id, "officer_voice_fill", "officer", {"filled": out["filled"], "source": out["source"]})
    return out


class ClockBody(BaseModel):
    days: int = 16


@router.post("/cases/{case_id}/demo-clock")
def demo_clock(case_id: str, body: ClockBody, user: dict = Depends(auth.require_officer)):
    """DEMO ONLY. Simulates days passing for the SLA view; real timestamps are never changed, every event is tagged
    demo_simulation, and the desk labels any deadline that includes simulated days."""
    s = get_store()
    c = _officer_case(case_id, user)
    offset = (c.get("clock_offset_days") or 0) + body.days
    s.update_case(case_id, {"clock_offset_days": offset})
    s.add_event(case_id, "demo_clock_advanced", "demo_simulation", {"days": body.days, "total_offset": offset})
    utility_days = next(st["days"] for st in load_card(c["card_id"])["escalation_route"] if st["stage"] == "utility")
    if c["status"] == "submitted" and offset >= utility_days:
        return escalate(case_id, "demo_simulation",
                        f"No resolution from BESCOM within {utility_days} days (demo simulation)")
    return full_case(case_id)
