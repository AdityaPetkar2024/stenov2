-- v18: stored documents (complaint letters and resolution notices), one row per version and language.
CREATE TABLE IF NOT EXISTS documents (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id     UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    user_id     TEXT,
    doc_type    TEXT NOT NULL CHECK (doc_type IN ('complaint_letter', 'resolution_notice')),
    language    TEXT NOT NULL CHECK (language IN ('en', 'kn', 'hi')),
    title       TEXT,
    version     INT NOT NULL DEFAULT 1,
    content     JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_documents_case ON documents(case_id);
CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;  -- the API uses the service key; no anon access
