#!/usr/bin/env python3
"""Paper-grade analyses: "Who Shapes the Rising Journal?"
Board composition as a leading indicator of journal quality trajectories.

Outputs paper_results.json with all findings needed for manuscript tables/figures.
"""

import json, sys, warnings, itertools

# Fix Windows console encoding
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from pathlib import Path
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from scipy.stats import zscore, mannwhitneyu

warnings.filterwarnings('ignore')
BASE = Path(__file__).parent

ABDC_MAP = {'A*': 4, 'A': 3, 'B': 2, 'C': 1}
RANK = {'A*': 4, 'A': 3, 'B': 2, 'C': 1}
ELITE_TIERS = {'R1', 'intl_elite'}

# ── Institution-level controls (IPEDS/NCSES) ──

_INST_CONTROLS_CACHE = None

def load_institution_controls():
    """Load institution-level IPEDS/NCSES controls, return dict keyed by institution_norm."""
    global _INST_CONTROLS_CACHE
    if _INST_CONTROLS_CACHE is not None:
        return _INST_CONTROLS_CACHE
    path = BASE / "data" / "institution_controls.csv"
    if not path.exists():
        print(f"  WARNING: {path} not found — run build_institution_controls.py first")
        _INST_CONTROLS_CACHE = {}
        return _INST_CONTROLS_CACHE
    df = pd.read_csv(path, low_memory=False)
    df = df.drop_duplicates(subset=["institution_norm"], keep="first")
    _INST_CONTROLS_CACHE = df.set_index("institution_norm").to_dict("index")
    print(f"  Loaded institution controls: {len(_INST_CONTROLS_CACHE)} institutions")
    return _INST_CONTROLS_CACHE


# ═══════════════════════════════════════════════════════════════════
# PUBLISHER TYPE CLASSIFICATION (from paper2)
# ═══════════════════════════════════════════════════════════════════

PUBLISHER_NORMALIZE = {
    'Taylor & Francis Online': 'Taylor & Francis',
    'Taylor & Francis': 'Taylor & Francis',
    'Emerald Group Publishing': 'Emerald',
    'Emerald Publishing': 'Emerald',
    'Emerald Group Publishing Limited': 'Emerald',
    'Springer International Publishing': 'Springer',
    'Springer Nature': 'Springer',
    'Wiley-Blackwell Publishing': 'Wiley',
}

COMMERCIAL_PUBLISHERS = {
    'Elsevier', 'Springer', 'Wiley', 'Taylor & Francis', 'Emerald',
    'Sage Publications', 'Inderscience Enterprises Ltd.', 'De Gruyter',
    'IGI Global', 'Thomson Reuters', 'Sweet & Maxwell', 'LexisNexis',
    'Now Publishers', 'World Scientific Publishing', 'Pageant Media',
    'IUP Publications', 'Kluwer Law International',
}

UNIVERSITY_PRESS_PUBLISHERS = {
    'Oxford University Press', 'Cambridge University Press',
    'MIT Press', 'The University of Chicago Press',
}


def classify_publisher(raw_name):
    """Classify a publisher into Commercial, University Press, Society/Association, or Other."""
    name = PUBLISHER_NORMALIZE.get(raw_name, raw_name)
    if name in COMMERCIAL_PUBLISHERS:
        return 'Commercial'
    if name in UNIVERSITY_PRESS_PUBLISHERS:
        return 'University Press'
    low = raw_name.lower() if raw_name else ''
    if 'university press' in low:
        return 'University Press'
    society_kw = ['association', 'society', 'academy', 'institute',
                  'american', 'british', 'royal', 'national', 'australian']
    if any(kw in low for kw in society_kw):
        return 'Society/Association'
    return 'Other'


# ═══════════════════════════════════════════════════════════════════
# GENDER INFERENCE (from paper3)
# ═══════════════════════════════════════════════════════════════════

def _setup_gender_detector():
    import gender_guesser.detector as gd
    return gd.Detector()


def _infer_gender(name, detector):
    """Infer gender from first name. Returns 'M', 'F', or None."""
    if not name or not name.strip():
        return None
    parts = name.strip().split()
    if not parts:
        return None
    first = parts[0].strip().title()
    if len(first) <= 2 or (len(first) == 2 and first.endswith('.')):
        return None
    result = detector.get_gender(first)
    if result in ('male', 'mostly_male'):
        return 'M'
    elif result in ('female', 'mostly_female'):
        return 'F'
    return None


# ═══════════════════════════════════════════════════════════════════
# PHD INSTITUTION TIER (from paper5)
# ═══════════════════════════════════════════════════════════════════

PHD_TIER_NUM = {'Elite': 4, 'Mid': 3, 'Regional': 2, 'Unknown': 1}


def _build_phd_tier_lookup(eb):
    """Build institution→tier lookup from board data."""
    inst_tier = {}
    for j in eb.get('journals', []):
        for m in (j.get('board') or []):
            inst = (m.get('institution_canonical') or m.get('institution') or '').strip()
            tier = m.get('institution_tier', 'other')
            key = inst.lower().strip()
            if key and tier != 'other':
                inst_tier[key] = tier
    return inst_tier


def _classify_phd_institution(phd_inst, inst_tier):
    """Classify a PhD institution into Elite/Mid/Regional/Unknown."""
    if not phd_inst:
        return 'Unknown'
    key = phd_inst.lower().strip()
    if key in inst_tier:
        tier = inst_tier[key]
        if tier in ELITE_TIERS: return 'Elite'
        elif tier == 'R2': return 'Mid'
        elif tier in ('regional', 'teaching'): return 'Regional'
        return 'Unknown'
    for known_key, tier in inst_tier.items():
        if known_key in key or key in known_key:
            if tier in ELITE_TIERS: return 'Elite'
            elif tier == 'R2': return 'Mid'
            elif tier in ('regional', 'teaching'): return 'Regional'
            return 'Unknown'
    elite_keywords = ['harvard', 'stanford', 'mit', 'wharton', 'yale', 'princeton',
                      'columbia', 'berkeley', 'chicago', 'oxford', 'cambridge',
                      'london school', 'lse', 'insead', 'hec paris',
                      'london business', 'iese', 'imperial college']
    for kw in elite_keywords:
        if kw in key:
            return 'Elite'
    return 'Unknown'


# ═══════════════════════════════════════════════════════════════════
# DATA LOADING
# ═══════════════════════════════════════════════════════════════════

def load_all():
    """Load and link editorial boards + ABDC data."""
    with open(BASE / 'editorial_boards.json', encoding='utf-8') as f:
        eb = json.load(f)
    with open(BASE / 'abdc_sjr_combined.json', encoding='utf-8') as f:
        abdc = json.load(f)
    return eb, abdc


def build_lookups(abdc):
    """Build ISSN/title lookups for ratings, slopes, fields, full journal records."""
    ri, rt = {}, {}       # rating by issn, title
    slopes = {}           # sjr_trend_slope
    fields = {}           # FoR code → field label
    journal_rec = {}      # full record by issn or title
    for_codes = abdc.get('for_codes', {})

    for j in abdc.get('journals', []):
        r = j.get('rating_2025', '')
        slope = j.get('sjr_trend_slope')
        fl = for_codes.get(str(j.get('for_code', '')), '')
        for issn in [j.get('issn'), j.get('issn_online')]:
            if issn:
                ri[issn] = r
                slopes[issn] = slope
                journal_rec[issn] = j
        if j.get('title'):
            k = j['title'].lower().strip()
            rt[k] = r
            slopes[k] = slope
            journal_rec[k] = j
    return ri, rt, slopes, for_codes, journal_rec


def safe_phd_year(m):
    for field in ('resolved_phd_year', 'orcid_phd_year', 'cv_phd_year'):
        v = m.get(field)
        if v:
            try:
                y = int(str(v)[:4])
                if 1960 < y < 2026: return y
            except: pass
    return None


def career_start(m):
    hist = m.get('orcid_employment_history') or []
    starts = []
    for emp in hist:
        s = emp.get('start', '')
        if s and len(s) >= 4:
            try:
                y = int(s[:4])
                if 1960 < y < 2030: starts.append(y)
            except: pass
    return min(starts) if starts else None


def is_valid_person_name(name):
    if not name or not name.strip(): return False
    if '&' in name or any(c.isdigit() for c in name): return False
    words = name.strip().split()
    if len(words) < 2 or len(words) > 4: return False
    if '(' in name or ')' in name: return False
    _nav = {'policy','contact','support','author','editorial','submit','manuscript',
            'copyright','terms','privacy','login','home','about','journal','journals',
            'publishing','publisher','access','open','peer','review','archive','search',
            'menu','navigation','services','content','press','society','association',
            'university','institute','foundation','inc','ltd','llc','group','bureau',
            'council','committee','guidelines','subscription','partner','digital'}
    lower_words = {w.strip('.,').lower() for w in words}
    if lower_words & _nav: return False
    if 'and' in lower_words: return False
    return True


def _compute_board_freshness(board):
    """Compute board turnover/freshness metrics from employment history.
    Returns (mean_tenure, pct_recent) or (None, None) if insufficient data."""
    current_start_years = []
    for m in board:
        hist = m.get('orcid_employment_history') or []
        if not hist:
            continue
        # Find the most recent position start year (current role)
        dated = []
        for emp in hist:
            s = emp.get('start', '')
            if s and len(s) >= 4:
                try:
                    y = int(s[:4])
                    if 1960 < y <= 2026:
                        dated.append(y)
                except:
                    pass
        if dated:
            current_start_years.append(max(dated))
    if len(current_start_years) < 5:
        return None, None
    tenures = [2026 - y for y in current_start_years]
    mean_tenure = float(np.mean(tenures))
    pct_recent = sum(1 for y in current_start_years if y >= 2021) / len(current_start_years)
    return mean_tenure, pct_recent


