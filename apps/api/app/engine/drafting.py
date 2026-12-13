"""Compile the filing draft from confirmed fields + the verified procedure card, then run claim_checker."""
from __future__ import annotations

from . import claim_checker
from .common import fmt_amount, parse_amount
from .interview_state import load_card

LABELS = {
    "consumer_name": ("Consumer name", "ಗ್ರಾಹಕರ ಹೆಸರು"),
    "account_id": ("Account ID / RR No.", "ಖಾತೆ ಸಂಖ್ಯೆ"),
    "taluk": ("Taluk", "ತಾಲ್ಲೂಕು"),
    "disputed_amount": ("Disputed bill amount (Rs)", "ಆಕ್ಷೇಪಿತ ಬಿಲ್ ಮೊತ್ತ (ರೂ)"),
    "previous_avg_amount": ("Previous average bill (Rs)", "ಹಿಂದಿನ ಸರಾಸರಿ ಬಿಲ್ (ರೂ)"),
    "bill_date": ("Bill date", "ಬಿಲ್ ದಿನಾಂಕ"),
    "due_date": ("Due date", "ಪಾವತಿ ಕೊನೆಯ ದಿನಾಂಕ"),
    "outage_since": ("No supply since", "ವಿದ್ಯುತ್ ಇಲ್ಲದ ದಿನಾಂಕದಿಂದ"),
    "disconnection_date": ("Date of disconnection", "ಸಂಪರ್ಕ ಕಡಿತದ ದಿನಾಂಕ"),
    "notice_received": ("Written notice received", "ಲಿಖಿತ ನೋಟಿಸ್ ಬಂದಿದೆಯೇ"),
    "bill_paid": ("Own bill paid", "ತಮ್ಮ ಬಿಲ್ ಕಟ್ಟಿದ್ದಾರೆ"),
    "meter_problem": ("Meter problem reported", "ಮೀಟರ್ ಸಮಸ್ಯೆ"),
    "complaint_date": ("Earlier meter complaint date", "ಹಿಂದಿನ ದೂರಿನ ದಿನಾಂಕ"),
    "application_number": ("Application number", "ಅರ್ಜಿ ಸಂಖ್ಯೆ"),
    "application_date": ("Application date", "ಅರ್ಜಿ ದಿನಾಂಕ"),
    "area_type": ("Area", "ಪ್ರದೇಶ"),
    "ration_card_number": ("Ration card number", "ಪಡಿತರ ಚೀಟಿ ಸಂಖ್ಯೆ"),
    "ration_card_type": ("Card type", "ಕಾರ್ಡ್ ಪ್ರಕಾರ"),
    "family_members": ("Persons on the card", "ಕಾರ್ಡ್‌ನಲ್ಲಿರುವ ಜನರು"),
    "ration_problem": ("Problem", "ಸಮಸ್ಯೆ"),
    "ration_received_kg": ("Foodgrains received (kg)", "ಸಿಕ್ಕ ಧಾನ್ಯ (ಕೆಜಿ)"),
    "ration_month": ("Month", "ತಿಂಗಳು"),
    "epid": ("Property ePID / Application No.", "ಆಸ್ತಿ ePID / ಅರ್ಜಿ ಸಂಖ್ಯೆ"),
    "khata_problem": ("e-Khata issue", "ಇ-ಖಾತಾ ಸಮಸ್ಯೆ"),
    "khata_applied_date": ("e-Khata application date", "ಇ-ಖಾತಾ ಅರ್ಜಿ ದಿನಾಂಕ"),
}


def _val(k, v):
    from .questions import VALUE_LABELS
    if k in VALUE_LABELS:
        return VALUE_LABELS[k].get(v, {}).get("en", v)
    if k in ("disputed_amount", "previous_avg_amount"):
        a = parse_amount(v)
        return fmt_amount(a) if a is not None else v
    return v


def _yn(v: str | None) -> str:
    return {"yes": "Yes", "no": "No"}.get((v or "").strip().lower(), v or "")


