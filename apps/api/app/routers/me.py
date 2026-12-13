"""The citizen's own space: grievances with their history, notifications and the verified office directory.
Every list is filtered by the signed-in citizen's id from the token; nothing here trusts a user id from the request."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends

from .. import auth
from ..engine import lifecycle as L, offices
from ..engine.interview_state import load_card
from ..store import get_store

router = APIRouter(tags=["citizen"])


def _mine(user: dict) -> list[dict]:
    return [c for c in get_store().list_cases(500, user_id=user["sub"]) if c.get("department")]


def _latest_officer_message(case_id: str) -> Optional[dict]:
    msgs = [m for m in get_store().list_messages(case_id) if m["sender"] == "assistant" and m["message_type"] == "status_update"]
    return {"text": msgs[-1]["content"], "at": msgs[-1]["created_at"]} if msgs else None


@router.get("/me/grievances")
def grievances(user: dict = Depends(auth.require_citizen)):
    out = []
    for c in _mine(user):
        card = load_card(c.get("card_id") or "elec_billing_bescom_ka")
        hist = L.history(c["id"])
        filed = next((h["at"] for h in hist if h["to"] == "submitted"), None)
        out.append({
            "id": c["id"], "title": c.get("title"), "docket_number": c.get("docket_number"),
            "department": auth.dept_of(c), "card_id": c.get("card_id"), "card_label": card.get("label", {}),
            "status": c["status"], "next_actor": c.get("next_actor"), "created_at": c["created_at"],
            "updated_at": c["updated_at"], "filed_at": filed,
            "assigned_to": (c.get("officer_action") or {}).get("assigned_to"),
            "latest_update": _latest_officer_message(c["id"]), "history": hist,
            "escalation_route": card.get("escalation_route", []),
        })
    return out


@router.get("/me/notifications")
def notifications(user: dict = Depends(auth.require_citizen)):
    """Every update the department sent, across the citizen's complaints, newest first."""
    out = []
    for c in _mine(user):
        for m in get_store().list_messages(c["id"]):
            if m["sender"] == "assistant" and m["message_type"] == "status_update":
                out.append({"case_id": c["id"], "title": c.get("title"), "docket_number": c.get("docket_number"),
                            "text": m["content"], "at": m["created_at"], "status": c["status"]})
    out.sort(key=lambda n: n["at"], reverse=True)
    return out[:100]


@router.get("/directory")
def directory():
    """Verified offices from the corpus (official lists only; officers' personal names and numbers are not stored)."""
    bescom = [{"unit": u["unit"], "subdivision": u["sub"], "division": u["div"], "circle": u["circle"],
               "areas": u["areas_list"], "station": u.get("station"), "source_url": u.get("source_url")}
              for u in offices._bescom_units()]
    food = [{"title": o["title"], "address": o["address"], "phone": o["phone"], "source_url": o["source_url"]}
            for o in offices._food_offices()]
    khata = [{"aro": a["aro"].title(), "zone": a["zone"],
              "wards": [f"Ward {wn} ({nm})" for wn, nm in a["ward_items"]], "source_url": a["source_url"]}
             for a in offices._khata_aros()]
    return {"helplines": [{"department": "electricity", "name": "BESCOM helpline", "phone": "1912"},
                          {"department": "ration", "name": "Food & Civil Supplies helpline", "phone": "1967"},
                          {"department": "khata", "name": "GBA / BBMP e-Khata helpline", "phone": "9480683695"}],
            "bescom": bescom, "food": food, "khata": khata}