def _compute_career_mobility(board):
    """Compute career mobility metrics from employment history.
    Returns dict with mean_career_moves, pct_international, mean_n_countries."""
    moves_list = []
    intl_list = []
    n_countries_list = []
    for m in board:
        hist = m.get('orcid_employment_history') or []
        if len(hist) < 2:
            continue
        # Count distinct organizations
        orgs = set()
        countries = set()
        for emp in hist:
            org = emp.get('org', '').strip().lower()
            if org:
                orgs.add(org)
            c = emp.get('country', '')
            if c:
                countries.add(c)
        moves_list.append(len(orgs) - 1)  # moves = distinct orgs - 1
        n_countries_list.append(len(countries))
        intl_list.append(1 if len(countries) >= 2 else 0)
    if len(moves_list) < 5:
        return {}
    return {
        'mean_career_moves': float(np.mean(moves_list)),
        'pct_international': float(np.mean(intl_list)),
        'mean_n_countries': float(np.mean(n_countries_list)),
    }


def build_journal_features(eb, abdc):
    """Build journal-level feature matrix for regressions."""
    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)
    inst_controls = load_institution_controls()

    # Person → journal count (for multi-board share)
    member_journals = Counter()
    for j in eb.get('journals', []):
        for m in (j.get('board') or []):
            name = m.get('name', '').strip().lower()
            if len(name) >= 5: member_journals[name] += 1

    # Build person-level data for multi-board member quality decomposition
    person_data = {}
    for j in eb.get('journals', []):
        for m in (j.get('board') or []):
            name = m.get('name', '').strip().lower()
            if len(name) < 5:
                continue
            if name not in person_data:
                person_data[name] = {
                    'h_index': m.get('best_h_index'),
                    'tier': m.get('institution_tier', 'other'),
                    'role': m.get('role', ''),
                }

    # Gender detector + PhD tier lookup (for new controls)
    try:
        _gender_det = _setup_gender_detector()
    except Exception:
        _gender_det = None
    _phd_tier_lu = _build_phd_tier_lookup(eb)

    rows = []
    for j in eb.get('journals', []):
        board = j.get('board') or []
        if len(board) < 10: continue
        jt, issn = j.get('title', ''), j.get('issn', '')
        rating = ri.get(issn, rt.get(jt.lower().strip(), ''))
        if rating not in ABDC_MAP: continue

        # Look up ABDC record
        aj = journal_rec.get(issn, journal_rec.get(jt.lower().strip()))
        if not aj: continue
        slope = aj.get('sjr_trend_slope')
        if slope is None: continue

        r19 = aj.get('rating_2019', '')
        r25 = aj.get('rating_2025', '')
        r19r, r25r = RANK.get(r19, 0), RANK.get(r25, 0)
        if r19r > 0 and r25r > r19r:
            trajectory = 'upgraded'
        elif r19r > 0 and r25r < r19r:
            trajectory = 'downgraded'
        elif r19r > 0:
            trajectory = 'stable'
        else:
            trajectory = 'unknown'

        # Publisher type classification
        raw_pub = aj.get('publisher', '')
        publisher_type = classify_publisher(raw_pub)

        # Board composition features
        h_indices = [m.get('best_h_index') for m in board
                     if m.get('best_h_index') and m['best_h_index'] > 0]
        institutions = [(m.get('institution_canonical') or m.get('institution') or '').strip().lower()
                        for m in board if (m.get('institution_canonical') or m.get('institution') or '').strip()]
        tiers = [m.get('institution_tier', 'other') for m in board]
        countries = [m.get('orcid_current_country', '') for m in board if m.get('orcid_current_country')]
        names = [m.get('name', '').strip().lower() for m in board if len(m.get('name', '').strip()) >= 5]

        # Institutional HHI
        if institutions:
            ic = Counter(institutions)
            tot = sum(ic.values())
            inst_hhi = sum((c / tot) ** 2 for c in ic.values())
        else:
            inst_hhi = None

        # Geographic HHI
        if countries:
            cc = Counter(countries)
            tot = sum(cc.values())
            geo_hhi = sum((c / tot) ** 2 for c in cc.values())
            n_countries = len(cc)
        else:
            geo_hhi = None
            n_countries = 0

        # A-2: Institutional diversity beyond HHI
        n_unique_institutions = len(set(institutions)) if institutions else 0
        n_r1_institutions = len(set(
            inst for inst, tier in zip(institutions, tiers)
            if tier in ELITE_TIERS
        )) if institutions else 0

        # Multi-board share
        multi_names = [n for n in names if member_journals.get(n, 0) >= 3]
        multi = len(multi_names) / max(len(names), 1)

        # A-3: Multi-board member quality decomposition
        multi_h_vals = []
        multi_elite_count = 0
        multi_leader_count = 0
        single_h_vals = []
        for n in names:
            is_multi = member_journals.get(n, 0) >= 3
            pd_entry = person_data.get(n, {})
            h = pd_entry.get('h_index')
            tier_p = pd_entry.get('tier', 'other')
            role_p = pd_entry.get('role', '')
            if is_multi:
                if h and h > 0:
                    multi_h_vals.append(h)
                if tier_p in ELITE_TIERS:
                    multi_elite_count += 1
                if role_p in ('editor_in_chief', 'senior_editor', 'coeditor'):
                    multi_leader_count += 1
            else:
                if h and h > 0:
                    single_h_vals.append(h)

        multi_board_mean_h = float(np.mean(multi_h_vals)) if multi_h_vals else None
        multi_board_elite_pct = multi_elite_count / max(len(multi_names), 1) if multi_names else None
        multi_board_leader_pct = multi_leader_count / max(len(multi_names), 1) if multi_names else None
        single_board_mean_h = float(np.mean(single_h_vals)) if single_h_vals else None

        # Elite share
        elite = sum(1 for t in tiers if t in ELITE_TIERS) / len(board)

        # Gender: % female on board
        pct_female = None
        if _gender_det:
            genders = [_infer_gender(m.get('name', ''), _gender_det) for m in board]
            gendered = [g for g in genders if g is not None]
            if len(gendered) >= 5:
                pct_female = sum(1 for g in gendered if g == 'F') / len(gendered)

        # PhD tier: median numeric tier on board
        phd_tier_nums = []
        for m in board:
            phd_inst = m.get('resolved_phd_institution')
            if phd_inst:
                pt = _classify_phd_institution(phd_inst, _phd_tier_lu)
                phd_tier_nums.append(PHD_TIER_NUM.get(pt, 1))
        med_phd_tier = float(np.median(phd_tier_nums)) if len(phd_tier_nums) >= 3 else None

        # Temporal features
        phd_years = [safe_phd_year(m) for m in board]
        phd_years = [y for y in phd_years if y]
        cs_years = [career_start(m) for m in board]
        cs_years = [y for y in cs_years if y]

        # Role composition
        roles = Counter(m.get('role', '') for m in board)
        pct_ae = roles.get('associate_editor', 0) / len(board)

        # C-3: Role structure — ratio of senior to junior roles
        senior_roles = ('editor_in_chief', 'senior_editor', 'coeditor')
        junior_roles = ('board_member', 'advisory')
        n_senior = sum(roles.get(r, 0) for r in senior_roles)
        n_junior = sum(roles.get(r, 0) for r in junior_roles)
        role_ratio = n_senior / max(n_junior, 1)

        # Topic diversity (unique OpenAlex topics)
        all_topics = set()
        for m in board:
            for t in (m.get('scholar_topics') or []):
                all_topics.add(t)

        # A-1: Board freshness / turnover
        mean_tenure, pct_recent = _compute_board_freshness(board)

        # C-1: Career mobility
        mobility = _compute_career_mobility(board)

        # FoR field
        for_code = aj.get('for_code', '')
        field_label = for_codes.get(str(for_code), 'Unknown')

        # Institutional controls (IPEDS/NCSES) — per-journal board averages
        _rd_vals, _sal_vals, _fte_vals, _grad_vals = [], [], [], []
        for inst_key in set(institutions):  # unique institutions on this board
            ic = inst_controls.get(inst_key, {})
            if not ic:
                continue
            v = ic.get('rd_expenditures_thousands')
            if v and not (isinstance(v, float) and np.isnan(v)):
                _rd_vals.append(float(v))
            v = ic.get('salary_avg_all_ranks')
            if v and not (isinstance(v, float) and np.isnan(v)):
                _sal_vals.append(float(v))
            v = ic.get('instructional_total_fte')
            if v and not (isinstance(v, float) and np.isnan(v)):
                _fte_vals.append(float(v))
            v = ic.get('grad_students')
            if v and not (isinstance(v, float) and np.isnan(v)):
                _grad_vals.append(float(v))
        mean_board_rd = float(np.mean(_rd_vals)) if _rd_vals else None
        mean_board_salary = float(np.mean(_sal_vals)) if _sal_vals else None
        mean_board_faculty_fte = float(np.mean(_fte_vals)) if _fte_vals else None
        mean_board_grad_students = float(np.mean(_grad_vals)) if _grad_vals else None
        board_per_mean_fte = (
            len(board) / mean_board_faculty_fte if mean_board_faculty_fte and mean_board_faculty_fte > 0 else None
        )

        rows.append({
            'journal': jt, 'issn': issn,
            'rating_2025': r25, 'rating_2019': r19,
            'trajectory': trajectory,
            'slope': slope,
            'sjr_pct': aj.get('sjr_percentile'),
            'for_code': for_code, 'field': field_label,
            'publisher': aj.get('publisher', ''),
            'publisher_type': publisher_type,
            # Board composition
            'board_size': len(board),
            'mean_h': np.mean(h_indices) if h_indices else None,
            'median_h': np.median(h_indices) if h_indices else None,
            'elite_share': elite,
            'inst_hhi': inst_hhi,
            'geo_hhi': geo_hhi,
            'n_countries': n_countries,
            'multi_board': multi,
            'pct_ae': pct_ae,
            'pct_female': pct_female,
            'med_phd_tier': med_phd_tier,
            # A-2: Institutional diversity
            'n_unique_institutions': n_unique_institutions,
            'n_r1_institutions': n_r1_institutions,
            # A-3: Multi-board quality decomposition
            'multi_board_mean_h': multi_board_mean_h,
            'multi_board_elite_pct': multi_board_elite_pct,
            'multi_board_leader_pct': multi_board_leader_pct,
            'single_board_mean_h': single_board_mean_h,
            # A-1: Board freshness / turnover
            'mean_tenure': mean_tenure,
            'pct_recent_appointees': pct_recent,
            # C-1: Career mobility
            'mean_career_moves': mobility.get('mean_career_moves'),
            'pct_international': mobility.get('pct_international'),
            'mean_n_countries_career': mobility.get('mean_n_countries'),
            # C-3: Role structure
            'role_ratio': role_ratio,
            # Temporal
            'med_phd_yr': int(np.median(phd_years)) if phd_years else None,
            'phd_std': float(np.std(phd_years)) if len(phd_years) >= 3 else None,
            'pct_pre2000_phd': sum(1 for y in phd_years if y < 2000) / len(phd_years) if phd_years else None,
            'pct_post2010_phd': sum(1 for y in phd_years if y >= 2010) / len(phd_years) if phd_years else None,
            'med_career_start': int(np.median(cs_years)) if cs_years else None,
            'n_phd_dated': len(phd_years),
            # Topic diversity
            'n_unique_topics': len(all_topics),
            'topic_density': len(all_topics) / len(board) if len(board) > 0 else 0,
            # Institutional controls (IPEDS/NCSES board averages)
            'mean_board_rd_expenditure': mean_board_rd,
            'mean_board_salary': mean_board_salary,
            'mean_board_faculty_fte': mean_board_faculty_fte,
            'mean_board_grad_students': mean_board_grad_students,
            'board_per_mean_fte': board_per_mean_fte,
        })

    return pd.DataFrame(rows)


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 1: UPGRADED VS STABLE MATCHED COMPARISON
# ═══════════════════════════════════════════════════════════════════

