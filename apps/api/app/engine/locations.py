"""Is the citizen's location inside Steno's working area?

Electricity complaints: BESCOM's area (the Bengaluru localities in the official BESCOM O&M list, plus the
districts BESCOM serves). Ration complaints: anywhere in Karnataka.
A location is saved only when it matches a known place; otherwise Steno asks again politely.
"""
from __future__ import annotations

import difflib
import re
from functools import lru_cache
from typing import Optional

from . import offices

# Districts BESCOM supplies (Bengaluru metro + 7 districts), with common taluk / town names.
BESCOM_DISTRICTS = {
    "Bengaluru Urban": ["bengaluru urban", "bangalore urban", "anekal", "yelahanka", "hoskote", "hosakote",
                        "bengaluru north", "bengaluru south", "bengaluru east", "bangalore north", "bangalore south",
                        "bangalore east"],
    "Bengaluru Rural": ["bengaluru rural", "bangalore rural", "devanahalli", "doddaballapura", "doddaballapur",
                        "nelamangala"],
    "Ramanagara": ["ramanagara", "ramanagaram", "channapatna", "kanakapura", "magadi", "harohalli"],
    "Chikkaballapura": ["chikkaballapura", "chikkaballapur", "chickballapur", "chintamani", "gauribidanur",
                        "bagepalli", "sidlaghatta", "gudibande"],
    "Kolar": ["kolar", "kgf", "kolar gold fields", "bangarpet", "malur", "mulbagal", "srinivasapura"],
    "Tumakuru": ["tumakuru", "tumkur", "tiptur", "sira", "madhugiri", "gubbi", "kunigal", "pavagada", "koratagere",
                 "chikkanayakanahalli", "turuvekere"],
    "Chitradurga": ["chitradurga", "hiriyur", "challakere", "hosadurga", "holalkere", "molakalmuru"],
    "Davanagere": ["davanagere", "davangere", "harihar", "channagiri", "honnali", "jagalur"],
}
# Other Karnataka districts: valid for ration, outside BESCOM for electricity.
OTHER_KA_DISTRICTS = [
    "mysuru", "mysore", "mandya", "hassan", "chamarajanagar", "kodagu", "coorg", "dakshina kannada", "mangaluru",
    "mangalore", "udupi", "shivamogga", "shimoga", "chikkamagaluru", "chikmagalur", "dharwad", "hubballi", "hubli",
    "belagavi", "belgaum", "gadag", "haveri", "uttara kannada", "karwar", "bagalkot", "bagalkote", "vijayapura",
    "bijapur", "kalaburagi", "gulbarga", "bidar", "raichur", "koppal", "ballari", "bellary", "yadgir", "vijayanagara",
    "hosapete", "hospet",
]
# Native-script spellings -> the English name used in the office list and the letter.
NATIVE = {
    "ಮಲ್ಲೇಶ್ವರಂ": "Malleshwaram", "ಕೋರಮಂಗಲ": "Koramangala",
    "ಬೆಂಗಳೂರು": "Bengaluru", "ಬೆಂಗಳೂರ": "Bengaluru", "ಕರ್ನಾಟಕ": "Karnataka", "कर्नाटक": "Karnataka", "बेंगलुरु": "Bengaluru", "बैंगलोर": "Bengaluru", "बेंगलूरु": "Bengaluru",
    "ಜಯನಗರ": "Jayanagar", "जयनगर": "Jayanagar", "ಕೋರಮಂಗಲ": "Koramangala", "कोरमंगला": "Koramangala",
    "ಇಂದಿರಾನಗರ": "Indiranagar", "इंदिरानगर": "Indiranagar", "ವೈಟ್‌ಫೀಲ್ಡ್": "Whitefield", "ವೈಟ್ ಫೀಲ್ಡ್": "Whitefield",
    "व्हाइटफील्ड": "Whitefield", "ಎಚ್‌ಎಸ್‌ಆರ್": "HSR Layout", "ಎಚ್ಎಸ್ಆರ್": "HSR Layout", "एचएसआर": "HSR Layout",
    "ಎಲೆಕ್ಟ್ರಾನಿಕ್ ಸಿಟಿ": "Electronic City", "इलेक्ट्रॉनिक सिटी": "Electronic City", "ಮಲ್ಲೇಶ್ವರ": "Malleshwaram",
    "मल्लेश्वरम": "Malleshwaram", "ರಾಜಾಜಿನಗರ": "Rajajinagar", "राजाजीनगर": "Rajajinagar", "ಹೆಬ್ಬಾಳ": "Hebbal",
    "हेब्बाल": "Hebbal", "ಯಲಹಂಕ": "Yelahanka", "येलहंका": "Yelahanka", "ಬನಶಂಕರಿ": "Banashankari",
    "बनशंकरी": "Banashankari", "ವಿಜಯನಗರ": "Vijayanagar", "विजयनगर": "Vijayanagar", "ಮಾರತಹಳ್ಳಿ": "Marathahalli",
    "मराठाहल्ली": "Marathahalli", "मारतहल्ली": "Marathahalli", "ಬಿಟಿಎಂ": "BTM Layout", "बीटीएम": "BTM Layout",
    "ಜೆಪಿ ನಗರ": "JP Nagar", "जेपी नगर": "JP Nagar", "ಜೆ.ಪಿ. ನಗರ": "JP Nagar", "ಜೆ.ಪಿ.ನಗರ": "JP Nagar",
    "ಜೆ ಪಿ ನಗರ": "JP Nagar", "ಜೆಪಿನಗರ": "JP Nagar", "जे पी नगर": "JP Nagar", "जे.पी. नगर": "JP Nagar",
    "जे.पी.नगर": "JP Nagar", "जेपीनगर": "JP Nagar", "जयप्रकाश नगर": "JP Nagar", "ಜಯಪ್ರಕಾಶ ನಗರ": "JP Nagar", "ಬಸವನಗುಡಿ": "Basavanagudi", "बसवनगुडी": "Basavanagudi",
    "ಬೆಳ್ಳಂದೂರು": "Bellandur", "बेलंदूर": "Bellandur", "ಕೆಂಗೇರಿ": "Kengeri", "केंगेरी": "Kengeri",
    "ಪೀಣ್ಯ": "Peenya", "पीन्या": "Peenya", "ಶಿವಾಜಿನಗರ": "Shivajinagar", "शिवाजीनगर": "Shivajinagar",
    "ತುಮಕೂರು": "Tumakuru", "तुमकुर": "Tumakuru", "ಕೋಲಾರ": "Kolar", "कोलार": "Kolar", "ಮೈಸೂರು": "Mysuru",
    "मैसूर": "Mysuru", "ಮಂಡ್ಯ": "Mandya", "ಹುಬ್ಬಳ್ಳಿ": "Hubballi", "ದಾವಣಗೆರೆ": "Davanagere", "ಚಿತ್ರದುರ್ಗ": "Chitradurga",
    "ರಾಮನಗರ": "Ramanagara", "ಆನೇಕಲ್": "Anekal", "ಹೊಸಕೋಟೆ": "Hoskote", "ದೇವನಹಳ್ಳಿ": "Devanahalli",
}
# Well-known Bengaluru localities and short forms that the 12-areas-per-unit official extract may not spell out.
BLR_ALIASES = {
    "rr nagar": "Rajarajeshwari Nagar", "r r nagar": "Rajarajeshwari Nagar", "mg road": "MG Road",
    "m g road": "MG Road", "kr puram": "KR Puram", "k r puram": "KR Puram", "bannerghatta": "Bannerghatta Road",
    "basaveshwaranagar": "Basaveshwaranagar", "basaveshwara nagar": "Basaveshwaranagar", "majestic": "Majestic",
    "chickpet": "Chickpet", "kumaraswamy layout": "Kumaraswamy Layout", "yeshwanthpur": "Yeshwanthpur",
    "yeshwantpur": "Yeshwanthpur", "sarjapur": "Sarjapur", "kalyan nagar": "Kalyan Nagar", "hbr layout": "HBR Layout",
    "hrbr layout": "HRBR Layout", "sanjaynagar": "Sanjaynagar", "sanjay nagar": "Sanjaynagar",
    "cv raman nagar": "CV Raman Nagar", "c v raman nagar": "CV Raman Nagar", "kr market": "KR Market",
    "seshadripuram": "Seshadripuram", "vasanth nagar": "Vasanth Nagar", "richmond town": "Richmond Town",
    "cox town": "Cox Town", "cooke town": "Cooke Town", "mahadevapura": "Mahadevapura", "varthur": "Varthur",
    "kadugodi": "Kadugodi", "hoodi": "Hoodi", "brookefield": "Brookefield", "panathur": "Panathur",
    "haralur": "Haralur", "kasavanahalli": "Kasavanahalli", "attibele": "Attibele", "chandapura": "Chandapura",
    "jigani": "Jigani", "bommasandra": "Bommasandra", "hebbagodi": "Hebbagodi", "kudlu": "Kudlu",
    "akshayanagar": "Akshayanagar", "gottigere": "Gottigere", "hulimavu": "Hulimavu", "arekere": "Arekere",
    "sahakaranagar": "Sahakaranagar", "sahakara nagar": "Sahakaranagar", "jakkur": "Jakkur",
    "thanisandra": "Thanisandra", "kogilu": "Kogilu", "bagalur": "Bagalur", "kodigehalli": "Kodigehalli",
    "mathikere": "Mathikere", "nagawara": "Nagawara", "kothanur": "Kothanur", "horamavu": "Horamavu",
    "ramamurthy nagar": "Ramamurthy Nagar", "lingarajapuram": "Lingarajapuram", "murugeshpalya": "Murugeshpalya",
    "jeevan bima nagar": "Jeevan Bima Nagar", "jb nagar": "Jeevan Bima Nagar", "vivek nagar": "Vivek Nagar",
    "adugodi": "Adugodi", "shanti nagar": "Shanti Nagar", "shanthinagar": "Shanti Nagar", "chamarajpet": "Chamarajpet",
    "vv puram": "VV Puram", "hanumanthanagar": "Hanumanthanagar", "girinagar": "Girinagar",
    "kathriguppe": "Kathriguppe", "padmanabhanagar": "Padmanabhanagar", "bilekahalli": "Bilekahalli",
    "chandra layout": "Chandra Layout", "magadi road": "Magadi Road", "kamakshipalya": "Kamakshipalya",
    "nandini layout": "Nandini Layout", "dasarahalli": "Dasarahalli", "ganganagar": "Ganganagar",
    "tin factory": "Tin Factory", "ecity": "Electronic City", "e city": "Electronic City", "bsk": "Banashankari",
    "btm": "BTM Layout", "hsr": "HSR Layout", "jp nagar": "JP Nagar", "j p nagar": "JP Nagar",
    "jaypee nagar": "JP Nagar", "jayaprakash nagar": "JP Nagar", "jaya prakash nagar": "JP Nagar",
    "jpnagar": "JP Nagar", "vijayanagar": "Vijayanagar", "vijaynagar": "Vijayanagar", "jeepee nagar": "JP Nagar", "jaiprakash nagar": "JP Nagar",
    "rt nagar": "RT Nagar", "r t nagar": "RT Nagar", "hal": "HAL", "ulsoor": "Ulsoor", "halasuru": "Ulsoor",
}
OUTSIDE_KA = ["chennai", "hyderabad", "mumbai", "delhi", "pune", "kolkata", "kerala", "tamil nadu", "andhra",
              "telangana", "goa", "maharashtra", "hosur", "kochi", "chennai", "noida", "gurgaon", "gurugram"]


