"""The complaint lifecycle, enforced on the server. Every change is recorded as a 'status_changed' event, so the
case's event log is its status history (who, when, from, to, why)."""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException

from ..store import get_store

# citizen side (before filing)
DRAFTING = ("draft", "awaiting_consent", "ready_to_submit")
# officer side
OPEN = ("submitted", "reopened", "escalated")           # new work for the department
ACTIVE = ("under_review", "in_progress")               # being worked on
WAITING_CITIZEN = ("awaiting_info", "resolved")        # the citizen's move
FINAL = ("closed", "rejected")
WORKABLE = OPEN + ACTIVE + ("awaiting_info",)          # an officer may still act (resolve / reject / ask)

ALLOWED = {
    "submitted": {"under_review", "in_progress", "awaiting_info", "resolved", "rejected", "escalated"},
    "reopened": {"under_review", "in_progress", "awaiting_info", "resolved", "rejected", "escalated"},
    "escalated": {"under_review", "in_progress", "awaiting_info", "resolved", "rejected"},
    "under_review": {"in_progress", "awaiting_info", "resolved", "rejected", "escalated"},
    "in_progress": {"awaiting_info", "resolved", "rejected", "escalated"},
    "awaiting_info": {"in_progress", "resolved", "rejected", "escalated"},
    "resolved": {"closed", "reopened"},
    "rejected": {"reopened"},
    "closed": set(),
}

# officer desk sections (scope -> statuses)
SECTIONS = {
    "new": ("submitted", "reopened", "escalated"),
    "under_review": ("under_review",),
    "in_progress": ("in_progress",),
    "awaiting_info": ("awaiting_info",),
    "resolved": ("resolved",),
    "closed": ("closed", "rejected"),
    "drafting": DRAFTING,
    "pending": OPEN + ACTIVE + ("awaiting_info",),
    # the simplified desk: three buckets an officer actually works from
    "todo": OPEN + ACTIVE,                      # the department has to act
    "waiting": ("awaiting_info", "resolved"),   # the citizen has to answer or accept
    "done": ("closed", "rejected"),
}


def transition(case_id: str, to: str, actor: str, actor_name: str = "", note: str = "",
               patch: Optional[dict] = None, event: Optional[str] = None, extra: Optional[dict] = None) -> dict:
    """Move a case to `to` if the lifecycle allows it; otherwise 409. Returns the updated case."""
    s = get_store()
    c = s.get_case(case_id)
    if not c:
        raise HTTPException(404, "case not found")
    frm = c["status"]
    if to != frm and to not in ALLOWED.get(frm, set()):
        raise HTTPException(409, f"cannot move a complaint from '{frm}' to '{to}'")
    next_actor = "citizen" if to in WAITING_CITIZEN or to in DRAFTING else ("none" if to in FINAL else "officer")
    c = s.update_case(case_id, {"status": to, "next_actor": next_actor, **(patch or {})})
    s.add_event(case_id, "status_changed", actor, {"from": frm, "to": to, "by": actor_name, "note": note[:500]})
    if event:
        s.add_event(case_id, event, actor, extra or {})
    return c


def history(case_id: str) -> list[dict]:
    return [{"at": e["created_at"], "from": e["payload"].get("from"), "to": e["payload"].get("to"),
             "by": e["payload"].get("by") or e["event_source"], "note": e["payload"].get("note", "")}
            for e in get_store().list_events(case_id) if e["event_type"] == "status_changed"]
