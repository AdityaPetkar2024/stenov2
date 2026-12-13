"""Rough Devanagari / Kannada -> Latin romaniser, only for matching place names ("गोपीनगर" -> "gopinagar")."""
from __future__ import annotations

_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h", "क़": "k", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "d", "ढ़": "rh", "फ़": "f",
    "ಕ": "k", "ಖ": "kh", "ಗ": "g", "ಘ": "gh", "ಙ": "n", "ಚ": "ch", "ಛ": "chh", "ಜ": "j", "ಝ": "jh", "ಞ": "n",
    "ಟ": "t", "ಠ": "th", "ಡ": "d", "ಢ": "dh", "ಣ": "n", "ತ": "t", "ಥ": "th", "ದ": "d", "ಧ": "dh", "ನ": "n",
    "ಪ": "p", "ಫ": "ph", "ಬ": "b", "ಭ": "bh", "ಮ": "m", "ಯ": "y", "ರ": "r", "ಲ": "l", "ಳ": "l", "ವ": "v",
    "ಶ": "sh", "ಷ": "sh", "ಸ": "s", "ಹ": "h",
}
_VOW = {
    "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऋ": "ri",
    "ಅ": "a", "ಆ": "a", "ಇ": "i", "ಈ": "i", "ಉ": "u", "ಊ": "u", "ಎ": "e", "ಏ": "e", "ಐ": "ai", "ಒ": "o", "ಓ": "o",
    "ಔ": "au", "ಋ": "ri",
}
_MATRA = {
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ृ": "ri", "ॉ": "o",
    "ಾ": "a", "ಿ": "i", "ೀ": "i", "ು": "u", "ೂ": "u", "ೆ": "e", "ೇ": "e", "ೈ": "ai", "ೊ": "o", "ೋ": "o", "ೌ": "au",
    "ೃ": "ri",
}
_VIRAMA = {"्", "್"}
_NASAL = {"ं": "n", "ँ": "n", "ಂ": "m", "ಃ": "h", "ः": "h"}


def romanise(text: str) -> str:
    out: list[str] = []
    for word in text.split():
        w: list[str] = []
        pending = False  # a consonant waiting for its vowel
        for ch in word:
            if ch in _CONS:
                if pending:
                    w.append("a")
                w.append(_CONS[ch]); pending = True
            elif ch in _MATRA:
                w.append(_MATRA[ch]); pending = False
            elif ch in _VIRAMA or ch == "‌" or ch == "‍":
                pending = False
            elif ch in _VOW:
                if pending:
                    w.append("a")
                w.append(_VOW[ch]); pending = False
            elif ch in _NASAL:
                if pending:
                    w.append("a")
                last = word.endswith(ch) and word.index(ch) == len(word) - 1
                w.append("m" if ch == "ಂ" and last else ("n" if ch in ("ಂ", "ं", "ँ") else _NASAL[ch])); pending = False
            elif ch == "़":
                continue
            else:
                if pending:
                    w.append("a")
                pending = False
                w.append(ch)
        # Kannada keeps the final vowel ("ನಗರ" -> nagara); Hindi drops it ("नगर" -> nagar)
        if pending and any("ಀ" <= c <= "೿" for c in word):
            w.append("a")
        out.append("".join(w))
    return " ".join(out)
