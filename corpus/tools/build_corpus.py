"""Build corpus/*.json from the official source texts in corpus/sources/ (pdftotext -layout output).

Every chunk's `content` is the official text as printed, with only page furniture removed and line wraps
joined. Run: python corpus/tools/build_corpus.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from parse_statute import clean_lines, join, split_sections, split_subsections  # noqa: E402

SRC = HERE.parent / "sources"
OUT = HERE.parent
VERIFIED = "2026-12-10"


def norm_ws(s: str) -> str:
    s = re.sub(r"\s*\n\s*", " ", s)
    return re.sub(r"[ \t]{2,}", " ", s).strip()


def write(doc: dict, chunks: list[dict]):
    ids = [c["id"] for c in chunks]
    assert len(ids) == len(set(ids)), f"dup ids in {doc['id']}"
    (OUT / f"{doc['id']}.json").write_text(json.dumps({**doc, "chunks": chunks}, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    print(f"{doc['id']}: {len(chunks)} chunks")


def statute_chunks(doc_id, secs, wanted, ref_word="Section", sub_word="sub-section"):
    chunks = []
    for n in wanted:
        s = secs[n]
        parent = f"{doc_id}_s{n}"
        subs = split_subsections(s["body"])
        if len(subs) <= 1:
            chunks.append({"id": parent, "section_ref": f"{ref_word} {n}", "heading": s["heading"],
                           "content": norm_ws(s["body"])})
            continue
        for k, text in subs:
            cid = f"{parent}_{k}" if k else f"{parent}_intro"
            chunks.append({"id": cid, "parent_section_id": parent,
                           "section_ref": f"{ref_word} {n}({k})" if k else f"{ref_word} {n}",
                           "heading": s["heading"], "content": norm_ws(text)})
    return chunks


# ---------------------------------------------------------------- Electricity Act, 2003 (CERC consolidated)
def electricity_act():
    t = (SRC / "ea.txt").read_text()
    txt = join(clean_lines(t, [r"The Electricity Act, 2003"]))
    secs = split_sections(txt, r"^\d*\[?Section (?P<num>\d+[A-Z]?)\s*[.:]\s*(?P<heading>\([^)]*\))")
    wanted = ["42", "43", "45", "50", "55", "56", "57", "126", "127"]
    for w in wanted:
        assert w in secs, w
    write({"id": "elec_act_2003", "title": "The Electricity Act, 2003", "issuing_authority": "Parliament of India",
           "jurisdiction": "india", "department": "electricity", "effective_from": "2003-06-10",
           "effective_until": None, "source_url": "https://cercind.gov.in/act/Act-with-amendment.pdf",
           "verified_at": VERIFIED,
           "source_note": "CERC consolidated text with amendments"}, statute_chunks("elec_act_2003", secs, wanted))


# ---------------------------------------------------------------- Electricity (Rights of Consumers) Rules, 2020
def consumer_rules():
    t = (SRC / "rc_raw.txt").read_text()
    start = t.find("1. Short title and commencement")
    start = t.rfind("\n", 0, start if start > 0 else 0)
    lines = clean_lines(t, [r".*THE GAZETTE OF INDIA : EXTRAORDINARY.*", r".*भारत का राजपत्र.*"])
    txt = join(lines, break_re=r"(\d+\.\s+[A-Z][A-Za-z ,()/&-]{3,90}?\s*[.–-]+)|(\(\d+\)\s)")
    i = txt.find("Short title and commencement.- (1)")
    txt = txt[txt.rfind("\n", 0, i):]
    secs = split_sections(txt, r"^\s*(?P<num>\d+)\.\s+(?P<heading>[A-Z][A-Za-z ,()/&-]{3,90}?)\s*[.–-]+\s*(?=\(|[A-Z])")
    wanted = [n for n in ["4", "5", "6", "9", "13", "14", "15"] if n in secs]
    chunks = []
    for n in wanted:
        s = secs[n]
        parent = f"elec_consumer_rules_2020_r{n}"
        for k, text in split_subsections(s["body"]):
            cid = f"{parent}_{k}" if k else f"{parent}_intro"
            chunks.append({"id": cid, "parent_section_id": parent, "section_ref": f"Rule {n}({k})" if k else f"Rule {n}",
                           "heading": s["heading"], "content": norm_ws(text)})
    write({"id": "elec_consumer_rules_2020", "title": "Electricity (Rights of Consumers) Rules, 2020",
           "issuing_authority": "Ministry of Power, Government of India", "jurisdiction": "india",
           "department": "electricity", "effective_from": "2020-12-31", "effective_until": None,
           "source_url": "https://merc.gov.in/wp-content/uploads/2022/07/1.-Gazette_Electricity-Rights-of-Consumers-Rules-2020-1.pdf",
           "verified_at": VERIFIED, "source_note": "Gazette of India Extraordinary, 31 Dec 2020 (copy hosted by MERC)"},
          chunks)


# ---------------------------------------------------------------- KERC clause-numbered regulations
def clause_chunks(doc_id, text, clause_re=r"^(\d+\.\d+)\.?\s+(.*)$", parent_re=r"^(\d+)\.?\s+([A-Z][^.]{3,90})$",
                  keep=None, ref_word="Regulation"):
    chunks, cur, parent = [], None, (None, None)
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            if cur:
                cur["lines"].append("")
            continue
        m = re.match(clause_re, s)
        p = re.match(parent_re, s)
        if m:
            cur = {"num": m.group(1), "parent": parent, "lines": [m.group(2)]}
            chunks.append(cur)
        elif p and not m:
            parent = (p.group(1), p.group(2).strip(" .:"))
            cur = None
        elif cur:
            cur["lines"].append(s)
    out = []
    for c in chunks:
        if keep and c["num"] not in keep:
            continue
        body = norm_ws(join(c["lines"]))
        out.append({"id": f"{doc_id}_{c['num'].replace('.', '_')}", "parent_section_id": f"{doc_id}_{c['parent'][0]}",
                    "section_ref": f"{ref_word} {c['num']}", "heading": c["parent"][1], "content": body})
    return out


def kerc_cgrf():
    t = (SRC / "cgrf.txt").read_text()
    t = t[t.find("REGULATIONS RELATING TO CONSUMER GRIEVANCE"):t.find("Annexure:\nForm A")]
    t = "\n".join(l for l in clean_lines(t, []))
    keep = {"5.3", "6.1", "6.2", "7.1", "7.2", "7.4", "7.5", "7.7", "9.1", "9.3", "21.2", "21.3", "22.1", "22.3",
            "22.8", "23.1"}
    chunks = clause_chunks("kerc_cgrf_2004", t, keep=keep)
    for c in chunks:
        if c["section_ref"] == "Regulation 6.1":
            c["superseded_by"] = "kerc_cgrf_amd3_2025_6_1"
    write({"id": "kerc_cgrf_2004", "title": "KERC (Consumer Grievance Redressal Forum and Ombudsman) Regulations, 2004",
           "issuing_authority": "Karnataka Electricity Regulatory Commission", "jurisdiction": "karnataka",
           "department": "electricity", "effective_from": "2004-06-10", "effective_until": None,
           "source_url": "https://kerc.karnataka.gov.in/storage/pdf-files/GRIEVANCE-REDRESSAL-COMMISSION.pdf",
           "verified_at": VERIFIED,
           "source_note": "Principal Regulations. Amended 2007, 2013 and 2025; only the 2025 (Third Amendment) "
                          "clauses below are ingested so far. Regulation 6.1 is superseded by the 2025 amendment."},
          [c for c in chunks if c["section_ref"] != "Regulation 6.1"])


def kerc_cgrf_amd3():
    # Two-column amendment table: the amended text (Column 4) is transcribed exactly as printed.
    chunks = [
        {"id": "kerc_cgrf_amd3_2025_3_2_1", "parent_section_id": "kerc_cgrf_amd3_2025_3", "section_ref": "Regulation 3.2.1",
         "heading": "Corporate level Consumer Grievance Redressal Forum (inserted 2025)",
         "content": ("a. Every Distribution Licensee in addition to existing district level Forums, shall establish a "
                     "Forum called “Consumer Grievance Redressal Forum “at corporate level. "
                     "c. The Distribution Licensee shall facilitate/create digital interface and auto escalation of "
                     "the complaint to Consumer Grievance Redressal Forum at Corporate level, if the grievances of the "
                     "consumer are not redressed in his favour or grievances not resolved within a period of Sixty (60) "
                     "days from the date of admission of the complaint, at the District level CGRF. The CGRF at "
                     "Corporate level shall resolve such grievances within a maximum period of Thirty (30) days from "
                     "the date of receipt of a complaint. The procedure specified for CGRF revenue District shall be "
                     "followed mutatis mutandis, for resolution of the grievances at corporate level CGRF.")},
        {"id": "kerc_cgrf_amd3_2025_6_1", "parent_section_id": "kerc_cgrf_amd3_2025_6", "section_ref": "Regulation 6.1",
         "heading": "Procedure for Grievance Redressal and lodging complaints (substituted 2025)",
         "content": ("In the event of a complaint not being redressed satisfactorily as provided in the KERC (Rights of "
                     "Consumers Relating to Supply of Electricity, Standards of Performance (SoP) and allied matters) "
                     "Regulations, 2022 and amendments thereof, the complainant may submit his grievance to the "
                     "district level Forum within THREE (3) months from the date on which his grievance should have "
                     "been redressed. Provided that the Forum may for sufficient cause condone the delay in filing "
                     "the complaint.")},
    ]
    # Check: >= 95% of the transcribed 3-word windows occur in the right-hand column of the source table.
    raw = (SRC / "amd3.txt").read_text().splitlines()
    col = " || ".join(norm_ws(" ".join(l[k:] for l in raw)) for k in range(36, 72, 2))
    for c in chunks:
        w = c["content"].split()
        grams = [" ".join(w[i:i + 3]) for i in range(len(w) - 2)]
        hit = sum(g in col for g in grams) / len(grams)
        assert hit >= 0.95, (c["id"], hit, [g for g in grams if g not in col][:10])
    write({"id": "kerc_cgrf_amd3_2025",
           "title": "KERC (Consumer Grievance Redressal Forum and Ombudsman) (Third Amendment) Regulations, 2025",
           "issuing_authority": "Karnataka Electricity Regulatory Commission", "jurisdiction": "karnataka",
           "department": "electricity", "effective_from": "2025-05-23", "effective_until": None,
           "source_url": "https://kerc.karnataka.gov.in/uploads/media_to_upload1748239960.pdf",
           "verified_at": VERIFIED, "source_note": "Notification No. KERC/DDD/CGRF/1254/2025-26/209 dated 20.05.2025"},
          chunks)


def kerc_supply_code():
    t = (SRC / "cos.txt").read_text()
    a = t.find("2. Definitions\n\n2.1 “Act” means The Electricity Act")
    a = a if a > 0 else t.find("2.1 “Act” means The Electricity Act")
    b = t.find("5. Action for Tampering", a)
    seg = "\n".join(clean_lines(t[a:b], [r"Conditions of Supply of Electricity\s+\d+\s+\S+"]))
    keep = {"2.5", "2.11", "4.5", "4.6", "4.7", "4.8", "4.10", "4.13", "4.14", "4.16", "4.18", "4.22", "4.23"}
    chunks = clause_chunks("kerc_supply_code_2004", seg, parent_re=r"^(\d+)\.\s+([A-Z][^.]{3,90})$", keep=keep,
                           ref_word="Clause")
    write({"id": "kerc_supply_code_2004", "title": "KERC (Electricity Supply) Code, 2004",
           "issuing_authority": "Karnataka Electricity Regulatory Commission", "jurisdiction": "karnataka",
           "department": "electricity", "effective_from": "2005-05-12", "effective_until": None,
           "source_url": "https://kerc.karnataka.gov.in/storage/pdf-files/Regulations/ConditionsofSupplyofElectricitywithIandIIAmendments.pdf",
           "verified_at": VERIFIED, "source_note": "Annex-4 of the KERC Conditions of Supply (with I and II amendments)"},
          chunks)
    # Conditions of Supply clause 29 (bill complaints paid under protest)
    a = t.find("29.00 BILLS PAYMENT")
    b = t.find("29.04 MODE OF PAYMENT", a)
    seg = "\n".join(clean_lines(t[a:b], [r"Conditions of Supply of Electricity\s+\d+\s+\S+"]))
    body = norm_ws(join(seg.splitlines()[1:]))
    parts = re.split(r"(?=29\.0[123] )|(?=Note: 1\))", body)
    chunks = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        m = re.match(r"(29\.0\d)", p)
        num = m.group(1) if m else "29.03 Note"
        chunks.append({"id": "kerc_cos_" + num.replace(".", "_").replace(" ", "_").lower(),
                       "parent_section_id": "kerc_cos_29", "section_ref": f"Clause {num}",
                       "heading": "Bills payment / recovery of power supply charges", "content": p})
    write({"id": "kerc_cos_2006", "title": "Conditions of Supply of Electricity of Distribution Licensees in Karnataka",
           "issuing_authority": "Karnataka Electricity Regulatory Commission", "jurisdiction": "karnataka",
           "department": "electricity", "effective_from": "2006-06-17", "effective_until": None,
           "source_url": "https://kerc.karnataka.gov.in/storage/pdf-files/Regulations/ConditionsofSupplyofElectricitywithIandIIAmendments.pdf",
           "verified_at": VERIFIED, "source_note": "With I and II amendments; later amendments (to 2023) not yet ingested"},
          chunks)


# ---------------------------------------------------------------- NFSA, 2013
def strip_margins(t: str) -> str:
    out = []
    for ln in t.splitlines():
        # right-margin notes: text after a gap of 4+ spaces beyond column 75
        m = re.search(r"\S(\s{3,})\S", ln[70:])
        if m and len(ln.rstrip()) > 80:
            ln = ln[:70 + m.start() + 1]
        # left-margin notes like "10 of 1955." followed by a wide gap
        ln = re.sub(r"^\s{0,6}\S.{0,16}?\s{5,}(?=\S)", lambda mm: " " * len(mm.group(0)) if len(mm.group(0)) < 26 else mm.group(0), ln)
        if len(ln.strip()) < 32 and len(ln) - len(ln.lstrip()) > 60:
            continue  # orphan margin words
        out.append(ln)
    return "\n".join(out)


def nfsa():
    t = (SRC / "nfsa_raw.txt").read_text()  # pdftotext -raw keeps margin notes out of the body
    lines = clean_lines(t, [r".*THE GAZETTE OF INDIA EXTRAORDINARY.*", r".*\[PART II.*", r".*SEC\. 1\].*",
                            r"CHAPTER [IVX]+", r"[A-Z ,]{8,}"])
    txt = join(lines, break_re=r"(\d+\.\s(\(\d\)\s)?[A-Z])|(\(\d+\)\s)")
    secs = split_sections(txt, r"^\s*(?P<num>\d+)\.\s(?P<heading>)(?=\(\d\)|[A-Z])")
    wanted = ["3", "8", "10", "14", "15", "16"]
    for w in wanted:
        assert w in secs, w
    chunks = statute_chunks("nfsa_2013", secs, wanted)
    write({"id": "nfsa_2013", "title": "The National Food Security Act, 2013", "issuing_authority": "Parliament of India",
           "jurisdiction": "india", "department": "ration", "effective_from": "2013-07-05", "effective_until": None,
           "source_url": "https://nfsa.gov.in/portal/nfsa-act", "verified_at": VERIFIED,
           "source_note": "Gazette of India Extraordinary, Act No. 20 of 2013 (download from nfsa.gov.in)"}, chunks)


if __name__ == "__main__":
    electricity_act()
    consumer_rules()
    kerc_cgrf()
    kerc_cgrf_amd3()
    kerc_supply_code()
    nfsa()
