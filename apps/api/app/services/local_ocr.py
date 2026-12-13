"""On-device bill reading: RapidOCR (ONNX, no API key) + label rules for BESCOM bills.

Used alongside Sarvam Vision and the LLM so a bill photo is still read when a service is slow, down or not
configured. Values are candidates: the citizen confirms each number by read-back before it is used.
"""
from __future__ import annotations

import io
import re
import threading
from typing import Optional

_engine = None
_lock = threading.Lock()


def available() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def _get():
    global _engine
    with _lock:
        if _engine is None:
            from rapidocr_onnxruntime import RapidOCR
            _engine = RapidOCR()
    return _engine


def ocr_lines(image: bytes) -> list[str]:
    """Text lines, top to bottom, words in reading order (boxes grouped by vertical position)."""
    import numpy as np
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(image))).convert("RGB")
    if max(img.size) > 2400:
        img.thumbnail((2400, 2400))
    res, _ = _get()(np.array(img))
    boxes = []
    for box, text, score in res or []:
        if float(score) < 0.5:
            continue
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        boxes.append({"y": sum(ys) / 4, "h": max(ys) - min(ys), "x": min(xs), "t": text.strip()})
    boxes.sort(key=lambda b: b["y"])
    lines: list[list[dict]] = []
    for b in boxes:
        if lines and abs(lines[-1][0]["y"] - b["y"]) < max(8, 0.6 * max(b["h"], lines[-1][0]["h"])):
            lines[-1].append(b)
        else:
            lines.append([b])
    return ["  ".join(x["t"] for x in sorted(line, key=lambda b: b["x"])) for line in lines]


_AMOUNT = re.compile(r"(?:rs\.?|₹|inr)?\s*(\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)", re.I)
_DATE = re.compile(r"\b(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}|\d{1,2}[\s\-](?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
                   r"[a-z]*[\s\-]\d{2,4})\b", re.I)


def _after(line: str, label: re.Pattern) -> str:
    m = label.search(line)
    return line[m.end():].strip(" :-.\t") if m else ""


def parse_bill(lines: list[str]) -> dict:
    out: dict[str, str] = {}
    amount_rank = 99
    for i, line in enumerate(lines):
        low = line.lower()
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        # account: "Account ID" digits; RR number (letters + digits) as the fallback
        if re.search(r"account\s*(id|no|number)|a/?c\s*(id|no)|ಖಾತೆ", low) and "account_id" not in out:
            m = re.search(r"\b\d{7,12}\b", _after(line, re.compile(r"account\s*(id|no\.?|number)|a/?c\s*(id|no\.?)|ಖಾತೆ[^\d]*", re.I)) or nxt)
            if m:
                out["account_id"] = m.group(0)
        if re.search(r"\brr\s*(no|number)\b", low) and "rr" not in out:
            m = re.search(r"\b(?=[A-Z0-9]*\d)[A-Z0-9]{5,15}\b", _after(line, re.compile(r"rr\s*(no\.?|number)", re.I)).upper())
            if m:
                out["rr"] = m.group(0)
        # amount payable: net payable beats total beats current bill amount
        for rank, pat in enumerate((r"net\s*(amount|amt)\.?\s*(payable|due)", r"(total|amount)\s*(amount|amt)?\s*(payable|due)",
                                    r"(current\s*)?bill\s*amount")):
            if re.search(pat, low) and rank < amount_rank:
                rest = re.sub(pat, " ", line, flags=re.I)
                m = _AMOUNT.search(rest)
                if m and float(m.group(1).replace(",", "")) > 0:
                    out["disputed_amount"] = m.group(1).replace(",", "")
                    amount_rank = rank
                break
        # an average BILL in rupees only (never "average consumption" units)
        if re.search(r"(avg|average)\.?\s*(bill|amount)", low) and not re.search(r"consum|unit|kwh", low):
            m = _AMOUNT.search(re.sub(r"(avg|average)\.?\s*(bill|amount)", " ", line, flags=re.I))
            if m:
                out.setdefault("previous_avg_amount", m.group(1).replace(",", ""))
        if re.search(r"\bbill(ing)?\s*date", low) and "bill_date" not in out:
            m = _DATE.search(_after(line, re.compile(r"bill(ing)?\s*date", re.I)) or nxt)
            if m:
                out["bill_date"] = m.group(1)
        if re.search(r"\b(due|last)\s*date", low) and "due_date" not in out:
            m = _DATE.search(_after(line, re.compile(r"(due|last)\s*date[a-z ]*", re.I)) or nxt)
            if m:
                out["due_date"] = m.group(1)
        if re.match(r"\s*(consumer\s*)?name\b", low) and "consumer_name" not in out:
            v = _after(line, re.compile(r"(consumer\s*)?name", re.I))
            v = re.sub(r"^(smt|sri|shri|mr|mrs|ms)\.?\s+", "", v, flags=re.I)
            if v and not re.search(r"\d", v):
                out["consumer_name"] = v.title()[:60]
        if re.search(r"sub[\s\-]*div", low) and "taluk" not in out:
            v = _after(line, re.compile(r"sub[\s\-]*div(ision)?n?", re.I))
            v = re.sub(r"^[A-Z]-?\d+\s*", "", v).strip()
            if v:
                out["taluk"] = v
    if "account_id" not in out and out.get("rr"):
        out["account_id"] = out["rr"]
    out.pop("rr", None)
    return out


def extract(image: bytes) -> Optional[dict]:
    lines = ocr_lines(image)
    return {"fields": parse_bill(lines), "lines": lines}
