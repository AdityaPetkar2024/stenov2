"""The citizen's step-by-step conversation (V2): language -> department -> describe -> one question at a time ->
read-back -> WhatsApp or File. Rights questions asked at any step are answered inline by the 6-stage RAG and the
chat then resumes. The LLM never decides what is asked or what is filed: the procedure card does."""
from __future__ import annotations

import re
import urllib.parse
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from .. import auth, config
from ..engine import answers, classify, correction, followup, intent, lifecycle, locations, messages, questions as Qs
from ..engine.interview_state import load_card
from ..rag import pipeline
from ..services import sarvam_stt
from ..store import get_store
from . import cases as C
from .common import fields_dict, full_case, load_case, traced

router = APIRouter(prefix="/chat", tags=["chat"])
Lang = Literal["kn", "hi", "en"]
OPEN = ("draft",)
READBACK_TPL = {"account_id": "readback_account", "application_number": "readback_application",
                "ration_card_number": "readback_ration", "epid": "readback_epid",
                "disputed_amount": "readback_amount", "previous_avg_amount": "readback_avg"}
NEVER_ASK = {"bill_paid"}
PHOTO_LABELS = {
    "consumer_name": {"en": "name", "kn": "ಹೆಸರು", "hi": "नाम"},
    "account_id": {"en": "account number", "kn": "ಖಾತೆ ಸಂಖ್ಯೆ", "hi": "खाता नंबर"},
    "disputed_amount": {"en": "bill amount Rs", "kn": "ಬಿಲ್ ಮೊತ್ತ ರೂ", "hi": "बिल राशि रु"},
    "previous_avg_amount": {"en": "average bill Rs", "kn": "ಸರಾಸರಿ ಬಿಲ್ ರೂ", "hi": "औसत बिल रु"},
    "bill_date": {"en": "bill date", "kn": "ಬಿಲ್ ದಿನಾಂಕ", "hi": "बिल तारीख"},
    "due_date": {"en": "due date", "kn": "ಕೊನೆಯ ದಿನಾಂಕ", "hi": "आख़िरी तारीख"},
    "taluk": {"en": "area", "kn": "ಏರಿಯಾ", "hi": "इलाका"},
}


# ---------------------------------------------------------------- helpers
def _st(c: dict) -> dict:
    return dict(c.get("intake_state") or {})


def _save_st(case_id: str, st: dict) -> None:
    get_store().update_case(case_id, {"intake_state": st})


def _say(case_id: str, text: str, lang: str, kind: str = "intake", options: Optional[dict] = None,
         citations: Optional[list] = None) -> dict:
    return get_store().add_message(case_id, "assistant", text, kind, C._tts(text, lang), citations, options)


def _label(card: dict, lang: str) -> str:
    return (card.get("label") or {}).get(lang) or (card.get("label") or {}).get("en") or card["card_id"]


def _ask_order(card: dict) -> list[str]:
    """The card's ask_order, else: the fields that matter for the checks first, then the rest."""
    req = [f["key"] for f in card["required_fields"]]
    order = card.get("ask_order") or ([k for k in card.get("show_missing", []) if k in req] +
                                      [k for k in req if k not in card.get("show_missing", [])])
    return [k for k in order if k not in NEVER_ASK]


def _next_field(case_id: str, card: dict, st: dict) -> Optional[str]:
    f = fields_dict(case_id)
    skipped = set(st.get("skipped", []))
    for k in _ask_order(card):
        if f.get(k) or k in skipped:
            continue
        if k == "ration_received_kg" and f.get("ration_problem") not in ("less_given", None):
            continue
        return k
    return None


def _readback_queue(case_id: str, card: dict) -> list[str]:
    raw = {x["field_key"]: x for x in get_store().get_fields(case_id)}
    keys = [f["key"] for f in card["required_fields"] if f.get("readback")]
    if card["card_id"] == classify.DEFAULT:
        keys.append("disputed_amount")
    return [k for k in keys if k in raw and not raw[k]["confirmed"]]


def _readback_text(case_id: str, key: str, lang: str) -> str:
    v = fields_dict(case_id).get(key, "")
    if key in ("disputed_amount", "previous_avg_amount"):
        return messages.render(READBACK_TPL[key], lang, amount=v)
    return messages.render(READBACK_TPL.get(key, "readback_account"), lang, digits=messages.spaced_digits(v))


def _photo_missing(case_id: str, card: dict) -> bool:
    return bool(card.get("needs_bill_photo")) and "bill_photo" in (load_case(case_id).get("missing_evidence") or [])


def _field_options(card: dict, key: str, lang: str, case_id: Optional[str] = None) -> dict:
    opts = {"choices": Qs.choice_options(key, lang), "field": key}
    if key in ("disputed_amount", "account_id") and card.get("needs_bill_photo") and \
            (case_id is None or _photo_missing(case_id, card)):
        opts["photo"] = True
    return opts


def _ask_field(case_id: str, card: dict, key: str, lang: str, prefix: str = "") -> None:
    q = Qs.question(key, lang)
    if key == "disputed_amount" and _photo_missing(case_id, card):
        q += " " + Qs.say("photo_hint", lang)
    _say(case_id, (prefix + " " + q).strip(), lang, "intake", _field_options(card, key, lang, case_id))


