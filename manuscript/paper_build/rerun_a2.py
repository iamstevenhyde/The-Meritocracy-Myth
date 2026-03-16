#!/usr/bin/env python3
"""
rerun_a2.py — Re-run A2 trajectory regression WITHOUT mean_h to recover ~500+ journals.

Strategy:
  - Main spec (a2_trajectory_regression): 6 features, no mean_h, larger n
  - Main robustness (a5_robustness): same 6 features, same larger n
  - Additional robustness (a2_robustness_h_index_subset): original 7-feature spec WITH mean_h on n=256

Outputs:
  - Copies paper_results.json → paper_results_v2.json
  - Replaces a2_trajectory_regression and a5_robustness keys with new results
  - Adds a2_robustness_h_index_subset key with mean_h spec
"""

import sys
import json
import shutil
import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import zscore
from pathlib import Path

warnings.filterwarnings('ignore')

# Fix Windows console encoding
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ── Paths ──
GAME_DIR = Path('C:/Users/User/Desktop/The Game')
UNDERDOG_DIR = Path('C:/Users/User/Desktop/The Game/Underdog lit')
BUILD_DIR = UNDERDOG_DIR / 'paper_build'

sys.path.insert(0, str(GAME_DIR))
from paper_analyses import load_all, build_journal_features, build_lookups, classify_publisher

# ── Features ──
FEATURES_NO_H = ['elite_share', 'inst_hhi', 'geo_hhi', 'multi_board', 'board_size', 'topic_density']
FEATURES_WITH_H = ['mean_h', 'elite_share', 'inst_hhi', 'geo_hhi', 'multi_board', 'board_size', 'topic_density']
NEW_CONTROLS = ['pct_female', 'med_phd_tier']


# ═══════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════

def model_summary(model, features):
    """Extract coefficient table for named features."""
    coeffs = []
    for feat in features:
        zf = f'z_{feat}'
        if zf in model.params.index:
            coeffs.append({
                'feature': feat,
                'coef': round(float(model.params[zf]), 4),
                'se': round(float(model.bse[zf]), 4),
                'p': round(float(model.pvalues[zf]), 4),
            })
    # Also capture publisher type dummies if present
    for col in model.params.index:
        if col.startswith('pub_'):
            coeffs.append({
                'feature': col.replace('pub_', 'pub: '),
                'coef': round(float(model.params[col]), 4),
                'se': round(float(model.bse[col]), 4),
                'p': round(float(model.pvalues[col]), 4),
            })
    return {
        'r2': round(float(model.rsquared), 4),
        'adj_r2': round(float(model.rsquared_adj), 4),
        'n': int(model.nobs),
        'coefficients': coeffs,
    }


def sig_stars(p):
    return '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))


def zscore_df(df, cols):
    """Z-score selected columns, return DataFrame with z_ prefix column names."""
    z = df[cols].apply(zscore)
    z.columns = [f'z_{c}' for c in cols]
    return z


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 2 — NO mean_h, larger n
# ═══════════════════════════════════════════════════════════════════

