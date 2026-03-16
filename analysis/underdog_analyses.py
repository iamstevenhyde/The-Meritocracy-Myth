#!/usr/bin/env python3
"""Underdog narrative analyses: 8 exploratory probes into editorial board dynamics.

Standalone analyses that complement the main paper findings.
Outputs underdog_results.json with keys u1-u8.
Also exports u3_compact.json and u6_compact.json for dashboard integration.
"""

import json, sys, warnings
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from pathlib import Path
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from scipy.stats import mannwhitneyu, kruskal

from paper_analyses import (
    load_all, build_lookups, build_journal_features,
    safe_phd_year, career_start, is_valid_person_name,
    _build_phd_tier_lookup, _classify_phd_institution,
    ABDC_MAP, RANK, ELITE_TIERS, PHD_TIER_NUM,
)

warnings.filterwarnings('ignore')
BASE = Path(__file__).parent
BOARD_PANEL_PATH = BASE / 'board_member_institutional_panel.csv'

ANGLO_5 = {'US', 'GB', 'CA', 'AU', 'NZ'}
NON_ELITE_TIERS = {'R2', 'regional', 'teaching'}


# ═══════════════════════════════════════════════════════════════════
# SHARED HELPERS
# ═══════════════════════════════════════════════════════════════════

def cohens_d(a, b):
    """Cohen's d effect size for two groups."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    n1, n2 = len(a), len(b)
    if n1 < 2 or n2 < 2:
        return None
    pooled_std = np.sqrt(((n1 - 1) * a.std(ddof=1)**2 + (n2 - 1) * b.std(ddof=1)**2) / (n1 + n2 - 2))
    if pooled_std == 0:
        return 0.0
    return float((a.mean() - b.mean()) / pooled_std)


def extract_ols_coeffs(model, features):
    """Extract consistent output dict from an OLS model."""
    out = {
        'n': int(model.nobs), 'r2': round(float(model.rsquared), 4),
        'r2_adj': round(float(model.rsquared_adj), 4),
        'f_stat': round(float(model.fvalue), 3) if hasattr(model, 'fvalue') and model.fvalue else None,
        'f_pval': round(float(model.f_pvalue), 4) if hasattr(model, 'f_pvalue') and model.f_pvalue else None,
    }
    coeffs = {}
    for f in features:
        if f in model.params.index:
            coeffs[f] = {
                'beta': round(float(model.params[f]), 4),
                'se': round(float(model.bse[f]), 4),
                'p': round(float(model.pvalues[f]), 4),
            }
    out['coeffs'] = coeffs
    return out


def _safe_float(v):
    """Convert to float or return None."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _mw_test(a, b, label=''):
    """Mann-Whitney U with effect size. Returns summary dict."""
    a = [x for x in a if x is not None and not np.isnan(x)]
    b = [x for x in b if x is not None and not np.isnan(x)]
    if len(a) < 5 or len(b) < 5:
        return {'label': label, 'n_a': len(a), 'n_b': len(b), 'skip': True}
    u_stat, p_val = mannwhitneyu(a, b, alternative='two-sided')
    return {
        'label': label,
        'n_a': len(a), 'n_b': len(b),
        'mean_a': round(float(np.mean(a)), 3),
        'mean_b': round(float(np.mean(b)), 3),
        'median_a': round(float(np.median(a)), 3),
        'median_b': round(float(np.median(b)), 3),
        'U': round(float(u_stat), 1),
        'p': round(float(p_val), 4),
        'd': round(cohens_d(a, b), 3) if cohens_d(a, b) is not None else None,
    }


# ═══════════════════════════════════════════════════════════════════
# U1: COMPENSATION HYPOTHESIS — NON-ELITE ON A*/A BOARDS
# ═══════════════════════════════════════════════════════════════════

def u1_compensation(eb, abdc):
    """Do scholars from non-elite institutions on A*/A boards compensate with higher productivity?"""
    print("\n" + "=" * 65)
    print("U1: COMPENSATION HYPOTHESIS — Non-Elite Scholars on A*/A Boards")
    print("=" * 65)

    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    elite_members = []
    non_elite_members = []
    journal_pairs = []  # for paired comparison

    for j in eb.get('journals', []):
        board = j.get('board') or []
        jt, issn = j.get('title', ''), j.get('issn', '')
        rating = ri.get(issn, rt.get(jt.lower().strip(), ''))
        if rating not in ('A*', 'A'):
            continue

        j_elite_h, j_non_elite_h = [], []
        for m in board:
            name = m.get('name', '').strip()
            if not is_valid_person_name(name):
                continue
            tier = m.get('institution_tier', 'other')
            h = m.get('best_h_index')
            hist = m.get('orcid_employment_history') or []

            # Count career moves
            orgs = set()
            countries = set()
            for emp in hist:
                org = emp.get('org', '').strip().lower()
                if org:
                    orgs.add(org)
                c = emp.get('country', '')
                if c:
                    countries.add(c)
            n_moves = max(len(orgs) - 1, 0) if orgs else None
            intl = 1 if len(countries) >= 2 else 0

            rec = {
                'h_index': h,
                'n_moves': n_moves,
                'international': intl,
                'tier': tier,
                'journal': jt,
                'rating': rating,
            }

            if tier in ELITE_TIERS:
                elite_members.append(rec)
                if h and h > 0:
                    j_elite_h.append(h)
            elif tier in NON_ELITE_TIERS:
                non_elite_members.append(rec)
                if h and h > 0:
                    j_non_elite_h.append(h)

        # Paired comparison: journals with 3+ of each type with h-index
        if len(j_elite_h) >= 3 and len(j_non_elite_h) >= 3:
            journal_pairs.append({
                'journal': jt,
                'rating': rating,
                'elite_mean_h': float(np.mean(j_elite_h)),
                'non_elite_mean_h': float(np.mean(j_non_elite_h)),
                'gap': float(np.mean(j_non_elite_h) - np.mean(j_elite_h)),
            })

    print(f"  Elite members on A*/A boards: {len(elite_members)}")
    print(f"  Non-elite members on A*/A boards: {len(non_elite_members)}")

    # Member-level tests
    elite_h = [m['h_index'] for m in elite_members if m['h_index'] and m['h_index'] > 0]
    non_elite_h = [m['h_index'] for m in non_elite_members if m['h_index'] and m['h_index'] > 0]
    h_test = _mw_test(non_elite_h, elite_h, 'h_index: non_elite vs elite')
    print(f"  H-index test: non-elite mean={h_test.get('mean_a','?')}, elite mean={h_test.get('mean_b','?')}, p={h_test.get('p','?')}, d={h_test.get('d','?')}")

    moves_test = _mw_test(
        [m['n_moves'] for m in non_elite_members if m['n_moves'] is not None],
        [m['n_moves'] for m in elite_members if m['n_moves'] is not None],
        'career_moves: non_elite vs elite'
    )

    intl_test = _mw_test(
        [m['international'] for m in non_elite_members],
        [m['international'] for m in elite_members],
        'international_exp: non_elite vs elite'
    )

    # Paired t-test across journals
    paired = None
    if len(journal_pairs) >= 5:
        gaps = [p['gap'] for p in journal_pairs]
        t_stat, p_val = stats.ttest_1samp(gaps, 0)
        paired = {
            'n_journals': len(journal_pairs),
            'mean_gap': round(float(np.mean(gaps)), 2),
            'median_gap': round(float(np.median(gaps)), 2),
            't_stat': round(float(t_stat), 3),
            'p': round(float(p_val), 4),
        }
        print(f"  Paired test ({len(journal_pairs)} journals): mean gap={paired['mean_gap']}, t={paired['t_stat']}, p={paired['p']}")

    # OLS with journal FE (demeaning)
    ols_result = None
    ols_rows = []
    for m_list, is_ne in [(elite_members, 0), (non_elite_members, 1)]:
        for m in m_list:
            if m['h_index'] and m['h_index'] > 0:
                ols_rows.append({'h_index': m['h_index'], 'is_non_elite': is_ne, 'journal': m['journal']})
    if len(ols_rows) >= 30:
        odf = pd.DataFrame(ols_rows)
        # Demean by journal
        journal_means = odf.groupby('journal')['h_index'].transform('mean')
        odf['h_index_dm'] = odf['h_index'] - journal_means
        ne_means = odf.groupby('journal')['is_non_elite'].transform('mean')
        odf['is_non_elite_dm'] = odf['is_non_elite'] - ne_means
        X = sm.add_constant(odf[['is_non_elite_dm']])
        model = sm.OLS(odf['h_index_dm'], X).fit()
        ols_result = extract_ols_coeffs(model, ['is_non_elite_dm', 'const'])
        print(f"  OLS (journal FE): non-elite coeff={ols_result['coeffs'].get('is_non_elite_dm',{}).get('beta','?')}, p={ols_result['coeffs'].get('is_non_elite_dm',{}).get('p','?')}")

    return {
        'n_elite': len(elite_members),
        'n_non_elite': len(non_elite_members),
        'h_index_test': h_test,
        'career_moves_test': moves_test,
        'international_test': intl_test,
        'paired_journal_test': paired,
        'ols_journal_fe': ols_result,
        'top_compensating_journals': sorted(journal_pairs, key=lambda x: x['gap'], reverse=True)[:10] if journal_pairs else [],
    }


