# CLAUDE.md — STENO Final End-to-End Build Blueprint

> **Instructions for Claude / Claude Code:** This is the **single source of truth** for building **Steno** for the **Scaler x Wispr Flow "India Runs on Voice" Finale** (48-hour build window, hard code freeze at Hour 40). Ignore any older specs. Follow the architecture, schemas, deterministic guardrails, 6-stage Legal RAG pipeline, and P0/P1 priorities below strictly.

---

## 1. Product Identity & Winning Moat

* **Product:** **Steno** — a two-sided, voice-first rural civic grievance and accountability platform.
* **Tagline:** *Your voice. Your rights. Your case, followed through.*
* **Core Architectural Thesis:** **The LLM talks. Deterministic tools, verified procedure cards, and citation-locked law decide.**
* **The Winning Hook:**
  * **Left Screen (Citizen PWA):** Zero-literacy voice-and-camera app in **Kannada, Hindi, and English** (including Kanglish/Hinglish code-mixing). 3 clean screens, zero typing, zero chat bubbles.
  * **Right Screen (GovOps Officer Command Desk — `/admin`):** Real-time forensic ticket queue with **Proof of Resolution (`closure_guard.py`)** that blocks officers from closing verified disputes with mechanical one-liners (*"Checked and closed"*), paired with **1-Click Voice-Back** in the citizen's language.
* **Primary Hero Case:** **Karnataka Electricity (BESCOM)** — Sudden High Bill Discrepancy (`BESCOM Sub-Division -> CGRF Form A -> Electricity Ombudsman`).
* **Full 3-Language Cross-Lingual Bridge (Kannada, Hindi, English):**
  * Citizens speak, listen, and interact in **Kannada (`kn`), Hindi (`hi`), or English (`en`)** end-to-end (STT, TTS, UI labels, spoken summaries, Rights Q&A, and officer Voice-Back updates).
  * Official generated filings compile in **Karnataka-accepted Kannada or English** (bridging Hindi-speaking migrant workers in Karnataka cleanly without adding multi-state legal bloat).

---

## 2. Non-Negotiable Engineering & UX Rules

1. **Build Both Sides on Day 1 in Text First:** Get the complete `Citizen -> Officer Dashboard -> Closure Guard -> Revised Bill -> Citizen Accept/Dispute` loop working end-to-end in text via Supabase Realtime before wiring Sarvam voice or Vision OCR.
2. **Zero-Literacy Citizen UX (3 Screens Only, No Chat Bubbles):**
   * **Start Without a Photo:** Citizens can start by speaking alone. Display a clear *"Bill photo missing — tap camera to add"* pill so they can upload it anytime.
   * **Live Spoken Digit Correction (Wispr-Grade Ergonomics):** During read-back of Account ID and rupee amounts, support instant spoken fixes (*"No, 4,200 rupees, not 420"* or *"last two digits are 48, not 84"*).
   * **Explicit Ownership & Audio-First Updates:** Every status screen displays a clear **"Who Needs to Act"** badge (`Waiting on BESCOM` vs. `Your Turn: Listen & Decide`) and a giant **"Read Update Aloud"** button.
   * **Honest Filing Statuses:** Keep **"Ready to File"** (`ready_to_submit`) and **"Filed"** (`submitted`) strictly separate. Never imply a generated draft/PDF is an official submission.
     * *Pilot GovOps Mode (Live Demo):* Approving routes directly into the BESCOM Officer Desk and auto-generates a docket/receipt number.
     * *Offline / Non-Integrated Fallback:* Provides a manual *"Add your official receipt number"* input to transition `ready_to_submit -> submitted`.
3. **Strict LLM Boundary & Neutral Framing:**
   * The LLM may **only** transcribe/understand speech, rewrite queries, extract candidate fields into Pydantic JSON, draft plain-language summaries, and synthesize grounded RAG answers.
   * The LLM must **never** calculate bill math, invent offices, deadlines, helplines, or legal rules, or label an officer's action "illegal" or "fraud." Use neutral, evidence-based language (*"observed discrepancy"*, *"missing supporting proof"*, *"review recommended"*).
4. **No Auth Time Sinks:** Skip complex multi-jurisdiction Postgres RLS debugging. Use clean FastAPI server-side role checks + a Demo Role Switcher (`Citizen` / `Officer` / `Saathi`).

