"""v21.3: simplified officer desk buckets (todo / waiting / done)."""
from app.engine import lifecycle


def test_sections_cover_every_status_once_across_buckets():
    todo = set(lifecycle.SECTIONS["todo"])
    waiting = set(lifecycle.SECTIONS["waiting"])
    done = set(lifecycle.SECTIONS["done"])
    assert not (todo & waiting) and not (todo & done) and not (waiting & done)
    assert "awaiting_info" in waiting and "resolved" in waiting
    assert done == {"closed", "rejected"}
    assert "submitted" in todo


def test_bescom_office_word_regex_is_cached():
    from app.engine import offices
    offices.bescom_office("Jayanagar")
    first = offices._wb.cache_info().currsize
    offices.bescom_office("Jayanagar")
    assert offices._wb.cache_info().hits > 0
    assert offices._wb.cache_info().currsize == first


def test_demo_otp_mode_accepts_only_the_fixed_code(monkeypatch):
    from app import config
    from app.services import phone_otp
    monkeypatch.setattr(config, "PHONE_OTP", "demo")
    monkeypatch.setattr(config, "DEMO_OTP_CODE", "246810")
    for _ in range(8):  # shared demo number: no rate limit
        assert phone_otp.send("9000000001")["sent"]
    assert phone_otp.verify("9000000001", "246810")["provider_user_id"] == "demo:9000000001"
    import pytest
    with pytest.raises(phone_otp.OtpError):
        phone_otp.verify("9000000001", "111111")


def test_app_help_answers_usage_questions_and_leaves_law_to_rag():
    from app.engine import app_help
    assert app_help.answer("क्या मैं photo upload कर सकता हूँ?", "hi").startswith("हाँ")
    assert app_help.answer("ಬಿಲ್ ಫೋಟೋ ಹಾಕಬಹುದಾ?", "kn").startswith("ಹೌದು")
    assert app_help.answer("बिना नोटिस बिजली काट सकते हैं क्या?", "hi") is None


def test_jp_nagar_never_goes_to_shivajinagar():
    from app.engine import locations, offices
    for said in ["JP Nagar", "jp nagar", "J. P. Nagar, Bengaluru", "जे पी नगर", "ಜೆ.ಪಿ. ನಗರ", "ಜೆಪಿ ನಗರದಲ್ಲಿ", "jaypee nagar"]:
        loc = locations.check(said)
        assert loc["ok"] and loc["place"] == "JP Nagar", said
        off = offices.bescom_office(loc["value"])
        assert off and off["subdivision"].startswith("S-"), (said, off)  # South circle, never E-1 Shivajinagar
    assert offices.bescom_office("Jp nagar 6th phase")["subdivision"] == "S-6"
    assert offices.bescom_office("Vijayanagar, Bengaluru")["unit"] == "RPC Layout"
    assert offices.bescom_office("Bengaluru") is None


def test_follow_up_questions_keep_the_topic():
    from app.routers import chat
    chat._LAST_Q["fu"] = "Can BESCOM disconnect my power without giving notice?"
    for q in ["what if they don't?", "how many days notice?", "फिर क्या करूँ?", "ಎಷ್ಟು ದಿನ?"]:
        assert chat._with_context("fu", q).startswith("Can BESCOM disconnect"), q
    for q in ["How much rice do I get?", "My bill is too high, where do I complain about BESCOM?"]:
        assert chat._with_context("fu", q) == q
    assert chat._with_context("other-case", "how many days?") == "how many days?"