# ═══════════════════════════════════════════════════════════════════
# U2: INSTITUTIONAL PUNCHING ABOVE WEIGHT
# ═══════════════════════════════════════════════════════════════════

def u2_institutional_punch(eb, abdc):
    """Which institutions have disproportionate editorial influence vs hiring volume?"""
    print("\n" + "=" * 65)
    print("U2: INSTITUTIONAL PUNCHING ABOVE WEIGHT")
    print("=" * 65)

    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    CARNEGIE = {'R1': 'R1_elite', 'intl_elite': 'R1_elite', 'R2': 'R2',
                'regional': 'regional', 'teaching': 'teaching', 'other': 'other'}
    R1_OVERRIDES = {
        'new york university': 'R1_elite', 'northwestern university': 'R1_elite',
        'massachusetts institute of technology': 'R1_elite',
        'uc berkeley': 'R1_elite', 'university of california, berkeley': 'R1_elite',
        'ut dallas': 'R1_elite', 'university of texas at dallas': 'R1_elite',
        'california institute of technology': 'R1_elite',
        'columbia university': 'R1_elite', 'stanford university': 'R1_elite',
        'harvard university': 'R1_elite', 'yale university': 'R1_elite',
        'princeton university': 'R1_elite',
    }

    # Build board seats per institution (all journals, not just US)
    rows = []
    inst_h_indices = defaultdict(list)
    for j in eb.get('journals', []):
        board = j.get('board') or []
        jt, issn = j.get('title', ''), j.get('issn', '')
        rating = ri.get(issn, rt.get(jt.lower().strip(), ''))
        weight = ABDC_MAP.get(rating, 0.5)
        for m in board:
            inst = (m.get('institution_canonical') or m.get('institution') or '').strip()
            if not inst or len(inst) < 3:
                continue
            tier = m.get('institution_tier', 'other')
            h = m.get('best_h_index')
            rows.append({
                'institution': inst,
                'institution_norm': inst.lower().strip(),
                'tier': tier,
                'seat_weight': weight,
            })
            if h and h > 0:
                inst_h_indices[inst.lower().strip()].append(h)

    boards = pd.DataFrame(rows)

    # Load hiring data
    try:
        with open(BASE / 'merged_job_market_cleaned.json', encoding='utf-8') as f:
            jm = json.load(f)
    except FileNotFoundError:
        print("  WARNING: merged_job_market_cleaned.json not found, skipping U2")
        return {'error': 'missing merged_job_market_cleaned.json'}

    jm_rows = []
    for r in jm.get('merged_data', []):
        inst = r.get('institution_norm', '').strip()
        if len(inst) < 3:
            continue
        jm_rows.append({
            'institution_norm': inst.lower().strip(),
            'gd_jobs': r.get('gd_jobs', 0) or 0,
            'lc_total_postings': r.get('lc_total_postings', 0) or 0,
        })
    jobs = pd.DataFrame(jm_rows).groupby('institution_norm').agg(
        total_postings=('lc_total_postings', 'sum'), gd_jobs=('gd_jobs', 'sum'),
    ).reset_index()
    jobs['hiring_volume'] = jobs['total_postings'] + jobs['gd_jobs']

    # Aggregate boards by institution
    inst_boards = boards.groupby('institution_norm').agg(
        raw_seats=('seat_weight', 'count'),
        weighted_seats=('seat_weight', 'sum'),
        modal_tier=('tier', lambda x: x.mode().iloc[0] if len(x) > 0 else 'other'),
    ).reset_index()
    display = boards.drop_duplicates('institution_norm')[['institution_norm', 'institution']]
    inst_boards = inst_boards.merge(display, on='institution_norm', how='left')
    inst_boards['carnegie'] = inst_boards['modal_tier'].map(CARNEGIE).fillna('other')

    for norm, tier in R1_OVERRIDES.items():
        mask = inst_boards['institution_norm'] == norm
        if mask.any():
            inst_boards.loc[mask, 'carnegie'] = tier

    # Merge
    merged = inst_boards.merge(jobs, on='institution_norm', how='inner')
    merged = merged[merged['hiring_volume'] > 0].copy()
    print(f"  Matched institutions: {len(merged)}")

    # OLS for residuals
    reg = pd.get_dummies(merged[['weighted_seats', 'hiring_volume', 'carnegie']].dropna(),
                         columns=['carnegie'], drop_first=True, dtype=float)
    X = sm.add_constant(reg.drop(columns='weighted_seats'))
    ols = sm.OLS(reg['weighted_seats'], X).fit()
    merged.loc[reg.index, 'residual'] = ols.resid

    # Add mean h-index
    merged['mean_h'] = merged['institution_norm'].map(
        lambda x: float(np.mean(inst_h_indices[x])) if inst_h_indices.get(x) else None
    )

    # Rank by residual
    above = merged.nlargest(25, 'residual')
    below = merged.nsmallest(25, 'residual')

    # Find Boise State
    boise_mask = merged['institution_norm'].str.contains('boise', na=False)
    boise_row = None
    if boise_mask.any():
        b = merged[boise_mask].iloc[0]
        boise_row = {
            'institution': b['institution'],
            'weighted_seats': round(float(b['weighted_seats']), 1),
            'hiring_volume': round(float(b['hiring_volume'])),
            'residual': round(float(b.get('residual', 0)), 2),
            'rank': int((merged['residual'] > b['residual']).sum()) + 1,
            'percentile': round(float((merged['residual'] <= b['residual']).mean() * 100), 1),
        }
        print(f"  Boise State: residual={boise_row['residual']}, rank={boise_row['rank']}/{len(merged)}, pctl={boise_row['percentile']}%")

    # Extension: correlate residual with mean h-index
    has_both = merged.dropna(subset=['residual', 'mean_h'])
    h_corr = None
    if len(has_both) >= 20:
        r, p = stats.pearsonr(has_both['residual'], has_both['mean_h'])
        h_corr = {'r': round(float(r), 3), 'p': round(float(p), 4), 'n': len(has_both)}
        print(f"  Residual-h correlation: r={h_corr['r']}, p={h_corr['p']}, n={h_corr['n']}")

    def inst_row(r):
        return {
            'n': r['institution'][:50], 'c': r['carnegie'],
            's': round(float(r['weighted_seats']), 1),
            'h': round(float(r['hiring_volume'])),
            'r': round(float(r.get('residual', 0)), 2),
            'mh': round(float(r['mean_h']), 1) if pd.notna(r.get('mean_h')) else None,
        }

    print(f"  OLS R²={ols.rsquared:.3f}")
    print(f"  Top overperformer: {above.iloc[0]['institution']}")

    return {
        'n_matched': len(merged),
        'ols_r2': round(float(ols.rsquared), 3),
        'above': [inst_row(r) for _, r in above.iterrows()],
        'below': [inst_row(r) for _, r in below.iterrows()],
        'boise_state': boise_row,
        'residual_h_correlation': h_corr,
    }


# ═══════════════════════════════════════════════════════════════════
# U3: UNDERDOG JOURNAL THAT RISES (B/C WITH UPWARD MOMENTUM)
# ═══════════════════════════════════════════════════════════════════

