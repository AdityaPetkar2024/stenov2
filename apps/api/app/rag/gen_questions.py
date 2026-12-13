"""Write colloquial questions for every law section, the way citizens actually ask (RAG improvement: question index).

A citizen asks "bill nahi bhara to kitne din mein light kaat denge?"; the section says "after giving not less than
fifteen clear days notice in writing". Matching question-to-question (in the same script) works far better than
question-to-statute. For each section the LLM writes 8 questions the section answers: 2 English, 2 Hindi (Devanagari),
1 Hinglish (romanized), 2 Kannada (script), 1 Kanglish (romanized). The questions never contain facts or numbers
from the answer, and they are only a search aid: answers still quote the section itself.

Needs ANTHROPIC_API_KEY or OPENAI_API_KEY. Resumable: sections already in the file are skipped.
Run from apps/api:   python -m app.rag.gen_questions            (then: python -m app.rag.ingest_laws)
                     python -m app.rag.gen_questions --limit 20 (try a few first)
"""
from __future__ import annotations

import json
import re
import sys

from ..services.llm_client import get_llm
from .ingest_laws import QUESTIONS_DIR, load_corpus

OUT = QUESTIONS_DIR / "generated.json"
BATCH = 6
LANGS = ["en", "en", "hi", "hi", "hi-Latn", "kn", "kn", "kn-Latn"]

SCHEMA = {
    "type": "object",
    "properties": {"sections": {"type": "array", "items": {
        "type": "object",
        "properties": {"chunk_id": {"type": "string"},
                       "questions": {"type": "array", "items": {
                           "type": "object", "properties": {"lang": {"type": "string"}, "text": {"type": "string"}},
                           "required": ["lang", "text"], "additionalProperties": False}}},
        "required": ["chunk_id", "questions"], "additionalProperties": False}}},
    "required": ["sections"], "additionalProperties": False,
}

SYSTEM = (
    "You help a legal search engine for Karnataka citizens. For each law section given, write 8 short questions that "
    "an ordinary person (often a first-time smartphone user) would ask, which this section answers. Write them the "
    "way people speak, not in legal words: everyday terms (light / current / bijli for electricity, 'cut my line' for "
    "disconnection, ration / rice for foodgrains). Languages in this order: 2 English, 2 Hindi in Devanagari, "
    "1 Hinglish in Latin letters, 2 Kannada in Kannada script, 1 Kanglish in Latin letters; set lang to en, hi, "
    "hi-Latn, kn, kn-Latn. Never put the answer, a number from the section, or a section number in a question. "
    "If a section is only a definition or an office address, ask what the term means or where that office is."
)


def main(limit: int | None = None) -> dict:
    llm = get_llm()
    if not llm.available:
        raise SystemExit("needs ANTHROPIC_API_KEY or OPENAI_API_KEY in .env")
    docs, chunks = load_corpus()
    title = {d["id"]: d["title"] for d in docs}
    QUESTIONS_DIR.mkdir(parents=True, exist_ok=True)
    done: dict = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    todo = [c for c in chunks if c["id"] not in done][: limit or None]
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        payload = [{"chunk_id": c["id"], "law": title.get(c["doc_id"], ""), "section": c["section_ref"],
                    "heading": c.get("heading") or "", "text": c["content"][:1800]} for c in batch]
        try:
            r = llm.json(SYSTEM, {"sections": payload}, schema=SCHEMA, max_tokens=3000)
        except Exception as e:  # noqa: BLE001
            print(f"[skip] {batch[0]['id']}..: {type(e).__name__}: {str(e)[:120]}")
            continue
        texts = {c["id"]: c["content"] for c in batch}
        for sec in r.get("sections", []):
            cid = sec.get("chunk_id")
            if cid not in texts:
                continue
            keep = []
            for q in sec.get("questions", [])[:10]:
                t = (q.get("text") or "").strip()
                # no answer leaks: a number in the question that is in the section text is dropped
                if t and not any(n in texts[cid] for n in re.findall(r"\d+", t)):
                    keep.append({"lang": q.get("lang", ""), "text": t[:200]})
            if keep:
                done[cid] = keep
        OUT.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{min(i + BATCH, len(todo))}/{len(todo)} sections")
    return {"sections_with_questions": len(done), "file": str(OUT)}


if __name__ == "__main__":
    lim = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    print(json.dumps(main(lim), indent=1))
