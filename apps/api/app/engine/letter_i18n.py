"""The complaint letter in the citizen's language (Kannada / Hindi), built from the same confirmed fields as the
English letter with fixed templates: no machine translation of facts, so every number is copied, never rewritten.
The English letter stays the official copy sent to the department; this is the citizen's own-language copy.

Parts that have no template (Steno's audit notes, the citizen's narrative) are translated with the number-checked
translate service when a key is set, otherwise kept in English and listed in `untranslated`."""
from __future__ import annotations

from .common import fmt_amount, parse_amount

FRAME = {
    "en": {"from": "From", "to": "To", "date": "Date", "ref": "Ref", "subject": "Subject", "facts": "Facts of the case",
           "figures": "Key figures", "narrative": "Description of the problem",
           "relief": "Relief requested", "enclosures": "Enclosures", "declaration": "Declaration",
           "ipgrs": "IPGRS category", "signature": "(Signature)", "official_source": "office from the official list"},
    "kn": {"from": "ಇಂದ", "to": "ಗೆ", "date": "ದಿನಾಂಕ", "ref": "ಉಲ್ಲೇಖ", "subject": "ವಿಷಯ", "facts": "ಪ್ರಕರಣದ ವಿವರಗಳು",
           "figures": "ಮುಖ್ಯ ಅಂಕಿಅಂಶಗಳು", "narrative": "ಸಮಸ್ಯೆಯ ವಿವರ",
           "relief": "ಕೋರಿಕೆ", "enclosures": "ಲಗತ್ತುಗಳು", "declaration": "ಘೋಷಣೆ", "ipgrs": "IPGRS ವರ್ಗ",
           "signature": "(ಸಹಿ)", "official_source": "ಅಧಿಕೃತ ಪಟ್ಟಿಯಿಂದ ಕಚೇರಿ"},
    "hi": {"from": "प्रेषक", "to": "सेवा में", "date": "दिनांक", "ref": "संदर्भ", "subject": "विषय", "facts": "मामले का विवरण",
           "figures": "मुख्य आंकड़े", "narrative": "समस्या का विवरण",
           "relief": "अनुरोध", "enclosures": "संलग्नक", "declaration": "घोषणा", "ipgrs": "IPGRS श्रेणी",
           "signature": "(हस्ताक्षर)", "official_source": "आधिकारिक सूची से कार्यालय"},
}