def _set_title(case_id: str) -> None:
    c = load_case(case_id)
    card = load_card(c.get("card_id") or classify.DEFAULT)
    f = fields_dict(case_id)
    lang = c["language"]
    bits = [_label(card, lang)]
    if f.get("disputed_amount"):
        bits.append(f"₹{f['disputed_amount']}")
    for k in card.get("date_fields", []):
        if f.get(k):
            bits.append(f[k])
            break
    if f.get("ration_month"):
        bits.append(f["ration_month"].title())
    if f.get("epid"):
        bits.append(f["epid"])
    get_store().update_case(case_id, {"title": " · ".join(bits)[:80]})


_LAST_Q: dict[str, str] = {}  # case -> the last law question asked in it, for follow-ups ("what if they don't?")
_FOLLOW = re.compile(r"^\s*(and|but|so|then|what if|what about|if not|if they|aur|to phir|phir|agar|और|फिर|तो|अगर|"
                     r"उसके|इसके|ಮತ್ತೆ|ಹಾಗಾದರೆ|ಇಲ್ಲದಿದ್ದರೆ|ಆಮೇಲೆ|ಅದಕ್ಕೆ)\b", re.I)
_TOPIC_FREE = {"period days time limit within", "electricity", "complaint grievance", "tariff", "per month", "fee",
               "appeal", "in writing form"}


def _with_context(case_id: str, text: str) -> str:
    """A short follow-up ("how many days?", "what if they don't?", "फिर क्या करूँ?") is asked together with the
    question it follows, so the search knows the topic. A question that names its own topic is asked as it is."""
    prev = _LAST_Q.get(case_id)
    if not prev:
        return text
    from ..rag.query_rewriter import _glossary
    terms, depts = _glossary(text)
    topics = [t for t in terms if t not in _TOPIC_FREE]
    short = len(text.split()) <= 7
    if _FOLLOW.match(text) or (short and (not topics or not depts)):
        return f"{prev} — {text}"
    return text


def _rag(case_id: str, text: str, lang: str, dept: Optional[str]) -> dict:
    from ..engine import app_help
    helped = app_help.answer(text, lang)
    if helped:  # a question about using Steno, not about the law
        _say(case_id, helped, lang, "intake")
        return {"can_answer": True, "answer_text": helped, "language": lang, "claims": []}
    asked = _with_context(case_id, text)
    if asked == text:
        _LAST_Q[case_id] = text
    with traced(case_id, "rights.ask_inline", {"question": text, "asked_with_context": asked, "department": dept}) as tr:
        res = pipeline.ask(asked, lang, dept)
        tr["out"] = res["trace"]
    cites = [{k: c.get(k) for k in ("chunk_id", "section_ref", "doc_title", "verbatim_quote", "source_url",
                                    "verified_at")} for c in res.get("claims", [])]
    _say(case_id, res["answer_text"], res.get("language", lang), "rag_answer",
         {"can_answer": res["can_answer"], "refusal_reason": res.get("refusal_reason")}, cites)
    return res


def _resume(case_id: str, st: dict, lang: str) -> None:
    """After an inline answer, ask again whatever was pending."""
    c = load_case(case_id)
    card = load_card(c.get("card_id") or classify.DEFAULT)
    step = st.get("step")
    if step == "language":
        _say(case_id, Qs.say("welcome", lang), lang, "intake", {"choices": Qs.LANG_CHOICES})
    elif step == "department":
        _say(case_id, Qs.say("resume", lang, question=Qs.say("ask_department", lang)), lang, "intake")
    elif step == "describe":
        _say(case_id, Qs.say("resume", lang, question=Qs.say(f"ask_describe_{c.get('department') or 'electricity'}", lang)),
             lang)
    elif step == "elec_type":
        _ask_elec_type(case_id, st, lang)
    elif step == "fields" and st.get("asked"):
        _say(case_id, Qs.say("resume", lang, question=Qs.question(st["asked"], lang)), lang, "intake",
             _field_options(card, st["asked"], lang, case_id))
    elif step == "readback" and st.get("readback"):
        _say(case_id, Qs.say("resume", lang, question=_readback_text(case_id, st["readback"], lang)), lang, "intake",
             {"choices": Qs.choice_options("notice_received", lang, skippable=False), "readback": st["readback"]})


def _advance(case_id: str, st: dict, prefix: str = "") -> None:
    """Ask the next missing field; when none is left, read back the numbers; then compile the complaint."""
    c = load_case(case_id)
    lang = c["language"]
    card = load_card(c.get("card_id") or classify.DEFAULT)
    nxt = _next_field(case_id, card, st)
    if nxt:
        st.update(step="fields", asked=nxt, tries=0)
        _save_st(case_id, st)
        _ask_field(case_id, card, nxt, lang, prefix)
        return
    queue = _readback_queue(case_id, card)
    if queue:
        st.update(step="readback", readback=queue[0], asked=None)
        _save_st(case_id, st)
        _say(case_id, (prefix + " " + _readback_text(case_id, queue[0], lang)).strip(), lang, "intake",
             {"choices": Qs.choice_options("notice_received", lang, skippable=False), "readback": queue[0]})
        return
    _finish(case_id, st, prefix)


