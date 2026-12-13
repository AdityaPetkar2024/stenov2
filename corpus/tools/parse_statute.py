"""Turn pdftotext -layout output of an official statute into section/sub-section chunks.

Text is copied as printed; only page furniture (page numbers, running headers) is removed and line
wraps are joined. Sub-sections become child chunks; provisos stay with the sub-section they follow.
"""
from __future__ import annotations

import re


def clean_lines(text: str, header_patterns: list[str]) -> list[str]:
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            out.append("")
            continue
        if re.fullmatch(r"-?\s*\d+\s*-?", s) or re.fullmatch(r"_+", s):
            continue
        if any(re.fullmatch(p, s) for p in header_patterns):
            continue
        out.append(s)
    return out


def join(lines: list[str], break_re: str | None = None) -> str:
    buf = ""
    for s in lines:
        if not s:
            buf += "\n"
            continue
        if break_re and re.match(break_re, s) and buf and not buf.endswith("\n"):
            buf += "\n"
        if buf and not buf.endswith("\n"):
            if buf.endswith("-") and not buf.endswith(" -") and s[:1].islower():
                buf += s
                continue
            buf += " "
        buf += s
    # paragraphs: collapse runs of blank lines
    buf = re.sub(r"\n{2,}", "\n\n", buf)
    return "\n".join(re.sub(r"[ \t]+", " ", p).strip() for p in buf.split("\n")).strip()


def split_sections(text: str, heading_re: str) -> dict[str, dict]:
    """heading_re must have groups: num, heading. Returns {num: {heading, body}}."""
    out = {}
    ms = list(re.finditer(heading_re, text, re.M))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        num = m.group("num")
        if num in out:  # first occurrence wins only if it is the longer one (skip table-of-contents hits)
            if len(text[m.end():end]) <= len(out[num]["body"]):
                continue
        out[num] = {"heading": m.group("heading").strip(" .:-()"), "body": text[m.end():end].strip(" :-\n")}
    return out


def split_subsections(body: str) -> list[tuple[str | None, str]]:
    """Split on '(1)', '(2)' at paragraph starts. Text before the first marker is kept with it."""
    # an amended sub-section is printed as "3[(5) ...": that is a sub-section start even mid-line
    parts = re.split(r"\n(?=(?:\d+\[)?\(\d+[A-Z]?\)\s)|\s(?=\d+\[\(\d+[A-Z]?\)\s)", "\n" + body.strip())
    res = []
    for p in parts:
        p = re.sub(r"\s*\n\s*", " ", p).strip()
        if not p:
            continue
        m = re.match(r"(?:\d+\[)?\((\d+[A-Z]?)\)", p)
        k = m.group(1) if m else None
        prev = res[-1][0] if res else None
        if res and (k is None or (prev and int(re.sub(r"\D", "", k)) <= int(re.sub(r"\D", "", prev)))):
            res[-1] = (prev, res[-1][1] + " " + p)  # cross-reference like "(1)" inside a clause: keep together
            continue
        res.append((k, p))
    return res