T = {
    "kn": {
        "salutation": "ಮಾನ್ಯರೇ,",
        "intro": "{name}{loc} ಆದ ನಾನು ಈ ಕೆಳಗಿನ ದೂರನ್ನು ತಮ್ಮ ಸೂಕ್ತ ಕ್ರಮಕ್ಕಾಗಿ ಗೌರವಪೂರ್ವಕವಾಗಿ ಸಲ್ಲಿಸುತ್ತಿದ್ದೇನೆ.",
        "intro_loc": ", {locality} ನಿವಾಸಿ",
        "declaration": "ಮೇಲೆ ತಿಳಿಸಿದ ವಿವರಗಳು ನನ್ನ ತಿಳುವಳಿಕೆಯಂತೆ ಸತ್ಯ ಮತ್ತು ಸರಿಯಾಗಿವೆ ಎಂದು ಘೋಷಿಸುತ್ತೇನೆ.",
        "yours": "ತಮ್ಮ ವಿಶ್ವಾಸಿ,", "place": "ಸ್ಥಳ", "mobile": "ಮೊಬೈಲ್",
        "acct": " (ಖಾತೆ ಸಂಖ್ಯೆ {v})",
        "applied": "ನಾನು ಹೊಸ ವಿದ್ಯುತ್ ಸಂಪರ್ಕಕ್ಕೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಿದ್ದೇನೆ", "applied_on": "{d} ರಂದು ",
        "app_no": " (ಅರ್ಜಿ ಸಂಖ್ಯೆ {v})", "area": ", {v} ಪ್ರದೇಶದ ಆವರಣಕ್ಕೆ",
        "not_released": ". ಇದುವರೆಗೂ ಸಂಪರ್ಕ ನೀಡಿಲ್ಲ.",
        "bill": "ನನಗೆ ವಿದ್ಯುತ್ ಬಿಲ್ ಬಂದಿದೆ{acct}", "bill_on": "{d} ರಂದು ", "bill_amt": ", ಮೊತ್ತ ರೂ {v}",
        "bill_due": ", ಪಾವತಿ ಕೊನೆಯ ದಿನಾಂಕ {v}",
        "avg": "ಹಿಂದಿನ ತಿಂಗಳುಗಳಲ್ಲಿ ನನ್ನ ಬಿಲ್ ಸರಾಸರಿ ಸುಮಾರು ರೂ {v} ಇತ್ತು.",
        "meter": "ನನ್ನ ವಿದ್ಯುತ್ ಮೀಟರ್‌ನಲ್ಲಿ ಸಮಸ್ಯೆ ಕಂಡುಬಂದಿದೆ{acct}", "meter_what": ": {v}",
        "meter_reported": "ಈ ಸಮಸ್ಯೆಯನ್ನು {d} ರಂದು ಬೆಸ್ಕಾಂಗೆ ತಿಳಿಸಿದ್ದೆ, ಆದರೆ ಇನ್ನೂ ಪರಿಹಾರವಾಗಿಲ್ಲ.",
        "outage": "{d} ರಿಂದ ನನ್ನ ಆವರಣದಲ್ಲಿ{acct} ವಿದ್ಯುತ್ ಪೂರೈಕೆ ಇಲ್ಲ.",
        "disc": "{d} ರಂದು ನನ್ನ ಆವರಣದ{acct} ವಿದ್ಯುತ್ ಸಂಪರ್ಕ ಕಡಿತಗೊಳಿಸಲಾಯಿತು (ಫ್ಯೂಸ್ ತೆಗೆಯಲಾಯಿತು).",
        "notice": "ಕಡಿತಕ್ಕೆ ಮೊದಲು ಲಿಖಿತ ನೋಟಿಸ್ ಬಂದಿದೆಯೇ: {v}.", "paid": "ನನ್ನ ವಿದ್ಯುತ್ ಬಿಲ್ ಪಾವತಿಸಲಾಗಿತ್ತೇ: {v}.",
        "notice_yes": "ಸಂಪರ್ಕ ಕಡಿತಗೊಳಿಸುವ ಮೊದಲು ನನಗೆ ಲಿಖಿತ ನೋಟಿಸ್ ನೀಡಲಾಗಿತ್ತು.",
        "notice_no": "ಸಂಪರ್ಕ ಕಡಿತಗೊಳಿಸುವ ಮೊದಲು ನನಗೆ ಯಾವುದೇ ಲಿಖಿತ ನೋಟಿಸ್ ನೀಡಿರಲಿಲ್ಲ.",
        "paid_yes": "ನನ್ನ ವಿದ್ಯುತ್ ಬಿಲ್ ಅನ್ನು ಪೂರ್ಣವಾಗಿ ಪಾವತಿಸಲಾಗಿತ್ತು.", "paid_no": "ನನ್ನ ವಿದ್ಯುತ್ ಬಿಲ್ ಪಾವತಿಯಾಗಿರಲಿಲ್ಲ.",
        "yes": "ಹೌದು", "no": "ಇಲ್ಲ",
        "card": "ನನ್ನ ಬಳಿ{typ} ಪಡಿತರ ಚೀಟಿ ಇದೆ{no}{fam}.", "card_no": ", ಸಂಖ್ಯೆ {v}", "card_fam": ", ಚೀಟಿಯಲ್ಲಿ {v} ಜನರಿದ್ದಾರೆ",
        "card_typ": " {v}",
        "shop": "{m}ನ್ಯಾಯಬೆಲೆ ಅಂಗಡಿಯಲ್ಲಿ: {v}.", "shop_month": "{v} ತಿಂಗಳು, ",
        "kg": "ನಿಜವಾಗಿ ಸಿಕ್ಕ ಧಾನ್ಯ: {v} ಕೆಜಿ.",
        "fig_disputed": "ಆಕ್ಷೇಪಿತ ಬಿಲ್ ಮೊತ್ತ: ರೂ {v}", "fig_avg": "ಹಿಂದಿನ ಸರಾಸರಿ ಬಿಲ್: ರೂ {v}",
        "ev_photo": "ವಿದ್ಯುತ್ ಬಿಲ್‌ನ ಫೋಟೋ (ಈ ದೂರಿನೊಂದಿಗೆ ಸೇರಿಸಲಾಗಿದೆ)", "ev_bill": "{d} ದಿನಾಂಕದ ವಿದ್ಯುತ್ ಬಿಲ್‌ನ ಪ್ರತಿ",
        "ev_recent": "ಖಾತೆ ಸಂಖ್ಯೆ ಇರುವ ಇತ್ತೀಚಿನ ವಿದ್ಯುತ್ ಬಿಲ್‌ನ ಪ್ರತಿ", "ev_earlier": "{d} ರಂದು ನೀಡಿದ ಹಿಂದಿನ ದೂರಿನ ಉಲ್ಲೇಖ",
        "ev_ack": "ಸಂಪರ್ಕ ಅರ್ಜಿಯ ಸ್ವೀಕೃತಿ", "ev_notice": "ಬಂದ ನೋಟಿಸ್‌ನ ಪ್ರತಿ", "ev_receipt": "ಬಿಲ್ ಪಾವತಿಯ ರಸೀದಿ",
        "ev_card": "ಪಡಿತರ ಚೀಟಿಯ ಪ್ರತಿ",
        "khata_rec": "ನಾನು ಜಿಬಿಎ ಇ-ಆಸ್ತಿಯಲ್ಲಿ ಆಸ್ತಿ ಇ-ಖಾತಾ ದಾಖಲೆ / ಅರ್ಜಿ ಹೊಂದಿದ್ದೇನೆ{no}{on}.",
        "khata_no": " (ಆಸ್ತಿ ePID / ಅರ್ಜಿ ಸಂಖ್ಯೆ {v})",
        "khata_on": ", ಅರ್ಜಿ ದಿನಾಂಕ {v}",
        "khata_prob": "ಇ-ಖಾತಾ ದೂರಿನ ಸ್ವರೂಪ: {v}.",
        "ev_deed": "ನೋಂದಾಯಿತ ಕ್ರಯಪತ್ರ ಮತ್ತು ಪ್ರಸ್ತುತ SAS ಆಸ್ತಿ ತೆರಿಗೆ ಪಾವತಿ ರಸೀದಿಯ ಪ್ರತಿ",
        "ev_ekhata": "ಆಸ್ತಿ ePID ಇರುವ ಜಿಬಿಎ ಇ-ಆಸ್ತಿ ಕರಡು ಇ-ಖಾತಾ / ಅರ್ಜಿ ಸ್ವೀಕೃತಿ",
        "timeline_note": "ಆದಷ್ಟು ಬೇಗ ಲಿಖಿತ ಉತ್ತರ ನೀಡಬೇಕೆಂದು ಕೋರುತ್ತೇನೆ. {days} ದಿನಗಳಲ್ಲಿ ಪರಿಹಾರವಾಗದಿದ್ದರೆ {forum} ಅನ್ನು ಸಂಪರ್ಕಿಸುತ್ತೇನೆ.",
        "timeline": "ದೂರನ್ನು {days} ದಿನಗಳೊಳಗೆ ಪರಿಹರಿಸಿ ಲಿಖಿತ ಉತ್ತರ ನೀಡಬೇಕೆಂದು ಕೋರುತ್ತೇನೆ; ಇಲ್ಲದಿದ್ದರೆ {forum} ಅನ್ನು ಸಂಪರ್ಕಿಸುತ್ತೇನೆ.",
    },
    "hi": {
        "salutation": "महोदय / महोदया,",
        "intro": "मैं, {name}{loc}, आपकी उचित कार्रवाई के लिए निम्नलिखित शिकायत सादर प्रस्तुत करता/करती हूँ।",
        "intro_loc": ", निवासी {locality}",
        "declaration": "मैं घोषणा करता/करती हूँ कि ऊपर दिए गए तथ्य मेरी जानकारी के अनुसार सत्य और सही हैं।",
        "yours": "भवदीय,", "place": "स्थान", "mobile": "मोबाइल",
        "acct": " (अकाउंट आईडी {v})",
        "applied": "मैंने नए बिजली कनेक्शन के लिए आवेदन किया", "applied_on": "{d} को ",
        "app_no": " (आवेदन संख्या {v})", "area": ", {v} क्षेत्र के परिसर के लिए",
        "not_released": "। अब तक कनेक्शन नहीं दिया गया है।",
        "bill": "मुझे बिजली का बिल मिला{acct}", "bill_on": "{d} को ", "bill_amt": ", राशि रु {v}",
        "bill_due": ", भुगतान की अंतिम तिथि {v}",
        "avg": "पिछले महीनों में मेरा बिल औसतन लगभग रु {v} था।",
        "meter": "मेरे बिजली मीटर में समस्या दिखी{acct}", "meter_what": ": {v}",
        "meter_reported": "मैंने {d} को यह समस्या BESCOM को बताई थी, पर अब तक हल नहीं हुई।",
        "outage": "{d} से मेरे परिसर में{acct} बिजली की आपूर्ति नहीं है।",
        "disc": "{d} को मेरे परिसर{acct} की बिजली काट दी गई (फ्यूज़ निकाल लिया गया)।",
        "notice": "कनेक्शन काटने से पहले लिखित नोटिस मिला: {v}।", "paid": "मेरा अपना बिजली बिल भरा हुआ था: {v}।",
        "notice_yes": "कनेक्शन काटने से पहले मुझे लिखित नोटिस दिया गया था।",
        "notice_no": "कनेक्शन काटने से पहले मुझे कोई लिखित नोटिस नहीं दिया गया।",
        "paid_yes": "मेरा अपना बिजली बिल पूर्ण रूप से जमा था।", "paid_no": "मेरा अपना बिजली बिल जमा नहीं था।",
        "yes": "हाँ", "no": "नहीं",
        "card": "मेरे पास{typ} राशन कार्ड है{no}{fam}।", "card_no": ", संख्या {v}", "card_fam": ", कार्ड पर {v} सदस्य हैं",
        "card_typ": " {v}",
        "shop": "{m}उचित मूल्य की दुकान पर: {v}।", "shop_month": "{v} महीने में, ",
        "kg": "वास्तव में मिला अनाज: {v} किलो।",
        "fig_disputed": "विवादित बिल राशि: रु {v}", "fig_avg": "पिछला औसत बिल: रु {v}",
        "ev_photo": "बिजली बिल की फ़ोटो (इस शिकायत के साथ अपलोड)", "ev_bill": "{d} दिनांक के बिजली बिल की प्रति",
        "ev_recent": "अकाउंट आईडी वाले हाल के बिजली बिल की प्रति", "ev_earlier": "{d} को की गई पिछली शिकायत का संदर्भ",
        "ev_ack": "कनेक्शन आवेदन की पावती", "ev_notice": "मिले नोटिस की प्रति", "ev_receipt": "बिल भुगतान की रसीद",
        "ev_card": "राशन कार्ड की प्रति",
        "khata_rec": "मेरा GBA ई-आस्थि पोर्टल पर संपत्ति ई-खाता रिकॉर्ड / आवेदन है{no}{on}।",
        "khata_no": " (प्रॉपर्टी ePID / आवेदन संख्या {v})",
        "khata_on": ", आवेदन दिनांक {v}",
        "khata_prob": "ई-खाता शिकायत का विवरण: {v}।",
        "ev_deed": "पंजीकृत विक्रय विलेख (Sale Deed) और चालू SAS संपत्ति कर रसीद की प्रति",
        "ev_ekhata": "प्रॉपर्टी ePID दर्शाने वाली GBA ई-आस्थि ड्राफ़्ट ई-खाता / आवेदन पावती",
        "timeline_note": "कृपया जल्द से जल्द लिखित उत्तर दें। यदि {days} दिनों में शिकायत हल नहीं होती, तो मैं {forum} से संपर्क करूँगा/करूँगी।",
        "timeline": "कृपया शिकायत {days} दिनों के भीतर हल करके लिखित उत्तर दें, अन्यथा मैं {forum} से संपर्क करूँगा/करूँगी।",
    },
}

