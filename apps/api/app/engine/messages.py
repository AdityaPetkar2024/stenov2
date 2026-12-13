"""Deterministic, templated citizen-facing text in kn/hi/en. No LLM: every number comes from confirmed fields."""
from __future__ import annotations

import re

from .common import fmt_amount, parse_amount

T = {
    "voice_back_outage": {"en": "Update from BESCOM on your power supply complaint: supply was restored on {when}. What was done: {reason}. Reference {ref}. Please check the supply at your home. Press Accept if it is working, or Dispute if it is not.", "kn": "ನಿಮ್ಮ ವಿದ್ಯುತ್ ಪೂರೈಕೆ ದೂರಿನ ಬಗ್ಗೆ ಬೆಸ್ಕಾಂನಿಂದ ಮಾಹಿತಿ: {when} ರಂದು ವಿದ್ಯುತ್ ಮರುಸ್ಥಾಪಿಸಲಾಗಿದೆ. ಮಾಡಿದ ಕೆಲಸ: {reason}. ಸಂಖ್ಯೆ {ref}. ದಯವಿಟ್ಟು ಮನೆಯಲ್ಲಿ ವಿದ್ಯುತ್ ಪರಿಶೀಲಿಸಿ. ಬರುತ್ತಿದ್ದರೆ ಸ್ವೀಕರಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.", "hi": "आपकी बिजली आपूर्ति शिकायत पर BESCOM से अपडेट: {when} को आपूर्ति बहाल की गई. क्या किया गया: {reason}. संदर्भ {ref}. कृपया घर पर बिजली जाँच लें. चालू है तो स्वीकार, नहीं तो विवाद दबाएँ."},
    "voice_back_bill_correct": {"en": "Update from BESCOM on your bill complaint: the bill was checked and found correct. Explanation: {reason}. Reference {ref}. Press Accept if you agree, or Dispute to take it further.", "kn": "ನಿಮ್ಮ ಬಿಲ್ ದೂರಿನ ಬಗ್ಗೆ ಬೆಸ್ಕಾಂನಿಂದ ಮಾಹಿತಿ: ಬಿಲ್ ಪರಿಶೀಲಿಸಲಾಗಿದ್ದು ಸರಿಯಾಗಿದೆ. ವಿವರಣೆ: {reason}. ಸಂಖ್ಯೆ {ref}. ಒಪ್ಪಿದರೆ ಸ್ವೀಕರಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.", "hi": "आपकी बिल शिकायत पर BESCOM से अपडेट: बिल की जाँच हुई और वह सही पाया गया. कारण: {reason}. संदर्भ {ref}. सहमत हैं तो स्वीकार, नहीं तो आगे ले जाने के लिए विवाद दबाएँ."},
    "voice_back_reconnected": {"en": "Update from BESCOM on your disconnection complaint: supply was reconnected on {when}. Details: {reason}. Reference {ref}. Press Accept if supply is back, or Dispute if not.", "kn": "ನಿಮ್ಮ ಸಂಪರ್ಕ ಕಡಿತ ದೂರಿನ ಬಗ್ಗೆ ಬೆಸ್ಕಾಂನಿಂದ ಮಾಹಿತಿ: {when} ರಂದು ಮರುಸಂಪರ್ಕ ನೀಡಲಾಗಿದೆ. ವಿವರ: {reason}. ಸಂಖ್ಯೆ {ref}. ವಿದ್ಯುತ್ ಬಂದಿದ್ದರೆ ಸ್ವೀಕರಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.", "hi": "आपकी कनेक्शन कटने की शिकायत पर BESCOM से अपडेट: {when} को कनेक्शन फिर जोड़ा गया. विवरण: {reason}. संदर्भ {ref}. बिजली आ गई है तो स्वीकार, नहीं तो विवाद दबाएँ."},
    "voice_back_meter": {"en": "Update from BESCOM on your meter complaint: {reason}. Test or replacement reference {ref}. Press Accept if you agree, or Dispute to take it further.", "kn": "ನಿಮ್ಮ ಮೀಟರ್ ದೂರಿನ ಬಗ್ಗೆ ಬೆಸ್ಕಾಂನಿಂದ ಮಾಹಿತಿ: {reason}. ಪರೀಕ್ಷೆ/ಬದಲಾವಣೆ ಸಂಖ್ಯೆ {ref}. ಒಪ್ಪಿದರೆ ಸ್ವೀಕರಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.", "hi": "आपकी मीटर शिकायत पर BESCOM से अपडेट: {reason}. जाँच/बदलाव संदर्भ {ref}. सहमत हैं तो स्वीकार, नहीं तो विवाद दबाएँ."},
    "voice_back_connection": {"en": "Update from BESCOM on your new connection: the connection was released on {when}. Details: {reason}. Reference {ref}. Press Accept if you have supply, or Dispute if not.", "kn": "ನಿಮ್ಮ ಹೊಸ ಸಂಪರ್ಕದ ಬಗ್ಗೆ ಬೆಸ್ಕಾಂನಿಂದ ಮಾಹಿತಿ: {when} ರಂದು ಸಂಪರ್ಕ ನೀಡಲಾಗಿದೆ. ವಿವರ: {reason}. ಸಂಖ್ಯೆ {ref}. ವಿದ್ಯುತ್ ಬಂದಿದ್ದರೆ ಸ್ವೀಕರಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.", "hi": "आपके नए कनेक्शन पर BESCOM से अपडेट: {when} को कनेक्शन दिया गया. विवरण: {reason}. संदर्भ {ref}. बिजली मिल रही है तो स्वीकार, नहीं तो विवाद दबाएँ."},
    "status_in_progress": {"en": "An officer has taken up your complaint and is working on it.", "kn": "ಅಧಿಕಾರಿಯೊಬ್ಬರು ನಿಮ್ಮ ದೂರನ್ನು ಕೈಗೆತ್ತಿಕೊಂಡಿದ್ದಾರೆ ಮತ್ತು ಕೆಲಸ ಮಾಡುತ್ತಿದ್ದಾರೆ.", "hi": "एक अधिकारी ने आपकी शिकायत ले ली है और उस पर काम कर रहे हैं."},
    "status_awaiting_info": {"en": "The officer needs more information to act on your complaint: {question} Please reply here, by voice or text.", "kn": "ನಿಮ್ಮ ದೂರಿನ ಮೇಲೆ ಕ್ರಮ ಕೈಗೊಳ್ಳಲು ಅಧಿಕಾರಿಗೆ ಇನ್ನಷ್ಟು ಮಾಹಿತಿ ಬೇಕು: {question} ದಯವಿಟ್ಟು ಇಲ್ಲಿ ಧ್ವನಿ ಅಥವಾ ಪಠ್ಯದ ಮೂಲಕ ಉತ್ತರಿಸಿ.", "hi": "आपकी शिकायत पर कार्रवाई के लिए अधिकारी को और जानकारी चाहिए: {question} कृपया यहाँ बोलकर या लिखकर जवाब दें."},
    "status_rejected": {"en": "The department could not accept your complaint. Reason given: {reason}. If you disagree, you can take it to the next forum shown in your complaint.", "kn": "ಇಲಾಖೆ ನಿಮ್ಮ ದೂರನ್ನು ಸ್ವೀಕರಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ನೀಡಿದ ಕಾರಣ: {reason}. ನೀವು ಒಪ್ಪದಿದ್ದರೆ, ದೂರಿನಲ್ಲಿ ತೋರಿಸಿರುವ ಮುಂದಿನ ವೇದಿಕೆಗೆ ಹೋಗಬಹುದು.", "hi": "विभाग आपकी शिकायत स्वीकार नहीं कर सका. बताया गया कारण: {reason}. आप असहमत हैं तो शिकायत में दिखाए गए अगले मंच पर जा सकते हैं."},
    "status_closed": {"en": "Your complaint is now closed. Its full history and letter stay available here.", "kn": "ನಿಮ್ಮ ದೂರು ಈಗ ಮುಕ್ತಾಯವಾಗಿದೆ. ಅದರ ಪೂರ್ಣ ಇತಿಹಾಸ ಮತ್ತು ಪತ್ರ ಇಲ್ಲಿ ಲಭ್ಯವಿರುತ್ತದೆ.", "hi": "आपकी शिकायत अब बंद है. इसका पूरा इतिहास और पत्र यहाँ उपलब्ध रहेगा."},
    "status_reopened": {"en": "You disputed the resolution, so your complaint has been reopened and sent back to the department. If it is still not resolved, the next step is the grievance forum shown in your complaint.", "kn": "ನೀವು ಪರಿಹಾರವನ್ನು ಆಕ್ಷೇಪಿಸಿದ್ದರಿಂದ ನಿಮ್ಮ ದೂರನ್ನು ಮತ್ತೆ ತೆರೆಯಲಾಗಿದೆ ಮತ್ತು ಇಲಾಖೆಗೆ ಹಿಂದಿರುಗಿಸಲಾಗಿದೆ. ಇನ್ನೂ ಬಗೆಹರಿಯದಿದ್ದರೆ, ಮುಂದಿನ ಹಂತ ದೂರಿನಲ್ಲಿ ತೋರಿಸಿರುವ ಕುಂದುಕೊರತೆ ವೇದಿಕೆ.", "hi": "आपने समाधान पर विवाद किया, इसलिए शिकायत फिर से खोली गई और विभाग को वापस भेजी गई. फिर भी हल न हो तो अगला कदम शिकायत में दिखाया गया शिकायत मंच है."},
    "info_received": {"en": "Thank you. Your reply has been sent to the officer, and your complaint is back with them.", "kn": "ಧನ್ಯವಾದ. ನಿಮ್ಮ ಉತ್ತರವನ್ನು ಅಧಿಕಾರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ, ನಿಮ್ಮ ದೂರು ಮತ್ತೆ ಅವರ ಬಳಿ ಇದೆ.", "hi": "धन्यवाद. आपका जवाब अधिकारी को भेज दिया गया है और शिकायत फिर से उनके पास है."},
    "summary": {
        "en": "Your complaint: BESCOM account {account_id}. Bill of {amount} rupees, usually about {avg} rupees. "
              "We will ask BESCOM to re-check the bill. You are protected: power cannot be cut without 15 days written notice.",
        "kn": "ನಿಮ್ಮ ದೂರು: ಬೆಸ್ಕಾಂ ಖಾತೆ {account_id}. ಬಿಲ್ {amount} ರೂಪಾಯಿ, ಸಾಮಾನ್ಯವಾಗಿ ಸುಮಾರು {avg} ರೂಪಾಯಿ. "
              "ಬಿಲ್ ಮರುಪರಿಶೀಲಿಸಲು ಬೆಸ್ಕಾಂಗೆ ಕೇಳುತ್ತೇವೆ. 15 ದಿನಗಳ ಲಿಖಿತ ನೋಟಿಸ್ ಇಲ್ಲದೆ ವಿದ್ಯುತ್ ಕಡಿತಗೊಳಿಸುವಂತಿಲ್ಲ.",
        "hi": "आपकी शिकायत: बेस्कॉम खाता {account_id}. बिल {amount} रुपये, आम तौर पर लगभग {avg} रुपये. "
              "हम बेस्कॉम से बिल दोबारा जाँचने को कहेंगे. 15 दिन के लिखित नोटिस के बिना बिजली नहीं काटी जा सकती.",
    },
    "readback_account": {
        "en": "Your account number is {digits}. Is that right?",
        "kn": "ನಿಮ್ಮ ಖಾತೆ ಸಂಖ್ಯೆ {digits}. ಸರಿಯೇ?",
        "hi": "आपका खाता नंबर {digits} है. क्या यह सही है?",
    },
    "readback_application": {
        "en": "Your application number is {digits}. Is that right?",
        "kn": "ನಿಮ್ಮ ಅರ್ಜಿ ಸಂಖ್ಯೆ {digits}. ಸರಿಯೇ?",
        "hi": "आपका आवेदन नंबर {digits} है. क्या यह सही है?",
    },
    "readback_ration": {
        "en": "Your ration card number is {digits}. Is that right?",
        "kn": "ನಿಮ್ಮ ಪಡಿತರ ಚೀಟಿ ಸಂಖ್ಯೆ {digits}. ಸರಿಯೇ?",
        "hi": "आपका राशन कार्ड नंबर {digits} है. क्या यह सही है?",
    },
    "readback_epid": {
        "en": "Your Property ePID or application number is {digits}. Is that right?",
        "kn": "ನಿಮ್ಮ ಆಸ್ತಿ ePID ಅಥವಾ ಅರ್ಜಿ ಸಂಖ್ಯೆ {digits}. ಸರಿಯೇ?",
        "hi": "आपका प्रॉपर्टी ePID या आवेदन नंबर {digits} है. क्या यह सही है?",
    },
    "readback_avg": {
        "en": "Your usual monthly bill is about {amount} rupees. Is that right?",
        "kn": "ನಿಮ್ಮ ಸಾಮಾನ್ಯ ತಿಂಗಳ ಬಿಲ್ ಸುಮಾರು {amount} ರೂಪಾಯಿ. ಸರಿಯೇ?",
        "hi": "आपका आम महीने का बिल लगभग {amount} रुपये है. क्या यह सही है?",
    },
    "readback_amount": {
        "en": "The bill amount is {amount} rupees. Is that right?",
        "kn": "ಬಿಲ್ ಮೊತ್ತ {amount} ರೂಪಾಯಿ. ಸರಿಯೇ?",
        "hi": "बिल की राशि {amount} रुपये है. क्या यह सही है?",
    },
    "voice_back_revised": {
        "en": "Update from BESCOM: your bill has been revised from {old} rupees to {new} rupees. Reason: {reason}. "
              "If you agree, press Accept. If not, press Dispute and we will take it to the grievance forum.",
        "kn": "ಬೆಸ್ಕಾಂನಿಂದ ಮಾಹಿತಿ: ನಿಮ್ಮ ಬಿಲ್ {old} ರೂಪಾಯಿಯಿಂದ {new} ರೂಪಾಯಿಗೆ ಪರಿಷ್ಕರಿಸಲಾಗಿದೆ. ಕಾರಣ: {reason}. "
              "ಒಪ್ಪಿದರೆ ಸ್ವೀಕರಿಸಿ ಒತ್ತಿ. ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ, ನಾವು ದೂರು ವೇದಿಕೆಗೆ ಕೊಂಡೊಯ್ಯುತ್ತೇವೆ.",
        "hi": "बेस्कॉम से अपडेट: आपका बिल {old} रुपये से घटाकर {new} रुपये कर दिया गया है. कारण: {reason}. "
              "सहमत हों तो स्वीकार दबाएँ. नहीं तो विवाद दबाएँ, हम इसे शिकायत फोरम में ले जाएँगे.",
    },
    "voice_back_inspection": {
        "en": "Update from BESCOM: your complaint was reviewed. Inspection reference {ref}. Note: {reason}. "
              "Press Accept if you agree, or Dispute to escalate.",
        "kn": "ಬೆಸ್ಕಾಂನಿಂದ ಮಾಹಿತಿ: ನಿಮ್ಮ ದೂರು ಪರಿಶೀಲಿಸಲಾಗಿದೆ. ತಪಾಸಣೆ ಸಂಖ್ಯೆ {ref}. ಟಿಪ್ಪಣಿ: {reason}. "
              "ಒಪ್ಪಿದರೆ ಸ್ವೀಕರಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.",
        "hi": "बेस्कॉम से अपडेट: आपकी शिकायत की जाँच हुई. निरीक्षण संख्या {ref}. टिप्पणी: {reason}. "
              "सहमत हों तो स्वीकार, नहीं तो विवाद दबाएँ.",
    },
    "voice_back_ration": {
        "en": "Update from the Food & Civil Supplies office: your complaint was reviewed. Reference {ref}. Note: {reason}. "
              "Press Accept if you agree, or Dispute to escalate.",
        "kn": "ಆಹಾರ ಮತ್ತು ನಾಗರಿಕ ಸರಬರಾಜು ಕಚೇರಿಯಿಂದ ಮಾಹಿತಿ: ನಿಮ್ಮ ದೂರು ಪರಿಶೀಲಿಸಲಾಗಿದೆ. ಸಂಖ್ಯೆ {ref}. ಟಿಪ್ಪಣಿ: {reason}. "
              "ಒಪ್ಪಿದರೆ ಸ್ವೀಕರಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.",
        "hi": "खाद्य एवं नागरिक आपूर्ति कार्यालय से अपडेट: आपकी शिकायत की जाँच हुई. संख्या {ref}. टिप्पणी: {reason}. "
              "सहमत हों तो स्वीकार, नहीं तो विवाद दबाएँ.",
    },
    "voice_back_khata": {
        "en": "Update from the GBA / City Corporation Revenue (ARO) office on your e-Khata complaint: {reason}. Order / e-Aasthi reference {ref}. "
              "Press Accept if your e-Khata issue is resolved, or Dispute to escalate to the Deputy Commissioner (Revenue).",
        "kn": "ನಿಮ್ಮ ಇ-ಖಾತಾ ದೂರಿನ ಬಗ್ಗೆ ಜಿಬಿಎ / ನಗರ ಪಾಲಿಕೆ ಕಂದಾಯ (ARO) ಕಚೇರಿಯಿಂದ ಮಾಹಿತಿ: {reason}. ಆದೇಶ / ಇ-ಆಸ್ತಿ ಸಂಖ್ಯೆ {ref}. "
              "ಸಮಸ್ಯೆ ಬಗೆಹರಿದಿದ್ದರೆ ಸ್ವೀಕರಿಸಿ ಒತ್ತಿ, ಇಲ್ಲದಿದ್ದರೆ ಉಪ ಆಯುಕ್ತರಿಗೆ (ಕಂದಾಯ) ಮೇಲ್ಮನವಿ ಸಲ್ಲಿಸಲು ಆಕ್ಷೇಪಿಸಿ ಒತ್ತಿ.",
        "hi": "आपकी ई-खाता शिकायत पर GBA / नगर निगम राजस्व (ARO) कार्यालय से अपडेट: {reason}. आदेश / ई-आस्थि संदर्भ {ref}. "
              "समस्या हल हो गई है तो स्वीकार दबाएँ, नहीं तो उपायुक्त (राजस्व) को आगे भेजने के लिए विवाद दबाएँ.",
    },
    "status_filed": {
        "en": "Your complaint is filed. Docket number {docket}. Waiting on the department officer.",
        "kn": "ನಿಮ್ಮ ದೂರು ಸಲ್ಲಿಸಲಾಗಿದೆ. ಡಾಕೆಟ್ ಸಂಖ್ಯೆ {docket}. ಇಲಾಖೆ ಅಧಿಕಾರಿಯ ಉತ್ತರಕ್ಕಾಗಿ ಕಾಯಲಾಗುತ್ತಿದೆ.",
        "hi": "आपकी शिकायत दर्ज हो गई है. डॉकेट नंबर {docket}. विभाग के अधिकारी के जवाब का इंतज़ार है.",
    },
    "status_ready": {
        "en": "Your complaint is ready to file, but not filed yet. Submit it at the office and add the receipt number here.",
        "kn": "ನಿಮ್ಮ ದೂರು ಸಲ್ಲಿಸಲು ಸಿದ್ಧವಿದೆ, ಇನ್ನೂ ಸಲ್ಲಿಸಿಲ್ಲ. ಕಚೇರಿಯಲ್ಲಿ ಸಲ್ಲಿಸಿ ರಸೀದಿ ಸಂಖ್ಯೆ ಸೇರಿಸಿ.",
        "hi": "आपकी शिकायत दर्ज करने के लिए तैयार है, अभी दर्ज नहीं हुई. दफ्तर में जमा कर रसीद नंबर डालें.",
    },
    "status_escalated": {
        "en": "Your case has moved to the Consumer Grievance Redressal Forum (CGRF), Form A. Waiting on the forum.",
        "kn": "ನಿಮ್ಮ ಪ್ರಕರಣ ಗ್ರಾಹಕ ಕುಂದುಕೊರತೆ ಪರಿಹಾರ ವೇದಿಕೆ (CGRF) ಫಾರ್ಮ್ A ಗೆ ಹೋಗಿದೆ.",
        "hi": "आपका मामला उपभोक्ता शिकायत निवारण फोरम (CGRF), फॉर्म A में गया है.",
    },
    "status_escalated_to": {
        "en": "Your complaint has moved up to: {forum}. Waiting on them now.",
        "kn": "ನಿಮ್ಮ ದೂರು ಮುಂದಿನ ಹಂತಕ್ಕೆ ಹೋಗಿದೆ: {forum}. ಈಗ ಅವರ ಉತ್ತರಕ್ಕೆ ಕಾಯುತ್ತಿದ್ದೇವೆ.",
        "hi": "आपकी शिकायत आगे भेजी गई है: {forum}. अब उनके जवाब का इंतज़ार है.",
    },
    "status_resolved": {
        "en": "You accepted the resolution. Your case is closed.",
        "kn": "ನೀವು ಪರಿಹಾರ ಒಪ್ಪಿದ್ದೀರಿ. ಪ್ರಕರಣ ಮುಕ್ತಾಯವಾಗಿದೆ.",
        "hi": "आपने समाधान स्वीकार किया. मामला बंद है.",
    },
}


