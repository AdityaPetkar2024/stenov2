"""Runtime configuration. Every external provider is optional: missing keys switch to clearly-labelled local fallbacks."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / "apps" / "api" / ".env")

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")
# Citizen sign-in: "supabase" = phone + SMS OTP through Supabase Auth; "dev" = OTP printed in the API log (local
# testing only); empty = no OTP (phone number only, the old demo behaviour).
PHONE_OTP = os.getenv("STENO_PHONE_OTP", "").strip().lower()
DEMO_OTP_CODE = os.getenv("STENO_DEMO_OTP_CODE", "246810").strip()  # STENO_PHONE_OTP=demo: this fixed code works
DEMO_OTP_PHONE = os.getenv("STENO_DEMO_OTP_PHONE", "9000000001").strip()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LLM_MODEL = os.getenv("STENO_LLM_MODEL", "claude-opus-5-5")
LLM_EFFORT = os.getenv("STENO_LLM_EFFORT", "low")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("STENO_OPENAI_MODEL", "gpt-6.2-sol")
OPENAI_EMBED_MODEL = os.getenv("STENO_OPENAI_EMBED_MODEL", "text-embedding-3-small")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
# auto: Claude if its key is set, else OpenAI if its key is set, else the deterministic fallback
LLM_PROVIDER = os.getenv("STENO_LLM_PROVIDER", "auto").lower()
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
COHERE_API_KEY = os.getenv("COHERE_API_KEY", "")
JINA_API_KEY = os.getenv("JINA_API_KEY", "")
RERANK_THRESHOLD = float(os.getenv("STENO_RERANK_THRESHOLD", "0.40"))
LOCAL_RERANK_THRESHOLD = float(os.getenv("STENO_LOCAL_RERANK_THRESHOLD", "0.24"))
# With an LLM but no cross-encoder (e.g. OpenAI only) the retrieval gate is a first filter; the LLM's own
# can_answer check and the verbatim verifier make the final abstention decision.
LLM_LOCAL_RERANK_THRESHOLD = float(os.getenv("STENO_LLM_LOCAL_RERANK_THRESHOLD", "0.18"))
PILOT_GOVOPS_MODE = os.getenv("STENO_PILOT_GOVOPS", "1") == "1"
DATA_DIR = Path(os.getenv("STENO_DATA_DIR", str(ROOT / ".data")))
AUDIO_DIR = DATA_DIR / "audio"
DATA_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
CORPUS_DIR = ROOT / "corpus"
PROCEDURES_DIR = ROOT / "procedures"
CORS_ORIGINS = os.getenv("STENO_CORS_ORIGINS", "*").split(",")
# Officer login: the officer desk (/admin) opens only with this PIN. Unset = officer login is switched off.
OFFICER_PIN = os.getenv("STENO_OFFICER_PIN", "")  # central login: every department
# Department logins: an officer who signs in with a department's PIN sees and acts on that department only.
DEPARTMENTS = {
    "electricity": "Electricity · BESCOM",
    "ration": "Food & Civil Supplies · Ration",
    "khata": "Property e-Khata · GBA / BBMP",
}
DEPARTMENT_PINS = {d: os.getenv(f"STENO_OFFICER_PIN_{d.upper()}", "") for d in DEPARTMENTS}
TOKEN_DAYS = int(os.getenv("STENO_TOKEN_DAYS", "30"))


def secret_key() -> bytes:
    """Signs login tokens. STENO_SECRET if set, else a random key kept in the data folder."""
    if os.getenv("STENO_SECRET"):
        return os.getenv("STENO_SECRET", "").encode()
    p = DATA_DIR / "secret.key"
    if not p.exists():
        import secrets
        p.write_text(secrets.token_hex(32))
        try:
            p.chmod(0o600)
        except OSError:
            pass
    return p.read_text().strip().encode()


def llm_provider() -> str:
    if LLM_PROVIDER == "anthropic" and ANTHROPIC_API_KEY:
        return "anthropic"
    if LLM_PROVIDER == "openai" and OPENAI_API_KEY:
        return "openai"
    if LLM_PROVIDER in ("none", "off"):
        return "deterministic_fallback"
    return "anthropic" if ANTHROPIC_API_KEY else ("openai" if OPENAI_API_KEY else "deterministic_fallback")


def provider_status() -> dict:
    return {
        "store": "supabase" if SUPABASE_URL and SUPABASE_SERVICE_KEY else "local",
        "llm": llm_provider(),
        "voice": "sarvam" if SARVAM_API_KEY else "browser_fallback",
        "embeddings": "cohere" if COHERE_API_KEY else ("jina" if JINA_API_KEY else ("openai" if OPENAI_API_KEY else "local_hash")),
        "reranker": "cohere" if COHERE_API_KEY else ("jina" if JINA_API_KEY else "local_lexical"),
        "pilot_govops_mode": PILOT_GOVOPS_MODE,
        "citizen_otp": PHONE_OTP if PHONE_OTP in ("supabase", "dev", "demo") else False,
        **({"demo_login": {"phone": DEMO_OTP_PHONE, "code": DEMO_OTP_CODE}} if PHONE_OTP == "demo" else {}),
        "officer_login": bool(OFFICER_PIN) or any(DEPARTMENT_PINS.values()),
        "officer_departments": [d for d in DEPARTMENTS if DEPARTMENT_PINS.get(d) or OFFICER_PIN]
                               + (["all"] if OFFICER_PIN else []),
    }

MAX_AUDIO_BYTES = 10_000_000   # one spoken turn
MAX_PHOTO_BYTES = 12_000_000   # one bill photo or PDF
