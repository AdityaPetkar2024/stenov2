"""Locality -> verified office lookup for the letter's To block.

Uses only the official lists already in the corpus (BESCOM O&M units, Food & Civil Supplies offices).
Returns None when the locality is not listed: the letter then falls back to the card's generic authority,
so an office is never guessed.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[4] / "corpus"

_UNIT_RE = re.compile(r"^BESCOM O&M Unit (?P<unit>.+?) \(Sub-division (?P<sub>[^,]+), (?P<div>[^,]+?) Division, "
                      r"(?P<circle>[^,]+?) Circle, (?P<zone>.+?) zone\) serves these areas: (?P<areas>.*?)\."
                      r"(?: Service station number: (?P<station>.*?)\.)?$")


def _norm(s: str) -> str:
    s = (s or "").lower().replace("bangalore", "bengaluru")
    s = re.sub(r"\b(layout|l/o|lo|nagara)\b", lambda m: {"l/o": "layout", "lo": "layout", "nagara": "nagar"}.get(m.group(1), m.group(1)), s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


@lru_cache
def _bescom_units() -> list[dict]:
    d = json.loads((CORPUS / "bescom_blr_offices.json").read_text(encoding="utf-8"))
    out = []
    for c in d["chunks"]:
        if not c["id"].startswith("bescom_blr_om_"):
            continue
        m = _UNIT_RE.match(c["content"])
        if not m:
            continue
        g = m.groupdict()
        g["areas_list"] = [a.strip() for a in g["areas"].split(",") if a.strip()]
        g["chunk_id"] = c["id"]
        g["source_url"] = d.get("source_url")
        out.append(g)
    return out


@lru_cache
def _food_offices() -> list[dict]:
    d = json.loads((CORPUS / "pds_blr_offices.json").read_text(encoding="utf-8"))
    out = []
    for c in d["chunks"]:
        if c["id"] == "pds_blr_which_office":
            continue
        title = c["content"].split(". ")[0]
        addr = re.search(r"Office address: (.*?)(?: Phone: (.*?))?\.?$", c["content"])
        out.append({"chunk_id": c["id"], "title": title, "address": addr.group(1).strip() if addr else "",
                    "phone": (addr.group(2) or "").strip() if addr else "", "source_url": d.get("source_url")})
    return out


@lru_cache(maxsize=4096)
def _wb(n: str) -> "re.Pattern[str]":
    return re.compile(rf"\b{re.escape(n)}\b")  # compiled once per name (thousands of area names)


def bescom_office(locality: str | None) -> dict | None:
    q = _norm(locality or "")
    if len(q) < 3:
        return None
    if re.sub(r"\b(bengaluru|bangalore|blr|city|urban|karnataka)\b", "", q).strip(" ,") == "":
        return None  # the city alone has dozens of sub-divisions: never guess one
    best, best_score = None, 0
    for u in _bescom_units():
        names = [_norm(u["unit"])] + [_norm(a) for a in u["areas_list"]]
        score = 0
        for i, n in enumerate(names):
            if not n:
                continue
            if n == q:
                score = max(score, 3 if i == 0 else 2)
            elif len(n) >= 5 and _wb(n).search(q):
                score = max(score, 1.5 if i == 0 else 1)
            elif len(q) >= 5 and _wb(q).search(n):
                score = max(score, 0.8)
        if score > best_score:
            best, best_score = u, score
    if not best:
        return None
    return {
        "kind": "bescom",
        "designation": "The Assistant Executive Engineer (AEE)",
        "office": f"BESCOM O&M Sub-division {best['sub']}",
        "lines": [f"O&M Unit {best['unit']}, {best['div']} Division", f"{best['circle']} Circle, Bengaluru"],
        "unit": best["unit"], "subdivision": best["sub"], "division": best["div"],
        "chunk_id": best["chunk_id"], "source_url": best["source_url"],
        "match": "exact" if best_score >= 2 else "partial",
    }


def food_office(locality: str | None) -> dict | None:
    q = _norm(locality or "")
    if not q:
        return None
    for o in _food_offices():
        zone = (re.search(r"(Bengaluru|Bangalore) (East|West|North|South)(?= Zone| taluk)", o["title"])
                or re.search(r"(\w+)(?= taluk)", o["title"]))
        key = _norm(zone.group(0)) if zone else ""
        if key and key in q:
            return {"kind": "food", "designation": o["title"].split(",")[0], "office": o["title"],
                    "lines": [o["address"]] if o["address"] else [], "phone": o["phone"],
                    "chunk_id": o["chunk_id"], "source_url": o["source_url"], "match": "exact"}
    return None


def lookup(card_id: str, locality: str | None) -> dict | None:
    try:
        return food_office(locality) if card_id.startswith("ration") else bescom_office(locality)
    except (OSError, ValueError, KeyError):
        return None