# Hindi subject and request per complaint type (Kannada ones live in the procedure cards).
CARD_HI = {
    "elec_billing_bescom_ka": ("बिजली बिल की दोबारा जाँच के लिए अनुरोध",
                               "मीटर रीडिंग और बिल की दोबारा जाँच करें और संशोधित बिल या जाँच का परिणाम लिखित में दें।"),
    "elec_no_supply_bescom_ka": ("बिजली आपूर्ति न होने की शिकायत",
                                 "बिजली बहाल करें और कारण तथा बहाली का समय लिखित में बताएँ।"),
    "elec_disconnection_bescom_ka": ("उचित कारण या नोटिस के बिना कनेक्शन काटने (फ्यूज़ निकालने) की शिकायत",
                                     "कनेक्शन बहाल करें और जिस बकाया व नोटिस के आधार पर काटा गया, उसकी तारीख सहित लिखित जानकारी दें।"),
    "elec_meter_fault_bescom_ka": ("खराब बिजली मीटर की शिकायत",
                                   "मीटर की जाँच करें, हस्ताक्षरित जाँच रिपोर्ट दें और आगे के बिलों में समायोजन करें।"),
    "elec_new_connection_bescom_ka": ("नए बिजली कनेक्शन में देरी की शिकायत",
                                      "कनेक्शन दें, या देरी का कारण और कनेक्शन देने की तारीख लिखित में बताएँ।"),
    "ration_pds_ka": ("राष्ट्रीय खाद्य सुरक्षा अधिनियम के तहत हक़ का पूरा अनाज न मिलने की शिकायत",
                      "बताए गए महीने/महीनों का पूरा हक़ का अनाज दें और की गई कार्रवाई की लिखित जानकारी दें।"),
    "ekhata_gba_ka": ("GBA ई-आस्थि पर संपत्ति ई-खाता / म्यूटेशन आवेदन के संबंध में शिकायत",
                      "ई-आस्थि पर जमा संपत्ति दस्तावेज़ों की जाँच करें, लंबित/अस्वीकृत ई-खाता या संशोधन समस्या का समाधान करें और कर्नाटक सकाला अधिनियम की धारा 5 के तहत लिखित आदेश दें।"),
}
FORUM = {  # the official name stays in brackets so the office can still be identified
    "kn": {"Consumer Grievance Redressal Forum (CGRF - Form A)": "ಗ್ರಾಹಕ ಕುಂದುಕೊರತೆ ನಿವಾರಣಾ ವೇದಿಕೆ (CGRF - Form A)",
           "District Grievance Redressal Officer (NFSA s.15)": "ಜಿಲ್ಲಾ ಕುಂದುಕೊರತೆ ನಿವಾರಣಾ ಅಧಿಕಾರಿ (NFSA s.15)",
           "Deputy Commissioner (Revenue) / Sakala Competent Officer (Sakala Act s.10)": "ಉಪ ಆಯುಕ್ತರು (ಕಂದಾಯ) / ಸಕಾಲ ಸಕ್ಷಮ ಅಧಿಕಾರಿ (Sakala Act s.10)"},
    "hi": {"Consumer Grievance Redressal Forum (CGRF - Form A)": "उपभोक्ता शिकायत निवारण फ़ोरम (CGRF - Form A)",
           "District Grievance Redressal Officer (NFSA s.15)": "ज़िला शिकायत निवारण अधिकारी (NFSA s.15)",
           "Deputy Commissioner (Revenue) / Sakala Competent Officer (Sakala Act s.10)": "उपायुक्त (राजस्व) / सकाला सक्षम अधिकारी (Sakala Act s.10)"},
}


