"""
extract_results.py
Data accessor module for paper_results_v2.json and underdog_results.json.

Loads from:
  - C:/Users/User/Desktop/The Game/paper_results_v2.json  (falls back to paper_results.json)
  - C:/Users/User/Desktop/The Game/underdog_results.json

All accessors return sensible defaults on missing keys rather than raising.
APA formatting helpers cover the most common stat reporting patterns for AMLE.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

_DATA_DIR = Path("C:/Users/User/Desktop/The Game")
_PAPER_V2 = _DATA_DIR / "paper_results_v2.json"
_PAPER_V1 = _DATA_DIR / "paper_results.json"
_UNDERDOG  = _DATA_DIR / "underdog_results.json"


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def load_results() -> tuple[dict, dict]:
    """Load and cache both result files.

    Returns
    -------
    (paper_results, underdog_results)
        paper_results is from paper_results_v2.json when it exists,
        otherwise falls back to paper_results.json.
        Either dict is empty if the file cannot be read.
    """
    # Paper results — prefer v2
    paper: dict = {}
    for candidate in (_PAPER_V2, _PAPER_V1):
        if candidate.exists():
            try:
                with open(candidate, encoding="utf-8") as fh:
                    paper = json.load(fh)
                break
            except (json.JSONDecodeError, OSError):
                pass

    # Underdog results
    underdog: dict = {}
    if _UNDERDOG.exists():
        try:
            with open(_UNDERDOG, encoding="utf-8") as fh:
                underdog = json.load(fh)
        except (json.JSONDecodeError, OSError):
            pass

    return paper, underdog


def _paper() -> dict:
    return load_results()[0]


def _underdog() -> dict:
    return load_results()[1]


# ---------------------------------------------------------------------------
# Sample
# ---------------------------------------------------------------------------

def get_sample() -> dict:
    """Return the top-level sample metadata dict.

    Typical keys: n_journals, n_upgraded, n_stable, n_downgraded,
                  n_fields, rating_dist.
    """
    return _paper().get("sample", {})


# ---------------------------------------------------------------------------
# A1 — Upgraded vs. Stable
# ---------------------------------------------------------------------------

def get_a1_comparisons() -> list[dict]:
    """Return the list of feature comparisons (upgraded vs. stable).

    Each element has keys: feature, upgraded_mean, upgraded_med,
    stable_mean, stable_med, downgraded_mean, p_value, significant,
    direction.
    """
    a1 = _paper().get("a1_upgraded_vs_stable", {})
    return a1.get("comparisons", [])


def get_a1_logit(with_field_fe: bool = True) -> dict:
    """Return logistic regression results from A1.

    Parameters
    ----------
    with_field_fe:
        If True (default) return the field-FE model; otherwise the
        no-FE model.

    Typical keys: n, n_upgraded, pseudo_r2, method, coefficients.
    Each coefficient has: feature, coef, odds_ratio (and p for no-FE).
    """
    a1 = _paper().get("a1_upgraded_vs_stable", {})
    key = "logit_with_field_fe" if with_field_fe else "logit_without_field_fe"
    return a1.get(key, {})


# ---------------------------------------------------------------------------
# A2 — Trajectory Regression
# ---------------------------------------------------------------------------

_A2_VALID_MODELS = {"base", "field_fe", "field_tier_fe", "publisher_fe", "full"}


def get_a2_all_models() -> dict:
    """Return the full models dict from a2_trajectory_regression.

    Keys are: base, field_fe, field_tier_fe, publisher_fe, full.
    Each value has: r2, adj_r2, n, coefficients (list of dicts with
    feature, coef, se, p).
    """
    a2 = _paper().get("a2_trajectory_regression", {})
    return a2.get("models", {})


def get_a2_model(model_name: str) -> dict:
    """Return one regression model from A2.

    Parameters
    ----------
    model_name:
        One of 'base', 'field_fe', 'field_tier_fe', 'publisher_fe', 'full'.

    Returns an empty dict if the model is not found.
    """
    return get_a2_all_models().get(model_name, {})


def get_a2_coefficients(model_name: str) -> list[dict]:
    """Return the coefficient list for a named A2 model.

    Each dict has keys: feature, coef, se, p.
    Returns an empty list if the model or coefficients are missing.
    """
    model = get_a2_model(model_name)
    return model.get("coefficients", [])


def get_shapley() -> list[dict]:
    """Return Shapley decomposition sorted by delta_r2 (descending).

    Each element has keys: feature, delta_r2.
    Already sorted descending in the source file; this preserves that
    order and re-sorts defensively.
    """
    a2 = _paper().get("a2_trajectory_regression", {})
    shapley = a2.get("shapley", [])
    return sorted(shapley, key=lambda x: x.get("delta_r2", 0.0), reverse=True)


def get_a2_within_tier() -> list[dict]:
    """Return the within-tier regression results list from A2.

    Each element has keys: tier, n, r2, coefficients.
    """
    a2 = _paper().get("a2_trajectory_regression", {})
    return a2.get("within_tier", [])


# ---------------------------------------------------------------------------
# A5 — Robustness
# ---------------------------------------------------------------------------

def get_robustness() -> dict:
    """Return the full a5_robustness dict.

    Top-level keys: quantile, winsorized, subsample, bootstrap, permutation.
    """
    return _paper().get("a5_robustness", {})


# ---------------------------------------------------------------------------
# A7 — Multi-board Decomposition
# ---------------------------------------------------------------------------

def get_a7_decomposition() -> dict:
    """Return the full a7_multiboard_decomposition dict."""
    return _paper().get("a7_multiboard_decomposition", {})


# ---------------------------------------------------------------------------
# A9 — Propensity Matching
# ---------------------------------------------------------------------------

def get_a9_propensity() -> dict:
    """Return the full a9_propensity_matching dict.

    Keys: n_treated, n_control, n_matched, propensity_pseudo_r2,
          balance (list), att (list).
    """
    return _paper().get("a9_propensity_matching", {})


# ---------------------------------------------------------------------------
# U6 — Typology (2×2 size × connectivity)
# ---------------------------------------------------------------------------

def get_u6_typology() -> dict:
    """Return the full u6 dict.

    Keys: n, median_board_size, median_multi_board, cells,
          kruskal_wallis, pairwise_sc_vs_li, interaction_ols.
    """
    return _underdog().get("u6", {})


def get_u6_cells() -> dict:
    """Return just the 2×2 cell descriptives from U6.

    Keys: small_connected, small_insular, large_connected, large_insular.
    Each has: n, mean_slope, median_slope, std_slope.
    """
    return get_u6_typology().get("cells", {})


# ---------------------------------------------------------------------------
# Convenience accessors for other underdog analyses
# ---------------------------------------------------------------------------

def get_u1() -> dict:
    """Return u1 — elite vs. non-elite merit tests."""
    return _underdog().get("u1", {})


def get_u7() -> dict:
    """Return u7 — mobility profiles and journal-level OLS."""
    return _underdog().get("u7", {})


# ---------------------------------------------------------------------------
# APA formatting helpers
# ---------------------------------------------------------------------------

def format_p(p: float) -> str:
    """Format a p-value in APA style.

    Examples
    --------
    >>> format_p(0.0003)
    'p < .001'
    >>> format_p(0.014)
    'p = .014'
    >>> format_p(0.0)
    'p < .001'
    """
    if p is None:
        return "p = n/a"
    if p < 0.001:
        return "p < .001"
    # Round to 3 decimal places, strip leading zero
    rounded = f"{p:.3f}"
    # Remove leading zero: "0.014" → ".014"
    if rounded.startswith("0."):
        rounded = rounded[1:]
    elif rounded.startswith("-0."):
        rounded = "-" + rounded[2:]
    return f"p = {rounded}"


def format_beta(coef: float, se: Optional[float] = None) -> str:
    """Format a standardised coefficient in APA style.

    Examples
    --------
    >>> format_beta(0.116)
    'β = 0.116'
    >>> format_beta(-0.042, se=0.020)
    'β = −0.042 (SE = 0.020)'
    """
    if coef is None:
        return "β = n/a"
    sign = "\u2212" if coef < 0 else ""  # Unicode minus for negatives
    coef_str = f"{abs(coef):.3f}".rstrip("0").rstrip(".")
    # Keep at least 3 decimal places for small values
    if "." not in coef_str:
        coef_str += ".000"
    elif len(coef_str.split(".")[1]) < 3:
        coef_str = f"{abs(coef):.3f}"
    result = f"\u03b2 = {sign}{coef_str}"
    if se is not None:
        se_str = f"{se:.3f}"
        result += f" (SE = {se_str})"
    return result


def format_ci(lo: float, hi: float, level: int = 95) -> str:
    """Format a confidence interval in APA style.

    Examples
    --------
    >>> format_ci(0.05, 0.18)
    '95% CI [0.05, 0.18]'
    """
    if lo is None or hi is None:
        return f"{level}% CI [n/a, n/a]"
    return f"{level}% CI [{lo:.2f}, {hi:.2f}]"


def format_r2(r2: float) -> str:
    """Format an R-squared value in APA style.

    Examples
    --------
    >>> format_r2(0.346)
    'R\u00b2 = .346'
    """
    if r2 is None:
        return "R\u00b2 = n/a"
    # APA: no leading zero for proportions
    formatted = f"{r2:.3f}"
    if formatted.startswith("0."):
        formatted = formatted[1:]
    return f"R\u00b2 = {formatted}"


def format_n(n: int) -> str:
    """Format a sample size in APA style.

    Examples
    --------
    >>> format_n(548)
    'N = 548'
    """
    if n is None:
        return "N = n/a"
    return f"N = {n:,}"


def stars(p: float) -> str:
    """Return significance stars for a p-value.

    Thresholds: *** p < .001, ** p < .01, * p < .05, '' otherwise.

    Examples
    --------
    >>> stars(0.0003)
    '***'
    >>> stars(0.04)
    '*'
    >>> stars(0.12)
    ''
    """
    if p is None:
        return ""
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return ""


def format_apa_stat(
    stat_type: str,
    value: float,
    df1: Optional[int] = None,
    df2: Optional[int] = None,
    p: Optional[float] = None,
) -> str:
    """Format a test statistic in APA style.

    Parameters
    ----------
    stat_type:
        One of 'F', 't', 'chi2', 'r', 'U', 'H' (case-insensitive).
    value:
        The observed statistic value.
    df1:
        First degree of freedom (numerator df for F; df for chi2 and t).
    df2:
        Second degree of freedom (denominator df for F; df for t).
    p:
        Associated p-value.

    Examples
    --------
    >>> format_apa_stat('F', 3.656, 7, 270, 0.001)
    'F(7, 270) = 3.66, p < .001'
    >>> format_apa_stat('t', 2.45, None, 254, 0.014)
    't(254) = 2.45, p = .014'
    >>> format_apa_stat('chi2', 12.086, 3, None, 0.007)
    '\u03c7\u00b2(3) = 12.09, p = .007'
    >>> format_apa_stat('r', 0.183, p=0.006)
    'r = .183, p = .006'
    >>> format_apa_stat('U', 5596136, p=0.0)
    'U = 5,596,136, p < .001'
    """
    stat_type = stat_type.strip()
    p_str = f", {format_p(p)}" if p is not None else ""

    lower = stat_type.lower()

    if lower == "f":
        df_str = ""
        if df1 is not None and df2 is not None:
            df_str = f"({df1}, {df2})"
        elif df1 is not None:
            df_str = f"({df1})"
        return f"F{df_str} = {value:.2f}{p_str}"

    if lower == "t":
        df_str = f"({int(df2)})" if df2 is not None else (f"({int(df1)})" if df1 is not None else "")
        return f"t{df_str} = {value:.2f}{p_str}"

    if lower in ("chi2", "chi\u00b2", "chisq"):
        df_str = f"({int(df1)})" if df1 is not None else ""
        return f"\u03c7\u00b2{df_str} = {value:.2f}{p_str}"

    if lower == "r":
        # Pearson r: no leading zero in APA
        sign = "\u2212" if value < 0 else ""
        r_str = f"{abs(value):.3f}"
        if r_str.startswith("0."):
            r_str = r_str[1:]
        return f"r = {sign}{r_str}{p_str}"

    if lower == "u":
        # Mann-Whitney U: report as integer with comma separator
        return f"U = {int(value):,}{p_str}"

    if lower == "h":
        # Kruskal-Wallis H
        df_str = f"({int(df1)})" if df1 is not None else ""
        return f"H{df_str} = {value:.2f}{p_str}"

    # Fallback: unknown stat type — render generically
    return f"{stat_type} = {value:.3f}{p_str}"


# ---------------------------------------------------------------------------
# Module self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    # Use UTF-8 for the self-test output regardless of terminal encoding
    out = open(sys.stdout.fileno(), mode="w", encoding="utf-8", closefd=False, buffering=1)

    paper, underdog = load_results()
    out.write(f"Paper results loaded: {bool(paper)} ({len(paper)} top-level keys)\n")
    out.write(f"Underdog results loaded: {bool(underdog)} ({len(underdog)} top-level keys)\n\n")

    sample = get_sample()
    out.write(f"Sample: {format_n(sample.get('n_journals'))} journals\n\n")

    comps = get_a1_comparisons()
    out.write(f"A1 comparisons: {len(comps)} features\n")
    if comps:
        ex = comps[0]
        out.write(f"  e.g. {ex['feature']}: upgraded={ex.get('upgraded_mean')}, "
                  f"stable={ex.get('stable_mean')}, {format_p(ex.get('p_value'))}\n")
    out.write("\n")

    shapley = get_shapley()
    if shapley:
        top = shapley[0]
        out.write(f"Top Shapley feature: {top['feature']} (delta R\u00b2 = {top['delta_r2']:.4f})\n")
    out.write("\n")

    model = get_a2_model("field_tier_fe")
    out.write(f"A2 field_tier_fe: {format_r2(model.get('r2'))}, {format_n(model.get('n'))}\n")
    coefs = get_a2_coefficients("field_tier_fe")
    mb = next((c for c in coefs if c["feature"] == "multi_board"), None)
    if mb:
        out.write(f"  multi_board: {format_beta(mb['coef'], mb.get('se'))}, "
                  f"{format_p(mb['p'])}{stars(mb['p'])}\n")
    out.write("\n")

    u6 = get_u6_cells()
    for cell, data in u6.items():
        out.write(f"  U6 {cell}: n={data.get('n')}, mean_slope={data.get('mean_slope')}\n")
    out.write("\n")

    # APA stat formatting examples
    out.write("APA formatting examples:\n")
    out.write(f"  {format_apa_stat('F', 3.656, 7, 270, 0.001)}\n")
    out.write(f"  {format_apa_stat('t', 2.45, None, 254, 0.014)}\n")
    out.write(f"  {format_apa_stat('chi2', 12.086, 3, None, 0.007)}\n")
    out.write(f"  {format_apa_stat('r', 0.183, p=0.006)}\n")
    out.write(f"  {format_apa_stat('U', 5596136, p=0.0)}\n")
    out.write(f"  {format_apa_stat('H', 12.086, 3, p=0.0071)}\n")
    out.write(f"  {format_ci(0.0235, 0.2091)}\n")
    out.write(f"  {format_r2(0.3458)}\n")
    out.write(f"  {format_beta(0.1162, 0.0473)}, {format_p(0.014)}{stars(0.014)}\n")