def _facts(card_id: str, f: dict[str, str]) -> list[str]:
    """Chronological statement of facts, built only from confirmed fields."""
    out: list[str] = []
    acct = f.get("account_id")
    acct_txt = f" (Account ID / RR No. {acct})" if acct else ""
    if f.get("application_date") or f.get("application_number"):
        s = "I applied for a new electricity connection"
        if f.get("application_date"):
            s = f"On {f['application_date']}, " + s
        if f.get("application_number"):
            s += f" (Application No. {f['application_number']})"
        if f.get("area_type"):
            s += f" for premises in a {f['area_type']} area"
        out.append(s + ". The connection has not been released so far.")
    if f.get("bill_date") or f.get("disputed_amount"):
        s = "I received an electricity bill" + acct_txt
        if f.get("bill_date"):
            s = f"On {f['bill_date']}, " + s
        if f.get("disputed_amount"):
            s += f" for Rs {_val('disputed_amount', f['disputed_amount'])}"
        if f.get("due_date"):
            s += f", with the due date {f['due_date']}"
        out.append(s + ".")
        if f.get("previous_avg_amount"):
            out.append(f"My bills in earlier months averaged about Rs {_val('previous_avg_amount', f['previous_avg_amount'])}.")
    if f.get("meter_problem") or f.get("complaint_date"):
        s = "I noticed a problem with my electricity meter" + acct_txt
        if f.get("meter_problem"):
            s += f": {f['meter_problem']}"
        out.append(s + ".")
        if f.get("complaint_date"):
            out.append(f"I reported this problem to BESCOM on {f['complaint_date']}, but it has not been resolved.")
    if f.get("outage_since"):
        out.append(f"There has been no electricity supply at my premises{acct_txt} since {f['outage_since']}.")
    if f.get("disconnection_date"):
        out.append(f"On {f['disconnection_date']}, the electricity supply to my premises{acct_txt} was disconnected "
                   "(the fuse was removed).")
        if f.get("notice_received"):
            v = (f["notice_received"] or "").strip().lower()
            out.append({"yes": "A written notice was served on me before the disconnection.",
                        "no": "No written notice was served on me before the disconnection."}.get(
                v, "Written notice received before disconnection: " + _yn(f["notice_received"]) + "."))
        if f.get("bill_paid"):
            v = (f["bill_paid"] or "").strip().lower()
            out.append({"yes": "My own electricity bill had been paid in full.",
                        "no": "My own electricity bill had not been paid."}.get(
                v, "My own electricity bill had been paid: " + _yn(f["bill_paid"]) + "."))
    if card_id.startswith("ration"):
        card = f.get("ration_card_number")
        typ = _val("ration_card_type", f["ration_card_type"]) if f.get("ration_card_type") else ""
        s = "I hold a" + (f" {typ}" if typ else "") + " ration card" + (f", No. {card}" if card else "")
        if f.get("family_members"):
            s += f", with {f['family_members']} persons on the card"
        out.append(s + ".")
        month = f.get("ration_month")
        if f.get("ration_problem"):
            out.append(("For " + month + ", " if month else "") + "at the fair price shop: "
                       + _val("ration_problem", f["ration_problem"]) + ".")
        if f.get("ration_received_kg"):
            out.append(f"Foodgrains actually received: {f['ration_received_kg']} kg.")
    if card_id.startswith("ekhata") or card_id.startswith("khata"):
        epid = f.get("epid")
        s = "I submitted / hold a municipal property e-Khata record on GBA e-Aasthi" + (f" (Property ePID / Application No. {epid})" if epid else "")
        if f.get("khata_applied_date"):
            s += f", applied on {f['khata_applied_date']}"
        out.append(s + ".")
        if f.get("khata_problem"):
            out.append("Nature of the e-Khata grievance: " + _val("khata_problem", f["khata_problem"]) + ".")
    return out


def _evidence(card_id: str, f: dict[str, str], has_bill_photo: bool) -> list[str]:
    ev = []
    if has_bill_photo:
        ev.append("Photo of the electricity bill (uploaded with this complaint)")
    elif f.get("bill_date"):
        ev.append(f"Copy of the electricity bill dated {f['bill_date']}")
    if f.get("account_id") and not card_id.startswith("ration") and not ev:
        ev.append("Copy of a recent electricity bill showing the Account ID / RR No.")
    if f.get("complaint_date"):
        ev.append(f"Reference of the earlier complaint made on {f['complaint_date']}")
    if f.get("application_number"):
        ev.append("Acknowledgement of the connection application")
    if (f.get("notice_received") or "").lower() == "yes":
        ev.append("Copy of the notice received")
    if (f.get("bill_paid") or "").lower() == "yes":
        ev.append("Receipt for the bill payment")
    if card_id.startswith("ration"):
        ev.append("Copy of the ration card")
    if card_id.startswith("ekhata") or card_id.startswith("khata"):
        ev.append("Copy of Registered Title / Sale Deed and current SAS Property Tax Paid Receipt")
        ev.append("GBA e-Aasthi Draft e-Khata / Application Acknowledgement showing Property ePID")
    return ev


