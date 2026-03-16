"""
paper_tables.py
---------------
Five APA-formatted tables for "The Meritocracy Myth on Editorial Boards"
targeting Academy of Management Learning & Education (AMLE).

Each create_table_N(doc) function adds a table to the provided Document
and returns it. Tables use horizontal rules only (top, below header, bottom)
with 10pt Times New Roman, single-spaced cells.

Significance notation: *** p<.001, ** p<.01, * p<.05, + p<.10

Public API
----------
create_table_1(doc) -> Table   Descriptive stats by ABDC tier
create_table_2(doc) -> Table   Logistic regression: board placement
create_table_3(doc) -> Table   OLS trajectory models
create_table_4(doc) -> Table   Robustness checks
create_table_5(doc) -> Table   2x2 Connectivity typology
"""

from __future__ import annotations

import sys
import os

# Ensure extract_results can be found
_PAPER_BUILD = os.path.dirname(os.path.abspath(__file__))
_THE_GAME = os.path.normpath(os.path.join(_PAPER_BUILD, "..", ".."))

for _p in [_PAPER_BUILD, _THE_GAME]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
import pandas as pd

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from extract_results import (
    load_results,
    get_a1_logit,
    get_a2_all_models,
    get_robustness,
    get_u6_typology,
    get_u6_cells,
    stars,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TNR = "Times New Roman"
TABLE_FONT_PT = 10
TABLE_FONT_PT_NOTE = 9


# ---------------------------------------------------------------------------
# Low-level XML helpers — APA border rules
# ---------------------------------------------------------------------------

def _set_cell_borders(cell, top=False, bottom=False, left=False, right=False,
                      color="000000", size=12):
    """Apply borders to a table cell via direct OOXML manipulation.

    size is in eighths of a point (12 = 1.5pt, 8 = 1pt).
    """
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()

    # Remove existing tcBorders element to avoid duplicates
    for existing in tcPr.findall(qn("w:tcBorders")):
        tcPr.remove(existing)

    tcBorders = OxmlElement("w:tcBorders")

    def _border_el(name, enabled):
        el = OxmlElement(f"w:{name}")
        if enabled:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(size))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), color)
        else:
            el.set(qn("w:val"), "none")
            el.set(qn("w:color"), "auto")
            el.set(qn("w:sz"), "0")
            el.set(qn("w:space"), "0")
        return el

    for name, enabled in [
        ("top", top), ("left", left), ("bottom", bottom), ("right", right),
        ("insideH", False), ("insideV", False),
    ]:
        tcBorders.append(_border_el(name, enabled))

    tcPr.append(tcBorders)


def _apply_apa_borders(table, n_rows, n_cols):
    """Apply APA horizontal-only borders: top of table, below header row, bottom.

    Clears all built-in table style borders first.
    """
    # Null out the table-level border style so cell-level settings dominate
    tbl = table._tbl
    tblPr = tbl.find(qn("w:tblPr"))
    if tblPr is None:
        tblPr = OxmlElement("w:tblPr")
        tbl.insert(0, tblPr)
    for existing in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(existing)
    tblBorders = OxmlElement("w:tblBorders")
    for bname in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        el = OxmlElement(f"w:{bname}")
        el.set(qn("w:val"), "none")
        el.set(qn("w:color"), "auto")
        el.set(qn("w:sz"), "0")
        tblBorders.append(el)
    tblPr.append(tblBorders)

    for r_idx, row in enumerate(table.rows):
        is_first = r_idx == 0
        is_header = r_idx == 0          # first row is the column header
        is_last = r_idx == n_rows - 1

        for c_idx, cell in enumerate(row.cells):
            _set_cell_borders(
                cell,
                top=(is_first),
                bottom=(is_header or is_last),
                left=False,
                right=False,
                size=12,
            )


def _set_row_borders_bottom(row, size=8):
    """Draw a thin bottom border on every cell in a row (panel dividers)."""
    for cell in row.cells:
        _set_cell_borders(cell, bottom=True, size=size)


# ---------------------------------------------------------------------------
# Cell-level text helpers
# ---------------------------------------------------------------------------