def _finish(case_id: str, st: dict, prefix: str = "") -> None:
    st.update(step="done", asked=None, readback=None)
    _save_st(case_id, st)
    d = C.make_draft(case_id, with_audio=False)
    c = load_case(case_id)
    lang = c["language"]
    text = Qs.say("all_set", lang, summary=d["summary_text"] + "\n" + d["rights_shield"])
    _say(case_id, (prefix + " " + text).strip(), lang, "intake",
         {"actions": ["whatsapp", "file"], "flags": [f["detail"] for f in d["audit"]["flags"]],
          "claim_check_passed": d["draft"]["claim_check"]["passed"]})
    _set_title(case_id)


# ---------------------------------------------------------------- the turn engine
class Choice(BaseModel):
    kind: Literal["language", "department", "answer", "skip", "feedback", "case"]
    value: str
    label: Optional[str] = None


class TurnBody(BaseModel):
    text: Optional[str] = None
    choice: Optional[Choice] = None


def process(case_id: str, text: Optional[str] = None, choice: Optional[Choice] = None) -> None:
    s = get_store()
    c = load_case(case_id)
    st = _st(c)
    step = st.get("step", "language")
    lang = c["language"]
    text = (text or "").strip()
    if not text and not choice:
        raise HTTPException(422, "say or type something")
    s.add_message(case_id, "user", text or (choice.label or choice.value), "intake")
    s.add_event(case_id, "chat_turn", "citizen", {"step": step, "text": text, "choice": choice.model_dump() if choice else None})

    # the officer asked a question: the citizen's reply goes to the officer and the complaint returns to them
    if c["status"] == "awaiting_info" and text and not intent.is_question(text) and not followup.detect(text):
        from ..engine import lifecycle
        lifecycle.transition(case_id, "in_progress", "citizen", "citizen", text[:300],
                             event="citizen_info_provided", extra={"text": text})
        _say(case_id, messages.render("info_received", lang), lang, "status_update")
        return

    # questions about a complaint that is already filed (status, deadline, next step, letter, docket)
    if _followup(case_id, c, st, step, lang, text, choice):
        return

    # ---- 1. language
    if step == "language":
        l = choice.value if choice and choice.kind == "language" else answers.pick_language(text)
        if l not in ("kn", "hi", "en"):
            if text and intent.is_question(text):
                _rag(case_id, text, lang, None)
            _say(case_id, Qs.say("welcome", lang), lang, "intake", {"choices": Qs.LANG_CHOICES})
            return
        s.update_case(case_id, {"language": l})
        st.update(step="department")
        _save_st(case_id, st)
        _say(case_id, Qs.say("ask_department", l), l, "intake")
        return

    # ---- 2. department
    if step == "department":
        qp = ""
        if choice and choice.kind == "department":
            d = choice.value
        else:
            cp, qp = intent.split(text, Qs.say("ask_department", "en"))
            if qp:  # a question about rules is answered in the chat; it does not pick the department
                _rag(case_id, qp, lang, answers.pick_department(qp))
            d = (answers.pick_department(cp) or ("electricity" if classify.classify(cp) else None)) if cp else None
            text = cp
        if not d:
            if qp:
                _resume(case_id, st, lang)
                return
            _say(case_id, Qs.say("didnt_get", lang, question=Qs.say("ask_department", lang)), lang, "intake")
            return
        if d not in Qs.SUPPORTED_DEPARTMENTS:
            _say(case_id, Qs.say("dept_unsupported", lang, dept=Qs.DEPARTMENTS[d][lang]), lang, "intake")
            return
        card_id = {"ration": "ration_pds_ka", "khata": "ekhata_gba_ka"}.get(d, classify.DEFAULT)
        card = load_card(card_id)
        s.update_case(case_id, {"department": d, "card_id": card_id, "authority_name": card["authority"]["name"],
                                "missing_evidence": ["bill_photo"] if card.get("needs_bill_photo") else [],
                                "title": _label(card, lang) if d in ("ration", "khata") else Qs.DEPARTMENTS[d][lang]})
        st.update(step="describe")
        _save_st(case_id, st)
        # Any actual grievance statement ("power cut", "no ration", "ekhata rejected", "bill 8000") routes immediately;
        # only a bare 1-word department mention ("electricity", "ration", "khata") asks what happened.
        has_problem = (
            _names_problem(text) if d == "electricity"
            else (bool(answers.ration_extract(text)) or len(text.split()) >= 3) if d == "ration"
            else (bool(answers.khata_extract(text)) or len(text.split()) >= 3)
        )
        if text and has_problem:
            return _describe(case_id, text, st)
        _say(case_id, Qs.say(f"ask_describe_{d}", lang), lang)
        return

    # ---- 3a. which electricity problem (when the description did not say)
    if step == "elec_type":
        if choice and choice.kind == "answer" and choice.value == "other":
            return _ask_elec_type(case_id, st, lang)
        if choice and choice.kind == "answer" and choice.value in ELEC_TYPES:
            _set_elec_type(case_id, choice.value)
        elif text and classify.classify(text):
            _set_elec_type(case_id, classify.classify(text))
            C._ingest_text(case_id, text, lang, allow_reclassify=False)
        else:
            # a rights question asked here ("how many days for a meter test?") is answered, then the choice is re-offered
            qp = intent.split(text, "which electricity problem?")[1] if text else ""
            if qp:
                _rag(case_id, qp, lang, "electricity")
                return _ask_elec_type(case_id, st, lang)
            return _ask_elec_type(case_id, st, lang, Qs.say("didnt_get", lang, question="").strip(" :.?"))
        st.update(step="describe")
        card = load_card(load_case(case_id)["card_id"])
        _set_title(case_id)
        return _advance(case_id, st, Qs.say("understood", lang, label=_label(card, lang)))

    # ---- 3. free description
    if step == "describe":
        if choice and choice.kind == "skip":
            return _advance(case_id, st)
        cp, qp = intent.split(text, Qs.say(f"ask_describe_{c.get('department') or 'electricity'}", "en"))
        if qp:
            _rag(case_id, qp, lang, c.get("department"))
        if not cp:
            _resume(case_id, st, lang)
            return
        return _describe(case_id, cp, st)

    card = load_card(c.get("card_id") or classify.DEFAULT)

    # ---- 4. one question at a time
    if step == "fields":
        asked = st.get("asked")
        if (choice and choice.kind == "skip") or (text and answers.is_skip(text) and not any(ch.isdigit() for ch in text)):
            st.setdefault("skipped", []).append(asked)
            return _advance(case_id, st, Qs.say("skip_ok", lang))
        if choice and choice.kind == "answer":
            s.upsert_field(case_id, asked, choice.value, "typed")
            return _advance(case_id, st)
        cp, qp = intent.split(text, Qs.question(asked, "en"), asked)
        if qp:
            _rag(case_id, qp, lang, c.get("department"))
            if not cp:
                _resume(case_id, st, lang)
                return
        val = answers.parse_for_field(asked, cp)
        if asked == "taluk":
            pending = st.pop("loc_pending", None)
            yn = answers.yes_no(cp) if pending else None
            if pending and yn == "yes":  # not on the official list, but the citizen confirms it is in Bengaluru
                s.upsert_field(case_id, "taluk", f"{pending}, Bengaluru", "typed")
                s.add_event(case_id, "location_confirmed_unlisted", "citizen", {"place": pending})
                st["tries"] = 0
                return _advance(case_id, st)
            if pending and yn == "no":
                _save_st(case_id, st)
                _say(case_id, Qs.say("location_ask_again", lang), lang, "intake", _field_options(card, "taluk", lang, case_id))
                return
            loc = locations.check(val or cp, c.get("department"))
            if not loc["ok"]:
                return _bad_location(case_id, st, card, lang, loc, val or cp)
            if (loc.get("place") == "Bengaluru" and c.get("department") != "ration" and not st.get("area_asked")
                    and not re.search(r"\b56[0-2]\d{3}\b", loc["value"])):
                # "Bengaluru" alone cannot pick one of its BESCOM sub-divisions: ask for the area once
                st["area_asked"] = True
                _save_st(case_id, st)
                _say(case_id, Qs.say("location_need_area", lang), lang, "intake", _field_options(card, "taluk", lang, case_id))
                return
            val = loc["value"]
        if val is not None and answers.check_id(asked, val):
            return _bad_id(case_id, st, card, lang, asked, val)
        before = set(fields_dict(case_id))
        if val is not None:
            s.upsert_field(case_id, asked, val, "speech")
        # a short direct answer needs no extraction pass (saves an LLM round trip); longer replies may hold more facts
        if val is None or len(cp.split()) > 6:
            C._ingest_text(case_id, cp, lang, allow_reclassify=False)
        gained = set(fields_dict(case_id)) - before
        if val is None and not gained:
            st["tries"] = st.get("tries", 0) + 1
            if st["tries"] >= 2:  # do not trap the citizen on one question
                st.setdefault("skipped", []).append(asked)
                return _advance(case_id, st, Qs.say("skip_ok", lang))
            _save_st(case_id, st)
            _say(case_id, Qs.say("didnt_get", lang, question=Qs.question(asked, lang)), lang, "intake",
                 _field_options(card, asked, lang, case_id))
            return
        _set_title(case_id)
        return _advance(case_id, st)

    # ---- 5. read-back of numbers, with spoken correction
    if step == "readback":
        key = st.get("readback")
        yn = choice.value if choice and choice.kind == "answer" else answers.yes_no(text)
        has_digits = any(ch.isdigit() for ch in answers.normalize_digits(text))
        rr = answers.alnum_id(text) if key == "account_id" else None
        fixed = rr or (answers.parse_for_field(key, text) if key in answers.ID_RULES and has_digits else None)
        if fixed and answers.check_id(key, fixed):  # a corrected id of the wrong length: say so, keep the old one
            _say(case_id, _id_bad_text(key, fixed, lang), lang, "intake", {"readback": key})
            return
        if rr:  # a full RR number with letters: take it as said
            s.upsert_field(case_id, key, rr, "corrected")
            _say(case_id, _readback_text(case_id, key, lang), lang, "intake",
                 {"choices": Qs.choice_options("notice_received", lang, skippable=False), "readback": key})
            return
        if has_digits:
            res = correction.apply_correction(text, fields_dict(case_id), key)
            if res.get("applied"):
                s.upsert_field(case_id, res["field"], res["new"], "corrected")
                s.add_event(case_id, "field_corrected", "citizen", res)
            else:
                v = answers.parse_for_field(key, text)
                if v:
                    s.upsert_field(case_id, key, v, "corrected")
            st.pop("await_fix", None)
            _save_st(case_id, st)
            _say(case_id, _readback_text(case_id, key, lang), lang, "intake",
                 {"choices": Qs.choice_options("notice_received", lang, skippable=False), "readback": key})
            return
        if yn == "yes":
            s.confirm_fields(case_id, [key])
            s.add_event(case_id, "fields_confirmed", "citizen", {"keys": [key]})
            return _advance(case_id, st)
        if yn == "no":
            st["await_fix"] = True
            _save_st(case_id, st)
            _say(case_id, Qs.say("say_correct", lang), lang, "intake", {"readback": key})
            return
        if intent.is_question(text):
            _rag(case_id, text, lang, c.get("department"))
            _resume(case_id, st, lang)
            return
        _say(case_id, Qs.say("didnt_get", lang, question=_readback_text(case_id, key, lang)), lang, "intake",
             {"choices": Qs.choice_options("notice_received", lang, skippable=False), "readback": key})
        return

    # ---- 6. after the complaint is ready / filed
    if choice and choice.kind == "feedback":
        C.feedback(case_id, C.FeedbackBody(decision=choice.value))
        c = load_case(case_id)
        if choice.value == "accept":
            _say(case_id, Qs.say("accepted", c["language"]), c["language"], "status_update")
        return
    if c["status"] == "ready_to_submit" and re.fullmatch(r"[\w/-]{3,30}", text) and any(ch.isdigit() for ch in text):
        C.add_receipt(case_id, C.ReceiptBody(receipt_number=text))
        c = load_case(case_id)
        _say(case_id, Qs.say("filed", lang, docket=c.get("docket_number")), lang, "status_update")
        return
    if c["status"] in ("draft", "awaiting_consent"):
        if "letter" in followup.detect(text):  # "show me the complaint": open it, don't add these words to it
            _say(case_id, Qs.say("here_is_letter", lang), lang, "status_update",
                 {"letter_case": case_id, "actions": ["whatsapp", "file"]})
            return
        cp, qp = intent.split(text, "anything else to add?")
        if qp:
            _rag(case_id, qp, lang, c.get("department"))
        if cp:
            C._ingest_text(case_id, cp, lang, allow_reclassify=False)
            _finish(case_id, st, Qs.say("added_info", lang))
        return
    # once filed, the letter is closed: whatever the citizen asks is answered in the chat
    if len(text.split()) <= 1 and not intent.is_question(text) and not any(ch.isdigit() for ch in text):
        # one stray word (often a mis-heard sound): don't send it to the law answerer
        _say(case_id, Qs.say("didnt_get", lang, question=Qs.say("waiting", lang, docket=c.get("docket_number") or "—")),
             lang, "status_update")
        return
    res = _rag(case_id, text, lang, c.get("department"))
    if not res["can_answer"] and not intent.is_question(text):
        _say(case_id, Qs.say("waiting", lang, docket=c.get("docket_number") or "—"), lang, "status_update")


