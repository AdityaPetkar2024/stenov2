# Steno

*आवाज़ से समाधान तक · From Voice to Resolution. · ಧ್ವನಿಯಿಂದ ಪರಿಹಾರದವರೆಗೆ*

Two-sided, voice-first civic grievance platform for the Scaler x Wispr Flow "India Runs on Voice" finale.
`CLAUDE.md` is the V2 specification (the V1 blueprint is in `docs/CLAUDE_v1.md`); the visual identity comes from
github.com/AdityaPetkar2024/steno (inland-letter blue, rubber-stamp violet, marigold mic). The LLM talks; deterministic tools, the verified procedure card and
citation-locked law decide.

## Run it

```bash
cp .env.example .env          # optional: add keys, everything runs without them
./scripts/dev.sh              # API on :8000, web on :5173
```

* Home: http://localhost:5173/ (first visit asks English / हिंदी / ಕನ್ನಡ; change it any time from the header or profile)
* Login: http://localhost:5173/login (two doors: **Citizen**, by mobile number, and **Officer login**, by PIN)
* Citizen chat: http://localhost:5173/app (open on a phone on the same Wi-Fi with your laptop IP)
* Officer desk: http://localhost:5173/admin (needs `STENO_OFFICER_PIN` in `.env`)
* Judge inspector: the `{ }` button, top-right on every screen

Tests: `cd apps/api && ../../.venv/bin/python -m pytest -q` · RAG eval: `cd apps/api && ../../.venv/bin/python ../../eval/rag_eval.py [dev|heldout|blind]`

### Provider switches (all optional)

| Key | With it | Without it (labelled fallback) |
|---|---|---|
| `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` | Postgres + pgvector `hybrid_search_law` RPC; Realtime push | Local SQLite + in-process hybrid search; web polls every 1.5 s |
| `ANTHROPIC_API_KEY` | Field extraction, query rewrite, citation-locked generation, closure-guard layer 3 | Regex extraction, glossary rewrite, extractive quotes, keyword coverage |
| `SARVAM_API_KEY` | Saaras STT, Bulbul TTS, Sarvam Vision bill OCR, translation for Voice-Back | Browser speech recognition + device voice; Claude vision for the bill if Anthropic is set |
| `OPENAI_API_KEY` (instead of Anthropic) | Same LLM jobs via Chat Completions + Structured Outputs (`STENO_OPENAI_MODEL`); `text-embedding-3-small` at 1024-d for law search if no Cohere/Jina key (reranking stays local, threshold 0.30) | as above |
| `COHERE_API_KEY` (or `JINA_API_KEY`) | Multilingual 1024-d embeddings + cross-encoder rerank (threshold 0.40) | Hashed n-gram vectors + lexical-coverage rerank (threshold 0.30) |

Supabase setup: run `supabase/schema.sql` in the SQL editor, then `cd apps/api && python -m app.rag.ingest_laws`.
For Realtime in the browser also set `VITE_SUPABASE_URL` / `VITE_SUPABASE_ANON_KEY` in `apps/web/.env`.

## What's new in v21.3 (simplified officer desk)

- **Four buckets instead of eight sections:** To do (new, reopened and in-progress cases, most urgent first), Waiting (on the citizen), Done, and All. An overdue alert appears only when something is overdue.
- **One case screen:** what the citizen reports (summary, facts in plain labels, "Needs checking" flags, bill photo), then a "Your next step" card with Resolve / Ask citizen / Reject. The Proof of Resolution checklist appears only once the officer starts typing.
- **Voice on the officer side:** a Dictate mic for notes (browser speech, or Sarvam through the server), and Read aloud for the case summary.
- Conversation, history, escalation route, rule lookup and demo tools moved into a collapsible "More" section. KPI tiles, sort and location filters, and internal jargon were removed.
- **About 80x faster case list:** locality and office lookups reuse compiled patterns (`list_cases` from about 1.8 s to about 0.02 s on the demo data), and stale poll responses can no longer overwrite a newer search.
- Tests: `tests/test_v21_3.py`.

## What's new in v21.2 (accuracy: complaint type, transcript cleanup, multi-query search, measured)