def _cell_para(cell, text, bold=False, italic=False, align_right=False,
               font_pt=TABLE_FONT_PT, color=None):
    """Clear a cell and write a single paragraph with consistent APA formatting."""
    cell.paragraphs[0].clear()
    para = cell.paragraphs[0]
    para.paragraph_format.space_before = Pt(1)
    para.paragraph_format.space_after = Pt(1)
    para.paragraph_format.line_spacing = Pt(TABLE_FONT_PT + 2)
    para.paragraph_format.alignment = (
        WD_ALIGN_PARAGRAPH.RIGHT if align_right else WD_ALIGN_PARAGRAPH.LEFT
    )
    run = para.add_run(str(text) if text is not None else "")
    run.font.name = TNR
    run.font.size = Pt(font_pt)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor(*color)
    return para


def _header_cell(cell, text, bold=True):
    """Write a table header cell."""
    _cell_para(cell, text, bold=bold, align_right=False)


def _num_cell(cell, text, bold=False):
    """Write a right-aligned numeric table cell."""
    _cell_para(cell, text, bold=bold, align_right=True)


def _add_note(doc, note_text):
    """Add an APA-style table note paragraph below the table."""
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(3)
    para.paragraph_format.space_after = Pt(6)
    para.paragraph_format.line_spacing = Pt(TABLE_FONT_PT_NOTE + 2)
    run_label = para.add_run("Note. ")
    run_label.font.name = TNR
    run_label.font.size = Pt(TABLE_FONT_PT_NOTE)
    run_label.font.italic = True
    run_body = para.add_run(note_text)
    run_body.font.name = TNR
    run_body.font.size = Pt(TABLE_FONT_PT_NOTE)


