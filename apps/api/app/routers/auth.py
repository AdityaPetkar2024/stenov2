"""Citizen and officer login."""
from __future__ import annotations

import hmac
import re
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Request
from pydantic import BaseModel

from .. import auth, config
from ..engine.common import normalize_digits
from ..services import phone_otp

router = APIRouter(prefix="/auth", tags=["auth"])


class CitizenLogin(BaseModel):
    phone: str
    name: Optional[str] = None


class OtpSend(BaseModel):
    phone: str


class OtpVerify(BaseModel):
    phone: str
    code: str
    name: Optional[str] = None


class OfficerLogin(BaseModel):
    officer_id: str
    pin: str
    department: str = "all"  # electricity | ration | all (all = the central PIN only)


def clean_phone(raw: str) -> Optional[str]:
    d = re.sub(r"\D", "", normalize_digits(raw or ""))
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d if re.fullmatch(r"[6-9]\d{9}", d) else None


def _citizen_token(phone: str, name: Optional[str], **extra) -> dict:
    name = (name or "").strip()[:60]
    return {"token": auth.issue("citizen", f"phone:{phone}", name), "role": "citizen", "name": name,
            "phone_masked": f"******{phone[-4:]}", **extra}


@router.post("/citizen")
def citizen_login(body: CitizenLogin):
    """Phone-only sign-in, for demos. Switched off when STENO_PHONE_OTP is set: then only /auth/otp/verify signs in."""
    if phone_otp.mode():
        raise HTTPException(403, "sign in with the code sent to your phone")
    phone = clean_phone(body.phone)
    if not phone:
        raise HTTPException(422, "enter a 10-digit mobile number")
    name = (body.name or "").strip()[:60]
    return {"token": auth.issue("citizen", f"phone:{phone}", name), "role": "citizen", "name": name,
            "phone_masked": f"******{phone[-4:]}"}


@router.post("/otp/send")
def otp_send(body: OtpSend, request: Request):
    phone = clean_phone(body.phone)
    if not phone:
        raise HTTPException(422, "enter a 10-digit mobile number")
    ip = request.client.host if request.client else ""
    auth.pin_throttle(f"otp-ip|{ip}")
    try:
        out = phone_otp.send(phone)
    except phone_otp.OtpError as e:
        if e.status == 429:
            auth.pin_failed(f"otp-ip|{ip}")
        raise HTTPException(e.status, e.msg)
    return {**out, "phone_masked": f"******{phone[-4:]}"}


@router.post("/otp/verify")
def otp_verify(body: OtpVerify, request: Request):
    """The same citizen account as before (phone:<number>), so complaints filed earlier stay with the citizen."""
    phone = clean_phone(body.phone)
    if not phone:
        raise HTTPException(422, "enter a 10-digit mobile number")
    key = f"otp|{phone}"
    auth.pin_throttle(key)
    try:
        res = phone_otp.verify(phone, body.code)
    except phone_otp.OtpError as e:
        if e.status == 401:
            auth.pin_failed(key)
        raise HTTPException(e.status, e.msg)
    auth.pin_ok(key)
    return _citizen_token(phone, body.name, verified_by=phone_otp.mode(),
                          provider_user_id=res["provider_user_id"])


@router.post("/officer")
def officer_login(body: OfficerLogin, request: Request):
    """The department chosen on screen is only a claim: the PIN decides. A department PIN opens that department;
    the central STENO_OFFICER_PIN opens any department (and 'all')."""
    dept = body.department if body.department in (*config.DEPARTMENTS, "all") else None
    if not dept:
        raise HTTPException(422, "choose a department")
    if not config.OFFICER_PIN and not any(config.DEPARTMENT_PINS.values()):
        raise HTTPException(503, "officer login is not set up: add STENO_OFFICER_PIN (or STENO_OFFICER_PIN_ELECTRICITY / "
                                 "STENO_OFFICER_PIN_RATION) to .env and restart the API")
    key = f"{body.officer_id.strip().lower()[:40]}|{request.client.host if request.client else ''}"
    auth.pin_throttle(key)
    pin = body.pin.strip()
    central = bool(config.OFFICER_PIN) and hmac.compare_digest(pin, config.OFFICER_PIN)
    dept_pin = config.DEPARTMENT_PINS.get(dept, "")
    if not (central or (dept_pin and hmac.compare_digest(pin, dept_pin))):
        auth.pin_failed(key)
        raise HTTPException(401, "wrong PIN for this department")
    auth.pin_ok(key)
    oid = body.officer_id.strip()[:40] or "officer"
    return {"token": auth.issue("officer", f"officer:{oid}", oid, dept=dept), "role": "officer", "name": oid,
            "department": dept, "department_label": config.DEPARTMENTS.get(dept, "All departments")}


@router.get("/me")
def me(user: Optional[dict] = Depends(auth.current_user)):
    if not user:
        raise HTTPException(401, "not logged in")
    return {"role": user["role"], "name": user.get("name", ""), "sub": user["sub"], "department": user.get("dept")}


@router.post("/listen")
async def listen(audio: UploadFile = File(...), language: str = Form("kn")):
    """Speech-to-text for the login screen (before any complaint exists). Sarvam only; the browser has its own."""
    from ..services import sarvam_stt
    data = await audio.read()
    if len(data) > 5_000_000:
        raise HTTPException(413, "clip too long")
    try:
        res = sarvam_stt.transcribe(data, audio.filename or "clip.webm", language if language in ("kn", "hi", "en") else "kn", audio.content_type)
    except Exception as e:
        raise HTTPException(503, f"speech service unavailable: {e}")
    return {"transcript": res.get("transcript", ""), "phone": clean_phone(res.get("transcript", ""))}
