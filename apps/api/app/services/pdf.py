"""PDF of a stored document, laid out like the on-screen letter (same order, headings and emphasis).
Noto Sans with Kannada and Devanagari fallbacks, shaped with HarfBuzz so conjuncts render correctly.
Fonts: SIL Open Font License, bundled in app/assets/fonts (see OFL.txt there)."""
from __future__ import annotations

from pathlib import Path

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
INK, SOFT, RULE, LEAF = (27, 22, 64), (84, 80, 121), (185, 200, 226), (30, 127, 79)


def _pdf():
    from fpdf import FPDF
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_margins(22, 20, 22)
    pdf.set_auto_page_break(True, margin=18)
    for fam, file in (("noto", "NotoSans"), ("kn", "NotoSansKannada"), ("dv", "NotoSansDevanagari")):
        pdf.add_font(fam, "", str(FONTS / f"{file}-Regular.ttf"))
        pdf.add_font(fam, "B", str(FONTS / f"{file}-Bold.ttf"))
    pdf.set_fallback_fonts(["kn", "dv"])
    pdf.set_text_shaping(True)
    pdf.set_text_color(*INK)
    pdf.add_page()
    return pdf


def _font(pdf, style="", size=11.5):
    """fpdf2 2.9 can drop the font switch after a line that ended in a fallback (Kannada / Devanagari) font, leaving
    the next Latin run with no font ("No font in show"). Selecting another family first forces a fresh switch."""
    pdf.set_font("dv", style, size)
    pdf.set_font("noto", style, size)


def _text(pdf, txt: str, size=11.5, style="", color=INK, h=6.2, align="L"):
    _font(pdf, style, size)
    pdf.set_text_color(*color)
    pdf.multi_cell(0, h, txt, align=align, new_x="LMARGIN", new_y="NEXT")


def _heading(pdf, txt: str):
    pdf.ln(3.5)
    _text(pdf, txt + ":", 11.5, "B")


def _small_caps(pdf, txt: str):
    _text(pdf, txt.upper(), 8.5, "B", SOFT, 5)


def _list(pdf, items: list[str], numbered: bool):
    for i, t in enumerate(items, 1):
        mark = f"{i}." if numbered else "•"
        _font(pdf)
        x = pdf.get_x()
        pdf.cell(7, 6.2, mark)
        pdf.multi_cell(0, 6.2, t, new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(x)


def letter_pdf(L: dict) -> bytes:
    lab = L.get("labels") or {}
    g = lambda k, d: lab.get(k, d)  # noqa: E731
    pdf = _pdf()
    w = pdf.w - pdf.l_margin - pdf.r_margin
    top = pdf.get_y()
    # From (left) and Date / Ref (right), as on screen
    pdf.set_xy(pdf.l_margin, top)
    _small_caps(pdf, g("from", "From"))
    for i, x in enumerate(L.get("from", [])):
        _text(pdf, x, 11.5, "B" if i == 0 else "")
    left_end = pdf.get_y()
    pdf.set_xy(pdf.l_margin, top)
    _font(pdf)
    pdf.multi_cell(w, 6.2, f"{g('date', 'Date')}: {L.get('date', '')}", align="R", new_x="LMARGIN", new_y="NEXT")
    if L.get("ref"):
        _font(pdf, "", 10)
        pdf.multi_cell(w, 6, f"{g('ref', 'Ref')}: {L['ref']}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(max(left_end, pdf.get_y()) + 5)
    _small_caps(pdf, g("to", "To"))
    for i, x in enumerate(L.get("to", [])):
        _text(pdf, x, 11.5, "B" if i == 0 else "")
    pdf.ln(5)
    _text(pdf, f"{g('subject', 'Subject')}: {L.get('subject', '')}", 11.5, "B")
    pdf.ln(4)
    _text(pdf, L.get("salutation", ""))
    pdf.ln(2)
    _text(pdf, L.get("intro", ""))
    if L.get("facts"):
        _heading(pdf, g("facts", "Facts of the case"))
        _list(pdf, L["facts"], True)
    if L.get("figures"):
        _heading(pdf, g("figures", "Figures"))
        _list(pdf, L["figures"], False)
    if L.get("narrative"):
        _heading(pdf, g("narrative", "In my own words"))
        _text(pdf, L["narrative"])
    _heading(pdf, g("relief", "Relief requested"))
    for p in L.get("prayer", []):
        _text(pdf, p)
        pdf.ln(1)
    if L.get("evidence"):
        _heading(pdf, g("enclosures", "Enclosures"))
        _list(pdf, L["evidence"], True)
    _heading(pdf, g("declaration", "Declaration"))
    _text(pdf, L.get("declaration", ""))
    pdf.ln(6)
    for i, x in enumerate(L.get("signature", [])):
        if x == "":
            pdf.ln(7)
        else:
            _text(pdf, x, 11.5, "B" if i == 3 else "", SOFT if x == g("signature", "(Signature)") else INK)
    if L.get("ipgrs_category"):
        pdf.ln(6)
        pdf.set_draw_color(*RULE)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(2)
        _text(pdf, f"{g('ipgrs', 'IPGRS category')}: {L['ipgrs_category']}", 8.5, "", SOFT, 5)
    return bytes(pdf.output())


def notice_pdf(n: dict) -> bytes:
    lab = n.get("labels") or {}
    pdf = _pdf()
    _text(pdf, lab.get("heading", "Resolution notice"), 17, "B", (62, 42, 146), 9)
    _text(pdf, n.get("complaint", ""), 12, "B")
    pdf.ln(2)
    for k, v in (("docket", n.get("docket_number")), ("officer", n.get("officer")), ("date", (n.get("date") or "")[:10])):
        if v:
            _text(pdf, f"{lab.get(k, k)}: {v}", 11)
    if n.get("message"):
        _heading(pdf, lab.get("message", "Message"))
        _text(pdf, n["message"])
    if n.get("form"):
        _heading(pdf, lab.get("recorded", "Action recorded") + (f" ({lab['form_lang']})" if lab.get("form_lang") else ""))
        for r in n["form"]:
            _text(pdf, f"{r['label']}: {r['value']}", 11)
    if n.get("note"):
        _heading(pdf, lab.get("note", "Officer's note"))
        _text(pdf, n["note"])
    if n.get("next_forum"):
        _heading(pdf, lab.get("next", "If you are not satisfied"))
        _text(pdf, n["next_forum"])
    return bytes(pdf.output())