def u3_rising_bc(eb, abdc, df):
    """What distinguishes rising B/C journals from flat/declining ones?"""
    print("\n" + "=" * 65)
    print("U3: UNDERDOG JOURNAL THAT RISES — B/C with Upward Momentum")
    print("=" * 65)

    bc = df[df['rating_2025'].isin(['B', 'C'])].dropna(subset=['slope']).copy()
    bc['rising'] = bc['slope'] > 0
    rising = bc[bc['rising']]
    flat = bc[~bc['rising']]
    print(f"  B/C journals with slope: {len(bc)} (rising: {len(rising)}, flat/declining: {len(flat)})")

    # Mann-Whitney on board features
    features_to_test = [
        'multi_board', 'elite_share', 'n_countries', 'mean_tenure',
        'pct_recent_appointees', 'mean_career_moves', 'pct_international',
        'mean_h', 'board_size',
    ]
    comparisons = {}
    for feat in features_to_test:
        r_vals = rising[feat].dropna().tolist()
        f_vals = flat[feat].dropna().tolist()
        comparisons[feat] = _mw_test(r_vals, f_vals, f'{feat}: rising vs flat')
        if not comparisons[feat].get('skip'):
            sig = '*' if comparisons[feat]['p'] < 0.05 else ''
            print(f"    {feat}: rising={comparisons[feat]['mean_a']:.3f}, flat={comparisons[feat]['mean_b']:.3f}, p={comparisons[feat]['p']}{sig}")

    # "Distance to A" metric
    a_journals = df[df['rating_2025'] == 'A']
    z_features = ['multi_board', 'elite_share', 'n_countries', 'mean_h', 'board_size',
                  'mean_career_moves', 'pct_international']
    available = [f for f in z_features if f in df.columns and df[f].notna().sum() > 20]

    distance_result = None
    if len(available) >= 3:
        # Z-score using full sample
        full_means = {f: df[f].mean() for f in available}
        full_stds = {f: df[f].std() for f in available}

        def z_score_row(row):
            vals = []
            for f in available:
                v = row.get(f)
                if pd.notna(v) and full_stds[f] > 0:
                    vals.append((v - full_means[f]) / full_stds[f])
            return vals

        # A centroid
        a_z = a_journals[available].apply(lambda r: pd.Series({f: (r[f] - full_means[f]) / full_stds[f] if pd.notna(r[f]) and full_stds[f] > 0 else np.nan for f in available}), axis=1)
        a_centroid = a_z.mean()

        def dist_to_a(row):
            diffs = []
            for f in available:
                v = row.get(f)
                if pd.notna(v) and full_stds[f] > 0:
                    z = (v - full_means[f]) / full_stds[f]
                    diffs.append((z - a_centroid[f]) ** 2)
            return np.sqrt(np.mean(diffs)) if diffs else np.nan

        bc['dist_to_a'] = bc.apply(dist_to_a, axis=1)
        rising_dist = bc[bc['rising']]['dist_to_a'].dropna()
        flat_dist = bc[~bc['rising']]['dist_to_a'].dropna()
        if len(rising_dist) >= 5 and len(flat_dist) >= 5:
            distance_result = _mw_test(rising_dist.tolist(), flat_dist.tolist(), 'distance_to_A: rising vs flat')
            print(f"  Distance to A: rising={distance_result['mean_a']:.3f}, flat={distance_result['mean_b']:.3f}, p={distance_result['p']}")

    # OLS on B+C: slope ~ board composition + field FE
    ols_result = None
    ols_features = ['multi_board', 'elite_share', 'n_countries', 'mean_h', 'board_size']
    bc_reg = bc.dropna(subset=['slope'] + ols_features).copy()
    if len(bc_reg) >= 30:
        # Add field FE
        if 'field' in bc_reg.columns:
            field_dums = pd.get_dummies(bc_reg['field'], prefix='field', drop_first=True, dtype=float)
            X = pd.concat([bc_reg[ols_features].astype(float), field_dums], axis=1)
        else:
            X = bc_reg[ols_features].astype(float)
        X = sm.add_constant(X)
        model = sm.OLS(bc_reg['slope'].astype(float), X).fit()
        ols_result = extract_ols_coeffs(model, ols_features)
        print(f"  OLS (B/C slope): R²={ols_result['r2']}, n={ols_result['n']}")

    return {
        'n_bc': len(bc), 'n_rising': len(rising), 'n_flat': len(flat),
        'comparisons': comparisons,
        'distance_to_a': distance_result,
        'ols_bc_slope': ols_result,
    }


# ═══════════════════════════════════════════════════════════════════
# U4: GEOGRAPHIC OUTSIDERS ON WESTERN-DOMINATED BOARDS
# ═══════════════════════════════════════════════════════════════════

