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
