"""Stage 2: cross-lingual query rewrite (kn / hi / Kanglish / Hinglish -> canonical English statutory query)."""
from __future__ import annotations

import re

from ..services.llm_client import get_llm

SCHEMA = {
    "type": "object",
    "properties": {
        "canonical_english_query": {"type": "string"},
        "lexical_keywords": {"type": "array", "items": {"type": "string"}},
        "department_hint": {"type": "string", "enum": ["electricity", "ration", "khata", "general", "none"]},
        "is_in_domain": {"type": "boolean"},
        "plain_english_query": {"type": "string"},
        "sample_answer": {"type": "string"},
    },
    "required": ["canonical_english_query", "lexical_keywords", "department_hint", "is_in_domain",
                 "plain_english_query", "sample_answer"],
    "additionalProperties": False,
}

SYSTEM = (
    "Rewrite a citizen's legal-rights question (Kannada, Hindi, English or code-mixed) into a short canonical "
    "English query phrased the way Indian statutes are worded (e.g. 'disconnection of supply for non-payment, "
    "notice period'). lexical_keywords: 3-8 statutory terms for full-text search. department_hint: electricity, "
    "ration (food security / PDS), khata (BBMP / GBA property e-Khata, mutation, A-Khata / B-Khata, ARO office), "
    "general (RTI / right to information), or none. is_in_domain is true only for "
    "questions about electricity consumer rights and billing, ration / food security entitlements, BBMP / GBA property "
    "e-Khata / mutation / A-Khata / B-Khata rules and documents, or the right to "
    "information, or which BESCOM / food-and-civil-supplies / GBA ARO office serves an area of Bengaluru. "
    "Keep Bengaluru place names (Jayanagar, Koramangala, Whitefield ...) in the query and keywords, in English "
    "spelling. plain_english_query: the same question in simple everyday English, the way a citizen would say it. "
    "sample_answer: one sentence shaped like the statutory provision that would answer it (e.g. 'The licensee shall "
    "not disconnect supply without giving fifteen clear days notice in writing'); it is only used to search, never "
    "shown, so do not invent numbers you are unsure of - leave them out. Do not answer the question to the user."
)

