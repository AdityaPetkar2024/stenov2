"""Sarvam Bulbul text-to-speech with an on-disk cache.

Uses bulbul:v4-flash with a clear "customer service" persona per language
(the persona IDs below come from Sarvam's v4 Flash voice catalog). Earlier
versions sent these v4 persona IDs to bulbul:v3, which rejected them, so every
reply silently fell back to the default v3 voice. If v4 is refused for any
reason we fall back to a named v3 speaker, then to the model default.

Each voice can be overridden from .env: STENO_TTS_VOICE_EN / _HI / _KN.
"""
from __future__ import annotations

import base64
import hashlib
import threading
from concurrent.futures import Future, ThreadPoolExecutor
import os

from .. import config

MODEL = os.getenv("STENO_TTS_MODEL", "bulbul:v4-flash")
LANG = {"kn": "kn-IN", "hi": "hi-IN", "en": "en-IN"}
VOICE = {
    "en": os.getenv("STENO_TTS_VOICE_EN", "simran_en_customer"),
    "hi": os.getenv("STENO_TTS_VOICE_HI", "ritu_hi_customer_utility"),
    "kn": os.getenv("STENO_TTS_VOICE_KN", "chaitra_kn_conversation"),
}
V3_VOICE = {"en": "simran", "hi": "ritu", "kn": "kavitha"}
# Slightly slower than default for kn/hi so older citizens can follow; low
# temperature keeps delivery steady and clear rather than "expressive".
TUNE = {
    "en": {"pace": 1.0, "pitch": 0.0, "loudness": 1.1, "temperature": 0.35},
    "hi": {"pace": 0.95, "pitch": 0.0, "loudness": 1.1, "temperature": 0.35},
    "kn": {"pace": 0.92, "pitch": 0.0, "loudness": 1.1, "temperature": 0.35},
}
MAX_CHARS = 2400


def voice_for(language: str) -> dict:
    return {"model": MODEL, "speaker": VOICE.get(language, VOICE["en"]), **TUNE.get(language, TUNE["en"])}


_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="tts")
_pending: dict[str, Future] = {}
_lock = threading.Lock()


def _key(text: str, language: str) -> str:
    return hashlib.sha1(f"{voice_for(language)}|{language}|{text}".encode()).hexdigest()[:24]


def synthesize(text: str, language: str) -> str | None:
    """Returns the clip's URL at once and makes the clip in the background (the reply is not held up by TTS).
    GET /audio/<key>.mp3 waits for the clip if it is still being made. None when Sarvam is not configured."""
    if not config.SARVAM_API_KEY or not text or not text.strip():
        return None
    from .speech_text import speakable
    text = speakable(text.strip(), language)[:MAX_CHARS]
    key = _key(text, language)
    path = config.AUDIO_DIR / f"{key}.mp3"
    if not (path.exists() and path.stat().st_size > 0):
        with _lock:
            if key not in _pending:
                _pending[key] = _pool.submit(_make_safe, text, language, key)
    return f"/audio/{key}.mp3"


def wait_for(name: str, timeout: float = 30) -> bool:
    """True once /audio/<name> exists (waiting for a clip still being made)."""
    key = name.removesuffix(".mp3")
    path = config.AUDIO_DIR / f"{key}.mp3"
    if path.exists() and path.stat().st_size > 0:
        return True
    fut = _pending.get(key)
    if fut is None:
        return False
    try:
        fut.result(timeout=timeout)
    except Exception:  # noqa: BLE001
        return False
    return path.exists() and path.stat().st_size > 0


def _make_safe(text: str, language: str, key: str) -> str | None:
    try:
        return synthesize_now(text, language)
    except Exception:  # noqa: BLE001 - the browser falls back to the device voice
        return None
    finally:
        with _lock:
            _pending.pop(key, None)


def synthesize_now(text: str, language: str) -> str | None:
    """Blocking synthesis (cached on disk)."""
    if not config.SARVAM_API_KEY or not text or not text.strip():
        return None
    text = text.strip()[:MAX_CHARS]
    v = voice_for(language)
    key = _key(text, language)
    path = config.AUDIO_DIR / f"{key}.mp3"
    if path.exists() and path.stat().st_size > 0:
        return f"/audio/{path.name}"
    from sarvamai import SarvamAI
    client = SarvamAI(api_subscription_key=config.SARVAM_API_KEY)
    common = {"text": text, "language_code": LANG.get(language, "en-IN"),
              "output_audio_codec": "mp3", "speech_sample_rate": 24000}
    tune = {k: v[k] for k in ("pace", "pitch", "loudness", "temperature")}
    attempts = [
        {"model": v["model"], "speaker": v["speaker"], **tune},
        {"model": "bulbul:v3", "speaker": V3_VOICE.get(language, "simran"), **tune},
        {"model": "bulbul:v3"},
    ]
    res = None
    for extra in attempts:
        try:
            res = client.text_to_speech.convert(**common, **extra)
            break
        except Exception:  # noqa: BLE001 - try the next voice
            continue
    if res is None:
        return None
    tmp = path.with_suffix(".part")
    tmp.write_bytes(base64.b64decode("".join(res.audios)))
    tmp.replace(path)  # never serve a half-written clip
    return f"/audio/{path.name}"
