"""Stored documents: list, read, download as PDF, and record an honest share status."""
from __future__ import annotations

import re
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from .. import auth
from ..engine import documents as D
from ..store import get_store

router = APIRouter(tags=["documents"])


def _doc(doc_id: str, user: Optional[dict]) -> dict:
    d = get_store().get_document(doc_id)
    if not d:
        raise HTTPException(404, "document not found")
    c = get_store().get_case(d["case_id"])
    if c.get("user_id") and not user:
        raise HTTPException(401, "login required")
    auth.check_owner(c, user)
    return d


@router.get("/me/documents")
def my_documents(user: dict = Depends(auth.require_citizen)):
    s = get_store()
    for c in s.list_cases(500, user_id=user["sub"]):
        D.ensure(c["id"])
    return [D.public(d) for d in s.list_documents(user_id=user["sub"])]


@router.get("/cases/{case_id}/documents")
def case_documents(case_id: str, user: Optional[dict] = Depends(auth.current_user)):
    c = get_store().get_case(case_id)
    if not c:
        raise HTTPException(404, "case not found")
    auth.check_owner(c, user)
    D.ensure(case_id)
    return [D.public(d) for d in get_store().list_documents(case_id=case_id)]


@router.get("/documents/{doc_id}")
def read_document(doc_id: str, user: Optional[dict] = Depends(auth.current_user)):
    return D.public(_doc(doc_id, user), with_content=True)


def _filename(d: dict) -> str:
    docket = re.sub(r"[^A-Za-z0-9-]", "", (d.get("content") or {}).get("docket_number") or d["case_id"][:8])
    return f"Steno-{docket}-{d['doc_type'].replace('_', '-')}-{d['language']}-v{d['version']}.pdf"


@router.get("/documents/{doc_id}/pdf")
def document_pdf(doc_id: str, user: Optional[dict] = Depends(auth.current_user)):
    from ..services import pdf
    d = _doc(doc_id, user)
    body = pdf.letter_pdf(d["content"]) if d["doc_type"] == "complaint_letter" else pdf.notice_pdf(d["content"])
    return Response(body, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{_filename(d)}"'})


class Shared(BaseModel):
    method: Literal["share_sheet", "download", "whatsapp_link"]
    outcome: Literal["handed_over", "cancelled", "unsupported", "downloaded"]


@router.post("/documents/{doc_id}/shared")
def document_shared(doc_id: str, body: Shared, user: Optional[dict] = Depends(auth.current_user)):
    """What actually happened, as far as the browser can tell. Steno never claims a WhatsApp delivery: the phone's
    share menu only reports that the file was handed to the app the citizen picked."""
    d = _doc(doc_id, user)
    get_store().add_event(d["case_id"], "document_shared", (user or {}).get("role", "citizen"),
                          {"document_id": doc_id, "doc_type": d["doc_type"], "language": d["language"], **body.model_dump()})
    return {"ok": True, "status": body.outcome}
