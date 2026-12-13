"""Stage 1: structure-aware chunking + contextual headers + embedding.

Corpus files (corpus/*.json) hold one statute each, already split by Section / Regulation / Rule, with the
verbatim text copied from the official source. Sub-sections are child chunks pointing at their parent section;
a proviso always stays inside the chunk of the clause it qualifies.

Run:  python -m app.rag.ingest_laws            (from apps/api)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

from .. import config
from . import embeddings, providers

INDEX_PATH = config.DATA_DIR / "law_index.json"
INDEX_SCHEMA_VERSION = 3
QUESTIONS_DIR = config.CORPUS_DIR / "questions"  # colloquial questions per section (made by gen_questions.py)
CHUNKING_VERSION = "statute-section+proviso/v1"


def corpus_hash() -> str:
    """sha256 over every corpus file's (and question file's) name and bytes, in name order."""
    h = hashlib.sha256()
    for p in sorted(config.CORPUS_DIR.glob("*.json")) + sorted(QUESTIONS_DIR.glob("*.json")):
        h.update(p.name.encode())
        h.update(b"\0")
        h.update(p.read_bytes())
    return h.hexdigest()


def load_questions(chunk_ids: set[str]) -> list[dict]:
    """[{chunk_id, lang, text}] from corpus/questions/*.json ({chunk_id: [{"lang":..,"text":..}, ...]})."""
    out = []
    for p in sorted(QUESTIONS_DIR.glob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        for cid, qs in data.items():
            if cid not in chunk_ids:
                continue  # a section that was removed or renamed: its questions are dropped
            for q in qs:
                text = (q.get("text") if isinstance(q, dict) else str(q)).strip()
                if text:
                    out.append({"chunk_id": cid, "lang": q.get("lang", "") if isinstance(q, dict) else "", "text": text})
    return out


def fingerprint(spec: dict, chash: str, count: int, fallback: dict | None = None) -> dict:
    """What the vectors were made from. Two indexes with the same id are interchangeable; any other pair is not."""
    core = {"index_schema_version": INDEX_SCHEMA_VERSION, "chunking_version": CHUNKING_VERSION,
            "corpus_sha256": chash, "embedding": spec, "vector_count": count}
    fid = hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:16]
    return {"id": fid, **core, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            **({"fallback_from": fallback["from"], "fallback_reason": fallback["reason"]} if fallback else {})}


def write_atomic(path, data: dict) -> None:
    """Write to a temporary file in the same folder, flush to disk, then rename over the old index: a reader sees
    the old index or the new one, never half of one."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def header(doc: dict, ch: dict) -> str:
    return (f"[{doc['title']} | {doc['jurisdiction'].title()} | {doc['department']} | "
            f"Effective {doc['effective_from']} | {ch['section_ref']}"
            + (f" | {ch['heading']}" if ch.get("heading") else "") + "]")


def load_corpus() -> tuple[list[dict], list[dict]]:
    docs, chunks = [], []
    for p in sorted(config.CORPUS_DIR.glob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        d = {k: data[k] for k in ("id", "title", "issuing_authority", "jurisdiction", "department", "effective_from",
                                  "effective_until", "source_url", "verified_at")}
        docs.append(d)
        for ch in data["chunks"]:
            chunks.append({
                "id": ch["id"], "doc_id": d["id"], "parent_section_id": ch.get("parent_section_id"),
                "section_ref": ch["section_ref"], "heading": ch.get("heading"),
                "contextual_header": header(d, ch), "content": ch["content"].strip(),
            })
    return docs, chunks


def build(push_supabase: bool = True, provider_name: str | None = None) -> dict:
    docs, chunks = load_corpus()
    ids = [c["id"] for c in chunks]
    if len(set(ids)) != len(ids):
        raise SystemExit("duplicate chunk ids in corpus")
    texts = [f"{c['contextual_header']}\n{c['content']}" for c in chunks]
    name = provider_name or embeddings.provider()
    fallback = None
    try:
        vecs = embeddings.embed(texts, "search_document", name)
        providers.clear_fallback(f"{name}_embed")
    except embeddings.EmbeddingUnavailable as e:
        if name == "local_hash":
            raise
        # labelled, never silent: the fingerprint and /health/rag say the index is a keyword-hash fallback
        fallback = {"from": name, "reason": str(e)[:300]}
        providers.mark_fallback(f"{name}_embed", f"index built with local_hash: {e}")
        print(f"[steno] {name} embeddings failed, index built with local_hash instead: {e}")
        name = "local_hash"
        vecs = embeddings.embed(texts, "search_document", name)
    spec = embeddings.spec(name)
    embeddings.validate(vecs, len(chunks), spec["dimensions"])
    for c, v in zip(chunks, vecs):
        c["embedding"] = v
    questions = load_questions(set(ids))
    if questions:
        qv = embeddings.embed([q["text"] for q in questions], "search_document", name)
        embeddings.validate(qv, len(questions), spec["dimensions"])
        for q, v in zip(questions, qv):
            q["embedding"] = v
    fp = fingerprint(spec, corpus_hash(), len(chunks), fallback)
    fp["question_count"] = len(questions)
    write_atomic(INDEX_PATH, {"fingerprint": fp, "provider": name, "docs": docs, "chunks": chunks,
                              "questions": questions})
    pushed = False
    if push_supabase and config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY and not fallback:
        from supabase import create_client
        sb = create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
        sb.table("law_documents").upsert([{k: v for k, v in d.items() if k != "source_note"} for d in docs]).execute()
        rows = [{**{k: c[k] for k in ("id", "doc_id", "parent_section_id", "section_ref", "contextual_header",
                                      "content")}, "embedding": "[" + ",".join(f"{x:.6f}" for x in c["embedding"]) + "]"}
                for c in chunks]
        for i in range(0, len(rows), 50):
            sb.table("law_chunks").upsert(rows[i:i + 50]).execute()
        # written last: until it matches, search keeps using the local index (see retriever.remote_index_ok)
        sb.table("rag_index_meta").upsert({"id": "law_index", "fingerprint_id": fp["id"], "fingerprint": fp}).execute()
        pushed = True
    return {"documents": len(docs), "chunks": len(chunks), "questions": len(questions), "embedding_provider": name, "fingerprint": fp["id"],
            "supabase": pushed, "index": str(INDEX_PATH), **({"embedding_fallback": fallback} if fallback else {})}


if __name__ == "__main__":
    print(json.dumps(build("--local-only" not in sys.argv), indent=2))
