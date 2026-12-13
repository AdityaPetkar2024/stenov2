-- Steno v21: the fingerprint of the vectors in law_chunks (RAG Blueprint Phase 1).
-- The API searches Supabase only when this matches the local index fingerprint; otherwise it uses the local index.
create table if not exists rag_index_meta (
  id text primary key,
  fingerprint_id text not null,
  fingerprint jsonb not null,
  updated_at timestamptz not null default now()
);
