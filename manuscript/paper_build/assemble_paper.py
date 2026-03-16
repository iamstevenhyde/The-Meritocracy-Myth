#!/usr/bin/env python3
"""
assemble_paper.py
Merge all sections, tables, figures, and references into the final .docx.

Output: C:/Users/User/Desktop/The Game/Underdog lit/Hyde_Steele_Meritocracy_Myth_AMLE.docx
"""

import sys, re, os
from pathlib import Path

# Ensure our build directory is on the path
BUILD_DIR = Path(__file__).parent
sys.path.insert(0, str(BUILD_DIR))
sys.path.insert(0, str(BUILD_DIR.parent.parent))  # The Game/

from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

from paper_styles import create_styled_document, add_running_header
from paper_tables import create_table_1, create_table_2, create_table_3, create_table_4, create_table_5
from paper_figures import create_figure_1, create_figure_2
from references import get_all_references

# ── Configuration ──
TITLE = (
    "The Meritocracy Myth on Editorial Boards: Why the Prestige Reproduction "
    "that Governs Academic Publishing Undermines the Journals It Purports to Serve"
)
AUTHORS = "Steven Hyde and Logan Steele"
AFFILIATIONS = "Boise State University"
OUTPUT_PATH = BUILD_DIR.parent / "Hyde_Steele_Meritocracy_Myth_AMLE.docx"

SECTIONS_DIR = BUILD_DIR / "sections"
FIGURES_DIR = BUILD_DIR / "figures"

# Section order for assembly
SECTION_ORDER = [
    "abstract.md",
    "introduction.md",
    "theory_hypotheses.md",
    "methods.md",
    "results.md",
    "discussion.md",
]


def _add_title_page(doc):
    """Add APA title page."""
    # Title
    p = doc.add_paragraph()
    p.style = doc.styles['TitlePage']
    p.add_run(TITLE)

    # Blank line
    doc.add_paragraph()

    # Authors
    p = doc.add_paragraph()
    p.style = doc.styles['AuthorInfo']
    p.add_run(AUTHORS)

    # Affiliation
    p = doc.add_paragraph()
    p.style = doc.styles['AuthorInfo']
    p.add_run(AFFILIATIONS)

    # Blank lines
    doc.add_paragraph()
    doc.add_paragraph()

    # Author note placeholder
    p = doc.add_paragraph()
    p.style = doc.styles['AuthorInfo']
    run = p.add_run("Author Note")
    run.bold = True

    p = doc.add_paragraph()
    p.style = doc.styles['Normal']
    p.paragraph_format.first_line_indent = Pt(0)
    p.add_run(
        "Steven Hyde and Logan Steele, Department of Management, "
        "Boise State University."
    )

    p = doc.add_paragraph()
    p.style = doc.styles['Normal']
    p.paragraph_format.first_line_indent = Pt(0)
    p.add_run("Correspondence concerning this article should be addressed to Steven Hyde, ")
    p.add_run("Department of Management, Boise State University, Boise, ID 83725. ")
    p.add_run("E-mail: stevenhyde@boisestate.edu")

    # Page break
    doc.add_page_break()


def _parse_markdown_to_docx(doc, text):
    """
    Convert markdown text to python-docx paragraphs.
    Handles: # headings, ## headings, ### headings, *italic*, **bold**,
    *Hypothesis N:* blocks, [TABLE_N] / [FIGURE_N] markers, | tables |.
    """
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Skip empty lines
        if not stripped:
            i += 1
            continue

        # Table markers
        if re.match(r'\[TABLE_\d+\]', stripped):
            _insert_table_marker(doc, stripped)
            i += 1
            continue

        # Figure markers
        if re.match(r'\[FIGURE_\d+\]', stripped):
            _insert_figure_marker(doc, stripped)
            i += 1
            continue

        # Markdown table (skip — tables come from paper_tables.py)
        if stripped.startswith("|") and "|" in stripped[1:]:
            # Skip markdown tables — they'll be rendered by paper_tables.py
            i += 1
            continue

        # Heading 1
        if stripped.startswith("# ") and not stripped.startswith("## "):
            p = doc.add_paragraph()
            p.style = doc.styles['Heading 1']
            p.add_run(stripped[2:].strip())
            i += 1
            continue

        # Heading 2
        if stripped.startswith("## ") and not stripped.startswith("### "):
            p = doc.add_paragraph()
            p.style = doc.styles['Heading 2']
            p.add_run(stripped[3:].strip())
            i += 1
            continue

        # Heading 3
        if stripped.startswith("### "):
            p = doc.add_paragraph()
            p.style = doc.styles['Heading 3']
            p.add_run(stripped[4:].strip())
            i += 1
            continue

        # Hypothesis lines (italic block)
        if stripped.startswith("*Hypothesis") or stripped.startswith("_Hypothesis"):
            p = doc.add_paragraph()
            p.style = doc.styles['Hypothesis']
            # Remove markdown italic markers
            clean = stripped.strip("*_")
            run = p.add_run(clean)
            run.italic = True
            i += 1
            continue

        # Normal paragraph with inline formatting
        p = doc.add_paragraph()
        p.style = doc.styles['Normal']
        _add_formatted_runs(p, stripped)
        i += 1