def spaced_digits(s: str) -> str:
    """Read an ID out one character at a time; RR numbers can carry letters ("MS6SH52309" -> "M S 6 S H 5 2 3 0 9")."""
    return " ".join(ch.upper() for ch in str(s) if ch.isalnum())


def render(key: str, lang: str, **kw) -> str:
    tpl = T[key].get(lang) or T[key]["en"]
    for k in ("amount", "avg", "old", "new"):
        if k in kw and kw[k] not in (None, ""):
            a = parse_amount(kw[k])
            kw[k] = fmt_amount(a) if a is not None else kw[k]
    kw = {k: ("—" if v in (None, "") else v) for k, v in kw.items()}
    return tpl.format(**kw)


YESNO = {"yes": {"en": "yes", "kn": "ಹೌದು", "hi": "हाँ"}, "no": {"en": "no", "kn": "ಇಲ್ಲ", "hi": "नहीं"}}
AREA = {"metro": {"en": "metro city", "kn": "ಮಹಾನಗರ", "hi": "महानगर"},
        "municipal": {"en": "town / municipal area", "kn": "ನಗರ ಪ್ರದೇಶ", "hi": "नगर क्षेत्र"},
        "rural": {"en": "village / rural", "kn": "ಗ್ರಾಮೀಣ", "hi": "ग्रामीण"}}


