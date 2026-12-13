"""Citizen-side endpoints (blueprint section 9)."""
from __future__ import annotations

import random
import re
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Request
from pydantic import BaseModel

from .. import config
from ..engine import classify, correction, evidence_auditor, intake, interview_state, messages, offices
from ..engine.drafting import compile_draft
from ..engine.interview_state import load_card
from ..services import sarvam_stt, sarvam_tts, sarvam_vision
from ..store import get_store
from .common import fields_dict, full_case, load_case, traced

from .. import auth


def _owner_guard(request: Request, case_id: Optional[str] = None, user: Optional[dict] = Depends(auth.current_user)) -> None:
    """Cases created from a citizen login can be read only by that citizen or an officer of its department, and
    changed only by the citizen (officers change cases from the officer desk)."""
    if case_id:
        c = get_store().get_case(case_id)
        if c:
            (auth.check_citizen_write if request.method != "GET" else auth.check_owner)(c, user)


router = APIRouter(prefix="/cases", tags=["cases"], dependencies=[Depends(_owner_guard)])
Lang = Literal["kn", "hi", "en"]


class CreateCase(BaseModel):
    language: Lang = "kn"
    text: Optional[str] = None
    taluk: Optional[str] = None


def _state(case_id: str) -> dict:
    raw = {f["field_key"]: {"value": f["field_value"], "confirmed": f["confirmed"], "origin": f["origin"]}
           for f in get_store().get_fields(case_id)}
    return interview_state.state(raw, load_case(case_id).get("card_id") or classify.DEFAULT)


def _ingest_text(case_id: str, text: str, language: str, allow_reclassify: bool = True) -> dict:
    s = get_store()
    from ..engine import asr_fix
    heard = text
    text, fixes = asr_fix.clean(text)  # "फस" -> "फ्यूज़": the classifier and extractor read the cleaned words
    with traced(case_id, "intake.extract", {"text": text, "heard": heard, "asr_fixes": fixes, "language": language}) as tr:
        found, method = intake.extract(text, language)
        tr["out"] = {"fields": found, "method": method}
    c = load_case(case_id)
    card_id = c.get("card_id") or classify.DEFAULT
    decision = None
    # Pick the complaint type while the complaint is still being described (before the draft is compiled).
    if allow_reclassify and c.get("status") == "draft" and (c.get("department") or "electricity") == "electricity":
        with traced(case_id, "classify.decide", {"text": text}) as tr:
            decision = classify.decide(text, found)
            tr["out"] = decision
        new_card = decision["card"]
        if decision.get("clarify") or decision["source"] == "unsure":
            s.add_event(case_id, "complaint_type_unclear", "steno", {k: decision.get(k) for k in
                                                                    ("clarify", "source", "llm", "keywords", "confidence")})
        if new_card and new_card != card_id:
            card = load_card(new_card)
            s.update_case(case_id, {"card_id": new_card, "authority_name": card["authority"]["name"],
                                    "missing_evidence": ["bill_photo"] if card.get("needs_bill_photo") else []})
            s.add_event(case_id, "complaint_type_detected", "steno", {"card_id": new_card, "from": card_id})
            card_id = new_card
    card = load_card(card_id)
    if card_id == "ration_pds_ka":
        from ..engine.answers import ration_extract
        for k, v in ration_extract(text).items():
            found.setdefault(k, v)
    elif card_id == "ekhata_gba_ka":
        from ..engine.answers import khata_extract
        for k, v in khata_extract(text).items():
            found.setdefault(k, v)
    date_fields = card.get("date_fields", [])
    rel = found.pop("_relative_date", None)
    for k in ("complaint_type", "complaint_type_confidence", "complaint_type_evidence"):
        found.pop(k, None)
    if card_id != classify.DEFAULT:
        # explicit dates were parsed as bill/due date; for other complaint types they mean the card's own dates
        for src, dst in zip(("bill_date", "due_date"), date_fields):
            if found.get(src) and not found.get(dst):
                found[dst] = found.pop(src)
        found.pop("bill_date", None)
        found.pop("due_date", None)
        if rel and date_fields and not found.get(date_fields[0]):
            found[date_fields[0]] = rel
    allowed = {f["key"] for f in card["required_fields"]} | {"issue_summary_en", "arrears_since"}
    existing = fields_dict(case_id)
    for k, v in found.items():
        if k == "issue_summary_en" or k not in allowed:
            continue
        if v and k not in existing:  # never overwrite a value the citizen already has
            v = _normalise_field(k, str(v), c.get("department"))
            if v:
                s.upsert_field(case_id, k, v, "speech")
    # the summary describes the problem: set it from the message that states the problem, never from a later
    # answer (an address or a date) that would overwrite it
    if found.get("issue_summary_en") and ("issue_summary_en" not in existing or found.get("complaint_type")):
        s.upsert_field(case_id, "issue_summary_en", found["issue_summary_en"], "speech")
    s.add_event(case_id, "citizen_spoke", "citizen", {"text": text, "extracted": list(found)})
    if decision is not None:
        found["_decision"] = decision
    return found