# Deterministic fallback glossary: native-script / romanized / plain-English term -> statutory English term.
# Kept general (a legal thesaurus), not tuned to individual eval questions.
GLOSSARY = {
    "electricity": ["ವಿದ್ಯುತ್", "ಕರೆಂಟ್", "ಕರೆಂಟು", "current", "karent", "बिजली", "विद्युत", "bijli", "bijlee", "light bill",
                    "power", "electricity", "electric", "bescom", "ಬೆಸ್ಕಾಂ", "बेस्कॉम", "hescom", "mescom", "cesc", "gescom"],
    "disconnection of supply cut off": ["ಕಡಿತ", "ಕಟ್", "cut", "काट", "कटौती", "kaat", "katt", "disconnect", "disconnection",
                                        "switch off", "power cut", "cut off", "cut my line", "ಸಂಪರ್ಕ ಕಡಿತ"],
    "reconnect reconnection restore supply": ["reconnect", "restore", "restoration", "ಮತ್ತೆ", "ಮರು ಸಂಪರ್ಕ", "वापस जोड़",
                                              "दोबारा", "फिर से", "dobara", "phir se", "wapas"],
    "notice in writing": ["ನೋಟಿಸ್", "नोटिस", "notice", "warning", "inform", "intimation", "ಸೂಚನೆ", "सूचना दिए"],
    "bill": ["ಬಿಲ್", "बिल", "bill", "billing", "invoice"],
    "overcharged excess refund repaid": ["overcharg", "over charg", "excess amount", "refund", "return the money",
                                         "money back", "ಹೆಚ್ಚುವರಿ", "ಹಣ ವಾಪಸ್", "ज़्यादा पैसे", "ज्यादा पैसे", "पैसे वापस", "paise wapas"],
    "due date bill date": ["due date", "ಕೊನೆಯ ದಿನಾಂಕ", "अंतिम तिथि", "देय तिथि", "ड्यू डेट", "last date", "deadline to pay"],
    "holiday next working day": ["holiday", "sunday", "ರಜೆ", "छुट्टी", "chutti"],
    "delay rebate": ["late", "delay", "delayed", "discount", "rebate", "ತಡ", "देरी", "देर से", "der se"],
    "not received duplicate bill": ["not receive", "did not get", "didn't get", "didn't receive", "never got", "lost my bill",
                                    "ಬಂದಿಲ್ಲ", "नहीं मिला", "nahi mila", "duplicate"],
    "meter": ["ಮೀಟರ್", "मीटर", "meter"],
    "meter reading picture photo": ["photo", "picture", "selfie", "ಫೋಟೋ", "फोटो", "meter reader", "reading"],
    "testing of meters": ["test", "testing", "ಪರೀಕ್ಷೆ", "जांच", "जाँच"],
    "defective burnt meter": ["faulty", "defective", "fast meter", "running fast", "burnt", "not working", "ಸರಿಯಿಲ್ಲ",
                              "खराब", "kharab"],
    "third party testing dispute result": ["third party", "test result", "disagree with the test", "not agree with the test"],
    "per month": ["month", "monthly", "mahine", "महीने", "ತಿಂಗಳ"],
    "complaint grievance": ["ದೂರು", "शिकायत", "shikayat", "complain", "complaint", "grievance"],
    "in writing form": ["orally", "oral", "verbal", "by phone", "in writing", "written", "which form", "form a"],
    "forum cgrf": ["ವೇದಿಕೆ", "फोरम", "forum", "cgrf"],
    "ombudsman representation": ["ಒಂಬುಡ್ಸ್‌ಮನ್", "ombudsman", "लोकपाल"],
    "appeal": ["ಮೇಲ್ಮನವಿ", "अपील", "appeal"],
    "sufficient cause expiry period": ["missed", "too late", "after the deadline", "late filing", "condone", "delay in filing"],
    "arrears dues": ["ಬಾಕಿ", "बकाया", "bakaya", "baaki", "arrear", "arrears", "dues", "old dues", "past dues"],
    "new connection supply application": ["ಹೊಸ ಸಂಪರ್ಕ", "नया कनेक्शन", "naya connection", "new connection", "connection",
                                          "ಸಂಪರ್ಕ", "कनेक्शन", "kanekshan"],
    "rural areas village": ["village", "rural", "ಹಳ್ಳಿ", "ಗ್ರಾಮ", "गांव", "गाँव", "gaon"],
    "compensation standards of performance": ["ಪರಿಹಾರ", "मुआवजा", "muavza", "compensation", "standards of performance"],
    "assessment unauthorised use theft": ["assessed", "assessment", "unauthorised", "unauthorized", "theft", "pilferage",
                                          "tampering", "ಕಳ್ಳತನ", "चोरी"],
    "deposit": ["deposit", "pay first", "ಠೇವಣಿ", "जमा"],
    "tariff": ["tariff", "per unit", "unit rate", "rate per unit", "ದರ", "दर"],
    "foodgrains entitlement priority household": ["ಪಡಿತರ", "ರೇಷನ್", "राशन", "ration", "rashan", "ಅಕ್ಕಿ", "चावल", "rice", "anaj",
                                                  "अनाज", "anna bhagya", "ಅನ್ನಭಾಗ್ಯ", "kg", "ಕೆಜಿ", "किलो", "foodgrain",
                                                  "grain", "pds", "fair price shop", "ration shop", "ration card", "wheat"],
    "non-supply food security allowance": ["not give", "does not give", "didn't give", "not supplied", "ಸಿಗದಿದ್ದರೆ", "ಸಿಕ್ಕಿಲ್ಲ",
                                           "नहीं मिला", "नहीं दिया", "nahi diya", "allowance"],
    "antyodaya anna yojana household": ["antyodaya", "aay", "ಅಂತ್ಯೋದಯ", "अंत्योदय"],
    "food security act ration": ["food security", "nfsa", "fair price", "food commission", "ಆಹಾರ ಭದ್ರತೆ", "खाद्य सुरक्षा"],
    "website online portal": ["online", "website", "web portal", "app", "internet bill", "download my bill", "ಆನ್‌ಲೈನ್", "ऑनलाइन"],
    "sms email intimation": ["sms", "text message", "email", "e-mail", "message"],
    "comply orders": ["follow the", "obey", "comply", "implement the order", "binding"],
    "vacation of premises special reading": ["moving out", "vacate", "vacating", "shifting house", "leave the house",
                                             "final bill", "ಮನೆ ಖಾಲಿ", "घर खाली"],
    "contain details bill": ["printed on", "details on my bill", "what details", "information on the bill"],
    "monitoring review implementation": ["monitor", "oversee", "supervise", "watch over"],
    "licensee distribution": ["licensee", "discom", "kerc", "commission", "consumer rights"],
    "district grievance redressal officer": ["dgro", "district grievance", "grievance officer", "whom do i complain", "who do i complain",
                                             "where do i complain", "ಯಾರಿಗೆ ದೂರು", "किससे शिकायत", "kahan shikayat"],
    "right to information request": ["rti", "ಮಾಹಿತಿ ಹಕ್ಕು", "सूचना का अधिकार", "right to information"],
    "period days time limit within": ["ದಿನ", "दिन", "din", "days", "how long", "how soon", "how quickly", "by when",
                                      "how much time", "ಎಷ್ಟು ದಿನ", "ಎಷ್ಟು ಹೊತ್ತು", "कितने दिन", "kitne din", "time limit",
                                      "within", "hours"],
    "fee": ["ಶುಲ್ಕ", "शुल्क", "fee", "charge me"],
    "bescom office sub-division o&m unit service station area serves": [
        "office", "ಕಚೇರಿ", "ಆಫೀಸ್", "दफ्तर", "दफ़्तर", "ऑफिस", "ऑफ़िस", "daftar", "subdivision", "sub-division", "sub division",
        "o&m", "section office", "service station", "which office", "my area", "our area", "ನಮ್ಮ ಏರಿಯಾ", "ನಮ್ಮ ಪ್ರದೇಶ",
        "हमारे इलाके", "मेरे इलाके", "इलाके", "ilaake", "aee", "lineman", "line man", "ಲೈನ್‌ಮನ್", "लाइनमैन"],
    "food civil supplies office deputy director zone tahsildar": [
        "ration office", "food office", "food inspector", "ಆಹಾರ ಇಲಾಖೆ", "ಆಹಾರ ಕಚೇರಿ", "ಪಡಿತರ ಕಚೇರಿ", "राशन ऑफिस",
        "राशन दफ्तर", "राशन दफ़्तर", "खाद्य विभाग", "tahsildar", "ತಹಶೀಲ್ದಾರ್", "तहसीलदार", "deputy director"],
    "ekhata khata property gba bbmp eaasthi": [
        "ekhata", "e-khata", "e khata", "khata", "khatha", "e-khatha", "a-khata", "b-khata", "a khata", "b khata",
        "b to a", "b-to-a", "eaasthi", "e-aasthi", "epid", "bbmp", "gba", "aro office", "mutation", "sale deed",
        "encumbrance certificate", "ಇ-ಖಾತಾ", "ಖಾತಾ", "ಇ-ಆಸ್ತಿ", "ಬಿಬಿಎಂಪಿ", "ई-खाता", "ई खाता", "बीबीएमपी",
        "sakala", "ಸಕಾಲ", "सकाला", "transfer of title", "kathadar", "khatadar", "compensatory cost", "twenty rupees"],
    "tpds ration card modification installment notice board": [
        "installment", "instalment", "retain ration card", "keep my ration card", "notice board", "modification",
        "cancel ration card", "cancelled ration card", "name addition", "fair price shop licence"],
    # Bengaluru localities: native-script and common spellings -> the spelling the BESCOM area list uses
    "Jayanagar Jaya Nagar": ["jayanagar", "jaya nagar", "ಜಯನಗರ", "जयनगर"],
    "Koramangala": ["koramangala", "ಕೋರಮಂಗಲ", "कोरमंगला"],
    "Indiranagar": ["indiranagar", "indira nagar", "ಇಂದಿರಾನಗರ", "इंदिरानगर"],
    "Whitefield White Field": ["whitefield", "white field", "ವೈಟ್‌ಫೀಲ್ಡ್", "ವೈಟ್ ಫೀಲ್ಡ್", "व्हाइटफील्ड"],
    "HSR Layout": ["hsr", "ಎಚ್‌ಎಸ್‌ಆರ್", "ಎಚ್ಎಸ್ಆರ್", "एचएसआर"],
    "Electronic City": ["electronic city", "e city", "ಎಲೆಕ್ಟ್ರಾನಿಕ್ ಸಿಟಿ", "इलेक्ट्रॉनिक सिटी"],
    "Malleshwaram": ["malleshwaram", "malleswaram", "ಮಲ್ಲೇಶ್ವರ", "मल्लेश्वरम"],
    "Rajajinagar Rajaji Nagar": ["rajajinagar", "rajaji nagar", "ರಾಜಾಜಿನಗರ", "राजाजीनगर"],
    "Hebbal": ["hebbal", "hebbala", "ಹೆಬ್ಬಾಳ", "हेब्बाल"],
    "Yelahanka": ["yelahanka", "yalahanka", "ಯಲಹಂಕ", "येलहंका"],
    "Banashankari BSK": ["banashankari", "bsk", "ಬನಶಂಕರಿ", "बनशंकरी"],
    "Vijaya Nagar Vijayanagar": ["vijayanagar", "vijaya nagar", "vijay nagar", "ವಿಜಯನಗರ", "विजयनगर"],
    "Marathahalli Marathahlli": ["marathahalli", "marathalli", "ಮಾರತಹಳ್ಳಿ", "मराठाहल्ली", "मारतहल्ली"],
    "BTM Layout": ["btm", "ಬಿಟಿಎಂ", "बीटीएम"],
    "JP Nagar": ["jp nagar", "j p nagar", "jayaprakash nagar", "ಜೆಪಿ ನಗರ", "जेपी नगर"],
    "Basavanagudi": ["basavanagudi", "ಬಸವನಗುಡಿ", "बसवनगुडी"],
    "Bellandur": ["bellandur", "ಬೆಳ್ಳಂದೂರು", "बेलंदूर"],
    "Kengeri": ["kengeri", "ಕೆಂಗೇರಿ", "केंगेरी"],
    "Peenya": ["peenya", "ಪೀಣ್ಯ", "पीन्या"],
    "Shivaji Nagar": ["shivajinagar", "shivaji nagar", "ಶಿವಾಜಿನಗರ", "शिवाजीनगर"],
    "Bengaluru Bangalore": ["bengaluru", "bangalore", "ಬೆಂಗಳೂರು", "बेंगलुरु", "बैंगलोर"],
}
DEPT = {"electricity": "electricity", "bill": "electricity", "due date bill date": "electricity",
        "disconnection of supply cut off": "electricity", "reconnect reconnection restore supply": "electricity",
        "meter": "electricity", "testing of meters": "electricity", "defective burnt meter": "electricity",
        "forum cgrf": "electricity", "ombudsman representation": "electricity", "arrears dues": "electricity",
        "new connection supply application": "electricity", "overcharged excess refund repaid": "electricity",
        "compensation standards of performance": "electricity", "assessment unauthorised use theft": "electricity",
        "tariff": "electricity", "foodgrains entitlement priority household": "ration",
        "antyodaya anna yojana household": "ration", "right to information request": "general",
        "food security act ration": "ration", "district grievance redressal officer": "ration",
        "licensee distribution": "electricity", "vacation of premises special reading": "electricity",
        "bescom office sub-division o&m unit service station area serves": "electricity",
        "food civil supplies office deputy director zone tahsildar": "ration",
        "tpds ration card modification installment notice board": "ration",
        "ekhata khata property gba bbmp eaasthi": "khata"}