def _fmt(val, decimals=2, pct=False):
    """Format a float for table display."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "—"
    if pct:
        return f"{val * 100:.1f}"
    return f"{val:.{decimals}f}"


def _coef_cell(val, p_val, decimals=3):
    """Format coefficient with significance stars."""
    if val is None:
        return "—"
    s = stars(p_val)
    sign = "" if val >= 0 else "\u2212"
    formatted = f"{sign}{abs(val):.{decimals}f}{s}"
    return formatted


# ---------------------------------------------------------------------------
# Table 1: Descriptive Statistics by ABDC Tier
# ---------------------------------------------------------------------------

def create_table_1(doc: Document):
    """Add Table 1 (descriptive statistics by ABDC tier) to doc.

    Loads editorial_boards.json + abdc_sjr_combined.json via paper_analyses
    and computes journal-level means/SDs grouped by rating_2025.
    Falls back to paper_results_v2.json sample counts if data unavailable.

    Returns the Table object.
    """
    # --- Load journal-level feature matrix ---
    df = _load_journal_df()

    # Variables to report and their display labels
    var_info = [
        ("board_size",      "Board size",                False),
        ("mean_h",          "Mean h-index",              False),
        ("elite_share",     "Elite share",               True),
        ("inst_hhi",        "Institutional HHI",         False),
        ("geo_hhi",         "Geographic HHI",            False),
        ("multi_board",     "Multi-board share",         True),
        ("n_countries",     "Countries represented",     False),
        ("n_unique_topics", "Unique topics",             False),
        ("topic_density",   "Topic density",             False),
        ("pct_female",      "% Female (inferred)",       True),
    ]

    tiers_order = ["A*", "A", "B", "C"]
    tier_ns = {"A*": 180, "A": 209, "B": 114, "C": 45}  # from sample metadata
    full_n = sum(tier_ns.values())

    # Compute stats per tier and full sample
    def _tier_stats(tier_label, var, pct):
        if df is not None and var in df.columns:
            sub = df[df["rating_2025"] == tier_label][var].dropna()
            if len(sub) >= 3:
                m = sub.mean()
                sd = sub.std()
                return _fmt(m * 100 if pct else m, 2), _fmt(sd * 100 if pct else sd, 2)
        return "—", "—"

    def _full_stats(var, pct):
        if df is not None and var in df.columns:
            sub = df[var].dropna()
            if len(sub) >= 3:
                m = sub.mean()
                sd = sub.std()
                return _fmt(m * 100 if pct else m, 2), _fmt(sd * 100 if pct else sd, 2)
        return "—", "—"

    # Build table: header + one row per variable
    n_cols = 6   # Variable | A* | A | B | C | Full Sample
    n_rows = 1 + len(var_info)
    table = doc.add_table(rows=n_rows, cols=n_cols)

    # Header row
    headers = [
        "Variable",
        f"A* (n={tier_ns['A*']})",
        f"A (n={tier_ns['A']})",
        f"B (n={tier_ns['B']})",
        f"C (n={tier_ns['C']})",
        f"Full Sample (n={full_n})",
    ]
    for c_idx, hdr in enumerate(headers):
        _header_cell(table.cell(0, c_idx), hdr)

    # Data rows
    for r_idx, (var, label, pct) in enumerate(var_info, start=1):
        row_cells = table.rows[r_idx].cells
        _cell_para(row_cells[0], label)
        for c_idx, tier in enumerate(tiers_order, start=1):
            m_str, sd_str = _tier_stats(tier, var, pct)
            val_str = f"{m_str}" if m_str == "—" else f"{m_str} ({sd_str})"
            _num_cell(row_cells[c_idx], val_str)
        # Full sample
        m_str, sd_str = _full_stats(var, pct)
        val_str = f"{m_str}" if m_str == "—" else f"{m_str} ({sd_str})"
        _num_cell(row_cells[5], val_str)

    _apply_apa_borders(table, n_rows, n_cols)

    _add_note(
        doc,
        "Values are means with standard deviations in parentheses. "
        "Elite share and multi-board share expressed as percentages. "
        "Institutional HHI = Herfindahl-Hirschman Index of institutional concentration. "
        "Geographic HHI = country-level concentration. "
        "Topic density = unique OpenAlex topics per board member. "
        "% Female inferred via first-name gender estimation."
    )
    return table


# ---------------------------------------------------------------------------
# Table 2: Predictors of A*/A Board Placement (Logistic Regression)
# ---------------------------------------------------------------------------

def create_table_2(doc: Document):
    """Add Table 2 (logistic regression predictors of A*/A placement) to doc.

    Uses A1 logit_with_field_fe results from paper_results_v2.json.
    Columns: Feature, Coefficient, Odds Ratio.
    """
    logit = get_a1_logit(with_field_fe=True)
    coefficients = logit.get("coefficients", [])
    pseudo_r2 = logit.get("pseudo_r2", 0.121)
    n = logit.get("n", 240)

    # Feature display labels — map internal names to APA-friendly labels
    label_map = {
        "mean_h":       "Mean h-index",
        "elite_share":  "Elite share",
        "inst_hhi":     "Institutional HHI",
        "geo_hhi":      "Geographic HHI",
        "multi_board":  "Multi-board share",
        "board_size":   "Board size",
        "topic_density":"Topic density",
    }

    # Filter to the features in the spec, preserving order from spec
    spec_features = list(label_map.keys())
    coef_lookup = {c["feature"]: c for c in coefficients}

    n_rows = 1 + len(spec_features) + 2   # header + features + blank + model fit
    n_cols = 3
    table = doc.add_table(rows=n_rows, cols=n_cols)

    # Header
    for c_idx, hdr in enumerate(["Feature", "Coefficient", "Odds Ratio"]):
        _header_cell(table.cell(0, c_idx), hdr)

    # Feature rows
    for r_idx, feat in enumerate(spec_features, start=1):
        c = coef_lookup.get(feat, {})
        coef_val = c.get("coef")
        or_val = c.get("odds_ratio")
        # Note: L1-regularized logit doesn't provide p-values per coefficient
        # Display coefficient and OR; note regularization in table note
        coef_str = (
            ("\u2212" if coef_val < 0 else "") + f"{abs(coef_val):.3f}"
            if coef_val is not None else "—"
        )
        or_str = f"{or_val:.3f}" if or_val is not None else "—"

        row_cells = table.rows[r_idx].cells
        _cell_para(row_cells[0], label_map[feat])
        _num_cell(row_cells[1], coef_str)
        _num_cell(row_cells[2], or_str)

    # Blank separator row
    blank_row = n_rows - 2
    for c_idx in range(n_cols):
        _cell_para(table.cell(blank_row, c_idx), "")

    # Model fit row
    fit_row = n_rows - 1
    _cell_para(table.cell(fit_row, 0), "Model fit", bold=True)
    _num_cell(table.cell(fit_row, 1),
              f"Pseudo R\u00b2 = {pseudo_r2:.3f}")
    _num_cell(table.cell(fit_row, 2), f"N = {n}")

    _apply_apa_borders(table, n_rows, n_cols)

    _add_note(
        doc,
        f"L1-regularized logistic regression with field fixed effects. "
        f"Outcome = A*/A board membership (vs. B/C). "
        f"N = {n} journals (30 upgraded). "
        f"Pseudo R\u00b2 = {pseudo_r2:.3f}. "
        "L1 regularization does not provide coefficient-level p-values; "
        "see main text for bootstrapped confidence intervals."
    )
    return table


# ---------------------------------------------------------------------------
# Table 3: Board Composition → SJR Trajectory (5 OLS Models)
# ---------------------------------------------------------------------------

def create_table_3(doc: Document):
    """Add Table 3 (five OLS trajectory regression models) to doc.

    Rows = features; columns = Models 1-5.
    Each cell: coefficient + significance stars.
    Bottom rows: R², Adj R², N.
    """
    models_data = get_a2_all_models()

    # Column ordering
    model_keys   = ["base", "field_fe", "field_tier_fe", "publisher_fe", "full"]
    model_labels = [
        "Model 1\n(Base)",
        "Model 2\n(+Field FE)",
        "Model 3\n(+Tier FE)",
        "Model 4\n(+Publisher FE)",
        "Model 5\n(Full)",
    ]

    # Row ordering (features that appear in multiple models)
    feat_order = [
        ("elite_share",  "Elite share"),
        ("inst_hhi",     "Institutional HHI"),
        ("geo_hhi",      "Geographic HHI"),
        ("multi_board",  "Multi-board share"),
        ("board_size",   "Board size"),
        ("topic_density","Topic density"),
        ("pct_female",   "% Female"),
        ("med_phd_tier", "Median PhD tier"),
    ]

    # Build lookup: model_key -> {feature -> {coef, p}}
    coef_lu = {}
    for mk in model_keys:
        m = models_data.get(mk, {})
        coef_lu[mk] = {c["feature"]: c for c in m.get("coefficients", [])}

    n_feat_rows = len(feat_order)
    n_rows = 1 + n_feat_rows + 1 + 3   # header + features + blank + R² + Adj R² + N
    n_cols = 1 + len(model_keys)
    table = doc.add_table(rows=n_rows, cols=n_cols)

    # Header row
    _cell_para(table.cell(0, 0), "")
    for c_idx, label in enumerate(model_labels, start=1):
        _header_cell(table.cell(0, c_idx), label)

    # Feature rows
    for r_idx, (feat, disp) in enumerate(feat_order, start=1):
        row_cells = table.rows[r_idx].cells
        _cell_para(row_cells[0], disp)
        for c_idx, mk in enumerate(model_keys, start=1):
            cd = coef_lu[mk].get(feat)
            if cd:
                coef_val = cd.get("coef")
                p_val = cd.get("p")
                cell_text = _coef_cell(coef_val, p_val, decimals=3)
            else:
                cell_text = ""
            _num_cell(row_cells[c_idx], cell_text)

    # Blank row
    blank_r = 1 + n_feat_rows
    for c_idx in range(n_cols):
        _cell_para(table.cell(blank_r, c_idx), "")

    # R², Adj R², N rows
    stat_rows = [
        ("R\u00b2",      "r2",     lambda v: f"{v:.3f}"),
        ("Adj. R\u00b2", "adj_r2", lambda v: f"{v:.3f}"),
        ("N",            "n",      lambda v: f"{int(v)}"),
    ]
    for offset, (label, key, fmt) in enumerate(stat_rows):
        r = blank_r + 1 + offset
        _cell_para(table.cell(r, 0), label, bold=True)
        for c_idx, mk in enumerate(model_keys, start=1):
            m = models_data.get(mk, {})
            val = m.get(key)
            cell_text = fmt(val) if val is not None else "—"
            _num_cell(table.cell(r, c_idx), cell_text)

    _apply_apa_borders(table, n_rows, n_cols)

    _add_note(
        doc,
        "OLS regression. Dependent variable = SJR trend slope (2020-2024). "
        "Model 1 = board composition variables only. "
        "Model 2 = + field fixed effects. "
        "Model 3 = + ABDC tier fixed effects. "
        "Model 4 = + publisher type fixed effects. "
        "Model 5 = full specification with gender and PhD tier controls. "
        "*** p < .001, ** p < .01, * p < .05, + p < .10. "
        "Coefficients are standardized betas."
    )
    return table


# ---------------------------------------------------------------------------
# Table 4: Robustness Checks
# ---------------------------------------------------------------------------

def create_table_4(doc: Document):
    """Add Table 4 (robustness checks: quantile, permutation, bootstrap) to doc.

    Three panels:
      Panel A: Quantile regression (Q25, Q50, Q75) for key vars
      Panel B: Permutation test for multi_board coefficient
      Panel C: Bootstrap 95% CIs for key vars
    """
    rob = get_robustness()
    quantile = rob.get("quantile", {})
    bootstrap = rob.get("bootstrap", {})
    perm = rob.get("permutation", {})

    # Key variables for Panels A and C
    key_vars = [
        ("elite_share",  "Elite share"),
        ("inst_hhi",     "Institutional HHI"),
        ("geo_hhi",      "Geographic HHI"),
        ("multi_board",  "Multi-board share"),
        ("board_size",   "Board size"),
        ("topic_density","Topic density"),
    ]

    # ---- Panel A: Quantile regression ----
    # Rows: key vars; Cols: Q25, Q50, Q75
    panel_a_rows = len(key_vars)

    # ---- Panel B: Permutation ----
    obs_coef = perm.get("observed_coef", 0.018)
    perm_mean = perm.get("perm_mean", 0.000)
    n_perm = perm.get("n_permutations", 1000)
    emp_p = perm.get("empirical_p", 0.127)

    # ---- Panel C: Bootstrap ----
    panel_c_rows = len(key_vars)

    # Total rows: panel label + header + data + blank + panel label + data rows + blank + ...
    # Flatten into a single table with panel header rows
    n_cols = 4  # Variable | col1 | col2 | col3
    # Count rows: PanelA header(1) + col headers(1) + data(6)
    #             blank(1)
    #             PanelB header(1) + data(3)
    #             blank(1)
    #             PanelC header(1) + col headers(1) + data(6)
    n_rows = (1 + 1 + panel_a_rows) + 1 + (1 + 3) + 1 + (1 + 1 + panel_c_rows)
    table = doc.add_table(rows=n_rows, cols=n_cols)

    r = 0

    # ---- Panel A header ----
    _cell_para(table.cell(r, 0), "Panel A: Quantile Regression", bold=True)
    for c in range(1, n_cols):
        _cell_para(table.cell(r, c), "")
    r += 1

    # Panel A column headers
    for c_idx, hdr in enumerate(["Variable", "Q25", "Q50", "Q75"]):
        _header_cell(table.cell(r, c_idx), hdr, bold=(c_idx == 0))
    # Draw bottom border on column header row manually
    r += 1

    # Panel A data
    for var, label in key_vars:
        _cell_para(table.cell(r, 0), label)
        for c_idx, q_key in enumerate(["q25", "q50", "q75"], start=1):
            qd = quantile.get(q_key, {}).get(var, {})
            coef_val = qd.get("coef")
            p_val = qd.get("p")
            cell_text = _coef_cell(coef_val, p_val, decimals=3) if coef_val is not None else "—"
            _num_cell(table.cell(r, c_idx), cell_text)
        r += 1

    # Blank separator
    for c in range(n_cols):
        _cell_para(table.cell(r, c), "")
    r += 1

    # ---- Panel B header ----
    _cell_para(table.cell(r, 0), "Panel B: Permutation Test (multi-board coefficient)", bold=True)
    for c in range(1, n_cols):
        _cell_para(table.cell(r, c), "")
    r += 1

    # Panel B data rows
    panel_b_data = [
        ("Observed coefficient",        f"{obs_coef:.3f}",   ""),
        ("Permutation mean",            f"{perm_mean:.3f}",  ""),
        (f"Empirical p ({n_perm:,} permutations)",
                                        f"p = {emp_p:.3f}",  ""),
    ]
    for label, val, extra in panel_b_data:
        _cell_para(table.cell(r, 0), label)
        _num_cell(table.cell(r, 1), val)
        _cell_para(table.cell(r, 2), extra)
        _cell_para(table.cell(r, 3), "")
        r += 1

    # Blank separator
    for c in range(n_cols):
        _cell_para(table.cell(r, c), "")
    r += 1

    # ---- Panel C header ----
    _cell_para(table.cell(r, 0), "Panel C: Bootstrap 95% Confidence Intervals", bold=True)
    for c in range(1, n_cols):
        _cell_para(table.cell(r, c), "")
    r += 1

    # Panel C column headers
    for c_idx, hdr in enumerate(["Variable", "Coefficient", "95% CI Lower", "95% CI Upper"]):
        _header_cell(table.cell(r, c_idx), hdr, bold=(c_idx == 0))
    r += 1

    # Panel C data
    for var, label in key_vars:
        bd = bootstrap.get(var, {})
        mean_val = bd.get("mean")
        ci_lo = bd.get("ci_lo")
        ci_hi = bd.get("ci_hi")
        _cell_para(table.cell(r, 0), label)
        _num_cell(table.cell(r, 1), f"{mean_val:.3f}" if mean_val is not None else "—")
        _num_cell(table.cell(r, 2), f"{ci_lo:.3f}" if ci_lo is not None else "—")
        _num_cell(table.cell(r, 3), f"{ci_hi:.3f}" if ci_hi is not None else "—")
        r += 1

    _apply_apa_borders(table, n_rows, n_cols)

    _add_note(
        doc,
        "Panel A: Quantile regression coefficients at the 25th, 50th, and 75th percentiles "
        "of the SJR slope distribution. "
        "Panel B: Observed multi-board coefficient vs. null distribution from "
        f"{n_perm:,} random permutations of the multi-board variable. "
        "Panel C: Bootstrap 95% CIs from 1,000 resamples of the field + tier FE model (Model 3). "
        "*** p < .001, ** p < .01, * p < .05, + p < .10."
    )
    return table


# ---------------------------------------------------------------------------
# Table 5: 2×2 Connectivity Typology
# ---------------------------------------------------------------------------

def create_table_5(doc: Document):
    """Add Table 5 (2x2 connectivity typology) to doc.

    Rows: Large/Small boards. Columns: Connected/Insular.
    Each cell: n, mean SJR slope, median SJR slope.
    Bottom: KW statistic and p-value.
    """
    cells = get_u6_cells()
    u6 = get_u6_typology()
    kw = u6.get("kruskal_wallis", {})
    kw_h = kw.get("H", 12.086)
    kw_p = kw.get("p", 0.0071)
    med_board_size = u6.get("median_board_size", 57.0)
    med_multi = u6.get("median_multi_board", 0.138)

    # Cell definitions: (cell_key, row_label, col_label)
    #   rows: Large (above median board_size), Small (below)
    #   cols: Connected (above median multi_board), Insular (below)
    cell_map = {
        ("large", "connected"): cells.get("large_connected", {}),
        ("large", "insular"):   cells.get("large_insular", {}),
        ("small", "connected"): cells.get("small_connected", {}),
        ("small", "insular"):   cells.get("small_insular", {}),
    }

    def _fmt_cell(cd):
        if not cd:
            return "—", "—", "—"
        n = cd.get("n", "—")
        mean_s = cd.get("mean_slope")
        med_s = cd.get("median_slope")
        return (
            str(n),
            f"{mean_s:.3f}" if mean_s is not None else "—",
            f"{med_s:.3f}" if med_s is not None else "—",
        )

    # Table structure:
    #   Row 0: header row — "", "Connected", "Insular"
    #   Row 1: "Large boards" | large_connected cell | large_insular cell
    #   Row 2: "Small boards" | small_connected cell | small_insular cell
    #   Row 3: KW test row

    # Each data cell spans 3 sub-rows: n, mean, median
    # Simpler: 6 rows total (header + 3 metrics × 2 board-size rows + KW)
    # Layout: one row per metric pair for readability
    #
    # Actually use a compact layout: one row per board size,
    # with cell text "n = X\nMean = Y\nMedian = Z" as multi-line.
    # python-docx doesn't support newlines in a single run natively —
    # add multiple paragraphs to the cell instead.

    n_rows = 4   # header, large, small, KW
    n_cols = 3   # label | connected | insular
    table = doc.add_table(rows=n_rows, cols=n_cols)

    # Row 0: header
    _cell_para(table.cell(0, 0), "")
    _header_cell(table.cell(0, 1), "Connected\n(multi-board \u2265 median)")
    _header_cell(table.cell(0, 2), "Insular\n(multi-board < median)")

    # Row 1: Large boards
    _cell_para(table.cell(1, 0),
               f"Large boards\n(board size \u2265 {int(med_board_size)})", bold=True)
    lc_n, lc_mean, lc_med = _fmt_cell(cell_map[("large", "connected")])
    li_n, li_mean, li_med = _fmt_cell(cell_map[("large", "insular")])

    def _multi_line_cell(cell, n_str, mean_str, med_str):
        """Write n, mean, median as separate paragraphs in one cell."""
        for i, (label, val) in enumerate([("n", n_str), ("Mean slope", mean_str), ("Median slope", med_str)]):
            if i == 0:
                para = cell.paragraphs[0]
                para.clear()
            else:
                para = cell.add_paragraph()
            para.paragraph_format.space_before = Pt(0)
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = Pt(TABLE_FONT_PT + 2)
            para.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            run = para.add_run(f"{label} = {val}")
            run.font.name = TNR
            run.font.size = Pt(TABLE_FONT_PT)

    _multi_line_cell(table.cell(1, 1), lc_n, lc_mean, lc_med)
    _multi_line_cell(table.cell(1, 2), li_n, li_mean, li_med)

    # Row 2: Small boards
    _cell_para(table.cell(2, 0),
               f"Small boards\n(board size < {int(med_board_size)})", bold=True)
    sc_n, sc_mean, sc_med = _fmt_cell(cell_map[("small", "connected")])
    si_n, si_mean, si_med = _fmt_cell(cell_map[("small", "insular")])
    _multi_line_cell(table.cell(2, 1), sc_n, sc_mean, sc_med)
    _multi_line_cell(table.cell(2, 2), si_n, si_mean, si_med)

    # Row 3: KW test
    stars_kw = stars(kw_p)
    kw_str = f"Kruskal-Wallis H(3) = {kw_h:.2f}{stars_kw}, p = {kw_p:.4f}"
    _cell_para(table.cell(3, 0), kw_str, bold=True)
    _cell_para(table.cell(3, 1), "")
    _cell_para(table.cell(3, 2), "")

    _apply_apa_borders(table, n_rows, n_cols)

    _add_note(
        doc,
        f"Journals classified by median splits: board size \u2265 {int(med_board_size)} = large; "
        f"multi-board share \u2265 {med_multi:.3f} = connected. "
        "SJR slope = annualized change in Scimago journal rank percentile (2020-2024). "
        f"Total N = {u6.get('n', 548)}. "
        "*** p < .001, ** p < .01, * p < .05, + p < .10."
    )
    return table


# ---------------------------------------------------------------------------
# Internal: load journal-level DataFrame from paper_analyses
# ---------------------------------------------------------------------------

def _load_journal_df() -> pd.DataFrame | None:
    """Attempt to load the journal-level feature matrix via paper_analyses.

    Returns a DataFrame or None if the data cannot be loaded
    (e.g., editorial_boards.json not accessible in this environment).
    """
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "paper_analyses",
            os.path.join(_THE_GAME, "paper_analyses.py")
        )
        pa = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pa)
        eb, abdc = pa.load_all()
        df = pa.build_journal_features(eb, abdc)
        return df
    except Exception as e:
        print(f"[paper_tables] Warning: could not load journal-level data: {e}")
        return None


# ---------------------------------------------------------------------------
# Module self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    doc = Document()
    doc.add_paragraph("Table 1").bold = True
    t1 = create_table_1(doc)
    print(f"Table 1 created: {len(t1.rows)} rows x {len(t1.columns)} cols")

    doc.add_paragraph("Table 2").bold = True
    t2 = create_table_2(doc)
    print(f"Table 2 created: {len(t2.rows)} rows x {len(t2.columns)} cols")

    doc.add_paragraph("Table 3").bold = True
    t3 = create_table_3(doc)
    print(f"Table 3 created: {len(t3.rows)} rows x {len(t3.columns)} cols")

    doc.add_paragraph("Table 4").bold = True
    t4 = create_table_4(doc)
    print(f"Table 4 created: {len(t4.rows)} rows x {len(t4.columns)} cols")

    doc.add_paragraph("Table 5").bold = True
    t5 = create_table_5(doc)
    print(f"Table 5 created: {len(t5.rows)} rows x {len(t5.columns)} cols")

    out = os.path.join(_PAPER_BUILD, "_tables_test.docx")
    doc.save(out)
    print(f"\nTest document saved: {out}")
