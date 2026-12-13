"""Pick the abstention threshold for the reranker in use, on the HELDOUT and OFFICES splits only.

The threshold decides when Steno says "I could not find a clear answer" instead of answering. Tuning it on the same
questions you report would flatter the numbers, so this sweeps heldout + offices and never touches blind. Run the blind split
once afterwards, with the chosen value, and report that number.

Run from apps/api, with the same .env (providers) you will demo with:
    python ../../eval/tune_threshold.py
    python ../../eval/tune_threshold.py 0.10 0.40 0.02     # start stop step
Then put the printed value in .env (STENO_RERANK_THRESHOLD for Cohere/Jina, STENO_LLM_LOCAL_RERANK_THRESHOLD when an
LLM key is set without a reranker, STENO_LOCAL_RERANK_THRESHOLD offline) and run:
    python ../../eval/rag_eval.py blind
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from rag_eval import HELDOUT, OFFICES  # noqa: E402

TUNE = HELDOUT + OFFICES

from app import config  # noqa: E402
from app.rag import embeddings, pipeline  # noqa: E402

ATTRS = ("RERANK_THRESHOLD", "LOCAL_RERANK_THRESHOLD", "LLM_LOCAL_RERANK_THRESHOLD")


def score(cases) -> dict:
    """correct = an in-domain question answered with the key fact in a verified quote (or with a gold section when
    no fact is listed), or an out-of-scope question refused. wrong_answer = answered something it should have refused,
    or answered an in-domain question without the key fact. A refusal of an answerable question is a miss, not wrong:
    a wrong answer read aloud to a citizen is worse than "please ask at the office"."""
    correct = wrong = missed = 0
    for q, lang, gold, fact in cases:
        pipeline._CACHE.clear()
        r = pipeline.ask(q, lang)
        if not gold:
            correct += int(not r["can_answer"])
            wrong += int(r["can_answer"])
            continue
        if not r["can_answer"]:
            missed += 1
            continue
        quotes = " ".join(c.get("verbatim_quote", "") for c in r["claims"]).lower()
        ok = bool(re.search(fact, quotes)) if fact else any(c["chunk_id"] in gold for c in r["claims"])
        correct += int(ok)
        wrong += int(not ok)
    return {"correct": correct, "wrong_answer": wrong, "missed": missed, "n": len(cases)}


def main():
    a = [float(x) for x in sys.argv[1:4]] or [0.10, 0.50, 0.02]
    start, stop, step = (a + [0.10, 0.50, 0.02][len(a):])[:3]
    active = embeddings.threshold()
    attr = next(n for n in ATTRS if getattr(config, n) == active)
    print(f"reranker threshold in use: {attr}={active}  (sweeping heldout + offices, {len(TUNE)} questions)")
    rows, t = [], start
    while t <= stop + 1e-9:
        for n in ATTRS:
            setattr(config, n, round(t, 3))
        s = score(TUNE)
        rows.append((round(t, 3), s))
        print(f"  {t:.2f}  correct {s['correct']:>2}/{s['n']}  wrong answers {s['wrong_answer']}  missed {s['missed']}")
        t += step
    # fewest wrong answers first, then most correct, then the higher (safer) threshold
    best = min(rows, key=lambda r: (r[1]["wrong_answer"], -r[1]["correct"], -r[0]))
    print(f"\nrecommended {attr}={best[0]}  (now {active})")
    print("Next: set it in .env, then run the blind split ONCE:  python ../../eval/rag_eval.py blind")


if __name__ == "__main__":
    main()
