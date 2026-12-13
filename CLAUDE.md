# CLAUDE.md — STENO (V2 End-to-End Build Specification)

> **Instructions for Claude / Claude Code:** Treat this file as the **sole source of truth** for building **Steno**. Before creating or modifying any frontend components, inspect and preserve the existing UI architecture, styling, and layout from **`https://github.com/AdityaPetkar2024/steno`**, extending it cleanly to support the flows below.

---

## 1. Core Application Changes & UX Requirements

### 1.1 Interactive Voice Agent Starting at Login
* The voice agent must be active and interactive from the very first screen—starting on the **Login window**—guiding the user aloud through logging in and filling in their information.
* Provide clear audio playback and microphone controls from the entry screen onward so a first-time smartphone user never has to guess what to tap.

### 1.2 Two Distinct Login Options
* Present two clear, separate login paths on the entry screen:
  1. **Citizen Login** — routes to the interactive voice/chat complaint workspace.
  2. **Officer Login** — routes to the `/admin` GovOps Officer Command Desk.
* Use clean server-side role checks in FastAPI (no heavy multi-jurisdiction Postgres RLS overhead during the sprint).

### 1.3 Post-Login Citizen Flow (Interactive, Step-by-Step)
1. **Language Selection:** Immediately after login, the voice agent asks the user for their preferred language (**English / Hindi / Kannada**).
2. **Department Selection:** Next, the voice agent asks for the relevant department (**BESCOM / Ration (PDS) / ITR / etc.**).
3. **Interactive One-by-One Information Collection:**
   * The voice agent asks for required complaint details **interactively, one question at a time** (never dumping a long raw form).
   * At any step, the user can respond via **voice**, **photo upload** (e.g., electricity bill or document), or **typing**.
   * Users can start without a photo; if evidence is missing, display a clear pill (e.g., *"Bill photo missing — tap camera to add"*) so they can attach it anytime.
   * Support live spoken correction during read-back (e.g., fixing a misheard digit or rupee amount by voice).
4. **Inline Legal RAG in the Same Chat:**
   * Implement the **6-stage Legal RAG pipeline directly inside the same conversation**.
   * If the user asks any question about the selected department, rules, or rights mid-flow, Steno answers inline with verified statutory citations (or refuses cleanly if unverified) and then smoothly resumes collecting the remaining complaint details.
5. **Final Action (WhatsApp or File Complaint):**
   * Once all required information is collected and confirmed, present two clear actions:
     * **Send on WhatsApp** (e.g., share the formatted complaint pack to a family member or Praja Seva Kendra via `wa.me`).
     * **File the Complaint** directly (routes into the GovOps Officer Desk in Pilot Mode with an auto-generated docket number, or keeps `Ready to File` vs. `Filed` separate with a manual receipt number entry for offline filings).

### 1.4 Start New Conversation & Familiar Chat History
* After filing or sharing a complaint, the user can tap **New Complaint / New Chat** to start a fresh conversation.
* Display past conversations/complaints in a clean collapsible sidebar using the familiar **Claude / ChatGPT / Gemini** chat history format (chronological list with concise auto-generated titles, clickable to view status, hear updates aloud, or continue).

### 1.5 First-Time Smartphone User Simplicity
* Keep the UI radically simple, high-contrast, and uncluttered: large touch targets, clear icons, minimal text per screen, a clear **"Who Needs to Act"** status badge (`Waiting on Officer` vs. `Your Turn`), and a prominent **"Read Aloud"** button for every update.

---

## 2. Base UI Reference & Repository Structure

* **Base UI Reference:** **`https://github.com/AdityaPetkar2024/steno`** — inspect the existing React/Vite/Tailwind components and styling first; extend them rather than rewriting the visual identity from scratch.
* **Tech Stack:** React + Vite + Tailwind CSS (PWA), FastAPI (Python 3.11+, Pydantic v2), Supabase Postgres + `pgvector` + Supabase Realtime, Sarvam Saaras V4 (STT), Bulbul V4 Flash (TTS), Vision 2.1 (OCR).