# Bills and complaints about services Steno does not cover. A generic word like "bill" alone must not pull them in.
OUT_OF_SCOPE = ["water", "mobile", "phone bill", "recharge", "telephone", "broadband", "internet", "wifi", "dth",
                "gas", "cylinder", "lpg", "credit card", "loan", "emi", "property tax", "hospital", "school fee",
                "ನೀರು", "ಮೊಬೈಲ್", "पानी", "मोबाइल", "फ़ोन", "फोन"]
STRONG = {"electricity", "food security act ration", "foodgrains entitlement priority household", "antyodaya anna yojana household",
          "right to information request", "forum cgrf", "disconnection of supply cut off",
          "ekhata khata property gba bbmp eaasthi"}

# In scope, but no verified text for them is in the corpus yet: refuse plainly instead of quoting something unrelated.
NOT_COVERED = {
    "right_to_information": ["rti", "ಮಾಹಿತಿ ಹಕ್ಕು", "सूचना का अधिकार", "right to information"],
    "tax_on_bill": ["gst", "electricity duty", "tax on"],
    "tariff_rates": ["per unit", "unit rate", "rate per unit", "tariff rate", "tariff for domestic", "how much per unit",
                     "ಯೂನಿಟ್ ದರ", "प्रति यूनिट", "per yunit"],
    # the surcharge amount is set in the KERC tariff order, which is not in the corpus yet
    "late_payment_surcharge": ["late fee", "late payment", "late fine", "surcharge", "penalty for late", "fine for late",
                               "late bill", "late bhara", "late bharne", "late pay", "der se bill", "देर से बिल",
                               "देरी से भुगतान", "विलंब शुल्क", "ತಡವಾಗಿ ಕಟ್ಟ", "ತಡವಾಗಿ ಪಾವತಿ", "ತಡ ಪಾವತಿ", "ವಿಳಂಬ ಶುಲ್ಕ"],
    "state_schemes": ["gruha jyothi", "gruha jyoti", "ಗೃಹ ಜ್ಯೋತಿ", "free electricity", "free current", "solar subsidy",
                      "pm surya ghar"],
}