import re  # noqa: E402

ID_LABEL = {"kn": {"Account ID / RR No.": "ಖಾತೆ ಸಂಖ್ಯೆ", "Application No.": "ಅರ್ಜಿ ಸಂಖ್ಯೆ", "Ration Card No.": "ಪಡಿತರ ಚೀಟಿ ಸಂಖ್ಯೆ",
                   "Property ePID / Application No.": "ಆಸ್ತಿ ePID / ಅರ್ಜಿ ಸಂಖ್ಯೆ"},
            "hi": {"Account ID / RR No.": "अकाउंट आईडी", "Application No.": "आवेदन संख्या", "Ration Card No.": "राशन कार्ड संख्या",
                   "Property ePID / Application No.": "प्रॉपर्टी ePID / आवेदन संख्या"}}
# Steno's own check notes, by their fixed English wording; numbers are copied from the match, never re-typed.
FLAG_T = [
    (re.compile(r"^Bill of Rs ([\d,.]+) is ([\d.]+)x the previous average of Rs ([\d,.]+)\.$"),
     {"kn": "ರೂ {0} ಬಿಲ್ ಹಿಂದಿನ ಸರಾಸರಿ ರೂ {2} ರ {1} ಪಟ್ಟು ಇದೆ.", "hi": "रु {0} का बिल पिछले औसत रु {2} का {1} गुना है।"}),
    (re.compile(r"^Only (\d+) days between bill date and due date\.$"),
     {"kn": "ಬಿಲ್ ದಿನಾಂಕ ಮತ್ತು ಪಾವತಿ ಕೊನೆಯ ದಿನಾಂಕದ ನಡುವೆ ಕೇವಲ {0} ದಿನಗಳು.", "hi": "बिल की तारीख और अंतिम तिथि के बीच केवल {0} दिन।"}),
    (re.compile(r"^Meter complaint made (\d+) days ago; test not done within 30 days\.$"),
     {"kn": "ಮೀಟರ್ ದೂರು {0} ದಿನಗಳ ಹಿಂದೆ ನೀಡಲಾಗಿದೆ; 30 ದಿನಗಳಲ್ಲಿ ಪರೀಕ್ಷೆ ಆಗಿಲ್ಲ.", "hi": "मीटर की शिकायत {0} दिन पहले की गई; 30 दिनों में जाँच नहीं हुई।"}),
    (re.compile(r"^Applied (\d+) days ago; the limit for a (\w+) area is (\d+) days\.$"),
     {"kn": "{0} ದಿನಗಳ ಹಿಂದೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಲಾಗಿದೆ; {1} ಪ್ರದೇಶಕ್ಕೆ ಮಿತಿ {2} ದಿನಗಳು.", "hi": "{0} दिन पहले आवेदन किया; {1} क्षेत्र के लिए सीमा {2} दिन है।"}),
    (re.compile(r"^Citizen says their own bill was paid, yet the supply \(fuse\) was cut\.$"),
     {"kn": "ತಮ್ಮ ಬಿಲ್ ಪಾವತಿಸಿದ್ದರೂ ವಿದ್ಯುತ್ (ಫ್ಯೂಸ್) ಕಡಿತಗೊಳಿಸಲಾಗಿದೆ ಎಂದು ನಾಗರಿಕರು ತಿಳಿಸಿದ್ದಾರೆ.",
      "hi": "नागरिक के अनुसार उनका बिल भरा हुआ था, फिर भी बिजली (फ्यूज़) काट दी गई।"}),
]