---

## 3. Strict 48-Hour Scope Lock

### P0: Must Work 20/20 Times (Core Split-Screen Demo)
* **Citizen PWA (`/` — 3 Screens, Full `kn` / `hi` / `en`):**
  * **Screen 1 (Speak or Snap):** Language selector (`ಕನ್ನಡ` / `हिंदी` / `English`), 1 Big Mic + 1 Big Camera (optional at start), live extracted field pills + missing-evidence pill, plus **"Ask My Rights"** voice button.
  * **Screen 2 (Listen & Confirm):** Spoken read-back of Account ID & amounts with live voice correction, Section 56 rights shield, 20-sec Bulbul TTS summary, and giant **Green Check (Approve)** / **Red Cross (Fix)**.
  * **Screen 3 (Live Status & Voice-Back):** Explicit `Ready to File` vs. `Filed` + Receipt/Docket No., **"Who Needs to Act"** badge, giant **"Read Update Aloud"** button, and **Accept** / **Dispute & Escalate** controls.
* **1 Document OCR Path Only:** Current **BESCOM Electricity Bill photo** via Sarvam Vision 2.1 (meter reading is optional/spoken).
* **Deterministic Engines (Python):**
  * `evidence_auditor.py` (15-clear-day KERC rule, Section 56(2) 2-year arrears bar, bill spike ratio).
  * `claim_checker.py` (1:1 number parity + zero LLM-invented rules).
  * `closure_guard.py` (3-layer **Proof of Resolution** gate with visible 3-item checklist).