def analysis_1_upgraded_vs_stable(df):
    """Compare board composition of upgraded vs stable journals."""
    print("\n" + "=" * 65)
    print("ANALYSIS 1: UPGRADED VS STABLE — MATCHED COMPARISON")
    print("=" * 65)

    # Only journals with known 2019 ratings
    known = df[df['trajectory'].isin(['upgraded', 'stable', 'downgraded'])].copy()
    upgraded = known[known['trajectory'] == 'upgraded']
    stable = known[known['trajectory'] == 'stable']
    downgraded = known[known['trajectory'] == 'downgraded']

    print(f"  Upgraded: {len(upgraded)}")
    print(f"  Stable:   {len(stable)}")
    print(f"  Downgraded: {len(downgraded)}")

    features = ['mean_h', 'elite_share', 'inst_hhi', 'geo_hhi', 'n_countries',
                'multi_board', 'board_size', 'pct_ae',
                'med_phd_yr', 'phd_std', 'pct_pre2000_phd', 'pct_post2010_phd',
                'n_unique_topics', 'topic_density']

    # --- Univariate comparisons ---
    comparisons = []
    for feat in features:
        u_vals = upgraded[feat].dropna()
        s_vals = stable[feat].dropna()
        if len(u_vals) >= 10 and len(s_vals) >= 10:
            u_stat, u_p = mannwhitneyu(u_vals, s_vals, alternative='two-sided')
            d_vals = downgraded[feat].dropna()
            comparisons.append({
                'feature': feat,
                'upgraded_mean': round(float(u_vals.mean()), 3),
                'upgraded_med': round(float(u_vals.median()), 3),
                'stable_mean': round(float(s_vals.mean()), 3),
                'stable_med': round(float(s_vals.median()), 3),
                'downgraded_mean': round(float(d_vals.mean()), 3) if len(d_vals) >= 5 else None,
                'p_value': round(float(u_p), 4),
                'significant': u_p < 0.05,
                'direction': 'higher' if u_vals.mean() > s_vals.mean() else 'lower',
            })
            sig = '*' if u_p < 0.05 else (' ' if u_p < 0.10 else '  ')
            print(f"  {sig} {feat:22s}  upgraded={u_vals.median():.3f}  stable={s_vals.median():.3f}  p={u_p:.4f}")

    # --- Logistic regression: upgraded vs stable ---
    print("\n  Logistic Regression: P(upgraded) ~ board features")
    logit_df = known[known['trajectory'].isin(['upgraded', 'stable'])].copy()
    logit_df['is_upgraded'] = (logit_df['trajectory'] == 'upgraded').astype(int)

    logit_features = ['mean_h', 'elite_share', 'inst_hhi', 'geo_hhi',
                      'multi_board', 'board_size']
    logit_sub = logit_df[logit_features + ['is_upgraded', 'field', 'publisher_type']].dropna()

    # Z-score features
    X_raw = logit_sub[logit_features].apply(zscore)
    # Add field dummies + publisher type dummies
    field_dummies = pd.get_dummies(logit_sub['field'], prefix='f', drop_first=True, dtype=float)
    pub_dummies = pd.get_dummies(logit_sub['publisher_type'], prefix='pub', drop_first=True, dtype=float)
    X = sm.add_constant(pd.concat([X_raw, field_dummies, pub_dummies], axis=1))
    y = logit_sub['is_upgraded']

    logit_result = None
    if y.sum() >= 10 and (1 - y).sum() >= 10:
        # Use regularized logit (L1 penalty) to handle sparse field FE with few upgraded events
        try:
            # Reset indices to avoid alignment issues
            X_reset = X.reset_index(drop=True)
            y_reset = y.reset_index(drop=True)
            logit_model = sm.Logit(y_reset, X_reset).fit_regularized(method='l1', alpha=0.1, disp=0, maxiter=200)
            # For regularized, manually compute pseudo R²
            ll_full = sm.Logit(y_reset, X_reset).loglike(logit_model.params)
            ones_df = pd.DataFrame({'const': np.ones(len(y_reset))})
            null_model = sm.Logit(y_reset, ones_df).fit(disp=0)
            ll_null = sm.Logit(y_reset, ones_df).loglike(null_model.params)
            pseudo_r2 = 1 - ll_full / ll_null if ll_null != 0 else 0
            logit_result = {
                'n': len(logit_sub),
                'n_upgraded': int(y.sum()),
                'pseudo_r2': round(float(pseudo_r2), 4),
                'method': 'L1-regularized',
                'coefficients': [],
            }
            for feat in logit_features:
                coef = float(logit_model.params[feat])
                or_val = float(np.exp(coef))
                logit_result['coefficients'].append({
                    'feature': feat,
                    'coef': round(coef, 3),
                    'odds_ratio': round(or_val, 3),
                })
                print(f"    {feat:20s}  OR={or_val:.3f}  coef={coef:.3f}")
            print(f"    Pseudo R2: {pseudo_r2:.4f} (L1-regularized)")
            print(f"    N={len(logit_sub)}, upgraded={int(y.sum())}")
        except Exception as e:
            print(f"    Logit failed: {e}")

    # --- Logistic WITHOUT field FE (for comparison) ---
    print("\n  Logistic WITHOUT field FE (for comparison):")
    X_nofe = sm.add_constant(X_raw)
    logit_nofe_result = None
    try:
        logit_nofe = sm.Logit(y, X_nofe).fit(disp=0, maxiter=100)
        logit_nofe_result = {
            'pseudo_r2': round(float(logit_nofe.prsquared), 4),
            'coefficients': [],
        }
        for feat in logit_features:
            coef = float(logit_nofe.params[feat])
            p = float(logit_nofe.pvalues[feat])
            or_val = float(np.exp(coef))
            logit_nofe_result['coefficients'].append({
                'feature': feat, 'coef': round(coef, 3),
                'odds_ratio': round(or_val, 3), 'p': round(p, 4),
            })
            sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
            print(f"    {feat:20s}  OR={or_val:.3f}  p={p:.4f} {sig}")
        print(f"    Pseudo R²: {logit_nofe.prsquared:.4f}")
    except Exception as e:
        print(f"    Logit (no FE) failed: {e}")

    return {
        'n_upgraded': len(upgraded), 'n_stable': len(stable), 'n_downgraded': len(downgraded),
        'comparisons': comparisons,
        'logit_with_field_fe': logit_result,
        'logit_without_field_fe': logit_nofe_result,
    }


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 2: FIELD-FE SJR TRAJECTORY REGRESSION + SHAPLEY
# ═══════════════════════════════════════════════════════════════════

