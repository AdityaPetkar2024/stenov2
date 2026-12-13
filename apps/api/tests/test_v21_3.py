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
