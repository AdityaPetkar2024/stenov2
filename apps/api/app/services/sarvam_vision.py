"""BESCOM bill photo -> candidate fields.

Primary: Sarvam Vision (doc_ai.extract, async job). Fallback: Claude vision (bounded JSON).
Every value is a *candidate*: the citizen confirms it by read-back before any engine uses it.
"""
from __future__ import annotations

import base64
import json
import time

from .. import config
from .llm_client import get_llm

BILL_SCHEMA = {
    "type": "object",
    "properties": {
        "consumer_name": {"type": ["string", "null"]},
        "account_id": {"type": ["string", "null"], "description": "BESCOM Account ID / RR number exactly as printed"},
        "disputed_amount": {"type": ["string", "null"], "description": "Net amount payable on this bill, digits only"},
        "previous_avg_amount": {"type": ["string", "null"], "description": "Average of previous months if printed"},
        "bill_date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
        "due_date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
        "taluk": {"type": ["string", "null"]},
    },
    "required": ["consumer_name", "account_id", "disputed_amount", "previous_avg_amount", "bill_date", "due_date", "taluk"],
    "additionalProperties": False,
}

# Sarvam Document AI takes plain JSON-schema field types plus a description per field.
SARVAM_SCHEMA = {
    "type": "object",
    "properties": {
        "consumer_name": {"type": "string", "description": "Consumer / customer name printed on this BESCOM electricity bill"},
        "account_id": {"type": "string", "description": "The 'Account ID' printed on the bill (usually 10 digits). "
                       "If there is no Account ID, the 'RR No.' exactly as printed, letters and digits. Never a meter number, "
                       "phone number or amount"},
        "disputed_amount": {"type": "number", "description": "Net amount payable / total amount due for this bill, in "
                            "rupees (the final payable figure, not a single charge line)"},
        "previous_avg_amount": {"type": "number", "description": "Average bill amount of previous months in rupees, only "
                                "if printed as an amount. Not units (kWh) and not consumption"},
        "bill_date": {"type": "string", "description": "Bill date / reading date, as DD/MM/YYYY"},
        "due_date": {"type": "string", "description": "Due date / last date for payment without penalty, as DD/MM/YYYY"},
        "taluk": {"type": "string", "description": "Sub-division / O&M unit or locality printed on the bill"},
    },
}
TERMINAL = {"completed", "partially_completed", "failed", "rejected"}


def _clean(data: dict) -> dict:
    out = {}
    for k in BILL_SCHEMA["properties"]:
        v = data.get(k)
        if isinstance(v, dict):  # some outputs wrap a value with its confidence
            v = v.get("value")
        if v is None or (isinstance(v, str) and not v.strip()):
            continue
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        out[k] = str(v).strip()
    return out


def _sarvam_extract(image: bytes, filename: str, mime: str) -> dict:
    from sarvamai import SarvamAI
    client = SarvamAI(api_subscription_key=config.SARVAM_API_KEY)
    try:  # advanced mode reads dense bill layouts more accurately; basic if the account does not offer it
        job = client.doc_ai.extract(file=[(filename, image, mime)], schema=json.dumps(SARVAM_SCHEMA), language="en-IN",
                                    output_format="json", mode="advanced")
    except Exception:  # noqa: BLE001
        job = client.doc_ai.extract(file=[(filename, image, mime)], schema=json.dumps(SARVAM_SCHEMA), language="en-IN",
                                    output_format="json", mode="basic")
    deadline = time.time() + 40
    status = str(getattr(job, "status", "")).lower()
    while status not in TERMINAL and time.time() < deadline:
        time.sleep(1.0)
        status = str(client.doc_ai.get_status(job_id=job.job_id).status).lower()
    if status not in ("completed", "partially_completed"):
        raise RuntimeError(f"sarvam vision job {status or 'timed out'}")
    res = client.doc_ai.get_results(job_id=job.job_id)
    data = res.result or {}
    if isinstance(data, list):
        data = data[0] if data else {}
    return _clean(data)


def _claude_extract(image: bytes, mime: str) -> dict:
    llm = get_llm()
    return llm.json(
        system=("Extract fields printed on this Indian electricity (BESCOM) bill. Copy values exactly as printed. "
                "account_id: the 'Account ID' (usually 10 digits), else the 'RR No.' with its letters; never a meter or "
                "phone number. disputed_amount: the net amount payable. previous_avg_amount: only an average bill "
                "amount in rupees, never units/kWh. Dates as YYYY-MM-DD. "
                "Use null for anything not clearly visible. Never guess or compute."),
        user="Extract the bill fields.",
        schema=BILL_SCHEMA,
        images=[{"media_type": mime, "data": base64.b64encode(image).decode()}],
    )


def _local(image: bytes) -> dict:
    from . import local_ocr
    return _clean(local_ocr.extract(image)["fields"])


def _llm(image: bytes, mime: str) -> dict:
    out = _claude_extract(image, mime)
    out.pop("_latency_ms", None)
    return _clean(out)


PRIORITY = ("sarvam_vision", "llm_vision", "local_ocr")  # which engine's value wins when they disagree


def extract_bill(image: bytes, filename: str, mime: str) -> dict:
    """Read the bill with every engine available, in parallel, and merge the fields.

    local_ocr (on-device RapidOCR, ~1-2 s) always runs when installed; Sarvam Vision (async job, can be slow) and
    the LLM run when configured. We wait up to 12 s for all of them, then up to 45 s only while the two key
    fields (account, amount) are still missing. A failing or slow engine never blocks the others."""
    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
    from . import local_ocr
    pool = ThreadPoolExecutor(max_workers=3)
    jobs = {}
    if local_ocr.available() and mime != "application/pdf":
        jobs[pool.submit(_local, image)] = "local_ocr"
    if config.SARVAM_API_KEY:
        jobs[pool.submit(_sarvam_extract, image, filename, mime)] = "sarvam_vision"
    if get_llm().available:
        jobs[pool.submit(_llm, image, mime)] = "llm_vision"
    results: dict[str, dict] = {}
    errors: list[str] = []
    start = time.time()
    pending = set(jobs)

    def merged() -> dict:
        out: dict = {}
        for eng in PRIORITY:
            for k, v in results.get(eng, {}).items():
                out.setdefault(k, v)
        return out

    soft, hard = start + 12, start + 45
    while pending:
        now = time.time()
        have_key = {"account_id", "disputed_amount"} <= set(merged())
        if now >= hard or (have_key and now >= soft):
            break
        done, pending = wait(pending, timeout=(soft if now < soft else hard) - now, return_when=FIRST_COMPLETED)
        for f in done:
            eng = jobs[f]
            try:
                results[eng] = f.result() or {}
                if not results[eng]:
                    errors.append(f"{eng}: no fields found")
            except Exception as e:  # noqa: BLE001
                errors.append(f"{eng}: {type(e).__name__}: {str(e)[:200]}")
    for f in pending:
        errors.append(f"{jobs[f]}: still running after {int(time.time() - start)} s, skipped")
    pool.shutdown(wait=False, cancel_futures=True)
    if not jobs:
        errors.append("no bill reader available (install rapidocr_onnxruntime, or set SARVAM_API_KEY)")
    fields = merged()
    used = [e for e in PRIORITY if results.get(e)]
    return {"fields": fields, "engine": "+".join(used) or "none", "per_engine": results, "errors": errors,
            "seconds": round(time.time() - start, 1)}