GENERIC = {"road", "main", "cross", "layout", "nagar", "block", "stage", "phase", "extension", "extn", "colony",
           "circle", "street", "st", "rd", "area", "town", "city", "village", "house", "home", "near", "the", "new",
           "old", "east", "west", "north", "south", "sector", "industrial", "estate", "park", "market", "station",
           "bus", "stand", "temple", "school", "hospital", "office", "palya", "halli", "pura", "my", "our", "and",
           "bank", "here", "there", "i", "am", "in", "at", "live", "living", "stay", "mein", "hoon", "hu", "rehta",
           "rahta", "rahti", "ghar", "mera", "meri", "near", "opposite", "behind", "side", "shop", "mall"}


def _generic(n: str) -> bool:
    return all(w in GENERIC or w.isdigit() or re.fullmatch(r"\d+(st|nd|rd|th)", w) for w in n.split())


def _norm(s: str) -> str:
    s = (s or "").lower().replace("bangalore", "bengaluru")
    s = re.sub(r"\bl/o\b|\blo\b", "layout", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


@lru_cache
def _bengaluru_places() -> dict[str, str]:
    """normalised name -> display name, from the official BESCOM O&M list (unit names, areas, divisions)."""
    out: dict[str, str] = {}
    for u in offices._bescom_units():
        for name in [u["unit"], u["div"], *u["areas_list"]]:
            n = _norm(name)
            if len(n) >= 4 and not _generic(n):
                out.setdefault(n, name.strip())
            # "Jayanagar 4th Block" also teaches "jayanagar"
            head = re.sub(r"\s+\d+(st|nd|rd|th)?\b.*$", "", n).strip()
            if len(head) >= 5 and head != n and not _generic(head):
                out.setdefault(head, re.sub(r"\s+\d+(st|nd|rd|th)?\b.*$", "", name.strip(), flags=re.I))
    # single distinctive words inside area names ("nagarbhavi", "yeshwanthpura") also count
    for n, disp in list(out.items()):
        for w in n.split():
            if len(w) >= 7 and w not in GENERIC and not w.isdigit():
                out.setdefault(w, w.title())
    for n in ["bengaluru", "bengaluru city", "hsr layout", "btm layout", "jp nagar", "electronic city"]:
        out.setdefault(n, n.title().replace("Hsr", "HSR").replace("Btm", "BTM").replace("Jp", "JP"))
    for n, disp in BLR_ALIASES.items():
        out.setdefault(n, disp)
    return out


@lru_cache(maxsize=None)
def _word(n: str) -> "re.Pattern[str]":
    # compiled once per place name: there are thousands, more than re's own cache holds, so the officer desk's list
    # was recompiling every pattern on every refresh
    return re.compile(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])")