def render_card_summary(card: dict, lang: str, fields: dict) -> str:
    """The card's own spoken summary, filled only from confirmed/extracted fields (never invented)."""
    tpl = (card.get("summary") or {}).get(lang) or (card.get("summary") or {}).get("en") or T["summary"]["en"]
    vals = {}
    for k, v in fields.items():
        if k in ("disputed_amount", "previous_avg_amount"):
            a = parse_amount(v)
            v = fmt_amount(a) if a is not None else v
        elif k in ("ration_problem", "ration_card_type", "khata_problem"):
            from .questions import VALUE_LABELS
            v = VALUE_LABELS[k].get(v, {}).get(lang, v)
        elif k in ("account_id", "application_number", "ration_card_number", "epid"):
            v = spaced_digits(v) or v
        elif k in ("notice_received", "bill_paid"):
            v = YESNO.get(v, {}).get(lang, v)
        elif k == "area_type":
            v = AREA.get(v, {}).get(lang, v)
        vals[k] = v

    vals["paid_note"] = PAID_NOTE.get(lang, PAID_NOTE["en"]) if fields.get("bill_paid") == "yes" else ""

    # [[ ... ]] is an optional part: dropped when a field inside it was not given
    def _opt(m):
        keys = re.findall(r"{(\w+)}", m.group(1))
        return m.group(1) if all(vals.get(k) for k in keys) else ""
    tpl = re.sub(r"\[\[(.*?)\]\]", _opt, tpl)

    class _D(dict):
        def __missing__(self, key):
            return "—"
    return tpl.format_map(_D(vals))


PAID_NOTE = {"en": " You say your own bill is paid.", "kn": " ನಿಮ್ಮ ಬಿಲ್ ಕಟ್ಟಿದ್ದೀರಿ ಎಂದು ಹೇಳಿದ್ದೀರಿ.",
             "hi": " आपने बताया कि आपका अपना बिल भरा हुआ है."}
