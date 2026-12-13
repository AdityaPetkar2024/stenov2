"""Build the two Bengaluru office corpus files from the official lists.

Sources (fetched 2026-12-11 from a browser in India; both sites refuse connections from outside India):
  * BESCOM "Zones" page            https://bescom.karnataka.gov.in/92/zones/en
  * BESCOM "Field Officers Contact Details", Bengaluru Urban sheet
                                    https://bescom.karnataka.gov.in/uploads/media_to_upload1757575623.xlsx
    -> corpus/sources/bescom_om_units_part{1,2}.psv  (circle|division|sub-division|O&M unit|service station|areas)
       Officers' personal names, mobiles and e-mails are deliberately left out; only the office structure, the
       O&M unit's service-station number and the areas it serves are kept. Long area lists keep their first
       twelve entries.
  * Food & Civil Supplies "Offices" (Food Inspector, Bengaluru city zones and Bengaluru Urban taluks)
                                    https://ahara.karnataka.gov.in/Home/Offices

Run from the repo root:  python corpus/tools/build_bengaluru_offices.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "corpus" / "sources"
VERIFIED = "2026-12-11"

# Zones page: Zone -> Circle -> Division -> Sub-divisions (Bengaluru metropolitan area only)
ZONES = {
    "BMAZ (South)": {
        "Bengaluru South": {"Jayanagar": "S-1 S-2 S-5 S-6 S-9 S-14 S-15 S-18", "Koramangala": "S-3 S-4 S-7 S-16 S-17",
                            "HSR": "S-8 S-10 S-11 S-12 S-13 S-19 S-20"},
        "Bengaluru West": {"Rajajinagar": "N-1 N-2 N-3 N-6 N-8 N-10", "Rajarajeshwarinagar": "W-1 W-2 W-6 W-7 W-8",
                           "Kengeri": "K-1 K-2 K-3 K-4"},
    },
    "BMAZ (North)": {
        "Bengaluru North": {"Malleshwaram": "C-1 C-2 C-6", "Hebbala": "C-4 C-5 C-7 C-8", "Peenya": "N-4 N-5 N-7",
                            "Jaalahalli": "C-3 N-9 C-9"},
        "Bengaluru East": {"Vidhanasoudha": "W-3 W-4 W-5", "Shivajinagar": "E-1 E-2 E-5 E-8 E-9",
                           "Indiranagar": "E-3 E-6 E-10 E-11", "White Field": "E-4 E-7 E-12"},
    },
}
CIRCLE_ZONE = {"South": "BMAZ (South)", "West": "BMAZ (South)", "North": "BMAZ (North)", "East": "BMAZ (North)"}
# the xlsx spells a few divisions differently from the Zones page
DIV_NAME = {"Jalahalli": "Jaalahalli", "Hebbal": "Hebbala", "R.R Nagar": "Rajarajeshwarinagar",
            "Rajaji Nagar": "Rajajinagar", "Shivaji Nagar": "Shivajinagar", "Indira Nagar": "Indiranagar",
            "Whitefield": "White Field", "Vidhana Soudha": "Vidhanasoudha"}


# unit names whose cell text was wrapped mid-word in the sheet, rejoined
UNIT_FIX = {
    "BHARATIN AGAR": "BHARATI NAGAR", "BHATTARAHA LLI": "BHATTARAHALLI", "BYATARAYANAP URA": "BYATARAYANAPURA",
    "CHANNAKESHAVN AGAR": "CHANNAKESHAVA NAGAR", "DODDABIDRAKAL LU": "DODDABIDRAKALLU", "GOVINDAPUR A": "GOVINDAPURA",
    "HANUMANTH N AGAR": "HANUMANTH NAGAR", "HANUMANTHNA GAR": "HANUMANTHANAGAR", "KAGGADASPU RA": "KAGGADASPURA",
    "LINGARAJAPU RA": "LINGARAJAPURA", "MAHADEVAPU RA": "MAHADEVAPURA", "PAPAREDDYPALY A": "PAPAREDDYPALYA",
    "RAJARAJESHWAR I NAGAR": "RAJARAJESHWARI NAGAR", "RAMAMURTH Y NAGAR": "RAMAMURTHY NAGAR",
    "SAMPANGIRAMAN AGAR": "SAMPANGIRAMANAGAR", "SOURASTRAPE T": "SOURASTRAPET", "TALAGHATTAPUR A": "TALAGHATTAPURA",
    "VENKATESHP URA": "VENKATESHPURA", "RAJAJINAGAR2N D BLOCK": "RAJAJINAGAR 2ND BLOCK",
    "YALAHANKA NEW TO": "YELAHANKA NEW TOWN", "YALAHANKA OLD TO": "YELAHANKA OLD TOWN", "KEMPEGOWDA NAGA": "KEMPEGOWDA NAGAR",
    "KAVAL BYRASANDR": "KAVAL BYRASANDRA", "PALACE GUTTAHALL": "PALACE GUTTAHALLI", "SOLADEVANAHALL": "SOLADEVANAHALLI",
    "MURGESH PAKLYA": "MURGESH PALYA", "BANASANKARAI 2ND STAGE": "BANASHANKARI 2ND STAGE", "MARATHALLI": "MARATHAHALLI",
}


def _title(s: str) -> str:
    return " ".join(w.capitalize() if w.isupper() and len(w) > 3 else w for w in s.split())


def _station(s: str) -> str:
    s = s.strip()
    if s.startswith("247 / "):
        s = "24x7 " + s[6:]
    return s


def bescom() -> dict:
    chunks = []
    for zone, circles in ZONES.items():
        for circle, divs in circles.items():
            for div, sds in divs.items():
                cid = f"bescom_blr_div_{div.lower().replace(' ', '_')}"
                chunks.append({
                    "id": cid, "parent_section_id": None, "section_ref": f"{div} Division",
                    "heading": f"{zone} zone, {circle} Circle",
                    "content": (f"BESCOM {div} Division is in the {circle} Circle of the {zone} zone. "
                                f"Its sub-divisions are {', '.join(sds.split())}."),
                })
    seen = {}
    for part in ("bescom_om_units_part1.psv", "bescom_om_units_part2.psv"):
        for line in (SRC / part).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            circle, div, sd, unit, station, areas = line.split("|", 5)
            div = DIV_NAME.get(div, div)
            unit = UNIT_FIX.get(unit, unit)
            unit_name = _title(unit)
            base = f"bescom_blr_om_{sd.lower().replace('-', '')}_{unit.lower().replace(' ', '_').replace('.', '')}"
            n = seen.get(base, 0)
            seen[base] = n + 1
            cid = base if n == 0 else f"{base}_{n + 1}"
            station = _station(station)
            text = (f"BESCOM O&M Unit {unit_name} (Sub-division {sd}, {div} Division, Bengaluru {circle} Circle, "
                    f"{CIRCLE_ZONE[circle]} zone) serves these areas: {areas.strip()}."
                    + (f" Service station number: {station}." if station else ""))
            chunks.append({"id": cid, "parent_section_id": f"bescom_blr_div_{div.lower().replace(' ', '_')}",
                           "section_ref": f"O&M Unit {unit_name}, Sub-division {sd}", "heading": f"{div} Division",
                           "content": text})
    return {
        "id": "bescom_blr_offices", "title": "BESCOM Bengaluru Urban offices and the areas they serve",
        "issuing_authority": "Bengaluru Electricity Supply Company Limited (BESCOM)", "jurisdiction": "karnataka",
        "department": "electricity", "effective_from": "2025-09-11", "effective_until": None,
        "source_url": "https://bescom.karnataka.gov.in/92/zones/en", "verified_at": VERIFIED,
        "source_note": ("BESCOM Zones page and the 'Field Officers Contact Details' sheet for Bengaluru Urban "
                        "(uploads/media_to_upload1757575623.xlsx). Office structure, service-station numbers and "
                        "areas only; officers' names and personal numbers left out; long area lists shortened; unit names wrapped mid-word in the sheet rejoined."),
        "chunks": chunks,
    }


RATION = [
    ("BANGALORE EAST(IRA)", "Deputy Director, Food, Civil Supplies and Consumer Affairs, Bengaluru East Zone (city ration area)",
     "ನಂ-3,ಸೆಂಟ್.ಜಾನ್ಸ್ ರಸ್ತೆ,ಬೆಂಗಳೂರು-560042", "080-25360750"),
    ("BANGALORE NORTH(IRA)", "Deputy Director, Food, Civil Supplies and Consumer Affairs, Bengaluru North Zone (city ration area)",
     "ಉಪನಿರ್ದೇಶಕರ ಕಛೇರಿ, ಉತ್ತರ ವಲಯ ನಂ 2, 11ನೇ ಸಿ ಅಡ್ಡರಸ್ತೆ, ವ್ಯಯಾಲಿಕಾವಲ್, ಮಲ್ಲೇಶ್ವರಂ, ಬೆಂಗಳೂರು-560003", "080-23445702"),
    ("BANGALORE SOUTH(IRA)", "Deputy Director, Food, Civil Supplies and Consumer Affairs, Bengaluru South Zone (city ration area)",
     "ಉಪನಿರ್ದೇಶಕರ ಕಚೇರಿ, ಆಹಾರ ನಾಗರಿಕ ಸರಬರಾಜು ಮತ್ತು ಗ್ರಾಹಕ ವ್ಯವಹಾರಗಳ ಇಲಾಖೆ , ದಕ್ಷಿಣ ವಲಯ, ಬಿ.ಬಿ.ಎಂ.ಪಿ. ಬಿಲ್ಡಿಂಗ್, ಎನ್.ಆರ್.ಕಾಲೋನಿ, ಬೆಂಗಳೂರು-560019",
     "080-26613531"),
    ("BANGALORE WEST(IRA)", "Deputy Director, Food, Civil Supplies and Consumer Affairs, Bengaluru West Zone (city ration area)",
     "ಉಪನಿರ್ದೇಶಕರ ಕಛೇರಿ, ಆಹಾರ ನಾಗರಿಕ ಸರಬರಾಜು ಮತ್ತು ಗ್ರಾಹಕರ ವ್ಯವಹಾರಗಳ ಇಲಾಖೆ. ಪಶ್ಚಿಮ ವಲಯ ಸಹಕಾರಿ ಭವನ ಬಾಷ್ಯಂ ವೃತ್ತ ರಾಜಾಜಿನಗರ ಬೆಂಗಳೂರು-560010",
     "080-23153259"),
    ("ANEKAL", "Tahsildar office (food section), Anekal taluk, Bengaluru Urban district",
     "ತಹಶೀಲ್ದಾರ್ ಕಚೇರಿ, ಥಳಿ ರಸ್ತೆ, ಆನೇಕಲ್ ತಾಲ್ಲೂಕು, ಆನೇಕಲ್-562106. ಬೆಂಗಳೂರು ನಗರ ಜಿಲ್ಲೆ", "080-27841840"),
    ("BENGALURU EAST", "Tahsildar office (food section), Bengaluru East taluk, Bengaluru Urban district",
     "ತಹಶೀಲ್ದಾರ್ ಕಚೇರಿ, ಬೆಂಗಳೂರು ಪೂರ್ವ ತಾಲ್ಲೂಕು, ಡಿಸೇಲ್ ಲೋಕೋ ಶೆಡ್ ರಸ್ತೆ, ಕೃಷ್ಣರಾಜಪುರ, ಬೆಂಗಳೂರು ನಗರ ಜಿಲ್ಲೆ, ಬೆಂಗಳೂರು-560036.", "080-25611800"),
    ("BENGALURU NORTH", "Tahsildar office (food section), Bengaluru North taluk, Bengaluru Urban district",
     "ತಾಲ್ಲೂಕು ಕಚೇರಿ, ಬೆಂಗಳೂರು ಉತ್ತರ ಪ್ರದೇಶ ಕಂದಾಯ ಭವನ, ಬೆಂಗಳೂರು -560009", None),
    ("BENGALURU SOUTH", "Tahsildar office (food section), Bengaluru South taluk, Bengaluru Urban district",
     "ತಹಶೀಲ್ದಾರ್ ಕಚೇರಿ, ಬೆಂಗಳೂರು ದಕ್ಷಿಣ ತಾಲ್ಲೂಕು, ಕಂದಾಯ ಭವನ, ಕೆಂಪೇಗೌಡ ರಸ್ತೆ, ಬೆಂಗಳೂರು ನಗರ ಜಿಲ್ಲೆ, ಬೆಂಗಳೂರು-560009.", "080-22118431"),
    ("YELAHANKA", "Tahsildar office (food section), Yelahanka taluk, Bengaluru Urban district",
     "ತಹಶೀಲ್ದಾರ್ ತಾಲ್ಲೂಕ್ ಕಛೇರಿ,ಯಲಹಂಕ", None),
]


def ration() -> dict:
    chunks = []
    for key, name, addr, phone in RATION:
        cid = "pds_blr_" + key.lower().replace("(ira)", "_ira").replace(" ", "_").strip("_")
        chunks.append({
            "id": cid, "parent_section_id": None, "section_ref": f"Food office: {key.title().replace('(Ira)', '(IRA)')}",
            "heading": name,
            "content": (f"{name}. Listed by the Food, Civil Supplies and Consumer Affairs Department for "
                        f"{key.title().replace('(Ira)', '(IRA)')}. Office address: {addr}"
                        + (f" Phone: {phone}." if phone else "")),
        })
    chunks.append({
        "id": "pds_blr_which_office", "parent_section_id": None, "section_ref": "Bengaluru food offices: which one",
        "heading": "City ration area (IRA) zones and Bengaluru Urban taluks",
        "content": ("The department lists four Deputy Director offices for the Bengaluru city ration area (IRA): East, "
                    "North, South and West zones, and Tahsildar offices for the Bengaluru Urban taluks Anekal, "
                    "Bengaluru East, Bengaluru North, Bengaluru South and Yelahanka. Its office list does not say which "
                    "locality falls in which zone: the zone or taluk is printed on the ration card, and the state "
                    "helpline 1967 can confirm it."),
    })
    return {
        "id": "pds_blr_offices", "title": "Food & Civil Supplies offices for Bengaluru (city zones and Bengaluru Urban taluks)",
        "issuing_authority": "Department of Food, Civil Supplies and Consumer Affairs, Government of Karnataka",
        "jurisdiction": "karnataka", "department": "ration", "effective_from": "2026-12-11", "effective_until": None,
        "source_url": "https://ahara.karnataka.gov.in/Home/Offices", "verified_at": VERIFIED,
        "source_note": ("'Offices' page, Food Inspector list, districts Bangalore East/North/South/West and Bengaluru "
                        "(Urban). Office addresses and office phones only; names and mobiles left out. The "
                        "last chunk is Steno's own note on what the list does not say."),
        "chunks": chunks,
    }


if __name__ == "__main__":
    for doc in (bescom(), ration()):
        p = ROOT / "corpus" / f"{doc['id']}.json"
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(p.name, len(doc["chunks"]), "chunks")
