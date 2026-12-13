"""Two roles, checked on the server: citizen (signs in with a mobile number) and officer (signs in with the
officer PIN from .env). Tokens are HMAC-signed; there is no password database."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Optional

from fastapi import Depends, Header, HTTPException

from . import config


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def issue(role: str, sub: str, name: str = "", dept: Optional[str] = None) -> str:
    payload = {"role": role, "sub": sub, "name": name, "exp": int(time.time()) + config.TOKEN_DAYS * 86400}
    if role == "officer":
        payload["dept"] = dept or "all"
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64(hmac.new(config.secret_key(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str) -> Optional[dict]:
    try:
        body, sig = token.split(".", 1)
        good = _b64(hmac.new(config.secret_key(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(_unb64(body))
        if data.get("exp", 0) < time.time():
            return None
        return data
    except Exception:
        return None


def current_user(authorization: Optional[str] = Header(default=None)) -> Optional[dict]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    return verify(authorization.split(" ", 1)[1].strip())


def require_citizen(user: Optional[dict] = Depends(current_user)) -> dict:
    if not user or user.get("role") != "citizen":
        raise HTTPException(401, "citizen login required")
    return user


def require_officer(user: Optional[dict] = Depends(current_user)) -> dict:
    if not user or user.get("role") != "officer":
        raise HTTPException(401, "officer login required")
    return user


def officer_dept(user: Optional[dict]) -> str:
    """The department an officer token is signed for. Older tokens (before departments) count as central."""
    return (user or {}).get("dept") or "all"


def dept_of(case: dict) -> str:
    """A case's department follows its complaint type (card); the stored column is only a fallback."""
    card = str(case.get("card_id") or "")
    if card.startswith("ration"):
        return "ration"
    if card.startswith(("ekhata", "khata")):
        return "khata"
    if card.startswith("elec"):
        return "electricity"
    return case.get("department") or "electricity"


def check_department(case: dict, user: Optional[dict]) -> None:
    """403 unless the officer's signed department handles this case (the token decides, never the request)."""
    d = officer_dept(user)
    if d == "all":
        return
    case_dept = dept_of(case)
    if case_dept != d:
        raise HTTPException(403, "this complaint belongs to another department")


def check_owner(case: dict, user: Optional[dict]) -> None:
    """A case that belongs to a citizen can be changed only by that citizen (or an officer)."""
    owner = case.get("user_id")
    if not owner:
        return
    if user and user.get("sub") == owner:
        return
    if user and user.get("role") == "officer":
        check_department(case, user)
        return
    raise HTTPException(403, "this complaint belongs to another login")


def check_citizen_write(case: dict, user: Optional[dict]) -> None:
    """Speaking, approving, filing and accepting / disputing are the citizen's own acts. Officers read a case and act
    only through the officer desk (/admin), so an officer token can never file or accept on a citizen's behalf."""
    if case.get("user_id") and user and user.get("role") == "officer":
        raise HTTPException(403, "officers act on complaints from the officer desk")
    check_owner(case, user)


# officer PIN guessing: at most 5 wrong PINs per officer id and client in 10 minutes
_fails: dict[str, list[float]] = {}
LOCK_WINDOW, LOCK_MAX = 600.0, 5


def pin_throttle(key: str) -> None:
    import time
    now = time.time()
    recent = [t for t in _fails.get(key, []) if now - t < LOCK_WINDOW]
    _fails[key] = recent
    if len(recent) >= LOCK_MAX:
        raise HTTPException(429, "too many attempts; try again in 10 minutes")


def pin_failed(key: str) -> None:
    import time
    _fails.setdefault(key, []).append(time.time())


def pin_ok(key: str) -> None:
    _fails.pop(key, None)
