"""Demo preflight: run this on the venue network 10 minutes before presenting.

    cd ~/steno/apps/api && ../../.venv/bin/python ../../scripts/preflight.py
    cd ~/steno/apps/api && ../../.venv/bin/python ../../scripts/preflight.py --live    # also makes one real call each

It reads .env the same way the app does and prints, for each piece, whether it is set up and (with --live) whether it
answers right now: the speech service, the LLM, embeddings / reranker, the law index, the store, and the running API.
It never prints a key; only whether one is set. Exit code 1 if anything the demo needs is missing.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from app import config  # noqa: E402

LIVE = "--live" in sys.argv
API = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--api=")), "http://127.0.0.1:8000")
problems: list[str] = []


def line(ok, name, detail=""):
    mark = {True: "OK  ", False: "FAIL", None: "warn"}[ok]
    print(f"[{mark}] {name:<22} {detail}")
    if ok is False:
        problems.append(name)


def timed(fn):
    t = time.time()
    try:
        fn()
        return True, f"{int((time.time() - t) * 1000)} ms"
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {str(e)[:120]}"


ps = config.provider_status()
print("Steno preflight\n")
line(bool(config.SARVAM_API_KEY) or None, "speech (Sarvam)", ps["voice"])
line(ps["llm"] != "deterministic_fallback" or None, "LLM", ps["llm"] + ("" if ps["llm"] != "deterministic_fallback"
                                                                        else "  (answers will be extractive only)"))
line(ps["embeddings"] != "local_hash" or None, "embeddings", ps["embeddings"])
line(ps["reranker"] != "local_lexical" or None, "reranker", ps["reranker"])
line(True, "store", ps["store"])
line(True, "citizen sign-in", f"OTP={ps['citizen_otp']}")
line(ps["officer_login"], "officer login", ",".join(ps["officer_departments"]) or "no PIN set")

try:
    from app.rag import retriever  # noqa: E402
    idx = retriever._index()
    fp = idx["fingerprint"]
    q = fp.get("question_count", 0)
    line(fp["embedding"]["provider"] == ps["embeddings"] or None, "law index",
         f"{fp['vector_count']} sections, embeddings={fp['embedding']['provider']}, colloquial questions={q}"
         + ("" if fp["embedding"]["provider"] == ps["embeddings"] else "  -> run: python -m app.rag.ingest_laws"))
    if not q:
        line(None, "question index", "none yet -> python -m app.rag.gen_questions && python -m app.rag.ingest_laws")
except Exception as e:  # noqa: BLE001
    line(False, "law index", f"{type(e).__name__}: {e}")

if LIVE:
    print("\nlive calls:")
    from app.services.llm_client import get_llm  # noqa: E402
    if get_llm().available:
        line(*timed(lambda: get_llm().json("Reply with JSON.", {"say": "ok"}, schema={
            "type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"],
            "additionalProperties": False}, max_tokens=50)), "LLM call")
    from app.rag import pipeline  # noqa: E402
    ok, ms = timed(lambda: pipeline.ask("Can BESCOM disconnect my power without notice?", "en"))
    line(ok, "legal answer", ms)

try:
    with urllib.request.urlopen(API + "/health/rag", timeout=5) as r:
        h = json.loads(r.read())
    line(bool(h.get("ok", True)) and not h.get("degraded"), "running API", f"{API}  degraded={h.get('degraded') or []}")
except Exception as e:  # noqa: BLE001
    line(None, "running API", f"not reachable at {API} ({type(e).__name__}); start it with ./scripts/dev.sh")

print("\nready" if not problems else f"\nfix before the demo: {', '.join(problems)}")
sys.exit(1 if problems else 0)