def _followup(case_id: str, c: dict, st: dict, step: str, lang: str, text: str, choice: Optional[Choice]) -> bool:
    """In a new chat, a question about an earlier complaint is answered from that complaint's record. With several
    filed complaints and no docket number in the question, Steno asks which one. Then the intake carries on."""
    if choice and choice.kind == "case":
        target = get_store().get_case(choice.value)
        if not target or not c.get("user_id") or target.get("user_id") != c.get("user_id"):
            raise HTTPException(403, "not your complaint")
        asks = st.pop("followup", None) or ["status"]
        _save_st(case_id, st)
        opts = {"open_case": target["id"]} if target["id"] != case_id else {}
        if "letter" in asks:
            opts["letter_case"] = target["id"]
        _say(case_id, followup.answer(target, asks, lang), lang, "status_update", opts)
        if c["status"] in lifecycle.DRAFTING:
            _resume(case_id, st, lang)
        return True
    if text and c["status"] not in lifecycle.DRAFTING:  # inside a filed complaint: answer about this one
        asks = followup.detect(text)
        if asks:
            _say(case_id, followup.answer(c, asks, lang), lang, "status_update",
                 {"letter_case": case_id} if "letter" in asks else {})
            return True
        return False
    if text and c["status"] in ("draft", "awaiting_consent") and "letter" in followup.detect(text):
        # "show me the complaint" while it is still a draft: open this one, whatever step the chat is on
        _say(case_id, Qs.say("here_is_letter", lang), lang, "status_update",
             {"letter_case": case_id, "actions": ["whatsapp", "file"]})
        return True
    if not text or step not in ("language", "department", "describe"):
        return False
    asks = followup.detect(text)
    if not asks:
        return False
    mine = [x for x in followup.filed_cases(c.get("user_id")) if x["id"] != case_id]
    if not mine:
        if not ({"status", "docket", "letter"} & set(asks)):
            return False  # nothing filed: a deadline / next-step question goes to the rights answerer
        _say(case_id, followup.S[lang]["none"], lang, "status_update")
        _resume(case_id, st, lang)
        return True
    d = followup.docket_in(text)
    hit = [x for x in mine if d and (x.get("docket_number") or "").upper() == d] or (mine if len(mine) == 1 else [])
    if len(hit) == 1:
        opts = {"open_case": hit[0]["id"], **({"letter_case": hit[0]["id"]} if "letter" in asks else {})}
        _say(case_id, followup.answer(hit[0], asks, lang), lang, "status_update", opts)
        _resume(case_id, st, lang)
        return True
    st["followup"] = asks
    _save_st(case_id, st)
    _say(case_id, followup.S[lang]["which"].format(n=len(mine)), lang, "intake",
         {"choices": [followup.case_choice(x, lang) for x in mine[:6]]})
    return True