def _find(text: str, names) -> Optional[str]:
    best = None
    for n in names:
        if _word(n).search(text) and (best is None or len(n) > len(best)):
            best = n
    return best


def check(value: str, department: Optional[str] = "electricity") -> dict:
    """{'ok', 'value' (what to save), 'place', 'district', 'reason' ('unknown'|'outside_bescom'|'outside_karnataka')}"""
    raw = re.sub(r"[।॥]", " ", (value or "")).strip()
    for native, eng in sorted(NATIVE.items(), key=lambda kv: -len(kv[0])):
        if native in raw:  # a space keeps case endings apart: "ಜಯನಗರದಲ್ಲಿ" -> "Jayanagar ದಲ್ಲಿ", not "Jayanagardalli"
            raw = raw.replace(native, " " + eng + " ")
    raw = re.sub(r"\s+", " ", raw).strip()
    if re.search(r"[\u0900-\u097f\u0c80-\u0cff]", raw):  # other Hindi / Kannada spellings: match by sound
        from .translit import romanise
        raw = romanise(raw)
    n = _norm(raw)
    if not n:
        return {"ok": False, "reason": "unknown"}
    if _find(n, OUTSIDE_KA):
        return {"ok": False, "reason": "outside_karnataka"}
    if re.search(r"(?<!\d)56[0-2]\d{3}(?!\d)", n):  # Bengaluru Urban / Rural PIN codes
        return {"ok": True, "value": _display(raw), "place": "Bengaluru", "district": "Bengaluru Urban"}
    places = _bengaluru_places()
    # a locality ("JP Nagar") beats the city name ("Bangalore") said in the same sentence
    local = {k: v for k, v in places.items() if v != "Bengaluru"}
    hit = _find(n, local)
    if not hit and _find(n, places):
        # "Vijaynagar, Bangalore": a close spelling of the locality still beats the bare city name
        fz = _fuzzy(re.sub(r"\b(bengaluru|bangalore|blr|karnataka|city)\b", " ", n), local)
        hit = fz or _find(n, places)
    if hit:
        return {"ok": True, "value": _clean_value(raw, n, hit, places[hit]), "place": places[hit],
                "district": "Bengaluru Urban"}
    for district, names in BESCOM_DISTRICTS.items():
        h = _find(n, names)
        if h:
            return {"ok": True, "value": _display(raw), "place": h.title(), "district": district}
    h = _find(n, OTHER_KA_DISTRICTS)
    if h:
        if department == "ration":
            return {"ok": True, "value": _display(raw), "place": h.title(), "district": h.title()}
        return {"ok": False, "reason": "outside_bescom", "place": h.title()}
    hit = _fuzzy(n, places)
    if hit:  # a close spelling: save the official spelling, keep any block / stage detail the citizen gave
        rest = " ".join(w for w in raw.split() if re.fullmatch(r"\d+(st|nd|rd|th)?|block|stage|phase|sector|cross|main",
                                                                   w.lower().strip(",.")))
        return {"ok": True, "value": (places[hit] + (" " + rest if rest else "")).strip(), "place": places[hit],
                "district": "Bengaluru Urban"}
    name_like = [w for w in n.split() if w not in GENERIC and not w.isdigit() and len(w) >= 3]
    return {"ok": False, "reason": "unknown", "name_like": bool(name_like), "heard": _display(raw)}


