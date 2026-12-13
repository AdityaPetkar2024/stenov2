"""Everything Steno says in the step-by-step chat, in kn / hi / en. Templated: no LLM writes these."""
from __future__ import annotations

LANG_CHOICES = [{"kind": "language", "value": "kn", "label": "ಕನ್ನಡ"},
                {"kind": "language", "value": "hi", "label": "हिंदी"},
                {"kind": "language", "value": "en", "label": "English"}]

DEPARTMENTS = {
    "electricity": {"en": "Electricity (BESCOM)", "kn": "ವಿದ್ಯುತ್ (ಬೆಸ್ಕಾಂ)", "hi": "बिजली (बेस्कॉम)", "icon": "⚡"},
    "ration": {"en": "Ration (PDS)", "kn": "ಪಡಿತರ (ರೇಷನ್)", "hi": "राशन (PDS)", "icon": "🌾"},
    "itr": {"en": "Income tax (ITR)", "kn": "ಆದಾಯ ತೆರಿಗೆ (ITR)", "hi": "आयकर (ITR)", "icon": "🧾"},
    "khata": {"en": "Property e-Khata (GBA / BBMP)", "kn": "ಆಸ್ತಿ ಇ-ಖಾತಾ (ಜಿಬಿಎ / ಬಿಬಿಎಂಪಿ)", "hi": "संपत्ति ई-खाता (GBA / BBMP)", "icon": "🏠"},
    "other": {"en": "Something else", "kn": "ಬೇರೆ ಏನಾದರೂ", "hi": "कुछ और", "icon": "…"},
}
SUPPORTED_DEPARTMENTS = ("electricity", "ration", "khata")