def analysis_2_trajectory_regression(df):
    """OLS: SJR slope ~ board composition with field FE and Shapley decomposition."""
    print("\n" + "=" * 65)
    print("ANALYSIS 2: SJR TRAJECTORY REGRESSION WITH FIELD FE")
    print("=" * 65)

    features = ['mean_h', 'elite_share', 'inst_hhi', 'geo_hhi',
                'multi_board', 'board_size', 'topic_density']

    reg_df = df[features + ['slope', 'field', 'rating_2025', 'publisher_type', 'pct_female', 'med_phd_tier']].dropna(subset=features + ['slope', 'field', 'rating_2025']).copy()
    print(f"  Regression sample: {len(reg_df)} journals")

    # --- Model 1: Base (no FE) ---
    X1_z = reg_df[features].apply(zscore)
    X1_z.columns = [f'z_{c}' for c in features]
    X1 = sm.add_constant(X1_z)
    y = reg_df['slope']
    ols1 = sm.OLS(y, X1).fit(cov_type='HC1')
    print(f"\n  Model 1 (no FE): R² = {ols1.rsquared:.4f}, Adj R² = {ols1.rsquared_adj:.4f}")

    # --- Model 2: + field FE ---
    field_dummies = pd.get_dummies(reg_df['field'], prefix='f', drop_first=True, dtype=float)
    X2 = sm.add_constant(pd.concat([X1_z, field_dummies], axis=1))
    ols2 = sm.OLS(y, X2).fit(cov_type='HC1')
    print(f"  Model 2 (+ field FE): R² = {ols2.rsquared:.4f}, Adj R² = {ols2.rsquared_adj:.4f}")

    # --- Model 3: + field FE + tier FE ---
    tier_dummies = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
    X3 = sm.add_constant(pd.concat([X1_z, field_dummies, tier_dummies], axis=1))
    ols3 = sm.OLS(y, X3).fit(cov_type='HC1')
    print(f"  Model 3 (+ field + tier FE): R² = {ols3.rsquared:.4f}, Adj R² = {ols3.rsquared_adj:.4f}")

    # --- Model 4: + publisher type FE ---
    pub_dummies = pd.get_dummies(reg_df['publisher_type'], prefix='pub', drop_first=True, dtype=float)
    X4 = sm.add_constant(pd.concat([X1_z, field_dummies, tier_dummies, pub_dummies], axis=1))
    ols4 = sm.OLS(y, X4).fit(cov_type='HC1')
    print(f"  Model 4 (+ publisher FE): R² = {ols4.rsquared:.4f}, Adj R² = {ols4.rsquared_adj:.4f}")

    # --- Model 5: + pct_female + med_phd_tier (z-scored, on available subset) ---
    new_controls = ['pct_female', 'med_phd_tier']
    m5_df = reg_df.dropna(subset=new_controls).copy()
    m5_features_z = m5_df[features].apply(zscore)
    m5_features_z.columns = [f'z_{c}' for c in features]
    m5_new_z = m5_df[new_controls].apply(zscore)
    m5_new_z.columns = [f'z_{c}' for c in new_controls]
    m5_field = pd.get_dummies(m5_df['field'], prefix='f', drop_first=True, dtype=float)
    m5_tier = pd.get_dummies(m5_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
    m5_pub = pd.get_dummies(m5_df['publisher_type'], prefix='pub', drop_first=True, dtype=float)
    X5 = sm.add_constant(pd.concat([m5_features_z, m5_new_z, m5_field, m5_tier, m5_pub], axis=1))
    y5 = m5_df['slope']
    ols5 = sm.OLS(y5, X5).fit(cov_type='HC1')
    print(f"  Model 5 (full + gender + PhD tier): R² = {ols5.rsquared:.4f}, Adj R² = {ols5.rsquared_adj:.4f}, n={int(ols5.nobs)}")

    # Build results for all 5 models
    all_models = {
        'base': ols1, 'field_fe': ols2, 'field_tier_fe': ols3,
        'publisher_fe': ols4, 'full': ols5,
    }
    all_features = {
        'base': features, 'field_fe': features, 'field_tier_fe': features,
        'publisher_fe': features, 'full': features + new_controls,
    }
    model_results = {}
    for label, model in all_models.items():
        coeffs = []
        for feat in all_features[label]:
            zf = f'z_{feat}'
            if zf in model.params.index:
                coeffs.append({
                    'feature': feat,
                    'coef': round(float(model.params[zf]), 4),
                    'se': round(float(model.bse[zf]), 4),
                    'p': round(float(model.pvalues[zf]), 4),
                })
        # Also capture publisher type coefficients for models 4 and 5
        pub_coeffs = []
        if label in ('publisher_fe', 'full'):
            for col in model.params.index:
                if col.startswith('pub_'):
                    pub_coeffs.append({
                        'feature': col.replace('pub_', 'pub: '),
                        'coef': round(float(model.params[col]), 4),
                        'se': round(float(model.bse[col]), 4),
                        'p': round(float(model.pvalues[col]), 4),
                    })
        model_results[label] = {
            'r2': round(float(model.rsquared), 4),
            'adj_r2': round(float(model.rsquared_adj), 4),
            'n': int(model.nobs),
            'coefficients': coeffs + pub_coeffs,
        }

    # Print Model 5 coefficients
    print(f"\n  Model 5 coefficients:")
    for feat in features + new_controls:
        zf = f'z_{feat}'
        if zf in ols5.params.index:
            coef = ols5.params[zf]
            p = ols5.pvalues[zf]
            sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
            print(f"    {feat:20s}  β={coef:.4f}  p={p:.4f} {sig}")

    # --- Shapley R² decomposition (on Model 5) ---
    print(f"\n  Shapley R² decomposition (Model 5):")
    all_feats_5 = features + new_controls
    r2_full = ols5.rsquared
    shapley = []
    for feat in all_feats_5:
        zf = f'z_{feat}'
        remaining_z_cols = [f'z_{f}' for f in all_feats_5 if f != feat]
        avail_cols = [c for c in remaining_z_cols if c in X5.columns]
        X_red = sm.add_constant(pd.concat([X5[avail_cols], m5_field, m5_tier, m5_pub], axis=1))
        r2_red = sm.OLS(y5, X_red).fit().rsquared
        dr2 = r2_full - r2_red
        shapley.append({'feature': feat, 'delta_r2': round(dr2, 5)})
        print(f"    {feat:20s}  ΔR² = {dr2:.5f}")
    shapley.sort(key=lambda x: -x['delta_r2'])

    # --- Within-tier regressions (with new controls where available) ---
    tier_results = []
    for tier in ['A*', 'A', 'B', 'C']:
        sub = m5_df[m5_df['rating_2025'] == tier] if tier in m5_df['rating_2025'].values else pd.DataFrame()
        if len(sub) < 30:
            # Fall back to reg_df without new controls
            sub = reg_df[reg_df['rating_2025'] == tier]
            if len(sub) < 30: continue
            tier_feats = features
        else:
            tier_feats = features + new_controls
        X_t_z = sub[tier_feats].apply(zscore)
        X_t_z.columns = [f'z_{f}' for f in tier_feats]
        X_t = sm.add_constant(X_t_z)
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
                sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
                print(f"      {feat:20s}  β={ols_t.params[zf]:.4f}  p={p:.4f} {sig}")

    return {
        'models': model_results,
        'shapley': shapley,
        'within_tier': tier_results,
    }


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 3: NETWORK CONTAGION (SPATIAL LAG)
# ═══════════════════════════════════════════════════════════════════

def analysis_3_network_contagion(eb, df):
    """Test whether connected journals' SJR trajectories correlate."""
    print("\n" + "=" * 65)
    print("ANALYSIS 3: NETWORK CONTAGION — SPATIAL LAG MODEL")
    print("=" * 65)

    # Build person → journals
    person_journals = defaultdict(set)
    for j in eb.get('journals', []):
        jt = j.get('title', '')
        for m in (j.get('board') or []):
            name = m.get('name', '').strip()
            if not is_valid_person_name(name): continue
            if len(name) < 5: continue
            person_journals[name].add(jt)

    # Build journal co-membership edges (threshold=3)
    journal_members = defaultdict(set)
    for person, journals in person_journals.items():
        for jj in journals:
            journal_members[jj].add(person)

    journals_list = list(journal_members.keys())
    edges = defaultdict(int)
    for i in range(len(journals_list)):
        for k in range(i + 1, len(journals_list)):
            shared = len(journal_members[journals_list[i]] & journal_members[journals_list[k]])
            if shared >= 3:
                edges[(journals_list[i], journals_list[k])] = shared

    print(f"  Network: {len(journals_list)} journals, {len(edges)} edges (threshold=3)")

    # Build slope lookup from df
    slope_lookup = dict(zip(df['journal'], df['slope']))
    feature_lookup = {r['journal']: r for _, r in df.iterrows()}

    # Compute spatial lag: average SJR slope of connected journals
    neighbor_slopes = {}
    degree = Counter()
    for (a, b), weight in edges.items():
        degree[a] += 1
        degree[b] += 1

    for j in journals_list:
        neighbors = []
        for (a, b), w in edges.items():
            if a == j and b in slope_lookup:
                neighbors.append(slope_lookup[b])
            elif b == j and a in slope_lookup:
                neighbors.append(slope_lookup[a])
        if neighbors:
            neighbor_slopes[j] = np.mean(neighbors)

    # Build regression dataframe
    lag_rows = []
    for j in journals_list:
        if j not in slope_lookup or j not in neighbor_slopes: continue
        feat = feature_lookup.get(j)
        if feat is None: continue
        lag_rows.append({
            'journal': j,
            'slope': slope_lookup[j],
            'neighbor_slope': neighbor_slopes[j],
            'degree': degree.get(j, 0),
            'mean_h': feat['mean_h'],
            'elite_share': feat['elite_share'],
            'inst_hhi': feat['inst_hhi'],
            'board_size': feat['board_size'],
            'field': feat['field'],
        })
    lag_df = pd.DataFrame(lag_rows).dropna()
    print(f"  Journals with neighbors and features: {len(lag_df)}")

    if len(lag_df) < 50:
        print("  Insufficient data for spatial lag model")
        return {'n': len(lag_df), 'note': 'insufficient data'}

    # Bivariate correlation
    r_biv, p_biv = stats.pearsonr(lag_df['slope'], lag_df['neighbor_slope'])
    print(f"\n  Bivariate: own slope ~ neighbor slope: r={r_biv:.3f}, p={p_biv:.4f}")

    # OLS with controls
    controls = ['mean_h', 'elite_share', 'inst_hhi', 'board_size']
    reg_sub = lag_df[controls + ['slope', 'neighbor_slope', 'field']].dropna()
    X_z = reg_sub[controls + ['neighbor_slope']].apply(zscore)
    field_dummies = pd.get_dummies(reg_sub['field'], prefix='f', drop_first=True, dtype=float)
    X = sm.add_constant(pd.concat([X_z, field_dummies], axis=1))
    y = reg_sub['slope']
    ols = sm.OLS(y, X).fit(cov_type='HC1')

    # Also run without neighbor slope for R² comparison
    X_no_lag = sm.add_constant(pd.concat([X_z[controls].apply(zscore), field_dummies], axis=1))
    ols_no_lag = sm.OLS(y, X_no_lag).fit(cov_type='HC1')

    print(f"\n  Spatial lag model (with controls + field FE):")
    print(f"    R² with neighbor slope: {ols.rsquared:.4f}")
    print(f"    R² without:             {ols_no_lag.rsquared:.4f}")
    print(f"    ΔR²:                    {ols.rsquared - ols_no_lag.rsquared:.4f}")

    lag_coef = float(ols.params['neighbor_slope'])
    lag_p = float(ols.pvalues['neighbor_slope'])
    sig = '***' if lag_p < 0.01 else ('**' if lag_p < 0.05 else ('*' if lag_p < 0.10 else ''))
    print(f"    neighbor_slope: β={lag_coef:.4f}, p={lag_p:.4f} {sig}")

    for c in controls:
        if c in ols.params.index:
            print(f"    {c:20s}: β={ols.params[c]:.4f}, p={ols.pvalues[c]:.4f}")

    return {
        'n': len(lag_df),
        'n_edges': len(edges),
        'bivariate_r': round(float(r_biv), 3),
        'bivariate_p': round(float(p_biv), 4),
        'r2_with_lag': round(float(ols.rsquared), 4),
        'r2_without_lag': round(float(ols_no_lag.rsquared), 4),
        'delta_r2': round(float(ols.rsquared - ols_no_lag.rsquared), 4),
        'lag_coefficient': round(lag_coef, 4),
        'lag_p': round(lag_p, 4),
        'controls': [{
            'feature': c,
            'coef': round(float(ols.params[c]), 4),
            'p': round(float(ols.pvalues[c]), 4),
        } for c in controls if c in ols.params.index],
    }


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 4: TOPIC CONGRUENCE — MECHANISM TEST
# ═══════════════════════════════════════════════════════════════════

def analysis_4_topic_congruence(eb, abdc, df):
    """Do boards with diverse/mismatched research topics predict rising journals?"""
    print("\n" + "=" * 65)
    print("ANALYSIS 4: TOPIC CONGRUENCE — MECHANISM TEST")
    print("=" * 65)

    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    # Map FoR codes to broad topic keywords for matching
    rows = []
    for j in eb.get('journals', []):
        board = j.get('board') or []
        if len(board) < 10: continue
        jt, issn = j.get('title', ''), j.get('issn', '')
        aj = journal_rec.get(issn, journal_rec.get(jt.lower().strip()))
        if not aj: continue
        slope = aj.get('sjr_trend_slope')
        if slope is None: continue
        rating = aj.get('rating_2025', '')
        if rating not in RANK: continue
        field = for_codes.get(str(aj.get('for_code', '')), 'Unknown')

        # Collect all topics across board
        all_topics = []
        members_with_topics = 0
        for m in board:
            t = m.get('scholar_topics') or []
            if t:
                members_with_topics += 1
                all_topics.extend(t)

        if members_with_topics < 5: continue

        topic_counts = Counter(all_topics)
        unique_topics = len(topic_counts)

        # Topic HHI (concentration)
        total_mentions = sum(topic_counts.values())
        topic_hhi = sum((c / total_mentions) ** 2 for c in topic_counts.values())

        # Dominant topic share (top 3 topics' share)
        top3_share = sum(c for _, c in topic_counts.most_common(3)) / total_mentions

        rows.append({
            'journal': jt, 'slope': slope, 'rating': rating, 'field': field,
            'n_topics': unique_topics,
            'topic_hhi': topic_hhi,
            'top3_topic_share': top3_share,
            'topic_per_member': unique_topics / len(board),
            'pct_with_topics': members_with_topics / len(board),
        })

    tdf = pd.DataFrame(rows)
    print(f"  Journals with 5+ topic-bearing members: {len(tdf)}")

    # Correlations
    topic_vars = ['n_topics', 'topic_hhi', 'top3_topic_share', 'topic_per_member']
    correlations = []
    for var in topic_vars:
        r, p = stats.pearsonr(tdf[var], tdf['slope'])
        correlations.append({
            'variable': var, 'r': round(float(r), 3), 'p': round(float(p), 4),
        })
        sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
        print(f"  {var:22s} vs slope: r={r:.3f}, p={p:.4f} {sig}")

    # Regression with controls
    features = ['topic_hhi', 'topic_per_member']
    # Merge with main df for controls
    merged = tdf.merge(df[['journal', 'mean_h', 'elite_share', 'inst_hhi', 'board_size']],
                       on='journal', how='inner').dropna()

    all_feats = features + ['mean_h', 'elite_share', 'inst_hhi', 'board_size']
    X_z = merged[all_feats].apply(zscore)
    field_dummies = pd.get_dummies(merged['field'], prefix='f', drop_first=True, dtype=float)
    X = sm.add_constant(pd.concat([X_z, field_dummies], axis=1))
    y = merged['slope']
    ols = sm.OLS(y, X).fit(cov_type='HC1')

    print(f"\n  OLS with controls + field FE (n={len(merged)}):")
    print(f"  R² = {ols.rsquared:.4f}")
    reg_coeffs = []
    for feat in all_feats:
        if feat in ols.params.index:
            coef = float(ols.params[feat])
            p = float(ols.pvalues[feat])
            sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
            print(f"    {feat:22s}  β={coef:.4f}  p={p:.4f} {sig}")
            reg_coeffs.append({'feature': feat, 'coef': round(coef, 4), 'p': round(p, 4)})

    # Within-tier
    tier_topic = []
    for tier in ['A*', 'A', 'B']:
        sub = tdf[tdf['rating'] == tier]
        if len(sub) >= 20:
            r, p = stats.pearsonr(sub['topic_hhi'], sub['slope'])
            tier_topic.append({'tier': tier, 'n': len(sub),
                              'r': round(float(r), 3), 'p': round(float(p), 4)})
            print(f"\n  Within {tier} (n={len(sub)}): topic_hhi vs slope r={r:.3f}, p={p:.4f}")

    return {
        'n_journals': len(tdf),
        'correlations': correlations,
        'regression': {
            'n': len(merged),
            'r2': round(float(ols.rsquared), 4),
            'coefficients': reg_coeffs,
        },
        'within_tier': tier_topic,
    }


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 5: ROBUSTNESS — QUANTILE REGRESSION + SUBSAMPLE
# ═══════════════════════════════════════════════════════════════════

def analysis_5_robustness(df):
    """Robustness checks: quantile regression, influential observations, subsample stability."""
    print("\n" + "=" * 65)
    print("ANALYSIS 5: ROBUSTNESS CHECKS")
    print("=" * 65)

    features = ['mean_h', 'elite_share', 'inst_hhi', 'geo_hhi',
                'multi_board', 'board_size', 'topic_density']
    reg_df = df[features + ['slope', 'field', 'rating_2025']].dropna().copy()

    X_z = reg_df[features].apply(zscore)
    X_z.columns = [f'z_{c}' for c in features]
    field_dummies = pd.get_dummies(reg_df['field'], prefix='f', drop_first=True, dtype=float)
    tier_dummies = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
    y = reg_df['slope']

    # --- Quantile regression at 25th, 50th, 75th percentiles ---
    print("\n  Quantile regression (25th, 50th, 75th percentiles):")
    X_full = sm.add_constant(pd.concat([X_z, field_dummies, tier_dummies], axis=1))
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
                sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
                print(f"      {feat:20s}  β={qr.params[zf]:.4f}  p={p:.4f} {sig}")

    # --- Winsorized regression (clip slopes at 1st/99th percentile) ---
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
            sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
            print(f"    {feat:20s}  β={ols_wins.params[zf]:.4f}  p={p:.4f} {sig}")
    print(f"    R² = {ols_wins.rsquared:.4f}")

    # --- Subsample stability: exclude each tier ---
    subsample_results = {}
    for tier_excl in ['A*', 'A', 'B', 'C']:
        sub = reg_df[reg_df['rating_2025'] != tier_excl]
        if len(sub) < 50: continue
        X_sub_z = sub[features].apply(zscore)
        X_sub_z.columns = [f'z_{c}' for c in features]
        fd = pd.get_dummies(sub['field'], prefix='f', drop_first=True, dtype=float)
        X_sub = sm.add_constant(pd.concat([X_sub_z, fd], axis=1))
        ols_sub = sm.OLS(sub['slope'], X_sub).fit(cov_type='HC1')
        subsample_results[f'excl_{tier_excl}'] = {
            'n': len(sub),
            'r2': round(float(ols_sub.rsquared), 4),
        }
        print(f"    Excluding {tier_excl}: n={len(sub)}, R²={ols_sub.rsquared:.4f}")

    # --- B-3: Bootstrap confidence intervals (1000 iterations) ---
    print("\n  Bootstrap CIs (1000 iterations)...")
    n_boot = 1000
    n_obs = len(reg_df)
    boot_coefs = {f'z_{feat}': [] for feat in features}
    rng = np.random.RandomState(42)
    for b in range(n_boot):
        idx = rng.choice(n_obs, size=n_obs, replace=True)
        b_df = reg_df.iloc[idx]
        b_Xz = b_df[features].apply(zscore)
        b_Xz.columns = [f'z_{c}' for c in features]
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
            print(f"    {sig_boot} {feat:20s}  mean={boot_mean:.4f}  95% CI=[{ci_lo:.4f}, {ci_hi:.4f}]")

    # --- B-3: Permutation test for multi_board (1000 iterations) ---
    print("\n  Permutation test for multi_board (1000 iterations)...")
    # Observed coefficient
    ols_obs = sm.OLS(y, X_full).fit()
    obs_coef = float(ols_obs.params.get('z_multi_board', 0))

    perm_coefs = []
    for p_i in range(n_boot):
        perm_df = reg_df.copy()
        perm_df['multi_board'] = rng.permutation(perm_df['multi_board'].values)
        p_Xz = perm_df[features].apply(zscore)
        p_Xz.columns = [f'z_{c}' for c in features]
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
        # Two-sided p-value: proportion of permuted |coefs| >= |observed|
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
        'subsample': subsample_results,
        'bootstrap': bootstrap_cis,
        'permutation': permutation_result,
    }


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 6: ROLE HIERARCHY ANALYSIS
# ═══════════════════════════════════════════════════════════════════