def _flag(text: str, lang: str):
    for rx, tpl in FLAG_T:
        m = rx.match(text)
        if m:
            return tpl[lang].format(*m.groups())
    return None


def _amt(v: str) -> str:
    a = parse_amount(v)
    return fmt_amount(a) if a is not None else v


def _value(k: str, v: str, lang: str) -> str:
    from .questions import VALUE_LABELS
    if k in VALUE_LABELS:
        return VALUE_LABELS[k].get(v, {}).get(lang) or VALUE_LABELS[k].get(v, {}).get("en", v)
    return v


def facts(card_id: str, f: dict[str, str], lang: str) -> list[str]:
    s = T[lang]
    yn = lambda v: s.get((v or "").strip().lower(), v or "")  # noqa: E731
    acct = s["acct"].format(v=f["account_id"]) if f.get("account_id") else ""
    out: list[str] = []
    if f.get("application_date") or f.get("application_number"):
        x = (s["applied_on"].format(d=f["application_date"]) if f.get("application_date") else "") + s["applied"]
        if f.get("application_number"):
            x += s["app_no"].format(v=f["application_number"])
        if f.get("area_type"):
            x += s["area"].format(v=f["area_type"])
        out.append(x + s["not_released"])
    if f.get("bill_date") or f.get("disputed_amount"):
        x = (s["bill_on"].format(d=f["bill_date"]) if f.get("bill_date") else "") + s["bill"].format(acct=acct)
        if f.get("disputed_amount"):
            x += s["bill_amt"].format(v=_amt(f["disputed_amount"]))
        if f.get("due_date"):
            x += s["bill_due"].format(v=f["due_date"])
        out.append(x + ("." if lang == "kn" else "।"))
        if f.get("previous_avg_amount"):
            out.append(s["avg"].format(v=_amt(f["previous_avg_amount"])))
    if f.get("meter_problem") or f.get("complaint_date"):
        x = s["meter"].format(acct=acct) + (s["meter_what"].format(v=f["meter_problem"]) if f.get("meter_problem") else "")
        out.append(x + ("." if lang == "kn" else "।"))
        if f.get("complaint_date"):
            out.append(s["meter_reported"].format(d=f["complaint_date"]))
    if f.get("outage_since"):
        out.append(s["outage"].format(d=f["outage_since"], acct=acct))
    if f.get("disconnection_date"):
        out.append(s["disc"].format(d=f["disconnection_date"], acct=acct))
        if f.get("notice_received"):
            v = (f["notice_received"] or "").strip().lower()
            out.append(s["notice_" + v] if v in ("yes", "no") else s["notice"].format(v=yn(f["notice_received"])))
        if f.get("bill_paid"):
            v = (f["bill_paid"] or "").strip().lower()
            out.append(s["paid_" + v] if v in ("yes", "no") else s["paid"].format(v=yn(f["bill_paid"])))
    if card_id.startswith("ration"):
        typ = s["card_typ"].format(v=_value("ration_card_type", f["ration_card_type"], lang)) if f.get("ration_card_type") else ""
        no = s["card_no"].format(v=f["ration_card_number"]) if f.get("ration_card_number") else ""
        fam = s["card_fam"].format(v=f["family_members"]) if f.get("family_members") else ""
        out.append(s["card"].format(typ=typ, no=no, fam=fam))
        if f.get("ration_problem"):
            m = s["shop_month"].format(v=f["ration_month"]) if f.get("ration_month") else ""
            out.append(s["shop"].format(m=m, v=_value("ration_problem", f["ration_problem"], lang)))
        if f.get("ration_received_kg"):
            out.append(s["kg"].format(v=f["ration_received_kg"]))
    if card_id.startswith("ekhata") or card_id.startswith("khata"):
        no = s["khata_no"].format(v=f["epid"]) if f.get("epid") else ""
        on = s["khata_on"].format(v=f["khata_applied_date"]) if f.get("khata_applied_date") else ""
        out.append(s["khata_rec"].format(no=no, on=on))
        if f.get("khata_problem"):
            out.append(s["khata_prob"].format(v=_value("khata_problem", f["khata_problem"], lang)))
    return out