def u4_geographic_outsiders(eb, abdc, df):
    """Do non-Anglo scholars on A*/A boards compensate with higher productivity?"""
    print("\n" + "=" * 65)
    print("U4: GEOGRAPHIC OUTSIDERS ON WESTERN-DOMINATED BOARDS")
    print("=" * 65)

    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    journal_outsider_data = []
    anglo_h, outsider_h = [], []
    member_by_decade = defaultdict(lambda: {'anglo': 0, 'outsider': 0})
    country_seats = Counter()

    for j in eb.get('journals', []):
        board = j.get('board') or []
        jt, issn = j.get('title', ''), j.get('issn', '')
        rating = ri.get(issn, rt.get(jt.lower().strip(), ''))
        if rating not in ('A*', 'A'):
            continue

        j_anglo_h, j_outsider_h = [], []
        n_with_country, n_outsider = 0, 0

        for m in board:
            name = m.get('name', '').strip()
            if not is_valid_person_name(name):
                continue
            country = m.get('orcid_current_country', '')
            h = m.get('best_h_index')

            if country:
                n_with_country += 1
                is_outsider = country not in ANGLO_5
                if is_outsider:
                    n_outsider += 1
                    country_seats[country] += 1
                    if h and h > 0:
                        outsider_h.append(h)
                        j_outsider_h.append(h)
                else:
                    if h and h > 0:
                        anglo_h.append(h)
                        j_anglo_h.append(h)

                # Decade binning
                cs = career_start(m)
                if cs:
                    decade = (cs // 10) * 10
                    if is_outsider:
                        member_by_decade[decade]['outsider'] += 1
                    else:
                        member_by_decade[decade]['anglo'] += 1

        if n_with_country >= 5:
            outsider_share = n_outsider / n_with_country
            journal_outsider_data.append({
                'journal': jt, 'rating': rating,
                'outsider_share': outsider_share,
                'n_with_country': n_with_country,
                'anglo_mean_h': float(np.mean(j_anglo_h)) if j_anglo_h else None,
                'outsider_mean_h': float(np.mean(j_outsider_h)) if j_outsider_h else None,
            })

    print(f"  A*/A members with country: anglo h-index n={len(anglo_h)}, outsider h-index n={len(outsider_h)}")

    # H-index comparison
    h_test = _mw_test(outsider_h, anglo_h, 'h_index: outsider vs anglo')
    print(f"  H-index: outsider mean={h_test.get('mean_a','?')}, anglo mean={h_test.get('mean_b','?')}, p={h_test.get('p','?')}")

    # Journal-level OLS: slope ~ outsider_share + rating + field FE
    ols_result = None
    if journal_outsider_data and len(df) > 0:
        jod = pd.DataFrame(journal_outsider_data)
        # Merge with df to get slope and field
        jod_m = jod.merge(df[['journal', 'slope', 'field', 'rating_2025']].rename(columns={'rating_2025': 'r25'}),
                          on='journal', how='inner')
        jod_m = jod_m.dropna(subset=['slope', 'outsider_share'])
        if len(jod_m) >= 20:
            feat = ['outsider_share']
            X_df = jod_m[feat].astype(float).copy()
            # Rating dummy
            X_df['is_astar'] = (jod_m['rating'] == 'A*').astype(float)
            # Field FE
            if 'field' in jod_m.columns:
                field_dums = pd.get_dummies(jod_m['field'], prefix='field', drop_first=True, dtype=float)
                X_df = pd.concat([X_df.reset_index(drop=True), field_dums.reset_index(drop=True)], axis=1)
            X_df = sm.add_constant(X_df)
            model = sm.OLS(jod_m['slope'].astype(float).values, X_df.astype(float)).fit()
            ols_result = extract_ols_coeffs(model, ['outsider_share', 'is_astar'])
            print(f"  OLS (slope ~ outsider_share): beta={ols_result['coeffs'].get('outsider_share',{}).get('beta','?')}, p={ols_result['coeffs'].get('outsider_share',{}).get('p','?')}")

    # Trend by decade
    decade_trend = []
    for decade in sorted(member_by_decade.keys()):
        d = member_by_decade[decade]
        total = d['anglo'] + d['outsider']
        if total >= 10:
            decade_trend.append({
                'decade': decade,
                'n': total,
                'outsider_share': round(d['outsider'] / total, 3),
            })
    if decade_trend:
        print(f"  Decade trend: {[(d['decade'], d['outsider_share']) for d in decade_trend]}")

    # Top 20 non-Anglo countries
    top_countries = [{'country': c, 'seats': n} for c, n in country_seats.most_common(20)]
    print(f"  Top non-Anglo country: {top_countries[0] if top_countries else 'N/A'}")

    # Coverage
    total_on_aa = sum(1 for j in eb.get('journals', [])
                      for m in (j.get('board') or [])
                      if ri.get(j.get('issn',''), rt.get(j.get('title','').lower().strip(),'')) in ('A*','A')
                      and is_valid_person_name(m.get('name','')))
    with_country = len(anglo_h) + len(outsider_h)  # approximate

    return {
        'n_anglo_h': len(anglo_h), 'n_outsider_h': len(outsider_h),
        'h_index_test': h_test,
        'ols_slope_outsider': ols_result,
        'decade_trend': decade_trend,
        'top_20_non_anglo_countries': top_countries,
        'n_journals_with_outsider_data': len(journal_outsider_data),
        'coverage_note': f'{with_country} with h-index + country out of ~{total_on_aa} valid members on A*/A boards',
    }


# ═══════════════════════════════════════════════════════════════════
# U5: LATE BLOOMERS (RECENT PhDs ON ELITE BOARDS)
# ═══════════════════════════════════════════════════════════════════

def u5_late_bloomers(eb, abdc, df):
    """Are post-2010 PhDs on A*/A boards more productive per career-year?"""
    print("\n" + "=" * 65)
    print("U5: LATE BLOOMERS — Recent PhDs on Elite Boards")
    print("=" * 65)

    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    members = []
    for j in eb.get('journals', []):
        board = j.get('board') or []
        jt, issn = j.get('title', ''), j.get('issn', '')
        rating = ri.get(issn, rt.get(jt.lower().strip(), ''))
        if rating not in ('A*', 'A'):
            continue

        for m in board:
            name = m.get('name', '').strip()
            if not is_valid_person_name(name):
                continue
            phd_yr = safe_phd_year(m)
            if not phd_yr:
                continue
            h = m.get('best_h_index')
            tier = m.get('institution_tier', 'other')
            role = m.get('role', '')
            career_yrs = 2026 - phd_yr if phd_yr < 2026 else None

            if phd_yr >= 2010:
                gen = 'late_bloomer'
            elif phd_yr < 2000:
                gen = 'traditional'
            else:
                gen = 'mid'

            members.append({
                'name': name.lower(), 'journal': jt, 'rating': rating,
                'phd_year': phd_yr, 'generation': gen,
                'h_index': h, 'career_years': career_yrs,
                'h_per_year': h / career_yrs if h and career_yrs and career_yrs > 0 else None,
                'elite': tier in ELITE_TIERS,
                'role': role,
            })

    # Deduplicate by name (keep highest-rated appearance)
    seen = {}
    for m in members:
        key = m['name']
        if key not in seen or RANK.get(m['rating'], 0) > RANK.get(seen[key]['rating'], 0):
            seen[key] = m
    members = list(seen.values())

    gen_counts = Counter(m['generation'] for m in members)
    print(f"  A*/A members with PhD year: {len(members)}")
    print(f"  Generations: {dict(gen_counts)}")

    # Profile comparison
    profiles = {}
    for gen in ['late_bloomer', 'mid', 'traditional']:
        grp = [m for m in members if m['generation'] == gen]
        h_vals = [m['h_index'] for m in grp if m['h_index'] and m['h_index'] > 0]
        hpy = [m['h_per_year'] for m in grp if m['h_per_year'] is not None and m['h_per_year'] > 0]
        profiles[gen] = {
            'n': len(grp),
            'elite_share': round(sum(1 for m in grp if m['elite']) / max(len(grp), 1), 3),
            'mean_h': round(float(np.mean(h_vals)), 1) if h_vals else None,
            'median_h': round(float(np.median(h_vals)), 1) if h_vals else None,
            'mean_h_per_year': round(float(np.mean(hpy)), 3) if hpy else None,
            'n_with_h': len(h_vals),
            'roles': dict(Counter(m['role'] for m in grp).most_common(5)),
        }
    print(f"  Late bloomer h/yr: {profiles['late_bloomer'].get('mean_h_per_year')}")
    print(f"  Traditional h/yr: {profiles['traditional'].get('mean_h_per_year')}")

    # H-per-year test: late bloomer vs traditional
    lb_hpy = [m['h_per_year'] for m in members if m['generation'] == 'late_bloomer' and m['h_per_year'] and m['h_per_year'] > 0]
    trad_hpy = [m['h_per_year'] for m in members if m['generation'] == 'traditional' and m['h_per_year'] and m['h_per_year'] > 0]
    hpy_test = _mw_test(lb_hpy, trad_hpy, 'h_per_year: late_bloomer vs traditional')

    # Journal-level: slope ~ pct_late_bloomer + controls
    ols_result = None
    if 'pct_post2010_phd' in df.columns:
        reg_df = df.dropna(subset=['slope', 'pct_post2010_phd']).copy()
        features = ['pct_post2010_phd']
        # Add tier FE
        if 'rating_2025' in reg_df.columns:
            tier_dums = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
            X = pd.concat([reg_df[features].astype(float).reset_index(drop=True),
                           tier_dums.reset_index(drop=True)], axis=1)
        else:
            X = reg_df[features].astype(float)
        # Field FE
        if 'field' in reg_df.columns:
            field_dums = pd.get_dummies(reg_df['field'], prefix='field', drop_first=True, dtype=float)
            X = pd.concat([X.reset_index(drop=True), field_dums.reset_index(drop=True)], axis=1)
        X = sm.add_constant(X)
        model = sm.OLS(reg_df['slope'].astype(float).values, X.astype(float)).fit()
        ols_result = extract_ols_coeffs(model, ['pct_post2010_phd'])
        print(f"  OLS (slope ~ pct_late_bloomer): beta={ols_result['coeffs'].get('pct_post2010_phd',{}).get('beta','?')}, p={ols_result['coeffs'].get('pct_post2010_phd',{}).get('p','?')}")

    # Generational diversity: slope ~ phd_std
    phd_std_result = None
    if 'phd_std' in df.columns:
        reg2 = df.dropna(subset=['slope', 'phd_std']).copy()
        if len(reg2) >= 30:
            feats2 = ['phd_std']
            X2 = reg2[feats2].astype(float).copy()
            if 'rating_2025' in reg2.columns:
                tier_d = pd.get_dummies(reg2['rating_2025'], prefix='tier', drop_first=True, dtype=float)
                X2 = pd.concat([X2.reset_index(drop=True), tier_d.reset_index(drop=True)], axis=1)
            if 'field' in reg2.columns:
                field_d = pd.get_dummies(reg2['field'], prefix='field', drop_first=True, dtype=float)
                X2 = pd.concat([X2.reset_index(drop=True), field_d.reset_index(drop=True)], axis=1)
            X2 = sm.add_constant(X2)
            m2 = sm.OLS(reg2['slope'].astype(float).values, X2.astype(float)).fit()
            phd_std_result = extract_ols_coeffs(m2, ['phd_std'])
            print(f"  OLS (slope ~ phd_std): beta={phd_std_result['coeffs'].get('phd_std',{}).get('beta','?')}, p={phd_std_result['coeffs'].get('phd_std',{}).get('p','?')}")

    return {
        'n_members': len(members),
        'generation_counts': dict(gen_counts),
        'profiles': profiles,
        'h_per_year_test': hpy_test,
        'ols_pct_late_bloomer': ols_result,
        'ols_phd_diversity': phd_std_result,
    }


# ═══════════════════════════════════════════════════════════════════
# U6: SMALL CONNECTED BOARDS VS LARGE BUREAUCRATIC ONES
# ═══════════════════════════════════════════════════════════════════

def u6_board_typology(df):
    """Do lean, well-connected boards outperform large, insular ones?"""
    print("\n" + "=" * 65)
    print("U6: SMALL CONNECTED BOARDS VS LARGE BUREAUCRATIC ONES")
    print("=" * 65)

    sub = df.dropna(subset=['slope', 'board_size', 'multi_board']).copy()
    med_size = sub['board_size'].median()
    med_multi = sub['multi_board'].median()
    print(f"  Median board_size: {med_size}, median multi_board: {med_multi:.3f}")

    sub['size_cat'] = np.where(sub['board_size'] <= med_size, 'small', 'large')
    sub['conn_cat'] = np.where(sub['multi_board'] >= med_multi, 'connected', 'insular')
    sub['typology'] = sub['size_cat'] + '_' + sub['conn_cat']

    # Descriptives by cell
    cells = {}
    for typ in ['small_connected', 'small_insular', 'large_connected', 'large_insular']:
        grp = sub[sub['typology'] == typ]
        cells[typ] = {
            'n': len(grp),
            'mean_slope': round(float(grp['slope'].mean()), 4) if len(grp) > 0 else None,
            'median_slope': round(float(grp['slope'].median()), 4) if len(grp) > 0 else None,
            'std_slope': round(float(grp['slope'].std()), 4) if len(grp) > 0 else None,
        }
        print(f"  {typ}: n={cells[typ]['n']}, mean slope={cells[typ]['mean_slope']}")

    # Kruskal-Wallis
    groups = [sub[sub['typology'] == t]['slope'].values for t in ['small_connected', 'small_insular', 'large_connected', 'large_insular']]
    groups = [g for g in groups if len(g) >= 5]
    kw_result = None
    if len(groups) >= 3:
        h_stat, kw_p = kruskal(*groups)
        kw_result = {'H': round(float(h_stat), 3), 'p': round(float(kw_p), 4)}
        print(f"  Kruskal-Wallis: H={kw_result['H']}, p={kw_result['p']}")

    # Pairwise: small-connected vs large-insular
    sc = sub[sub['typology'] == 'small_connected']['slope']
    li = sub[sub['typology'] == 'large_insular']['slope']
    pairwise = _mw_test(sc.tolist(), li.tolist(), 'small_connected vs large_insular')
    print(f"  Small-connected vs large-insular: p={pairwise.get('p','?')}, d={pairwise.get('d','?')}")

    # Interaction regression: slope ~ z_board_size * z_multi_board + controls + FE
    sub['z_board_size'] = (sub['board_size'] - sub['board_size'].mean()) / sub['board_size'].std()
    sub['z_multi_board'] = (sub['multi_board'] - sub['multi_board'].mean()) / sub['multi_board'].std()
    sub['interaction'] = sub['z_board_size'] * sub['z_multi_board']

    feat_list = ['z_board_size', 'z_multi_board', 'interaction']
    # Add controls
    controls = ['elite_share', 'mean_h', 'n_countries']
    for c in controls:
        if c in sub.columns and sub[c].notna().sum() > len(sub) * 0.5:
            feat_list.append(c)

    reg_df = sub.dropna(subset=['slope'] + feat_list)
    X = reg_df[feat_list].astype(float).copy()
    # Add tier + field FE
    if 'rating_2025' in reg_df.columns:
        tier_d = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
        X = pd.concat([X.reset_index(drop=True), tier_d.reset_index(drop=True)], axis=1)
    if 'field' in reg_df.columns:
        field_d = pd.get_dummies(reg_df['field'], prefix='field', drop_first=True, dtype=float)
        X = pd.concat([X.reset_index(drop=True), field_d.reset_index(drop=True)], axis=1)
    X = sm.add_constant(X)

    ols_result = None
    if len(reg_df) >= 30:
        model = sm.OLS(reg_df['slope'].astype(float).values, X.astype(float)).fit()
        ols_result = extract_ols_coeffs(model, feat_list)
        print(f"  Interaction OLS: R²={ols_result['r2']}, interaction beta={ols_result['coeffs'].get('interaction',{}).get('beta','?')}, p={ols_result['coeffs'].get('interaction',{}).get('p','?')}")

    return {
        'n': len(sub),
        'median_board_size': float(med_size),
        'median_multi_board': round(float(med_multi), 4),
        'cells': cells,
        'kruskal_wallis': kw_result,
        'pairwise_sc_vs_li': pairwise,
        'interaction_ols': ols_result,
    }


# ═══════════════════════════════════════════════════════════════════
# U7: CAREER STAYERS VS MOVERS
# ═══════════════════════════════════════════════════════════════════

def u7_stayers_vs_movers(eb, abdc, df):
    """Does institutional loyalty or mobility lead to more prestigious board placements?"""
    print("\n" + "=" * 65)
    print("U7: CAREER STAYERS VS MOVERS")
    print("=" * 65)

    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    person_records = {}  # name → best record
    for j in eb.get('journals', []):
        board = j.get('board') or []
        jt, issn = j.get('title', ''), j.get('issn', '')
        rating = ri.get(issn, rt.get(jt.lower().strip(), ''))
        weight = ABDC_MAP.get(rating, 0.5)

        for m in board:
            name = m.get('name', '').strip()
            if not is_valid_person_name(name):
                continue
            key = name.lower()

            hist = m.get('orcid_employment_history') or []
            orgs = set()
            for emp in hist:
                org = emp.get('org', '').strip().lower()
                if org:
                    orgs.add(org)
            n_orgs = len(orgs)
            if n_orgs == 0:
                continue  # no employment data

            h = m.get('best_h_index')
            role = m.get('role', '')
            cs = career_start(m)

            # Classify mobility
            if n_orgs == 1:
                mobility = 'stayer'
            elif n_orgs == 2:
                mobility = 'moderate'
            else:
                mobility = 'mover'

            # Role seniority score
            role_score = {'editor_in_chief': 4, 'senior_editor': 3, 'coeditor': 3,
                          'associate_editor': 2, 'board_member': 1, 'advisory': 1}.get(role, 0)

            if key not in person_records or weight > person_records[key].get('best_weight', 0):
                person_records[key] = {
                    'name': name, 'mobility': mobility, 'n_orgs': n_orgs,
                    'best_weight': weight, 'best_rating': rating,
                    'h_index': h, 'role_score': role_score,
                    'career_start': cs,
                    'career_length': 2026 - cs if cs else None,
                }
            else:
                # Accumulate max tier weight
                if weight > person_records[key]['best_weight']:
                    person_records[key]['best_weight'] = weight
                    person_records[key]['best_rating'] = rating

    members = list(person_records.values())
    mob_counts = Counter(m['mobility'] for m in members)
    print(f"  Total members with employment data: {len(members)}")
    print(f"  Stayers: {mob_counts['stayer']}, Moderate: {mob_counts['moderate']}, Movers: {mob_counts['mover']}")

    # Person-level comparisons
    profiles = {}
    for mob in ['stayer', 'moderate', 'mover']:
        grp = [m for m in members if m['mobility'] == mob]
        h_vals = [m['h_index'] for m in grp if m['h_index'] and m['h_index'] > 0]
        tw_vals = [m['best_weight'] for m in grp]
        rs_vals = [m['role_score'] for m in grp if m['role_score'] > 0]
        cl_vals = [m['career_length'] for m in grp if m['career_length'] and m['career_length'] > 0]
        profiles[mob] = {
            'n': len(grp),
            'mean_tier_weight': round(float(np.mean(tw_vals)), 3) if tw_vals else None,
            'mean_h': round(float(np.mean(h_vals)), 1) if h_vals else None,
            'n_with_h': len(h_vals),
            'mean_role_score': round(float(np.mean(rs_vals)), 2) if rs_vals else None,
            'mean_career_length': round(float(np.mean(cl_vals)), 1) if cl_vals else None,
        }
        print(f"  {mob}: tier_wt={profiles[mob]['mean_tier_weight']}, h={profiles[mob]['mean_h']}, role={profiles[mob]['mean_role_score']}")

    # Stayer vs mover tests
    stayer_h = [m['h_index'] for m in members if m['mobility'] == 'stayer' and m['h_index'] and m['h_index'] > 0]
    mover_h = [m['h_index'] for m in members if m['mobility'] == 'mover' and m['h_index'] and m['h_index'] > 0]
    h_test = _mw_test(mover_h, stayer_h, 'h_index: mover vs stayer')

    stayer_tw = [m['best_weight'] for m in members if m['mobility'] == 'stayer']
    mover_tw = [m['best_weight'] for m in members if m['mobility'] == 'mover']
    tw_test = _mw_test(mover_tw, stayer_tw, 'tier_weight: mover vs stayer')

    # OLS controlling for career length
    ols_person = None
    p_rows = [m for m in members if m['h_index'] and m['h_index'] > 0 and m['career_length'] and m['career_length'] > 0]
    if len(p_rows) >= 50:
        pdf = pd.DataFrame(p_rows)
        pdf['is_mover'] = (pdf['mobility'] == 'mover').astype(float)
        pdf['is_moderate'] = (pdf['mobility'] == 'moderate').astype(float)
        X = sm.add_constant(pdf[['is_mover', 'is_moderate', 'career_length']].astype(float))
        model = sm.OLS(pdf['best_weight'].astype(float), X).fit()
        ols_person = extract_ols_coeffs(model, ['is_mover', 'is_moderate', 'career_length'])
        print(f"  Person OLS (tier_wt ~ mobility + career_length): mover beta={ols_person['coeffs'].get('is_mover',{}).get('beta','?')}, p={ols_person['coeffs'].get('is_mover',{}).get('p','?')}")

    # Journal-level: pct_movers → slope
    journal_movers = defaultdict(lambda: {'n': 0, 'n_movers': 0})
    for j in eb.get('journals', []):
        board = j.get('board') or []
        jt = j.get('title', '')
        for m in board:
            name = m.get('name', '').strip().lower()
            if name in person_records:
                journal_movers[jt]['n'] += 1
                if person_records[name]['mobility'] == 'mover':
                    journal_movers[jt]['n_movers'] += 1

    pct_movers_map = {}
    for jt, d in journal_movers.items():
        if d['n'] >= 5:
            pct_movers_map[jt] = d['n_movers'] / d['n']

    ols_journal = None
    if pct_movers_map and len(df) > 0:
        df_j = df.copy()
        df_j['pct_movers'] = df_j['journal'].map(pct_movers_map)
        reg_j = df_j.dropna(subset=['slope', 'pct_movers']).copy()
        if len(reg_j) >= 30:
            feat = ['pct_movers', 'board_size', 'elite_share', 'multi_board']
            feat = [f for f in feat if f in reg_j.columns and reg_j[f].notna().sum() > len(reg_j) * 0.5]
            reg_j2 = reg_j.dropna(subset=feat)
            X = reg_j2[feat].astype(float).copy()
            if 'rating_2025' in reg_j2.columns:
                tier_d = pd.get_dummies(reg_j2['rating_2025'], prefix='tier', drop_first=True, dtype=float)
                X = pd.concat([X.reset_index(drop=True), tier_d.reset_index(drop=True)], axis=1)
            if 'field' in reg_j2.columns:
                field_d = pd.get_dummies(reg_j2['field'], prefix='field', drop_first=True, dtype=float)
                X = pd.concat([X.reset_index(drop=True), field_d.reset_index(drop=True)], axis=1)
            X = sm.add_constant(X)
            model = sm.OLS(reg_j2['slope'].astype(float).values, X.astype(float)).fit()
            ols_journal = extract_ols_coeffs(model, feat)
            print(f"  Journal OLS (slope ~ pct_movers + controls): beta={ols_journal['coeffs'].get('pct_movers',{}).get('beta','?')}, p={ols_journal['coeffs'].get('pct_movers',{}).get('p','?')}")

    return {
        'n_members': len(members),
        'mobility_counts': dict(mob_counts),
        'profiles': profiles,
        'h_index_test': h_test,
        'tier_weight_test': tw_test,
        'ols_person_level': ols_person,
        'ols_journal_level': ols_journal,
    }


# ═══════════════════════════════════════════════════════════════════
# U8: CARNEGIE MOVERS — R2→R1 RECLASSIFICATION (2021)
# ═══════════════════════════════════════════════════════════════════

# 15 institutions that moved R2→R1 in the 2021 Carnegie reclassification
CARNEGIE_MOVERS_2021 = [
    'baylor',
    'colorado school of mines',
    'kent state',
    'north dakota state',
    'ohio university',
    'old dominion',
    'alabama.*huntsville',
    'u.*denver|university of denver',
    'louisiana.*lafayette',
    'u.*maine|university of maine',
    'maryland.*baltimore county|umbc',
    'u.*memphis|university of memphis',
    'u.*montana|university of montana',
    'utah state',
    'ut san antonio|texas.*san antonio',
]

import re as _re_u8

def _is_mover_institution(inst_name):
    """Check if institution name matches a 2021 Carnegie R2→R1 mover."""
    norm = inst_name.lower().strip()
    for pattern in CARNEGIE_MOVERS_2021:
        if _re_u8.search(pattern, norm):
            return True
    return False


def u8_carnegie_movers(eb, abdc, df):
    """Do 2021 R2→R1 movers' board members look like legacy R1 or like R2 peers?"""
    print("\n" + "=" * 65)
    print("U8: CARNEGIE MOVERS — R2→R1 Reclassification (2021)")
    print("=" * 65)

    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    # Classify every board member into groups
    members = []
    for j in eb.get('journals', []):
        board = j.get('board') or []
        jt, issn = j.get('title', ''), j.get('issn', '')
        rating = ri.get(issn, rt.get(jt.lower().strip(), ''))
        weight = ABDC_MAP.get(rating, 0.5)

        for m in board:
            name = m.get('name', '').strip()
            if not is_valid_person_name(name):
                continue
            inst = (m.get('institution_canonical') or m.get('institution') or '').strip()
            tier = m.get('institution_tier', 'other')
            h = m.get('best_h_index')
            role = m.get('role', '')
            hist = m.get('orcid_employment_history') or []

            # Career moves
            orgs = set()
            countries = set()
            for emp in hist:
                org = emp.get('org', '').strip().lower()
                if org:
                    orgs.add(org)
                c = emp.get('country', '')
                if c:
                    countries.add(c)
            n_moves = max(len(orgs) - 1, 0) if orgs else None
            intl = 1 if len(countries) >= 2 else 0

            # Role seniority
            role_score = {'editor_in_chief': 4, 'senior_editor': 3, 'coeditor': 3,
                          'associate_editor': 2, 'board_member': 1, 'advisory': 1}.get(role, 0)

            # Classify group
            is_mover = _is_mover_institution(inst)
            if is_mover:
                group = 'mover_r1'
            elif tier == 'R1_elite':
                group = 'r1_elite'
            elif tier == 'R1':
                group = 'legacy_r1'
            elif tier in ('R2', 'regional'):
                group = 'aspirant_r2'
            else:
                group = 'other'

            members.append({
                'name': name.lower(), 'institution': inst, 'group': group,
                'h_index': h, 'n_moves': n_moves, 'international': intl,
                'role_score': role_score, 'best_weight': weight,
                'best_rating': rating, 'journal': jt,
            })

    # Deduplicate by person (keep highest-weight appearance)
    seen = {}
    for m in members:
        key = m['name']
        if key not in seen or m['best_weight'] > seen[key]['best_weight']:
            seen[key] = m
    members = list(seen.values())

    group_counts = Counter(m['group'] for m in members)
    print(f"  Group sizes: {dict(group_counts)}")

    movers = [m for m in members if m['group'] == 'mover_r1']
    legacy = [m for m in members if m['group'] == 'legacy_r1']
    elite = [m for m in members if m['group'] == 'r1_elite']
    aspirant = [m for m in members if m['group'] == 'aspirant_r2']

    # ── Member-level comparisons ──
    def get_vals(grp, key):
        return [m[key] for m in grp if m[key] is not None and (not isinstance(m[key], float) or not np.isnan(m[key]))]

    comparisons = {}
    for metric in ['h_index', 'n_moves', 'international', 'role_score']:
        mover_vals = get_vals(movers, metric)
        legacy_vals = get_vals(legacy, metric)
        aspirant_vals = get_vals(aspirant, metric)

        comparisons[f'{metric}_mover_vs_legacy'] = _mw_test(mover_vals, legacy_vals, f'{metric}: mover vs legacy R1')
        comparisons[f'{metric}_mover_vs_aspirant'] = _mw_test(mover_vals, aspirant_vals, f'{metric}: mover vs aspirant R2')

        ml = comparisons[f'{metric}_mover_vs_legacy']
        if not ml.get('skip'):
            sig = '*' if ml['p'] < 0.05 else ''
            print(f"    {metric} mover vs legacy: {ml['mean_a']:.3f} vs {ml['mean_b']:.3f}, p={ml['p']}{sig}")

    # ── Board placement quality ──
    def mean_weight(grp):
        ws = [m['best_weight'] for m in grp if m['best_weight']]
        return round(float(np.mean(ws)), 3) if ws else None

    placement = {
        'mover_r1': mean_weight(movers),
        'legacy_r1': mean_weight(legacy),
        'r1_elite': mean_weight(elite),
        'aspirant_r2': mean_weight(aspirant),
    }
    print(f"  Board placement quality (mean tier weight):")
    for g, w in placement.items():
        print(f"    {g}: {w}")

    # ── Journal-level: slope ~ pct_mover_r1 + controls ──
    journal_mover_share = defaultdict(lambda: {'n': 0, 'n_mover': 0})
    for m in members:
        journal_mover_share[m['journal']]['n'] += 1
        if m['group'] == 'mover_r1':
            journal_mover_share[m['journal']]['n_mover'] += 1

    pct_mover_map = {}
    for jt, d in journal_mover_share.items():
        if d['n'] >= 5:
            pct_mover_map[jt] = d['n_mover'] / d['n']

    ols_result = None
    if pct_mover_map and len(df) > 0:
        df_j = df.copy()
        df_j['pct_mover_r1'] = df_j['journal'].map(pct_mover_map)
        reg_j = df_j.dropna(subset=['slope', 'pct_mover_r1']).copy()
        if len(reg_j) >= 20:
            feat = ['pct_mover_r1']
            X = reg_j[feat].astype(float).copy()
            # Board controls
            for c in ['board_size', 'elite_share', 'multi_board']:
                if c in reg_j.columns and reg_j[c].notna().sum() > len(reg_j) * 0.5:
                    feat.append(c)
                    X[c] = reg_j[c].astype(float)
            # Field FE
            if 'field' in reg_j.columns:
                field_d = pd.get_dummies(reg_j['field'], prefix='field', drop_first=True, dtype=float)
                X = pd.concat([X.reset_index(drop=True), field_d.reset_index(drop=True)], axis=1)
            # Tier FE
            if 'rating_2025' in reg_j.columns:
                tier_d = pd.get_dummies(reg_j['rating_2025'], prefix='tier', drop_first=True, dtype=float)
                X = pd.concat([X.reset_index(drop=True), tier_d.reset_index(drop=True)], axis=1)
            X = sm.add_constant(X)
            model = sm.OLS(reg_j['slope'].astype(float).values, X.astype(float)).fit()
            ols_result = extract_ols_coeffs(model, feat)
            print(f"  OLS (slope ~ pct_mover_r1): beta={ols_result['coeffs'].get('pct_mover_r1',{}).get('beta','?')}, p={ols_result['coeffs'].get('pct_mover_r1',{}).get('p','?')}")

    # ── Boise State spotlight ──
    boise_members = [m for m in members if 'boise' in m['institution'].lower()]
    boise_spotlight = None
    if boise_members:
        boise_h = [m['h_index'] for m in boise_members if m['h_index'] and m['h_index'] > 0]
        boise_moves = [m['n_moves'] for m in boise_members if m['n_moves'] is not None]
        boise_wt = [m['best_weight'] for m in boise_members]

        # Percentile among aspirant R2
        asp_h_vals = sorted([m['h_index'] for m in aspirant if m['h_index'] and m['h_index'] > 0])
        boise_mean_h = float(np.mean(boise_h)) if boise_h else None
        boise_h_pctl = None
        if boise_mean_h and asp_h_vals:
            boise_h_pctl = round(sum(1 for v in asp_h_vals if v <= boise_mean_h) / len(asp_h_vals) * 100, 1)

        # How does Boise compare to mover means?
        mover_mean_h = float(np.mean(get_vals(movers, 'h_index'))) if get_vals(movers, 'h_index') else None

        boise_spotlight = {
            'n_members': len(boise_members),
            'mean_h': round(boise_mean_h, 1) if boise_mean_h else None,
            'mean_moves': round(float(np.mean(boise_moves)), 2) if boise_moves else None,
            'mean_tier_weight': round(float(np.mean(boise_wt)), 3) if boise_wt else None,
            'h_pctl_among_aspirant_r2': boise_h_pctl,
            'mover_mean_h_for_comparison': round(mover_mean_h, 1) if mover_mean_h else None,
        }
        print(f"  Boise State: n={boise_spotlight['n_members']}, mean_h={boise_spotlight['mean_h']}, "
              f"pctl among R2={boise_spotlight['h_pctl_among_aspirant_r2']}%")

    # ── Mover institution detail ──
    mover_inst_stats = defaultdict(lambda: {'n': 0, 'h_vals': [], 'weights': []})
    for m in movers:
        inst = m['institution']
        mover_inst_stats[inst]['n'] += 1
        if m['h_index'] and m['h_index'] > 0:
            mover_inst_stats[inst]['h_vals'].append(m['h_index'])
        mover_inst_stats[inst]['weights'].append(m['best_weight'])

    mover_institutions = []
    for inst, d in sorted(mover_inst_stats.items(), key=lambda x: -x[1]['n']):
        mover_institutions.append({
            'institution': inst,
            'n': d['n'],
            'mean_h': round(float(np.mean(d['h_vals'])), 1) if d['h_vals'] else None,
            'mean_weight': round(float(np.mean(d['weights'])), 3),
        })

    return {
        'group_counts': dict(group_counts),
        'comparisons': comparisons,
        'board_placement': placement,
        'ols_journal_level': ols_result,
        'boise_spotlight': boise_spotlight,
        'mover_institutions': mover_institutions[:15],
    }


# ═══════════════════════════════════════════════════════════════════
# COMPACT EXPORTS FOR DASHBOARD (U3 + U6)
# ═══════════════════════════════════════════════════════════════════

def export_u3_compact(eb, abdc, df):
    """Export compact journal-level data for the Rising B/C dashboard view."""
    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    bc = df[df['rating_2025'].isin(['B', 'C'])].dropna(subset=['slope']).copy()
    bc['rising'] = bc['slope'] > 0

    # Compute distance-to-A (same logic as u3_rising_bc)
    a_journals = df[df['rating_2025'] == 'A']
    z_features = ['multi_board', 'elite_share', 'n_countries', 'mean_h', 'board_size',
                  'mean_career_moves', 'pct_international']
    available = [f for f in z_features if f in df.columns and df[f].notna().sum() > 20]

    dist_to_a = {}
    if len(available) >= 3:
        full_means = {f: df[f].mean() for f in available}
        full_stds = {f: df[f].std() for f in available}
        a_z = a_journals[available].apply(
            lambda r: pd.Series({f: (r[f] - full_means[f]) / full_stds[f]
                                  if pd.notna(r[f]) and full_stds[f] > 0 else np.nan
                                  for f in available}), axis=1)
        a_centroid = a_z.mean()

        for idx, row in bc.iterrows():
            diffs = []
            for f in available:
                v = row.get(f)
                if pd.notna(v) and full_stds[f] > 0:
                    z = (v - full_means[f]) / full_stds[f]
                    diffs.append((z - a_centroid[f]) ** 2)
            if diffs:
                dist_to_a[row['journal']] = round(float(np.sqrt(np.mean(diffs))), 3)

    # Build compact records
    records = []
    for _, row in bc.iterrows():
        records.append({
            'j': row['journal'],
            'r': row['rating_2025'],
            'sl': round(float(row['slope']), 4),
            'ri': int(row['rising']),
            'bs': int(row['board_size']) if pd.notna(row.get('board_size')) else None,
            'mb': round(float(row['multi_board']), 3) if pd.notna(row.get('multi_board')) else None,
            'es': round(float(row['elite_share']), 3) if pd.notna(row.get('elite_share')) else None,
            'mh': round(float(row['mean_h']), 1) if pd.notna(row.get('mean_h')) else None,
            'pr': round(float(row.get('pct_recent_appointees', np.nan)), 3) if pd.notna(row.get('pct_recent_appointees')) else None,
            'nc': int(row['n_countries']) if pd.notna(row.get('n_countries')) else None,
            'da': dist_to_a.get(row['journal']),
            'f': row.get('field', ''),
        })

    # Summary stats for the view
    rising = bc[bc['rising']]
    flat = bc[~bc['rising']]
    summary = {
        'n_bc': len(bc), 'n_rising': len(rising), 'n_flat': len(flat),
        'mean_slope_rising': round(float(rising['slope'].mean()), 4),
        'mean_slope_flat': round(float(flat['slope'].mean()), 4),
    }
    # Key distinguishing feature
    for feat in ['pct_recent_appointees', 'multi_board', 'elite_share', 'mean_h', 'n_countries']:
        if feat in bc.columns:
            r_vals = rising[feat].dropna().tolist()
            f_vals = flat[feat].dropna().tolist()
            if len(r_vals) >= 5 and len(f_vals) >= 5:
                _, p = mannwhitneyu(r_vals, f_vals, alternative='two-sided')
                if p < 0.1:
                    summary['key_feature'] = feat
                    summary['key_p'] = round(float(p), 4)
                    break

    out = {'summary': summary, 'journals': records}
    path = BASE / 'u3_compact.json'
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'), ensure_ascii=False)
    print(f"  Exported {len(records)} B/C journals to {path}")
    return out


def export_u6_compact(df):
    """Export compact journal-level data for the Board Typology dashboard view."""
    sub = df.dropna(subset=['slope', 'board_size', 'multi_board']).copy()
    med_size = sub['board_size'].median()
    med_multi = sub['multi_board'].median()

    sub['size_cat'] = np.where(sub['board_size'] <= med_size, 'small', 'large')
    sub['conn_cat'] = np.where(sub['multi_board'] >= med_multi, 'connected', 'insular')
    sub['typology'] = sub['size_cat'] + '_' + sub['conn_cat']

    # Cell stats
    cells = {}
    for typ in ['small_connected', 'small_insular', 'large_connected', 'large_insular']:
        grp = sub[sub['typology'] == typ]
        cells[typ] = {
            'n': len(grp),
            'mean_slope': round(float(grp['slope'].mean()), 4) if len(grp) > 0 else None,
        }

    # Kruskal-Wallis
    groups = [sub[sub['typology'] == t]['slope'].values for t in ['small_connected', 'small_insular', 'large_connected', 'large_insular']]
    groups = [g for g in groups if len(g) >= 5]
    kw = None
    if len(groups) >= 3:
        h_stat, kw_p = kruskal(*groups)
        kw = {'H': round(float(h_stat), 3), 'p': round(float(kw_p), 4)}

    # Interaction OLS summary
    sub['z_bs'] = (sub['board_size'] - sub['board_size'].mean()) / sub['board_size'].std()
    sub['z_mb'] = (sub['multi_board'] - sub['multi_board'].mean()) / sub['multi_board'].std()
    sub['interaction'] = sub['z_bs'] * sub['z_mb']
    ols_coeffs = None
    feat_list = ['z_bs', 'z_mb', 'interaction']
    for c in ['elite_share', 'mean_h', 'n_countries']:
        if c in sub.columns and sub[c].notna().sum() > len(sub) * 0.5:
            feat_list.append(c)
    reg_df = sub.dropna(subset=['slope'] + feat_list)
    if len(reg_df) >= 30:
        X = reg_df[feat_list].astype(float).copy()
        if 'rating_2025' in reg_df.columns:
            tier_d = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
            X = pd.concat([X.reset_index(drop=True), tier_d.reset_index(drop=True)], axis=1)
        if 'field' in reg_df.columns:
            field_d = pd.get_dummies(reg_df['field'], prefix='field', drop_first=True, dtype=float)
            X = pd.concat([X.reset_index(drop=True), field_d.reset_index(drop=True)], axis=1)
        X = sm.add_constant(X)
        model = sm.OLS(reg_df['slope'].astype(float).values, X.astype(float)).fit()
        ols_coeffs = {}
        for f in ['z_bs', 'z_mb', 'interaction']:
            if f in model.params.index:
                ols_coeffs[f] = {
                    'beta': round(float(model.params[f]), 4),
                    'p': round(float(model.pvalues[f]), 4),
                }
        ols_coeffs['r2'] = round(float(model.rsquared), 4)
        ols_coeffs['n'] = int(model.nobs)

    # Build compact journal records
    records = []
    for _, row in sub.iterrows():
        records.append({
            'j': row['journal'],
            'r': row['rating_2025'],
            'ty': row['typology'],
            'sl': round(float(row['slope']), 4),
            'bs': int(row['board_size']),
            'mb': round(float(row['multi_board']), 3),
            'es': round(float(row['elite_share']), 3) if pd.notna(row.get('elite_share')) else None,
            'mh': round(float(row['mean_h']), 1) if pd.notna(row.get('mean_h')) else None,
            'f': row.get('field', ''),
        })

    out = {
        'summary': {
            'n': len(sub),
            'median_board_size': float(med_size),
            'median_multi_board': round(float(med_multi), 4),
            'cells': cells,
            'kruskal_wallis': kw,
            'ols': ols_coeffs,
        },
        'journals': records,
    }
    path = BASE / 'u6_compact.json'
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'), ensure_ascii=False)
    print(f"  Exported {len(records)} journals to {path}")
    return out


def _u8_ipeds_representation_summary():
    """Optional IPEDS-normalized board representation summary for U8."""
    if not BOARD_PANEL_PATH.exists():
        return None

    try:
        panel = pd.read_csv(BOARD_PANEL_PATH, low_memory=False)
    except Exception:
        return None

    required = {'institution_norm', 'institution', 'academic_cycle', 'tier', 'ipeds_business_instructional_fte'}
    if not required.issubset(set(panel.columns)):
        return None

    panel = panel.copy()
    panel['institution_norm'] = panel['institution_norm'].astype(str).str.lower().str.strip()
    panel = panel[panel['institution_norm'].str.len() > 0]

    seat_counts = (
        panel.groupby(['institution_norm', 'academic_cycle'], as_index=False)
        .size()
        .rename(columns={'size': 'board_seats'})
    )

    inst_meta = (
        panel.groupby('institution_norm', as_index=False)
        .agg(
            institution=('institution', 'first'),
            tier=('tier', lambda x: x.mode().iloc[0] if len(x) > 0 else 'other'),
        )
    )

    denom_cols = ['institution_norm', 'academic_cycle', 'ipeds_business_instructional_fte', 'ipeds_business_tenure_track_fte']
    denom_cols = [c for c in denom_cols if c in panel.columns]
    denoms = panel[denom_cols].drop_duplicates(subset=['institution_norm', 'academic_cycle'])

    merged = seat_counts.merge(denoms, on=['institution_norm', 'academic_cycle'], how='left')
    merged = merged.merge(inst_meta, on='institution_norm', how='left')

    merged['representation_rate'] = np.where(
        merged['ipeds_business_instructional_fte'] > 0,
        merged['board_seats'] / merged['ipeds_business_instructional_fte'],
        np.nan,
    )
    if 'ipeds_business_tenure_track_fte' in merged.columns:
        merged['representation_rate_tt'] = np.where(
            merged['ipeds_business_tenure_track_fte'] > 0,
            merged['board_seats'] / merged['ipeds_business_tenure_track_fte'],
            np.nan,
        )
    else:
        merged['representation_rate_tt'] = np.nan

    def map_group(row):
        inst = str(row.get('institution', ''))
        tier = row.get('tier', 'other')
        if _is_mover_institution(inst):
            return 'mover_r1'
        if tier == 'R1_elite':
            return 'r1_elite'
        if tier == 'R1':
            return 'legacy_r1'
        if tier in ('R2', 'regional'):
            return 'aspirant_r2'
        return 'other'

    merged['group'] = merged.apply(map_group, axis=1)
    rep = merged.dropna(subset=['representation_rate']).copy()
    if len(rep) == 0:
        return None

    group_summary = {}
    for grp, gdf in rep.groupby('group'):
        group_summary[grp] = {
            'n_rows': int(len(gdf)),
            'n_institutions': int(gdf['institution_norm'].nunique()),
            'mean_board_seats_per_fte': round(float(gdf['representation_rate'].mean()), 5),
            'median_board_seats_per_fte': round(float(gdf['representation_rate'].median()), 5),
            'mean_board_seats_per_tt_fte': round(float(gdf['representation_rate_tt'].mean()), 5)
            if gdf['representation_rate_tt'].notna().any() else None,
        }

    top = (
        rep[rep['ipeds_business_instructional_fte'] >= 10]
        .sort_values('representation_rate', ascending=False)
        .head(20)
    )
    top_rows = []
    for _, r in top.iterrows():
        top_rows.append({
            'institution': r['institution'],
            'group': r['group'],
            'academic_cycle': r['academic_cycle'],
            'board_seats': int(r['board_seats']),
            'business_instructional_fte': round(float(r['ipeds_business_instructional_fte']), 2),
            'board_seats_per_fte': round(float(r['representation_rate']), 5),
        })

    return {
        'n_rows_with_ipeds': int(len(rep)),
        'n_institutions_with_ipeds': int(rep['institution_norm'].nunique()),
        'academic_cycles': sorted(rep['academic_cycle'].dropna().astype(str).unique().tolist()),
        'group_summary': group_summary,
        'top_representation_rows': top_rows,
    }


def export_u8_compact(eb, abdc, df):
    """Export compact U8 Carnegie Movers data for the dashboard view."""
    # Run the analysis (or load from results)
    results_path = BASE / 'underdog_results.json'
    u8 = None
    if results_path.exists():
        with open(results_path, encoding='utf-8') as f:
            all_results = json.load(f)
        u8 = all_results.get('u8')

    if not u8:
        u8 = u8_carnegie_movers(eb, abdc, df)

    # Build compact output
    out = {
        'group_counts': u8.get('group_counts', {}),
        'comparisons': u8.get('comparisons', {}),
        'board_placement': u8.get('board_placement', {}),
        'mover_institutions': u8.get('mover_institutions', []),
        'boise_spotlight': u8.get('boise_spotlight'),
        'ipeds_representation': _u8_ipeds_representation_summary(),
    }

    path = BASE / 'u8_compact.json'
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'), ensure_ascii=False)
    print(f"  Exported U8 Carnegie Movers data to {path}")
    return out


# ═══════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════

def _make_serializable(obj):
    """Recursively convert numpy types to Python natives for JSON."""
    if isinstance(obj, dict):
        return {k: _make_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_make_serializable(v) for v in obj]
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj) if not np.isnan(obj) else None
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def main():
    print("Loading data...")
    eb, abdc = load_all()
    print("Building journal features...")
    df = build_journal_features(eb, abdc)
    print(f"  Journal feature matrix: {len(df)} journals, {len(df.columns)} features")

    results = {}

    results['u1'] = u1_compensation(eb, abdc)
    results['u2'] = u2_institutional_punch(eb, abdc)
    results['u3'] = u3_rising_bc(eb, abdc, df)
    results['u4'] = u4_geographic_outsiders(eb, abdc, df)
    results['u5'] = u5_late_bloomers(eb, abdc, df)
    results['u6'] = u6_board_typology(df)
    results['u7'] = u7_stayers_vs_movers(eb, abdc, df)
    results['u8'] = u8_carnegie_movers(eb, abdc, df)

    # Save
    results = _make_serializable(results)
    out_path = BASE / 'underdog_results.json'
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False, default=str)

    # Export compact JSONs for dashboard views
    print("\n" + "=" * 65)
    print("Exporting compact data for dashboard...")
    export_u3_compact(eb, abdc, df)
    export_u6_compact(df)
    export_u8_compact(eb, abdc, df)

    print(f"\n{'=' * 65}")
    print(f"All 8 analyses complete. Results saved to {out_path}")
    for k in ['u1', 'u2', 'u3', 'u4', 'u5', 'u6', 'u7', 'u8']:
        has_data = results.get(k) is not None and not isinstance(results.get(k), type(None))
        print(f"  {k}: {'OK' if has_data else 'MISSING'}")
    print(f"{'=' * 65}")


if __name__ == '__main__':
    main()
