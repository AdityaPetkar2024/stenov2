# Steno

*From Voice to Resolution · आवाज़ से समाधान तक · ಧ್ವನಿಯಿಂದ ಪರಿಹಾರದವರೆಗೆ*

Steno is a **voice-first civic grievance super-app** for **BESCOM electricity**, **ration (PDS)**, and **GBA / BBMP property e-Khata** complaints in Karnataka, built for the Scaler × Wispr *"India Runs on Voice"* finale.

There are **no department menus to guess**. A citizen simply **speaks** their problem in Kannada, Hindi, English, Hinglish, or Kanglish. Steno automatically identifies the department and complaint type, asks one missing fact at a time, routes the formal complaint letter to the exact local office (BESCOM O&M unit, Zonal/Taluk Food Office, or GBA Ward ARO Office), and answers *"what are my rights?"* inline with **exact, word-for-word verified quotes from the law**. On the government side, officers sign into **strictly isolated department desks** and **cannot close a case without verifiable proof of what was actually done**.

## Live Civic Domains

| Domain | End-to-End Grievances Covered | Verified Laws & Official Directories Loaded |
|---|---|---|
| **⚡ Electricity (BESCOM)** | Wrong / spiked bill, power outage, illegal fuse disconnection, faulty meter, delayed new connection | Electricity Act 2003, Electricity (Rights of Consumers) Rules 2020, KERC Supply Code, Standards of Performance, CGRF Regulations (incl. 2025 Amendment), **187 BESCOM O&M units** |
| **🌾 Ration / Food Security (PDS)** | Entitled grain denied, short supply, biometric / fingerprint authentication refusal, ration card modification / cancellation | National Food Security Act (NFSA) 2013, Targeted PDS (Control) Order 2015, Aadhaar Act s.7, **Bengaluru Zonal & Taluk Food & Civil Supplies offices** |
| **🏠 Property e-Khata (GBA / BBMP)** | Final e-Khata pending past Sakala timeline, Khata transfer / mutation rejected, Draft e-Khata owner name or area mismatch, B-to-A / New Khata delay | BBMP Act 2020 (ss. 144, 149, 150, 179), Greater Bengaluru Governance Act 2024 (ss. 149, 150), Karnataka Sakala Services Act 2011, **81 official GBA e-Aasthi 2.0 FAQs & checklists**, **198 Wards → 64 ARO offices** |

## Who it is for

Working-class households, small shopkeepers, and senior citizens who speak Kannada, Hindi, or code-mixed Indian languages fluently on voice notes, but get locked out by English forms, opaque office jurisdictions, helpline queues, and ₹5,000 middlemen when hit with a wrong electricity bill, a ration refusal, or a rejected BBMP e-Khata mutation.

## What we built (beyond the APIs)

| Part | What it does |
|---|---|
| **Zero-button voice intake & router** (`engine/intake.py`, `asr_fix.py`, `classify.py`, `answers.py`) | Auto-detects the department (`electricity`, `ration`, `khata`) and complaint sub-type from natural speech without forcing department buttons. Repairs Indian ASR mishearings (*फस → फ्यूज़*), validates ID lengths (10-digit BESCOM Account ID, Ration Card No., Property ePID / Sakala ID), asks one missing slot at a time, and reads numbers back digit-by-digit for spoken confirmation. |
| **Deterministic statutory auditor** (`engine/evidence_auditor.py`) | Fixed statutory math — zero LLM arithmetic — flags violations automatically: e.g. *"bill 2.9× previous average"*, *"< 15 clear days to pay"*, *"NFSA 5 kg/person or 35 kg AAY shortfall"*, and *"e-Khata delayed past 30-day Sakala limit (accrued ₹20/day compensatory cost up to ₹500)"*. |
| **Verified geo-office router & 1:1 claim checker** (`engine/offices.py`, `drafting.py`, `claim_checker.py`, `letter_i18n.py`) | Maps Bengaluru localities and ward numbers to the exact BESCOM O&M Sub-division, Food Inspector office, or GBA Assistant Revenue Officer (ARO), compiles formal letters + PDFs in **English, Kannada, and Hindi**, and verifies 1:1 number parity so no unconfirmed digit or invented rule ever enters a filing. |
| **6-stage fail-closed Legal RAG** (`rag/`) | Cross-lingual query rewrite → Department-isolated hybrid search (dense + BM25 + multi-query RRF) → Cross-encoder / IDF reranking → Confidence abstention gate → Generation → **Deterministic quote & number verifier** (every quote must exist word-for-word in the official statute/portal text; out-of-corpus topics refuse cleanly). |
| **Legal & portal corpus** (`corpus/`, `corpus/tools/scrape_ekhata.py`) | **14 official documents / 532 verified chunks** spanning Central Acts, Karnataka State Acts, KERC regulations, TPDS Control Orders, Sakala timelines, live-scraped GBA `e-Aasthi 2.0` FAQs, and official Bengaluru office & ward directories. |
| **3-way isolated Officer Desk & Proof-of-Resolution gate** (`routers/admin.py`, `engine/closure_guard.py`, `resolution_forms.py`) | Cryptographically scoped officer logins (`electricity`, `ration`, `khata`, plus central supervisor view) — cross-department access is blocked (`403`). A 3-layer Closure Guard blocks boilerplate like *"checked and closed"* and requires issue-specific proof (meter test ref / kg supplied / signed e-Aasthi Sakala order) before notifying the citizen for spoken **Accept / Dispute**. |
| **100% offline fallbacks** | Every external service has an automatic, labelled local fallback, so the entire app and test suite run with zero API keys and zero internet. |

