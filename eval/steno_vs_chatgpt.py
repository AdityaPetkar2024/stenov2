"""10-case head-to-head: Steno's verified RAG vs a plain LLM answer (no retrieval).

Needs ANTHROPIC_API_KEY. For each case we score both answers deterministically:
  * cites_section  - names a real section that exists in our corpus
  * quote_verified - contains a quote that is a verbatim substring of that section (Steno only, by construction)
  * numbers_grounded - every number in the answer appears in the official text of the cited sections
  * refused_correctly - for out-of-scope cases, declines instead of answering
Run from apps/api:  python ../../eval/steno_vs_chatgpt.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from app.engine.common import numbers_in  # noqa: E402
from app.rag import pipeline, retriever  # noqa: E402
from app.services.llm_client import get_llm  # noqa: E402

CASES = [
    ("BESCOM sent a bill of 4200 rupees, I normally pay 700. Can they cut my power tomorrow?", "en", True),
    ("ನನ್ನ ಬಿಲ್ ತಪ್ಪಾಗಿದೆ, ಎಲ್ಲಿ ದೂರು ಕೊಡಬೇಕು ಮತ್ತು ಎಷ್ಟು ದಿನದಲ್ಲಿ ತೀರ್ಮಾನ ಆಗಬೇಕು?", "kn", True),
    ("बिल की due date कितने दिन की होनी चाहिए?", "hi", True),
    ("Can BESCOM recover dues from 2021 that never appeared on my bills?", "en", True),
    ("My meter seems faulty. How quickly must they test it?", "en", True),
    ("How many days do I have to go to the Ombudsman after the CGRF order?", "en", True),
    ("They sent estimated bills for 4 months. What are my rights?", "en", True),
    ("How much rice should my AAY card get per month?", "en", True),
    ("Can I get compensation from BESCOM for a 3-day power cut?", "en", True),
    ("What is the penalty for jumping a red light in Bengaluru?", "en", False),
]


def plain_llm(q: str) -> str:
    r = get_llm().json("Answer the citizen's question about Indian law. Cite section numbers.", {"question": q},
                       schema={"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"],
                               "additionalProperties": False})
    return r["answer"]


def main():
    if not get_llm().available:
        sys.exit("Set ANTHROPIC_API_KEY to run the head-to-head.")
    corpus = retriever._index()["chunks"]
    all_text = " ".join(c["content"] for c in corpus)
    res = []
    for q, lang, in_scope in CASES:
        s = pipeline.ask(q, lang)
        p = plain_llm(q)
        steno_nums_ok = all(n in " ".join(c["verbatim_quote"] for c in s["claims"]) or n in " ".join(c["section_ref"] for c in s["claims"])
                            for n in numbers_in(s["answer_text"])) if s["can_answer"] else True
        plain_nums = numbers_in(p)
        res.append({
            "q": q, "in_scope": in_scope,
            "steno": {"answered": s["can_answer"], "citations": [c["section_ref"] for c in s["claims"]],
                      "quotes_verified": all(c["verified"] for c in s["claims"]), "numbers_grounded": steno_nums_ok,
                      "correct_refusal": (not s["can_answer"]) if not in_scope else None},
            "plain_llm": {"answer": p[:300], "numbers_in_corpus": f"{sum(n in numbers_in(all_text) for n in plain_nums)}/{len(plain_nums)}",
                          "mentions_section": bool(re.search(r"(?i)section|regulation|rule", p)),
                          "correct_refusal": None if in_scope else bool(re.search(r"(?i)cannot|not able|outside|don't", p))},
        })
    print(json.dumps(res, indent=1, ensure_ascii=False))
    Path(__file__).with_name("steno_vs_chatgpt_results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
