"""Stored documents. A complaint letter is frozen when the complaint is filed (the English official copy, plus the
citizen's own-language copy), and a resolution notice when the officer records a resolution. Each new snapshot of
the same type and language gets the next version number; older versions stay retrievable."""
from __future__ import annotations

from typing import Optional

from . import classify, letter_i18n, resolution_forms
from .interview_state import load_card
from ..store import get_store

TITLES = {
    "complaint_letter": {"en": "Complaint letter", "kn": "ದೂರು ಪತ್ರ", "hi": "शिकायत पत्र"},
    "resolution_notice": {"en": "Resolution notice", "kn": "ಪರಿಹಾರ ಸೂಚನೆ", "hi": "समाधान सूचना"},
}
NOTICE = {
    "en": {"heading": "Resolution notice", "docket": "Docket", "officer": "Recorded by", "date": "Date",
           "recorded": "Action recorded by the department", "message": "Message to the citizen",
           "note": "Officer's note", "next": "If you are not satisfied", "form_lang": ""},
    "kn": {"heading": "ಪರಿಹಾರ ಸೂಚನೆ", "docket": "ಡಾಕೆಟ್", "officer": "ದಾಖಲಿಸಿದವರು", "date": "ದಿನಾಂಕ",
           "recorded": "ಇಲಾಖೆ ದಾಖಲಿಸಿದ ಕ್ರಮ", "message": "ನಾಗರಿಕರಿಗೆ ಸಂದೇಶ", "note": "ಅಧಿಕಾರಿಯ ಟಿಪ್ಪಣಿ",
           "next": "ತೃಪ್ತಿ ಇಲ್ಲದಿದ್ದರೆ", "form_lang": "ಅಧಿಕಾರಿ ದಾಖಲಿಸಿದಂತೆ (ಇಂಗ್ಲಿಷ್)"},
    "hi": {"heading": "समाधान सूचना", "docket": "डॉकेट", "officer": "दर्ज करने वाले", "date": "दिनांक",
           "recorded": "विभाग द्वारा दर्ज कार्रवाई", "message": "नागरिक के लिए संदेश", "note": "अधिकारी की टिप्पणी",
           "next": "संतुष्ट न हों तो", "form_lang": "अधिकारी द्वारा दर्ज (अंग्रेज़ी में)"},
}


def _letter_text(L: dict) -> str:
    lab = L.get("labels") or letter_i18n.FRAME["en"]
    out = [f"{lab['from']}:", *L["from"], "", f"{lab['date']}: {L['date']}"]
    if L.get("ref"):
        out.append(f"{lab['ref']}: {L['ref']}")
    out += ["", f"{lab['to']}:", *L["to"], "", f"{lab['subject']}: {L['subject']}", "", L["salutation"], "", L["intro"], ""]
    for key, items, numbered in (("facts", L["facts"], True), ("figures", L["figures"], False)):
        if items:
            out.append(f"{lab[key]}:")
            out += [f"{i}. {t}" if numbered else f"- {t}" for i, t in enumerate(items, 1)]
            out.append("")
    if L.get("narrative"):
        out += [f"{lab['narrative']}:", L["narrative"], ""]
    out += [f"{lab['relief']}:", *L["prayer"], ""]
    if L["evidence"]:
        out += [f"{lab['enclosures']}:", *[f"{i}. {t}" for i, t in enumerate(L["evidence"], 1)], ""]
    out += [f"{lab['declaration']}:", L["declaration"], "", *L["signature"]]
    return "\n".join(out)


def letter(case_id: str, lang: str = "en", translate_rest: bool = True) -> dict:
    """The current letter (not stored) in `lang`: English is the official copy."""
    from ..routers import cases as C
    c = get_store().get_case(case_id)
    card = load_card(c.get("card_id") or classify.DEFAULT)
    d = C.build_draft(case_id)
    L = {**d["letter"], "language": "en", "labels": letter_i18n.FRAME["en"], "untranslated": []}
    if lang != "en":
        fields = C.fields_dict(case_id)
        meta = C.letter_meta(case_id, c, fields, card.get("card_id", ""))
        L = letter_i18n.localize(d["letter"], fields, card, lang, meta.get("has_bill_photo", False), translate_rest)
    return {"letter": L, "text": _letter_text(L), "claim_check_passed": bool(d["claim_check"].get("passed"))}


