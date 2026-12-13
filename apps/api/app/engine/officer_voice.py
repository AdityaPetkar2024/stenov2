"""One spoken update from the officer -> every field of the issue's Proof of Resolution form, plus the note.

Rules: nothing is invented. A choice is set only from words the officer said; a reference number or amount only if
those digits were spoken; a date only from "today / yesterday / at 4 pm / 12 December". When an LLM is configured it
reads the speech first (it copes with Hindi / Kannada and loose phrasing), but its answer is checked against the
same rules and the deterministic reading fills whatever it left out. The officer still reviews and presses Send, and
closure_guard still checks everything."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Optional

from . import resolution_forms as RF

CHOICE_WORDS: dict[str, list[tuple[str, str]]] = {
    # field key -> [(regex, option)], first match wins, so negatives come first
    "supply_restored": [(r"not (yet )?(been )?restored|still (no|off)|not back", "no"),
                        (r"restor|is back|came back|resumed|supply (is )?(on|normal)|bijli aa gayi|ಕರೆಂಟ್ ಬಂದ", "yes")],
    "reconnected": [(r"not (yet )?(been )?reconnect|still disconnected", "no"),
                    (r"reconnect|restor|connection (was |has been )?(given back|restored)", "yes")],
    "notice_status": [(r"\bno notice|without (a |any )?notice|notice was not|not served", "no notice served"),
                      (r"not applicable|\bn/?a\b", "not applicable"),
                      (r"notice (was |had been )?(served|given|issued|sent)|served (a |the )?notice", "yes, with date")],
    "verification": [(r"re-?read|read the meter again|fresh reading", "meter re-read"),
                     (r"meter (was )?test|tested the meter|accuracy test", "meter tested"),
                     (r"site|inspect|visited|spot", "site inspection"),
                     (r"record|ledger|billing history|consumption history|reviewed", "billing records reviewed")],
    "outcome": [(r"bill (was |has been |is )?(corrected|revised|reduced)|revised bill|refund|credit(ed)?", "bill corrected"),
                (r"bill (was |is )?(found )?(correct|right|valid|in order)|no error", "bill found correct"),
                (r"(ration|rice|grain|wheat|stock) (was |has been )?(supplied|issued|given|distributed)|supplied|issued .*kg", "ration supplied"),
                (r"entitlement (was |has been )?correct", "entitlement corrected"),
                (r"card (details )?(was |were |has been )?updated|updated the card", "card details updated"),
                (r"against the (shop|dealer)|shop (was )?(suspended|penali[sz]ed|fined)|notice to the (shop|dealer)", "action taken against shop"),
                (r"not eligible", "not eligible (explained)")],
    "test_action": [(r"replac", "meter replaced"), (r"test", "meter tested")],
    "connection_status": [(r"(work )?pending|sanctioned|not yet released", "sanctioned, work pending"),
                          (r"released|energi[sz]ed|connection (was |has been )?(given|provided)", "connection released")],
}

TEXT_WORDS = {
    "cause": r"because|due to|cause|fuse|transformer|snapp|fault|tripp|burnt|tree|cable|jumper",
    "action_taken": r"replac|repair|fix|crew|lineman|team|we |issued|changed|authori[sz]|restor|supplied",
    "reason_found": r"because|due to|reason|arrear|unpaid|dues|disconnect",
    "delay_reason": r"because|due to|delay|pending|awaiting|shortage|approval",
    "discrepancy_checked": r"check|compar|found|investigat|verif|look|reading|units",
    "issue_investigated": r"check|investigat|found|verif|visited|complain",
    "why_correct": r"reading|units|tariff|consum|slab|kwh",
    "test_result": r"result|accura|error|within|percent|%|new meter|serial|fast|slow",
}
REF_KEYS = {"reference", "revised_bill_ref", "test_report_ref"}
REF_CUE = {  # tried in order: the most specific cue wins
    "reference": [r"reference|\bref\b|job card|docket|ticket", r"inspection|verification|service|complaint"],
    "revised_bill_ref": [r"revised bill|new bill", r"\bbill"],
    "test_report_ref": [r"test report|\breport", r"replacement", r"serial"],
}
DT_KEYS = {"restored_at", "reconnected_at", "test_date", "released_on"}
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _sentences(text: str) -> list[str]:
    return [s.strip(" ,") for s in re.split(r"(?<=[.!?।])\s+|;\s*|\s+(?:and then|after that|also)\s+", text) if s.strip(" ,")]


def _sentence_case(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return s
    s = s[0].upper() + s[1:]
    return s if s[-1] in ".!?।" else s + "."


def _ref(text: str, key: str) -> Optional[str]:
    for cue in REF_CUE[key]:
        m = re.search(r"(?:" + cue + r")\s*(?:number|no\.?|num|id|#)?\s*(?:is|was|:|-)?\s*((?:[A-Za-z]{1,6}[\s/-]?)?\d[\w/.-]{1,30})",
                      text, re.I)
        if m:
            v = m.group(1).strip(" .,").upper()
            if RF.REF_RE.match(v):
                return v
    return None


def _amount(text: str) -> Optional[str]:
    m = re.search(r"(?:rs\.?|rupees|₹|inr)\s*([\d,]+(?:\.\d+)?)|([\d,]+(?:\.\d+)?)\s*(?:rs\b|rupees)", text, re.I)
    if not m:
        return None
    return (m.group(1) or m.group(2)).replace(",", "")


def _kg(text: str) -> Optional[str]:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|kgs|kilo)", text, re.I)
    return m.group(1) if m else None


def _when(text: str, now: Optional[datetime] = None) -> Optional[str]:
    now = now or datetime.now()
    t = text.lower()
    day = None
    if re.search(r"\byesterday\b|\bkal\b", t):
        day = (now - timedelta(days=1)).date()
    elif re.search(r"\btoday\b|\bthis (morning|afternoon|evening)\b|\baaj\b|\bjust now\b", t):
        day = now.date()
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", t)
    if m:
        try:
            d = now.replace(month=MONTHS[m.group(2)], day=int(m.group(1)))
            day = (d if d.date() <= now.date() else d.replace(year=now.year - 1)).date()
        except ValueError:
            pass
    m2 = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", t)
    if m2:
        try:
            y = int(m2.group(3)) + (2000 if len(m2.group(3)) == 2 else 0)
            day = datetime(y, int(m2.group(2)), int(m2.group(1))).date()
        except ValueError:
            pass
    hh = mm = None
    tm = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)", t) or re.search(r"\bat (\d{1,2})[:.](\d{2})\b", t)
    if tm:
        hh, mm = int(tm.group(1)), int(tm.group(2) or 0)
        ap = (tm.group(3) if tm.lastindex and tm.lastindex >= 3 else "") or ""
        if ap.startswith("p") and hh < 12:
            hh += 12
        if ap.startswith("a") and hh == 12:
            hh = 0
    if day is None and hh is None:
        return None
    day = day or now.date()
    if hh is None:
        hh, mm = (now.hour, now.minute) if day == now.date() else (12, 0)
    try:
        out = datetime(day.year, day.month, day.day, hh, mm or 0)
    except ValueError:
        return None
    if out > now:  # "at 4 pm" said at 2 pm means yesterday was not meant; never record a future time
        out = now
    return out.strftime("%Y-%m-%dT%H:%M")


def parse(card_id: Optional[str], text: str, now: Optional[datetime] = None) -> dict:
    """Deterministic reading. Returns {'values': {...}, 'note': str}."""
    text = re.sub(r"\s+", " ", text or "").strip()
    low = text.lower()
    sents = _sentences(text)
    values: dict[str, str] = {}
    fields = RF.form_for(card_id)
    for f in fields:
        k, kind = f["key"], f["kind"]
        if kind == "choice":
            for rx, opt in CHOICE_WORDS.get(k, []):
                if opt in f["options"] and re.search(rx, low):
                    values[k] = opt
                    break
        elif kind == "ref":
            v = _ref(text, k if k in REF_CUE else "reference")
            if v:
                values[k] = v
        elif kind == "amount":
            v = _kg(text) if k == "quantity_kg" else _amount(text)
            if v:
                values[k] = v
        elif kind == "datetime":
            v = _when(text, now)
            if v:
                values[k] = v
    used: set[int] = set()
    # what was DONE is claimed first, so "crew replaced the fuse at the transformer" is the action, not the cause
    for f in sorted(fields, key=lambda f: f["key"] != "action_taken"):
        if f["kind"] != "text" or not RF._active(f, values):
            continue
        rx = TEXT_WORDS.get(f["key"], "")
        picked = [i for i, s in enumerate(sents) if rx and re.search(rx, s, re.I) and i not in used]
        if picked:
            used.update(picked)
            values[f["key"]] = " ".join(_sentence_case(sents[i]) for i in picked)
        elif f["required"] and len(text) >= f.get("min_len", 0):
            values[f["key"]] = _sentence_case(text)
    return {"values": values, "note": _sentence_case(text)}


def _llm_read(llm, card_id: Optional[str], text: str) -> dict:
    fields = [f for f in RF.form_for(card_id)]
    props = {f["key"]: ({"type": "string", "enum": f["options"]} if f["kind"] == "choice" else {"type": "string"})
             for f in fields}
    schema = {"type": "object", "properties": {"fields": {"type": "object", "properties": props},
                                                 "note_to_citizen": {"type": "string"}},
              "required": ["fields", "note_to_citizen"]}
    sys = ("You fill a government officer's complaint-resolution form from what the officer said aloud (English, Hindi "
           "or Kannada). Use ONLY facts the officer stated; leave a field null if it was not said. Never invent "
           "reference numbers, amounts or dates. Write text fields as short formal English. Dates as YYYY-MM-DDTHH:MM "
           f"(now is {datetime.now().strftime('%Y-%m-%dT%H:%M')}). note_to_citizen: the officer's update as 1-3 plain "
           "formal English sentences, keeping every number and reference they said.")
    user = {"form": [{"key": f["key"], "label": f["label"], "kind": f["kind"], "options": f["options"]} for f in fields],
            "officer_said": text}
    return llm.json(sys, user, schema=schema, max_tokens=800)


def _digits(s: str) -> str:
    return re.sub(r"[^0-9]", "", s or "")


def fill(card_id: Optional[str], text: str, llm=None, now: Optional[datetime] = None) -> dict:
    base = parse(card_id, text, now)
    out = dict(base["values"])
    note = base["note"]
    source = "rules"
    if llm is not None:
        try:
            r = _llm_read(llm, card_id, text)
            spoken_digits = _digits(text)
            for f in RF.form_for(card_id):
                k, v = f["key"], ((r.get("fields") or {}).get(f["key"]) or "")
                v = str(v).strip()
                if not v:
                    continue
                if f["kind"] == "choice" and v not in f["options"]:
                    continue
                if f["kind"] in ("ref", "amount") and (not _digits(v) or _digits(v) not in spoken_digits):
                    continue  # a number the officer never said is never recorded
                if f["kind"] == "datetime" and not RF._parse_dt(v):
                    continue
                out[k] = v
            if (r.get("note_to_citizen") or "").strip():
                note = r["note_to_citizen"].strip()
            source = "llm+rules"
        except Exception:  # noqa: BLE001 - the deterministic reading is always there
            pass
    filled = [f["key"] for f in RF.form_for(card_id) if out.get(f["key"]) and RF._active(f, out)]
    missing = [f["label"] for f in RF.form_for(card_id) if f["required"] and RF._active(f, out) and not out.get(f["key"])]
    return {"values": out, "note": note, "filled": filled, "missing": missing, "source": source}