def _normalise_field(key: str, value: str, department: Optional[str]) -> Optional[str]:
    """Clean a value found by extraction / OCR. A location outside the working area is never saved."""
    from ..engine import answers, locations
    if key == "taluk":
        loc = locations.check(value, department)
        return loc["value"] if loc["ok"] else None
    if key in ("account_id", "disputed_amount", "previous_avg_amount", "bill_date", "due_date"):
        v = answers.parse_for_field(key, value)
        if v is None and key.endswith("_date"):
            v = answers.parse_for_field(key, re.sub(r"[-/.]", " ", value))  # "02-NOV-2026"
        if v and answers.check_id(key, v):
            return None  # wrong length for this id: never save it
        return v or None
    if key in ("ration_card_number", "epid"):
        v = answers.parse_for_field(key, value)
        return v if v and not answers.check_id(key, v) else None
    if key == "khata_applied_date":
        return answers.parse_for_field(key, value) or None
    return value.strip() or None


@router.post("")
def create_case(body: CreateCase):
    s = get_store()
    card = load_card(classify.DEFAULT)
    c = s.create_case({"language": body.language, "taluk": body.taluk, "authority_name": card["authority"]["name"]})
    s.add_event(c["id"], "case_created", "citizen", {"language": body.language})
    if body.text:
        _ingest_text(c["id"], body.text, body.language)
    if body.taluk:
        s.upsert_field(c["id"], "taluk", body.taluk, "typed")
    return {**full_case(c["id"]), "interview": _state(c["id"])}


class LanguageBody(BaseModel):
    language: Lang


@router.post("/{case_id}/language")
def set_language(case_id: str, body: LanguageBody):
    """The citizen can switch language at any time; replies, read-backs and Voice-Back follow it."""
    load_case(case_id)
    get_store().update_case(case_id, {"language": body.language})
    get_store().add_event(case_id, "language_changed", "citizen", {"language": body.language})
    return {**full_case(case_id), "interview": _state(case_id)}


class SpeakBody(BaseModel):
    text: str


@router.post("/{case_id}/speak")
def speak_text(case_id: str, body: SpeakBody):
    c = load_case(case_id)
    _ingest_text(case_id, body.text, c["language"])
    return {**full_case(case_id), "interview": _state(case_id)}


@router.post("/{case_id}/speak-audio")
async def speak_audio(case_id: str, audio: UploadFile = File(...)):
    c = load_case(case_id)
    data = await audio.read()
    if len(data) > config.MAX_AUDIO_BYTES:
        raise HTTPException(413, "clip too long")
    try:
        with traced(case_id, "sarvam_stt", {"bytes": len(data), "language": c["language"]}) as tr:
            res = sarvam_stt.transcribe(data, audio.filename or "clip.webm", c["language"], audio.content_type)
            tr["out"] = res
    except Exception as e:
        if "too short" in str(e):
            raise HTTPException(422, "nothing heard")
        raise HTTPException(503, f"speech service unavailable: {e}")
    _ingest_text(case_id, res["transcript"], c["language"])
    return {**full_case(case_id), "transcript": res["transcript"], "interview": _state(case_id)}


class FieldCorrection(BaseModel):
    field_key: Optional[str] = None
    value: Optional[str] = None
    utterance: Optional[str] = None  # spoken fix, e.g. "No, 4200 rupees, not 420"
    focus_field: Optional[str] = None


