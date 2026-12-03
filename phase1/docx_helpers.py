"""Small helpers around python-docx for building the Phase-1 report."""

from __future__ import annotations

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

KN_FONT = "Nirmala UI"  # ships with Windows, renders Kannada conjuncts correctly
NAVY = RGBColor(0x1F, 0x3B, 0x73)


def new_document() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:cs"), KN_FONT)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), KN_FONT)
    st.paragraph_format.space_after = Pt(5)
    for lvl, size in ((1, 16), (2, 13), (3, 11.5)):
        h = doc.styles[f"Heading {lvl}"]
        h.font.size = Pt(size)
        h.font.color.rgb = NAVY
        h.font.name = "Calibri"
        h.element.rPr.rFonts.set(qn("w:cs"), KN_FONT)
    return doc


def _set_cs_font(run) -> None:
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    fonts.set(qn("w:cs"), KN_FONT)
    fonts.set(qn("w:ascii"), "Calibri")
    fonts.set(qn("w:hAnsi"), "Calibri")


def para(doc, text: str = "", bold_prefix: str | None = None, italic: bool = False, size: float | None = None,
         style: str | None = None, align=None):
    """Add a paragraph. **bold** spans inside text are supported."""
    p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
    if bold_prefix:
        r = p.add_run(bold_prefix)
        r.bold = True
        _set_cs_font(r)
    parts = text.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        r = p.add_run(part)
        r.bold = i % 2 == 1
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        _set_cs_font(r)
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


def bullet(doc, text: str, bold_prefix: str | None = None):
    return para(doc, text, bold_prefix=bold_prefix, style="List Bullet")


def shade(cell, hex_color: str) -> None:
    tcPr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def table(doc, header: list[str], rows: list[list], widths: list[float] | None = None, font_size: float = 9,
          caption: str | None = None):
    if caption:
        c = para(doc, caption, size=9)
        c.runs[0].bold = True
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(str(h))
        r.bold = True
        r.font.size = Pt(font_size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _set_cs_font(r)
        shade(cell, "1F3B73")
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            txt = f"{v:,}" if isinstance(v, int) else (f"{v:,.4g}" if isinstance(v, float) and abs(v) < 1 else
                                                       (f"{v:,.2f}" if isinstance(v, float) else str(v)))
            r = cells[i].paragraphs[0].add_run(txt)
            r.font.size = Pt(font_size)
            _set_cs_font(r)
            if ri % 2 == 1:
                shade(cells[i], "EEF2F8")
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def figure(doc, path, caption: str, width_cm: float = 16):
    doc.add_picture(str(path), width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = para(doc, caption, italic=True, size=9, align="center")
    return p


def box(doc, title: str, lines: list[str], fill: str = "FFF6E5"):
    """A shaded one-cell table used for Observation / Inference boxes."""
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    shade(cell, fill)
    cell.text = ""
    p = cell.paragraphs[0]
    r = p.add_run(title)
    r.bold = True
    r.font.color.rgb = NAVY
    _set_cs_font(r)
    for ln in lines:
        q = cell.add_paragraph()
        parts = ln.split("**")
        for i, part in enumerate(parts):
            if part:
                rr = q.add_run(part)
                rr.bold = i % 2 == 1
                rr.font.size = Pt(10)
                _set_cs_font(rr)
        q.paragraph_format.space_after = Pt(3)
    doc.add_paragraph()
    return t


def code(doc, text: str, size: float = 8.5):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.name = "Consolas"
    r.font.size = Pt(size)
    rpr = r._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    fonts.set(qn("w:cs"), KN_FONT)
    p.paragraph_format.left_indent = Cm(0.5)
    return p