SAY = {
    "welcome": {
        "en": "Namaste! I am Steno. I will help you write and file your complaint. Which language do you want to speak? Kannada, Hindi or English?",
        "kn": "ನಮಸ್ಕಾರ! ನಾನು ಸ್ಟೆನೋ. ನಿಮ್ಮ ದೂರು ಬರೆದು ಸಲ್ಲಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ. ಯಾವ ಭಾಷೆಯಲ್ಲಿ ಮಾತನಾಡುತ್ತೀರಿ? ಕನ್ನಡ, ಹಿಂದಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್?",
        "hi": "नमस्ते! मैं स्टेनो हूँ. मैं आपकी शिकायत लिखने और दर्ज करने में मदद करूँगा. आप किस भाषा में बात करेंगे? कन्नड़, हिंदी या अंग्रेज़ी?",
    },
    "welcome_dept": {
        "en": "Namaste! I am Steno. Tell me your problem in your own words, and I will find the right office and file it for you.",
        "kn": "ನಮಸ್ಕಾರ! ನಾನು ಸ್ಟೆನೋ. ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ನಿಮ್ಮ ಮಾತಿನಲ್ಲೇ ಹೇಳಿ. ಸರಿಯಾದ ಕಚೇರಿಯನ್ನು ಹುಡುಕಿ ನಾನೇ ದೂರು ಸಲ್ಲಿಸುತ್ತೇನೆ.",
        "hi": "नमस्ते! मैं स्टेनो हूँ. अपनी समस्या अपने शब्दों में बताइए, मैं सही दफ़्तर ढूँढकर शिकायत दर्ज करूँगा.",
    },
    "photo_got": {
        "en": "I read your bill photo and noted: {what}.",
        "kn": "ನಿಮ್ಮ ಬಿಲ್ ಫೋಟೋ ಓದಿದೆ. ಇವುಗಳನ್ನು ಬರೆದುಕೊಂಡೆ: {what}.",
        "hi": "आपके बिल की फोटो पढ़ ली. ये लिख लिया: {what}.",
    },
    "photo_unreadable": {
        "en": "I saved your bill photo, but I could not read the details from it clearly. Please tell me instead.",
        "kn": "ಬಿಲ್ ಫೋಟೋ ಉಳಿಸಿದೆ, ಆದರೆ ಅದರಲ್ಲಿನ ವಿವರ ಸ್ಪಷ್ಟವಾಗಿ ಓದಲಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಹೇಳಿ.",
        "hi": "बिल की फोटो सेव कर ली, लेकिन उसमें से जानकारी साफ़ नहीं पढ़ पाया. कृपया बता दीजिए.",
    },
    "id_bad_account_id": {
        "en": "That account number has {got} digits ({value}). The BESCOM Account ID on your bill has 10 digits; an RR number has letters and digits. Please check the bill and say it again.",
        "kn": "ಆ ಖಾತೆ ಸಂಖ್ಯೆಯಲ್ಲಿ {got} ಅಂಕಿಗಳಿವೆ ({value}). ಬಿಲ್‌ನಲ್ಲಿರುವ ಬೆಸ್ಕಾಂ ಅಕೌಂಟ್ ಐಡಿಯಲ್ಲಿ 10 ಅಂಕಿಗಳಿರುತ್ತವೆ; ಆರ್‌ಆರ್ ಸಂಖ್ಯೆಯಲ್ಲಿ ಅಕ್ಷರ ಮತ್ತು ಅಂಕಿಗಳಿರುತ್ತವೆ. ದಯವಿಟ್ಟು ಬಿಲ್ ನೋಡಿ ಮತ್ತೆ ಹೇಳಿ.",
        "hi": "इस खाता संख्या में {got} अंक हैं ({value}). बिल पर BESCOM अकाउंट ID में 10 अंक होते हैं; RR नंबर में अक्षर और अंक होते हैं. कृपया बिल देखकर फिर से बताइए.",
    },
    "id_bad_ration_card_number": {
        "en": "That ration card number has {got} digits ({value}), which looks too {kind}. Please check the card and say the full number again.",
        "kn": "ಆ ಪಡಿತರ ಚೀಟಿ ಸಂಖ್ಯೆಯಲ್ಲಿ {got} ಅಂಕಿಗಳಿವೆ ({value}), ಇದು ಸರಿಯಾಗಿ ಕಾಣುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ಕಾರ್ಡ್ ನೋಡಿ ಪೂರ್ಣ ಸಂಖ್ಯೆಯನ್ನು ಮತ್ತೆ ಹೇಳಿ.",
        "hi": "इस राशन कार्ड नंबर में {got} अंक हैं ({value}), यह सही नहीं लगता. कृपया कार्ड देखकर पूरा नंबर फिर से बताइए.",
    },
    "id_bad_epid": {
        "en": "That ePID / property application number has {got} digits ({value}), which looks too {kind}. A GBA/BBMP ePID or SAS property ID usually has 10 digits. Please check and say it again.",
        "kn": "ಆ ePID / ಆಸ್ತಿ ಅರ್ಜಿ ಸಂಖ್ಯೆಯಲ್ಲಿ {got} ಅಂಕಿಗಳಿವೆ ({value}). ಜಿಬಿಎ/ಬಿಬಿಎಂಪಿ ePID ಅಥವಾ SAS ಸಂಖ್ಯೆ ಸಾಮಾನ್ಯವಾಗಿ 10 ಅಂಕಿಗಳಿರುತ್ತದೆ. ದಯವಿಟ್ಟು ಪರಿಶೀಲಿಸಿ ಮತ್ತೆ ಹೇಳಿ.",
        "hi": "इस ePID / प्रॉपर्टी नंबर में {got} अंक हैं ({value}). GBA/BBMP ePID या SAS प्रॉपर्टी ID में आमतौर पर 10 अंक होते हैं. कृपया देखकर फिर से बताइए.",
    },
    "location_unknown": {
        "en": "Sorry, I could not find \"{place}\" in the areas Steno works in. Please tell me your area or locality, for example Jayanagar, Koramangala or Tumakuru.",
        "kn": "ಕ್ಷಮಿಸಿ, \"{place}\" ಸ್ಟೆನೋ ಕೆಲಸ ಮಾಡುವ ಪ್ರದೇಶಗಳಲ್ಲಿ ಸಿಗಲಿಲ್ಲ. ನಿಮ್ಮ ಏರಿಯಾ ಹೆಸರು ಹೇಳಿ, ಉದಾ: ಜಯನಗರ, ಕೋರಮಂಗಲ ಅಥವಾ ತುಮಕೂರು.",
        "hi": "माफ़ कीजिए, \"{place}\" स्टेनो के काम वाले इलाकों में नहीं मिला. अपना इलाका बताइए, जैसे जयनगर, कोरमंगला या तुमकुरु.",
    },
    "location_confirm": {
        "en": "I could not find \"{place}\" in the official BESCOM area list. Is it in Bengaluru? Say yes, or tell me a nearby main area or your PIN code.",
        "kn": "\"{place}\" ಬೆಸ್ಕಾಂ ಅಧಿಕೃತ ಪಟ್ಟಿಯಲ್ಲಿ ಸಿಗಲಿಲ್ಲ. ಇದು ಬೆಂಗಳೂರಿನಲ್ಲಿದೆಯೇ? ಹೌದು ಎನ್ನಿ, ಅಥವಾ ಹತ್ತಿರದ ಮುಖ್ಯ ಏರಿಯಾ ಅಥವಾ ಪಿನ್ ಕೋಡ್ ಹೇಳಿ.",
        "hi": "\"{place}\" बेस्कॉम की आधिकारिक सूची में नहीं मिला. क्या यह बेंगलुरु में है? हाँ कहिए, या पास का मुख्य इलाका या पिन कोड बताइए.",
    },
    "location_need_area": {
        "en": "Bengaluru has many BESCOM offices. Which area of Bengaluru do you live in? For example Jayanagar, Koramangala or Whitefield. You can also tell me your PIN code.",
        "kn": "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಬೆಸ್ಕಾಂನ ಹಲವು ಕಚೇರಿಗಳಿವೆ. ನೀವು ಬೆಂಗಳೂರಿನ ಯಾವ ಏರಿಯಾದಲ್ಲಿ ಇದ್ದೀರಿ? ಉದಾಹರಣೆ: ಜಯನಗರ, ಕೋರಮಂಗಲ ಅಥವಾ ವೈಟ್‌ಫೀಲ್ಡ್. ಪಿನ್ ಕೋಡ್ ಕೂಡ ಹೇಳಬಹುದು.",
        "hi": "बेंगलुरु में बेस्कॉम के कई दफ़्तर हैं. आप बेंगलुरु के किस इलाके में रहते हैं? जैसे जयनगर, कोरमंगला या व्हाइटफ़ील्ड. आप पिन कोड भी बता सकते हैं.",
    },
    "location_ask_again": {
        "en": "Okay. Please tell me a nearby main area, or your PIN code.",
        "kn": "ಸರಿ. ಹತ್ತಿರದ ಮುಖ್ಯ ಏರಿಯಾ ಅಥವಾ ನಿಮ್ಮ ಪಿನ್ ಕೋಡ್ ಹೇಳಿ.",
        "hi": "ठीक है. पास का कोई मुख्य इलाका या अपना पिन कोड बताइए.",
    },
    "location_outside_bescom": {
        "en": "{place} is outside BESCOM's area, and Steno files electricity complaints only for BESCOM areas (Bengaluru and nearby districts) for now. Please tell me an area served by BESCOM.",
        "kn": "{place} ಬೆಸ್ಕಾಂ ಪ್ರದೇಶದ ಹೊರಗಿದೆ. ಸದ್ಯಕ್ಕೆ ಸ್ಟೆನೋ ಬೆಸ್ಕಾಂ ಪ್ರದೇಶಗಳ (ಬೆಂಗಳೂರು ಮತ್ತು ಸುತ್ತಲಿನ ಜಿಲ್ಲೆಗಳು) ವಿದ್ಯುತ್ ದೂರು ಮಾತ್ರ ಸಲ್ಲಿಸುತ್ತದೆ. ಬೆಸ್ಕಾಂ ಪ್ರದೇಶದ ಏರಿಯಾ ಹೇಳಿ.",
        "hi": "{place} बेस्कॉम के इलाके से बाहर है. अभी स्टेनो सिर्फ़ बेस्कॉम इलाकों (बेंगलुरु और आसपास के ज़िले) की बिजली शिकायत दर्ज करता है. बेस्कॉम वाला इलाका बताइए.",
    },
    "location_outside_ka": {
        "en": "Steno works only in Karnataka for now. Please tell me your area in Karnataka.",
        "kn": "ಸದ್ಯಕ್ಕೆ ಸ್ಟೆನೋ ಕರ್ನಾಟಕದಲ್ಲಿ ಮಾತ್ರ ಕೆಲಸ ಮಾಡುತ್ತದೆ. ಕರ್ನಾಟಕದಲ್ಲಿನ ನಿಮ್ಮ ಏರಿಯಾ ಹೇಳಿ.",
        "hi": "अभी स्टेनो सिर्फ़ कर्नाटक में काम करता है. कर्नाटक में अपना इलाका बताइए.",
    },
    "language_switched": {
        "en": "Okay, we will continue in English.",
        "kn": "ಸರಿ, ಇನ್ನು ಕನ್ನಡದಲ್ಲಿ ಮುಂದುವರಿಸೋಣ.",
        "hi": "ठीक है, अब हिंदी में बात करते हैं.",
    },
    "ask_department": {
        "en": "What is the problem? Tell me in your own words — for example: high electricity bill, ration shop gave less rice, or BBMP e-Khata mutation rejected.",
        "kn": "ಸಮಸ್ಯೆ ಏನು? ನಿಮ್ಮ ಮಾತಿನಲ್ಲೇ ಹೇಳಿ — ಉದಾಹರಣೆಗೆ: ಕರೆಂಟ್ ಬಿಲ್ ತುಂಬಾ ಬಂದಿದೆ, ರೇಷನ್ ಕಡಿಮೆ ಕೊಟ್ಟರು, ಅಥವಾ ಬಿಬಿಎಂಪಿ ಇ-ಖಾತಾ ತಿರಸ್ಕೃತವಾಗಿದೆ.",
        "hi": "क्या समस्या है? अपने शब्दों में बताइए — जैसे: बिजली का बिल ज़्यादा आया, राशन कम मिला, या BBMP ई-खाता म्यूटेशन रिजेक्ट हुआ.",
    },
    "dept_unsupported": {
        "en": "I understood this is about {dept}. Filing for it is coming soon, but you can ask me any question about electricity, ration or property e-Khata right now.",
        "kn": "ಇದು {dept} ಬಗ್ಗೆ ಎಂದು ಅರ್ಥವಾಯಿತು. ಇದಕ್ಕೆ ದೂರು ಸಲ್ಲಿಸುವುದು ಶೀಘ್ರದಲ್ಲೇ ಬರಲಿದೆ, ಆದರೆ ವಿದ್ಯುತ್, ಪಡಿತರ ಅಥವಾ ಆಸ್ತಿ ಇ-ಖಾತಾ ದೂರು ಇದ್ದರೆ ಈಗಲೇ ಹೇಳಿ.",
        "hi": "मैं समझ गया कि यह {dept} के बारे में है. इसकी शिकायत दर्ज करना जल्द आ रहा है; बिजली, राशन या संपत्ति ई-खाता की समस्या हो तो अभी बताइए.",
    },
    "ask_describe_electricity": {
        "en": "Okay, electricity. Tell me your problem in your own words. For example: my bill is too high, there is no power, or my connection was cut.",
        "kn": "ಸರಿ, ವಿದ್ಯುತ್. ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ನಿಮ್ಮದೇ ಮಾತಿನಲ್ಲಿ ಹೇಳಿ. ಉದಾಹರಣೆ: ಬಿಲ್ ತುಂಬಾ ಜಾಸ್ತಿ ಬಂದಿದೆ, ಕರೆಂಟ್ ಇಲ್ಲ, ಅಥವಾ ಸಂಪರ್ಕ ಕಡಿತ ಮಾಡಿದ್ದಾರೆ.",
        "hi": "ठीक है, बिजली. अपनी समस्या अपने शब्दों में बताइए. जैसे: बिल बहुत ज़्यादा आया है, बिजली नहीं है, या कनेक्शन काट दिया.",
    },
    "ask_describe_ration": {
        "en": "Okay, ration. Tell me your problem in your own words. For example: I did not get ration this month, I got less rice, or my ration card needs an update.",
        "kn": "ಸರಿ, ಪಡಿತರ. ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ನಿಮ್ಮದೇ ಮಾತಿನಲ್ಲಿ ಹೇಳಿ. ಉದಾಹರಣೆ: ಈ ತಿಂಗಳು ರೇಷನ್ ಸಿಕ್ಕಿಲ್ಲ, ಅಕ್ಕಿ ಕಡಿಮೆ ಕೊಟ್ಟರು, ಅಥವಾ ಪಡಿತರ ಚೀಟಿ ತಿದ್ದುಪಡಿ ಆಗಿಲ್ಲ.",
        "hi": "ठीक है, राशन. अपनी समस्या अपने शब्दों में बताइए. जैसे: इस महीने राशन नहीं मिला, चावल कम दिया, या राशन कार्ड में नाम अपडेट नहीं हुआ.",
    },
    "ask_describe_khata": {
        "en": "Okay, property e-Khata. Tell me your problem in your own words. For example: my final e-Khata is pending, my mutation was rejected, or my name is wrong on the draft e-Khata.",
        "kn": "ಸರಿ, ಆಸ್ತಿ ಇ-ಖಾತಾ. ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ನಿಮ್ಮದೇ ಮಾತಿನಲ್ಲಿ ಹೇಳಿ. ಉದಾಹರಣೆ: ಅಂತಿಮ ಇ-ಖಾತಾ ಬಾಕಿ ಇದೆ, ಮ್ಯುಟೇಶನ್ ತಿರಸ್ಕೃತವಾಗಿದೆ, ಅಥವಾ ಕರಡು ಇ-ಖಾತಾದಲ್ಲಿ ಹೆಸರು ತಪ್ಪಾಗಿದೆ.",
        "hi": "ठीक है, संपत्ति ई-खाता. अपनी समस्या अपने शब्दों में बताइए. जैसे: फ़ाइनल ई-खाता पेंडिंग है, म्यूटेशन रिजेक्ट हो गया, या ड्राफ़्ट ई-खाता में नाम ग़लत है.",
    },
    "here_is_letter": {
        "en": "Here is your complaint letter. Read it, then send it on WhatsApp or file it now.",
        "kn": "ಇದೋ ನಿಮ್ಮ ದೂರು ಪತ್ರ. ಓದಿ, ನಂತರ ವಾಟ್ಸಾಪ್‌ನಲ್ಲಿ ಕಳುಹಿಸಿ ಅಥವಾ ಈಗಲೇ ಸಲ್ಲಿಸಿ.",
        "hi": "यह रहा आपका शिकायत पत्र. पढ़ लीजिए, फिर WhatsApp पर भेजें या अभी दर्ज करें.",
    },
    "ask_which_of": {
        "en": "Just to be sure: is it \"{a}\", or \"{b}\"?",
        "kn": "ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಲು: ಇದು \"{a}\" ಆ, ಅಥವಾ \"{b}\" ಆ?",
        "hi": "पक्का करने के लिए: क्या यह \"{a}\" है, या \"{b}\"?",
    },
    "something_else": {"en": "Something else", "kn": "ಬೇರೆ ಏನೋ", "hi": "कुछ और"},
    "ask_elec_type": {
        "en": "Which electricity problem is it? Tap one, or tell me in your own words.",
        "kn": "ಯಾವ ವಿದ್ಯುತ್ ಸಮಸ್ಯೆ? ಒಂದನ್ನು ಒತ್ತಿ, ಅಥವಾ ನಿಮ್ಮದೇ ಮಾತಿನಲ್ಲಿ ಹೇಳಿ.",
        "hi": "बिजली की कौन सी समस्या है? एक चुनें, या अपने शब्दों में बताइए.",
    },
    "understood": {
        "en": "Understood: {label}.", "kn": "ಅರ್ಥವಾಯಿತು: {label}.", "hi": "समझ गया: {label}.",
    },
    "skip_ok": {
        "en": "Okay, we will leave that out.", "kn": "ಸರಿ, ಅದನ್ನು ಬಿಡೋಣ.", "hi": "ठीक है, इसे छोड़ देते हैं.",
    },
    "didnt_get": {
        "en": "Sorry, I did not catch that. {question}",
        "kn": "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. {question}",
        "hi": "माफ़ कीजिए, समझ नहीं आया. {question}",
    },
    "resume": {
        "en": "Now, back to your complaint. {question}",
        "kn": "ಈಗ ನಿಮ್ಮ ದೂರಿಗೆ ಹಿಂತಿರುಗೋಣ. {question}",
        "hi": "अब आपकी शिकायत पर वापस आते हैं. {question}",
    },
    "say_correct": {
        "en": "Please say the correct number.", "kn": "ದಯವಿಟ್ಟು ಸರಿಯಾದ ಸಂಖ್ಯೆ ಹೇಳಿ.", "hi": "कृपया सही नंबर बताइए.",
    },
    "all_set": {
        "en": "Thank you. Your complaint is ready.\n{summary}\n\nYou can send it on WhatsApp, or file it now.",
        "kn": "ಧನ್ಯವಾದ. ನಿಮ್ಮ ದೂರು ಸಿದ್ಧವಾಗಿದೆ.\n{summary}\n\nವಾಟ್ಸ್‌ಆಪ್‌ನಲ್ಲಿ ಕಳುಹಿಸಬಹುದು, ಅಥವಾ ಈಗಲೇ ಸಲ್ಲಿಸಬಹುದು.",
        "hi": "धन्यवाद. आपकी शिकायत तैयार है.\n{summary}\n\nआप इसे WhatsApp पर भेज सकते हैं, या अभी दर्ज कर सकते हैं.",
    },
    "added_info": {
        "en": "I added that to your complaint.", "kn": "ಅದನ್ನು ನಿಮ್ಮ ದೂರಿಗೆ ಸೇರಿಸಿದೆ.", "hi": "यह आपकी शिकायत में जोड़ दिया.",
    },
    "photo_hint": {
        "en": "You can also tap the camera and send a photo of your bill.",
        "kn": "ಕ್ಯಾಮೆರಾ ಒತ್ತಿ ಬಿಲ್ ಫೋಟೋ ಕೂಡ ಕಳುಹಿಸಬಹುದು.",
        "hi": "आप कैमरा दबाकर बिल की फोटो भी भेज सकते हैं.",
    },
    "photo_read": {
        "en": "I read your bill photo.", "kn": "ನಿಮ್ಮ ಬಿಲ್ ಫೋಟೋ ಓದಿದೆ.", "hi": "आपके बिल की फोटो पढ़ ली.",
    },
    "filed": {
        "en": "Your complaint is filed. Docket number {docket}. Now we wait for the officer. I will tell you when they reply.",
        "kn": "ನಿಮ್ಮ ದೂರು ಸಲ್ಲಿಸಲಾಗಿದೆ. ಡಾಕೆಟ್ ಸಂಖ್ಯೆ {docket}. ಈಗ ಅಧಿಕಾರಿಯ ಉತ್ತರಕ್ಕೆ ಕಾಯೋಣ. ಉತ್ತರ ಬಂದಾಗ ತಿಳಿಸುತ್ತೇನೆ.",
        "hi": "आपकी शिकायत दर्ज हो गई. डॉकेट नंबर {docket}. अब अधिकारी के जवाब का इंतज़ार है. जवाब आने पर बताऊँगा.",
    },
    "ready_offline": {
        "en": "Your complaint is ready to file, but not filed yet. Submit it at the office, then type the receipt number here.",
        "kn": "ನಿಮ್ಮ ದೂರು ಸಲ್ಲಿಸಲು ಸಿದ್ಧ, ಇನ್ನೂ ಸಲ್ಲಿಸಿಲ್ಲ. ಕಚೇರಿಯಲ್ಲಿ ಸಲ್ಲಿಸಿ, ನಂತರ ರಸೀದಿ ಸಂಖ್ಯೆ ಇಲ್ಲಿ ಬರೆಯಿರಿ.",
        "hi": "आपकी शिकायत दर्ज करने के लिए तैयार है, अभी दर्ज नहीं हुई. दफ़्तर में जमा करके रसीद नंबर यहाँ लिखें.",
    },
    "shared": {
        "en": "Shared on WhatsApp. It is not filed yet: tap File complaint when you are ready.",
        "kn": "ವಾಟ್ಸ್‌ಆಪ್‌ನಲ್ಲಿ ಹಂಚಲಾಗಿದೆ. ಇನ್ನೂ ಸಲ್ಲಿಸಿಲ್ಲ: ಸಿದ್ಧವಾದಾಗ ದೂರು ಸಲ್ಲಿಸಿ ಒತ್ತಿ.",
        "hi": "WhatsApp पर भेज दिया. अभी दर्ज नहीं हुई: तैयार हों तो शिकायत दर्ज करें दबाएँ.",
    },
    "waiting": {
        "en": "Your complaint is with the officer. Docket {docket}. We are waiting for their reply.",
        "kn": "ನಿಮ್ಮ ದೂರು ಅಧಿಕಾರಿಯ ಬಳಿ ಇದೆ. ಡಾಕೆಟ್ {docket}. ಅವರ ಉತ್ತರಕ್ಕೆ ಕಾಯುತ್ತಿದ್ದೇವೆ.",
        "hi": "आपकी शिकायत अधिकारी के पास है. डॉकेट {docket}. उनके जवाब का इंतज़ार है.",
    },
    "accepted": {
        "en": "You accepted the resolution. Your complaint is closed. Tap New complaint any time.",
        "kn": "ನೀವು ಪರಿಹಾರ ಒಪ್ಪಿದ್ದೀರಿ. ದೂರು ಮುಕ್ತಾಯವಾಗಿದೆ. ಯಾವಾಗ ಬೇಕಾದರೂ ಹೊಸ ದೂರು ಒತ್ತಿ.",
        "hi": "आपने समाधान स्वीकार किया. शिकायत बंद है. कभी भी नई शिकायत दबाएँ.",
    },
}

