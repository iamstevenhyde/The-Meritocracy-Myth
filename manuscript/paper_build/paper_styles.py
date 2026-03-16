"""
paper_styles.py
---------------
python-docx style definitions for an APA-formatted academic paper
targeting the Academy of Management Learning & Education (AMLE).

Public API
----------
create_styled_document()   -> Document
add_running_header(doc, title)
set_page_numbers(doc)
"""

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import copy


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

TNR = "Times New Roman"

def _ensure_style(doc, name, style_type=WD_STYLE_TYPE.PARAGRAPH):
    """Return an existing style or create a new one."""
    if name in doc.styles:
        return doc.styles[name]
    return doc.styles.add_style(name, style_type)


def _set_font(run_or_font, name=TNR, size_pt=12, bold=False, italic=False,
              color=None):
    """Apply font properties to a Font object or a Run."""
    font = run_or_font if hasattr(run_or_font, "name") else run_or_font.font
    font.name = name
    font.size = Pt(size_pt)
    font.bold = bold
    font.italic = italic
    if color:
        font.color.rgb = RGBColor(*color)


def _set_paragraph_format(pf, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                           first_line_indent=None, left_indent=None,
                           space_before=0, space_after=0,
                           line_spacing=None, line_spacing_rule=None):
    """Apply paragraph-level formatting."""
    pf.alignment = alignment
    if first_line_indent is not None:
        pf.first_line_indent = first_line_indent
    if left_indent is not None:
        pf.left_indent = left_indent
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    if line_spacing is not None:
        pf.line_spacing = line_spacing
    if line_spacing_rule is not None:
        pf.line_spacing_rule = line_spacing_rule


# ---------------------------------------------------------------------------
# Document setup
# ---------------------------------------------------------------------------

def _set_document_margins(doc):
    """Set 1-inch margins on all sides for all sections."""
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
        # Reserve header/footer space within the 1" margin
        section.header_distance = Inches(0.5)
        section.footer_distance = Inches(0.5)


def _configure_default_style(doc):
    """Configure the built-in 'Normal' style as the document default."""
    style = doc.styles["Normal"]
    _set_font(style.font, size_pt=12)
    pf = style.paragraph_format
    _set_paragraph_format(
        pf,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0.5),
        space_before=0,
        space_after=0,
        line_spacing=Pt(24),                        # double-spaced at 12pt base
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


# ---------------------------------------------------------------------------
# Style definitions
# ---------------------------------------------------------------------------

def _apply_normal(doc):
    """1. Normal — 12pt TNR, double-spaced, 0.5" first-line indent, 0pt before/after."""
    style = doc.styles["Normal"]
    _set_font(style.font, size_pt=12)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0.5),
        space_before=0,
        space_after=0,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_heading1(doc):
    """2. Heading1 — 14pt TNR bold, centered, no indent, 24pt before/12pt after."""
    style = _ensure_style(doc, "Heading 1")
    _set_font(style.font, size_pt=14, bold=True)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
        first_line_indent=Inches(0),
        space_before=24,
        space_after=12,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_heading2(doc):
    """3. Heading2 — 12pt TNR bold, left-aligned, no indent, 18pt before/6pt after."""
    style = _ensure_style(doc, "Heading 2")
    _set_font(style.font, size_pt=12, bold=True)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0),
        space_before=18,
        space_after=6,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_heading3(doc):
    """4. Heading3 — 12pt TNR bold italic, left-aligned, no indent, 12pt before/6pt after."""
    style = _ensure_style(doc, "Heading 3")
    _set_font(style.font, size_pt=12, bold=True, italic=True)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0),
        space_before=12,
        space_after=6,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_hypothesis(doc):
    """5. Hypothesis — 12pt TNR italic, 0.5" left indent, no first-line indent, 12pt before/after."""
    style = _ensure_style(doc, "Hypothesis")
    _set_font(style.font, size_pt=12, italic=True)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0),
        left_indent=Inches(0.5),
        space_before=12,
        space_after=12,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_table_title(doc):
    """6. TableTitle — 12pt TNR bold italic, no indent, 12pt before/6pt after."""
    style = _ensure_style(doc, "TableTitle")
    _set_font(style.font, size_pt=12, bold=True, italic=True)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0),
        space_before=12,
        space_after=6,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_table_note(doc):
    """7. TableNote — 10pt TNR, no indent, 6pt before."""
    style = _ensure_style(doc, "TableNote")
    _set_font(style.font, size_pt=10)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0),
        space_before=6,
        space_after=0,
        line_spacing=Pt(20),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_reference(doc):
    """8. Reference — 11pt TNR, 0.5" hanging indent, 0pt before/3pt after."""
    style = _ensure_style(doc, "Reference")
    _set_font(style.font, size_pt=11)
    pf = style.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    # Hanging indent: left_indent=0.5", first_line_indent=-0.5"
    pf.left_indent = Inches(0.5)
    pf.first_line_indent = Inches(-0.5)
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    pf.line_spacing = Pt(22)
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY


def _apply_title_page(doc):
    """9. TitlePage — 14pt TNR bold, centered, double-spaced."""
    style = _ensure_style(doc, "TitlePage")
    _set_font(style.font, size_pt=14, bold=True)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
        first_line_indent=Inches(0),
        space_before=0,
        space_after=0,
        line_spacing=Pt(28),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_author_info(doc):
    """10. AuthorInfo — 12pt TNR, centered."""
    style = _ensure_style(doc, "AuthorInfo")
    _set_font(style.font, size_pt=12)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
        first_line_indent=Inches(0),
        space_before=0,
        space_after=0,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_abstract(doc):
    """11. Abstract — 12pt TNR, no first-line indent, double-spaced."""
    style = _ensure_style(doc, "Abstract")
    _set_font(style.font, size_pt=12)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0),
        space_before=0,
        space_after=0,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_keywords(doc):
    """12. Keywords — 12pt TNR italic, 0.5" indent."""
    style = _ensure_style(doc, "Keywords")
    _set_font(style.font, size_pt=12, italic=True)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0),
        left_indent=Inches(0.5),
        space_before=0,
        space_after=0,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


def _apply_figure_caption(doc):
    """13. FigureCaption — 12pt TNR, no indent."""
    style = _ensure_style(doc, "FigureCaption")
    _set_font(style.font, size_pt=12)
    _set_paragraph_format(
        style.paragraph_format,
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        first_line_indent=Inches(0),
        space_before=6,
        space_after=6,
        line_spacing=Pt(24),
        line_spacing_rule=WD_LINE_SPACING.EXACTLY,
    )


# ---------------------------------------------------------------------------
# Running header and page numbers
# ---------------------------------------------------------------------------

def add_running_header(doc, title):
    """
    Add an APA-style running header to all sections.

    APA 7th edition format:
      - Title page:    "Running head: SHORTENED TITLE"   (left)   page number (right)
      - Other pages:   "SHORTENED TITLE"                 (left)   page number (right)

    Parameters
    ----------
    doc : Document
        The python-docx Document object.
    title : str
        The shortened running head text (will be uppercased automatically).
        Keep to 50 characters or fewer per APA guidelines.
    """
    short_title = title.upper()[:50]

    for i, section in enumerate(doc.sections):
        header = section.header
        # Clear any existing content
        for para in header.paragraphs:
            for run in para.runs:
                run.text = ""

        # APA running header sits in a single paragraph with a tab stop
        # separating the left-aligned title from the right-aligned page number.
        if header.paragraphs:
            para = header.paragraphs[0]
        else:
            para = header.add_paragraph()

        para.clear()
        para.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        para.paragraph_format.space_before = Pt(0)
        para.paragraph_format.space_after = Pt(0)
        para.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE

        # Left text: "Running head: TITLE" on title page, just "TITLE" elsewhere
        prefix = f"Running head: {short_title}" if i == 0 else short_title
        left_run = para.add_run(prefix)
        _set_font(left_run, size_pt=12)

        # Tab to right-align the page number
        para.add_run("\t")

        # Inline page-number field on the right
        _add_page_number_field(para)

        # Set a right-aligned tab stop at the text width (6.5" for 1" margins)
        _set_right_tab(para, Inches(6.5))

        # Ensure header font is TNR throughout
        for run in para.runs:
            run.font.name = TNR
            run.font.size = Pt(12)


def set_page_numbers(doc):
    """
    Add page numbers top-right to the primary section header.

    This is a standalone alternative to add_running_header() for documents
    that only need page numbers without a running title.  When using
    add_running_header(), page numbers are already embedded — do not call
    both functions on the same document.

    Parameters
    ----------
    doc : Document
        The python-docx Document object.
    """
    for section in doc.sections:
        header = section.header
        if header.paragraphs:
            para = header.paragraphs[0]
        else:
            para = header.add_paragraph()

        para.clear()
        para.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        para.paragraph_format.space_before = Pt(0)
        para.paragraph_format.space_after = Pt(0)
        para.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE

        _add_page_number_field(para)

        for run in para.runs:
            run.font.name = TNR
            run.font.size = Pt(12)


# ---------------------------------------------------------------------------
# Low-level XML helpers for page number fields and tab stops
# ---------------------------------------------------------------------------

def _add_page_number_field(paragraph):
    """Insert a Word PAGE field (current page number) into a paragraph."""
    run = paragraph.add_run()
    run.font.name = TNR
    run.font.size = Pt(12)

    fldChar_begin = OxmlElement("w:fldChar")
    fldChar_begin.set(qn("w:fldCharType"), "begin")

    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = " PAGE "

    fldChar_end = OxmlElement("w:fldChar")
    fldChar_end.set(qn("w:fldCharType"), "end")

    run._r.append(fldChar_begin)
    run._r.append(instrText)
    run._r.append(fldChar_end)