def analysis_6_role_hierarchy(eb, abdc, df):
    """Do EIC/SE characteristics drive the trajectory, or is it the full board?"""
    print("\n" + "=" * 65)
    print("ANALYSIS 6: ROLE HIERARCHY — WHO MATTERS MORE?")
    print("=" * 65)

    ri, rt, slopes, for_codes, journal_rec = build_lookups(abdc)

    rows = []
    for j in eb.get('journals', []):
        board = j.get('board') or []
        if len(board) < 10: continue
        jt, issn = j.get('title', ''), j.get('issn', '')
        aj = journal_rec.get(issn, journal_rec.get(jt.lower().strip()))
        if not aj: continue
        slope = aj.get('sjr_trend_slope')
        rating = aj.get('rating_2025', '')
        if slope is None or rating not in RANK: continue
        field = for_codes.get(str(aj.get('for_code', '')), 'Unknown')

        # Split board by role
        leaders = [m for m in board if m.get('role', '') in ('editor_in_chief', 'senior_editor', 'coeditor')]
        members = [m for m in board if m.get('role', '') in ('board_member', 'associate_editor', 'advisory')]

        def group_stats(group, label):
            h_vals = [m.get('best_h_index') for m in group if m.get('best_h_index') and m['best_h_index'] > 0]
            tiers = [m.get('institution_tier', 'other') for m in group]
            elite_pct = sum(1 for t in tiers if t in ELITE_TIERS) / max(len(group), 1)
            phd_yrs = [safe_phd_year(m) for m in group]
            phd_yrs = [y for y in phd_yrs if y]
            return {
                f'{label}_mean_h': np.mean(h_vals) if h_vals else None,
                f'{label}_elite': elite_pct,
                f'{label}_med_phd': int(np.median(phd_yrs)) if phd_yrs else None,
                f'{label}_n': len(group),
            }

        row = {'journal': jt, 'slope': slope, 'rating': rating, 'field': field}
        row.update(group_stats(leaders, 'leader'))
        row.update(group_stats(members, 'member'))
        rows.append(row)

    rdf = pd.DataFrame(rows).dropna(subset=['slope', 'leader_mean_h', 'member_mean_h'])
    print(f"  Journals with leader + member data: {len(rdf)}")

    # Compare leader vs member h-index correlation with slope
    for var in ['leader_mean_h', 'member_mean_h', 'leader_elite', 'member_elite']:
        sub = rdf[rdf[var].notna()]
        if len(sub) >= 30:
            r, p = stats.pearsonr(sub[var], sub['slope'])
            sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
            print(f"  {var:22s} vs slope: r={r:.3f}, p={p:.4f} {sig}")

    # Horse race regression: leader vs member h-index
    horse_feats = ['leader_mean_h', 'member_mean_h', 'leader_elite', 'member_elite']
    horse_sub = rdf[horse_feats + ['slope', 'field']].dropna()
    if len(horse_sub) >= 50:
        X_z = horse_sub[horse_feats].apply(zscore)
        fd = pd.get_dummies(horse_sub['field'], prefix='f', drop_first=True, dtype=float)
        X = sm.add_constant(pd.concat([X_z, fd], axis=1))
        ols = sm.OLS(horse_sub['slope'], X).fit(cov_type='HC1')
        print(f"\n  Horse race regression (n={len(horse_sub)}, R²={ols.rsquared:.4f}):")
        horse_coeffs = []
        for feat in horse_feats:
            if feat in ols.params.index:
                coef = float(ols.params[feat])
                p = float(ols.pvalues[feat])
                sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
                print(f"    {feat:22s}  β={coef:.4f}  p={p:.4f} {sig}")
                horse_coeffs.append({'feature': feat, 'coef': round(coef, 4), 'p': round(p, 4)})

        return {
            'n': len(horse_sub),
            'r2': round(float(ols.rsquared), 4),
            'coefficients': horse_coeffs,
        }

    return {'n': len(rdf), 'note': 'insufficient overlap'}


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 7: MULTI-BOARD DECOMPOSITION (A-3)
# ═══════════════════════════════════════════════════════════════════