def _id_bad_text(key: str, value: str, lang: str) -> str:
    bad = answers.check_id(key, value) or {}
    kind = {"en": {"short": "short", "long": "long"}}.get(lang, {}).get(bad.get("kind"), "short")
    return Qs.say(f"id_bad_{key}", lang, got=bad.get("got", len(value)), value=messages.spaced_digits(value), kind=kind)


def _bad_id(case_id: str, st: dict, card: dict, lang: str, key: str, value: str) -> None:
    """An account / ration card number of the wrong length: never save it; ask again, then move on."""
    st["tries"] = st.get("tries", 0) + 1
    get_store().add_event(case_id, "id_rejected", "steno", {"field": key, "said": value, **(answers.check_id(key, value) or {})})
    if st["tries"] >= 3:
        st.setdefault("skipped", []).append(key)
        return _advance(case_id, st, Qs.say("skip_ok", lang))
    _save_st(case_id, st)
    _say(case_id, _id_bad_text(key, value, lang), lang, "intake", _field_options(card, key, lang, case_id))


def _bad_location(case_id: str, st: dict, card: dict, lang: str, loc: dict, said: str) -> None:
    """Ask again for a place inside the working area; after two misses, move on without saving one."""
    st["tries"] = st.get("tries", 0) + 1
    get_store().add_event(case_id, "location_rejected", "steno", {"said": said, "reason": loc.get("reason")})
    if st["tries"] >= 3:
        st.setdefault("skipped", []).append("taluk")
        return _advance(case_id, st, Qs.say("skip_ok", lang))
    if loc.get("reason") == "unknown" and loc.get("name_like"):
        # the official list is not exhaustive: ask before rejecting a real-looking place name
        st["loc_pending"] = loc.get("heard") or said.strip()
        _save_st(case_id, st)
        _say(case_id, Qs.say("location_confirm", lang, place=st["loc_pending"]), lang, "intake",
             {"choices": Qs.choice_options("notice_received", lang, skippable=False), "field": "taluk"})
        return
    _save_st(case_id, st)
    key = {"outside_bescom": "location_outside_bescom", "outside_karnataka": "location_outside_ka"}.get(
        loc.get("reason"), "location_unknown")
    _say(case_id, Qs.say(key, lang, place=loc.get("place") or (said or "").strip()[:40]), lang, "intake",
         _field_options(card, "taluk", lang, case_id))