def _add_formatted_runs(paragraph, text):
    """Parse inline markdown (**bold**, *italic*) into runs."""
    # Split on bold and italic markers
    # Pattern: **bold** or *italic* (non-greedy)
    parts = re.split(r'(\*\*[^*]+\*\*|\*[^*]+\*)', text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("*") and part.endswith("*"):
            run = paragraph.add_run(part[1:-1])
            run.italic = True
        else:
            paragraph.add_run(part)


def _insert_table_marker(doc, marker):
    """Insert a placeholder note for table insertion."""
    # Extract table number
    m = re.match(r'\[TABLE_(\d+)\]', marker)
    if not m:
        return
    n = int(m.group(1))
    p = doc.add_paragraph()
    p.style = doc.styles['Normal']
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(f"[Insert Table {n} about here]")
    run.italic = True


def _insert_figure_marker(doc, marker):
    """Insert a placeholder note for figure insertion."""
    m = re.match(r'\[FIGURE_(\d+)\]', marker)
    if not m:
        return
    n = int(m.group(1))
    p = doc.add_paragraph()
    p.style = doc.styles['Normal']
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(f"[Insert Figure {n} about here]")
    run.italic = True


def _add_abstract_section(doc):
    """Add Abstract with Keywords."""
    # Heading
    p = doc.add_paragraph()
    p.style = doc.styles['Heading 1']
    p.add_run("Abstract")

    # Read abstract text
    abstract_path = SECTIONS_DIR / "abstract.md"
    text = abstract_path.read_text(encoding="utf-8")

    # Split abstract from keywords
    lines = text.strip().split("\n")
    abstract_lines = []
    keywords_line = ""
    for line in lines:
        if line.strip().startswith("**Keywords:**") or line.strip().startswith("*Keywords:*"):
            keywords_line = line.strip()
        elif line.strip():
            abstract_lines.append(line.strip())

    # Abstract paragraph (no indent)
    p = doc.add_paragraph()
    p.style = doc.styles['Abstract']
    abstract_text = " ".join(abstract_lines)
    p.add_run(abstract_text)

    # Keywords
    if keywords_line:
        p = doc.add_paragraph()
        p.style = doc.styles['Keywords']
        # Clean markdown bold
        clean = keywords_line.replace("**Keywords:**", "").replace("*Keywords:*", "").strip()
        run = p.add_run("Keywords: ")
        run.italic = True
        p.add_run(clean)

    doc.add_page_break()


def _add_references_section(doc):
    """Add References in APA 7th format."""
    p = doc.add_paragraph()
    p.style = doc.styles['Heading 1']
    p.add_run("References")

    refs = get_all_references()
    for ref in refs:
        p = doc.add_paragraph()
        p.style = doc.styles['Reference']
        p.add_run(ref["entry"])


def _add_tables_section(doc):
    """Add all tables at the end (per APA manuscript format)."""
    doc.add_page_break()

    # Table 1
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    p.add_run("Table 1")
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    run = p.add_run("Descriptive Statistics by ABDC Tier")
    run.italic = True
    try:
        create_table_1(doc)
    except Exception as e:
        p = doc.add_paragraph()
        p.add_run(f"[Table 1 generation error: {e}]")
    doc.add_paragraph()  # spacing

    # Table 2
    doc.add_page_break()
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    p.add_run("Table 2")
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    run = p.add_run("Predictors of A*/A Board Placement (Logistic Regression)")
    run.italic = True
    try:
        create_table_2(doc)
    except Exception as e:
        p = doc.add_paragraph()
        p.add_run(f"[Table 2 generation error: {e}]")

    # Table 3
    doc.add_page_break()
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    p.add_run("Table 3")
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    run = p.add_run("Board Composition and SJR Trajectory: OLS Regression Results")
    run.italic = True
    try:
        create_table_3(doc)
    except Exception as e:
        p = doc.add_paragraph()
        p.add_run(f"[Table 3 generation error: {e}]")

    # Table 4
    doc.add_page_break()
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    p.add_run("Table 4")
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    run = p.add_run("Robustness Checks")
    run.italic = True
    try:
        create_table_4(doc)
    except Exception as e:
        p = doc.add_paragraph()
        p.add_run(f"[Table 4 generation error: {e}]")

    # Table 5
    doc.add_page_break()
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    p.add_run("Table 5")
    p = doc.add_paragraph()
    p.style = doc.styles['TableTitle']
    run = p.add_run("2x2 Connectivity Typology: SJR Trajectories by Board Size and Multi-Board Share")
    run.italic = True
    try:
        create_table_5(doc)
    except Exception as e:
        p = doc.add_paragraph()
        p.add_run(f"[Table 5 generation error: {e}]")


def _add_figures_section(doc):
    """Add figures at the end."""
    doc.add_page_break()

    # Figure 1
    p = doc.add_paragraph()
    p.style = doc.styles['FigureCaption']
    run = p.add_run("Figure 1")
    run.bold = True
    p = doc.add_paragraph()
    p.style = doc.styles['FigureCaption']
    run = p.add_run(
        "Standardized coefficients from OLS regression of SJR trajectory on board composition "
        "(Model 3: field and tier fixed effects, N = 529). Horizontal bars represent 95% "
        "bootstrap confidence intervals. Board size is the only consistently significant predictor."
    )
    run.italic = True
    fig1_path = str(FIGURES_DIR / "figure_1_coefficient_plot.png")
    if os.path.exists(fig1_path):
        doc.add_picture(fig1_path, width=Inches(5.5))
    else:
        p = doc.add_paragraph()
        p.add_run("[Figure 1 not found]")

    doc.add_page_break()

    # Figure 2
    p = doc.add_paragraph()
    p.style = doc.styles['FigureCaption']
    run = p.add_run("Figure 2")
    run.bold = True
    p = doc.add_paragraph()
    p.style = doc.styles['FigureCaption']
    run = p.add_run(
        "SJR trajectory by 2x2 connectivity typology (board size x multi-board share). "
        "Large-Connected journals (n = 163) exhibit trajectories nearly five times those of "
        "Large-Insular journals (n = 110). Kruskal-Wallis H(3) = 12.09, p = .007."
    )
    run.italic = True
    fig2_path = str(FIGURES_DIR / "figure_2_typology_boxplot.png")
    if os.path.exists(fig2_path):
        doc.add_picture(fig2_path, width=Inches(5.5))
    else:
        p = doc.add_paragraph()
        p.add_run("[Figure 2 not found]")


def _count_words(doc):
    """Approximate word count."""
    total = 0
    for p in doc.paragraphs:
        total += len(p.text.split())
    return total


def main():
    print("=" * 60)
    print("ASSEMBLING: Hyde & Steele — Meritocracy Myth — AMLE")
    print("=" * 60)

    # 1. Create styled document
    print("\n1. Creating styled document...")
    doc = create_styled_document()
    add_running_header(doc, "MERITOCRACY MYTH")

    # 2. Title page
    print("2. Adding title page...")
    _add_title_page(doc)

    # 3. Abstract (special handling)
    print("3. Adding abstract...")
    _add_abstract_section(doc)

    # 4. Body sections (Introduction through Discussion)
    for section_file in SECTION_ORDER[1:]:  # Skip abstract (already added)
        section_path = SECTIONS_DIR / section_file
        if not section_path.exists():
            print(f"   WARNING: {section_file} not found, skipping")
            continue

        section_name = section_file.replace(".md", "").replace("_", " ").title()
        print(f"4. Adding {section_name}...")

        text = section_path.read_text(encoding="utf-8")
        _parse_markdown_to_docx(doc, text)

    # 5. References
    print("5. Adding references...")
    _add_references_section(doc)

    # 6. Tables (appended per APA manuscript format)
    print("6. Adding tables...")
    _add_tables_section(doc)

    # 7. Figures
    print("7. Adding figures...")
    # Generate figures first
    print("   Generating Figure 1...")
    try:
        create_figure_1(str(FIGURES_DIR))
    except Exception as e:
        print(f"   WARNING: Figure 1 error: {e}")
    print("   Generating Figure 2...")
    try:
        create_figure_2(str(FIGURES_DIR))
    except Exception as e:
        print(f"   WARNING: Figure 2 error: {e}")
    _add_figures_section(doc)

    # 8. Save
    print(f"\n8. Saving to {OUTPUT_PATH}...")
    doc.save(str(OUTPUT_PATH))

    # 9. Stats
    wc = _count_words(doc)
    n_paras = len(doc.paragraphs)
    n_tables = len(doc.tables)
    print(f"\n{'=' * 60}")
    print(f"DONE!")
    print(f"  Word count: ~{wc:,}")
    print(f"  Paragraphs: {n_paras}")
    print(f"  Tables: {n_tables}")
    print(f"  Output: {OUTPUT_PATH}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