* **GovOps Officer Dashboard (`/admin`):**
  * Live ticket queue synced via **Supabase Realtime** (with polling fallback).
  * Forensic Triage Card: confirmed fields, bill photo, Python audit flags, verified filing/escalation route (`BESCOM Sub-Division -> CGRF -> Electricity Ombudsman`), and a **"Law & Policy Lookup"** panel powered by the Serious RAG engine.
  * Officer Action Panel: resolution note, revised bill amount / inspection proof input, live **3-item checklist**, **1-Click Voice-Back** (pushes spoken audio in the citizen's language to their phone), and clearly labelled **Demo Clock** (`demo_simulation`) triggering CGRF Form A escalation.
* **Serious 6-Stage Legal RAG (`/rights/ask`):** Full hybrid search (`pgvector` HNSW + Postgres FTS + RRF) + cross-encoder reranker + hard abstention threshold + deterministic `rag_verifier.py` over the surgical 6-Act statutory corpus.

### P1: Build ONLY After P0 Passes 10 Consecutive Runs
1. **Hidden Judge Inspector Drawer:** Corner toggle showing live `agent_traces`, Procedure Card JSON, Claim Checker parity, and full RAG trace (`Original Query -> Rewritten Query -> Dense/Sparse Ranks -> RRF -> Rerank Score -> Substring Match`).
2. **Ration Short-Supply Flow (Voice-Only, No OCR):** Karnataka PHH (`10 kg/person/month`: 5 kg NFSA + 5 kg Anna Bhagya) vs. AAY (`35 kg/card/month`).
3. **District Radar Tab:** Pre-seeded cluster showing repeated complaints in one locality (*"Repeated complaint pattern — review recommended"*).

### Explicitly Cut
Multi-document OCR (previous bill + meter photo + ATR OCR), complex Supabase RLS policies, WhatsApp Business API (use `wa.me` share links if needed), offline IndexedDB sync, and Water/Civic/Sakala departments.

---

## 4. Technical Stack & Repository Layout

* **Frontend:** React + Vite + Tailwind CSS (PWA at `/`, GovOps Officer Dashboard at `/admin`, lightweight `i18n` JSONs for `kn`, `hi`, `en`).
* **Backend:** FastAPI (Python 3.11+, Pydantic v2).
* **Database & Vector Store:** Supabase Postgres + `pgvector` + Supabase Realtime.
* **Voice & Vision:** Sarvam STT (`saaras`), Sarvam TTS (`bulbul`, pre-cached static prompts), Sarvam Vision 2.1 (1 BESCOM bill photo).
* **RAG Reranker & Embeddings:** `bge-m3` / Cohere / OpenAI embeddings (`VECTOR(1024)` or `1536`) + Cross-encoder reranker (Cohere Rerank 3.5 / Jina Reranker v2 / `bge-reranker-v2-m3`).

```text
steno/
├── apps/
│   ├── web/
│   │   └── src/
│   │       ├── i18n/                      # kn.json, hi.json, en.json (~30 core UI labels)
│   │       ├── pages/
│   │       │   ├── CitizenHome.tsx        # Screen 1: Speak or Snap + Ask My Rights + Missing Evidence Pill
│   │       │   ├── CitizenConfirm.tsx     # Screen 2: Digit Read-back + Voice Fix + Green/Red
│   │       │   ├── CitizenStatus.tsx      # Screen 3: Ready/Filed + Who Acts + Read Aloud + Accept/Dispute
│   │       │   └── OfficerDashboard.tsx   # /admin: Live Queue + Forensic Card + 3-Item Closure Guard + Law Lookup
│   │       └── components/
│   │           ├── RoleSwitcher.tsx
│   │           └── InspectorDrawer.tsx    # Live agent_traces, Claim Audit & RAG Score Trace
│   └── api/
│       └── app/
│           ├── main.py
│           ├── routers/
│           │   ├── cases.py               # Citizen intake, fields, bill OCR, draft, approve, receipt, feedback
│           │   ├── admin.py               # Officer queue, resolve (closure_guard), demo clock
│           │   └── rights.py              # Serious 6-stage Legal RAG endpoint
│           ├── engine/
│           │   ├── interview_state.py     # Deterministic slot-filling from Procedure Card
│           │   ├── evidence_auditor.py    # Deterministic Python bill checks
│           │   ├── claim_checker.py       # 1:1 number parity + zero LLM rules
│           │   └── closure_guard.py       # 3-layer Proof of Resolution gate
│           ├── rag/
│           │   ├── ingest_laws.py         # Clause-aware parent-child chunker + contextual headers
│           │   ├── query_rewriter.py      # Cross-lingual (kn/hi/en) -> canonical English statutory query
│           │   ├── retriever.py           # Supabase hybrid_search_law (RRF) + Cross-encoder Reranker
│           │   └── rag_verifier.py        # Deterministic chunk whitelist + verbatim quote + number parity
│           └── services/
│               ├── sarvam_stt.py
│               ├── sarvam_tts.py
│               ├── sarvam_vision.py
│               └── llm_client.py          # Bounded JSON-only calls
├── procedures/
│   └── elec_billing_bescom_ka.json        # Verified BESCOM -> CGRF -> Ombudsman card
├── corpus/                                # 6 clean statutory JSON/MD sources for RAG
├── eval/
│   ├── rag_eval.py                        # 25-query RAG eval (Recall@5, MRR, Quote Match, Refusal Precision)
│   └── steno_vs_chatgpt.py                # 10-case head-to-head benchmark
└── supabase/
    └── schema.sql
```

---

## 5. Locked Database Schema (`supabase/schema.sql`)

```sql
CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================================
-- 1. CORE CASE & GOVOPS TABLES
-- ============================================================
CREATE TABLE cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parent_case_id UUID REFERENCES cases(id),
    language TEXT NOT NULL DEFAULT 'kn',          -- kn | hi | en
    department TEXT NOT NULL DEFAULT 'electricity',
    card_id TEXT NOT NULL DEFAULT 'elec_billing_bescom_ka',
    status TEXT NOT NULL DEFAULT 'draft',         -- draft | awaiting_consent | ready_to_submit | submitted | waiting | resolved | disputed | escalated
    next_actor TEXT NOT NULL DEFAULT 'citizen',   -- citizen | officer
    docket_number TEXT,                           -- Auto-generated in Pilot Mode or user-entered receipt no.
    taluk TEXT,
    authority_name TEXT,
    missing_evidence JSONB DEFAULT '["bill_photo"]'::jsonb,
    audit_result JSONB DEFAULT '{}'::jsonb,
    claim_check JSONB DEFAULT '{}'::jsonb,
    officer_action JSONB DEFAULT '{}'::jsonb,
    voice_update_text TEXT,
    voice_update_audio_url TEXT,
    clock_offset_days INT DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE case_fields (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    field_key TEXT NOT NULL,
    field_value TEXT NOT NULL,
    origin TEXT NOT NULL,                         -- speech | vision | corrected | typed
    confirmed BOOLEAN DEFAULT FALSE,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE case_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    event_source TEXT NOT NULL,                   -- citizen | officer | steno | demo_simulation
    payload JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE agent_traces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    tool_name TEXT NOT NULL,
    input_json JSONB,
    output_json JSONB,
    latency_ms INT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER PUBLICATION supabase_realtime ADD TABLE cases, case_events;

-- ============================================================
-- 2. SERIOUS 6-STAGE LEGAL RAG TABLES & HYBRID RRF RPC
-- ============================================================
CREATE TABLE law_documents (
    id TEXT PRIMARY KEY,                          -- e.g. 'elec_act_2003', 'kerc_cgrf_2020'
    title TEXT NOT NULL,
    issuing_authority TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,                   -- 'india' | 'karnataka'
    department TEXT NOT NULL,                     -- 'electricity' | 'ration' | 'general'
    effective_from DATE NOT NULL,
    effective_until DATE,                         -- NULL = currently active
    source_url TEXT NOT NULL,
    verified_at DATE NOT NULL
);

CREATE TABLE law_chunks (
    id TEXT PRIMARY KEY,                          -- e.g. 'elec_act_2003_s56_1'
    doc_id TEXT NOT NULL REFERENCES law_documents(id) ON DELETE CASCADE,
    parent_section_id TEXT,
    section_ref TEXT NOT NULL,                    -- e.g. 'Section 56(1)'
    contextual_header TEXT NOT NULL,
    content TEXT NOT NULL,                        -- Verbatim statutory text
    fts TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('english', section_ref || ' ' || contextual_header || ' ' || content)
    ) STORED,
    embedding VECTOR(1024)                        -- Match embedding model dimension
);

CREATE INDEX idx_law_chunks_fts ON law_chunks USING GIN (fts);
CREATE INDEX idx_law_chunks_vec ON law_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_law_chunks_doc ON law_chunks (doc_id);

CREATE OR REPLACE FUNCTION hybrid_search_law(
    query_text TEXT,
    query_embedding VECTOR(1024),
    filter_dept TEXT DEFAULT NULL,
    filter_jurisdiction TEXT DEFAULT 'karnataka',
    match_count INT DEFAULT 20,
    rrf_k INT DEFAULT 60
)
RETURNS TABLE (
    chunk_id TEXT,
    doc_id TEXT,
    section_ref TEXT,
    doc_title TEXT,
    source_url TEXT,
    verified_at DATE,
    content TEXT,
    rrf_score FLOAT,
    dense_rank INT,
    sparse_rank INT
)
LANGUAGE sql STABLE AS $$
WITH eligible AS (
    SELECT c.id, c.doc_id, c.section_ref, c.content, c.fts, c.embedding,
           d.title AS doc_title, d.source_url, d.verified_at
    FROM law_chunks c
    JOIN law_documents d ON d.id = c.doc_id
    WHERE d.jurisdiction IN ('india', filter_jurisdiction)
      AND (filter_dept IS NULL OR d.department IN ('general', filter_dept))
      AND (d.effective_until IS NULL OR d.effective_until >= CURRENT_DATE)
),
dense AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> query_embedding) AS rank_ix
    FROM eligible
    ORDER BY embedding <=> query_embedding
    LIMIT match_count
),
sparse AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY ts_rank_cd(fts, websearch_to_tsquery('english', query_text)) DESC) AS rank_ix
    FROM eligible
    WHERE fts @@ websearch_to_tsquery('english', query_text)
    ORDER BY ts_rank_cd(fts, websearch_to_tsquery('english', query_text)) DESC
    LIMIT match_count
)
SELECT
    e.id AS chunk_id,
    e.doc_id,
    e.section_ref,
    e.doc_title,
    e.source_url,
    e.verified_at,
    e.content,
    (COALESCE(1.0 / (rrf_k + d.rank_ix), 0.0) + COALESCE(1.0 / (rrf_k + s.rank_ix), 0.0))::FLOAT AS rrf_score,
    d.rank_ix::INT AS dense_rank,
    s.rank_ix::INT AS sparse_rank
FROM eligible e
LEFT JOIN dense d ON e.id = d.id
LEFT JOIN sparse s ON e.id = s.id
WHERE d.id IS NOT NULL OR s.id IS NOT NULL
ORDER BY rrf_score DESC
LIMIT match_count;
$$;
```

---

## 6. Verified Procedure Card (`procedures/elec_billing_bescom_ka.json`)

```json
{
  "card_id": "elec_billing_bescom_ka",
  "version": "1.0",
  "jurisdiction": "karnataka",
  "department": "electricity",
  "provider": "BESCOM",
  "required_fields": [
    {"key": "consumer_name", "readback": false},
    {"key": "account_id", "readback": true, "digit_by_digit": true},
    {"key": "taluk", "readback": false},
    {"key": "disputed_amount", "readback": true},
    {"key": "previous_avg_amount", "readback": true},
    {"key": "bill_date", "readback": false},
    {"key": "due_date", "readback": false}
  ],
  "authority": {
    "name": "Assistant Executive Engineer (AEE), BESCOM Subdivision",
    "helpline": "1912",
    "ipgrs_taxonomy": "Energy -> BESCOM -> Billing -> Excess Billing -> Abnormal Bill Spike"
  },
  "escalation_route": [
    {"stage": "utility", "forum": "BESCOM Sub-Division Office (AEE)", "days": 15},
    {"stage": "cgrf", "forum": "Consumer Grievance Redressal Forum (CGRF - Form A)", "days": 60},
    {"stage": "ombudsman", "forum": "Karnataka Electricity Ombudsman (Form B)", "days": 30}
  ],
  "rights_shield": {
    "en": "Under Section 56 of the Electricity Act, power cannot be disconnected without 15 clear days of written notice. Paying your average bill under protest protects your connection.",
    "kn": "ವಿದ್ಯುತ್ ಕಾಯ್ದೆ ಸೆಕ್ಷನ್ 56 ರ ಪ್ರಕಾರ, 15 ದಿನಗಳ ಲಿಖಿತ ನೋಟಿಸ್ ಇಲ್ಲದೆ ವಿದ್ಯುತ್ ಕಡಿತಗೊಳಿಸುವಂತಿಲ್ಲ.",
    "hi": "विद्युत अधिनियम की धारा 56 के तहत, 15 दिन के लिखित नोटिस के बिना बिजली नहीं काटी जा सकती।"
  },
  "verified_at": "2026-12-10"
}
```

---

## 7. Core Deterministic Engine Contracts

### A. `closure_guard.py` (Signature Moat — Visible 3-Item Officer Checklist)
Runs on `POST /admin/cases/{case_id}/resolve`. Returns a structured `ClosureDecision`:

```python
class ClosureChecklist(BaseModel):
    addresses_discrepancy: bool      # Layer 3: Explains the flagged bill spike
    has_supporting_proof: bool       # Layer 1: Revised bill amount OR inspection_ref attached
    not_mechanical_boilerplate: bool # Layer 2: >= 25 chars and not generic "checked and closed"

class ClosureDecision(BaseModel):
    allowed: bool
    risk_level: Literal["pass", "blocked"]
    checklist: ClosureChecklist
    officer_warning: str
    next_escalation_preview: Optional[str] = None
```

* **Layer 1 (Pure Python — Proof Check):** If `audit_result` has `high_bill_discrepancy` or `due_date_violation_15d`, `has_supporting_proof` is `False` unless `revised_amount is not None` OR `inspection_ref` is non-empty.
* **Layer 2 (Pure Python — Boilerplate Check):** `not_mechanical_boilerplate` is `False` if `len(resolution_note.strip()) < 25` OR matches mechanical phrases (`"checked and closed"`, `"bill is correct"`, `"resolved"`, `"no issue found"`) without numbers/dates.
* **Layer 3 (Bounded JSON LLM — Coverage Check):** Maps each flagged citizen issue to a verbatim span in `resolution_note` (`addresses_discrepancy: bool`).
* **Gate Rule:** `allowed = all([addresses_discrepancy, has_supporting_proof, not_mechanical_boilerplate])`. If `False`, block closure and warn that closing without proof triggers review / KERC Form A (CGRF) escalation.

### B. `evidence_auditor.py` (Zero LLM Math)
* Computes `spike_ratio = disputed_amount / previous_avg_amount` -> flags `high_bill_discrepancy` if `>= 2.0`.
* Computes `clear_days = (due_date - bill_date).days` -> flags `due_date_violation_15d` if `< 15` (KERC 15-clear-day rule).
* Outputs neutral, reproducible JSON: `inputs_used`, `confirmed_fields`, `flags`, `summary_note`.

### C. `claim_checker.py`
* Enforces 1:1 exact parity for every Account ID, date, and rupee amount between confirmed `case_fields` and generated draft.
* Blocks LLM narrative from stating any statutory deadline, office name, or legal rule outside the verified Procedure Card.

---

## 8. Serious 6-Stage Legal RAG Architecture (`app/rag/`)

### Corpus (6 Surgical, Clean Statutory Sources — ~150–250 Section Chunks)
1. **The Electricity Act, 2003** (Sections 42, 43, 55, 56, 57, 126–127)
2. **Electricity (Rights of Consumers) Rules, 2020** (billing, 30-day meter testing, disconnection notice)
3. **KERC (CGRF and Ombudsman) Regulations** (Form A, 60-day CGRF timeline, 30-day Form B Ombudsman appeal, Representative Nomination)
4. **KERC Conditions of Supply & Billing Directions** (15-clear-day due date, disputed bill rules)
5. **National Food Security Act (NFSA), 2013 + Karnataka PDS / Anna Bhagya Rules** (PHH 10 kg/person vs AAY 35 kg/card, DGRO & SFC)
6. **Right to Information (RTI) Act, 2005** (Sections 6 & 7)

### The 6 Stages (Strict Order)
1. **Structure-Aware Chunking (`ingest_laws.py`):** Chunk strictly by legal `Section` / `Regulation` (never split mid-proviso). Prepend a contextual header (`[Act | Jurisdiction | Dept | Effective Date | Section]`) before embedding.
2. **Cross-Lingual Query Rewrite (`query_rewriter.py`):** Translates Kannada/Hindi/Kanglish/Hinglish voice queries into `canonical_english_query`, `lexical_keywords`, `department_hint`, and `is_in_domain`.
3. **Pre-Filtered Hybrid Search + RRF (`retriever.py`):** Calls `hybrid_search_law` RPC (SQL filters `jurisdiction`, `department`, `effective_until` BEFORE scoring; fuses Top-20 dense + Top-20 FTS via RRF $k=60$).
4. **Cross-Encoder Reranker + Hard Abstention Gate:** Reranks Top-20 -> Top-5. If `top_rerank_score < THRESHOLD` (e.g. `0.40`), **stop immediately without calling the generator** and return a spoken refusal in `kn`/`hi`/`en`.
5. **Citation-Locked Generation:** LLM outputs strictly structured Pydantic `LegalRAGResponse` (`can_answer`, `claims[{statement_en, statement_user_lang, chunk_id, section_ref, verbatim_quote}]`, `spoken_summary_user_lang` <= 35 words).
6. **Deterministic Post-Verifier (`rag_verifier.py`):**
   * Checks every `chunk_id` is in the retrieved Top-5 whitelist.
   * Verifies `verbatim_quote` is an exact normalized substring of `retrieved[chunk_id]`.
   * Checks every number/duration in the answer appears inside the verified verbatim quotes.
   * **Fail-Closed:** If zero claims survive, flip `can_answer = False` and return a clean refusal.

---

## 9. Core FastAPI Endpoints

```text
POST /cases                              Create case (text or voice in kn/hi/en; photo optional)
POST /cases/{id}/fields/correct          Voice or typed correction of an extracted field
POST /cases/{id}/bill                    Upload BESCOM bill photo -> Vision 2.1 -> updates missing_evidence
POST /cases/{id}/draft                   Run evidence_auditor + compile draft + run claim_checker
POST /cases/{id}/approve                 Citizen taps Green Check -> ready_to_submit (or submitted w/ docket in Pilot Mode)
POST /cases/{id}/receipt                 Offline fallback: citizen enters official receipt/docket number -> submitted
POST /cases/{id}/feedback                Citizen taps Accept (resolved/closed) OR Dispute (escalated -> CGRF)
GET  /cases/{id}/read-aloud              Returns Bulbul TTS audio in user's language (kn/hi/en)

GET  /admin/cases                        List incoming cases for Officer Dashboard
POST /admin/cases/{id}/resolve           Runs 3-layer closure_guard -> if allowed, updates case + generates voice-back audio
POST /admin/cases/{id}/demo-clock        Demo mode only: adds clock_offset_days (tagged demo_simulation) -> CGRF escalation

POST /rights/ask                         Serious 6-stage Legal RAG (voice or text in kn/hi/en -> grounded answer or refusal + trace)
```

---

## 10. 48-Hour Execution Schedule (Hard Freeze at Hour 40)

| Window | Milestone | Exit Criterion |
|---|---|---|
| **Hrs 0–4** | **Foundation** | Supabase tables + `hybrid_search_law` RPC + Realtime live; FastAPI skeleton up; `elec_billing_bescom_ka.json` loaded; Sarvam STT/TTS/Vision verified on `kn`/`hi`/`en` clips + 1 BESCOM bill photo. |
| **Hrs 4–14** | **Day 1 Core Loop (Text First)** | Full `Citizen -> Officer Dashboard -> Closure Guard ("checked and closed" blocked) -> Revised Bill -> Citizen Accept/Dispute` working end-to-end in text via Supabase Realtime. |
| **Hrs 14–24** | **3-Language Voice, OCR & Citizen UI** | Wire Sarvam STT/TTS (`kn`/`hi`/`en`), live spoken digit correction, optional bill photo + missing-evidence pill, ownership badges, and **"Read Update Aloud"** button. |
| **Hrs 24–32** | **Serious 6-Stage Legal RAG** | Run `ingest_laws.py` on the 6 statutory sources; wire `query_rewriter -> hybrid_search_law -> reranker -> rag_verifier` into both Citizen **"Ask My Rights"** and Officer **"Law Lookup"**. |
| **Hrs 32–40** | **Evals, Inspector & Hard Freeze** | Run `eval/rag_eval.py` (25 queries: Recall@5, MRR, 100% Quote Match, 5/5 Refusal) + 10-case `steno_vs_chatgpt.py`. Wire Hidden Inspector Drawer. **HARD CODE FREEZE AT HOUR 40.** |
| **Hrs 40–48** | **Hardening & Rehearsal** | 15 consecutive split-screen runs over mobile hotspot; record 2:45 backup video; rehearse 2:45 pitch + live Hindi/English judge Q&A. |

---

## 11. The 2:45 Split-Screen Stage Demo Script

*Setup: Left half = Citizen Phone PWA. Right half = BESCOM Officer Desk (`/admin`).*

* **0:00–0:20 | The Hook:** *"India already built voice intake bots. Yet rural complaints still die because officers are overloaded and close tickets mechanically with 'checked and closed.' Steno fixes both sides: zero-literacy voice in Kannada, Hindi, and English on the left, Proof of Resolution on the right."*
* **0:20–1:00 | Voice + Live Correction + Optional Photo (Left -> Right):** Start without a photo in Kannada/Kanglish (English text visible). Show the missing-evidence pill, then snap the ₹4,200 BESCOM bill. **Correct 1 misheard digit/amount by voice during read-back.** Hear the Section 56 rights shield + summary. Tap **Green Check**. Watch the audited forensic ticket pop onto the **Right Screen** with a docket number in `<500ms`.
* **1:00–1:35 | Proof of Resolution Trap (Right Screen):** Officer types `"Checked and closed."` Hit Submit. **BLOCKED.** Point to the red **3-item checklist** flagging missing supporting proof and warning of KERC Form A escalation.
* **1:35–2:05 | Voice-Back Resolution + Demo Clock (Right -> Left):** Officer enters **Revised Bill: ₹710** + proof note. Left Phone badge flips to **"Your Turn: Listen & Decide"**. Tap **"Read Update Aloud"** -> warm Kannada voice explains the ₹710 revision. Show **Accept / Dispute** (and trigger the labelled **Demo Clock** on an ignored case to show CGRF Form A escalation).
* **2:05–2:25 | Serious RAG & Inspector Proof:** Ask an out-of-scope question via **"Ask My Rights"** -> watch the Hard Abstention Gate cleanly refuse. Flip open **Inspector Mode** showing live `agent_traces`, RRF + Reranker scores, and 100% verbatim quote verification.
* **2:25–2:45 | Measured Proof & Close:** Flash measured **RAG Eval (Recall@5, MRR, 5/5 Refusal)** + **Steno vs. ChatGPT** benchmark + `< ₹3/case` unit cost + B2G SaaS model. Close: *"Grab the phone and test Steno live right now in Kannada, Hindi, or English."*