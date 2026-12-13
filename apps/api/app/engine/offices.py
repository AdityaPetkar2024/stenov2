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


_GENERIC_WORDS = {"nagar", "layout", "road", "main", "cross", "block", "stage", "phase", "extension", "extn",
                  "colony", "circle", "street", "area", "town", "city", "village", "new", "old", "east", "west",
                  "north", "south", "sector", "industrial", "estate", "park", "market", "station", "palya", "halli",
                  "pura", "puram", "bengaluru", "and", "the", "near", "opp", "cross", "garden", "gardens", "nagara"}


def _generic_name(n: str) -> bool:
    return all(w in _GENERIC_WORDS or re.fullmatch(r"\d+(st|nd|rd|th)?", w) for w in n.split())


@lru_cache(maxsize=4096)
def _wb(n: str) -> "re.Pattern[str]":
    return re.compile(rf"\b{re.escape(n)}\b")  # compiled once per name (thousands of area names)


# Well-known localities whose name also appears as a small area in a far-off unit of the official list:
# "Vijaya nagar" is listed under EPIP (Whitefield) but the Vijayanagar people mean is served by RPC Layout, whose own
# entry reads "1st Block to 11th Block upto Vijaya Nagar".
_PREFER_UNIT = {"vijayanagar": "RPC Layout", "vijaya nagar": "RPC Layout", "vijay nagar": "RPC Layout"}


def bescom_office(locality: str | None) -> dict | None:
    hit = _match_unit(locality)
    if hit is None and locality:
        try:  # "Jaypee nagar", "J. P. Nagar, Bengaluru", native script: use the place name Steno recognised
            from . import locations
            place = locations.check(locality).get("place")
        except Exception:
            place = None
        if place and _norm(place) != _norm(locality):
            hit = _match_unit(place)
    return hit


def _match_unit(locality: str | None) -> dict | None:
    q = _norm(locality or "")
    pref = _PREFER_UNIT.get(re.sub(r"\b(bengaluru|karnataka)\b", "", q).strip())
    if pref:
        locality = pref
        q = _norm(pref)
    if len(q) < 3:
        return None
    if re.sub(r"\b(bengaluru|bangalore|blr|city|urban|karnataka)\b", "", q).strip(" ,") == "":
        return None  # the city alone has dozens of sub-divisions: never guess one
    best, best_score = None, 0.0
    for u in _bescom_units():
        names = [_norm(u["unit"])] + [_norm(a) for a in u["areas_list"]]
        score, contains = 0.0, 0
        for i, n in enumerate(names):
            if not n or _generic_name(n):
                continue  # an area listed only as "Nagar" or "Layout" must never match every "... Nagar"
            if n == q:
                score = max(score, 3 if i == 0 else 2)
            elif len(n) >= 5 and _wb(n).search(q):
                # the longer the matched name, the more specific ("jp nagar 2nd phase" beats "nagar")
                score = max(score, (1.5 if i == 0 else 1) + min(len(n), 40) / 100)
            elif len(q) >= 5 and _wb(q).search(n):
                contains += 1
                score = max(score, 0.8 + (0.05 if i == 0 else 0))
        if contains and score < 1:
            score += min(contains, 9) / 100  # "JP Nagar": the unit that lists the most JP Nagar phases wins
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


_ARO_RE = re.compile(
    r"^Assistant Revenue Officer \(ARO\) office (?P<aro>.+?) in (?P<zone>.+?) Zone serves the following "
    r"GBA/BBMP wards for e-Khata and property tax: (?P<wards>.*?)\.$"
)


@lru_cache
def _khata_aros() -> list[dict]:
    p = CORPUS / "gba_ekhata_offices.json"
    if not p.exists():
        return []
    d = json.loads(p.read_text(encoding="utf-8"))
    out = []
    for c in d["chunks"]:
        if not c["id"].startswith("gba_aro_"):
            continue
        m = _ARO_RE.match(c["content"])
        if not m:
            continue
        g = m.groupdict()
        wards = []
        for wm in re.finditer(r"Ward\s+(\d+)\s*\(([^)]+)\)", g["wards"]):
            wards.append((wm.group(1), wm.group(2).strip()))
        g["ward_items"] = wards
        g["chunk_id"] = c["id"]
        g["source_url"] = d.get("source_url")
        out.append(g)
    return out


def khata_office(locality: str | None) -> dict | None:
    hit = _match_aro(locality)
    if hit is None and locality:
        try:
            from . import locations
            place = locations.check(locality, "khata").get("place")
        except Exception:
            place = None
        if place and _norm(place) != _norm(locality):
            hit = _match_aro(place)
    return hit


def _match_aro(locality: str | None) -> dict | None:
    raw = locality or ""
    q = _norm(raw)
    if len(q) < 2:
        return None
    ward_num_m = re.search(r"\bward\s*(?:no\.?\s*)?(\d{1,3})\b", q)
    ward_num = ward_num_m.group(1) if ward_num_m else None
    if not ward_num and re.sub(r"\b(bengaluru|bangalore|blr|city|urban|karnataka)\b", "", q).strip(" ,") == "":
        return None
    best, best_score = None, 0.0
    for a in _khata_aros():
        aro_n = _norm(a["aro"].replace(".", " "))
        score = 0.0
        if ward_num and any(wn == ward_num for wn, _ in a["ward_items"]):
            score = 4.0
        names = [aro_n] + [_norm(wname) for _, wname in a["ward_items"]]
        for i, n in enumerate(names):
            if not n or _generic_name(n):
                continue
            if n == q:
                score = max(score, 3.0 if i == 0 else 2.5)
            elif len(n) >= 4 and _wb(n).search(q):
                score = max(score, (1.6 if i == 0 else 1.2) + min(len(n), 30) / 100)
            elif len(q) >= 4 and _wb(q).search(n):
                score = max(score, 0.9 + (0.05 if i == 0 else 0))
        if score > best_score:
            best, best_score = a, score
    if not best:
        return None
    return {
        "kind": "khata",
        "designation": "The Assistant Revenue Officer (ARO)",
        "office": f"ARO Office {best['aro'].title()}, {best['zone']} Zone",
        "lines": ["Greater Bengaluru Authority (GBA) / Bengaluru City Corporation, Bengaluru", "e-Khata Helpline: 9480683695"],
        "division": f"{best['zone']} Zone",
        "chunk_id": best["chunk_id"],
        "source_url": best["source_url"],
        "match": "exact" if best_score >= 2 else "partial",
    }


def lookup(card_id: str, locality: str | None) -> dict | None:
    try:
        if card_id.startswith("ration"):
            return food_office(locality)
        if card_id.startswith("ekhata") or card_id.startswith("khata"):
            return khata_office(locality)
        return bescom_office(locality)
    except (OSError, ValueError, KeyError):
        return None