def _set_right_tab(paragraph, position):
    """
    Add a right-aligned tab stop at `position` to the paragraph's pPr.

    Parameters
    ----------
    position : Length
        A python-docx Length value (e.g., Inches(6.5)).
    """
    pPr = paragraph._p.get_or_add_pPr()

    # Remove any existing tabs element to avoid duplicates
    for existing in pPr.findall(qn("w:tabs")):
        pPr.remove(existing)

    tabs = OxmlElement("w:tabs")
    tab = OxmlElement("w:tab")
    tab.set(qn("w:val"), "right")
    tab.set(qn("w:pos"), str(int(position)))
    tabs.append(tab)
    pPr.append(tabs)


# ---------------------------------------------------------------------------
# Public factory function
# ---------------------------------------------------------------------------

def create_styled_document():
    """
    Create and return a python-docx Document with all AMLE/APA styles applied.

    Returns
    -------
    Document
        A configured Document object ready for content.

    Usage
    -----
    >>> from paper_styles import create_styled_document, add_running_header
    >>> doc = create_styled_document()
    >>> add_running_header(doc, "Meritocracy Myth on Editorial Boards")
    >>> p = doc.add_paragraph("Body text here.", style="Normal")
    >>> doc.save("paper.docx")
    """
    doc = Document()

    # 1. Global margins
    _set_document_margins(doc)

    # 2. Apply all paragraph styles
    _apply_normal(doc)
    _apply_heading1(doc)
    _apply_heading2(doc)
    _apply_heading3(doc)
    _apply_hypothesis(doc)
    _apply_table_title(doc)
    _apply_table_note(doc)
    _apply_reference(doc)
    _apply_title_page(doc)
    _apply_author_info(doc)
    _apply_abstract(doc)
    _apply_keywords(doc)
    _apply_figure_caption(doc)

    # 3. Remove the default empty paragraph Word inserts, then return
    # (Caller adds content; we leave the document empty but styled.)
    for para in doc.paragraphs:
        p = para._element
        p.getparent().remove(p)

    return doc


# ---------------------------------------------------------------------------
# Quick self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import os

    out_path = os.path.join(os.path.dirname(__file__), "_style_test.docx")

    doc = create_styled_document()
    add_running_header(doc, "Meritocracy Myth on Editorial Boards")

    # Title page
    doc.add_paragraph("The Meritocracy Myth on Editorial Boards", style="TitlePage")
    doc.add_paragraph("Steven Hyde & Logan Steele", style="AuthorInfo")
    doc.add_paragraph("Academy of Management Learning & Education", style="AuthorInfo")
    doc.add_paragraph()  # blank

    # Abstract
    doc.add_paragraph("Abstract", style="Heading 1")
    doc.add_paragraph(
        "Institutional prestige, not scholarly merit, drives editorial board composition. "
        "Using a sample of 662 journals and 28,403 board members across five waves, "
        "we show that h-index does not predict board placement once institution enters "
        "the model. Connectivity (multi-board share) is the strongest predictor of "
        "journal trajectory.",
        style="Abstract",
    )
    doc.add_paragraph(
        "Keywords: editorial boards, prestige, meritocracy, institutional theory",
        style="Keywords",
    )

    # Body
    doc.add_paragraph("Introduction", style="Heading 1")
    doc.add_paragraph(
        "This is normal body text with a half-inch first-line indent and double spacing. "
        "The font is 12-point Times New Roman throughout, consistent with APA 7th edition "
        "and AMLE submission requirements.",
        style="Normal",
    )

    doc.add_paragraph("Theory and Hypotheses", style="Heading 1")
    doc.add_paragraph("Prestige and Board Composition", style="Heading 2")
    doc.add_paragraph("The Role of Connectivity", style="Heading 3")
    doc.add_paragraph(
        "Hypothesis 1: Institutional prestige predicts editorial board placement "
        "above and beyond individual scholarly merit.",
        style="Hypothesis",
    )

    # Table example
    doc.add_paragraph("Table 1", style="TableTitle")
    doc.add_paragraph("Descriptive Statistics and Correlations", style="TableTitle")
    doc.add_paragraph(
        "Note. N = 662 journals. h-index = mean board member h-index. "
        "elite_share = proportion of board from top-25 institutions. "
        "* p < .05. ** p < .01.",
        style="TableNote",
    )

    # Figure caption
    doc.add_paragraph(
        "Figure 1. Predicted journal SJR trajectory by multi-board share quartile.",
        style="FigureCaption",
    )

    # References
    doc.add_paragraph("References", style="Heading 1")
    doc.add_paragraph(
        "DiMaggio, P. J., & Powell, W. W. (1983). The iron cage revisited: "
        "Institutional isomorphism and collective rationality in organizational fields. "
        "American Sociological Review, 48(2), 147–160.",
        style="Reference",
    )
    doc.add_paragraph(
        "Deephouse, D. L. (1996). Does isomorphism legitimate? "
        "Academy of Management Journal, 39(4), 1024–1039.",
        style="Reference",
    )

    doc.save(out_path)
    print(f"Test document saved to: {out_path}")