Q = {
    "consumer_name": {"en": "What is your name?", "kn": "ನಿಮ್ಮ ಹೆಸರು ಏನು?", "hi": "आपका नाम क्या है?"},
    "account_id": {"en": "What is your BESCOM account number? It is on top of your bill.",
                   "kn": "ನಿಮ್ಮ ಬೆಸ್ಕಾಂ ಖಾತೆ ಸಂಖ್ಯೆ ಏನು? ಅದು ಬಿಲ್‌ನ ಮೇಲ್ಭಾಗದಲ್ಲಿ ಇರುತ್ತದೆ.",
                   "hi": "आपका बेस्कॉम खाता नंबर क्या है? यह बिल के ऊपर लिखा होता है."},
    "taluk": {"en": "Which taluk or area do you live in?", "kn": "ನೀವು ಯಾವ ತಾಲ್ಲೂಕು ಅಥವಾ ಪ್ರದೇಶದಲ್ಲಿ ಇದ್ದೀರಿ?",
              "hi": "आप किस तालुक या इलाके में रहते हैं?"},
    "disputed_amount": {"en": "How much is the bill you are complaining about, in rupees?",
                        "kn": "ನೀವು ದೂರು ನೀಡುತ್ತಿರುವ ಬಿಲ್ ಎಷ್ಟು ರೂಪಾಯಿ?",
                        "hi": "जिस बिल की शिकायत है, वह कितने रुपये का है?"},
    "previous_avg_amount": {"en": "Usually, how much is your monthly bill?",
                            "kn": "ಸಾಮಾನ್ಯವಾಗಿ ನಿಮ್ಮ ತಿಂಗಳ ಬಿಲ್ ಎಷ್ಟು ಬರುತ್ತದೆ?",
                            "hi": "आम तौर पर आपका महीने का बिल कितना आता है?"},
    "bill_date": {"en": "What is the bill date?", "kn": "ಬಿಲ್ ದಿನಾಂಕ ಯಾವುದು?", "hi": "बिल की तारीख क्या है?"},
    "due_date": {"en": "What is the last date to pay on the bill?", "kn": "ಬಿಲ್ ಪಾವತಿಯ ಕೊನೆಯ ದಿನಾಂಕ ಯಾವುದು?",
                 "hi": "बिल भरने की आख़िरी तारीख क्या है?"},
    "outage_since": {"en": "Since when is there no power? Say a date, or how many days.",
                     "kn": "ಯಾವಾಗಿನಿಂದ ಕರೆಂಟ್ ಇಲ್ಲ? ದಿನಾಂಕ ಅಥವಾ ಎಷ್ಟು ದಿನ ಎಂದು ಹೇಳಿ.",
                     "hi": "कब से बिजली नहीं है? तारीख बताइए, या कितने दिन से."},
    "disconnection_date": {"en": "On which day was your connection cut? Say a date, or how many days ago.",
                           "kn": "ಯಾವ ದಿನ ಸಂಪರ್ಕ ಕಡಿತ ಮಾಡಿದರು? ದಿನಾಂಕ ಅಥವಾ ಎಷ್ಟು ದಿನದ ಹಿಂದೆ ಎಂದು ಹೇಳಿ.",
                           "hi": "कनेक्शन किस दिन काटा गया? तारीख बताइए, या कितने दिन पहले."},
    "notice_received": {"en": "Did you get a written notice before the connection was cut?",
                        "kn": "ಸಂಪರ್ಕ ಕಡಿತಕ್ಕೂ ಮೊದಲು ಲಿಖಿತ ನೋಟಿಸ್ ಬಂದಿತ್ತೇ?",
                        "hi": "कनेक्शन काटने से पहले क्या लिखित नोटिस मिला था?"},
    "meter_problem": {"en": "What is wrong with the meter? For example: running fast, stopped, or burnt.",
                      "kn": "ಮೀಟರ್‌ನಲ್ಲಿ ಏನು ಸಮಸ್ಯೆ? ಉದಾಹರಣೆ: ವೇಗವಾಗಿ ಓಡುತ್ತಿದೆ, ನಿಂತಿದೆ, ಅಥವಾ ಸುಟ್ಟಿದೆ.",
                      "hi": "मीटर में क्या खराबी है? जैसे: तेज़ चल रहा है, बंद है, या जल गया."},
    "complaint_date": {"en": "When did you first complain about the meter? Say a date, or how many days ago.",
                       "kn": "ಮೀಟರ್ ಬಗ್ಗೆ ಮೊದಲ ಬಾರಿ ಯಾವಾಗ ದೂರು ನೀಡಿದಿರಿ? ದಿನಾಂಕ ಅಥವಾ ಎಷ್ಟು ದಿನದ ಹಿಂದೆ.",
                       "hi": "मीटर की पहली शिकायत कब की थी? तारीख, या कितने दिन पहले."},
    "application_number": {"en": "What is your new connection application number?",
                           "kn": "ನಿಮ್ಮ ಹೊಸ ಸಂಪರ್ಕದ ಅರ್ಜಿ ಸಂಖ್ಯೆ ಏನು?", "hi": "नए कनेक्शन का आवेदन नंबर क्या है?"},
    "application_date": {"en": "When did you apply? Say a date, or how many days ago.",
                         "kn": "ಯಾವಾಗ ಅರ್ಜಿ ಹಾಕಿದಿರಿ? ದಿನಾಂಕ ಅಥವಾ ಎಷ್ಟು ದಿನದ ಹಿಂದೆ.",
                         "hi": "आवेदन कब किया था? तारीख, या कितने दिन पहले."},
    "area_type": {"en": "Is your home in a village, a town, or Bengaluru city?",
                  "kn": "ನಿಮ್ಮ ಮನೆ ಹಳ್ಳಿಯಲ್ಲಿ, ಪಟ್ಟಣದಲ್ಲಿ, ಅಥವಾ ಬೆಂಗಳೂರು ನಗರದಲ್ಲಿ ಇದೆಯೇ?",
                  "hi": "आपका घर गाँव में है, कस्बे में, या बेंगलुरु शहर में?"},
    "ration_card_number": {"en": "What is your ration card number?", "kn": "ನಿಮ್ಮ ಪಡಿತರ ಚೀಟಿ ಸಂಖ್ಯೆ ಏನು?",
                           "hi": "आपका राशन कार्ड नंबर क्या है?"},
    "ration_problem": {"en": "What happened? Ration not given, less ration given, or refused because the fingerprint did not work?",
                       "kn": "ಏನಾಯಿತು? ಪಡಿತರ ಕೊಡಲಿಲ್ಲ, ಕಡಿಮೆ ಕೊಟ್ಟರು, ಅಥವಾ ಬೆರಳಚ್ಚು ಬರದೆ ನಿರಾಕರಿಸಿದರು?",
                       "hi": "क्या हुआ? राशन नहीं दिया, कम दिया, या अंगूठा नहीं लगने पर मना कर दिया?"},
    "family_members": {"en": "How many people are on your ration card?", "kn": "ನಿಮ್ಮ ಪಡಿತರ ಚೀಟಿಯಲ್ಲಿ ಎಷ್ಟು ಜನ ಇದ್ದಾರೆ?",
                       "hi": "आपके राशन कार्ड में कितने लोग हैं?"},
    "ration_card_type": {"en": "Is it a BPL / priority card, or an Antyodaya (AAY) card?",
                         "kn": "ಅದು ಬಿಪಿಎಲ್ / ಆದ್ಯತಾ ಕಾರ್ಡೇ, ಅಥವಾ ಅಂತ್ಯೋದಯ (AAY) ಕಾರ್ಡೇ?",
                         "hi": "यह बीपीएल / प्राथमिकता कार्ड है, या अंत्योदय (AAY) कार्ड?"},
    "ration_received_kg": {"en": "How many kilograms of grain did you get this month?",
                           "kn": "ಈ ತಿಂಗಳು ಎಷ್ಟು ಕೆಜಿ ಧಾನ್ಯ ಸಿಕ್ಕಿತು?", "hi": "इस महीने कितने किलो अनाज मिला?"},
    "ration_month": {"en": "For which month?", "kn": "ಯಾವ ತಿಂಗಳಿಗೆ?", "hi": "किस महीने का?"},
    "epid": {"en": "What is your 10-digit Property ePID, SAS tax application number, or Sakala number?",
             "kn": "ನಿಮ್ಮ 10 ಅಂಕಿಯ ಆಸ್ತಿ ePID, SAS ಆಸ್ತಿ ತೆರಿಗೆ ಅರ್ಜಿ ಸಂಖ್ಯೆ, ಅಥವಾ ಸಕಾಲ ಸಂಖ್ಯೆ ಏನು?",
             "hi": "आपका 10 अंकों का प्रॉपर्टी ePID, SAS टैक्स आवेदन नंबर, या सकाला नंबर क्या है?"},
    "khata_problem": {"en": "What is the e-Khata problem? Final e-Khata pending, mutation rejected, wrong name or area on draft e-Khata, or B-to-A Khata pending?",
                      "kn": "ಇ-ಖಾತಾ ಸಮಸ್ಯೆ ಏನು? ಅಂತಿಮ ಇ-ಖಾತಾ ಬಾಕಿ, ಮ್ಯುಟೇಶನ್ ತಿರಸ್ಕೃತ, ಕರಡು ಇ-ಖಾತಾದಲ್ಲಿ ಹೆಸರು/ವಿಸ್ತೀರ್ಣ ತಪ್ಪು, ಅಥವಾ ಬಿ-ಇಂದ-ಎ ಖಾತಾ ಬಾಕಿ?",
                      "hi": "ई-खाता में क्या समस्या है? फ़ाइनल ई-खाता पेंडिंग, म्यूटेशन रिजेक्ट, ड्राफ़्ट ई-खाता में नाम/एरिया ग़लत, या B-से-A खाता पेंडिंग?"},
    "khata_applied_date": {"en": "When did you submit the e-Khata or mutation application? Say a date, or how many days ago.",
                           "kn": "ಇ-ಖಾತಾ ಅಥವಾ ಮ್ಯುಟೇಶನ್ ಅರ್ಜಿ ಯಾವಾಗ ಸಲ್ಲಿಸಿದಿರಿ? ದಿನಾಂಕ ಅಥವಾ ಎಷ್ಟು ದಿನದ ಹಿಂದೆ ಹೇಳಿ.",
                           "hi": "ई-खाता या म्यूटेशन का आवेदन कब जमा किया था? तारीख बताइए, या कितने दिन पहले."},
}