def evidence(card_id: str, f: dict[str, str], has_photo: bool, lang: str) -> list[str]:
    s, ev = T[lang], []
    if has_photo:
        ev.append(s["ev_photo"])
    elif f.get("bill_date"):
        ev.append(s["ev_bill"].format(d=f["bill_date"]))
    if f.get("account_id") and not card_id.startswith("ration") and not ev:
        ev.append(s["ev_recent"])
    if f.get("complaint_date"):
        ev.append(s["ev_earlier"].format(d=f["complaint_date"]))
    if f.get("application_number"):
        ev.append(s["ev_ack"])
    if (f.get("notice_received") or "").lower() == "yes":
        ev.append(s["ev_notice"])
    if (f.get("bill_paid") or "").lower() == "yes":
        ev.append(s["ev_receipt"])
    if card_id.startswith("ration"):
        ev.append(s["ev_card"])
    if card_id.startswith("ekhata") or card_id.startswith("khata"):
        ev.append(s["ev_deed"])
        ev.append(s["ev_ekhata"])
    return ev


def _strip(prefix_text: str) -> str:
    return prefix_text.split(":", 1)[1].strip() if ":" in prefix_text[:12] else prefix_text


def localize(letter: dict, fields: dict[str, str], card: dict, lang: str, has_photo: bool = False,
             translate_rest: bool = True) -> dict:
    """A copy of the English letter with every templated part in `lang`. Office names stay as printed officially."""
    if lang not in T:
        return {**letter, "language": "en", "labels": FRAME["en"], "untranslated": []}
    s, card_id, dr = T[lang], card.get("card_id", ""), card.get("draft", {})
    name = fields.get("consumer_name") or (letter["from"][0] if letter.get("from") else "")
    if name.isascii() and name == name.lower():
        name = name.title()
    if name == "Complainant":
        name = {"kn": "ದೂರುದಾರ", "hi": "शिकायतकर्ता"}[lang]
    locality = fields.get("taluk") or ""
    if lang == "kn":
        subject, request = _strip(dr.get("subject_kn", "")), _strip(dr.get("request_kn", ""))
    else:
        subject, request = CARD_HI.get(card_id, ("", ""))
    untranslated = []
    if not subject:
        subject, _ = letter["subject"], untranslated.append("subject")
    id_part = letter["subject"].split(" - ", 1)[1] if " - " in letter["subject"] else ""
    for en_l, loc_l in ID_LABEL[lang].items():
        id_part = id_part.replace(en_l, loc_l)
    if id_part:
        subject += f" - {id_part}"
    route = card.get("escalation_route", [])
    prayer = [request or letter["prayer"][0]]
    if not request:
        untranslated.append("relief")
    if len(letter.get("prayer", [])) > 1 and len(route) > 1 and route[0].get("days"):
        forum = FORUM[lang].get(route[1]["forum"], route[1]["forum"])
        prayer.append(s["timeline_note" if route[0].get("note") else "timeline"].format(days=route[0]["days"], forum=forum))
    figures = []
    if fields.get("disputed_amount"):
        figures.append(s["fig_disputed"].format(v=_amt(fields["disputed_amount"])))
    if fields.get("previous_avg_amount"):
        figures.append(s["fig_avg"].format(v=_amt(fields["previous_avg_amount"])))
    flags = [x for x in letter.get("figures", []) if not x.startswith(("Disputed bill amount", "Previous average bill"))]
    narrative = letter.get("narrative") or ""
    templated = [_flag(x, lang) for x in flags]
    rest = [x for x, t in zip(flags, templated) if t is None]
    flags = [t for t in templated if t is not None]
    if rest and translate_rest:
        from ..services.translate import translate
        tr = [translate(x, lang) for x in rest]
        flags += [r["text"] for r in tr]
        if any(r["engine"] in ("untranslated", "none") or "rejected" in r["engine"] for r in tr):
            untranslated.append("figures")
    elif rest:
        flags += rest
        untranslated.append("figures")
    if translate_rest and narrative:
        from ..services.translate import translate
        if narrative:
            r = translate(narrative, lang)
            narrative = r["text"]
            if r["engine"] in ("untranslated", "none") or "rejected" in r["engine"]:
                untranslated.append("narrative")
    from_lines = [name if i == 0 else x.replace("Mobile:", s["mobile"] + ":") for i, x in enumerate(letter["from"])]
    sig = [s["yours"], "", FRAME[lang]["signature"], name]
    if locality:
        sig.append(f"{s['place']}: {locality}")
    sig.append(f"{FRAME[lang]['date']}: {letter['date']}")
    return {
        **letter, "language": lang, "labels": FRAME[lang], "untranslated": untranslated,
        "from": from_lines, "subject": subject, "salutation": s["salutation"],
        "intro": s["intro"].format(name=name, loc=s["intro_loc"].format(locality=locality) if locality else ""),
        "facts": facts(card_id, fields, lang), "figures": figures + flags, "narrative": narrative,
        "evidence": evidence(card_id, fields, has_photo, lang), "prayer": prayer,
        "declaration": s["declaration"], "signature": sig,
    }
