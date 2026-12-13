from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from ..rag import pipeline
from ..store import get_store
from .cases import _tts

router = APIRouter(prefix="/rights", tags=["rights"])


class AskBody(BaseModel):
    question: str
    language: Literal["kn", "hi", "en"] = "en"
    case_id: Optional[str] = None
    speak: bool = True


@router.post("/ask")
def ask(body: AskBody):
    res = pipeline.ask(body.question, body.language)
    if body.speak:
        res["audio_url"] = _tts(res["answer_text"], res.get("language", body.language))
    if body.case_id:
        get_store().add_trace(body.case_id, "rights.ask", {"question": body.question}, res["trace"],
                              res["trace"].get("total_ms", 0))
    return res
