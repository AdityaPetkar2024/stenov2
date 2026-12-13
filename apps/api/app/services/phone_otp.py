"""One-time codes for citizen sign-in.

supabase: Supabase Auth sends the SMS (through the SMS provider set in the Supabase dashboard) and checks the code.
          Steno never sees or stores the code. Endpoints: POST /auth/v1/otp and POST /auth/v1/verify (type "sms").
dev:      a 6-digit code is printed in the API log. For trying the flow on your own machine only.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time

import httpx

from .. import config

CODE_TTL_S = 300
RESEND_AFTER_S = 30
MAX_SENDS = 5            # per number, per window
SEND_WINDOW_S = 3600
MAX_TRIES = 5            # wrong codes per sent code

_sent: dict[str, list[float]] = {}           # phone -> send times
_dev: dict[str, tuple[str, float, int]] = {}  # phone -> (sha256(code), expiry, tries)


class OtpError(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status, self.msg = status, msg


def mode() -> str:
    return config.PHONE_OTP if config.PHONE_OTP in ("supabase", "dev", "demo") else ""


def _e164(phone10: str) -> str:
    return f"+91{phone10}"


def _key() -> str:
    return config.SUPABASE_ANON_KEY or config.SUPABASE_SERVICE_KEY


def _supabase(path: str, body: dict) -> httpx.Response:
    if not config.SUPABASE_URL or not _key():
        raise OtpError(503, "phone sign-in is not set up: add SUPABASE_URL and SUPABASE_ANON_KEY to .env")
    try:
        return httpx.post(f"{config.SUPABASE_URL.rstrip('/')}/auth/v1/{path}", json=body, timeout=20,
                          headers={"apikey": _key(), "Authorization": f"Bearer {_key()}"})
    except httpx.HTTPError as e:
        raise OtpError(503, f"could not reach Supabase: {type(e).__name__}") from e


def _detail(r: httpx.Response) -> str:
    try:
        j = r.json()
        return str(j.get("msg") or j.get("error_description") or j.get("message") or j.get("error") or r.text)[:200]
    except ValueError:
        return r.text[:200]


def send(phone10: str) -> dict:
    now = time.time()
    if mode() == "demo":  # fixed code shown on the login screen; no SMS, no rate limit (shared demo numbers)
        return {"sent": True, "resend_after_s": 5, "expires_in_s": CODE_TTL_S}
    recent = [t for t in _sent.get(phone10, []) if now - t < SEND_WINDOW_S]
    if recent and now - recent[-1] < RESEND_AFTER_S:
        raise OtpError(429, f"wait {int(RESEND_AFTER_S - (now - recent[-1])) + 1} seconds before asking for a new code")
    if len(recent) >= MAX_SENDS:
        raise OtpError(429, "too many codes asked for this number; try again in an hour")
    m = mode()
    if m == "supabase":
        r = _supabase("otp", {"phone": _e164(phone10), "create_user": True, "channel": "sms"})
        if r.status_code == 429:
            raise OtpError(429, "Supabase is limiting SMS for now; try again in a minute")
        if r.status_code >= 400:
            raise OtpError(502, f"could not send the SMS: {_detail(r)}")
    elif m == "dev":
        code = f"{secrets.randbelow(1_000_000):06d}"
        _dev[phone10] = (hashlib.sha256(code.encode()).hexdigest(), now + CODE_TTL_S, 0)
        print(f"[steno] DEV sign-in code for ******{phone10[-4:]}: {code}  (STENO_PHONE_OTP=dev; never use in production)")
    else:
        raise OtpError(404, "phone OTP is off")
    _sent[phone10] = recent + [now]
    return {"sent": True, "resend_after_s": RESEND_AFTER_S, "expires_in_s": CODE_TTL_S}


def verify(phone10: str, code: str) -> dict:
    """Returns {"provider_user_id": ...} when the code is right; raises OtpError(401) when it is not."""
    code = "".join(ch for ch in code if ch.isdigit())
    if not 4 <= len(code) <= 10:
        raise OtpError(422, "enter the code from the SMS")
    m = mode()
    if m == "demo":
        if not hmac.compare_digest(code, config.DEMO_OTP_CODE):
            raise OtpError(401, "wrong or expired code")
        return {"provider_user_id": f"demo:{phone10}"}
    if m == "supabase":
        r = _supabase("verify", {"type": "sms", "phone": _e164(phone10), "token": code})
        if r.status_code in (400, 401, 403, 422):
            raise OtpError(401, "wrong or expired code")
        if r.status_code >= 400:
            raise OtpError(502, f"could not check the code: {_detail(r)}")
        user = (r.json() or {}).get("user") or {}
        if not user.get("id"):
            raise OtpError(401, "wrong or expired code")
        return {"provider_user_id": user["id"]}
    if m == "dev":
        rec = _dev.get(phone10)
        if not rec or time.time() > rec[1]:
            raise OtpError(401, "wrong or expired code")
        digest, exp, tries = rec
        if tries >= MAX_TRIES:
            _dev.pop(phone10, None)
            raise OtpError(401, "too many wrong codes; ask for a new one")
        if not hmac.compare_digest(digest, hashlib.sha256(code.encode()).hexdigest()):
            _dev[phone10] = (digest, exp, tries + 1)
            raise OtpError(401, "wrong or expired code")
        _dev.pop(phone10, None)
        return {"provider_user_id": f"dev:{phone10}"}
    raise OtpError(404, "phone OTP is off")


def reset() -> None:
    _sent.clear()
    _dev.clear()