```text
steno/
├── apps/
│   ├── web/                               # Built upon github.com/AdityaPetkar2024/steno
│   │   └── src/
│   │       ├── i18n/                      # kn.json, hi.json, en.json
│   │       ├── pages/
│   │       │   ├── LoginPage.tsx          # Citizen Login & Officer Login + Interactive Voice Guide
│   │       │   ├── CitizenWorkspace.tsx   # Chat History Sidebar + Interactive Voice/Chat/Camera + Inline RAG + WhatsApp/File
│   │       │   └── OfficerDashboard.tsx   # /admin: Live Realtime Queue + Forensic Card + 3-Layer Closure Guard + Law Lookup
│   │       └── components/
│   │           ├── ChatHistorySidebar.tsx # Claude/ChatGPT/Gemini-style conversation history + New Chat button
│   │           ├── VoiceAgentBar.tsx      # Large Mic, Camera Upload, Text Input, Read Aloud button
│   │           └── InspectorDrawer.tsx    # Optional hidden drawer for live agent_traces & RAG scores
│   └── api/
│       └── app/
│           ├── main.py
│           ├── routers/
│           │   ├── auth.py                # Citizen & Officer login
│           │   ├── cases.py               # Conversations, 1-by-1 turns, bill OCR, WhatsApp pack, file, feedback
│           │   ├── admin.py               # Officer queue, resolve (closure_guard), demo clock
│           │   └── rights.py              # 6-stage Legal RAG endpoint (also called inline by chat router)
│           ├── engine/
│           │   ├── interview_state.py     # Deterministic 1-by-1 slot-filling + intent router (intake vs. inline RAG)
│           │   ├── evidence_auditor.py    # Deterministic Python bill/ration checks
│           │   ├── claim_checker.py       # 1:1 number parity + zero LLM-invented rules
│           │   └── closure_guard.py       # 3-layer Proof of Resolution gate
│           ├── rag/
│           │   ├── ingest_laws.py         # Clause-aware parent-child chunker + contextual headers
│           │   ├── query_rewriter.py      # Cross-lingual (kn/hi/en) -> canonical English statutory query
│           │   ├── retriever.py           # Supabase hybrid_search_law (RRF) + Cross-encoder Reranker
│           │   └── rag_verifier.py        # Deterministic chunk whitelist + verbatim substring + number parity
│           └── services/
│               ├── sarvam_stt.py
│               ├── sarvam_tts.py
│               ├── sarvam_vision.py
│               └── llm_client.py          # Strict Pydantic JSON-only LLM wrapper
├── procedures/
│   └── elec_billing_bescom_ka.json        # Verified BESCOM -> CGRF -> Ombudsman procedure card
├── corpus/                                # Surgical 6-Act verified statutory corpus
└── supabase/
    └── schema.sql
```

---

## 3. Core Architectural Rule: The LLM Talks, Deterministic Tools Decide

* **LLM Responsibilities:** Understand natural speech/text, classify intent (`intake_answer` vs. `department_question`), extract candidate fields into Pydantic JSON, ask one-by-one follow-up questions, rewrite queries for RAG, and synthesize plain-language summaries.
* **Deterministic Responsibilities:** Python + versioned JSON Procedure Cards exclusively decide offices, helplines, statutory deadlines, bill/ration math, 1:1 number parity (`claim_checker.py`), officer closure eligibility (`closure_guard.py`), and RAG quote verification (`rag_verifier.py`).

---

## 4. Database Schema (`supabase/schema.sql`)

```sql
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Cases & Conversations
CREATE TABLE cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parent_case_id UUID REFERENCES cases(id),
    user_id TEXT NOT NULL,
    title TEXT DEFAULT 'New Complaint',
    language TEXT NOT NULL DEFAULT 'kn',          -- kn | hi | en
    department TEXT DEFAULT 'electricity',        -- electricity | ration | itr | other
    card_id TEXT NOT NULL DEFAULT 'elec_billing_bescom_ka',
    status TEXT NOT NULL DEFAULT 'draft',         -- draft | awaiting_consent | ready_to_submit | submitted | waiting | resolved | disputed | escalated
    next_actor TEXT NOT NULL DEFAULT 'citizen',   -- citizen | officer
    docket_number TEXT,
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

CREATE TABLE case_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    sender TEXT NOT NULL,                         -- user | assistant | system
    message_type TEXT DEFAULT 'intake',           -- intake | rag_answer | status_update
    content TEXT NOT NULL,
    audio_url TEXT,
    citations JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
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

ALTER PUBLICATION supabase_realtime ADD TABLE cases, case_messages, case_events;

-- 2. Legal RAG Corpus & Pre-Filtered Hybrid RRF Search
CREATE TABLE law_documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    issuing_authority TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,                   -- india | karnataka
    department TEXT NOT NULL,                     -- electricity | ration | general
    effective_from DATE NOT NULL,
    effective_until DATE,
    source_url TEXT NOT NULL,
    verified_at DATE NOT NULL
);

CREATE TABLE law_chunks (
    id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL REFERENCES law_documents(id) ON DELETE CASCADE,
    parent_section_id TEXT,
    section_ref TEXT NOT NULL,
    contextual_header TEXT NOT NULL,
    content TEXT NOT NULL,
    fts TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('english', section_ref || ' ' || contextual_header || ' ' || content)
    ) STORED,
    embedding VECTOR(1024)
);

CREATE INDEX idx_law_chunks_fts ON law_chunks USING GIN (fts);
CREATE INDEX idx_law_chunks_vec ON law_chunks USING hnsw (embedding vector_cosine_ops);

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
    e.id AS chunk_id, e.doc_id, e.section_ref, e.doc_title, e.source_url, e.verified_at, e.content,
    (COALESCE(1.0 / (rrf_k + d.rank_ix), 0.0) + COALESCE(1.0 / (rrf_k + s.rank_ix), 0.0))::FLOAT AS rrf_score,
    d.rank_ix::INT AS dense_rank, s.rank_ix::INT AS sparse_rank
FROM eligible e
LEFT JOIN dense d ON e.id = d.id
LEFT JOIN sparse s ON e.id = s.id
WHERE d.id IS NOT NULL OR s.id IS NOT NULL
ORDER BY rrf_score DESC
LIMIT match_count;
$$;
```

