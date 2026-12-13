"""Shared deterministic parsing helpers. No LLM anywhere in this module."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Optional

_DIGIT_MAP = str.maketrans("೦೧೨೩೪೫೬೭೮೯०१२३४५६७८९", "01234567890123456789")


def normalize_digits(text: str) -> str:
    """Convert Kannada and Devanagari digits to ASCII digits."""
    return (text or "").translate(_DIGIT_MAP)


def parse_amount(value) -> Optional[float]:
    """Parse a rupee amount like '₹4,200', 'Rs. 4200.50', '4200'. Returns None if absent."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = normalize_digits(str(value)).replace(",", "")
    m = re.search(r"\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else None


_DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y")


def parse_date(value) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    s = normalize_digits(str(value)).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def numbers_in(text: str) -> set[str]:
    """Every number in a text, normalized (commas stripped, trailing .0 removed)."""
    out = set()
    for raw in re.findall(r"\d[\d,]*(?:\.\d+)?", normalize_digits(text or "")):
        n = raw.replace(",", "")
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        if n:
            out.add(n)
    return out


def fmt_amount(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:.2f}"
