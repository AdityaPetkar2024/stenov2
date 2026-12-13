# Steno

*From Voice to Resolution · आवाज़ से समाधान तक · ಧ್ವನಿಯಿಂದ ಪರಿಹಾರದವರೆಗೆ*

Steno is a voice-first civic grievance platform for **BESCOM electricity** and **ration (PDS)** complaints in Karnataka,
built for the Scaler × Wispr "India Runs on Voice" finale.

A citizen **speaks** their problem in Kannada, Hindi, English or a mix of them. Steno files a complete complaint with
the right office and answers "what are my rights?" with **exact, verified quotes from the law**. The officer handling it
**cannot close the case without proof of what was actually done**.

## Who it is for

Citizens with low literacy or who speak several languages, who get a wrong bill, a disconnection or a ration problem
and cannot fill an English form or get through a helpline. They already use their phone by talking, so voice removes
the barrier instead of adding a channel.

## What we built (beyond the APIs)

| Part | What it does |
|---|---|
| Voice intake (`engine/intake.py`, `asr_fix.py`, `classify.py`) | Picks the complaint type with a confidence score and asks a clarifying question when unsure. Asks only for the facts still missing, validates them (account-number length, a real Bengaluru locality), repairs common mishearings, and reads the complaint back for a spoken "yes". |
| Case lifecycle (`engine/lifecycle.py`) | A state machine with allowed transitions, SLA deadlines, escalation route, citizen dispute and reopen, and a full audit trail. |
| Proof of Resolution gate (`engine/closure_guard.py`) | Three layers. Vague notes like "checked and closed" are blocked; the officer must state the action, the evidence and the outcome. |
| Evidence auditor (`engine/evidence_auditor.py`) | Fixed rules, not AI, flag what needs checking, e.g. "bill 2.9× the usual", "less than 15 days to pay". |
| Legal RAG (`rag/`) | Hybrid search (dense + BM25 + query variants + a colloquial question index, merged with RRF), then a rerank, a confidence threshold, generation, a quote verifier (every quote must exist word for word in the law) and an answerability check. The answerability check refuses when the law does not state the fact asked for. |
| Legal corpus (`corpus/`) | Electricity Act 2003, Electricity (Rights of Consumers) Rules 2020, KERC supply code, standards of performance and CGRF regulations, NFSA 2013, and official BESCOM and PDS office lists. 351 sections in all. |
| Officer desk (`/admin`) | To do / Waiting / Done buckets, one screen per case, dictation by voice, read-aloud, and letters and notices as PDF. |
| Fallbacks | Every external service has an offline fallback, so the demo works with no keys and no internet (see below). |

## Measured results

- **Offline, no paid keys:**
  - Complaint type: 60/60 on dev, 35/36 on holdout.
  - Law search: blind recall@5 0.824, with 0 false refusals on the blind set.
  - 100% of quotes verified.
- **With Cohere search and reranking:** 44 of 48 held-out questions handled correctly (answered right or correctly
  refused), with 1 wrong answer.
- **Tests:** 115 automated API tests.

## Run it

```bash
cp .env.example .env          # keys are optional; everything runs without them
python3 -m venv .venv && .venv/bin/pip install -r apps/api/requirements.txt
(cd apps/web && npm install)
(cd apps/api && ../../.venv/bin/python -m app.rag.ingest_laws)   # build the law index
./scripts/dev.sh              # API on :8000, web on :5173
```

- Citizen app: http://localhost:5173/app
- Officer desk: http://localhost:5173/admin (set `STENO_OFFICER_PIN` in `.env`)
- Pipeline trace: the `{ }` button on every screen
- Health and active providers: http://localhost:8000/health
- Tests: `cd apps/api && ../../.venv/bin/python -m pytest -q`
- Law-search evaluation: `cd apps/api && ../../.venv/bin/python ../../eval/rag_eval.py`
- Pre-demo check: `cd apps/api && ../../.venv/bin/python ../../scripts/preflight.py --live`

## Providers and fallbacks (all optional)

| Key | With it | Without it |
|---|---|---|
| `SARVAM_API_KEY` | Sarvam speech-to-text, text-to-speech, bill OCR and translation | Browser speech recognition and the device voice |
| `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | Fact extraction, query rewrite, cited answers | Rule-based extraction and extractive quotes |
| `COHERE_API_KEY` | Multilingual embeddings and reranking (`STENO_RERANK_THRESHOLD`) | Hashed n-gram vectors and a lexical reranker |
| `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` | Hosted Postgres + pgvector, phone OTP login (`STENO_PHONE_OTP=supabase`) | Local SQLite; phone sign-in without OTP |

**Supabase setup:**
1. In the SQL editor, run `supabase/schema.sql`, then `migrate_v18.sql`, `migrate_v21.sql` and
   `migrate_v21_3_rls.sql`. The last one turns on row level security.
2. Run `ingest_laws`.

The browser never talks to Supabase directly; only the API does, using the service-role key.

## Repository layout

```
apps/api     FastAPI backend: engine/ (intake, lifecycle, guards), rag/ (legal search), routers/, services/
apps/web     React 19 + Vite + TypeScript: citizen app and officer desk
corpus/      Official legal texts and office data, with the build scripts
procedures/  Step-by-step procedure cards per complaint type
eval/        Evaluation sets and scripts
supabase/    Database schema and migrations
scripts/     dev.sh, preflight.py
```

## Limits we know about

- Speech errors on noisy or mixed speech are reduced by read-back and confirmation, not eliminated.
- Steno quotes the law; it does not give legal advice.
- Real SMS OTP in India needs a production SMS provider with DLT registration.
- It has not yet been piloted with BESCOM; the pilot is the next step.