ELEC_TYPES = ["elec_billing_bescom_ka", "elec_no_supply_bescom_ka", "elec_disconnection_bescom_ka",
              "elec_meter_fault_bescom_ka", "elec_new_connection_bescom_ka"]
_BILL_FACTS = re.compile(r"\d{3,}\s*(rs|rupees|रुपये|ರೂ)|₹\s*\d|rs\.?\s*\d", re.I)


def _names_problem(text: str) -> bool:
    """True when the words point to one electricity problem ('bill came 8000', 'no power'); just 'bijli' does not."""
    return bool(classify.classify(text) or _BILL_FACTS.search(text or ""))


def _ask_elec_type(case_id: str, st: dict, lang: str, prefix: str = "", only: Optional[list] = None) -> None:
    """only: two readings that disagree (the AI's and the keywords'): ask between them, with 'something else'."""
    st.update(step="elec_type")
    _save_st(case_id, st)
    if only and len(only) == 2:
        a, b = (_label(load_card(x), lang) for x in only)
        choices = [{"kind": "answer", "value": cid, "label": _label(load_card(cid), lang)} for cid in only]
        choices.append({"kind": "answer", "value": "other", "label": Qs.say("something_else", lang)})
        _say(case_id, (prefix + " " if prefix else "") + Qs.say("ask_which_of", lang, a=a, b=b), lang, "intake",
             {"choices": choices})
        return
    choices = [{"kind": "answer", "value": cid, "label": _label(load_card(cid), lang)} for cid in ELEC_TYPES]
    _say(case_id, (prefix + " " if prefix else "") + Qs.say("ask_elec_type", lang), lang, "intake", {"choices": choices})


def _set_elec_type(case_id: str, card_id: str) -> None:
    c = load_case(case_id)
    card = load_card(card_id)
    get_store().update_case(case_id, {"card_id": card_id, "authority_name": card["authority"]["name"],
                                      "missing_evidence": ["bill_photo"] if card.get("needs_bill_photo") else []})
    get_store().add_event(case_id, "complaint_type_chosen", "citizen", {"card_id": card_id, "from": c.get("card_id")})


