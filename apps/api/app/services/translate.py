"""Translate an officer's note into the citizen's language for Voice-Back. Fails closed on number mismatch."""
from __future__ import annotations

from .. import config
from ..engine.common import numbers_in
from .llm_client import get_llm

LANG = {"kn": "kn-IN", "hi": "hi-IN", "en": "en-IN"}


def translate(text: str, target: str) -> dict:
    if target == "en" or not text:
        return {"text": text, "engine": "none"}
    out, engine = None, None
    if config.SARVAM_API_KEY:
        try:
            from sarvamai import SarvamAI
            r = SarvamAI(api_subscription_key=config.SARVAM_API_KEY).text.translate(
                input=text, source_language_code="en-IN", target_language_code=LANG[target])
            out, engine = r.translated_text, "sarvam_translate"
        except Exception:
            out = None
    if out is None and get_llm().available:
        try:
            r = get_llm().json("Translate the officer's note into plain spoken " +
                               {"kn": "Kannada", "hi": "Hindi"}[target] +
                               ". Keep every number exactly, in ASCII digits. Add nothing.",
                               {"note": text}, schema={"type": "object", "properties": {"text": {"type": "string"}},
                                                       "required": ["text"], "additionalProperties": False},
                               max_tokens=600)
            out, engine = r["text"], "claude"
        except Exception:
            out = None
    if out is None:
        return {"text": text, "engine": "untranslated"}
    if numbers_in(out) != numbers_in(text):
        return {"text": text, "engine": f"{engine}_rejected_number_mismatch"}
    return {"text": out, "engine": engine}
