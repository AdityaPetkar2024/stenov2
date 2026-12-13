-- v21.3: lock every table to the API's service_role key.
-- The anon key ships inside the web app, so without row level security anyone holding it could read every
-- complaint (names, phone numbers, account numbers). service_role bypasses RLS, so the API is unaffected.
-- With no anon policies the browser receives no realtime rows; the web app polls the API instead
-- (leave VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY empty for 1.5 s polling).
ALTER TABLE cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_fields ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_traces ENABLE ROW LEVEL SECURITY;
ALTER TABLE law_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE law_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE rag_index_meta ENABLE ROW LEVEL SECURITY;