## Measured results

- **Offline, no paid keys:**
  - Spoken complaint type classification: **60/60** on dev, **35/36** on unseen holdout.
  - Law search: blind recall@5 **0.824**, with **5/5** out-of-scope refusals and **0** false refusals on the blind set.
  - Quote verification: **100%** of quotes verified word-for-word against official text.
- **With Cohere search and reranking:** **44 of 48** held-out statutory questions handled correctly (answered right or correctly refused).
- **Automated test suite:** **125 passing API & end-to-end tests** (including super-app auto-routing, Sakala/NFSA/BESCOM math, statutory RAG quotes, 3-way Admin RBAC isolation, and Closure Guard).

## Run it

```bash
cp .env.example .env          # keys are optional; everything runs without them
./scripts/dev.sh              # builds the 532-chunk law index, starts API (:8000) + web (:5173)
```

Or step-by-step:

```bash
python3 -m venv .venv && .venv/bin/pip install -r apps/api/requirements.txt
(cd apps/web && npm install)
(cd apps/api && ../../.venv/bin/python -m app.rag.ingest_laws)   # build the 14-doc / 532-chunk law index
./scripts/dev.sh
```

- **Landing page & Citizen app:** http://localhost:5173 (`/app`)
- **Officer desk (Electricity / Ration / Property e-Khata):** http://localhost:5173/admin (set `STENO_OFFICER_PIN` or per-department `STENO_OFFICER_PIN_ELECTRICITY` / `STENO_OFFICER_PIN_RATION` / `STENO_OFFICER_PIN_KHATA` in `.env`)
- **Live pipeline trace inspector:** click `{ }` in the top bar on any screen
- **Health & active providers:** http://localhost:8000/health
- **Run all 125 tests:** `cd apps/api && ../../.venv/bin/python -m pytest -q`
- **Refresh public GBA e-Aasthi 2.0 corpus:** `python3 corpus/tools/scrape_ekhata.py fetch && python3 corpus/tools/scrape_ekhata.py build`
- **Law-search evaluation:** `cd apps/api && ../../.venv/bin/python ../../eval/rag_eval.py`
- **Pre-demo check:** `cd apps/api && ../../.venv/bin/python ../../scripts/preflight.py --live`

## Providers and fallbacks (all optional)

| Key | With it | Without it |
|---|---|---|
| `SARVAM_API_KEY` | Sarvam speech-to-text (`saaras:v4`), text-to-speech (`bulbul:v4-flash`), bill OCR and translation | Browser speech recognition, device TTS, and local Tesseract OCR |
| `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | Fact extraction, cross-lingual query rewrite, cited answers | Deterministic rule/glossary extraction and extractive statutory quotes |
| `COHERE_API_KEY` or `JINA_API_KEY` | Multilingual dense embeddings and cross-encoder reranking | Hashed character/word n-gram vectors + BM25 + IDF lexical reranker |
| `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` | Hosted Postgres + `pgvector`, phone OTP login (`STENO_PHONE_OTP=supabase`) | Local SQLite + local JSON vector index; demo OTP or phone sign-in |

**Supabase setup (optional):**
1. In the Supabase SQL editor, run `supabase/schema.sql`, then `migrate_v18.sql`, `migrate_v21.sql`, and `migrate_v21_3_rls.sql`.
2. Run `python -m app.rag.ingest_laws` from `apps/api`.

The browser never talks to Supabase directly; only the FastAPI server does.

## Repository layout

```text
apps/api     FastAPI backend: engine/ (intake, geo-offices, Sakala/NFSA/BESCOM auditor, claim checker, closure guard), rag/ (6-stage legal search), routers/, services/
apps/web     React 19 + Vite + TypeScript PWA: zero-button voice citizen workspace & 3-way isolated GovOps officer desk
corpus/      14 official statutory & directory datasets (532 chunks) + GBA e-Aasthi scraper (corpus/tools/scrape_ekhata.py)
procedures/  Deterministic procedure cards for BESCOM (5 types), Ration/PDS, and GBA/BBMP Property e-Khata
eval/        Benchmark evaluation sets and scripts
supabase/    Postgres + pgvector schema and RLS migrations
scripts/     dev.sh, preflight.py
```

## Limits we know about

- Speech recognition errors on noisy or code-mixed speech are mitigated by domain phonetic repair, digit-by-digit spoken read-back, and explicit confirmation, not eliminated.
- Steno provides verified statutory information and formatted petitions; it does not give legal advice.
- Direct third-party write APIs into legacy portals (`IPGRS`, `Ahara`, `e-Aasthi`) require formal department integration — today Steno bridges offline/portal filings via formatted official PDF/WhatsApp complaint packs + receipt tracking alongside our Pilot GovOps Officer Desk.
