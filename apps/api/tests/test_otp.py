"""Citizen sign-in with phone + OTP (Supabase Auth, or dev mode for local testing)."""
import httpx
import pytest
from fastapi.testclient import TestClient

from app import auth as auth_mod, config
from app.main import app
from app.services import phone_otp

c = TestClient(app)


@pytest.fixture(autouse=True)
def _reset():
    phone_otp.reset()
    auth_mod._fails.clear()
    yield
    phone_otp.reset()
    auth_mod._fails.clear()


def test_off_by_default_keeps_phone_only_login(monkeypatch):
    monkeypatch.setattr(config, "PHONE_OTP", "")
    assert c.post("/auth/citizen", json={"phone": "9845012345"}).status_code == 200
    assert c.post("/auth/otp/send", json={"phone": "9845012345"}).status_code == 404
    assert c.get("/health").json()["providers"]["citizen_otp"] is False


def test_dev_mode_flow_and_phone_only_login_blocked(monkeypatch):
    monkeypatch.setattr(config, "PHONE_OTP", "dev")
    monkeypatch.setattr(phone_otp.secrets, "randbelow", lambda n: 123456)
    assert c.get("/health").json()["providers"]["citizen_otp"] == "dev"
    assert c.post("/auth/citizen", json={"phone": "9845012345"}).status_code == 403  # no bypass
    r = c.post("/auth/otp/send", json={"phone": "+91 98450 12345"})
    assert r.status_code == 200 and r.json()["phone_masked"] == "******2345"
    assert c.post("/auth/otp/send", json={"phone": "9845012345"}).status_code == 429  # resend cooldown
    assert c.post("/auth/otp/verify", json={"phone": "9845012345", "code": "000000"}).status_code == 401
    r = c.post("/auth/otp/verify", json={"phone": "9845012345", "code": "123456", "name": "Asha"})
    assert r.status_code == 200 and r.json()["name"] == "Asha"
    me = c.get("/auth/me", headers={"Authorization": "Bearer " + r.json()["token"]}).json()
    assert me["sub"] == "phone:9845012345" and me["role"] == "citizen"  # same account as before OTP existed
    # a code works once
    assert c.post("/auth/otp/verify", json={"phone": "9845012345", "code": "123456"}).status_code == 401


def test_wrong_codes_are_throttled(monkeypatch):
    monkeypatch.setattr(config, "PHONE_OTP", "dev")
    c.post("/auth/otp/send", json={"phone": "9845099999"})
    codes = [c.post("/auth/otp/verify", json={"phone": "9845099999", "code": f"00000{i}"}).status_code for i in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


class _R:
    def __init__(self, code, body):
        self.status_code, self._b, self.text = code, body, str(body)

    def json(self):
        return self._b


def test_supabase_mode_calls_supabase_auth(monkeypatch):
    monkeypatch.setattr(config, "PHONE_OTP", "supabase")
    monkeypatch.setattr(config, "SUPABASE_URL", "https://demo.supabase.co")
    monkeypatch.setattr(config, "SUPABASE_ANON_KEY", "anon-key")
    sent = []

    def post(url, json=None, headers=None, timeout=None):
        sent.append((url, json, headers))
        if url.endswith("/auth/v1/otp"):
            return _R(200, {})
        if json["token"] == "654321":
            return _R(200, {"access_token": "x", "user": {"id": "uuid-1", "phone": "919845012345"}})
        return _R(403, {"msg": "Token has expired or is invalid"})
    monkeypatch.setattr(httpx, "post", post)
    assert c.post("/auth/otp/send", json={"phone": "9845012345"}).status_code == 200
    url, body, headers = sent[0]
    assert url == "https://demo.supabase.co/auth/v1/otp" and body["phone"] == "+919845012345"
    assert headers["apikey"] == "anon-key"
    assert c.post("/auth/otp/verify", json={"phone": "9845012345", "code": "111111"}).status_code == 401
    r = c.post("/auth/otp/verify", json={"phone": "9845012345", "code": "654321"})
    assert r.status_code == 200 and r.json()["provider_user_id"] == "uuid-1"
    assert sent[-1][1] == {"type": "sms", "phone": "+919845012345", "token": "654321"}


def test_supabase_mode_without_keys_says_what_is_missing(monkeypatch):
    monkeypatch.setattr(config, "PHONE_OTP", "supabase")
    monkeypatch.setattr(config, "SUPABASE_URL", "")
    r = c.post("/auth/otp/send", json={"phone": "9845012345"})
    assert r.status_code == 503 and "SUPABASE_URL" in r.json()["detail"]