**Complaint type: the AI decides, keywords check it, and Steno asks when unsure**
- The intake LLM now returns the complaint type with a confidence and the citizen's own words that show it. If those words are not in what was said, the confidence is capped at 0.5.
- If the AI and the keywords agree, the type is accepted. If they disagree, Steno asks one either/or question ("is it X, or Y?", with "something else"). If neither is sure, it shows the full list. Offline, the keywords decide on their own, as before, with new concept pairs (power + gone, fuse + removed, meter + faulty, applied + new connection).
- Common mishearings are fixed before anything reads the text (`app/engine/asr_fix.py`): फस → फ्यूज़, मिटर → मीटर, ಪ್ಯೂಸ್ → ಫ್ಯೂಸ್, lineman and BESCOM spellings. The fixes are recorded in the case trace.

**Search: several phrasings, colloquial questions, the whole section**
- Each legal question is searched as the statute-style rewrite, as the citizen asked it, as plain English, and as a provision-shaped sample answer. The results are merged with weighted reciprocal-rank fusion. Each candidate records which phrasing found it (`found_by` in the trace).
- Colloquial question index: `python -m app.rag.gen_questions` (needs an LLM key) writes 8 questions per section in en / hi / kn and romanised Hindi and Kannada to `corpus/questions/generated.json`. Questions that invent numbers are dropped. `ingest_laws` embeds them, so a Kanglish question meets a Kanglish question.
- The rest of the section that the top two passages come from (provisos, "unless", the next clause's time limit) is passed to the answer writer and to the quote verifier, so an exception can be quoted and verified too.
- The offline abstention threshold was tuned on heldout + offices only, never on blind: `STENO_LOCAL_RERANK_THRESHOLD` changed from 0.30 to 0.24. Use `eval/tune_threshold.py` to re-tune it with your own providers.

**Measured, offline (no API keys), v21 → v21.2**

| | v21 | v21.2 |
|---|---|---|
| Complaint type, holdout (36, not tuned on) | 20/36 | **35/36** |
| Complaint type, dev (60) | 45/60 | 60/60 |
| Legal search, blind Recall@5 | 0.765 | **0.824** |
| Blind: answerable questions wrongly refused | 1 | **0** |
| Heldout: answer has the key fact | 18/24 | 19/24 |
| Offices Recall@1 | 1.0 | 0.938 (Recall@5 still 1.0, 16/16 correct) |
| Refusals of out-of-scope questions, all splits | all | all |
| Quotes verified verbatim | 100% | 100% |

Not measured here: the LLM paths (AI complaint type, plain-English and sample-answer phrasings, generated questions). They need your keys. Measure them before quoting numbers:

```bash
cd ~/steno/apps/api
../../.venv/bin/python -m app.rag.gen_questions          # once, writes corpus/questions/generated.json
../../.venv/bin/python -m app.rag.ingest_laws            # rebuild the index with the questions
../../.venv/bin/python ../../eval/complaint_type_eval.py
../../.venv/bin/python ../../eval/tune_threshold.py      # heldout + offices only; put the value in .env
../../.venv/bin/python ../../eval/rag_eval.py            # dev, heldout, blind, offices
../../.venv/bin/python ../../eval/steno_vs_chatgpt.py    # Steno vs a plain LLM
../../.venv/bin/python ../../scripts/preflight.py --live # before the demo, on the venue network
```

The demo script, headline numbers and voice-first story are in `docs/DEMO.md`.

## What's new in v21.1 (phone + OTP sign-in with Supabase)

Citizens sign in with their mobile number and a 6-digit SMS code. Supabase Auth sends the SMS and checks the code;
Steno never stores the code. The account is still `phone:<number>`, so complaints filed earlier stay with the citizen.

Setup:
1. Supabase dashboard > **Authentication > Sign In / Providers > Phone**: turn it on and pick an SMS provider
   (Twilio, Twilio Verify, MessageBird, Vonage or Textlocal) with its credentials. Sending real SMS needs an account
   with that provider. For free testing, add **test phone numbers** with a fixed code on the same page
   (for example `919845012345=123456`); no SMS is sent for those.
2. `.env`: `SUPABASE_URL`, `SUPABASE_ANON_KEY` (Project Settings > API keys) and `STENO_PHONE_OTP=supabase`.
   Restart the API. `/health` shows `"citizen_otp": "supabase"`.
3. To try it without Supabase: `STENO_PHONE_OTP=dev` prints the code in the API window. Local testing only.

With OTP on, the old phone-only sign-in (`/auth/citizen`) is refused. New routes: `POST /auth/otp/send`,
`POST /auth/otp/verify`. Limits: a new code after 30 s, 5 codes per number per hour, 5 wrong codes then a 10-minute
wait. Officer sign-in is unchanged. Tests: 101 passed.

## What's new in v21 (RAG Improvement Blueprint: Phase 0, Phase 1 and the P0 answer checks; fixes from the Hindi test)

**Fixes from the test run**
- Saying only "bijli" no longer files a "wrong bill" complaint. Steno asks for the problem, and if it is still not
  clear it offers the electricity problem types (wrong bill, no power, disconnection, faulty meter, new connection).
  A rights question asked at that point is answered, then the choice is offered again.
- The voice reads "गलत / ज़्यादा बिल" as "गलत अथवा ज़्यादा बिल" (ಅಥವಾ in Kannada, "or" in English), "2nd" as
  "second / दूसरा / 2ನೇ", dates as "2 November 2026" and amounts as "2,304 रुपये". Same rules for Sarvam voice and the
  browser voice (`services/speech_text.py`, `web/src/lib/speechText.ts`).
- "शिकायत दिखा दो" (show my complaint) before filing opens the letter instead of being added to the complaint.
- After filing, a single stray word gets "didn't get that" instead of a legal-search refusal.

**Phase 0: baseline.** `eval/baseline_v20.json` records the v20 settings, providers, index metadata, corpus hash and
eval scores before any RAG change. `eval/rag_eval.py` now also reports recall@5 of each retrieval stage on its own
(dense, sparse, fused, reranked) and refusals by reason.

**Phase 1: index integrity and provider reliability**
- The law index carries a fingerprint: embedding provider, model, dimensions, document/query tasks, preprocessing and
  chunking versions, corpus sha256, schema version, vector count. It is checked on load (plus vector count, dimension
  and finite values) and rebuilt when anything differs. The index is written atomically (temp file, then rename).
- Queries are embedded with the provider the index was built with, never another. If that fails, search is
  keyword-only and says so. Supabase is searched only when its stored fingerprint (`supabase/migrate_v21.sql`) matches.
- A failing OpenAI/Cohere/Jina embedding no longer switches silently to hash vectors: the index records
  `fallback_from` and the reason, and `/health/rag` shows "degraded".
- Cohere, Jina and OpenAI calls have timeouts, bounded retries with jitter (only for timeouts, 429 and 5xx) and a
  circuit breaker. Provider states: healthy, degraded, unavailable, fallback_active.
- New endpoints: `/health/live`, `/health/ready`, `/health/rag`, `/health/providers`.
- The answer cache key now includes the index fingerprint, corpus hash, prompts, LLM model, reranker, verifier and
  pipeline versions.

**P0: answer checks**
- Refusal reasons are separate: out_of_domain, not_in_corpus, insufficient_evidence, needs_user_context,
  conflicting_sources (texts in en/kn/hi), with the internal step kept as `refusal_detail`.
- Question-type gate: a "how long / by when" question must be answered by a quote that states a period; a
  "how much (fee, deposit, fine)" question by a quote that states an amount; "who is the current chairman" is never
  answered from statutes; "how much is my bill" asks for the citizen's own bill. This applies to the extractive
  fallback too, so it abstains when it cannot show the fact.
- Each claim carries its evidence span (character offsets in the source), its checks (quote found in source, numbers
  match the quote, paraphrase meaning not model-checked) and applicability (jurisdiction, department, effective dates).
  The UI label now says "Quoted word for word from the official text".
- Every trace lists `fallback_reasons` (no LLM, keyword-only search, local reranker used, index fallback).

**Eval, offline mode (no keys), v20 → v21**: retrieval is unchanged (dev R@5 0.95, heldout 1.0, blind 0.765, offices
1.0). Blind must-refuse 3/5 → 5/5 (the security-deposit and KERC-chairman questions are no longer answered with
unrelated quotes). Three in-domain questions that v20 answered with a clause lacking the asked period now abstain
instead (they were already counted wrong), so in-domain abstentions go 0→1 (dev), 1→3 (heldout).
Tests: 96 passed.

## What's new in v20 (master prompt, Phase 5: officer polish, security, acceptance tests)

- **Officer desk:** each case shows its stored PDFs (letter and resolution notice, with version) for one-click download, next to the letter view with its English / citizen-language switch.
- **Security pass:**
  - Officers can read a citizen's complaint (own department only) but can no longer speak, file, approve or accept / dispute on the citizen's behalf. Those are citizen-only acts, and officers act through the officer desk.
  - Officer PIN guessing is throttled: 5 wrong PINs per officer ID and client in 10 minutes gives 429.
  - Uploads are capped: 10 MB per voice clip and 12 MB per bill photo (413 above that).
  - Every response sends `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer`.
- **Acceptance run A–H** (`tests/test_master_e2e.py`): one Kannada ration complaint from first word to closure, covering:
  - A, role separation;
  - B, the citizen's language throughout;
  - C, issue-specific intake with number validation;
  - D, lifecycle with illegal jumps refused;
  - E, a generic apology refused while the issue form passes;
  - F, department isolation;
  - G, stored documents and PDFs;
  - H, full ordered status history.
  - Plus the security checks.

**Known limits (not fixed here):**
- Citizen sign-in is by phone number without an OTP.
- Complaints created without a citizen login (the old `/cases` demo path) have no owner, so anyone with their ID can open them.
- WhatsApp delivery can't be confirmed without the WhatsApp Business API.
- The KERC Standards of Performance 2022 timelines are not in the corpus yet.
- Bill and ration-card number formats other than the 10-digit Account ID are plausibility checks, not official formats.

## What's new in v19 (master prompt, Phase 4: complaint-aware conversation)

- **Ask about a filed complaint in plain words**, by voice or text, in English, Kannada or Hindi: "what is the status of my complaint?", "how many days left?", "what next if it's not resolved?", "show my letter", "what is my docket number?", "who is handling it?". Steno answers from the complaint's own record (status, assigned officer, latest department message, dates) and the procedure card. Nothing is generated by an LLM.
- **Which complaint?** In a new chat, a question like that is matched to the docket number if you say one. If you have one filed complaint it answers about that one. With several, Steno asks which one (buttons), answers, offers "Open conversation", and then carries on with the new complaint.
- Rights questions still go to the verified-law answerer: "how many days for a meter test?" is not mistaken for a status question. Deadline and next-step words count as a follow-up only when you refer to your own complaint.
- **Escalation timelines re-checked against the KERC CGRF Regulations 2004 in the corpus.** The Forum passes orders within 60 days of admission (Reg 7.4), and you can appeal to the Ombudsman within 30 days of the Forum's order (Reg 9.3). These are now cited on each stage. The 15-day BESCOM stage is not a time limit in those regulations, so it is now labelled as Steno's follow-up reminder (Reg 5.3 lets a complainant whose grievance isn't redressed by the licensee's official approach the Forum). Letters and answers say "reminder date" for it. The KERC Standards of Performance Regulations 2022 timelines are not in the corpus yet, so Steno doesn't quote them.
- Dates in these answers use the real clock. The officer desk's demo clock never changes what a citizen is told.

## What's new in v18 (master prompt, Phase 3: documents)

- **Stored documents.** Filing freezes the complaint letter as a document: the English official copy (the one sent to the department) plus a copy in the citizen's language (Kannada or Hindi). When the officer records a resolution, a resolution notice is stored too. Each snapshot has a version number; nothing is overwritten. New `documents` table (local SQLite, and `supabase/migrate_v18.sql`).
- **Letter in your language.** The Kannada and Hindi copies are built from the same confirmed fields with fixed templates (no machine translation of facts), so every number is copied exactly. Steno's check notes use templates for the common ones; anything else is translated with the number-checked translator when a key is set, otherwise kept in English and the letter says so.
- **PDF that matches the screen.** `GET /documents/{id}/pdf` renders the stored letter in the same order and emphasis as the on-screen letter, with bundled Noto Sans, Noto Sans Kannada and Noto Sans Devanagari (SIL Open Font License, `app/assets/fonts/OFL.txt`) and HarfBuzz shaping so conjuncts render correctly. New Python deps: `fpdf2`, `uharfbuzz` (run `pip install -r apps/api/requirements.txt`).
- **Share with an honest status.** "Share PDF (WhatsApp)" hands the PDF to the phone's share menu. Steno then says only what it can know: "handed to the app you picked", "cancelled", or on desktop browsers that can't pass files, "PDF saved, attach it in WhatsApp". It never claims delivery (that would need the WhatsApp Business API). Each outcome is recorded as a `document_shared` event.
- **My Documents** lists every stored letter and notice by complaint, language and version; letters open with an English / your-language switch.
- API: `GET /me/documents`, `GET /cases/{id}/documents`, `GET /documents/{id}`, `GET /documents/{id}/pdf`, `POST /documents/{id}/shared`, `GET /chat/{id}/letter?lang=kn|hi|en`. Access: the owner, or an officer of the complaint's department.

## What's new in v17 (master prompt, Phase 2: citizen dashboard)

- **Citizen menu** on every citizen page and in the chat sidebar: Ask Steno, My Grievances, My Documents, Service Directory, Notifications (with an unread count) and Help. All labels in English, Kannada and Hindi.
- **My Grievances** (`/app/grievances`) groups complaints by what needs the citizen first: awaiting your information, resolved (please confirm), submitted / under review, in progress, drafts, closed, rejected. Each card shows docket, department, filed and last-update dates, who handles it, the department's latest message, the full status history and the next forum when it applies. "Open conversation" goes to `/app?case=<id>`.
- **My Documents** lists the complaint letter of every filed complaint (read, print / save as PDF, copy, read aloud).
- **Service Directory**: helplines 1912 and 1967 plus searchable BESCOM O&M units and Food & Civil Supplies offices from the official lists (no personal officer contacts).
- **Notifications**: every department update across your complaints, newest first.
- **Number check while typing**: when Steno is asking for the Account ID or ration card number, a typed number of the wrong length shows a hint at once (same rules as the server, which still decides).
- API: `GET /me/grievances`, `GET /me/notifications` (citizen token only, filtered by the token's user), `GET /directory`.

## What's new in v16 (master prompt, Phase 1)

- **Complaint lifecycle, enforced by the API:** submitted → under review → in progress → (awaiting citizen info) → resolved → closed, plus reopened, escalated and rejected. Each change is checked against the allowed transitions and recorded as a `status_changed` event (who, when, why), shown as the History tab. **Fixed:** a resolved complaint now moves to Resolved (it used to vanish as `waiting`). The citizen's Accept closes it; Dispute reopens it into the department's New queue. Existing databases are migrated once on start.
- **Officer departments:** the officer picks a department at login, but the PIN decides: `STENO_OFFICER_PIN_ELECTRICITY` and `STENO_OFFICER_PIN_RATION` open one department; `STENO_OFFICER_PIN` stays the central login for all. The token carries the department and every officer read and write checks it (403 otherwise), including the citizen letter.
- **Issue-specific Proof of Resolution:** each complaint type has its own required facts (outage: cause, action, restored yes, restored at, reference; billing: verification and outcome, revised amount and bill number only when corrected, or why the bill is correct; ration: action, outcome, quantity, reference; and so on). Checks are deterministic with field-level messages. Apologies and promises ("we will solve it within 2 hours") are rejected. The citizen's Voice-Back is built from the recorded facts, in their language.
- **Officer desk:** sections (New, Under review, In progress, Awaiting citizen, Resolved, Closed, Overdue, Citizen drafting), workflow buttons (start review, take up, ask the citizen, reject with reason, close), department header, history timeline, and "demo time" labels on any deadline that includes simulated days.

Add to `.env` for department logins (optional):
```
STENO_OFFICER_PIN_ELECTRICITY=choose-a-pin
STENO_OFFICER_PIN_RATION=choose-another-pin
```

## What's new in v15.1

- **Speech-to-text 503 fixed at the source:** the recording is sent with its real format (webm / mp4 / ogg) and content type, Steno retries with simpler Sarvam settings if one is rejected, and Sarvam's own error text is printed in the API terminal. Check your key and a clip directly: `.venv/bin/python scripts/check_stt.py /tmp/test.wav kn` (record one with `arecord -d 4 -f cd /tmp/test.wav`).

## What's new in v15

- **Mic takes input reliably.** The speech detector now adapts to your mic's own noise level (quiet laptop mics were being treated as silence), keeps running in a background tab, and a tap always sends what you said. A live level meter shows the mic is hearing you. If Sarvam speech-to-text fails, Steno switches to the browser's speech recognition and asks you to repeat.
- **One role at a time.** Signed in as a citizen, officer login options are hidden everywhere (and /admin shows "signed in as a citizen"); signed in as an officer, citizen options are hidden. Signing in as one role signs the other out.
- **Account number checks.** A BESCOM Account ID must have 10 digits (an RR number: letters and digits, 5 to 15 long); a ration card number 10 to 15 digits. A wrong length is never saved: Steno says how many digits it heard and asks again. OCR values of the wrong length are dropped, and a 10-digit number is never taken as a bill amount.
- **Tagline:** आवाज़ से समाधान तक · From Voice to Resolution. · ಧ್ವನಿಯಿಂದ ಪರಿಹಾರದವರೆಗೆ

## What's new in v14

- **Bill photos are read on your laptop.** A built-in OCR model (RapidOCR, no API key) reads the bill in under a second. Sarvam Document AI and the LLM vision model still run in parallel when keys are set, and their answers win when they agree. To see what each engine read from a photo: `.venv/bin/python scripts/check_bill.py path/to/bill.jpg`.
- **Hands-free mic.** Tap the mic once and Steno keeps listening after every reply, until you turn the "Hands-free" pill off or stay silent twice. Tapping the mic while Steno speaks interrupts it.
- **New tagline:** आवाज़ से समाधान तक · From Voice to Resolution. · ಧ್ವನಿಯಿಂದ ಪರಿಹಾರದವರೆಗೆ It shows in the header, home page, login, language popup, sidebar and officer desk, in the chosen language.
- **Officer desk:** KPI cards (open, overdue SLA, due in 3 days, resolved), search by docket, name, account number or phone, SLA countdown badges from the verified escalation route, sort (SLA due first, amount, oldest), CSV export with masked phone numbers, the full citizen conversation, and the formal letter.

## What's new in v12

* **Bill photo.** Sarvam Vision is called the current way (submit, poll, `get_results`), with the LLM as fallback.
  Steno says exactly what it read ("account number …, bill date …"), or that it could not read the photo, and stops
  suggesting a photo once one is attached. Photos are shrunk in the browser before upload. Larger photo button.
* **No repeated questions.** A field that has a value is never asked again; a rights question at the department
  step is answered in the chat instead of being taken as the department choice.
* **Location check.** Areas are matched against the official BESCOM O&M list (Bengaluru localities), the BESCOM
  districts, Bengaluru PIN codes, and (for ration) every Karnataka district. Anything else is not saved; Steno asks
  again politely and says why (outside BESCOM / outside Karnataka / not found).
* **Faster.** Voice clips are made in the background (`GET /audio/<id>.mp3` waits for a clip still being made), the
  draft step no longer makes unused clips, short direct answers skip the extraction LLM call, and repeated law
  questions are answered from a cache. The citizen's message appears instantly.
* **Central officer desk.** `/admin` lists every case of every department, including ones still being prepared,
  with Stage, Department and Location filters (`GET /admin/cases?scope=&department=&location=`, `GET /admin/facets`).
* **Fix:** the local SQLite store now locks reads too (parallel requests could crash it).

## What's new in v11

* **Voice.** Sarvam Bulbul v4 voices per language (English `simran_en_customer`, Hindi `ritu_hi_customer_utility`,
  Kannada `chaitra_kn_conversation`), tuned pace, falling back to Bulbul v3. One shared audio player and half-duplex
  turn taking (the mic stops playback; nothing plays while listening) remove the echo. The mic asks for echo
  cancellation, noise suppression and auto gain, and stops itself after ~1.6 s of silence. The dock shows
  Listening / Processing / Speaking; tap the mic while Steno speaks to interrupt.
* **Language.** First-visit popup, saved in the browser. Switching mid-chat (`POST /chat/{id}/language`) says so and
  re-asks the pending question in the new language.
* **Home page and app shell.** Header with sections, language and Citizen/Officer buttons; footer with helplines;
  collapsible history sidebar; profile menu (name, masked mobile, open/closed counts, language, voice, logout); skeletons and empty states.
* **Bengaluru offices in the RAG.** 173 BESCOM O&M units (official BESCOM list) and 9 Food & Civil Supplies offices
  (official ahara list). Asking "which office serves Koramangala?" cites the unit. The food list does not map
  localities to zones, so Steno says so instead of guessing.
* **Formal letter.** `GET /chat/{id}/letter`: From, Date, Ref, To (the verified O&M sub-division for the citizen's
  area when listed, else the card's authority), Subject with the Account/RR/Card number, numbered facts, checked
  figures, relief with timeline and next forum, enclosures, declaration, signature. View, Print / Save as PDF, copy,
  read aloud. The claim checker still checks every confirmed number 1:1, and a narrative that adds numbers or rules is dropped.

## What's new in V2

* **Login with two doors.** Citizen signs in with a 10-digit mobile number (spoken or typed; no OTP in the sprint);
  Officer signs in with the PIN from `.env`. Roles are checked on the server (HMAC-signed tokens): `/admin/*` needs
  an officer, a citizen sees and changes only their own complaints. The voice guide speaks from the first tap.
* **Step-by-step chat** (`/chat`, `apps/api/app/routers/chat.py`): language → department (Electricity / Ration;
  ITR and others say "coming soon") → "tell me your problem" → **one question at a time**, each with Skip and
  quick-reply buttons → read-back of numbers with spoken correction → summary → **Send on WhatsApp** (wa.me pack)
  or **File the complaint** (docket number in Pilot Mode, or Ready to File + receipt number).
* **Inline RAG.** A rights question at any step ("बिना नोटिस बिजली काट सकते हैं क्या?") is answered in the same chat
  with verbatim citations (or refused), then Steno re-asks the pending question.
* **Ration (PDS) department.** New card `procedures/ration_pds_ka.json`: NFSA s.3(1) entitlement check
  (5 kg per person, 35 kg per Antyodaya household), shortfall / not given / fingerprint-refusal flags, proof gate.
* **History sidebar** like Claude / ChatGPT / Gemini: New complaint, chats grouped by day, each with a
  **Your turn / Waiting on officer / Closed** badge. Officer replies land in the citizen's chat with Accept / Dispute.
* **Database:** `cases.user_id`, `title`, `intake_state` and a `case_messages` table. Local SQLite upgrades itself;
  for an existing Supabase project run `supabase/migrate_v2.sql`.

## What's built (P0)

* **Citizen PWA, 3 screens, kn / hi / en.** Speak or snap (photo optional, missing-evidence pill), live field pills,
  Ask My Rights. Listen & Confirm with digit-by-digit read-back and **spoken correction** ("No, 4,200 rupees, not 420",
  "last two digits are 48, not 84", Kannada/Devanagari digits). Status with honest **Ready to File vs Filed**, docket
  number, **Who Needs to Act** badge, **Read Update Aloud**, Accept / Dispute & Escalate, receipt fallback.
* **Deterministic engines** (`apps/api/app/engine`): `evidence_auditor` (spike ratio ≥ 2.0, due-date < 15 days,
  s.56(2) two-year arrears), `claim_checker` (1:1 number parity, no invented rules), `closure_guard` (3-layer Proof of
  Resolution; "Checked and closed" is blocked with a live 3-item checklist).
* **Officer desk** `/admin`: live queue, forensic triage card, verified route, bill photo, Law & Policy Lookup,
  live checklist preview, 1-Click Voice-Back in the citizen's language, labelled Demo Clock → CGRF Form A.
* **6-stage Legal RAG** (`apps/api/app/rag`): clause-aware chunks with contextual headers → cross-lingual rewrite →
  pre-filtered hybrid dense + FTS with RRF k=60 → cross-encoder rerank + hard abstention → citation-locked JSON →
  deterministic verifier (top-5 whitelist, verbatim substring, number parity, fail closed).

## Corpus (152 chunks, verbatim from official sources)

| Doc | Source |
|---|---|
| Electricity Act, 2003 — ss. 42, 43, 45, 50, 55, 56, 57, 126, 127 | CERC consolidated text |
| Electricity (Rights of Consumers) Rules, 2020 — rr. 4, 5, 6, 9, 13, 14, 15 | Gazette (MERC copy) |
| KERC (CGRF & Ombudsman) Regulations, 2004 | kerc.karnataka.gov.in |
| KERC CGRF (Third Amendment) Regulations, 2025 — 3.2.1, 6.1 | kerc.karnataka.gov.in |
| KERC (Electricity Supply) Code, 2004 — due date, billing, disputes | KERC CoS Annex-4 |
| KERC Conditions of Supply — cl. 29 (pay under protest) | kerc.karnataka.gov.in |
| National Food Security Act, 2013 — ss. 3, 8, 10, 14, 15, 16 | nfsa.gov.in |

Source PDFs and the extraction script: `corpus/sources/`, `corpus/tools/build_corpus.py`.

**Known gaps:** RTI Act 2005 (ss. 6, 7) not yet ingested (official copies found were scanned with OCR errors);
Karnataka Anna Bhagya order not ingested; CGRF 2007/2013 amendments and CoS amendments after 2010 not ingested.

## RAG eval (offline fallback mode, no API keys)

`eval/rag_eval.py` has three splits. **dev** holds the original 25 questions, which were used while building.
**heldout** has 31 questions written later. **blind** has 22 questions written after the tuning. Since then I have
fixed gaps that blind exposed (vocabulary, food-security terms), so treat it as partly seen.
"Answer correct" means the key fact (e.g. "fifteen clear days") appears in a verified quote, not just that the
right section was retrieved.

| split | version | Recall@1 | Recall@5 | MRR | answer correct | must-refuse refused |
|---|---|---|---|---|---|---|
| dev | before | 0.70 | 1.00 | 0.82 | 14/20 | 5/5 |
| dev | after | 0.90 | 1.00 | 0.93 | 18/20 | 5/5 |
| heldout | before | 0.42 | 0.58 | 0.48 | 11/24 | 2/7 |
| heldout | after | 0.75 | 1.00 | 0.85 | 18/24 | 7/7 |
| blind | before | 0.12 | 0.59 | 0.28 | 6/17 | 1/5 |
| blind | after | 0.47 | 0.77 | 0.57 | 8/17 | 3/5 |

Every quote is still a verified verbatim substring (100% quote match in all runs).

What changed: scope gates (water or mobile bills are refused; RTI, GST, tariff rates, Gruha Jyothi and sections
that aren't loaded get a plain "not in the law I have yet" answer); an IDF-weighted reranker with a section-title
boost and length-robust coverage; clause-level quoting so the answer quotes the rule (the notice period or time
limit), not just the topic; a chunking fix that recovered Electricity Act s.126(3) and (5); and a broader
kn/hi/Kanglish/Hinglish glossary.

The blind split shows the limit of keyword matching: paraphrases it has never seen still miss. Live mode
(Cohere multilingual embeddings + rerank-v3.5, Claude rewrite and generation) is the path to the best answers.
Run the same eval with keys to measure it: `cd apps/api && python ../../eval/rag_eval.py`.
