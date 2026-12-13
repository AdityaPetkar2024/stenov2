CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================================
-- 1. CORE CASE & GOVOPS TABLES
-- ============================================================
CREATE TABLE cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parent_case_id UUID REFERENCES cases(id),
    user_id TEXT,                                 -- 'phone:<mobile>' for a citizen login; NULL for older demo cases
    title TEXT DEFAULT 'New Complaint',
    language TEXT NOT NULL DEFAULT 'kn',          -- kn | hi | en
    department TEXT NOT NULL DEFAULT 'electricity', -- electricity | ration | itr | other
    intake_state JSONB DEFAULT '{}'::jsonb,       -- step-by-step chat: step, asked field, skipped fields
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

CREATE TABLE case_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    sender TEXT NOT NULL,                         -- user | assistant | system
    message_type TEXT DEFAULT 'intake',           -- intake | rag_answer | status_update
    content TEXT NOT NULL,
    audio_url TEXT,
    citations JSONB DEFAULT '[]'::jsonb,
    options JSONB DEFAULT '{}'::jsonb,            -- quick-reply buttons / actions shown under the message
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_cases_user ON cases (user_id, updated_at DESC);
CREATE INDEX idx_case_messages_case ON case_messages (case_id, created_at);

ALTER PUBLICATION supabase_realtime ADD TABLE cases, case_messages, case_events;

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