def _describe(case_id: str, text: str, st: dict) -> None:
    lang = load_case(case_id)["language"]
    found = C._ingest_text(case_id, text, lang, allow_reclassify=True)
    c = load_case(case_id)
    d = found.get("_decision")
    if (c.get("department") or "electricity") == "electricity":
        if d and d.get("clarify"):
            return _ask_elec_type(case_id, st, lang, only=d["clarify"])  # the AI and the keywords disagree
        picked = any(e["event_type"] in ("complaint_type_detected", "complaint_type_chosen")
                     for e in get_store().list_events(case_id))
        if not picked and not (d.get("card") if d else _names_problem(text)):
            # 'bijli' alone does not say which problem: ask instead of assuming a wrong bill
            return _ask_elec_type(case_id, st, lang)
    card = load_card(c.get("card_id") or classify.DEFAULT)
    _set_title(case_id)
    _advance(case_id, st, Qs.say("understood", lang, label=_label(card, lang)))


# ---------------------------------------------------------------- endpoints
def conversation(case_id: str) -> dict:
    c = full_case(case_id)
    c["messages"] = get_store().list_messages(case_id)
    c["intake_state"] = c.get("intake_state") or {}
    card = load_card(c.get("card_id") or classify.DEFAULT)
    c["card_label"] = card.get("label", {})
    c["needs_bill_photo"] = bool(card.get("needs_bill_photo"))
    return c


def _own(case_id: str, user: Optional[dict]) -> dict:
    c = load_case(case_id)
    auth.check_owner(c, user)
    return c


def _own_write(case_id: str, user: Optional[dict]) -> dict:
    c = load_case(case_id)
    auth.check_citizen_write(c, user)
    return c


class NewChat(BaseModel):
    language: Lang = "kn"
    # the language was already picked in the app's language popup: skip asking it again
    language_chosen: bool = False


@router.post("/new")
def new_chat(body: NewChat, user: dict = Depends(auth.require_citizen)):
    s = get_store()
    card = load_card(classify.DEFAULT)
    c = s.create_case({"language": body.language, "user_id": user["sub"], "authority_name": card["authority"]["name"],
                       "title": {"en": "New complaint", "kn": "ಹೊಸ ದೂರು", "hi": "नई शिकायत"}[body.language],
                       "intake_state": {"step": "department" if body.language_chosen else "language"}})
    s.add_event(c["id"], "case_created", "citizen", {"language": body.language, "via": "chat"})
    if user.get("name"):
        s.upsert_field(c["id"], "consumer_name", user["name"], "typed")
    if body.language_chosen:
        _say(c["id"], Qs.say("welcome_dept", body.language), body.language, "intake")
    else:
        _say(c["id"], Qs.say("welcome", body.language), body.language, "intake", {"choices": Qs.LANG_CHOICES})
    return conversation(c["id"])


class LanguageSwitch(BaseModel):
    language: Lang


@router.post("/{case_id}/language")
def switch_language(case_id: str, body: LanguageSwitch, user: Optional[dict] = Depends(auth.current_user)):
    """Language changed from the header or profile: the case, the replies, STT and TTS all follow it,
    and the question that was pending is asked again in the new language."""
    c = _own(case_id, user)
    if c["language"] == body.language:
        return conversation(case_id)
    s = get_store()
    s.update_case(case_id, {"language": body.language})
    s.add_event(case_id, "language_changed", "citizen", {"language": body.language, "via": "chat"})
    st = _st(load_case(case_id))
    if st.get("step") == "language":
        st.update(step="department")
        _save_st(case_id, st)
    if st.get("step") in ("department", "describe", "fields", "readback"):
        _say(case_id, Qs.say("language_switched", body.language), body.language, "status_update")
        _resume(case_id, st, body.language)
    return conversation(case_id)


@router.get("")
def history(user: dict = Depends(auth.require_citizen)):
    out = []
    for c in get_store().list_cases(200, user_id=user["sub"]):
        out.append({k: c.get(k) for k in ("id", "title", "status", "next_actor", "department", "card_id",
                                           "docket_number", "language", "created_at", "updated_at")})
    return out


@router.get("/{case_id}")
def get_chat(case_id: str, user: Optional[dict] = Depends(auth.current_user)):
    _own(case_id, user)
    return conversation(case_id)


@router.post("/{case_id}/turn")
def turn(case_id: str, body: TurnBody, user: Optional[dict] = Depends(auth.current_user)):
    _own_write(case_id, user)
    process(case_id, body.text, body.choice)
    return conversation(case_id)


@router.post("/{case_id}/turn-audio")
async def turn_audio(case_id: str, audio: UploadFile = File(...), user: Optional[dict] = Depends(auth.current_user)):
    c = _own_write(case_id, user)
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
    if not (res.get("transcript") or "").strip():
        raise HTTPException(422, "nothing heard")
    process(case_id, res["transcript"])
    return {**conversation(case_id), "transcript": res["transcript"]}


