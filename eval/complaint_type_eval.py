"""Complaint-type eval: does Steno put a spoken grievance on the right procedure card?

Two splits, both written on 2026-12-12 BEFORE the v21.2 classifier changes, the way people speak (Hindi, Kannada,
English, romanized, code-mixed), with speech-to-text slips such as "फस" for "फ्यूज़":
  dev      (60): used while improving the classifier. Its scores are optimistic.
  holdout  (36): never looked at while improving; run once at the end. This is the honest number.

Expected: one card id, or "ask" when the sentence does not say which problem (Steno should ask, not guess).

Run from apps/api:  python ../../eval/complaint_type_eval.py   (uses whatever LLM .env configures)
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from app import config  # noqa: E402
from app.engine import classify, intake  # noqa: E402

B, N, D, M, C, ASK = ("elec_billing_bescom_ka", "elec_no_supply_bescom_ka", "elec_disconnection_bescom_ka",
                      "elec_meter_fault_bescom_ka", "elec_new_connection_bescom_ka", "ask")

CASES = [
    # --- billing
    ("इस महीने का बिजली बिल 6000 रुपये आया है, हमेशा 800 आता था", "hi", B),
    ("bill bahut zyada aaya hai, pichle mahine se teen guna", "hi", B),
    ("ಈ ತಿಂಗಳು ಕರೆಂಟ್ ಬಿಲ್ ತುಂಬಾ ಜಾಸ್ತಿ ಬಂದಿದೆ, ನಾಲ್ಕು ಸಾವಿರ", "kn", B),
    ("My electricity bill came as 9400 rupees, usually it is around 1200", "en", B),
    ("they charged me for units I never used, the reading on the bill is wrong", "en", B),
    ("बिल में रीडिंग गलत लिखी है, मीटर पर 4520 है और बिल में 5900", "hi", B),
    ("light bill jasti bandide sir, average bill kottiddare", "kn", B),
    ("bijli ka bill galat hai, average bill bhej diya bina reading ke", "hi", B),
    ("ಬಿಲ್ ಅಲ್ಲಿ ಹಳೆ ಬಾಕಿ ಸೇರಿಸಿದ್ದಾರೆ, ನಾನು ಅದನ್ನು ಕಟ್ಟಿದ್ದೆ", "kn", B),
    ("I got a bill of 15000 for a one room house", "en", B),
    ("दो महीने से बिल नहीं आया और अब एक साथ 7000 का बिल भेज दिया", "hi", B),
    ("bill mein arrears jod diye jo maine pehle hi bhar diye the", "hi", B),
    # --- no supply
    ("कल रात से बिजली नहीं है, पूरे मोहल्ले में अंधेरा है", "hi", N),
    ("teen din se light nahi aa rahi, transformer jal gaya", "hi", N),
    ("ನಿನ್ನೆಯಿಂದ ಕರೆಂಟ್ ಇಲ್ಲ, ಯಾರೂ ಬಂದಿಲ್ಲ", "kn", N),
    ("There has been no power in our street since yesterday evening", "en", N),
    ("power keeps going every hour, voltage is very low, fans don't run", "en", N),
    ("लाइट चली गई है सुबह से, 1912 पर फोन किया कोई नहीं आया", "hi", N),
    ("current hogide beligge inda, innu banilla", "kn", N),
    ("ಟ್ರಾನ್ಸ್‌ಫಾರ್ಮರ್ ಸುಟ್ಟು ಹೋಗಿದೆ, ಎರಡು ದಿನದಿಂದ ಕರೆಂಟ್ ಬಂದಿಲ್ಲ", "kn", N),
    ("bijli gul hai kal se, poori gali mein", "hi", N),
    ("the wire fell on the road and since then no electricity in the house", "en", N),
    # --- disconnection
    ("लाइनमैन ने मेरा भी फस ले लिया, मैंने तो बिल भर दिया था", "hi", D),
    ("लाइनमैन आया और फ्यूज निकाल के ले गया, कोई नोटिस नहीं दिया", "hi", D),
    ("they cut my connection without any notice even though I paid the bill", "en", D),
    ("ಲೈನ್‌ಮ್ಯಾನ್ ಬಂದು ಫ್ಯೂಸ್ ತೆಗೆದುಕೊಂಡು ಹೋದ, ನೋಟಿಸ್ ಕೊಟ್ಟಿಲ್ಲ", "kn", D),
    ("mera connection kaat diya, bill sirf ek mahina baaki tha", "hi", D),
    ("BESCOM people came and disconnected our supply because of neighbour's dues", "en", D),
    ("ನಮ್ಮ ಮನೆ ಕನೆಕ್ಷನ್ ಕಟ್ ಮಾಡಿದ್ದಾರೆ, ಬಿಲ್ ಕಟ್ಟಿದ್ದೀನಿ", "kn", D),
    ("बिल भरने के बाद भी लाइन काट दी, अभी तक जोड़ी नहीं", "hi", D),
    ("lineman fuse tegedukondu hoda, notice kottilla", "kn", D),
    ("my meter was removed and the line disconnected for 2000 rupees pending", "en", D),
    ("बिना बताए कनेक्शन काट दिया, बच्चों की परीक्षा है", "hi", D),
    # --- meter fault
    ("मीटर बहुत तेज़ चल रहा है, पंखा भी बंद हो तो घूमता रहता है", "hi", M),
    ("the meter is running fast even when everything is switched off", "en", M),
    ("ಮೀಟರ್ ಸುಟ್ಟು ಹೋಗಿದೆ, ಹೊಸ ಮೀಟರ್ ಹಾಕಿಲ್ಲ", "kn", M),
    ("meter band pada hai do mahine se, display nahi aata", "hi", M),
    ("my meter got burnt in the rain and they want me to pay for a new one", "en", M),
    ("ಮೀಟರ್ ಓಡ್ತಾ ಇದೆ, ಲೈಟ್ ಆಫ್ ಮಾಡಿದ್ರೂ", "kn", M),
    ("मीटर जल गया है, उसकी जांच करवानी है", "hi", M),
    ("meter display is blank and the reading is stuck at the same number", "en", M),
    # --- new connection
    ("नए कनेक्शन के लिए तीन महीने पहले आवेदन किया था, अभी तक नहीं मिला", "hi", C),
    ("I applied for a new connection in March, application number 4471, still waiting", "en", C),
    ("ಹೊಸ ಕನೆಕ್ಷನ್‌ಗೆ ಅರ್ಜಿ ಹಾಕಿ ಎರಡು ತಿಂಗಳಾಯಿತು", "kn", C),
    ("naya meter lagwana hai naye ghar mein, apply kiya tha", "hi", C),
    ("we built a new house, applied for electricity connection, nobody has come", "en", C),
    ("hosa mane ge connection kodtilla, arji kottiddini", "kn", C),
    # --- tricky mixes (the specific problem wins over a passing word)
    ("बिल भर दिया फिर भी फ्यूज़ निकाल ले गए", "hi", D),
    ("meter is fast so my bill came 5000, please check the meter", "en", M),
    ("light nahi hai teen din se aur upar se bill bhi aa gaya", "hi", N),
    ("ಬಿಲ್ ಕಟ್ಟಿದ್ರೂ ಕರೆಂಟ್ ಕಟ್ ಮಾಡಿದ್ರು", "kn", D),
    ("they say the meter is tampered and gave a bill of 40000", "en", B),
    # --- not enough to tell: Steno should ask
    ("बिजली", "hi", ASK),
    ("bijli ki shikayat hai", "hi", ASK),
    ("ಕರೆಂಟ್ ಸಮಸ್ಯೆ ಇದೆ", "kn", ASK),
    ("I have a problem with BESCOM", "en", ASK),
    ("electricity complaint", "en", ASK),
    ("बिजली विभाग से परेशान हूँ", "hi", ASK),
    ("ಬೆಸ್ಕಾಂ ಬಗ್ಗೆ ದೂರು ಕೊಡಬೇಕು", "kn", ASK),
    ("help me with my electricity issue", "en", ASK),
]


HOLDOUT = [
    ("मेरे घर का बिल पिछले महीने से दुगना आ गया है जबकि कुछ नया नहीं लगाया", "hi", B),
    ("bill pe jo units likhe hain wo meter se match nahi karte", "hi", B),
    ("ನನಗೆ ಬಂದಿರುವ ಬಿಲ್ ಮೊತ್ತ ತಪ್ಪಾಗಿದೆ, ರೀಡಿಂಗ್ ತೆಗೆದುಕೊಂಡಿಲ್ಲ", "kn", B),
    ("The amount on my bill is wrong, they added a penalty I don't owe", "en", B),
    ("bill 3200 bandide, yavaglu 700 barthittu", "kn", B),
    ("मुझे बिना रीडिंग लिए अंदाज़े से बिल दे दिया", "hi", B),
    ("सुबह से बत्ती गुल है, फ्रिज का सामान खराब हो रहा है", "hi", N),
    ("kal shaam se current nahi hai ghar mein", "hi", N),
    ("ಮಧ್ಯಾಹ್ನದಿಂದ ಪವರ್ ಇಲ್ಲ, ಏರಿಯಾ ಎಲ್ಲಾ ಕತ್ತಲು", "kn", N),
    ("We have had no electricity for two days, the line man has not come", "en", N),
    ("baar baar light ja rahi hai aur voltage bahut kam hai", "hi", N),
    ("karent hogi ondu dina aaytu, yaaru attend madilla", "kn", N),
    ("लाइनमैन ने मीटर का फूस निकाल लिया और चला गया", "hi", D),
    ("connection cut kar diya bina koi notice diye", "hi", D),
    ("ಬಿಲ್ ಕಟ್ಟಿಲ್ಲ ಅಂತ ನಮ್ಮ ಮನೆ ಕರೆಂಟ್ ಕಟ್ ಮಾಡಿದರು, ಆದರೆ ನಾನು ಕಟ್ಟಿದ್ದೆ", "kn", D),
    ("They disconnected my house and took the fuse, I had paid everything", "en", D),
    ("fuse le gaye BESCOM wale, ab ghar mein andhera", "hi", D),
    ("the lineman cut the wire to my house saying there are old dues", "en", D),
    ("मीटर उल्टा-सीधा चल रहा है, रीडिंग अचानक बहुत बढ़ जाती है", "hi", M),
    ("ನನ್ನ ಮೀಟರ್ ಕೆಲಸ ಮಾಡ್ತಿಲ್ಲ, ಡಿಸ್ಪ್ಲೇ ಬರ್ತಿಲ್ಲ", "kn", M),
    ("The meter makes a burning smell and the numbers jump", "en", M),
    ("meter kharab ho gaya hai, badalwana hai", "hi", M),
    ("meter jor aagi odtide, fan off madidru", "kn", M),
    ("मीटर में चिंगारी निकली और वो बंद हो गया", "hi", M),
    ("नए घर में बिजली कनेक्शन के लिए फॉर्म भरा था, दो महीने हो गए", "hi", C),
    ("ಹೊಸ ಮೀಟರ್ ಹಾಕಿಸಲು ಅರ್ಜಿ ಕೊಟ್ಟಿದ್ದೇನೆ, ಇನ್ನೂ ಸಂಪರ್ಕ ಕೊಟ್ಟಿಲ್ಲ", "kn", C),
    ("My application for a domestic connection has been pending for 45 days", "en", C),
    ("naya connection chahiye tha, paise bhi jama kar diye, koi nahi aaya", "hi", C),
    ("बिल भी भरा था फिर भी कनेक्शन काट दिया", "hi", D),
    ("the meter is faulty, that's why the bill is so high", "en", M),
    ("बिजली की समस्या है", "hi", ASK),
    ("BESCOM ke baare mein shikayat karni hai", "hi", ASK),
    ("ವಿದ್ಯುತ್ ಬಗ್ಗೆ ದೂರು", "kn", ASK),
    ("I want to complain about electricity", "en", ASK),
    ("light ka problem hai", "hi", ASK),
    ("ಕರೆಂಟ್ ದೂರು ಕೊಡಬೇಕು", "kn", ASK),
]
SPLITS = {"dev": CASES, "holdout": HOLDOUT}


def predict(text: str, lang: str) -> str:
    found, _ = intake.extract(text, lang)
    d = classify.decide(text, found)
    return d["card"] if d["card"] and not d.get("clarify") else ASK


def run(cases):
    rows, ok, conf = [], 0, Counter()
    for text, lang, want in cases:
        got = predict(text, lang)
        hit = got == want
        ok += hit
        conf[(want, got)] += 1
        rows.append({"text": text, "lang": lang, "want": want, "got": got, "ok": hit})
    by_lang = {}
    for r in rows:
        a, n = by_lang.get(r["lang"], (0, 0))
        by_lang[r["lang"]] = (a + r["ok"], n + 1)
    return {"accuracy": round(ok / len(rows), 3), "correct": f"{ok}/{len(rows)}",
            "by_language": {k: f"{a}/{n}" for k, (a, n) in by_lang.items()},
            "wrong": [r for r in rows if not r["ok"]]}


def main():
    which = sys.argv[1:] or list(SPLITS)
    report = {"llm": config.llm_provider()}
    for name in which:
        out = run(SPLITS[name])
        report[name] = out
        print(f"== {name} ==")
        print(json.dumps({k: v for k, v in out.items() if k != "wrong"}, indent=1))
        for r in out["wrong"]:
            print("✗", r["want"], "<-", r["got"], "|", r["text"])
    Path(__file__).with_name("complaint_type_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
