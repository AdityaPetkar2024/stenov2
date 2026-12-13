-- Run once on a Supabase project created with the V1 schema.sql.
ALTER TABLE cases ADD COLUMN IF NOT EXISTS user_id TEXT;
ALTER TABLE cases ADD COLUMN IF NOT EXISTS title TEXT DEFAULT 'New Complaint';
ALTER TABLE cases ADD COLUMN IF NOT EXISTS intake_state JSONB DEFAULT '{}'::jsonb;
CREATE TABLE IF NOT EXISTS case_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    sender TEXT NOT NULL,
    message_type TEXT DEFAULT 'intake',
    content TEXT NOT NULL,
    audio_url TEXT,
    citations JSONB DEFAULT '[]'::jsonb,
    options JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_cases_user ON cases (user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_case_messages_case ON case_messages (case_id, created_at);
ALTER PUBLICATION supabase_realtime ADD TABLE case_messages;
