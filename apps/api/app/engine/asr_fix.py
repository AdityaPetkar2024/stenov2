"""Clean a speech-to-text transcript before anything reads it.

Speech recognition slips in predictable ways on these complaints: "फ्यूज़" heard as "फस" / "फूस", "fuse" as "fuz",
Kannada "ಫ್ಯೂಸ್" as "ಪ್ಯೂಸ್". Only whole-word slips with one clear meaning in this domain are fixed, and every fix is
returned so the trace shows what changed. The citizen's own words are kept as spoken in the chat; the cleaned text is
what the classifier and the field extractor read.
"""
from __future__ import annotations

import re

# (pattern, replacement, note). Patterns are whole words; Devanagari/Kannada word edges are spaces or punctuation.
_EDGE_L = r"(?<![\wऀ-ॿಀ-೿])"
_EDGE_R = r"(?![\wऀ-ॿಀ-೿])"
FIXES = [
    (r"फस|फूस|फ्यूस|फुज़|फ्यूझ", "फ्यूज़", "fuse (hi)"),
    (r"fuz|fuze|fyuj|fyuz|phuse", "fuse", "fuse (romanized)"),
    (r"ಪ್ಯೂಸ್|ಫ್ಯೂಜ್|ಫ್ಯುಸ್", "ಫ್ಯೂಸ್", "fuse (kn)"),
    (r"लाइन ?मन|लाईनमैन|लाइनमेन", "लाइनमैन", "lineman (hi)"),
    (r"line ?men|lineman|line man", "lineman", "lineman (en)"),
    (r"बेसकॉम|बेस्काम|बैस्कॉम", "बेस्कॉम", "BESCOM (hi)"),
    (r"bescon|bascom|beskom|bescam", "BESCOM", "BESCOM (en)"),
    (r"ಬೆಸ್ಕಮ್|ಬೆಸ್ಕೋಮ್", "ಬೆಸ್ಕಾಂ", "BESCOM (kn)"),
    (r"मिटर|मीटार", "मीटर", "meter (hi)"),
    (r"ಮೀಟ್ರು|ಮಿಟರ್", "ಮೀಟರ್", "meter (kn)"),
]
_COMPILED = [(re.compile(_EDGE_L + f"(?:{p})" + _EDGE_R, re.I), r, n) for p, r, n in FIXES]


def clean(text: str) -> tuple[str, list[str]]:
    out, notes = text or "", []
    for rx, rep, note in _COMPILED:
        new = rx.sub(rep, out)
        if new.lower() != out.lower():  # "lineman" -> "lineman" is not a fix
            notes.append(note)
        out = new
    return re.sub(r"\s+", " ", out).strip(), notes