YES_NO = [{"kind": "answer", "value": "yes", "label": {"en": "Yes", "kn": "ಹೌದು", "hi": "हाँ"}},
          {"kind": "answer", "value": "no", "label": {"en": "No", "kn": "ಇಲ್ಲ", "hi": "नहीं"}}]
FIELD_CHOICES = {
    "notice_received": YES_NO,
    "area_type": [{"kind": "answer", "value": "rural", "label": {"en": "Village", "kn": "ಹಳ್ಳಿ", "hi": "गाँव"}},
                  {"kind": "answer", "value": "municipal", "label": {"en": "Town", "kn": "ಪಟ್ಟಣ", "hi": "कस्बा"}},
                  {"kind": "answer", "value": "metro", "label": {"en": "Bengaluru city", "kn": "ಬೆಂಗಳೂರು ನಗರ", "hi": "बेंगलुरु शहर"}}],
    "ration_problem": [
        {"kind": "answer", "value": "not_given", "label": {"en": "Not given", "kn": "ಕೊಡಲಿಲ್ಲ", "hi": "नहीं दिया"}},
        {"kind": "answer", "value": "less_given", "label": {"en": "Less given", "kn": "ಕಡಿಮೆ ಕೊಟ್ಟರು", "hi": "कम दिया"}},
        {"kind": "answer", "value": "biometric", "label": {"en": "Fingerprint failed", "kn": "ಬೆರಳಚ್ಚು ಬರಲಿಲ್ಲ", "hi": "अंगूठा नहीं लगा"}},
        {"kind": "answer", "value": "card_modification", "label": {"en": "Card update / cancelled", "kn": "ಕಾರ್ಡ್ ತಿದ್ದುಪಡಿ / ರದ್ದು", "hi": "कार्ड अपडेट / रद्द"}}],
    "ration_card_type": [
        {"kind": "answer", "value": "phh", "label": {"en": "BPL / Priority", "kn": "ಬಿಪಿಎಲ್ / ಆದ್ಯತಾ", "hi": "बीपीएल / प्राथमिकता"}},
        {"kind": "answer", "value": "aay", "label": {"en": "Antyodaya (AAY)", "kn": "ಅಂತ್ಯೋದಯ", "hi": "अंत्योदय"}}],
    "khata_problem": [
        {"kind": "answer", "value": "final_stuck", "label": {"en": "Final e-Khata pending", "kn": "ಅಂತಿಮ ಇ-ಖಾತಾ ಬಾಕಿ", "hi": "फ़ाइनल ई-खाता पेंडिंग"}},
        {"kind": "answer", "value": "mutation_rejected", "label": {"en": "Mutation rejected / delayed", "kn": "ಮ್ಯುಟೇಶನ್ ತಿರಸ್ಕೃತ / ವಿಳಂಬ", "hi": "म्यूटेशन रिजेक्ट / देरी"}},
        {"kind": "answer", "value": "name_area_mismatch", "label": {"en": "Wrong name / area", "kn": "ಹೆಸರು / ವಿಸ್ತೀರ್ಣ ತಪ್ಪು", "hi": "नाम / एरिया ग़लत"}},
        {"kind": "answer", "value": "b_to_a_pending", "label": {"en": "B-to-A / New Khata pending", "kn": "ಬಿ-ಇಂದ-ಎ / ಹೊಸ ಖಾತಾ ಬಾಕಿ", "hi": "B-से-A / नया खाता पेंडिंग"}}],
}
SKIP = {"kind": "skip", "value": "skip", "label": {"en": "Skip", "kn": "ಬಿಡಿ", "hi": "छोड़ें"}}