@router.post("/{case_id}/fields/correct")
def correct_field(case_id: str, body: FieldCorrection):
    s = get_store()
    load_case(case_id)
    if body.utterance:
        with traced(case_id, "correction.apply", body.model_dump()) as tr:
            res = correction.apply_correction(body.utterance, fields_dict(case_id), body.focus_field)
            tr["out"] = res
        if not res["applied"]:
            return {**full_case(case_id), "correction": res, "interview": _state(case_id)}
        s.upsert_field(case_id, res["field"], res["new"], "corrected", confirmed=False)
        s.add_event(case_id, "field_corrected", "citizen", res)
        return {**full_case(case_id), "correction": res, "interview": _state(case_id)}
    if not body.field_key or body.value is None:
        raise HTTPException(422, "field_key and value, or utterance, required")
    s.upsert_field(case_id, body.field_key, body.value, "typed")
    s.add_event(case_id, "field_corrected", "citizen", {"field": body.field_key, "new": body.value})
    return {**full_case(case_id), "interview": _state(case_id)}


class ConfirmBody(BaseModel):
    keys: Optional[list[str]] = None


@router.post("/{case_id}/fields/confirm")
def confirm_fields(case_id: str, body: ConfirmBody):
    get_store().confirm_fields(case_id, body.keys)
    get_store().add_event(case_id, "fields_confirmed", "citizen", {"keys": body.keys or "all"})
    return {**full_case(case_id), "interview": _state(case_id)}


@router.post("/{case_id}/bill")
async def upload_bill(case_id: str, photo: UploadFile = File(...)):
    s = get_store()
    c = load_case(case_id)
    data = await photo.read()
    if len(data) > config.MAX_PHOTO_BYTES:
        raise HTTPException(413, "photo too large (max 12 MB)")
    path = config.DATA_DIR / "bills" / f"{case_id}.jpg"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(data)
    with traced(case_id, "bill_vision", {"bytes": len(data)}) as tr:
        res = sarvam_vision.extract_bill(data, photo.filename or "bill.jpg", photo.content_type or "image/jpeg")
        tr["out"] = res
    existing = fields_dict(case_id)
    saved = []
    for k, v in (res.get("fields") or {}).items():
        if not v or k in existing:
            continue
        v = _normalise_field(k, str(v), c.get("department"))
        if v:
            s.upsert_field(case_id, k, v, "vision")
            saved.append(k)
    missing = [m for m in (c.get("missing_evidence") or []) if m != "bill_photo"]
    s.update_case(case_id, {"missing_evidence": missing})
    s.add_event(case_id, "bill_uploaded", "citizen", {"engine": res.get("engine"), "url": f"/bills/{case_id}.jpg",
                                                      "read": res.get("fields"), "errors": res.get("errors"),
                                                      "seconds": res.get("seconds")})
    return {**full_case(case_id), "vision": res, "saved_fields": saved, "interview": _state(case_id)}


def letter_meta(case_id: str, c: dict, fields: dict, card_id: str) -> dict:
    """From/To/Ref details for the formal letter. Office comes only from the official lists in the corpus."""
    sub = c.get("user_id") or ""
    phone = sub.split(":", 1)[1] if sub.startswith("phone:") else ""
    locality = fields.get("taluk") or c.get("taluk") or ""
    return {
        "phone": f"+91 {phone}" if phone else "",
        "locality": locality,
        "ref": c.get("docket_number") or f"STENO/{case_id[:8].upper()}",
        "date": datetime.now().strftime("%d %B %Y"),
        "office": offices.lookup(card_id, locality),
        "has_bill_photo": (config.DATA_DIR / "bills" / f"{case_id}.jpg").exists(),
    }


def build_draft(case_id: str) -> dict:
    """Recompile the letter on demand (picks up the docket number once filed). Does not change the case."""
    c = load_case(case_id)
    fields = fields_dict(case_id)
    card_id = c.get("card_id") or classify.DEFAULT
    audit = c.get("audit_result") or evidence_auditor.audit(fields, card_id=card_id)
    return compile_draft(fields, audit, fields.get("issue_summary_en", ""), card_id=card_id,
                         meta=letter_meta(case_id, c, fields, card_id))