def analysis_7_multiboard_decomposition(eb, df):
    """Decompose the multi_board effect: is it quantity or quality that drives SJR?"""
    print("\n" + "=" * 65)
    print("ANALYSIS 7: MULTI-BOARD DECOMPOSITION")
    print("=" * 65)

    # --- Descriptive: multi-board vs single-board members ---
    person_journals = Counter()
    person_info = {}
    for j in eb.get('journals', []):
        for m in (j.get('board') or []):
            name = m.get('name', '').strip().lower()
            if len(name) < 5:
                continue
            person_journals[name] += 1
            if name not in person_info:
                person_info[name] = {
                    'h_index': m.get('best_h_index'),
                    'tier': m.get('institution_tier', 'other'),
                    'role': m.get('role', ''),
                }

    multi_members = {n: d for n, d in person_info.items() if person_journals.get(n, 0) >= 3}
    single_members = {n: d for n, d in person_info.items() if person_journals.get(n, 0) == 1}

    def group_descriptives(members, label):
        h_vals = [d['h_index'] for d in members.values() if d['h_index'] and d['h_index'] > 0]
        elite_pct = sum(1 for d in members.values() if d['tier'] in ELITE_TIERS) / max(len(members), 1)
        leader_pct = sum(1 for d in members.values()
                         if d['role'] in ('editor_in_chief', 'senior_editor', 'coeditor')) / max(len(members), 1)
        return {
            'label': label,
            'n': len(members),
            'n_with_h': len(h_vals),
            'mean_h': round(float(np.mean(h_vals)), 1) if h_vals else None,
            'median_h': round(float(np.median(h_vals)), 1) if h_vals else None,
            'elite_pct': round(elite_pct, 3),
            'leader_pct': round(leader_pct, 3),
        }

    multi_desc = group_descriptives(multi_members, 'multi_board (3+)')
    single_desc = group_descriptives(single_members, 'single_board')

    # Mann-Whitney on h-index
    multi_h = [d['h_index'] for d in multi_members.values() if d['h_index'] and d['h_index'] > 0]
    single_h = [d['h_index'] for d in single_members.values() if d['h_index'] and d['h_index'] > 0]
    h_test = None
    if len(multi_h) >= 30 and len(single_h) >= 30:
        u, p = mannwhitneyu(multi_h, single_h, alternative='two-sided')
        h_test = {'U': round(float(u)), 'p': round(float(p), 4),
                  'multi_median': round(float(np.median(multi_h)), 1),
                  'single_median': round(float(np.median(single_h)), 1)}
        print(f"  H-index: multi median={np.median(multi_h):.1f} vs single median={np.median(single_h):.1f}, p={p:.4f}")

    # Chi-square on elite share
    multi_elite = sum(1 for d in multi_members.values() if d['tier'] in ELITE_TIERS)
    multi_non = len(multi_members) - multi_elite
    single_elite = sum(1 for d in single_members.values() if d['tier'] in ELITE_TIERS)
    single_non = len(single_members) - single_elite
    chi2, chi_p = stats.chi2_contingency([[multi_elite, multi_non],
                                           [single_elite, single_non]])[:2]
    elite_test = {'chi2': round(float(chi2), 2), 'p': round(float(chi_p), 4)}
    print(f"  Elite share: multi={multi_desc['elite_pct']:.3f} vs single={single_desc['elite_pct']:.3f}, χ²={chi2:.2f}, p={chi_p:.4f}")

    # --- Regression: Does multi_board survive when controlling for multi-board quality? ---
    features_base = ['mean_h', 'elite_share', 'inst_hhi', 'geo_hhi',
                     'multi_board', 'board_size', 'topic_density']
    quality_feats = ['multi_board_mean_h', 'multi_board_elite_pct', 'multi_board_leader_pct']

    # Model A: base (same as M3 but on available subset)
    reg_df = df[features_base + quality_feats + ['slope', 'field', 'rating_2025']].dropna(
        subset=features_base + ['slope', 'field', 'rating_2025']).copy()
    print(f"\n  Regression sample (base): {len(reg_df)} journals")

    X_z = reg_df[features_base].apply(zscore)
    X_z.columns = [f'z_{c}' for c in features_base]
    field_dummies = pd.get_dummies(reg_df['field'], prefix='f', drop_first=True, dtype=float)
    tier_dummies = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
    X_a = sm.add_constant(pd.concat([X_z, field_dummies, tier_dummies], axis=1))
    y = reg_df['slope']
    ols_a = sm.OLS(y, X_a).fit(cov_type='HC1')

    # Model B: + multi-board quality controls
    quality_sub = reg_df.dropna(subset=quality_feats).copy()
    if len(quality_sub) >= 50:
        X_qz = quality_sub[features_base + quality_feats].apply(zscore)
        X_qz.columns = [f'z_{c}' for c in features_base + quality_feats]
        qf_dummies = pd.get_dummies(quality_sub['field'], prefix='f', drop_first=True, dtype=float)
        qt_dummies = pd.get_dummies(quality_sub['rating_2025'], prefix='tier', drop_first=True, dtype=float)
        X_b = sm.add_constant(pd.concat([X_qz, qf_dummies, qt_dummies], axis=1))
        y_b = quality_sub['slope']
        ols_b = sm.OLS(y_b, X_b).fit(cov_type='HC1')

        print(f"  Model A (base, n={int(ols_a.nobs)}): R²={ols_a.rsquared:.4f}")
        print(f"  Model B (+ quality, n={int(ols_b.nobs)}): R²={ols_b.rsquared:.4f}")

        # Check if multi_board remains significant after quality controls
        mb_base_coef = float(ols_a.params.get('z_multi_board', 0))
        mb_base_p = float(ols_a.pvalues.get('z_multi_board', 1))
        mb_qual_coef = float(ols_b.params.get('z_multi_board', 0))
        mb_qual_p = float(ols_b.pvalues.get('z_multi_board', 1))

        print(f"\n  multi_board without quality controls: β={mb_base_coef:.4f}, p={mb_base_p:.4f}")
        print(f"  multi_board WITH quality controls:    β={mb_qual_coef:.4f}, p={mb_qual_p:.4f}")

        for qf in quality_feats:
            zf = f'z_{qf}'
            if zf in ols_b.params.index:
                p = ols_b.pvalues[zf]
                sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
                print(f"  {qf:30s}  β={ols_b.params[zf]:.4f}  p={p:.4f} {sig}")

        # Build quality model coefficients
        quality_coeffs = []
        for feat in features_base + quality_feats:
            zf = f'z_{feat}'
            if zf in ols_b.params.index:
                quality_coeffs.append({
                    'feature': feat,
                    'coef': round(float(ols_b.params[zf]), 4),
                    'se': round(float(ols_b.bse[zf]), 4),
                    'p': round(float(ols_b.pvalues[zf]), 4),
                })
        quality_model = {
            'r2': round(float(ols_b.rsquared), 4),
            'adj_r2': round(float(ols_b.rsquared_adj), 4),
            'n': int(ols_b.nobs),
            'coefficients': quality_coeffs,
        }
    else:
        quality_model = {'n': len(quality_sub), 'note': 'insufficient data for quality decomposition'}
        print(f"  Insufficient data for quality decomposition (n={len(quality_sub)})")

    return {
        'descriptive': {
            'multi_board': multi_desc,
            'single_board': single_desc,
        },
        'h_index_test': h_test,
        'elite_test': elite_test,
        'base_model': {
            'r2': round(float(ols_a.rsquared), 4),
            'n': int(ols_a.nobs),
            'multi_board_coef': round(float(ols_a.params.get('z_multi_board', 0)), 4),
            'multi_board_p': round(float(ols_a.pvalues.get('z_multi_board', 1)), 4),
        },
        'quality_model': quality_model,
    }


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 8: BOARD FRESHNESS + CAREER MOBILITY (A-1, C-1)
# ═══════════════════════════════════════════════════════════════════

