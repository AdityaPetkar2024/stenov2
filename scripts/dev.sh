#!/usr/bin/env bash
# Start the API (port 8000) and the web app (port 5173). Open http://localhost:5173 and http://localhost:5173/admin
set -e
cd "$(dirname "$0")/.."
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r apps/api/requirements.txt
(cd apps/api && python -m app.rag.ingest_laws)
(cd apps/api && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload) &
(cd apps/web && npm install --silent && npx vite --host --port 5173)
