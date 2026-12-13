"""Sarvam Saaras speech-to-text. Without a key, the web app uses on-device browser speech recognition instead."""
from __future__ import annotations

import logging
import os

from .. import config

log = logging.getLogger("steno.stt")
MODEL = os.getenv("STENO_STT_MODEL", "saaras:v4")

LANG = {"kn": "kn-IN", "hi": "hi-IN", "en": "en-IN"}
CODEC = {"webm": "webm", "ogg": "ogg", "oga": "ogg", "opus": "opus", "mp4": "mp4", "m4a": "x-m4a", "mp3": "mp3",
         "wav": "wav", "aac": "aac", "flac": "flac"}
MIME = {"webm": "audio/webm", "ogg": "audio/ogg", "opus": "audio/ogg", "mp4": "audio/mp4", "x-m4a": "audio/mp4",
        "mp3": "audio/mpeg", "wav": "audio/wav", "aac": "audio/aac", "flac": "audio/flac"}


def _codec(filename: str, content_type: str | None) -> str:
    ct = (content_type or "").split(";")[0].strip().lower()
    for k, v in (("webm", "webm"), ("ogg", "ogg"), ("mp4", "mp4"), ("m4a", "x-m4a"), ("mpeg", "mp3"), ("wav", "wav"), ("aac", "aac")):
        if k in ct:
            return v
    return CODEC.get((filename or "").rsplit(".", 1)[-1].lower(), "webm")


def transcribe(audio: bytes, filename: str, language: str | None = None, content_type: str | None = None) -> dict:
    """Try the recommended settings first, then simpler ones, so one rejected option never loses the citizen's words.
    Every failure is logged with Sarvam's own error text (visible in the API terminal)."""
    if not config.SARVAM_API_KEY:
        raise RuntimeError("SARVAM_API_KEY not set")
    if len(audio) < 1500:
        raise RuntimeError(f"recording too short ({len(audio)} bytes)")
    from sarvamai import SarvamAI
    client = SarvamAI(api_subscription_key=config.SARVAM_API_KEY)
    codec = _codec(filename, content_type)
    name = f"clip.{ 'm4a' if codec == 'x-m4a' else codec }"
    base = {"file": (name, audio, MIME.get(codec, "audio/webm"))}
    if language in LANG:
        base["language_code"] = LANG[language]
    attempts = [
        {"model": MODEL, "mode": "codemix", "input_audio_codec": codec},
        {"model": MODEL, "mode": "transcribe"},
        {"model": "saaras:v3", "mode": "transcribe"},
        {},  # the API's own defaults
    ]
    errors = []
    for extra in attempts:
        try:
            res = client.speech_to_text.transcribe(**base, **extra)
            if errors:
                log.warning("Sarvam STT worked after %d retries with %s", len(errors), extra)
            return {"transcript": res.transcript, "language_code": getattr(res, "language_code", None)}
        except Exception as e:  # noqa: BLE001
            msg = str(getattr(e, "body", None) or e)[:300]
            errors.append(f"{extra.get('model', 'default')}/{extra.get('mode', '-')}: {msg}")
            log.warning("Sarvam STT failed (%s, %d bytes, %s): %s", codec, len(audio), extra, msg)
            status = getattr(e, "status_code", None)
            if status in (401, 403, 429):  # bad key or quota: retrying with other options will not help
                break
    raise RuntimeError(" | ".join(errors))