def _fuzzy(n: str, places: dict) -> Optional[str]:
    """Close spellings ("koramangla", "jayanagara", "malleshvaram"): 1-3 word windows against the place list."""
    words = [w for w in n.split() if w not in GENERIC]
    best, score = None, 0.0
    for size in (3, 2, 1):
        for i in range(len(words) - size + 1):
            cand = " ".join(words[i:i + size])
            if len(cand) < 5:
                continue
            for m in difflib.get_close_matches(cand, places.keys(), n=1, cutoff=0.86):
                r = difflib.SequenceMatcher(None, cand, m).ratio()
                if r > score:
                    best, score = m, r
    return best


_DETAIL = re.compile(r"\d+(st|nd|rd|th)?|block|stage|phase|sector|cross|main|layout|road|nagar|halli|puram|pura")


def _clean_value(raw: str, n: str, hit: str, place: str) -> str:
    """Keep what the citizen said when it is only an address; drop filler ("main ... men rahata hun") otherwise."""
    hit_words = set(hit.split()) | {"bangalore", "bengaluru", "blr", "in", "at", "near", "opp", "opposite"}
    words = [w.strip(",.") for w in raw.split()]
    filler = [w for w in words if w and w.lower() not in hit_words and not _DETAIL.fullmatch(w.lower())
              and not re.fullmatch(r"[\d/#-]+", w)]
    if not filler:
        return _display(raw)
    rest = []
    for i, w in enumerate(words):
        lw = w.lower()
        if not _DETAIL.fullmatch(lw) or lw in set(hit.split()):
            continue
        if lw in ("main", "cross", "road") and not (i and re.fullmatch(r"\d+(st|nd|rd|th)?", words[i - 1].lower())):
            continue  # "Main" here is the romanised "मैं" (I), not "4th Main"
        rest.append(lw if re.match(r"\d", lw) else lw.capitalize())
    return (place + (" " + " ".join(rest) if rest else "")).strip()


def _display(raw: str) -> str:
    v = re.sub(r"\s+", " ", raw).strip(" ,.")
    return v[:1].upper() + v[1:] if v else v