def run_a2_no_h(df):
    print("\n" + "=" * 65)
    print("A2 (NO mean_h): TRAJECTORY REGRESSION — EXPANDED SAMPLE")
    print("=" * 65)

    features = FEATURES_NO_H
    req_cols = features + ['slope', 'field', 'rating_2025', 'publisher_type', 'pct_female', 'med_phd_tier']
    reg_df = df[req_cols].dropna(subset=features + ['slope', 'field', 'rating_2025']).copy()
    print(f"  Regression sample (no mean_h): {len(reg_df)} journals")

    y = reg_df['slope']
    X_z = zscore_df(reg_df, features)

    field_dummies = pd.get_dummies(reg_df['field'], prefix='f', drop_first=True, dtype=float)
    tier_dummies = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
    pub_dummies = pd.get_dummies(reg_df['publisher_type'], prefix='pub', drop_first=True, dtype=float)

    # Model 1: Base
    X1 = sm.add_constant(X_z)
    ols1 = sm.OLS(y, X1).fit(cov_type='HC1')
    print(f"\n  Model 1 (base): R²={ols1.rsquared:.4f}, Adj R²={ols1.rsquared_adj:.4f}, n={int(ols1.nobs)}")

    # Model 2: + field FE
    X2 = sm.add_constant(pd.concat([X_z, field_dummies], axis=1))
    ols2 = sm.OLS(y, X2).fit(cov_type='HC1')
    print(f"  Model 2 (+ field FE): R²={ols2.rsquared:.4f}, Adj R²={ols2.rsquared_adj:.4f}")

    # Model 3: + field FE + tier FE
    X3 = sm.add_constant(pd.concat([X_z, field_dummies, tier_dummies], axis=1))
    ols3 = sm.OLS(y, X3).fit(cov_type='HC1')
    print(f"  Model 3 (+ field + tier FE): R²={ols3.rsquared:.4f}, Adj R²={ols3.rsquared_adj:.4f}")

    # Model 4: + publisher FE (on top of field+tier)
    X4 = sm.add_constant(pd.concat([X_z, field_dummies, tier_dummies, pub_dummies], axis=1))
    ols4 = sm.OLS(y, X4).fit(cov_type='HC1')
    print(f"  Model 4 (+ publisher FE): R²={ols4.rsquared:.4f}, Adj R²={ols4.rsquared_adj:.4f}")

    # Model 5: + pct_female + med_phd_tier (full; may reduce n)
    m5_df = reg_df.dropna(subset=NEW_CONTROLS).copy()
    m5_z = zscore_df(m5_df, features)
    m5_new_z = m5_df[NEW_CONTROLS].apply(zscore)
    m5_new_z.columns = [f'z_{c}' for c in NEW_CONTROLS]
    m5_field = pd.get_dummies(m5_df['field'], prefix='f', drop_first=True, dtype=float)
    m5_tier = pd.get_dummies(m5_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
    m5_pub = pd.get_dummies(m5_df['publisher_type'], prefix='pub', drop_first=True, dtype=float)
    X5 = sm.add_constant(pd.concat([m5_z, m5_new_z, m5_field, m5_tier, m5_pub], axis=1))
    y5 = m5_df['slope']
    ols5 = sm.OLS(y5, X5).fit(cov_type='HC1')
    print(f"  Model 5 (full + gender + PhD tier): R²={ols5.rsquared:.4f}, Adj R²={ols5.rsquared_adj:.4f}, n={int(ols5.nobs)}")

    # Print Model 5 coefficients
    print(f"\n  Model 5 coefficients:")
    for feat in features + NEW_CONTROLS:
        zf = f'z_{feat}'
        if zf in ols5.params.index:
            p = ols5.pvalues[zf]
            print(f"    {feat:22s}  β={ols5.params[zf]:.4f}  p={p:.4f} {sig_stars(p)}")

    # Build model_results dict
    model_results = {
        'base': model_summary(ols1, features),
        'field_fe': model_summary(ols2, features),
        'field_tier_fe': model_summary(ols3, features),
        'publisher_fe': model_summary(ols4, features),
        'full': model_summary(ols5, features + NEW_CONTROLS),
    }

    # --- Shapley R² decomposition on Model 5 ---
    print(f"\n  Shapley R² decomposition (Model 5, n={int(ols5.nobs)}):")
    all_feats_5 = features + NEW_CONTROLS
    r2_full = ols5.rsquared
    shapley = []
    for feat in all_feats_5:
        remaining = [f'z_{f}' for f in all_feats_5 if f != feat]
        avail = [c for c in remaining if c in X5.columns]
        X_red = sm.add_constant(pd.concat([X5[avail], m5_field, m5_tier, m5_pub], axis=1))
        r2_red = sm.OLS(y5, X_red).fit().rsquared
        dr2 = r2_full - r2_red
        shapley.append({'feature': feat, 'delta_r2': round(dr2, 5)})
        print(f"    {feat:22s}  ΔR² = {dr2:.5f}")
    shapley.sort(key=lambda x: -x['delta_r2'])

    # --- Within-tier regressions ---
    tier_results = []
    for tier in ['A*', 'A', 'B', 'C']:
        sub = m5_df[m5_df['rating_2025'] == tier] if tier in m5_df['rating_2025'].values else pd.DataFrame()
        if len(sub) < 30:
            sub = reg_df[reg_df['rating_2025'] == tier]
            if len(sub) < 30:
                continue
            tier_feats = features
        else:
            tier_feats = features + NEW_CONTROLS
        X_tz = zscore_df(sub, tier_feats)
        X_t = sm.add_constant(X_tz)
        ols_t = sm.OLS(sub['slope'], X_t).fit(cov_type='HC1')
        tier_coeffs = []
        for feat in tier_feats:
            zf = f'z_{feat}'
            if zf in ols_t.params.index:
                tier_coeffs.append({
                    'feature': feat,
                    'coef': round(float(ols_t.params[zf]), 4),
                    'p': round(float(ols_t.pvalues[zf]), 4),
                })
        tier_results.append({
            'tier': tier, 'n': len(sub),
            'r2': round(float(ols_t.rsquared), 4),
            'coefficients': tier_coeffs,
        })
        print(f"\n  Within-tier {tier} (n={len(sub)}): R² = {ols_t.rsquared:.4f}")
        for feat in tier_feats:
            zf = f'z_{feat}'
            if zf in ols_t.params.index:
                p = ols_t.pvalues[zf]
                print(f"      {feat:22s}  β={ols_t.params[zf]:.4f}  p={p:.4f} {sig_stars(p)}")

    return {
        'models': model_results,
        'shapley': shapley,
        'within_tier': tier_results,
    }, reg_df, m5_df, features, X_z, field_dummies, tier_dummies, y, X_z, X3, X5, y5, m5_field, m5_tier, m5_pub


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 5 — Robustness, no mean_h, expanded n
# ═══════════════════════════════════════════════════════════════════

def run_a5_no_h(reg_df, features, X_z, field_dummies, tier_dummies, y):
    print("\n" + "=" * 65)
    print("A5 ROBUSTNESS (NO mean_h): EXPANDED SAMPLE")
    print("=" * 65)

    X_full = sm.add_constant(pd.concat([X_z, field_dummies, tier_dummies], axis=1))

    # --- Quantile regression ---
    print("\n  Quantile regression (25th, 50th, 75th percentiles):")
    quantile_results = {}
    for q in [0.25, 0.50, 0.75]:
        qr = sm.QuantReg(y, X_full).fit(q=q, max_iter=1000)
        coeffs = {}
        for feat in features:
            zf = f'z_{feat}'
            if zf in qr.params.index:
                coeffs[feat] = {
                    'coef': round(float(qr.params[zf]), 4),
                    'p': round(float(qr.pvalues[zf]), 4),
                }
        quantile_results[f'q{int(q*100)}'] = coeffs
        print(f"\n    Q{int(q*100)}:")
        for feat in features:
            zf = f'z_{feat}'
            if zf in qr.params.index:
                p = qr.pvalues[zf]
                print(f"      {feat:22s}  β={qr.params[zf]:.4f}  p={p:.4f} {sig_stars(p)}")

    # --- Winsorized regression ---
    print("\n  Winsorized regression (1st/99th percentile):")
    lo, hi = y.quantile(0.01), y.quantile(0.99)
    y_wins = y.clip(lo, hi)
    ols_wins = sm.OLS(y_wins, X_full).fit(cov_type='HC1')
    wins_coeffs = {}
    for feat in features:
        zf = f'z_{feat}'
        if zf in ols_wins.params.index:
            wins_coeffs[feat] = {
                'coef': round(float(ols_wins.params[zf]), 4),
                'p': round(float(ols_wins.pvalues[zf]), 4),
            }
            p = ols_wins.pvalues[zf]
            print(f"    {feat:22s}  β={ols_wins.params[zf]:.4f}  p={p:.4f} {sig_stars(p)}")
    print(f"    R² = {ols_wins.rsquared:.4f}")

    # --- Bootstrap CIs (1000 iterations) ---
    print("\n  Bootstrap CIs (1000 iterations)...")
    n_boot = 1000
    n_obs = len(reg_df)
    boot_coefs = {f'z_{feat}': [] for feat in features}
    rng = np.random.RandomState(42)
    for b in range(n_boot):
        idx = rng.choice(n_obs, size=n_obs, replace=True)
        b_df = reg_df.iloc[idx]
        b_Xz = zscore_df(b_df, features)
        b_fd = pd.get_dummies(b_df['field'], prefix='f', drop_first=True, dtype=float)
        b_td = pd.get_dummies(b_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
        b_X = sm.add_constant(pd.concat([b_Xz, b_fd, b_td], axis=1))
        try:
            b_ols = sm.OLS(b_df['slope'], b_X).fit()
            for feat in features:
                zf = f'z_{feat}'
                if zf in b_ols.params.index:
                    boot_coefs[zf].append(float(b_ols.params[zf]))
        except Exception:
            continue

    bootstrap_cis = {}
    print(f"    Successful iterations: {len(boot_coefs[f'z_{features[0]}'])}")
    for feat in features:
        zf = f'z_{feat}'
        vals = boot_coefs[zf]
        if len(vals) >= 500:
            ci_lo = float(np.percentile(vals, 2.5))
            ci_hi = float(np.percentile(vals, 97.5))
            boot_mean = float(np.mean(vals))
            bootstrap_cis[feat] = {
                'mean': round(boot_mean, 4),
                'ci_lo': round(ci_lo, 4),
                'ci_hi': round(ci_hi, 4),
                'se': round(float(np.std(vals)), 4),
            }
            sig_boot = '*' if (ci_lo > 0 or ci_hi < 0) else ' '
            print(f"    {sig_boot} {feat:22s}  mean={boot_mean:.4f}  95% CI=[{ci_lo:.4f}, {ci_hi:.4f}]")

    # --- Permutation test for multi_board (1000 iterations) ---
    print("\n  Permutation test for multi_board (1000 iterations)...")
    ols_obs = sm.OLS(y, X_full).fit()
    obs_coef = float(ols_obs.params.get('z_multi_board', 0))

    perm_coefs = []
    for p_i in range(n_boot):
        perm_df = reg_df.copy()
        perm_df['multi_board'] = rng.permutation(perm_df['multi_board'].values)
        p_Xz = zscore_df(perm_df, features)
        p_fd = pd.get_dummies(perm_df['field'], prefix='f', drop_first=True, dtype=float)
        p_td = pd.get_dummies(perm_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
        p_X = sm.add_constant(pd.concat([p_Xz, p_fd, p_td], axis=1))
        try:
            p_ols = sm.OLS(perm_df['slope'], p_X).fit()
            if 'z_multi_board' in p_ols.params.index:
                perm_coefs.append(float(p_ols.params['z_multi_board']))
        except Exception:
            continue

    empirical_p = None
    if len(perm_coefs) >= 500:
        empirical_p = float(np.mean(np.abs(perm_coefs) >= abs(obs_coef)))
        print(f"    Observed multi_board coef: {obs_coef:.4f}")
        print(f"    Permutation distribution: mean={np.mean(perm_coefs):.4f}, sd={np.std(perm_coefs):.4f}")
        print(f"    Empirical p-value (two-sided): {empirical_p:.4f}")

    permutation_result = {
        'observed_coef': round(obs_coef, 4),
        'n_permutations': len(perm_coefs),
        'perm_mean': round(float(np.mean(perm_coefs)), 4) if perm_coefs else None,
        'perm_sd': round(float(np.std(perm_coefs)), 4) if perm_coefs else None,
        'empirical_p': round(empirical_p, 4) if empirical_p is not None else None,
    }

    return {
        'quantile': quantile_results,
        'winsorized': {'r2': round(float(ols_wins.rsquared), 4), 'coefficients': wins_coeffs},
        'bootstrap': bootstrap_cis,
        'permutation': permutation_result,
    }


# ═══════════════════════════════════════════════════════════════════
# ROBUSTNESS CHECK — Original spec WITH mean_h on n=256 subset
# ═══════════════════════════════════════════════════════════════════

def run_a2_with_h(df):
    """Reproduce original A2 with mean_h included — explicit n=256 robustness check."""
    print("\n" + "=" * 65)
    print("A2 ROBUSTNESS (WITH mean_h): ORIGINAL n=256 SUBSET")
    print("=" * 65)

    features = FEATURES_WITH_H
    req_cols = features + ['slope', 'field', 'rating_2025', 'publisher_type', 'pct_female', 'med_phd_tier']
    reg_df = df[req_cols].dropna(subset=features + ['slope', 'field', 'rating_2025']).copy()
    print(f"  Regression sample (with mean_h): {len(reg_df)} journals")

    y = reg_df['slope']
    X_z = zscore_df(reg_df, features)
    field_dummies = pd.get_dummies(reg_df['field'], prefix='f', drop_first=True, dtype=float)
    tier_dummies = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
    pub_dummies = pd.get_dummies(reg_df['publisher_type'], prefix='pub', drop_first=True, dtype=float)

    X1 = sm.add_constant(X_z)
    ols1 = sm.OLS(y, X1).fit(cov_type='HC1')

    X2 = sm.add_constant(pd.concat([X_z, field_dummies], axis=1))
    ols2 = sm.OLS(y, X2).fit(cov_type='HC1')

    X3 = sm.add_constant(pd.concat([X_z, field_dummies, tier_dummies], axis=1))
    ols3 = sm.OLS(y, X3).fit(cov_type='HC1')

    X4 = sm.add_constant(pd.concat([X_z, field_dummies, tier_dummies, pub_dummies], axis=1))
    ols4 = sm.OLS(y, X4).fit(cov_type='HC1')

    m5_df = reg_df.dropna(subset=NEW_CONTROLS).copy()
    m5_z = zscore_df(m5_df, features)
    m5_new_z = m5_df[NEW_CONTROLS].apply(zscore)
    m5_new_z.columns = [f'z_{c}' for c in NEW_CONTROLS]
    m5_field = pd.get_dummies(m5_df['field'], prefix='f', drop_first=True, dtype=float)
    m5_tier = pd.get_dummies(m5_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
    m5_pub = pd.get_dummies(m5_df['publisher_type'], prefix='pub', drop_first=True, dtype=float)
    X5 = sm.add_constant(pd.concat([m5_z, m5_new_z, m5_field, m5_tier, m5_pub], axis=1))
    y5 = m5_df['slope']
    ols5 = sm.OLS(y5, X5).fit(cov_type='HC1')

    print(f"  Model 1 (base): R²={ols1.rsquared:.4f}, n={int(ols1.nobs)}")
    print(f"  Model 5 (full): R²={ols5.rsquared:.4f}, n={int(ols5.nobs)}")
    print(f"\n  Model 5 coefficients (with mean_h):")
    for feat in features + NEW_CONTROLS:
        zf = f'z_{feat}'
        if zf in ols5.params.index:
            p = ols5.pvalues[zf]
            print(f"    {feat:22s}  β={ols5.params[zf]:.4f}  p={p:.4f} {sig_stars(p)}")

    model_results = {
        'base': model_summary(ols1, features),
        'field_fe': model_summary(ols2, features),
        'field_tier_fe': model_summary(ols3, features),
        'publisher_fe': model_summary(ols4, features),
        'full': model_summary(ols5, features + NEW_CONTROLS),
    }

    # Shapley on Model 5
    all_feats_5 = features + NEW_CONTROLS
    r2_full = ols5.rsquared
    shapley = []
    for feat in all_feats_5:
        remaining = [f'z_{f}' for f in all_feats_5 if f != feat]
        avail = [c for c in remaining if c in X5.columns]
        X_red = sm.add_constant(pd.concat([X5[avail], m5_field, m5_tier, m5_pub], axis=1))
        r2_red = sm.OLS(y5, X_red).fit().rsquared
        dr2 = r2_full - r2_red
        shapley.append({'feature': feat, 'delta_r2': round(dr2, 5)})
    shapley.sort(key=lambda x: -x['delta_r2'])

    return {
        'note': 'Original 7-feature specification including mean_h; restricted to journals with h-index data',
        'n_full_sample': len(df),
        'n_h_index_subset': len(reg_df),
        'models': model_results,
        'shapley': shapley,
    }


# ═══════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════

def main():
    print("Loading data...")
    eb, abdc = load_all()
    df = build_journal_features(eb, abdc)
    print(f"  Total journals in feature matrix: {len(df)}")

    # --- Run A2 (no mean_h, expanded sample) ---
    (a2_result, reg_df, m5_df, features,
     X_z, field_dummies, tier_dummies, y,
     _X_z2, X3, X5, y5, m5_field, m5_tier, m5_pub) = run_a2_no_h(df)

    # --- Run A5 robustness (no mean_h, expanded sample) ---
    a5_result = run_a5_no_h(reg_df, features, X_z, field_dummies, tier_dummies, y)

    # --- Run A2 robustness with mean_h on n=256 subset ---
    a2_h_result = run_a2_with_h(df)

    # --- Load existing paper_results.json, copy to v2, replace keys ---
    src_path = GAME_DIR / 'paper_results.json'
    dst_path = GAME_DIR / 'paper_results_v2.json'
    shutil.copy2(src_path, dst_path)
    print(f"\n  Copied {src_path} → {dst_path}")

    with open(dst_path, 'r', encoding='utf-8') as f:
        results = json.load(f)

    results['a2_trajectory_regression'] = a2_result
    results['a5_robustness'] = a5_result
    results['a2_robustness_h_index_subset'] = a2_h_result

    with open(dst_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"  Saved updated results to {dst_path}")

    # --- Print key results summary ---
    print("\n" + "=" * 65)
    print("KEY RESULTS SUMMARY")
    print("=" * 65)

    n_no_h = a2_result['models']['base']['n']
    n_with_h = a2_h_result['n_h_index_subset']
    print(f"\n  Sample sizes:")
    print(f"    Without mean_h (new):  n = {n_no_h}")
    print(f"    With mean_h (original): n = {n_with_h}")
    print(f"    Sample increase: +{n_no_h - n_with_h} journals ({(n_no_h/n_with_h - 1)*100:.1f}%)")

    print(f"\n  A2 Model fit (no mean_h):")
    for mname in ['base', 'field_fe', 'field_tier_fe', 'publisher_fe', 'full']:
        m = a2_result['models'][mname]
        print(f"    {mname:16s}  R²={m['r2']:.4f}  Adj R²={m['adj_r2']:.4f}  n={m['n']}")

    print(f"\n  multi_board coefficients across models:")
    for mname in ['base', 'field_fe', 'field_tier_fe', 'publisher_fe', 'full']:
        coeffs = {c['feature']: c for c in a2_result['models'][mname]['coefficients']}
        if 'multi_board' in coeffs:
            c = coeffs['multi_board']
            print(f"    {mname:16s}  β={c['coef']:.4f}  se={c['se']:.4f}  p={c['p']:.4f} {sig_stars(c['p'])}")

    print(f"\n  Shapley decomposition (top features, full model):")
    for s in a2_result['shapley'][:5]:
        print(f"    {s['feature']:22s}  ΔR² = {s['delta_r2']:.5f}")

    print(f"\n  Permutation test (multi_board, no mean_h):")
    perm = a5_result['permutation']
    print(f"    Observed coef: {perm['observed_coef']:.4f}")
    print(f"    Empirical p: {perm['empirical_p']}")

    print(f"\n  Bootstrap CI (multi_board, no mean_h):")
    if 'multi_board' in a5_result['bootstrap']:
        b = a5_result['bootstrap']['multi_board']
        print(f"    mean={b['mean']:.4f}  95% CI=[{b['ci_lo']:.4f}, {b['ci_hi']:.4f}]  se={b['se']:.4f}")

    print(f"\n  paper_results_v2.json saved successfully.")
    print(f"  Keys updated: a2_trajectory_regression, a5_robustness, a2_robustness_h_index_subset")


if __name__ == '__main__':
    main()
