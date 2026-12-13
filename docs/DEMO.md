# Steno demo: 90 seconds, voice first

## The one-line pitch

**Steno turns a spoken complaint, in Kannada, Hindi or English, into a filed grievance and a legal answer that quotes the actual law, and refuses when the law it has doesn't say.**

Tagline: *From Voice to Resolution.* / *आवाज़ से समाधान तक* / *ಧ್ವನಿಯಿಂದ ಪರಿಹಾರದವರೆಗೆ*

## Why voice first (the Wispr Flow tie-in)

Wispr Flow's bet is that speaking is the fastest way to get words into a computer. Steno makes the same bet for people the forms leave out. Many citizens can explain "my fuse was pulled even though I paid" in thirty seconds of Hindi. Few can find the right BESCOM form, the right category and the right regulation. Steno puts voice at the start and paperwork at the end:

1. **Speak** the problem in your own language, code-mixed is fine.
2. Steno **understands** it (which problem, which account, which date) and asks only for what is missing. When it is unsure, it asks one short question instead of guessing.
3. It **files** a complaint letter to the right office and **answers the rights question** with the exact clause.

## The 90-second script

| Time | On screen | Say |
|---|---|---|
| 0–10 s | Login page, tap Citizen, phone + OTP | "Rukmini runs a tailoring shop in Jayanagar. Her power was cut even though she paid the bill." |
| 10–30 s | Tap the mic, speak Hindi: *"लाइनमैन ने मेरा फ्यूज़ निकाल दिया, जबकि मैंने बिल भर दिया है"* | "She just talks, in Hindi. No form, no dropdown." |
| 30–40 s | Steno picks **Disconnection** and asks for the account number; she reads it out | "Steno worked out it's a disconnection, not a billing complaint, and asks only for what's missing." |
| 40–60 s | She asks *"बिना नोटिस बिजली काट सकते हैं क्या?"*; the answer cites **Section 56(1)**, "fifteen clear days notice", with the source link | "Every legal answer quotes the actual section, word for word, and the quote is checked against the official text before it's spoken." |
| 60–70 s | Ask something out of scope ("what is the water tariff?"); Steno refuses politely | "If the law it has doesn't say, it says so. It doesn't guess." |
| 70–85 s | Read-back, confirm, letter preview; switch to the officer dashboard and show the case in the queue | "The complaint goes to the right BESCOM office, and the officer sees it with a deadline." |
| 85–90 s | Back to the tagline | "From voice to resolution." |

Keep a pre-recorded backup video of this exact run on the laptop in case the venue network fails.

## Headline numbers (say only measured ones)

Measured offline with `eval/` (no API keys). With keys the LLM path is used and must be measured again before quoting it:

- **Complaint type, spoken-style test set:** holdout 20/36 → **35/36** (v21 → v21.2); dev 45/60 → 60/60.
- **Out-of-scope questions refused:** blind 3/5 (v20) → **5/5**.
- **Quotes verified word for word against the official text:** **100%** on every split (no unverified quote is ever read out).
- **Steno vs a plain chatbot:** run `python ../../eval/steno_vs_chatgpt.py` with an LLM key. It scores cited section, verbatim quote, grounded numbers and correct refusal for both. Quote that table only after running it.

Do not claim "accuracy 95%" from the dev split: it was used while building.

## Before you go on stage

```bash
cd ~/steno/apps/api
../../.venv/bin/python ../../scripts/preflight.py --live     # on the venue Wi-Fi, 10 minutes before
```

Every line should say OK. If speech says `browser_fallback`, the Sarvam key is missing or out of credit. The browser's own speech recognition still works, but Kannada is weaker.

## Likely judge questions

- **"Isn't this just ChatGPT with a prompt?"** No. Answers come only from 351 verified sections (Electricity Act, KERC regulations, NFSA, office lists), every quote is checked against the source text, and it refuses outside them. `steno_vs_chatgpt.py` shows the difference.
- **"What if it mishears?"** Common mishearings are fixed (फस → फ्यूज़). Every field is read back before filing. When the AI and the keyword check disagree on the complaint type, Steno asks one either/or question.
- **"Who maintains the law?"** The corpus is files with source URLs and verification dates. `ingest_laws` rebuilds the index and fingerprints it, and `/health/rag` shows which version is live.