---

## 5. Signature Moat: 3-Layer Deterministic `closure_guard.py`

When an officer attempts to resolve a ticket on `/admin`, `POST /admin/cases/{case_id}/resolve` must run this 3-layer gate before allowing `status = "resolved"`:

1. **Layer 1 — Hard Evidence Rule (Pure Python):** If `audit_result` flags `high_bill_discrepancy` or `due_date_violation_15d`, block closure unless `revised_amount` OR `inspection_ref` is attached.
2. **Layer 2 — Mechanical Boilerplate Filter (Pure Python):** Block closure if `len(resolution_note.strip()) < 25` or if it matches generic one-liners (`"checked and closed"`, `"bill is fine"`, `"resolved"`, `"no issue found"`).
3. **Layer 3 — Structured Issue Coverage (Bounded JSON LLM):** Map each flagged citizen issue to a verbatim span in `resolution_note`. If any issue is unaddressed, block closure, highlight the failing checklist item, and warn that closing without proof triggers KERC Form A escalation.

When closure **passes**, update the case to `resolved`, set `next_actor = 'citizen'`, generate a plain-language spoken update via Bulbul TTS in the citizen's chosen language (`kn` / `hi` / `en`), and push it live to the citizen's conversation so they can hear it aloud and **Accept** or **Dispute**.

---

## 6. Inline 6-Stage Serious Legal RAG Pipeline

Whenever the user asks a department/rights question inside the chat (or an officer uses Law Lookup on `/admin`):
1. **Clause-Aware Ingestion (`ingest_laws.py`):** Chunk verified Acts by Section/Sub-section/Proviso with contextual headers (`[Act | Jurisdiction | Dept | Section]`).
2. **Cross-Lingual Query Rewrite (`query_rewriter.py`):** Translate Kannada/Hindi/code-mixed questions into a canonical English statutory query + lexical keywords.
3. **Pre-Filtered Hybrid Search + RRF (`retriever.py`):** Call `hybrid_search_law` RPC filtering by active `department` and `jurisdiction`.
4. **Cross-Encoder Rerank + Hard Abstention:** Rerank Top-20 to Top-5. If `top_score < THRESHOLD`, skip generation and return a clean spoken refusal in the user's language.
5. **Citation-Locked Generation:** Return strict Pydantic JSON containing `chunk_id`, `section_ref`, `verbatim_quote`, and a concise `<=35`-word spoken summary.
6. **Deterministic Post-Verifier (`rag_verifier.py`):** Enforce chunk whitelist, exact normalized substring match for `verbatim_quote`, and number parity. Fail closed to refusal if zero claims survive.

---

## 7. Build Order

1. **Inspect `https://github.com/AdityaPetkar2024/steno`** and scaffold `supabase/schema.sql` + FastAPI skeleton.
2. **Build Day-1 Text-First Full Loop:** `LoginPage` (Citizen & Officer) -> `CitizenWorkspace` (Sidebar History + New Chat + 1-by-1 intake + WhatsApp/File) -> `OfficerDashboard` (`/admin` Realtime queue + 3-layer `closure_guard.py` + Accept/Dispute).
3. **Wire Sarvam Voice & Vision:** Interactive voice onboarding starting at Login, Saaras STT, Bulbul TTS ("Read Aloud" + Voice-Back), live digit correction, and 1 BESCOM bill photo OCR.
4. **Wire Inline 6-Stage Legal RAG:** Ingest the verified statutory corpus, connect `hybrid_search_law` + reranker + `rag_verifier.py` into the chat router so mid-conversation questions are answered inline seamlessly.