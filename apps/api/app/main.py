from __future__ import annotations

import re
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

from . import config
from .routers import admin, auth, cases, chat, documents, me, rights
from .store import get_store


def _warm_ocr():
    """Load the on-device OCR model in the background so the first bill photo is not slow."""
    import threading
    from .services import local_ocr
    if local_ocr.available():
        threading.Thread(target=lambda: local_ocr._get(), daemon=True).start()


@asynccontextmanager
async def _lifespan(_app):
    _warm_ocr()
    yield


app = FastAPI(title="Steno API", version="0.1.0", lifespan=_lifespan)
@app.middleware("http")
async def _security_headers(request, call_next):
    r = await call_next(request)
    r.headers.setdefault("X-Content-Type-Options", "nosniff")
    r.headers.setdefault("X-Frame-Options", "DENY")
    r.headers.setdefault("Referrer-Policy", "no-referrer")
    return r


app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(me.router)
app.include_router(documents.router)
app.include_router(cases.router)
app.include_router(admin.router)
app.include_router(rights.router)


@app.get("/audio/{name}")
def audio(name: str):
    """Voice clips: served from disk, or waited for while the background TTS job finishes."""
    from fastapi import HTTPException
    from fastapi.responses import FileResponse
    from .services import sarvam_tts
    if not re.fullmatch(r"[0-9a-f]{8,64}\.mp3", name):
        raise HTTPException(404)
    if not sarvam_tts.wait_for(name):
        raise HTTPException(404, "no clip")
    return FileResponse(config.AUDIO_DIR / name, media_type="audio/mpeg",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})

(config.DATA_DIR / "bills").mkdir(exist_ok=True)
app.mount("/bills", StaticFiles(directory=config.DATA_DIR / "bills"), name="bills")





@app.get("/health")
def health():
    return {"ok": True, "providers": config.provider_status(), "store": get_store().kind}


@app.get("/health/live")
def health_live():
    """The process is up. Checks nothing else."""
    return {"ok": True}


@app.get("/health/ready")
def health_ready():
    """Ready to serve: the store answers and the law index loads and passes its checks."""
    from .rag import retriever
    out = {"store": "ok", "law_index": "ok"}
    try:
        get_store().kind
    except Exception as e:  # noqa: BLE001
        out["store"] = f"error: {type(e).__name__}"
    try:
        retriever.fingerprint()
    except Exception as e:  # noqa: BLE001
        out["law_index"] = f"error: {type(e).__name__}"
    ok = all(v == "ok" for v in out.values())
    return JSONResponse({"ok": ok, **out}, status_code=200 if ok else 503)


def _provider_states() -> dict:
    from .rag import embeddings, providers
    emb = embeddings.provider()
    rr = embeddings.reranker()
    out = {
        "embeddings": {"configured": emb, **(providers.state(f"{emb}_embed") if emb != "local_hash"
                                             else {"state": "healthy", "note": "local keyword-hash vectors, not semantic"})},
        "reranker": {"configured": rr, **(providers.state(f"{rr}_rerank") if rr != "local"
                                          else {"state": "healthy", "note": "local lexical reranker"})},
        "llm": {"configured": config.llm_provider()},
    }
    return out


@app.get("/health/providers")
def health_providers():
    return _provider_states()


@app.get("/health/rag")
def health_rag():
    """What the legal answers are being made from right now: index fingerprint, versions, provider states."""
    from .rag import pipeline, retriever
    try:
        idx = retriever._index()
    except Exception as e:  # noqa: BLE001
        return JSONResponse({"ok": False, "error": f"law index: {type(e).__name__}: {str(e)[:200]}"}, status_code=503)
    fp = idx["fingerprint"]
    prov = _provider_states()
    degraded = [k for k, v in prov.items() if v.get("state") not in (None, "healthy", "not_configured")]
    if fp.get("fallback_from"):
        degraded.append("index_built_with_fallback")
    return {"ok": True, "status": "degraded" if degraded else "healthy", "degraded": degraded,
            "index": {**fp, "documents": len(idx["docs"]), "chunks": len(idx["chunks"]),
                      **({"rebuilt_because": idx["rebuilt_because"]} if idx.get("rebuilt_because") else {})},
            "versions": {k: v for k, v in pipeline.versions().items() if k != "key"},
            "providers": prov, "answer_cache_entries": len(pipeline._CACHE)}


@app.get("/procedures/{card_id}")
def card(card_id: str):
    from .engine.interview_state import load_card
    return load_card(card_id)
