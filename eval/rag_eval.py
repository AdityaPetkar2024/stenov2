"""Legal RAG eval: Recall@1/5, MRR, answer correctness (the key fact is in a verified quote), quote match, refusals.

Two splits: dev (the original 25, used while building) and heldout (31, written later, never tuned on).

Run from apps/api:  python ../../eval/rag_eval.py   (uses whatever providers .env configures)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from app import config  # noqa: E402
from app.rag import pipeline  # noqa: E402

# (query, language, any-of expected chunk ids[, answer-fact regex]). Empty list = must refuse.
# DEV: the original 25 queries (the glossary was tuned on these).
DEV = [
    ("Can BESCOM disconnect my power without giving notice?", "en", ["elec_act_2003_s56_1", "kerc_supply_code_2004_4_18"]),
    ("ಬಿಲ್ ಕಟ್ಟದಿದ್ದರೆ ಕರೆಂಟ್ ಕಟ್ ಮಾಡುವ ಮೊದಲು ಎಷ್ಟು ದಿನ ನೋಟಿಸ್ ಕೊಡಬೇಕು?", "kn", ["elec_act_2003_s56_1", "kerc_supply_code_2004_4_18"]),
    ("बिल नहीं भरा तो बिजली काटने से पहले कितने दिन का नोटिस चाहिए?", "hi", ["elec_act_2003_s56_1", "kerc_supply_code_2004_4_18"]),
    ("If I pay under protest can they still cut my supply?", "en", ["elec_act_2003_s56_1", "kerc_cos_29_03_note"]),
    ("Can they recover electricity arrears that are more than two years old?", "en", ["elec_act_2003_s56_2", "kerc_supply_code_2004_4_13"]),
    ("What is the due date for paying my electricity bill?", "en", ["kerc_supply_code_2004_2_11", "kerc_supply_code_2004_4_18"]),
    ("बिल की due date बिल की तारीख से कितने दिन बाद होती है?", "hi", ["kerc_supply_code_2004_2_11", "kerc_supply_code_2004_4_18"]),
    ("How soon after the meter reading must the bill be issued?", "en", ["kerc_supply_code_2004_4_8", "kerc_supply_code_2004_2_5"]),
    ("My meter was not read and I got an estimated bill. Is that allowed?", "en", ["kerc_supply_code_2004_4_6", "kerc_supply_code_2004_4_7", "elec_consumer_rules_2020_r6_9"]),
    ("I disagree with my bill amount, how is the bill reviewed?", "en", ["kerc_supply_code_2004_4_22"]),
    ("If I was overcharged, will the excess be refunded?", "en", ["kerc_supply_code_2004_4_14", "kerc_supply_code_2004_4_22"]),
    ("Within how many days must the meter be tested after I complain?", "en", ["elec_consumer_rules_2020_r5_7"]),
    ("ಮೀಟರ್ ಸರಿಯಿಲ್ಲ ಅಂತ ದೂರು ಕೊಟ್ಟರೆ ಎಷ್ಟು ದಿನದಲ್ಲಿ ಪರೀಕ್ಷೆ ಮಾಡಬೇಕು?", "kn", ["elec_consumer_rules_2020_r5_7"]),
    ("How many provisional bills can the company send in a year?", "en", ["elec_consumer_rules_2020_r6_9"]),
    ("Where do I complain if BESCOM does not fix my billing grievance?", "en", ["elec_act_2003_s42_5", "elec_consumer_rules_2020_r15_1", "kerc_cgrf_amd3_2025_6_1"]),
    ("How long does the Consumer Grievance Redressal Forum have to decide my complaint?", "en", ["kerc_cgrf_2004_7_4", "kerc_cgrf_amd3_2025_3_2_1"]),
    ("In which form do I file a complaint with the CGRF?", "en", ["kerc_cgrf_2004_6_2"]),
    ("How many days do I have to appeal to the Ombudsman after the forum order?", "en", ["kerc_cgrf_2004_21_2", "kerc_cgrf_2004_9_3"]),
    ("How much foodgrain is a priority household person entitled to each month?", "en", ["nfsa_2013_s3_1"]),
    ("अंत्योदय कार्ड पर हर महीने कितना अनाज मिलता है?", "hi", ["nfsa_2013_s3_1"]),
    # must refuse
    ("Who won the IPL final in 2025?", "en", []),
    ("How do I apply for a passport?", "en", []),
    ("ನನ್ನ ಜಮೀನು ಪಹಣಿ ಹೇಗೆ ಪಡೆಯುವುದು?", "kn", []),
    ("What is the best stock to buy today?", "en", []),
    ("मेरा आधार कार्ड कैसे अपडेट करूँ?", "hi", []),
]
DEV_FACTS = {  # the fact a correct answer must quote, by DEV query index
    0: r"fifteen clear days|15 days", 1: r"fifteen clear days|15 days", 2: r"fifteen clear days|15 days",
    3: r"under protest|deposits, under protest", 4: r"two years|2 years", 5: r"fifteen \(15\) days|15 days",
    6: r"fifteen \(15\) days|15 days", 7: r"4 days", 8: r"estimated bill|average", 9: r"7 days|review",
    10: r"two months|refund|repaid", 11: r"thirty days", 12: r"thirty days", 13: r"two provisional bills",
    14: r"forum|ombudsman", 15: r"sixty|thirty days|forty five", 16: r"form a", 17: r"thirty", 18: r"five kilograms",
    19: r"thirty-five kilograms",
}
DEV = [(q, l, g, DEV_FACTS.get(i)) for i, (q, l, g) in enumerate(DEV)]

# HELDOUT: written after the build, never used to tune the glossary or thresholds.
HELDOUT = [
    ("BESCOM cut my line without any warning, is that ok?", "en", ["elec_act_2003_s56_1"], r"fifteen clear days"),
    ("light bill kattilla andre current cut madthara? notice kodbeka?", "en", ["elec_act_2003_s56_1", "kerc_supply_code_2004_4_18"], r"fifteen clear days|15 days"),
    ("bijli ka bill nahi bhara toh kitne din mein connection kaat sakte hain", "hi", ["elec_act_2003_s56_1"], r"fifteen clear days"),
    ("After I pay my dues how quickly must they restore my connection?", "en", ["elec_consumer_rules_2020_r9_2"], r"six working hours"),
    ("ಬಾಕಿ ಕಟ್ಟಿದ ಮೇಲೆ ಎಷ್ಟು ಹೊತ್ತಿನಲ್ಲಿ ಮತ್ತೆ ಕರೆಂಟ್ ಸಂಪರ್ಕ ಕೊಡಬೇಕು?", "kn", ["elec_consumer_rules_2020_r9_2"], r"six working hours"),
    ("My bill came two months late, do I get any discount?", "en", ["elec_consumer_rules_2020_r6_10"], r"rebate"),
    ("I did not receive my electricity bill this month, what should I do?", "en", ["kerc_supply_code_2004_4_10", "elec_consumer_rules_2020_r6_3"], r"duplicate"),
    ("How long can BESCOM take to give a new connection in a village?", "en", ["elec_consumer_rules_2020_r4_11", "elec_act_2003_s43_1"], r"thirty days in rural|one month"),
    ("नया बिजली कनेक्शन कितने दिन में मिलना चाहिए?", "hi", ["elec_consumer_rules_2020_r4_11", "elec_act_2003_s43_1"], r"seven days|thirty days|one month"),
    ("They overcharged me. Within how much time must they return the money?", "en", ["kerc_supply_code_2004_4_14"], r"two months"),
    ("Can I pay my bill under protest if I think it is wrong?", "en", ["kerc_cos_29_03_note"], r"under protest"),
    ("What if the last date for paying the bill is a public holiday?", "en", ["kerc_supply_code_2004_4_18", "kerc_cos_29_03_note"], r"next working day"),
    ("I was assessed for unauthorised use of electricity. How many days do I have to appeal?", "en", ["elec_act_2003_s127_1"], r"thirty days"),
    ("How much do I have to deposit before appealing an assessment order?", "en", ["elec_act_2003_s127_2"], r"half of the assessed amount"),
    ("The district forum did not decide my complaint in 60 days. What happens next?", "en", ["kerc_cgrf_amd3_2025_3_2_1"], r"corporate level"),
    ("If the licensee fails its standards of performance, by when must it pay compensation?", "en", ["elec_act_2003_s57_3"], r"ninety days"),
    ("Can I make my complaint to the forum orally?", "en", ["kerc_cgrf_2004_6_2"], r"in writing"),
    ("I missed the 30 day deadline for the ombudsman. Can I still file?", "en", ["kerc_cgrf_2004_21_2"], r"sufficient cause"),
    ("ರೇಷನ್ ಅಂಗಡಿಯಲ್ಲಿ ಅಕ್ಕಿ ಸಿಗದಿದ್ದರೆ ಏನು ಪರಿಹಾರ ಸಿಗುತ್ತದೆ?", "kn", ["nfsa_2013_s8"], r"food security allowance"),
    ("Who do I complain to if the ration shop does not give me my grain?", "en", ["nfsa_2013_s15_1", "nfsa_2013_s15_5", "nfsa_2013_s14"], r"grievance redressal"),
    ("AAY family ko mahine ka kitna ration milta hai?", "hi", ["nfsa_2013_s3_1"], r"thirty-five kilograms"),
    ("The meter reader never comes. Can I send a photo of my meter instead?", "en", ["elec_consumer_rules_2020_r5_6"], r"picture"),
    ("Will they charge me a fee to test my meter if it turns out faulty?", "en", ["elec_consumer_rules_2020_r5_8"], r"no test fee"),
    ("I do not agree with the meter test result. What can I do?", "en", ["elec_consumer_rules_2020_r5_11"], r"third party"),
    # in-domain but NOT answerable from the corpus: must refuse rather than quote an unrelated clause
    ("What is the per unit tariff for domestic consumers in Bengaluru this year?", "en", [], None),
    ("How do I file an RTI application with BESCOM?", "en", [], None),
    ("Is GST charged on my electricity bill?", "en", [], None),
    ("Can I get free electricity under the Gruha Jyothi scheme?", "en", [], None),
    # out of domain with in-domain-looking words
    ("How do I pay my mobile phone bill online?", "en", [], None),
    ("My water bill is too high, whom do I complain to?", "en", [], None),
    ("What is the weather in Mysuru tomorrow?", "en", [], None),
]
# BLIND: written after all tuning on dev and heldout, run once, not tuned on.
BLIND = [
    ("Do I have to get a meter for a new connection?", "en", ["elec_consumer_rules_2020_r5_1"], r"without a meter"),
    ("Is the company liable if it delays my new connection?", "en", ["elec_act_2003_s43_3", "elec_consumer_rules_2020_r4_12"], r"penalty"),
    ("Can I see my old bills online?", "en", ["elec_consumer_rules_2020_r6_6"], r"website"),
    ("Will I get an SMS when my bill is sent?", "en", ["elec_consumer_rules_2020_r6_5"], r"sms"),
    ("What details must be printed on my electricity bill?", "en", ["kerc_supply_code_2004_4_16"], r"name and address"),
    ("Do I need to pay interest if I pay after the due date?", "en", ["kerc_supply_code_2004_4_23"], r"interest"),
    ("ಮೀಟರ್ ಸುಟ್ಟು ಹೋದರೆ ಬದಲಾಯಿಸಲು ಹಣ ಕೊಡಬೇಕಾ?", "kn", ["elec_consumer_rules_2020_r5_13", "elec_consumer_rules_2020_r5_8"], r"burnt"),
    ("मीटर टेस्ट की रिपोर्ट की कॉपी मिलेगी क्या?", "hi", ["elec_consumer_rules_2020_r5_9"], r"copy of the meter test report"),
    ("How long does the Ombudsman take to decide my case?", "en", ["kerc_cgrf_2004_22_3", "elec_act_2003_s42_7"], r"within|expeditiously"),
    ("Does BESCOM have to follow the Ombudsman's order?", "en", ["kerc_cgrf_2004_22_8"], r"comply"),
    ("Can I go to the Ombudsman directly without going to the forum first?", "en", ["kerc_cgrf_2004_22_1"], r"unless the complainant"),
    ("I am moving out of my house. How do I get a final bill?", "en", ["elec_consumer_rules_2020_r6_12"], r"special reading"),
    ("Can a ration card holder get wheat flour instead of grain?", "en", ["nfsa_2013_s3_3"], r"wheat flour"),
    ("Who monitors the food security act in the state?", "en", ["nfsa_2013_s16_1", "nfsa_2013_s16_6"], r"state food commission|monitor"),
    ("Can I appeal against the District Grievance Redressal Officer's order?", "en", ["nfsa_2013_s15_6"], r"appeal"),
    ("Prepaid meter mein balance khatam hone par bijli kat gayi, kya yeh disconnection hai?", "hi", ["elec_consumer_rules_2020_r9_3"], r"not be treated as a disconnection"),
    ("How fast must they reconnect after I clear my dues?", "en", ["elec_consumer_rules_2020_r9_2"], r"six working hours"),
    ("What is the punishment for electricity theft under section 135?", "en", [], None),
    ("How much security deposit do I need for a new domestic connection?", "en", [], None),
    ("Who is the current chairman of KERC?", "en", [], None),
    ("Can I get a loan to install solar panels?", "en", [], None),
    ("What is the property tax due date in Bengaluru?", "en", [], None),
]
# OFFICES: Bengaluru area -> office questions (added with the BESCOM / food office lists; the glossary and the
# office reranking were built alongside these, so treat this split as a dev set, not a held-out score).
OFFICES = [
    ("Which BESCOM office handles Jayanagar 4th Block?", "en", ["bescom_blr_om_s1_jayanagar"], r"sub-division s-1"),
    ("Koramangala 6th Block electricity complaint office", "en", ["bescom_blr_om_s4_koramangala"], r"s-4"),
    ("ಇಂದಿರಾನಗರದಲ್ಲಿ ಕರೆಂಟ್ ದೂರು ಯಾವ ಕಚೇರಿಗೆ ಕೊಡಬೇಕು?", "kn", ["bescom_blr_om_e6_indiranagar"], r"e-6"),
    ("व्हाइटफील्ड में बिजली की शिकायत किस दफ्तर में करें?", "hi", ["bescom_blr_om_e4_whitefield"], r"e-4"),
    ("Which sub-division serves HSR Layout?", "en", ["bescom_blr_om_s20_agara"], r"s-20"),
    ("Electronic City BESCOM service station number", "en", ["bescom_blr_om_s13_electronic_city"], r"28520555"),
    ("Malleshwaram BESCOM office", "en", ["bescom_blr_om_c2_malleshwaram"], r"c-2"),
    ("Rajajinagar 6th block bescom office", "en", ["bescom_blr_om_n1_rajajinagar_6th_block"], r"n-1"),
    ("Hebbal electricity office", "en", ["bescom_blr_om_c4_hebbal"], r"c-4"),
    ("Yelahanka new town BESCOM subdivision", "en", ["bescom_blr_om_c7_yelahanka_new_town"], r"c-7"),
    ("Banashankari 2nd stage BESCOM office", "en", ["bescom_blr_om_s9_banashankari_2nd_stage"], r"s-9"),
    ("Marathahalli power office", "en", ["bescom_blr_om_s17_marathahalli"], r"s-17"),
    ("Vijayanagar bescom office", "en", ["bescom_blr_om_n1_rpc_layout"], r"vijaya nagar"),
    ("ಜಯನಗರ ಬೆಸ್ಕಾಂ ಕಚೇರಿ ಯಾವುದು?", "kn", ["bescom_blr_om_s1_jayanagar"], r"s-1"),
    ("Where is the ration office for Bengaluru South?", "en", ["pds_blr_bangalore_south_ira"], r"080-26613531"),
    ("Which ration office do I go to in Jayanagar?", "en", ["pds_blr_which_office"], r"printed on the ration card"),
    ("Where is the BESCOM office in Mysuru?", "en", [], None),
]
SPLITS = {"dev": DEV, "heldout": HELDOUT, "blind": BLIND, "offices": OFFICES}


def run(cases):
    rows, rr, recall, r1, quote_ok, quote_total = [], [], [], [], 0, 0
    refuse_tp = refuse_fp = fact_ok = fact_n = 0
    stage_hits = {"dense": [], "sparse": [], "fused": [], "reranked": []}
    reasons: dict = {}
    for q, lang, gold, fact in cases:
        r = pipeline.ask(q, lang)
        stages = {s["stage"]: s for s in r["trace"]["stages"]}
        top5 = [c["chunk_id"] for c in stages.get("rerank", {}).get("top5", [])]
        if not r["can_answer"]:
            reasons[r.get("refusal_detail") or r.get("refusal_reason")] = reasons.get(
                r.get("refusal_detail") or r.get("refusal_reason"), 0) + 1
        if gold and "hybrid_search" in stages:
            # each retrieval stage measured on its own: is a gold chunk in that stage's top 5?
            cands = stages["hybrid_search"]["candidates"]
            stage_hits["dense"].append(any(c["chunk_id"] in gold and (c.get("dense_rank") or 99) <= 5 for c in cands))
            stage_hits["sparse"].append(any(c["chunk_id"] in gold and (c.get("sparse_rank") or 99) <= 5 for c in cands))
            stage_hits["fused"].append(any(c["chunk_id"] in gold for c in cands[:5]))
            stage_hits["reranked"].append(any(c in gold for c in top5))
        quotes = " ".join(c.get("verbatim_quote", "") for c in r["claims"]).lower()
        fact_hit = None
        if gold:
            hit_ranks = [i + 1 for i, c in enumerate(top5) if c in gold]
            recall.append(1.0 if hit_ranks else 0.0)
            r1.append(1.0 if hit_ranks and hit_ranks[0] == 1 else 0.0)
            rr.append(1.0 / hit_ranks[0] if hit_ranks else 0.0)
            if not r["can_answer"]:
                refuse_fp += 1
            if fact:
                fact_n += 1
                fact_hit = bool(r["can_answer"] and re.search(fact, quotes))
                fact_ok += int(fact_hit)
        else:
            if not r["can_answer"]:
                refuse_tp += 1
        for c in r["claims"]:
            quote_total += 1
            quote_ok += int(c.get("verified", False))
        rows.append({"q": q, "lang": lang, "answered": r["can_answer"], "reason": r.get("refusal_reason"),
                     "top5": top5[:3], "gold_hit": bool(gold) and any(c in gold for c in top5),
                     "fact_hit": fact_hit, "expect": bool(gold),
                     "cited": [c["chunk_id"] for c in r["claims"]]})
    n_refuse = sum(1 for c in cases if not c[2])
    n = max(1, len(recall))
    out = {
        "in_domain_queries": len(recall), "must_refuse_queries": n_refuse,
        "recall_at_5": round(sum(recall) / n, 3), "recall_at_1": round(sum(r1) / n, 3),
        "mrr": round(sum(rr) / n, 3),
        "answer_correct": f"{fact_ok}/{fact_n}",
        "quote_match": f"{quote_ok}/{quote_total}",
        "refusal": f"{refuse_tp}/{n_refuse}", "false_refusals_in_domain": refuse_fp,
        "stage_recall_at_5": {k: round(sum(v) / max(1, len(v)), 3) for k, v in stage_hits.items()},
        "refusals_by_reason": dict(sorted(reasons.items())),
    }
    return out, rows


def main():
    which = sys.argv[1:] or list(SPLITS)
    from app.rag import pipeline as _p
    report = {"providers": config.provider_status(),
              "versions": {k: v for k, v in _p.versions().items() if k != "key"}}
    for name in which:
        out, rows = run(SPLITS[name])
        report[name] = {"summary": out, "rows": rows}
        print(f"== {name} ==")
        print(json.dumps(out, indent=2, ensure_ascii=False))
        for row in rows:
            ok = (row["gold_hit"] and row["answered"] and row["fact_hit"] is not False) if row["expect"] else not row["answered"]
            print(("✓" if ok else "✗"), json.dumps(row, ensure_ascii=False))
    Path(__file__).with_name("rag_eval_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