VALUE_LABELS = {
    "ration_problem": {"not_given": {"en": "ration not given", "kn": "ಪಡಿತರ ಕೊಡಲಿಲ್ಲ", "hi": "राशन नहीं दिया"},
                       "less_given": {"en": "less ration given", "kn": "ಕಡಿಮೆ ಪಡಿತರ ಕೊಟ್ಟರು", "hi": "कम राशन दिया"},
                       "biometric": {"en": "refused, fingerprint failed", "kn": "ಬೆರಳಚ್ಚು ಬರದೆ ನಿರಾಕರಿಸಿದರು",
                                     "hi": "अंगूठा न लगने पर मना किया"},
                       "card_modification": {"en": "ration card modification / cancellation issue",
                                             "kn": "ಪಡಿತರ ಚೀಟಿ ತಿದ್ದುಪಡಿ / ರದ್ದತಿ ಸಮಸ್ಯೆ",
                                             "hi": "राशन कार्ड संशोधन / रद्दीकरण समस्या"},
                       "other": {"en": "other problem", "kn": "ಬೇರೆ ಸಮಸ್ಯೆ", "hi": "अन्य समस्या"}},
    "ration_card_type": {"phh": {"en": "BPL / priority", "kn": "ಬಿಪಿಎಲ್ / ಆದ್ಯತಾ", "hi": "बीपीएल / प्राथमिकता"},
                         "aay": {"en": "Antyodaya", "kn": "ಅಂತ್ಯೋದಯ", "hi": "अंत्योदय"}},
    "khata_problem": {"final_stuck": {"en": "final e-Khata application pending beyond timeframe",
                                      "kn": "ಅಂತಿಮ ಇ-ಖಾತಾ ಅರ್ಜಿ ಬಾಕಿ ಉಳಿದಿದೆ",
                                      "hi": "फ़ाइनल ई-खाता आवेदन लंबित है"},
                      "mutation_rejected": {"en": "Khata transfer / mutation rejected or delayed",
                                            "kn": "ಖಾತಾ ವರ್ಗಾವಣೆ / ಮ್ಯುಟೇಶನ್ ತಿರಸ್ಕೃತ ಅಥವಾ ವಿಳಂಬ",
                                            "hi": "खाता ट्रांसफ़र / म्यूटेशन रिजेक्ट या लंबित"},
                      "name_area_mismatch": {"en": "wrong owner name, spelling, or property dimension on draft e-Khata",
                                             "kn": "ಕರಡು ಇ-ಖಾತಾದಲ್ಲಿ ಮಾಲೀಕರ ಹೆಸರು ಅಥವಾ ವಿಸ್ತೀರ್ಣ ತಪ್ಪಾಗಿದೆ",
                                             "hi": "ड्राफ़्ट ई-खाता में मालिक का नाम या माप ग़लत है"},
                      "b_to_a_pending": {"en": "B-Khata to A-Khata conversion or New Khata pending",
                                         "kn": "ಬಿ-ಖಾತೆಯಿಂದ ಎ-ಖಾತೆ ಪರಿವರ್ತನೆ ಅಥವಾ ಹೊಸ ಖಾತಾ ಬಾಕಿ",
                                         "hi": "B-खाता से A-खाता परिवर्तन या नया खाता लंबित"},
                      "other": {"en": "other e-Khata grievance", "kn": "ಇತರೆ ಇ-ಖಾತಾ ದೂರು", "hi": "अन्य ई-खाता समस्या"}},
}


def say(key: str, lang: str, **kw) -> str:
    tpl = SAY[key].get(lang) or SAY[key]["en"]
    return tpl.format(**kw) if kw else tpl


def question(field: str, lang: str) -> str:
    q = Q.get(field)
    return (q.get(lang) or q["en"]) if q else field


def choice_options(field: str, lang: str, skippable: bool = True) -> list[dict]:
    out = [{"kind": c["kind"], "value": c["value"], "label": c["label"][lang] if isinstance(c["label"], dict) else c["label"]}
           for c in FIELD_CHOICES.get(field, [])]
    if skippable:
        out.append({"kind": SKIP["kind"], "value": SKIP["value"], "label": SKIP["label"][lang]})
    return out


def dept_options(lang: str) -> list[dict]:
    return [{"kind": "department", "value": k, "label": f"{v['icon']} {v[lang]}"} for k, v in DEPARTMENTS.items()]
