"""Scrape the public parts of the GBA (ex-BBMP) e-Aasthi / e-Khata portal into corpus files.

Only public, unauthenticated, CAPTCHA-free resources are fetched:
  * the citizen web-app bundle (it ships the official FAQs, document checklists and service list as i18n text)
  * /v1/public/officer-contacts, /v1/public/pendency-report/*, /v1/master/wards, /v1/master/identifier-types
Anything behind login, OTP or CAPTCHA (property search, registrability check, khata download) is NOT touched.

Usage:
  python corpus/tools/scrape_ekhata.py fetch     # download raw files into corpus/sources/ekhata/raw (needs internet)
  python corpus/tools/scrape_ekhata.py build     # parse raw files into corpus/ekhata_*.json (offline)
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "sources" / "ekhata" / "raw"
SITE = "https://gbaeaasthi.karnataka.gov.in"
API = SITE + "/service/api"
UA = {"User-Agent": "Mozilla/5.0 (StenoCivicResearch; contact via github.com/AdityaPetkar2024/steno)",
      "Accept": "application/json, text/html, */*"}
PUBLIC = ["v1/public/officer-contacts", "v1/public/pendency-report/jurisdictions",
          "v1/public/pendency-report/summary", "v1/master/wards", "v1/master/identifier-types"]


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def fetch() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    index = _get(SITE + "/").decode("utf-8", "ignore")
    (RAW / "gba_index.html").write_text(index, encoding="utf-8")
    js = re.search(r'src="(/assets/index-[^"]+\.js)"', index)
    if js:
        (RAW / "gba_index.js").write_bytes(_get(SITE + js.group(1)))
        print("bundle", js.group(1))
    for p in PUBLIC:
        out = RAW / ("api_" + p.replace("/", "_") + ".json")
        try:
            out.write_bytes(_get(f"{API}/{p}"))
            print("ok", p)
        except Exception as e:  # noqa: BLE001 - report and continue; a public endpoint can be down
            print("skip", p, e)
        time.sleep(1.0)  # be polite to a government server


# ---------------------------------------------------------------- bundle parsing
def _object_at(s: str, pos: int) -> tuple[int, int]:
    """The JS object literal that contains position `pos` (string-aware brace matching).

    A '{' inside a string value (e.g. "{{seconds}}") is not an object start, so candidates are tried
    from nearest to farthest until one is a real object (preceded by = : ( , [) that encloses `pos`."""
    st = pos
    while True:
        st = s.rfind("{", 0, st)
        if st < 0:
            raise ValueError("no enclosing object")
        if s[st - 1] not in "=:(,[" or s[st - 1: st + 1] == "{{":
            continue
        end = _match(s, st)
        if end > pos:
            return st, end


def _match(s: str, st: int) -> int:
    i, depth, q = st, 0, None
    while i < len(s):
        ch = s[i]
        if q:
            if ch == "\\":
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in "\"'`":
            q = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return -1


def _pairs(body: str) -> dict[str, str]:
    out = {}
    for k, v in re.findall(r'([A-Za-z0-9_]+):"((?:[^"\\]|\\.)*)"', body):
        out.setdefault(k, json.loads('"' + v + '"'))
    return out


def _namespace(s: str, anchor: str) -> dict[str, str]:
    p = s.find(anchor)
    if p < 0:
        return {}
    a, b = _object_at(s, p)
    return _pairs(s[a:b])


def _faq_component(s: str) -> str:
    """Source of the FAQ page component (the part that orders the questions)."""
    m = re.search(r'question:t\("citizenFAQs\.', s)
    st = s.rfind("=()=>{", 0, m.start())
    end = s.find('"citizenFAQs.latestFaqs"', m.start())
    return s[st: end if end > 0 else m.start() + 400000]


_KN = re.compile(r"[\u0C80-\u0CFF]")


def _ns_objects(s: str, comp: str) -> tuple[dict, dict]:
    """English and Kannada string tables for every i18n namespace the FAQ page uses (citizenFAQs, newkhataFaqs, ...)."""
    en, kn = {}, {}
    for ns in sorted(set(re.findall(r't\("([A-Za-z0-9_]+)\.[A-Za-z0-9_]+"\)', comp))):
        keys = re.findall(rf't\("{ns}\.([A-Za-z0-9_]+)"\)', comp)
        e_tab, k_tab = {}, {}
        # long, specific keys are unlikely to collide with another namespace; try several in case one is unused
        for probe in sorted(set(keys), key=len, reverse=True)[:12]:
            for m in re.finditer(rf'[{{,]{probe}:"((?:[^"\\]|\\.)*)"', s):
                a, b = _object_at(s, m.start() + 1)
                tab = _pairs(s[a:b])
                if len(tab) < 20:
                    continue
                kn_share = sum(bool(_KN.search(v)) for v in tab.values()) / len(tab)
                target = k_tab if kn_share > 0.3 else e_tab
                if not target:
                    target.update(tab)
            if e_tab and k_tab:
                break
        en[ns], kn[ns] = e_tab, k_tab
    return en, kn


def build_faqs(s: str) -> list[dict]:
    comp = _faq_component(s)
    EN, KN = _ns_objects(s, comp)
    look = lambda tabs, ref: tabs.get(ref.split(".")[0], {}).get(ref.split(".", 1)[1], "")  # noqa: E731
    # categories: ekhata:[...], newKhata:[...], bulkKhata:[...], bToA:[...]
    faqs: list[dict] = []
    cat_pos = [(m.start(), m.group(1)) for m in re.finditer(r'\b([A-Za-z]+):\[\{question', comp)]
    qs = list(re.finditer(r'question:t\("(citizenFAQs\.[A-Za-z0-9_]+)"\)', comp))
    for i, q in enumerate(qs):
        seg = comp[q.end(): qs[i + 1].start() if i + 1 < len(qs) else len(comp)]
        seg = seg.split("citizenFAQs.faqsOnEkhataNewKhata")[0]  # the last answer runs into the page heading
        keys = re.findall(r't\("([A-Za-z0-9_]+\.[A-Za-z0-9_]+)"\)', seg)
        cat = next((c for p, c in reversed(cat_pos) if p < q.start()), "ekhata")
        media = re.findall(r'src:"(/media/[^"]+)"', seg)
        ans_en = " ".join(look(EN, k) for k in keys).strip()
        ans_kn = " ".join(look(KN, k) for k in keys).strip()
        faqs.append({"id": f"ekhata_faq_{i + 1:03d}", "category": cat, "question_key": q.group(1),
                     "question": {"en": look(EN, q.group(1)), "kn": look(KN, q.group(1))},
                     "answer": {"en": re.sub(r"\s+", " ", ans_en), "kn": re.sub(r"\s+", " ", ans_kn)},
                     "media": [SITE + m for m in media]})
    return [f for f in faqs if f["question"]["en"] and f["answer"]["en"]]


def build_services(s: str) -> list[dict]:
    out, seen = [], set()
    for m in re.finditer(r'\{id:"([A-Za-z0-9]+)",title:t\("services\.\1","([^"]+)"\),description:t\("services\.desc\.\1","([^"]*)"\)'
                         r'(?:,icon:[^,]+)?(?:,color:"[^"]*")?,link:"([^"]+)"(?:,group:"([^"]+)")?', s):
        if m.group(1) in seen:
            continue
        seen.add(m.group(1))
        out.append({"id": m.group(1), "title": m.group(2), "description": m.group(3),
                    "url": m.group(4) if m.group(4).startswith("http") else SITE + m.group(4), "group": m.group(5)})
    return out


def build_doc_checklist(s: str) -> dict:
    en = _namespace(s, 'requiredDocumentsForFinalEkhata:"Required')
    keys = [k for k in en if k.startswith("doc")] + ["draftEkhataHasBeenIssued", "citizenCanFileObjectionNot",
                                                     "loginUsingMobileOtpTo"]
    return {k: en[k] for k in keys if k in en}


def build() -> None:
    s = (RAW / "gba_index.js").read_text(encoding="utf-8", errors="ignore")
    today = date.today().isoformat()
    out_dir = ROOT / "sources" / "ekhata"
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {"source": SITE, "retrieved": today, "publisher": "Bengaluru City Corporations / Greater Bengaluru Authority"}
    faqs = build_faqs(s)
    docs_chk = build_doc_checklist(s)
    services = build_services(s)
    (out_dir / "ekhata_faqs_raw.json").write_text(json.dumps({**meta, "faqs": faqs}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "ekhata_services_raw.json").write_text(
        json.dumps({**meta, "services": services, "final_ekhata_documents": docs_chk}, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    def load(name):
        p = RAW / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    contacts = load("api_v1_public_officer-contacts.json") or {}
    wards = load("api_v1_master_wards.json") or []
    id_types = load("api_v1_master_identifier-types.json")
    pend = load("api_v1_public_pendency-report_summary.json")
    (out_dir / "ekhata_offices_raw.json").write_text(
        json.dumps({**meta, "helpline": "9480683695", "officer_contacts": contacts, "wards": wards, "identifier_types": id_types},
                   ensure_ascii=False, indent=1), encoding="utf-8"
    )
    if pend:
        (out_dir / "ekhata_pendency_snapshot.json").write_text(json.dumps(pend, ensure_ascii=False, indent=1), encoding="utf-8")

    # 1. Build RAG-schema corpus/gba_ekhata_faqs.json
    cat_labels = {"ekhata": "e-Khata", "newKhata": "New Khata", "bulkKhata": "Bulk Khata", "bToA": "B-to-A Khata Conversion", "other": "General FAQ"}
    faq_chunks = []
    if docs_chk:
        req_items = [v for k, v in docs_chk.items() if k.startswith("doc")]
        guidelines = [docs_chk[k] for k in ("draftEkhataHasBeenIssued", "loginUsingMobileOtpTo", "citizenCanFileObjectionNot") if k in docs_chk]
        faq_chunks.append({
            "id": "gba_ekhata_doc_checklist",
            "parent_section_id": None,
            "section_ref": "Final e-Khata Checklist",
            "heading": "Required Documents and Guidelines for Final e-Khata Online",
            "content": "Required documents for Final e-Khata online on GBA e-Aasthi: " + "; ".join(req_items) + ". Guidelines: " + " ".join(guidelines),
        })
    for idx, f in enumerate(faqs, 1):
        q_en = re.sub(r"^\d+\.\s*", "", f["question"]["en"]).strip()
        cat_name = cat_labels.get(f["category"], "e-Khata")
        faq_chunks.append({
            "id": f"gba_{f['id']}",
            "parent_section_id": None,
            "section_ref": f"GBA {cat_name} FAQ {idx}",
            "heading": q_en[:160],
            "content": f"Question: {q_en}\nOfficial Answer: {f['answer']['en']}",
        })
    faq_corpus = {
        "id": "gba_ekhata_faqs_2025",
        "title": "GBA / BBMP e-Aasthi 2.0 Official e-Khata FAQs & Guidelines",
        "issuing_authority": "Greater Bengaluru Authority (GBA) / Bengaluru City Corporations",
        "jurisdiction": "karnataka",
        "department": "khata",
        "effective_from": "2025-01-01",
        "effective_until": None,
        "source_url": f"{SITE}/citizen/faqs",
        "verified_at": today,
        "chunks": faq_chunks,
    }
    (ROOT / "gba_ekhata_faqs.json").write_text(json.dumps(faq_corpus, ensure_ascii=False, indent=1), encoding="utf-8")

    # 2. Build RAG-schema corpus/gba_ekhata_offices.json
    off_chunks = [{
        "id": "gba_ekhata_helpline",
        "parent_section_id": None,
        "section_ref": "GBA e-Khata Helpline & Head Office",
        "heading": "GBA e-Khata Helpline, Email and Revenue Head Office",
        "content": ("GBA (Greater Bengaluru Authority / erstwhile BBMP) e-Khata official helpline number is 9480683695. "
                    "Head office: Joint Commissioner of Revenue, NR Square, Bengaluru City Corporations, Bengaluru. "
                    "Official email: dcrev@bbmp.gov.in. Portal: https://gbaeaasthi.karnataka.gov.in."),
    }]
    for ci, corp in enumerate(contacts.get("corporations") or [], 1):
        cname = corp.get("corporation", f"Corporation {ci}")
        lines = []
        for o in corp.get("officers") or []:
            z = f" ({o['zone']})" if o.get("zone") else ""
            ph = f", Phone: {o['phone']}" if o.get("phone") else ""
            em = f", Email: {o['email']}" if o.get("email") else ""
            lines.append(f"{o.get('designation')}{z}: {o.get('name', '')}{ph}{em}")
        if lines:
            slug = re.sub(r"[^a-z0-9]+", "_", cname.lower()).strip("_")
            off_chunks.append({
                "id": f"gba_corp_{slug}",
                "parent_section_id": None,
                "section_ref": f"GBA Revenue Officers: {cname.title()}",
                "heading": f"Revenue & Zonal Officers for {cname.title()}",
                "content": f"{cname.title()} official revenue and zonal contacts for e-Khata: " + "; ".join(lines) + ".",
            })
    by_aro: dict[str, list[dict]] = {}
    for w in wards:
        key = f"{w.get('zoneName', 'Bengaluru')} | ARO {w.get('aroName', '')}".strip()
        by_aro.setdefault(key, []).append(w)
    for ai, (key, ws) in enumerate(sorted(by_aro.items()), 1):
        zname = ws[0].get("zoneName", "")
        aname = ws[0].get("aroName", "")
        wnames = ", ".join(f"Ward {w.get('wardNumber')} ({w.get('wardName')})" for w in ws)
        slug = re.sub(r"[^a-z0-9]+", "_", f"{zname}_{aname}".lower()).strip("_")
        off_chunks.append({
            "id": f"gba_aro_{ai}_{slug}",
            "parent_section_id": None,
            "section_ref": f"ARO Office: {aname} ({zname} Zone)",
            "heading": f"Assistant Revenue Officer (ARO) {aname}, {zname} Zone",
            "content": f"Assistant Revenue Officer (ARO) office {aname} in {zname} Zone serves the following GBA/BBMP wards for e-Khata and property tax: {wnames}.",
        })
    off_corpus = {
        "id": "gba_ekhata_offices",
        "title": "GBA / BBMP e-Khata Helpline, City Corporations & ARO Ward Directory",
        "issuing_authority": "Greater Bengaluru Authority (GBA) / Bengaluru City Corporations",
        "jurisdiction": "karnataka",
        "department": "khata",
        "effective_from": today,
        "effective_until": None,
        "source_url": f"{SITE}/citizen/officer-contacts",
        "verified_at": today,
        "chunks": off_chunks,
    }
    (ROOT / "gba_ekhata_offices.json").write_text(json.dumps(off_corpus, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"faqs={len(faq_chunks)} office_chunks={len(off_chunks)} services={len(services)} wards={len(wards)}")


if __name__ == "__main__":
    {"fetch": fetch, "build": build}.get(sys.argv[1] if len(sys.argv) > 1 else "build", build)()
