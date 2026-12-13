"""Questions about using Steno itself ("can I upload a photo?", "how do I track my complaint?"). These are answered
from fixed text, not by the legal search, which only knows the law and would refuse them as out of scope."""
from __future__ import annotations

import re
from typing import Optional

_TOPICS = [
    ("photo", re.compile(r"photo|foto|image|picture|pic\b|upload|scan|camera|attach|फ़ोटो|फोटो|तस्वीर|अपलोड|"
                         r"ಫೋಟೋ|ಫೋಟೊ|ಚಿತ್ರ|ಅಪ್‌?ಲೋಡ್", re.I)),
    ("track", re.compile(r"\b(track|status)\b|where is my complaint|docket|kahan tak|स्टेटस|कहाँ तक पहुँच|"
                         r"ಸ್ಥಿತಿ|ಎಲ್ಲಿಗೆ ಬಂತು", re.I)),
    ("language", re.compile(r"change (the )?language|language (change|badal)|भाषा|ಭಾಷೆ", re.I)),
    ("next", re.compile(r"what happens (next|after)|after (i )?fil|aage kya|आगे क्या|दर्ज करने के बाद|ಮುಂದೆ ಏನು|"
                        r"ಸಲ್ಲಿಸಿದ ಮೇಲೆ", re.I)),
]

_ANSWERS = {
    "photo": {
        "en": "Yes. Tap \"Add photo\" below the chat and take or choose a photo of your electricity bill. Steno reads "
              "the account number and amounts from it, and attaches it to your complaint.",
        "hi": "हाँ. चैट के नीचे \"फोटो जोड़ें\" दबाइए और अपने बिजली बिल की फ़ोटो लीजिए या चुनिए. स्टेनो उससे "
              "खाता नंबर और रकम पढ़ लेगा और फ़ोटो आपकी शिकायत के साथ जोड़ देगा.",
        "kn": "ಹೌದು. ಚಾಟ್‌ನ ಕೆಳಗೆ \"ಫೋಟೋ ಸೇರಿಸಿ\" ಒತ್ತಿ, ನಿಮ್ಮ ವಿದ್ಯುತ್ ಬಿಲ್‌ನ ಫೋಟೋ ತೆಗೆಯಿರಿ ಅಥವಾ ಆಯ್ಕೆ ಮಾಡಿ. "
              "ಸ್ಟೆನೋ ಅದರಿಂದ ಖಾತೆ ಸಂಖ್ಯೆ ಮತ್ತು ಮೊತ್ತವನ್ನು ಓದಿ, ಫೋಟೋವನ್ನು ನಿಮ್ಮ ದೂರಿಗೆ ಸೇರಿಸುತ್ತದೆ.",
    },
    "track": {
        "en": "After you file, you get a docket number. Open \"My complaints\" to see the status, the deadline and "
              "every update. When the officer replies, Steno reads it out to you.",
        "hi": "शिकायत दर्ज होते ही आपको एक डॉकेट नंबर मिलता है. \"मेरी शिकायतें\" खोलकर स्थिति, समय-सीमा और हर "
              "अपडेट देखिए. अधिकारी का जवाब आने पर स्टेनो उसे पढ़कर सुनाएगा.",
        "kn": "ದೂರು ಸಲ್ಲಿಸಿದ ತಕ್ಷಣ ನಿಮಗೆ ಡಾಕೆಟ್ ಸಂಖ್ಯೆ ಸಿಗುತ್ತದೆ. \"ನನ್ನ ದೂರುಗಳು\" ತೆರೆದು ಸ್ಥಿತಿ, ಗಡುವು ಮತ್ತು "
              "ಪ್ರತಿಯೊಂದು ಅಪ್‌ಡೇಟ್ ನೋಡಿ. ಅಧಿಕಾರಿ ಉತ್ತರಿಸಿದಾಗ ಸ್ಟೆನೋ ಅದನ್ನು ಓದಿ ಹೇಳುತ್ತದೆ.",
    },
    "language": {
        "en": "Yes. Just say \"Kannada\", \"Hindi\" or \"English\", or use the language switch at the top.",
        "hi": "हाँ. बस \"कन्नड़\", \"हिंदी\" या \"इंग्लिश\" बोलिए, या ऊपर भाषा बदलने का बटन दबाइए.",
        "kn": "ಹೌದು. \"ಕನ್ನಡ\", \"ಹಿಂದಿ\" ಅಥವಾ \"ಇಂಗ್ಲಿಷ್\" ಎಂದು ಹೇಳಿ, ಅಥವಾ ಮೇಲಿನ ಭಾಷೆ ಬಟನ್ ಒತ್ತಿ.",
    },
    "next": {
        "en": "Your complaint goes to the BESCOM or ration office for your area. The officer has to reply with proof "
              "of what was done. If it is not resolved in time, Steno shows you the next authority to approach.",
        "hi": "आपकी शिकायत आपके इलाके के बेस्कॉम या राशन दफ़्तर को जाती है. अधिकारी को किए गए काम के सबूत के साथ "
              "जवाब देना होता है. समय पर हल न हो तो स्टेनो बताएगा कि आगे किसके पास जाना है.",
        "kn": "ನಿಮ್ಮ ದೂರು ನಿಮ್ಮ ಪ್ರದೇಶದ ಬೆಸ್ಕಾಂ ಅಥವಾ ಪಡಿತರ ಕಚೇರಿಗೆ ಹೋಗುತ್ತದೆ. ಅಧಿಕಾರಿ ಮಾಡಿದ ಕೆಲಸದ ಪುರಾವೆಯೊಂದಿಗೆ "
              "ಉತ್ತರಿಸಬೇಕು. ಸಮಯಕ್ಕೆ ಪರಿಹಾರವಾಗದಿದ್ದರೆ ಮುಂದೆ ಯಾರನ್ನು ಸಂಪರ್ಕಿಸಬೇಕು ಎಂದು ಸ್ಟೆನೋ ತಿಳಿಸುತ್ತದೆ.",
    },
}

_LAW_WORDS = re.compile(r"\b(law|section|rule|rights?|fine|penalty|compensation)\b|कानून|नियम|अधिकार|धारा|"
                        r"ಕಾನೂನು|ನಿಯಮ|ಹಕ್ಕು|ಸೆಕ್ಷನ್", re.I)


def answer(text: str, lang: str) -> Optional[str]:
    """The fixed answer for a question about using Steno, or None (then the legal search handles it)."""
    t = text or ""
    if _LAW_WORDS.search(t):
        return None
    for topic, rx in _TOPICS:
        if rx.search(t):
            a = _ANSWERS[topic]
            return a.get(lang) or a["en"]
    return None