@router.post("/{case_id}/photo")
async def photo(case_id: str, photo: UploadFile = File(...), user: Optional[dict] = Depends(auth.current_user)):
    _own_write(case_id, user)
    r = await C.upload_bill(case_id, photo)
    c = load_case(case_id)
    lang = c["language"]
    get_store().add_message(case_id, "user", "📷", "intake")
    st = _st(c)
    saved = fields_dict(case_id)
    got = [k for k in PHOTO_LABELS if k in r.get("saved_fields", []) and saved.get(k)]
    if got:  # say exactly what was saved (after cleaning), so the read-back matches what the citizen heard
        prefix = Qs.say("photo_got", lang, what=", ".join(f"{PHOTO_LABELS[k].get(lang, k)} {saved[k]}" for k in got))
    else:
        prefix = Qs.say("photo_unreadable", lang)
    if st.get("step") in ("describe", "fields", "readback"):
        _advance(case_id, st, prefix)
    elif st.get("step") == "done" and c["status"] in ("draft", "awaiting_consent"):
        _finish(case_id, st, prefix)
    else:
        _say(case_id, prefix, lang)
    return {**conversation(case_id), "vision_fields": got}


@router.post("/{case_id}/file")
def file_complaint(case_id: str, user: Optional[dict] = Depends(auth.current_user)):
    _own_write(case_id, user)
    c = load_case(case_id)
    if c["status"] == "draft":
        _finish(case_id, _st(c))
    C.approve(case_id)
    c = load_case(case_id)
    lang = c["language"]
    if c["status"] == "submitted":
        _say(case_id, Qs.say("filed", lang, docket=c.get("docket_number")), lang, "status_update")
    else:
        _say(case_id, Qs.say("ready_offline", lang), lang, "status_update", {"receipt": True})
    return conversation(case_id)


def complaint_pack(case_id: str) -> str:
    c = load_case(case_id)
    card = load_card(c.get("card_id") or classify.DEFAULT)
    draft = C.build_draft(case_id)
    lines = [f"*Steno complaint pack* ({_label(card, 'en')})"]
    if c.get("docket_number"):
        lines.append(f"Docket: {c['docket_number']}")
    lines += ["", draft.get("text_en", "")]
    if c["language"] == "kn" and draft.get("text_kn"):
        lines += ["", draft["text_kn"]]
    lines += ["", f"Helpline: {card['authority'].get('helpline', '')}",
              "Next steps if unresolved: " + " → ".join(st["forum"] for st in card["escalation_route"]),
              "", "Prepared with Steno. Not legal advice."]
    return "\n".join(lines)


@router.get("/{case_id}/letter")
def letter(case_id: str, lang: Optional[str] = None, user: Optional[dict] = Depends(auth.current_user)):
    """The formal, department-specific letter for view, PDF and sharing. `lang` en is the official copy; kn / hi is
    the citizen's own-language copy built from the same confirmed fields. Once filed, the stored version is served."""
    from ..engine import documents
    _own(case_id, user)
    c = load_case(case_id)
    card = load_card(c.get("card_id") or classify.DEFAULT)
    lang = lang if lang in ("en", "kn", "hi") else "en"
    d = C.build_draft(case_id)
    stored = None
    if c["status"] not in ("draft", "awaiting_consent"):
        documents.ensure(case_id)
        stored = documents.latest(case_id, "complaint_letter", lang)
    if stored:
        L, doc_id = stored["content"], stored["id"]
    else:
        L, doc_id = documents.letter(case_id, lang)["letter"], None
    return {"case_id": case_id, "status": c["status"], "docket_number": c.get("docket_number"),
            "department": card.get("department"), "label": card.get("label", {}), "language": lang,
            "languages": ["en"] + ([c["language"]] if c["language"] in ("kn", "hi") else []),
            "document_id": doc_id, "letter": L, "text": documents._letter_text(L),
            "text_en": d["text_en"], "text_kn": d["text_kn"],
            "claim_check": d["claim_check"], "helpline": card["authority"].get("helpline", ""),
            "escalation_route": card["escalation_route"]}


@router.get("/{case_id}/whatsapp")
def whatsapp(case_id: str, phone: Optional[str] = None, user: Optional[dict] = Depends(auth.current_user)):
    _own(case_id, user)
    text = complaint_pack(case_id)
    target = ""
    if phone:
        from .auth import clean_phone
        p = clean_phone(phone)
        target = f"91{p}" if p else ""
    return {"text": text, "url": f"https://wa.me/{target}?text={urllib.parse.quote(text)}"}


@router.post("/{case_id}/whatsapp/shared")
def whatsapp_shared(case_id: str, user: Optional[dict] = Depends(auth.current_user)):
    _own_write(case_id, user)
    c = load_case(case_id)
    get_store().add_event(case_id, "shared_whatsapp", "citizen", {})
    if c["status"] in ("draft", "awaiting_consent"):
        _say(case_id, Qs.say("shared", c["language"]), c["language"], "status_update", {"actions": ["file"]})
    return conversation(case_id)


@router.get("/{case_id}/read-aloud")
def read_aloud(case_id: str, user: Optional[dict] = Depends(auth.current_user)):
    _own(case_id, user)
    msgs = [m for m in get_store().list_messages(case_id) if m["sender"] == "assistant"]
    c = load_case(case_id)
    if not msgs:
        return C.read_aloud(case_id)
    m = msgs[-1]
    return {"text": m["content"], "language": c["language"], "audio_url": m.get("audio_url") or C._tts(m["content"], c["language"])}