@router.post("/{case_id}/draft")
def make_draft(case_id: str, with_audio: bool = True):
    s = get_store()
    c = load_case(case_id)
    fields = fields_dict(case_id)
    card_id = c.get("card_id") or classify.DEFAULT
    with traced(case_id, "evidence_auditor", {"card_id": card_id, **fields}) as tr:
        audit = evidence_auditor.audit(fields, card_id=card_id)
        tr["out"] = audit
    with traced(case_id, "claim_checker", {"fields": fields}) as tr:
        draft = compile_draft(fields, audit, fields.get("issue_summary_en", ""), card_id=card_id,
                              meta=letter_meta(case_id, c, fields, card_id))
        tr["out"] = draft["claim_check"]
    lang = c["language"]
    summary = messages.render_card_summary(load_card(card_id), lang, fields)
    readback = []
    if fields.get("account_id"):
        readback.append({"field": "account_id", "text": messages.render(
            "readback_account", lang, digits=messages.spaced_digits(fields["account_id"]))})
    if fields.get("application_number"):
        readback.append({"field": "application_number", "text": messages.render(
            "readback_application", lang, digits=messages.spaced_digits(fields["application_number"]))})
    if fields.get("disputed_amount"):
        readback.append({"field": "disputed_amount", "text": messages.render(
            "readback_amount", lang, amount=fields["disputed_amount"])})
    card = load_card(card_id)
    shield = card["rights_shield"].get(lang, card["rights_shield"]["en"])
    s.update_case(case_id, {"audit_result": audit, "claim_check": draft["claim_check"], "status": "awaiting_consent",
                            "taluk": fields.get("taluk") or c.get("taluk"),
                            "officer_action": {**(c.get("officer_action") or {}), "draft": draft}})
    s.add_event(case_id, "draft_compiled", "steno", {"flags": [f["code"] for f in audit["flags"]],
                                                     "claim_check_passed": draft["claim_check"]["passed"]})
    tts = _tts if with_audio else (lambda *_: None)  # the chat speaks its own message; no extra clips
    audio = {k: tts(t, lang) for k, t in (("summary", summary), ("shield", shield))}
    return {**full_case(case_id), "draft": draft, "audit": audit, "summary_text": summary, "rights_shield": shield,
            "readback": [{**r, "audio_url": tts(r["text"], lang)} for r in readback], "audio": audio,
            "interview": _state(case_id)}


def _tts(text: str, lang: str) -> Optional[str]:
    try:
        return sarvam_tts.synthesize(text, lang)
    except Exception:
        return None


def _docket(taluk: Optional[str], provider: str = "BESCOM") -> str:
    tk = re.sub(r"[^A-Za-z]", "", taluk or "")[:3].upper() or "BLR"
    return f"{provider}-{tk}-{datetime.now():%y%m%d}-{random.randint(1000, 9999)}"


def _store_letter(case_id: str) -> None:
    """Freeze the filed letter as a document. Never blocks filing: a failure is logged and retried on first read."""
    try:
        from ..engine import documents
        documents.snapshot_letter(case_id, "filed")
    except Exception as e:  # noqa: BLE001
        get_store().add_event(case_id, "document_store_failed", "steno", {"error": str(e)[:300]})


@router.post("/{case_id}/approve")
def approve(case_id: str):
    s = get_store()
    c = load_case(case_id)
    if c["status"] not in ("awaiting_consent", "draft"):
        raise HTTPException(409, f"cannot approve from status {c['status']}")
    if not (c.get("claim_check") or {}).get("passed", False):
        raise HTTPException(409, "draft has not passed the claim check; compile the draft again")
    s.confirm_fields(case_id)
    c_status = c["status"]
    if config.PILOT_GOVOPS_MODE:
        docket = _docket(c.get("taluk"), load_card(c.get("card_id") or classify.DEFAULT).get("provider", "BESCOM"))
        c = s.update_case(case_id, {"status": "submitted", "next_actor": "officer", "docket_number": docket})
        s.add_event(case_id, "status_changed", "citizen", {"from": c_status, "to": "submitted", "by": "citizen",
                                                          "note": f"Filed, docket {docket}"})
        s.add_event(case_id, "filed_pilot_govops", "steno", {"docket_number": docket,
                                                            "note": "Pilot GovOps mode: routed to BESCOM officer desk"})
        _store_letter(case_id)
    else:
        c = s.update_case(case_id, {"status": "ready_to_submit", "next_actor": "citizen"})
        s.add_event(case_id, "ready_to_submit", "citizen", {})
    return full_case(case_id)


class ReceiptBody(BaseModel):
    receipt_number: str