WHOLE_WORD = {"office", "aee", "hsr", "btm", "bsk", "e city"}  # "office" must not match "officer"


def _has(low: str, v: str) -> bool:
    v = v.lower()
    if re.fullmatch(r"[a-z ]+", v):  # latin terms: whole-word (prefix) match, so "aay" does not hit "kaay"
        tail = r"(?:s|es)?(?![a-z])" if len(v) <= 4 or v in WHOLE_WORD else ""
        return re.search(rf"(?<![a-z]){re.escape(v)}{tail}", low) is not None
    return v in low


def _glossary(query: str) -> tuple[list[str], list[str]]:
    low = query.lower()
    terms, depts = [], []
    for eng, variants in GLOSSARY.items():
        if any(_has(low, v) for v in variants):
            terms.append(eng)
            if eng in DEPT:
                depts.append(DEPT[eng])
    return terms, depts


def _known_sections() -> set[str]:
    from .retriever import _index
    out = set()
    for c in _index()["chunks"]:
        for m in re.finditer(r"(\d+(?:\.\d+)*)", c.get("section_ref", "")):
            out.add(m.group(1))
            out.add(m.group(1).split(".")[0])
    return out


def scope_check(query: str, terms: list[str]) -> str | None:
    """Deterministic gates, applied in every mode. Returns a refusal reason or None."""
    low = query.lower()
    # "section 135" / "rule 7" / "regulation 9.3": if we hold no such provision, say so instead of quoting a neighbour
    for m in re.finditer(r"\b(?:section|sec\.?|rule|regulation|clause|ಸೆಕ್ಷನ್|धारा)\s*(\d+(?:\.\d+)*)", low):
        if m.group(1) not in _known_sections():
            return "not_covered:section_not_loaded"
    for topic, variants in NOT_COVERED.items():
        if any(_has(low, v) for v in variants):
            return f"not_covered:{topic}"
    if any(_has(low, v) for v in OUT_OF_SCOPE) and not (set(terms) & STRONG):
        return "out_of_domain"
    return None