def _today() -> str:
    from datetime import date
    return date.today().strftime("%d %B %Y")


def build_letter(fields: dict[str, str], audit: dict, narrative: str, card: dict, meta: dict) -> dict:
    card_id = card.get("card_id", "")
    auth = card["authority"]
    dr = card.get("draft", {})
    name = fields.get("consumer_name") or meta.get("name") or "Complainant"
    if name.isascii() and name == name.lower():
        name = name.title()  # "aditya" -> "Aditya"
    locality = fields.get("taluk") or meta.get("locality") or ""
    from_lines = [name]
    if locality:
        from_lines.append(locality + ("" if "bengaluru" in locality.lower() or "bangalore" in locality.lower()
                                      else ", Bengaluru"))
    if meta.get("phone"):
        from_lines.append(f"Mobile: {meta['phone']}")
    office = meta.get("office")
    if office:
        to_lines = [office["designation"], office["office"], *office.get("lines", [])]
    else:
        to_lines = [auth["name"]]
        if locality:
            to_lines.append(f"(office serving {locality}, Bengaluru)")
    id_label, id_val = None, None
    for k, lab in (("account_id", "Account ID / RR No."), ("application_number", "Application No."),
                   ("ration_card_number", "Ration Card No."), ("epid", "Property ePID / Application No.")):
        if fields.get(k):
            id_label, id_val = lab, fields[k]
            break
    subject = dr.get("subject_en", "Complaint")
    if id_val:
        subject += f" - {id_label} {id_val}"
    figures = []
    if fields.get("disputed_amount"):
        figures.append(f"Disputed bill amount: Rs {_val('disputed_amount', fields['disputed_amount'])}")
    if fields.get("previous_avg_amount"):
        figures.append(f"Previous average bill: Rs {_val('previous_avg_amount', fields['previous_avg_amount'])}")
    # restatements ("Citizen reports ...") repeat the facts above in the third person: keep only the checks
    figures += [fl["detail"] for fl in audit.get("flags", []) if not fl["detail"].startswith("Citizen reports")]
    route = card.get("escalation_route", [])
    first = route[0] if route else {}
    nxt = route[1] if len(route) > 1 else None
    request = dr.get("request_en", "Request: please look into this complaint and reply in writing.")
    request = request.split(":", 1)[1].strip() if request.lower().startswith("request:") else request
    request = request[:1].upper() + request[1:]
    timeline = ""
    if first.get("days") and nxt:
        if first.get("note"):  # a follow-up reminder, not a limit in law
            timeline = (f"I request a written reply at the earliest. If the grievance is not resolved within "
                        f"{first['days']} days, I shall approach the {nxt['forum']}.")
        else:
            timeline = (f"I request that the grievance be resolved and a written reply given within {first['days']} "
                        f"days, failing which I shall approach the {nxt['forum']}.")
    return {
        "from": from_lines,
        "date": meta.get("date") or _today(),
        "ref": meta.get("ref") or "",
        "to": to_lines,
        "to_source": ({"chunk_id": office["chunk_id"], "url": office.get("source_url"), "match": office.get("match")}
                      if office else None),
        "subject": subject,
        "salutation": "Sir / Madam,",
        "intro": f"I, {name}" + (f", a resident of {locality}," if locality else ",")
                 + " respectfully submit the following complaint for your kind action.",
        "facts": _facts(card_id, fields),
        "figures": figures,
        "narrative": narrative,
        "evidence": _evidence(card_id, fields, bool(meta.get("has_bill_photo"))),
        "prayer": [request] + ([timeline] if timeline else []),
        "declaration": "I declare that the facts stated above are true and correct to the best of my knowledge "
                       "and belief.",
        "signature": ["Yours faithfully,", "", "(Signature)", name] + ([f"Place: {locality}"] if locality else [])
                     + [f"Date: {meta.get('date') or _today()}"],
        "ipgrs_category": auth.get("ipgrs_taxonomy", ""),
    }