@router.post("/{case_id}/receipt")
def add_receipt(case_id: str, body: ReceiptBody):
    s = get_store()
    c = load_case(case_id)
    if c["status"] != "ready_to_submit":
        raise HTTPException(409, "receipt only applies to a case that is ready to file")
    s.update_case(case_id, {"status": "submitted", "next_actor": "officer", "docket_number": body.receipt_number.strip()})
    s.add_event(case_id, "status_changed", "citizen", {"from": "ready_to_submit", "to": "submitted", "by": "citizen",
                                                      "note": f"Filed with receipt {body.receipt_number.strip()}"})
    s.add_event(case_id, "filed_with_receipt", "citizen", {"docket_number": body.receipt_number.strip()})
    _store_letter(case_id)
    return full_case(case_id)


class FeedbackBody(BaseModel):
    decision: Literal["accept", "dispute"]
    reason: Optional[str] = None


def escalate(case_id: str, source: str, reason: str) -> dict:
    s = get_store()
    c = load_case(case_id)
    card = load_card(c.get("card_id") or classify.DEFAULT)
    route = card["escalation_route"]
    done = (c.get("officer_action") or {}).get("escalation", {}).get("stage")
    stages = [st["stage"] for st in route]
    i = stages.index(done) + 1 if done in stages else 1
    nxt = route[min(i, len(route) - 1)]
    oa = {**(c.get("officer_action") or {}), "escalation": {"stage": nxt["stage"], "forum": nxt["forum"],
                                                            "forum_days": nxt["days"], "reason": reason}}
    txt = messages.render("status_escalated_to", c["language"], forum=nxt["forum"])
    from ..engine import lifecycle
    lifecycle.transition(case_id, "escalated", source, source, reason,
                         {"officer_action": oa, "voice_update_text": txt, "voice_update_audio_url": _tts(txt, c["language"])})
    s.add_event(case_id, "escalated_cgrf_form_a" if nxt["stage"] == "cgrf" else f"escalated_{nxt['stage']}",
                source, {"forum": nxt["forum"], "reason": reason})
    s.add_message(case_id, "assistant", txt, "status_update")
    return full_case(case_id)


@router.post("/{case_id}/feedback")
def feedback(case_id: str, body: FeedbackBody):
    s = get_store()
    c = load_case(case_id)
    from ..engine import lifecycle
    if c["status"] != "resolved":
        raise HTTPException(409, f"no officer resolution to respond to (status {c['status']})")
    if body.decision == "accept":
        txt = messages.render("status_resolved", c["language"])
        lifecycle.transition(case_id, "closed", "citizen", "citizen", "Citizen accepted the resolution",
                             {"voice_update_text": txt}, event="citizen_accepted")
        return full_case(case_id)
    # dispute: the complaint goes back to the department's queue as 'reopened', with the citizen's reason
    txt = messages.render("status_reopened", c["language"])
    lifecycle.transition(case_id, "reopened", "citizen", "citizen", body.reason or "Citizen disputed the officer's resolution",
                         {"voice_update_text": txt}, event="citizen_disputed", extra={"reason": body.reason})
    s.add_message(case_id, "assistant", txt, "status_update")
    return full_case(case_id)


@router.get("/{case_id}")
def get_case(case_id: str):
    return {**full_case(case_id), "interview": _state(case_id)}


@router.get("/{case_id}/traces")
def traces(case_id: str):
    return get_store().list_traces(case_id)


@router.get("/{case_id}/read-aloud")
def read_aloud(case_id: str):
    c = load_case(case_id)
    lang = c["language"]
    if c.get("voice_update_text"):
        text = c["voice_update_text"]
    elif c["status"] == "submitted":
        text = messages.render("status_filed", lang, docket=c.get("docket_number"))
    elif c["status"] == "ready_to_submit":
        text = messages.render("status_ready", lang)
    elif c["status"] == "escalated":
        text = messages.render("status_escalated", lang)
    else:
        f = fields_dict(case_id)
        text = messages.render("summary", lang, account_id=messages.spaced_digits(f.get("account_id", "")),
                               amount=f.get("disputed_amount"), avg=f.get("previous_avg_amount"))
    return {"text": text, "language": lang, "audio_url": c.get("voice_update_audio_url") if c.get(
        "voice_update_text") == text else _tts(text, lang)}