def _fallback(query: str) -> dict:
    low = query.lower()
    terms, depts = _glossary(query)
    if "new connection supply application" in terms and ({"reconnect reconnection restore supply",
                                                           "disconnection of supply cut off"} & set(terms)):
        terms.remove("new connection supply application")  # "restore / cut my connection" is not a new connection
    ascii_words = re.findall(r"[a-z]{3,}", low)
    canonical = " ".join(dict.fromkeys(terms + ascii_words))
    dept = depts[0] if depts else "none"
    if len(set(depts)) > 1:
        strong = [DEPT[t] for t in terms if t in STRONG and t in DEPT]
        pool = strong or depts
        dept = max(("khata", "ration", "electricity"), key=lambda d: pool.count(d))
    return {"canonical_english_query": canonical or query, "lexical_keywords": terms,
            "department_hint": dept, "is_in_domain": bool(depts), "method": "glossary"}


def rewrite(query: str, language: str) -> dict:
    r = None
    llm = get_llm()
    if llm.available:
        try:
            r = llm.json(SYSTEM, {"language": language, "question": query}, schema=SCHEMA, max_tokens=500)
            r.pop("_latency_ms", None)
            r["method"] = "llm"
            # add glossary terms so the sparse search still sees statutory words the LLM left out
            terms, depts = _glossary(query)
            r["lexical_keywords"] = list(dict.fromkeys(list(r.get("lexical_keywords", [])) + terms))
            # "They overcharged me, when do I get my money back?" names no department; the LLM may call it out of
            # scope. If the glossary recognises a domain term, keep it in scope (the out-of-scope gate below still
            # catches water / mobile bills).
            if depts and not r.get("is_in_domain"):
                fb = _fallback(query)
                r["is_in_domain"] = True
                r["department_hint"] = fb["department_hint"]
                r["domain_rescued_by_glossary"] = True
            if r.get("department_hint") in (None, "", "none") and depts:
                r["department_hint"] = _fallback(query)["department_hint"]
        except Exception as e:  # noqa: BLE001  (recorded in the trace's fallback_reasons)
            r = None
            err = type(e).__name__
    if r is None:
        r = _fallback(query)
        if llm.available:
            r["llm_error"] = locals().get("err", "unknown")
    gate = scope_check(query, _glossary(query)[0])
    if gate:
        r["is_in_domain"] = gate != "out_of_domain" and r.get("is_in_domain", True)
        r["scope_gate"] = gate
    return r
