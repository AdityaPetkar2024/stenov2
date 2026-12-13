"""Provider reliability for the RAG stack (Blueprint Phase 1).

Every outside call (Cohere, Jina, OpenAI embeddings / rerank) goes through `call()`, which adds:
  * a hard timeout per request,
  * bounded retries with exponential backoff and jitter, only for errors worth retrying (timeouts, 429, 5xx),
  * a circuit breaker per provider: after FAIL_LIMIT consecutive failures the provider is skipped for COOLDOWN_S,
    so one dead provider does not add a timeout to every citizen question.

State is kept per provider and exposed on /health/providers:
  healthy | degraded (recent failures, still tried) | unavailable (circuit open) | fallback_active (a fallback
  answered instead) | not_configured.
"""
from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass, field

import httpx

FAIL_LIMIT = 3
COOLDOWN_S = 60.0
MAX_ATTEMPTS = 3
BASE_DELAY_S = 0.4
TIMEOUT_S = 20.0

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class ProviderError(RuntimeError):
    def __init__(self, provider: str, reason: str, retryable: bool = False):
        super().__init__(f"{provider}: {reason}")
        self.provider, self.reason, self.retryable = provider, reason, retryable


@dataclass
class _State:
    failures: int = 0
    opened_at: float = 0.0
    last_error: str = ""
    last_ok: float = 0.0
    calls: int = 0
    fallback_reason: str = ""
    lock: threading.Lock = field(default_factory=threading.Lock)


_STATES: dict[str, _State] = {}


def _st(name: str) -> _State:
    return _STATES.setdefault(name, _State())


def reset(name: str | None = None) -> None:
    if name is None:
        _STATES.clear()
    else:
        _STATES.pop(name, None)


def is_open(name: str) -> bool:
    s = _st(name)
    if s.failures >= FAIL_LIMIT and time.time() - s.opened_at < COOLDOWN_S:
        return True
    return False


def mark_fallback(name: str, reason: str) -> None:
    _st(name).fallback_reason = reason[:300]


def clear_fallback(name: str) -> None:
    _st(name).fallback_reason = ""


def state(name: str, configured: bool = True) -> dict:
    if not configured:
        return {"state": "not_configured"}
    s = _st(name)
    if is_open(name):
        st = "unavailable"
    elif s.fallback_reason:
        st = "fallback_active"
    elif s.failures:
        st = "degraded"
    else:
        st = "healthy"
    out = {"state": st, "consecutive_failures": s.failures, "calls": s.calls}
    if s.last_error:
        out["last_error"] = s.last_error
    if s.fallback_reason:
        out["fallback_reason"] = s.fallback_reason
    if is_open(name):
        out["retry_in_s"] = round(COOLDOWN_S - (time.time() - s.opened_at), 1)
    return out


def _fail(name: str, err: str) -> None:
    s = _st(name)
    with s.lock:
        s.failures += 1
        s.last_error = err[:300]
        if s.failures >= FAIL_LIMIT:
            s.opened_at = time.time()


def _ok(name: str) -> None:
    s = _st(name)
    with s.lock:
        s.failures = 0
        s.last_error = ""
        s.last_ok = time.time()


def call(name: str, url: str, *, headers: dict, json: dict, timeout: float = TIMEOUT_S,
         attempts: int = MAX_ATTEMPTS, sleep=time.sleep) -> dict:
    """POST and return the JSON body, or raise ProviderError. Never retries a 4xx other than 408/409/425/429,
    and never retries an exhausted quota (it will not come back within seconds)."""
    if is_open(name):
        raise ProviderError(name, "circuit_open")
    s = _st(name)
    s.calls += 1
    last = "unknown"
    for attempt in range(attempts):
        retryable = True
        try:
            r = httpx.post(url, headers=headers, json=json, timeout=timeout)
            if r.status_code < 400:
                body = r.json()
                _ok(name)
                return body
            last = f"http_{r.status_code}: {r.text[:160]}"
            retryable = r.status_code in RETRYABLE_STATUS and "insufficient_quota" not in r.text
            delay = float(r.headers.get("retry-after", 0) or 0)
        except (httpx.TimeoutException, httpx.TransportError) as e:
            last, delay = f"{type(e).__name__}: {str(e)[:160]}", 0.0
        except ValueError as e:  # body was not JSON
            last, delay, retryable = f"bad_json: {str(e)[:120]}", 0.0, False
        if not retryable or attempt == attempts - 1:
            break
        sleep(min(8.0, max(delay, BASE_DELAY_S * (2 ** attempt)) + random.uniform(0, BASE_DELAY_S)))
    _fail(name, last)
    raise ProviderError(name, last, retryable)