def _next_version(case_id: str, doc_type: str, lang: str) -> int:
    return 1 + sum(1 for x in get_store().list_documents(case_id=case_id) if x["doc_type"] == doc_type and x["language"] == lang)


def _languages(c: dict) -> list[str]:
    return ["en"] + ([c["language"]] if c.get("language") in ("kn", "hi") else [])


def snapshot_letter(case_id: str, reason: str = "filed") -> list[dict]:
    s = get_store()
    c = s.get_case(case_id)
    out = []
    for lang in _languages(c):
        r = letter(case_id, lang)
        L = {**r["letter"], "text": r["text"], "claim_check_passed": r["claim_check_passed"]}
        out.append(s.add_document({
            "case_id": case_id, "user_id": c.get("user_id"), "doc_type": "complaint_letter", "language": lang,
            "title": TITLES["complaint_letter"][lang], "version": _next_version(case_id, "complaint_letter", lang),
            "content": {**L, "docket_number": c.get("docket_number"), "reason": reason, "official": lang == "en"}}))
    return out


def snapshot_resolution(case_id: str) -> list[dict]:
    s = get_store()
    c = s.get_case(case_id)
    card = load_card(c.get("card_id") or classify.DEFAULT)
    oa = c.get("officer_action") or {}
    form = oa.get("resolution_form") or {}
    rows = [{"label": f["label"], "value": form[f["key"]]} for f in resolution_forms.form_for(card.get("card_id"))
            if form.get(f["key"])]
    route = card.get("escalation_route", [])
    out = []
    for lang in _languages(c):
        message = c.get("voice_update_text") or ""
        if lang != c.get("language"):  # the voice-back is in the citizen's language; the official copy shows the record
            message = ""
        out.append(s.add_document({
            "case_id": case_id, "user_id": c.get("user_id"), "doc_type": "resolution_notice", "language": lang,
            "title": TITLES["resolution_notice"][lang], "version": _next_version(case_id, "resolution_notice", lang),
            "content": {"labels": NOTICE[lang], "docket_number": c.get("docket_number"),
                        "complaint": (card.get("label") or {}).get(lang) or (card.get("label") or {}).get("en", ""),
                        "officer": oa.get("resolved_by") or oa.get("officer_name") or "", "date": c.get("updated_at"),
                        "form": rows, "note": oa.get("resolution_note", ""), "message": message,
                        "next_forum": route[1]["forum"] if len(route) > 1 else "",
                        "untranslated": ["form", "note"] if lang != "en" else []}}))
    return out


def ensure(case_id: str) -> None:
    """Complaints filed before v18 get their letter stored the first time someone asks for documents."""
    c = get_store().get_case(case_id)
    if not c or c["status"] in ("draft", "awaiting_consent"):
        return
    have = {x["doc_type"] for x in get_store().list_documents(case_id=case_id)}
    if "complaint_letter" not in have:
        snapshot_letter(case_id, "stored_later")
    if "resolution_notice" not in have and (c.get("officer_action") or {}).get("resolution_form"):
        snapshot_resolution(case_id)


def public(d: dict, with_content: bool = False) -> dict:
    out = {k: d[k] for k in ("id", "case_id", "doc_type", "language", "title", "version", "created_at")}
    out["docket_number"] = (d.get("content") or {}).get("docket_number")
    out["official"] = bool((d.get("content") or {}).get("official"))
    if with_content:
        out["content"] = d.get("content") or {}
    return out


def latest(case_id: str, doc_type: str, lang: str) -> Optional[dict]:
    docs = [x for x in get_store().list_documents(case_id=case_id) if x["doc_type"] == doc_type and x["language"] == lang]
    return docs[-1] if docs else None