def analysis_8_freshness_mobility(df):
    """Test board turnover/freshness and career mobility as predictors of SJR trajectory."""
    print("\n" + "=" * 65)
    print("ANALYSIS 8: BOARD FRESHNESS + CAREER MOBILITY")
    print("=" * 65)

    base_feats = ['mean_h', 'elite_share', 'inst_hhi', 'geo_hhi',
                  'multi_board', 'board_size', 'topic_density']
    new_feats = ['mean_tenure', 'pct_recent_appointees', 'mean_career_moves', 'pct_international']

    # Descriptive coverage
    for feat in new_feats:
        n_avail = df[feat].notna().sum()
        print(f"  {feat}: {n_avail} journals with data ({n_avail/len(df)*100:.1f}%)")

    # Correlations with slope
    corr_results = []
    for feat in new_feats:
        sub = df[[feat, 'slope']].dropna()
        if len(sub) >= 30:
            r, p = stats.pearsonr(sub[feat], sub['slope'])
            corr_results.append({'feature': feat, 'r': round(float(r), 3), 'p': round(float(p), 4), 'n': len(sub)})
            sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
            print(f"  {feat:25s} vs slope: r={r:.3f}, p={p:.4f} {sig} (n={len(sub)})")

    # Model 6 variant: base + freshness + mobility
    all_feats = base_feats + new_feats
    reg_df = df[all_feats + ['slope', 'field', 'rating_2025']].dropna().copy()
    print(f"\n  Model 6 regression sample: {len(reg_df)} journals")

    model6_result = None
    if len(reg_df) >= 50:
        X_z = reg_df[all_feats].apply(zscore)
        X_z.columns = [f'z_{c}' for c in all_feats]
        field_dummies = pd.get_dummies(reg_df['field'], prefix='f', drop_first=True, dtype=float)
        tier_dummies = pd.get_dummies(reg_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
        X = sm.add_constant(pd.concat([X_z, field_dummies, tier_dummies], axis=1))
        y = reg_df['slope']
        ols = sm.OLS(y, X).fit(cov_type='HC1')

        print(f"  Model 6: R²={ols.rsquared:.4f}, Adj R²={ols.rsquared_adj:.4f}, n={int(ols.nobs)}")
        coeffs = []
        for feat in all_feats:
            zf = f'z_{feat}'
            if zf in ols.params.index:
                p = ols.pvalues[zf]
                sig = '***' if p < 0.01 else ('**' if p < 0.05 else ('*' if p < 0.10 else ''))
                print(f"    {feat:25s}  β={ols.params[zf]:.4f}  p={p:.4f} {sig}")
                coeffs.append({
                    'feature': feat,
                    'coef': round(float(ols.params[zf]), 4),
                    'se': round(float(ols.bse[zf]), 4),
                    'p': round(float(ols.pvalues[zf]), 4),
                })
        model6_result = {
            'r2': round(float(ols.rsquared), 4),
            'adj_r2': round(float(ols.rsquared_adj), 4),
            'n': int(ols.nobs),
            'coefficients': coeffs,
        }

    # Also test freshness features separately (larger sample)
    fresh_feats = ['mean_tenure', 'pct_recent_appointees']
    fresh_df = df[base_feats + fresh_feats + ['slope', 'field', 'rating_2025']].dropna().copy()
    freshness_model = None
    if len(fresh_df) >= 50:
        X_z = fresh_df[base_feats + fresh_feats].apply(zscore)
        X_z.columns = [f'z_{c}' for c in base_feats + fresh_feats]
        fd = pd.get_dummies(fresh_df['field'], prefix='f', drop_first=True, dtype=float)
        td = pd.get_dummies(fresh_df['rating_2025'], prefix='tier', drop_first=True, dtype=float)
        X = sm.add_constant(pd.concat([X_z, fd, td], axis=1))
        y = fresh_df['slope']
        ols_f = sm.OLS(y, X).fit(cov_type='HC1')
        print(f"\n  Freshness-only model: R²={ols_f.rsquared:.4f}, n={int(ols_f.nobs)}")
        f_coeffs = []
        for feat in base_feats + fresh_feats:
            zf = f'z_{feat}'
            if zf in ols_f.params.index:
                f_coeffs.append({
                    'feature': feat,
                    'coef': round(float(ols_f.params[zf]), 4),
                    'p': round(float(ols_f.pvalues[zf]), 4),
                })
        freshness_model = {
            'r2': round(float(ols_f.rsquared), 4),
            'n': int(ols_f.nobs),
            'coefficients': f_coeffs,
        }

    return {
        'correlations': corr_results,
        'model6_full': model6_result,
        'freshness_model': freshness_model,
    }


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 9: PROPENSITY SCORE MATCHING (B-2)
# ═══════════════════════════════════════════════════════════════════

def analysis_9_propensity_matching(df):
    """Match upgraded journals to similar stable journals on observables."""
    print("\n" + "=" * 65)
    print("ANALYSIS 9: PROPENSITY SCORE MATCHING")
    print("=" * 65)

    known = df[df['trajectory'].isin(['upgraded', 'stable'])].copy()
    known['is_upgraded'] = (known['trajectory'] == 'upgraded').astype(int)

    match_vars = ['board_size', 'mean_h', 'elite_share', 'inst_hhi']
    outcome_vars = ['multi_board', 'geo_hhi', 'n_countries', 'pct_ae',
                    'multi_board_mean_h', 'multi_board_elite_pct',
                    'mean_tenure', 'pct_recent_appointees',
                    'mean_career_moves', 'pct_international']

    psm_df = known[match_vars + ['is_upgraded', 'field'] + outcome_vars].dropna(subset=match_vars + ['is_upgraded']).copy()
    print(f"  PSM sample: {len(psm_df)} journals ({psm_df['is_upgraded'].sum()} upgraded, {(1-psm_df['is_upgraded']).sum():.0f} stable)")

    if psm_df['is_upgraded'].sum() < 10:
        print("  Insufficient upgraded journals for PSM")
        return {'n': len(psm_df), 'note': 'insufficient upgraded journals'}

    # Logit propensity model
    X_match = psm_df[match_vars].apply(zscore)
    field_dummies = pd.get_dummies(psm_df['field'], prefix='f', drop_first=True, dtype=float)
    X = sm.add_constant(pd.concat([X_match, field_dummies], axis=1))
    y = psm_df['is_upgraded']

    try:
        logit = sm.Logit(y.reset_index(drop=True), X.reset_index(drop=True)).fit(disp=0, maxiter=200)
        psm_df['propensity'] = logit.predict(X)
    except Exception as e:
        print(f"  Logit failed: {e}")
        return {'note': f'logit failed: {str(e)}'}

    print(f"  Propensity model pseudo-R²: {logit.prsquared:.4f}")

    # Nearest-neighbor matching (1:1 without replacement)
    treated = psm_df[psm_df['is_upgraded'] == 1].copy()
    control = psm_df[psm_df['is_upgraded'] == 0].copy()

    matched_pairs = []
    used_controls = set()
    for idx, row in treated.iterrows():
        p = row['propensity']
        # Find nearest unmatched control
        available = control[~control.index.isin(used_controls)]
        if len(available) == 0:
            break
        dists = (available['propensity'] - p).abs()
        nearest_idx = dists.idxmin()
        caliper = 0.1  # standard caliper
        if dists[nearest_idx] <= caliper:
            matched_pairs.append((idx, nearest_idx))
            used_controls.add(nearest_idx)

    print(f"  Matched pairs: {len(matched_pairs)} (of {len(treated)} treated)")

    if len(matched_pairs) < 10:
        print("  Insufficient matched pairs")
        return {'n_pairs': len(matched_pairs), 'note': 'insufficient matches'}

    # Compare matched pairs on outcome variables
    t_indices = [p[0] for p in matched_pairs]
    c_indices = [p[1] for p in matched_pairs]
    matched_treated = psm_df.loc[t_indices]
    matched_control = psm_df.loc[c_indices]

    # Balance check on matching variables
    balance = []
    for var in match_vars:
        t_mean = matched_treated[var].mean()
        c_mean = matched_control[var].mean()
        t_std = matched_treated[var].std()
        std_diff = (t_mean - c_mean) / t_std if t_std > 0 else 0
        balance.append({
            'variable': var,
            'treated_mean': round(float(t_mean), 3),
            'control_mean': round(float(c_mean), 3),
            'std_diff': round(float(std_diff), 3),
        })
        print(f"  Balance {var}: treated={t_mean:.3f}, control={c_mean:.3f}, std_diff={std_diff:.3f}")

    # ATT on outcome variables
    att_results = []
    for var in outcome_vars:
        t_vals = matched_treated[var].dropna()
        c_vals = matched_control[var].dropna()
        # Align to matched pairs that have both values
        valid_pairs = [(t, c) for t, c in matched_pairs
                       if pd.notna(psm_df.loc[t, var]) and pd.notna(psm_df.loc[c, var])]
        if len(valid_pairs) < 10:
            continue
        t_v = pd.Series([psm_df.loc[t, var] for t, c in valid_pairs])
        c_v = pd.Series([psm_df.loc[c, var] for t, c in valid_pairs])
        att = float((t_v - c_v).mean())
        # Paired t-test
        t_stat, p_val = stats.ttest_rel(t_v, c_v)
        sig = '***' if p_val < 0.01 else ('**' if p_val < 0.05 else ('*' if p_val < 0.10 else ''))
        print(f"  ATT {var:25s}: {att:+.4f}, t={t_stat:.2f}, p={p_val:.4f} {sig} (n={len(valid_pairs)})")
        att_results.append({
            'variable': var,
            'att': round(att, 4),
            'treated_mean': round(float(t_v.mean()), 4),
            'control_mean': round(float(c_v.mean()), 4),
            't_stat': round(float(t_stat), 3),
            'p': round(float(p_val), 4),
            'n_pairs': len(valid_pairs),
        })

    return {
        'n_treated': len(treated),
        'n_control': len(control),
        'n_matched': len(matched_pairs),
        'propensity_pseudo_r2': round(float(logit.prsquared), 4),
        'balance': balance,
        'att': att_results,
    }


# ═══════════════════════════════════════════════════════════════════
# ANALYSIS 10: SPLIT-TRAJECTORY ROBUSTNESS (REVERSE CAUSALITY CHECK)
# ═══════════════════════════════════════════════════════════════════

def analysis_10_split_trajectory(df, abdc):
    """Split SJR percentile trajectory into early (2020-2022) and late (2022-2024) windows.
    If board features predict late_slope controlling for early_slope, this addresses
    reverse-causality concerns (declining journals losing elite scholars)."""
    print("\n" + "=" * 65)
    print("ANALYSIS 10: SPLIT-TRAJECTORY ROBUSTNESS")
    print("=" * 65)

    # Build ISSN/title lookup for sjr_pct_history
    pct_hist = {}
    for j in abdc.get('journals', []):
        h = j.get('sjr_pct_history')
        if not h or not isinstance(h, dict):
            continue
        for key in [j.get('issn'), j.get('issn_online'), (j.get('title') or '').lower().strip()]:
            if key:
                pct_hist[key] = h

    # Compute early_slope (2020-2022) and late_slope (2022-2024) per journal
    early_years = ['2020', '2021', '2022']
    late_years = ['2022', '2023', '2024']

    def _linear_slope(hist, years):
        """Fit linear slope to available year-percentile pairs."""
        pts = [(int(y), hist[y]) for y in years if y in hist and hist[y] is not None]
        if len(pts) < 2:
            return None
        xs = np.array([p[0] for p in pts], dtype=float)
        ys = np.array([p[1] for p in pts], dtype=float)
        slope, _, _, _, _ = stats.linregress(xs, ys)
        return float(slope)

    early_slopes, late_slopes = [], []
    for _, row in df.iterrows():
        h = pct_hist.get(row['issn']) or pct_hist.get(row['journal'].lower().strip())
        if h:
            early_slopes.append(_linear_slope(h, early_years))
            late_slopes.append(_linear_slope(h, late_years))
        else:
            early_slopes.append(None)
            late_slopes.append(None)

    df_traj = df.copy()
    df_traj['early_slope'] = early_slopes
    df_traj['late_slope'] = late_slopes

    # Drop rows missing either slope
    df_traj = df_traj.dropna(subset=['early_slope', 'late_slope'])
    print(f"  Journals with both early & late slopes: {len(df_traj)}")

    if len(df_traj) < 50:
        print("  Insufficient data for split-trajectory analysis")
        return {'note': 'insufficient data', 'n': len(df_traj)}

    features = ['mean_h', 'elite_share', 'inst_hhi', 'geo_hhi',
                'multi_board', 'board_size', 'topic_density']

    reg_df = df_traj.dropna(subset=features + ['field']).copy()
    print(f"  Regression sample (after feature dropna): {len(reg_df)}")

    # Z-score features
    X_z = reg_df[features].apply(zscore)
    X_z.columns = [f'z_{c}' for c in features]

    # Field FE
    field_dummies = pd.get_dummies(reg_df['field'], prefix='f', drop_first=True, dtype=float)

    y = reg_df['late_slope']

    # --- Model A: late_slope ~ board_features + field_FE (no early control) ---
    Xa = sm.add_constant(pd.concat([X_z, field_dummies], axis=1))
    ols_a = sm.OLS(y, Xa).fit(cov_type='HC1')
    print(f"\n  Model A (no early control): R² = {ols_a.rsquared:.4f}, Adj R² = {ols_a.rsquared_adj:.4f}")

    # --- Model B: late_slope ~ board_features + early_slope + field_FE ---
    early_z = zscore(reg_df['early_slope'])
    Xb = sm.add_constant(pd.concat([X_z, pd.Series(early_z, index=X_z.index, name='z_early_slope'), field_dummies], axis=1))
    ols_b = sm.OLS(y, Xb).fit(cov_type='HC1')
    print(f"  Model B (+ early_slope): R² = {ols_b.rsquared:.4f}, Adj R² = {ols_b.rsquared_adj:.4f}")

    # Early slope coefficient
    if 'z_early_slope' in ols_b.params.index:
        early_coef = ols_b.params['z_early_slope']
        early_p = ols_b.pvalues['z_early_slope']
        print(f"  Early slope control: β={early_coef:.4f}, p={early_p:.4f}")

    # Print board feature coefficients for both models
    print(f"\n  {'Feature':20s}  {'Model A β':>10s} {'p':>8s}  {'Model B β':>10s} {'p':>8s}  {'Survives?':>10s}")
    print(f"  {'-'*70}")

    model_a_coeffs, model_b_coeffs = [], []
    for feat in features:
        zf = f'z_{feat}'
        a_coef = float(ols_a.params.get(zf, 0))
        a_p = float(ols_a.pvalues.get(zf, 1))
        b_coef = float(ols_b.params.get(zf, 0))
        b_p = float(ols_b.pvalues.get(zf, 1))
        survives = 'YES' if b_p < 0.10 else 'no'
        sig_a = '***' if a_p < 0.01 else ('**' if a_p < 0.05 else ('*' if a_p < 0.10 else ''))
        sig_b = '***' if b_p < 0.01 else ('**' if b_p < 0.05 else ('*' if b_p < 0.10 else ''))
        print(f"  {feat:20s}  {a_coef:+10.4f} {a_p:8.4f}{sig_a:3s}  {b_coef:+10.4f} {b_p:8.4f}{sig_b:3s}  {survives:>10s}")

        model_a_coeffs.append({
            'feature': feat, 'coef': round(a_coef, 4),
            'se': round(float(ols_a.bse.get(zf, 0)), 4), 'p': round(a_p, 4),
        })
        model_b_coeffs.append({
            'feature': feat, 'coef': round(b_coef, 4),
            'se': round(float(ols_b.bse.get(zf, 0)), 4), 'p': round(b_p, 4),
        })

    # Correlation between early and late slopes
    corr = reg_df[['early_slope', 'late_slope']].corr().iloc[0, 1]
    print(f"\n  Correlation(early_slope, late_slope): {corr:.3f}")

    return {
        'n': len(reg_df),
        'early_late_correlation': round(float(corr), 4),
        'model_a_no_control': {
            'r2': round(float(ols_a.rsquared), 4),
            'adj_r2': round(float(ols_a.rsquared_adj), 4),
            'n': int(ols_a.nobs),
            'coefficients': model_a_coeffs,
        },
        'model_b_with_early_control': {
            'r2': round(float(ols_b.rsquared), 4),
            'adj_r2': round(float(ols_b.rsquared_adj), 4),
            'n': int(ols_b.nobs),
            'early_slope_coef': round(float(ols_b.params.get('z_early_slope', 0)), 4),
            'early_slope_p': round(float(ols_b.pvalues.get('z_early_slope', 1)), 4),
            'coefficients': model_b_coeffs,
        },
        'features_surviving_control': [
            c['feature'] for c in model_b_coeffs if c['p'] < 0.10
        ],
    }


# ═══════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════

def main():
    print("Loading data...")
    eb, abdc = load_all()

    print("Building journal feature matrix...")
    df = build_journal_features(eb, abdc)
    print(f"  {len(df)} journals with full features")
    print(f"  Trajectories: {df['trajectory'].value_counts().to_dict()}")
    print(f"  Ratings: {df['rating_2025'].value_counts().to_dict()}")
    print(f"  Fields: {df['field'].nunique()} unique")

    results = {}
    results['sample'] = {
        'n_journals': len(df),
        'n_upgraded': int((df['trajectory'] == 'upgraded').sum()),
        'n_stable': int((df['trajectory'] == 'stable').sum()),
        'n_downgraded': int((df['trajectory'] == 'downgraded').sum()),
        'n_fields': int(df['field'].nunique()),
        'rating_dist': df['rating_2025'].value_counts().to_dict(),
    }

    results['a1_upgraded_vs_stable'] = analysis_1_upgraded_vs_stable(df)
    results['a2_trajectory_regression'] = analysis_2_trajectory_regression(df)
    results['a3_network_contagion'] = analysis_3_network_contagion(eb, df)
    results['a4_topic_congruence'] = analysis_4_topic_congruence(eb, abdc, df)
    results['a5_robustness'] = analysis_5_robustness(df)
    results['a6_role_hierarchy'] = analysis_6_role_hierarchy(eb, abdc, df)
    results['a7_multiboard_decomposition'] = analysis_7_multiboard_decomposition(eb, df)
    results['a8_freshness_mobility'] = analysis_8_freshness_mobility(df)
    results['a9_propensity_matching'] = analysis_9_propensity_matching(df)
    results['a10_split_trajectory'] = analysis_10_split_trajectory(df, abdc)

    out = BASE / 'paper_results.json'
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\n{'='*65}")
    print(f"Results saved to {out} ({out.stat().st_size:,} bytes)")
    print(f"{'='*65}")


if __name__ == '__main__':
    main()