def render_letter(L: dict) -> str:
    out = ["From:", *L["from"], "", f"Date: {L['date']}"]
    if L.get("ref"):
        out.append(f"Ref: {L['ref']}")
    out += ["", "To:", *L["to"], "", f"Subject: {L['subject']}", "", L["salutation"], "", L["intro"], ""]
    if L["facts"]:
        out.append("Facts of the case:")
        out += [f"{i}. {t}" for i, t in enumerate(L["facts"], 1)]
        out.append("")
    if L["figures"]:
        out.append("Key figures:")
        out += [f"- {t}" for t in L["figures"]]
        out.append("")
    if L.get("narrative"):
        out += ["Description of the problem:", L["narrative"], ""]
    out.append("Relief requested:")
    out += L["prayer"]
    out.append("")
    if L["evidence"]:
        out.append("Enclosures:")
        out += [f"{i}. {t}" for i, t in enumerate(L["evidence"], 1)]
        out.append("")
    out += ["Declaration:", L["declaration"], "", *L["signature"]]
    return "\n".join(out)


def compile_draft(fields: dict[str, str], audit: dict, narrative: str = "", card_id: str = "elec_billing_bescom_ka",
                  filing_lang: str = "en", meta: dict | None = None) -> dict:
    card = load_card(card_id)
    meta = meta or {}
    auth = card["authority"]["name"]
    dr = card.get("draft", {})
    letter = build_letter(fields, audit, narrative, card, meta)
    text_en = render_letter(letter)

    lines_kn = ["ಗೆ: " + card["authority"].get("name_kn", "ಸಹಾಯಕ ಕಾರ್ಯನಿರ್ವಾಹಕ ಎಂಜಿನಿಯರ್ (AEE), ಬೆಸ್ಕಾಂ ಉಪವಿಭಾಗ"),
                dr.get("subject_kn", "ವಿಷಯ: ವಿದ್ಯುತ್ ಬಿಲ್ ಮರುಪರಿಶೀಲನೆಗೆ ಮನವಿ"), ""]
    for k, (_, kn) in LABELS.items():
        if fields.get(k):
            lines_kn.append(f"{kn}: {_val(k, fields[k])}")
    lines_kn += ["", dr.get("request_kn", "ಮನವಿ: ಮೀಟರ್ ರೀಡಿಂಗ್ ಮತ್ತು ಬಿಲ್ ಮರುಪರಿಶೀಲಿಸಿ, ಪರಿಷ್ಕೃತ ಬಿಲ್ ಅಥವಾ ತಪಾಸಣೆ ಫಲಿತಾಂಶವನ್ನು ಲಿಖಿತವಾಗಿ ನೀಡಿ.")]
    text_kn = "\n".join(lines_kn)

    # Numbers the letter's boilerplate may carry (date, ref, contact, office codes, timeline) are allowed;
    # every confirmed figure must still appear 1:1 and the narrative stays fail-closed.
    boiler = " ".join([*letter["from"], letter["date"], letter["ref"], *letter["to"], *letter["prayer"],
                       *letter["signature"], *letter["evidence"]])
    allowed = (auth + " " + card["authority"]["ipgrs_taxonomy"] + " " + boiler + " "
               + " ".join(f["detail"] for f in audit.get("flags", [])))
    import re
    # paragraph numbers ("1. ", "2. ") are layout, not figures
    check = claim_checker.check(fields, re.sub(r"(?m)^\d+\. ", "", text_en), allowed_text=allowed, narrative=narrative)
    if not check["passed"] and narrative:
        # Fail closed on the LLM narrative only: drop it and re-check the templated draft.
        dropped = compile_draft(fields, audit, "", card_id, filing_lang, meta)
        dropped["claim_check"]["narrative_dropped"] = check
        return dropped
    return {"text_en": text_en, "text_kn": text_kn, "letter": letter, "filing_language": filing_lang,
            "claim_check": check, "escalation_route": card["escalation_route"], "authority": card["authority"]}
