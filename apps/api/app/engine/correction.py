"""Live spoken digit correction (deterministic).

Handles utterances like:
  "No, 4,200 rupees, not 420"                -> disputed_amount 420 -> 4200
  "last two digits are 48, not 84"           -> account_id ...84 -> ...48
  "ಅಲ್ಲ, 4200 ರೂಪಾಯಿ" / "नहीं, 4200 रुपये, 420 नहीं"
The rule: find the numbers spoken; the one that matches an existing value (whole or suffix) is the OLD value,
the other is the NEW value. If only one number is spoken, it replaces the field the read-back is focused on.
"""
from __future__ import annotations

import re
from typing import Optional

from .common import normalize_digits

AMOUNT_FIELDS = ("disputed_amount", "previous_avg_amount")
SUFFIX_HINTS = ("last", "ending", "ಕೊನೆಯ", "आखिरी", "अंतिम", "lastu", "aakhri")


def _nums(text: str) -> list[str]:
    return [n.replace(",", "") for n in re.findall(r"\d[\d,]*", normalize_digits(text))]


def _norm(v: str) -> str:
    return re.sub(r"[^\d]", "", normalize_digits(v or "")).lstrip("0") or "0"


def apply_correction(utterance: str, fields: dict[str, str], focus_field: Optional[str] = None) -> dict:
    nums = _nums(utterance)
    low = utterance.lower()
    suffix_mode = any(h in low for h in SUFFIX_HINTS)
    if not nums:
        return {"applied": False, "reason": "no number heard"}

    if len(nums) >= 2:
        # Identify OLD by matching existing values.
        for i, cand_old in enumerate(nums):
            others = [n for j, n in enumerate(nums) if j != i]
            new = others[0]
            for key, val in fields.items():
                digits = re.sub(r"[^\d]", "", normalize_digits(val or ""))
                if not digits:
                    continue
                if _norm(digits) == _norm(cand_old) and not suffix_mode:
                    return {"applied": True, "field": key, "old": val, "new": new, "mode": "replace"}
                if (suffix_mode or key == "account_id") and len(cand_old) < len(digits) and digits.endswith(cand_old) \
                        and len(new) == len(cand_old):
                    return {"applied": True, "field": key, "old": val, "new": digits[: -len(cand_old)] + new,
                            "mode": "suffix"}
        return {"applied": False, "reason": "spoken numbers do not match any read-back value", "heard": nums}

    new = nums[0]
    if focus_field and focus_field in fields:
        cur = re.sub(r"[^\d]", "", normalize_digits(fields[focus_field] or ""))
        if suffix_mode and cur and len(new) < len(cur):
            return {"applied": True, "field": focus_field, "old": fields[focus_field],
                    "new": cur[: -len(new)] + new, "mode": "suffix"}
        return {"applied": True, "field": focus_field, "old": fields[focus_field], "new": new, "mode": "replace"}
    return {"applied": False, "reason": "one number heard but no field in focus", "heard": nums}
