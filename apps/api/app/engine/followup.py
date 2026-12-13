"""Questions about a complaint that is already filed: status, deadline, next step, letter, docket, who handles it.
Answers come only from the case record and the procedure card (no LLM, nothing invented). Dates use the real clock;
the officer desk's demo clock never changes what a citizen is told."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from . import lifecycle as L
from .interview_state import load_card

INTENTS = {
    "status": r"\bstatus\b|\bupdate\b|what happened|any news|progress|ಸ್ಥಿತಿ|ಏನಾಯ್ತು|ಏನಾಯಿತು|ಅಪ್ಡೇಟ್|ಅಪ್‌ಡೇಟ್|स्थिति|क्या हुआ|अपडेट|kya hua|enaaytu|sthiti",
    "deadline": r"how (many|long)|when will|deadline|days left|ಎಷ್ಟು ದಿನ|ಯಾವಾಗ|कितने दिन|कब तक|kab tak|kitne din|yavaga",
    "next": r"what next|next step|escalat|not (yet )?resolved|appeal|ombudsman|\bcgrf\b|ಮುಂದೇನು|ಮುಂದಿನ ಹಂತ|ಮೇಲ್ಮನವಿ|आगे क्या|अगला कदम|aage kya",
    "letter": r"\bletter\b|\bpdf\b|copy of (my )?complaint|ಪತ್ರ|पत्र|chitthi|"
              r"(show|see|view|दिखा|दिखाओ|दिखाइए|dikha|ತೋರಿಸ)\w*.{0,40}(complaint|शिकायत|ದೂರು)|"
              r"(complaint|शिकायत|ದೂರು).{0,40}(show|दिखा|dikha|ತೋರಿಸ)",
    "docket": r"docket|complaint (number|no)|reference (number|no)|ಡಾಕೆಟ್|ದೂರು ಸಂಖ್ಯೆ|डॉकेट|शिकायत (संख्या|नंबर)",
    "officer": r"who is (handling|looking)|which officer|ಯಾವ ಅಧಿಕಾರಿ|कौन (अधिकारी|देख)",
}
_RX = {k: re.compile(v, re.I) for k, v in INTENTS.items()}
_MINE = re.compile(r"\bmy\b|complaint|ದೂರು|ನನ್ನ|मेरी|मेरा|शिकायत|meri|mera|nanna", re.I)
PERSONAL = {"status", "letter", "docket", "officer"}  # always about the citizen's own complaint
DOCKET_RX = re.compile(r"\b[A-Z]{2,8}-[A-Z]{2,4}-\d{6}-\d{4}\b|\bFCS-[\w-]+\b", re.I)


def detect(text: str) -> list[str]:
    """Follow-up intents in the text. Deadline / next-step words count only with a reference to the citizen's own
    complaint, so 'how many days for a meter test?' stays a rights question."""
    t = text or ""
    found = [k for k, rx in _RX.items() if rx.search(t)]
    return [k for k in found if k in PERSONAL or _MINE.search(t)]


def docket_in(text: str) -> Optional[str]:
    m = DOCKET_RX.search(text or "")
    return m.group(0).upper() if m else None


ST = {
    "en": {"draft": "a draft, not filed yet", "awaiting_consent": "waiting for your approval", "ready_to_submit": "ready to file",
           "submitted": "submitted, waiting for the officer", "under_review": "under review by the officer",
           "in_progress": "in progress: an officer is working on it", "awaiting_info": "waiting for information from you",
           "resolved": "marked resolved by the department, waiting for you to accept or dispute", "closed": "closed",
           "rejected": "rejected by the department", "reopened": "reopened and back with the department",
           "escalated": "escalated"},
    "kn": {"draft": "ಕರಡು, ಇನ್ನೂ ಸಲ್ಲಿಸಿಲ್ಲ", "awaiting_consent": "ನಿಮ್ಮ ಒಪ್ಪಿಗೆಗಾಗಿ ಕಾಯುತ್ತಿದೆ", "ready_to_submit": "ಸಲ್ಲಿಸಲು ಸಿದ್ಧ",
           "submitted": "ಸಲ್ಲಿಸಲಾಗಿದೆ, ಅಧಿಕಾರಿಗಾಗಿ ಕಾಯುತ್ತಿದೆ", "under_review": "ಅಧಿಕಾರಿ ಪರಿಶೀಲಿಸುತ್ತಿದ್ದಾರೆ",
           "in_progress": "ಕೆಲಸ ನಡೆಯುತ್ತಿದೆ: ಅಧಿಕಾರಿ ಕ್ರಮ ಕೈಗೊಳ್ಳುತ್ತಿದ್ದಾರೆ", "awaiting_info": "ನಿಮ್ಮಿಂದ ಮಾಹಿತಿಗಾಗಿ ಕಾಯುತ್ತಿದೆ",
           "resolved": "ಇಲಾಖೆ ಪರಿಹರಿಸಲಾಗಿದೆ ಎಂದಿದೆ, ನೀವು ಸ್ವೀಕರಿಸಬೇಕು ಅಥವಾ ಆಕ್ಷೇಪಿಸಬೇಕು", "closed": "ಮುಕ್ತಾಯವಾಗಿದೆ",
           "rejected": "ಇಲಾಖೆ ತಿರಸ್ಕರಿಸಿದೆ", "reopened": "ಮತ್ತೆ ತೆರೆದು ಇಲಾಖೆಗೆ ಹಿಂದಿರುಗಿಸಲಾಗಿದೆ", "escalated": "ಮೇಲ್ಮನವಿಗೆ ಹೋಗಿದೆ"},
    "hi": {"draft": "मसौदा, अभी दर्ज नहीं", "awaiting_consent": "आपकी मंज़ूरी का इंतज़ार", "ready_to_submit": "दर्ज करने को तैयार",
           "submitted": "दर्ज, अधिकारी का इंतज़ार", "under_review": "अधिकारी जाँच कर रहे हैं",
           "in_progress": "कार्रवाई जारी: अधिकारी काम कर रहे हैं", "awaiting_info": "आपसे जानकारी का इंतज़ार",
           "resolved": "विभाग ने हल बताया है, आपको स्वीकार या विवाद करना है", "closed": "बंद",
           "rejected": "विभाग ने अस्वीकार किया", "reopened": "फिर से खुली और विभाग के पास वापस", "escalated": "आगे बढ़ाई गई"},
}
S = {
    "en": {"head": "{label}, docket {docket}: {status}.", "latest": "Latest from the department ({when}): {text}",
           "assigned": "Handled by {who}.", "not_assigned": "No officer has taken it up yet.",
           "reminder": "Steno's follow-up date is {date} ({left}). This is a reminder date, not a time limit in law.",
           "deadline": "The reply is due by {date} ({left}).", "left": "{n} days left", "over": "{n} days overdue", "today": "due today",
           "next_resolved": "Next step: listen to the reply, then press Accept if it is fixed or Dispute if it is not.",
           "next_info": "Next step: reply here with the information the officer asked for.",
           "next_wait": "Next step: wait for the department until {date}. If it is not resolved by then, you can approach the {forum}.",
           "next_now": "The follow-up date has passed. You can now approach the {forum}. I can help you prepare it.",
           "next_after": "If you are not satisfied, the next forum is the {forum}.",
           "next_closed": "This complaint is closed. If the problem comes back, start a new complaint.",
           "letter": "Your complaint letter is saved. Tap View letter to read, download or share it as PDF.",
           "docket": "Your docket number is {docket}.", "no_docket": "This complaint has no docket number yet.",
           "which": "You have {n} complaints. Which one do you mean?", "none": "You have no filed complaints yet.",
           "other": "This is about another complaint. Open it to continue there."},
    "kn": {"head": "{label}, ಡಾಕೆಟ್ {docket}: {status}.", "latest": "ಇಲಾಖೆಯ ಇತ್ತೀಚಿನ ಸಂದೇಶ ({when}): {text}",
           "assigned": "ನಿರ್ವಹಿಸುವವರು: {who}.", "not_assigned": "ಇನ್ನೂ ಯಾವ ಅಧಿಕಾರಿಯೂ ಕೈಗೆತ್ತಿಕೊಂಡಿಲ್ಲ.",
           "reminder": "ಸ್ಟೆನೋ ನೆನಪಿನ ದಿನಾಂಕ {date} ({left}). ಇದು ನೆನಪಿನ ದಿನಾಂಕ, ಕಾನೂನಿನ ಗಡುವು ಅಲ್ಲ.",
           "deadline": "ಉತ್ತರದ ಗಡುವು {date} ({left}).", "left": "ಇನ್ನೂ {n} ದಿನ", "over": "{n} ದಿನ ತಡ", "today": "ಇಂದೇ ಗಡುವು",
           "next_resolved": "ಮುಂದಿನ ಹಂತ: ಉತ್ತರ ಕೇಳಿ, ಸರಿಯಾಗಿದ್ದರೆ ಸ್ವೀಕರಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.",
           "next_info": "ಮುಂದಿನ ಹಂತ: ಅಧಿಕಾರಿ ಕೇಳಿದ ಮಾಹಿತಿಯನ್ನು ಇಲ್ಲಿ ಉತ್ತರಿಸಿ.",
           "next_wait": "ಮುಂದಿನ ಹಂತ: {date} ವರೆಗೆ ಇಲಾಖೆಗಾಗಿ ಕಾಯಿರಿ. ಅಷ್ಟರೊಳಗೆ ಪರಿಹಾರವಾಗದಿದ್ದರೆ {forum} ಅನ್ನು ಸಂಪರ್ಕಿಸಬಹುದು.",
           "next_now": "ನೆನಪಿನ ದಿನಾಂಕ ಮೀರಿದೆ. ಈಗ {forum} ಅನ್ನು ಸಂಪರ್ಕಿಸಬಹುದು. ತಯಾರಿಸಲು ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",
           "next_after": "ತೃಪ್ತಿ ಇಲ್ಲದಿದ್ದರೆ ಮುಂದಿನ ವೇದಿಕೆ {forum}.",
           "next_closed": "ಈ ದೂರು ಮುಕ್ತಾಯವಾಗಿದೆ. ಸಮಸ್ಯೆ ಮತ್ತೆ ಬಂದರೆ ಹೊಸ ದೂರು ಆರಂಭಿಸಿ.",
           "letter": "ನಿಮ್ಮ ದೂರು ಪತ್ರ ಉಳಿಸಲಾಗಿದೆ. ಓದಲು, ಡೌನ್‌ಲೋಡ್ ಮಾಡಲು ಅಥವಾ PDF ಹಂಚಲು ಪತ್ರ ನೋಡಿ ಒತ್ತಿ.",
           "docket": "ನಿಮ್ಮ ಡಾಕೆಟ್ ಸಂಖ್ಯೆ {docket}.", "no_docket": "ಈ ದೂರಿಗೆ ಇನ್ನೂ ಡಾಕೆಟ್ ಸಂಖ್ಯೆ ಇಲ್ಲ.",
           "which": "ನಿಮ್ಮ {n} ದೂರುಗಳಿವೆ. ಯಾವುದರ ಬಗ್ಗೆ ಕೇಳುತ್ತಿದ್ದೀರಿ?", "none": "ನೀವು ಇನ್ನೂ ಯಾವುದೇ ದೂರು ಸಲ್ಲಿಸಿಲ್ಲ.",
           "other": "ಇದು ಬೇರೆ ದೂರಿನ ಬಗ್ಗೆ. ಮುಂದುವರಿಸಲು ಅದನ್ನು ತೆರೆಯಿರಿ."},
    "hi": {"head": "{label}, डॉकेट {docket}: {status}।", "latest": "विभाग का नया संदेश ({when}): {text}",
           "assigned": "देख रहे हैं: {who}।", "not_assigned": "अभी किसी अधिकारी ने इसे नहीं लिया है।",
           "reminder": "स्टेनो की याद दिलाने की तारीख {date} ({left})। यह याद दिलाने की तारीख है, कानूनी समय-सीमा नहीं।",
           "deadline": "जवाब की अंतिम तारीख {date} ({left})।", "left": "{n} दिन बाकी", "over": "{n} दिन देर", "today": "आज अंतिम दिन",
           "next_resolved": "अगला कदम: जवाब सुनें, ठीक हो गया हो तो स्वीकार, नहीं तो विवाद दबाएँ।",
           "next_info": "अगला कदम: अधिकारी ने जो जानकारी माँगी है, यहाँ जवाब दें।",
           "next_wait": "अगला कदम: {date} तक विभाग का इंतज़ार करें। तब तक हल न हो तो आप {forum} से संपर्क कर सकते हैं।",
           "next_now": "याद दिलाने की तारीख निकल गई है। अब आप {forum} से संपर्क कर सकते हैं। मैं तैयारी में मदद करूँगा।",
           "next_after": "संतुष्ट न हों तो अगला मंच {forum} है।",
           "next_closed": "यह शिकायत बंद है। समस्या फिर हो तो नई शिकायत शुरू करें।",
           "letter": "आपका शिकायत पत्र सहेजा हुआ है। पढ़ने, डाउनलोड करने या PDF साझा करने के लिए पत्र देखें दबाएँ।",
           "docket": "आपका डॉकेट नंबर {docket} है।", "no_docket": "इस शिकायत का अभी डॉकेट नंबर नहीं है।",
           "which": "आपकी {n} शिकायतें हैं। आप किसके बारे में पूछ रहे हैं?", "none": "आपने अभी कोई शिकायत दर्ज नहीं की है।",
           "other": "यह दूसरी शिकायत के बारे में है। आगे बढ़ने के लिए उसे खोलें।"},
}


def _filed_at(case_id: str) -> Optional[datetime]:
    at = next((h["at"] for h in L.history(case_id) if h["to"] == "submitted"), None)
    return datetime.fromisoformat(at) if at else None


def _days_text(lang: str, due: datetime, now: datetime) -> str:
    n = (due.date() - now.date()).days
    s = S[lang]
    return s["today"] if n == 0 else s["left"].format(n=n) if n > 0 else s["over"].format(n=-n)


def answer(c: dict, intents: list[str], lang: str, now: Optional[datetime] = None) -> str:
    """One reply covering every intent asked, about case `c`."""
    from ..store import get_store
    s, now = S.get(lang, S["en"]), now or datetime.now(timezone.utc)
    card = load_card(c.get("card_id") or "elec_billing_bescom_ka")
    label = (card.get("label") or {}).get(lang) or (card.get("label") or {}).get("en", "")
    out = [s["head"].format(label=label, docket=c.get("docket_number") or "—", status=ST[lang].get(c["status"], c["status"]))]
    route = card.get("escalation_route", [])
    filed = _filed_at(c["id"])
    due = filed + timedelta(days=route[0]["days"]) if filed and route and route[0].get("days") else None
    nxt = route[1]["forum"] if len(route) > 1 else ""
    open_ = c["status"] in L.OPEN + L.ACTIVE
    if "status" in intents or "officer" in intents:
        who = (c.get("officer_action") or {}).get("assigned_to")
        if c["status"] in L.OPEN + L.ACTIVE + L.WAITING_CITIZEN:
            out.append(s["assigned"].format(who=who) if who else s["not_assigned"])
        msgs = [m for m in get_store().list_messages(c["id"]) if m["sender"] == "assistant" and m["message_type"] == "status_update"
                and m["created_at"] > (filed.isoformat() if filed else "")]
        if "status" in intents and msgs and c["status"] not in ("submitted",):
            out.append(s["latest"].format(when=msgs[-1]["created_at"][:10], text=msgs[-1]["content"]))
    if ("deadline" in intents or "status" in intents) and due and open_:
        key = "reminder" if route[0].get("note") else "deadline"
        out.append(s[key].format(date=due.strftime("%d-%m-%Y"), left=_days_text(lang, due, now)))
    if "next" in intents or "deadline" in intents:
        if c["status"] == "resolved":
            out.append(s["next_resolved"])
        elif c["status"] == "awaiting_info":
            out.append(s["next_info"])
        elif open_ and due and nxt:
            out.append(s["next_now" if now >= due else "next_wait"].format(date=due.strftime("%d-%m-%Y"), forum=nxt))
        elif c["status"] in ("rejected", "reopened", "escalated") and nxt:
            out.append(s["next_after"].format(forum=nxt))
        elif c["status"] == "closed":
            out.append(s["next_closed"])
    if "docket" in intents:
        out.append(s["docket"].format(docket=c["docket_number"]) if c.get("docket_number") else s["no_docket"])
    if "letter" in intents:
        out.append(s["letter"])
    return " ".join(dict.fromkeys(out))  # no line twice


def filed_cases(user_id: Optional[str]) -> list[dict]:
    from ..store import get_store
    if not user_id:
        return []
    return [c for c in get_store().list_cases(500, user_id=user_id) if c["status"] not in L.DRAFTING]


def case_choice(c: dict, lang: str) -> dict:
    card = load_card(c.get("card_id") or "elec_billing_bescom_ka")
    label = (card.get("label") or {}).get(lang) or (card.get("label") or {}).get("en", "")
    return {"kind": "case", "value": c["id"], "label": f"{label} · {c.get('docket_number') or '—'}"}
