"""
Build The Game Dashboard
Reads ABDC+SJR combined data and generates a self-contained HTML dashboard.
Uses template replacement (not f-strings) to avoid brace escaping issues in JS.
"""
import csv, json, os, re

DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(DIR, "abdc_sjr_combined.json")
BOARDS_PATH = os.path.join(DIR, "editorial_boards.json")
OUTPUT_PATH = os.path.join(DIR, "dashboard.html")


def _norm_name(name):
    if not isinstance(name, str):
        return ""
    s = name.lower().strip().replace("&", " and ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _to_float(v):
    try:
        if v is None or v == "":
            return None
        return float(v)
    except Exception:
        return None


def _load_external_ipeds_metrics():
    """
    Load processed external controls and aggregate to institution_norm.
    """
    processed = os.path.join(DIR, "data", "external", "processed")
    metrics = {}

    def ensure_inst(norm):
        if norm not in metrics:
            metrics[norm] = {}
        return metrics[norm]

    def read_csv_rows(path):
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    # Staff denominator panel
    for r in read_csv_rows(os.path.join(processed, "ipeds_staff_rank_panel.csv")):
        norm = _norm_name(r.get("institution_norm", ""))
        if not norm:
            continue
        rec = ensure_inst(norm)
        rec["ipeds_unitid"] = r.get("unitid")
        rec["ipeds_staff_total_fte"] = _to_float(r.get("ipeds_instructional_total_fte"))
        rec["ipeds_staff_tt_fte"] = _to_float(r.get("ipeds_instructional_tenure_track_fte"))
        rec["ipeds_staff_tt_share"] = _to_float(r.get("ipeds_instructional_tt_share"))

    # Salary panel
    for r in read_csv_rows(os.path.join(processed, "ipeds_salary_rank_panel.csv")):
        norm = _norm_name(r.get("institution_norm", ""))
        if not norm:
            continue
        rec = ensure_inst(norm)
        rec["ipeds_salary_avg"] = _to_float(r.get("salary_avg_all_ranks"))
        rec["ipeds_salary_staff_total"] = _to_float(r.get("salary_staff_total"))

    # CIP 52 completions
    for r in read_csv_rows(os.path.join(processed, "ipeds_completions_cip52_panel.csv")):
        norm = _norm_name(r.get("institution_norm", ""))
        if not norm:
            continue
        rec = ensure_inst(norm)
        rec["ipeds_comp52_total"] = _to_float(r.get("ipeds_completions_cip52_total"))
        rec["ipeds_comp52_male"] = _to_float(r.get("ipeds_completions_cip52_male"))
        rec["ipeds_comp52_female"] = _to_float(r.get("ipeds_completions_cip52_female"))

    # Finance panel (sum in case multiple rows exist)
    for r in read_csv_rows(os.path.join(processed, "ipeds_finance_panel.csv")):
        norm = _norm_name(r.get("institution_norm", ""))
        if not norm:
            continue
        rec = ensure_inst(norm)
        rev = _to_float(r.get("ipeds_finance_total_revenue"))
        exp = _to_float(r.get("ipeds_finance_total_expense"))
        rec["ipeds_finance_revenue"] = (rec.get("ipeds_finance_revenue") or 0.0) + (rev or 0.0)
        rec["ipeds_finance_expense"] = (rec.get("ipeds_finance_expense") or 0.0) + (exp or 0.0)

    # NCSES GSS panel (keep latest year per institution)
    for r in read_csv_rows(os.path.join(processed, "ncses_gss_institution_panel.csv")):
        norm = _norm_name(r.get("institution_norm") or r.get("institution_name") or "")
        if not norm:
            continue
        rec = ensure_inst(norm)
        y = _to_float(r.get("year"))
        prev_y = rec.get("ncses_gss_year")
        if prev_y is not None and y is not None and y < prev_y:
            continue
        rec["ncses_gss_year"] = y
        rec["ncses_grad_students"] = _to_float(r.get("grad_students"))
        rec["ncses_postdocs"] = _to_float(r.get("postdocs"))
        rec["ncses_nonfaculty_researchers"] = _to_float(r.get("nonfaculty_researchers"))

    # NCSES HERD panel (keep latest year per institution)
    for r in read_csv_rows(os.path.join(processed, "ncses_herd_institution_panel.csv")):
        norm = _norm_name(r.get("institution_norm") or r.get("institution_name") or "")
        if not norm:
            continue
        rec = ensure_inst(norm)
        y = _to_float(r.get("year"))
        prev_y = rec.get("ncses_herd_year")
        if prev_y is not None and y is not None and y < prev_y:
            continue
        rec["ncses_herd_year"] = y
        rec["ncses_herd_total_rd_thousands"] = _to_float(r.get("total_rd_expenditures_thousands"))

    return metrics


def _attach_external_ipeds_to_geo(geo_data):
    if not geo_data or not isinstance(geo_data, dict):
        return geo_data
    insts = geo_data.get("institutions") or []
    if not insts:
        return geo_data
    m = _load_external_ipeds_metrics()
    for inst in insts:
        norm = _norm_name(inst.get("n", ""))
        rec = m.get(norm)
        if not rec:
            continue
        # Compact keys to limit dashboard size.
        inst["ip_uid"] = rec.get("ipeds_unitid")
        inst["ip_fte"] = rec.get("ipeds_staff_total_fte")
        inst["ip_ttf"] = rec.get("ipeds_staff_tt_fte")
        inst["ip_tts"] = rec.get("ipeds_staff_tt_share")
        inst["ip_c52"] = rec.get("ipeds_comp52_total")
        inst["ip_sal"] = rec.get("ipeds_salary_avg")
        inst["ip_sal_n"] = rec.get("ipeds_salary_staff_total")
        inst["ip_rev"] = rec.get("ipeds_finance_revenue")
        inst["ip_exp"] = rec.get("ipeds_finance_expense")
        inst["ng_yr"] = rec.get("ncses_gss_year")
        inst["ng_gs"] = rec.get("ncses_grad_students")
        inst["ng_pd"] = rec.get("ncses_postdocs")
        inst["ng_nf"] = rec.get("ncses_nonfaculty_researchers")
        inst["nh_yr"] = rec.get("ncses_herd_year")
        inst["nh_rd"] = rec.get("ncses_herd_total_rd_thousands")
    return geo_data

with open(DATA_PATH, encoding="utf-8") as f:
    raw = json.load(f)

# Load editorial boards data
boards_data = None
if os.path.exists(BOARDS_PATH):
    with open(BOARDS_PATH, encoding="utf-8") as f:
        boards_data = json.load(f)

# Extract compact data
journals = []
for j in raw["journals"]:
    journals.append({
        "t": j["title"],
        "p": j["publisher"],
        "f": j["for_code"],
        "r5": j["rating_2025"],
        "r2": j["rating_2022"],
        "ct": j["change_type"],
        "tr": j["transition"],
        "ss": j["sjr_score"],
        "sp": j["sjr_percentile"],
        "sq": j["sjr_best_quartile"],
        "sc": [c.split(" (")[0] for c in j["sjr_categories"]] if j["sjr_categories"] else [],
        "sh": j["sjr_h_index"],
        "sm": j["sjr_matched"],
        "pa": j["boise_points_abdc"],
        "ps": j["boise_points_sjr"],
        "po": j["boise_points_optimal"],
        "bs": j["boise_source"],
        "ft": j.get("ft50", False),
        "ut": j.get("utd24", False),
        "ab": j.get("abs_rating"),
        "is": j.get("issn", ""),
        # OpenAlex fields
        "oa": j.get("openalex_is_oa"),
        "apc": j.get("openalex_apc_usd"),
        "hi": j.get("openalex_h_index"),
        "i10": j.get("openalex_i10_index"),
        "wc": j.get("openalex_works_count"),
        "cc": j.get("openalex_cited_by_count"),
        "mc": j.get("openalex_2yr_citedness"),
        "cy": j.get("openalex_counts_by_year", []),
        "hp": j.get("openalex_homepage_url"),
        # SJR historical
        "sH": j.get("sjr_history"),
        "sT": j.get("sjr_trend"),
        "sS": j.get("sjr_trend_slope"),
        # ABDC historical
        "rH": j.get("abdc_trajectory"),
        "rD": j.get("abdc_trajectory_direction"),
        "rV": j.get("abdc_upgrade_velocity"),
        "r13": j.get("rating_2013"),
        "r16": j.get("rating_2016"),
        "r19": j.get("rating_2019"),
        # Crossref
        "xd": j.get("crossref_total_dois"),
        "xr": j.get("crossref_recent_dois"),
        "xa": j.get("crossref_avg_articles_yr"),
        "xt": j.get("crossref_turnaround_days"),
        # Editor
        "ed": j.get("editor_in_chief"),
        "ei": j.get("editor_institution"),
        "eb": j.get("editorial_board_size"),
        "er": j.get("editorial_board_roles"),
    })

removed = []
for j in raw["removed_journals"]:
    removed.append({
        "t": j["title"],
        "p": j.get("publisher",""),
        "f": j["for_code"],
        "r5": "Removed",
        "r2": j["rating_2022"],
        "ct": "removed",
        "tr": j.get("transition",""),
        "ss": j.get("sjr_score"),
        "sp": j.get("sjr_percentile"),
        "sq": j.get("sjr_best_quartile"),
        "sc": [c.split(" (")[0] for c in j.get("sjr_categories",[])] if j.get("sjr_categories") else [],
        "sh": j.get("sjr_h_index"),
        "sm": j.get("sjr_matched", False),
        "pa": j.get("boise_points_abdc", 1),
        "ps": j.get("boise_points_sjr", 0),
        "po": j.get("boise_points_optimal", 1),
        "bs": j.get("boise_source", "ABDC"),
        "ft": j.get("ft50", False),
        "ut": j.get("utd24", False),
        "ab": j.get("abs_rating"),
        "is": j.get("issn", ""),
        "oa": j.get("openalex_is_oa"),
        "apc": j.get("openalex_apc_usd"),
        "hi": j.get("openalex_h_index"),
        "i10": j.get("openalex_i10_index"),
        "wc": j.get("openalex_works_count"),
        "cc": j.get("openalex_cited_by_count"),
        "mc": j.get("openalex_2yr_citedness"),
        "cy": j.get("openalex_counts_by_year", []),
        "hp": j.get("openalex_homepage_url"),
        "sH": j.get("sjr_history"),
        "sT": j.get("sjr_trend"),
        "sS": j.get("sjr_trend_slope"),
        "rH": j.get("abdc_trajectory"),
        "rD": j.get("abdc_trajectory_direction"),
        "rV": j.get("abdc_upgrade_velocity"),
        "r13": j.get("rating_2013"),
        "r16": j.get("rating_2016"),
        "r19": j.get("rating_2019"),
        "xd": j.get("crossref_total_dois"),
        "xr": j.get("crossref_recent_dois"),
        "xa": j.get("crossref_avg_articles_yr"),
        "xt": j.get("crossref_turnaround_days"),
        "ed": j.get("editor_in_chief"),
        "ei": j.get("editor_institution"),
        "eb": j.get("editorial_board_size"),
    })

import re as _re

def _is_valid_member(name, inst):
    """Return True if entry looks like a real board member; False = skip."""
    name = (name or '').strip()
    inst = (inst or '').strip()
    if not name or len(name) < 3:
        return False
    # Hard structural removes
    if '@' in name or 'http' in name.lower():
        return False
    if any(c.isdigit() for c in name):
        return False
    stripped = _re.sub(r'[\s.\-/()\[\]]', '', name)
    if len(stripped) > 5 and stripped.isupper():
        return False
    if _re.search(r'\([A-Z]{2,}\)', name):          # committee acronym
        return False
    if name[0] in '·•°–—=/#~`|\\':
        return False
    if _re.search(r'\(\d{4}\)', name):               # APA citation year
        return False
    if _re.search(r'(\$\w+\.|\bconsole\b|\bvar\s+\w|\bif\s*\()', name.lower()):
        return False
    if len(name) > 120:
        return False

    name_lc = name.lower()

    # Bad name starts (single word)
    ROLE_STARTS = {
        'outgoing','incoming','editorial','co-ordinating','coordinating',
        'distinguished','founding','emeritus','book','important','keywords',
        'doi','pages','thesis','dissertation','newspaper','frequency',
    }
    first = name_lc.split()[0]
    if first in ROLE_STARTS:
        return False

    # Bad phrase starts (multi-word)
    BAD_STARTS = [
        'associate editor', 'about ', 'aaaj ', 'aaea ', 'journal article',
        'thesis (', 'book chapter', 'newspaper article', 'conference paper',
        'to learn more', 'for more info', 'always active',
        'confirm my choices', 'choose your location', 'annual meeting',
        'best paper', 'back issues', 'contact information',
        'committees ', 'copyright ', 'citescore', 'speed/acceptance',
        'abstracted/indexed', 'featured articles', 'firstview',
        'join aom', 'quick links', 'open this', 'more from this',
        'next page', 'aaaj hall', 'aaea homepage', 'asian history',
        'all fields', 'author name', 'american psychological association',
    ]
    for bs in BAD_STARTS:
        if name_lc.startswith(bs):
            return False

    # Known bad exact names (accumulated from all cleaning passes)
    KNOWN_BAD = {
        # Navigation
        'information','authors','partners','literature','resources','help',
        'contact','services','features','news','events','links','subjects',
        'elements','search','menu','navigation','subscribe','science',
        'studies','online','letters','products','english','our team',
        'flip it open','cambridge open equity initiative','rss feed',
        'ethical standards','support videos','sponsorship','posters',
        'peer review faqs','journals (cont.)','partners (cont.)',
        'cambridge higher education','boydell & brewer','anthem press',
        'unisa press','royal economic society',
        # AEA navigation
        'aer: insights','journal alerts','journal metadata',
        'contact the aea','journals career network',
        'more from this journal','next page','facebook page',
        'annual meeting','best paper awards','back issues',
        'committees','contact information','about aea',
        'american economic review','journal of economic literature',
        'journal of economic perspectives','aea papers and proceedings',
        # Database/index
        'human resources abstracts','abdc: journal quality list',
        'historical abstracts','worldwide political science abstracts',
        'current index to journals in education',
        'international abstracts of human resources',
        'business periodicals index','accounting & tax periodicals (proquest)',
        'abi/inform complete','ebsco: communication abstracts',
        # AAAJ
        'aaaj hall of fame awards','aaaj special themes information',
        'accounting, auditing & accountability journal',
        # Misc navigation
        'this journal','journal list menu','browse free sample issue',
        'taylor and francis group facebook page','discriminant analysis, high-dimensional statistics',
        'cambridge prisms','branded hubs','partner resources',
        'privacy notice','recommend to library','legal information',
        'legal notices','modern slavery statement',
        'cambridge law reports collection','cambridge library collection',
        'hemingway letters','stahl online','all journal subjects',
        'language and linguistics','life sciences',
        'oxford languages','subjects (e-k)','subjects (p-z)',
        'subjects (l-o)','subjects (a-d)','film, media, mass communication',
        'nutrition','berkeley','boston','cambridge','iimb',
        # Cities (ambiguous but appear only as nav)
        'paris','seoul','beijing','shanghai','dubai','moscow',
        'sydney','melbourne','toronto',
        # Country dropdown remnants not caught by earlier passes
        'brunei','cambodia','christmas island','caribbean netherlands',
        'viet nam','saint helena','saint lucia','solomon islands',
        'armenia','azerbaijan','barbados','benin','bhutan','kuwait',
        'liechtenstein','sudan','togo','tuvalu','yemen','south korea',
        'south sudan','virgin islands','western sahara',
        'laos','tajikistan','vanuatu','congo (brazzaville)',
        'choose your location',
        # Round 5: singletons and multi-word junk
        'the', 'cnpiec', 'econis', 'trending', 'philpapers',
        'privacy', 'usage', 'review', 'article', 'ongoing', 'contents',
        'series', 'libel', 'religion', 'archaeology', 'drama', 'individual',
        'societies and partnerships', 'resources for discovery',
        'mathematical reviews', 'style guide', 'original article',
        'latest articles', 'this feature is available to subscribers only',
    }
    if name_lc in KNOWN_BAD:
        return False

    # Round 5: all-lowercase single word = never a person name
    if len(name.split()) == 1 and name_lc.isalpha() and name_lc == name:
        return False
    # Round 5: semicolons, long colons, sentence-like article titles
    if ';' in name:
        return False
    if ':' in name and len(name) > 40:
        return False
    if _re.match(r'^(The|An|A)\s+[a-z]', name) and len(name) > 20:
        return False
    # Round 6: hashtag entries
    if name and name[0] == '#':
        return False
    # Round 6: any colon in short name = metadata label
    if ':' in name and len(name.split()) <= 3:
        return False
    # Round 6: very long names (>40 chars, 6+ words) = article titles
    if len(name) > 40 and len(name.split()) >= 6:
        return False
    # Round 6: ALL CAPS > 3 chars = org names
    if len(name) > 3 and name == name.upper() and name.replace(' ', '').isalpha():
        return False

    # Journal-as-person: name AND institution both look like journal names
    JOURNAL_WORDS = _re.compile(r'\b(journal|review|annals|quarterly|bulletin|proceedings)\b')
    if JOURNAL_WORDS.search(name_lc) and JOURNAL_WORDS.search(inst.lower()):
        if _re.search(r'\bof\b|\band\b|\bthe\b', name_lc):
            return False

    # Navigation without institution heuristics
    if not inst:
        words = name.split()
        words_lc = set(w.lower() for w in words)
        PREPOSITIONS = {'van','de','der','den','von','la','le','el','al',
                        'bin','bint','abu','do','da','di','du','del','dos'}
        GENERIC_SINGLES = {
            'information','authors','partners','literature','resources',
            'help','contact','services','features','news','events',
            'links','subjects','elements','search','menu','subscribe',
            'letters','products','english','nutrition','physics',
        }
        if len(words) == 1 and name_lc in GENERIC_SINGLES:
            return False
        if words_lc & {'and','&','or'} and len(words) >= 3:
            return False
        if len(words) >= 2:
            rest = words[1:]
            rest_lower = all(w and w[0].islower() for w in rest)
            if rest_lower:
                non_prep = [w for w in rest if w.lower() not in PREPOSITIONS]
                if len(non_prep) >= 1:
                    return False
        # All-title-case + no institution: check last word
        NON_PERSON_SUFFIXES = {
            'studies','sciences','engineering','humanities','press',
            'society','institute','foundation','association','committee',
            'council','education','faqs','standards','guidelines','videos',
            'posters','sponsorship','collections','publications',
            'conference','workshop','records','reports','bulletin',
            'digest','abstracts','cont','brewer','homepage',
        }
        last = _re.sub(r'[().,]', '', words[-1]).lower() if words else ''
        if last in NON_PERSON_SUFFIXES:
            return False

    return True


def _clean_member_name(name):
    """Strip title prefixes like '(Dr) ' from person names."""
    name = (name or '').strip()
    cleaned = _re.sub(r'^\((Dr\.?|Prof\.?|Associate|Professor|Mr\.?|Mrs\.?|Ms\.?|Sir|Lord)\)\s+', '', name, flags=_re.IGNORECASE)
    return cleaned


compact_boards = []
if boards_data:
    for bj in boards_data["journals"]:
        compact_boards.append({
            "t": bj["title"],
            "is": bj["issn"],
            "b": [{"n": _clean_member_name(m["name"]), "r": m["role"], "i": m.get("institution_canonical", m.get("institution")), "d": m.get("department"), "k": m.get("keywords"),
                   "aau": m.get("aau_member", m.get("aau", False)),
                   "oai": m.get("openalex_author_id"), "sh": m.get("scholar_h_index"), "scb": m.get("scholar_cited_by_count"),
                   "sw": m.get("scholar_works_count"), "st": m.get("scholar_topics"), "smc": m.get("scholar_match_confidence"),
                   "it": m.get("institution_tier"),
                   "oi": m.get("scholar_orcid"),
                   "oci": m.get("orcid_current_institution"),
                   "occ": m.get("orcid_current_country"),
                   "orj": m.get("orcid_review_journals"),
                   "oer": m.get("orcid_editorial_roles"),
                   "oph": m.get("orcid_phd_institution"),
                   "ophy": m.get("orcid_phd_year"),
                   "odi": m.get("orcid_distinctions"),
                   "ofu": m.get("orcid_fundings"),
                   "omb": m.get("orcid_memberships"),
                   "okw": m.get("orcid_keywords"),
                   "oxi": m.get("orcid_external_ids")}
                  for m in bj["board"]
                  if _is_valid_member(m.get("name",""),
                                      m.get("institution_canonical") or m.get("institution",""))]
        })

# Load job market data if available
JM_PATH = os.path.join(DIR, "job_market_compact.json")
jm_data = None
if os.path.exists(JM_PATH):
    with open(JM_PATH, encoding="utf-8") as f:
        jm_data = json.load(f)

# Load geographic power data if available
GEO_PATH = os.path.join(DIR, "geo_compact.json")
geo_data = None
if os.path.exists(GEO_PATH):
    with open(GEO_PATH, encoding="utf-8") as f:
        geo_data = json.load(f)
    geo_data = _attach_external_ipeds_to_geo(geo_data)

# Load faculty workload data if available
FAC_PATH = os.path.join(DIR, "faculty_compact.json")
fac_data = None
if os.path.exists(FAC_PATH):
    with open(FAC_PATH, encoding="utf-8") as f:
        fac_data = json.load(f)

# Load cross-analysis data if available
XA_PATH = os.path.join(DIR, "cross_analysis_compact.json")
xa_data = None
if os.path.exists(XA_PATH):
    with open(XA_PATH, encoding="utf-8") as f:
        xa_data = json.load(f)

# Load probe findings data if available
PROBE_PATH = os.path.join(DIR, "probes_compact.json")
probe_data = None
if os.path.exists(PROBE_PATH):
    with open(PROBE_PATH, encoding="utf-8") as f:
        probe_data = json.load(f)

# Load underdog compact data for dashboard views
U3_PATH = os.path.join(DIR, "u3_compact.json")
u3_data = None
if os.path.exists(U3_PATH):
    with open(U3_PATH, encoding="utf-8") as f:
        u3_data = json.load(f)

UX_PATH = os.path.join(DIR, "underdog_extended_compact.json")
ux_data = None
if os.path.exists(UX_PATH):
    with open(UX_PATH, encoding="utf-8") as f:
        ux_data = json.load(f)

AIP_PATH = os.path.join(DIR, "ai_policy_compact.json")
aip_data = None
if os.path.exists(AIP_PATH):
    with open(AIP_PATH, encoding="utf-8") as f:
        aip_data = json.load(f)

PRED_PATH = os.path.join(DIR, "predictions_compact.json")
pred_data = None
if os.path.exists(PRED_PATH):
    with open(PRED_PATH, encoding="utf-8") as f:
        pred_data = json.load(f)

data_json = json.dumps({
    "j": journals,
    "r": removed,
    "fc": raw["for_codes"],
    "m": raw["metadata"],
    "eb": compact_boards,
    "jm": jm_data,
    "geo": geo_data,
    "fac": fac_data,
    "xa": xa_data
}, separators=(",", ":"))

# Write HTML using plain string concatenation — NO f-strings for JS content
parts = []

parts.append('''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>The Game</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,600;0,700;1,400&family=DM+Sans:ital,wght@0,400;0,500;0,600;0,700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<script src="https://d3js.org/d3.v7.min.js"></script>
<script src="https://unpkg.com/topojson-client@3"></script>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --sand:#f5f2eb;--cream:#faf8f4;--warm-white:#fefdfb;
  --dust:#d4cfc3;--stone:#b8b0a2;--muted:#8a8578;
  --charcoal:#2c2c2c;--ink:#1a1815;--brown:#5c4a3d;
  --rust:#a65d3f;--rust-light:#c4825f;--rust-faint:rgba(166,93,63,.08);
  --sage:#7d8471;--sage-light:#a3ab96;--sage-faint:rgba(125,132,113,.1);
  --ocean:#3d6b8a;
  --umber:#4a3f35;
  --tier-astar:#8b5e3c;--tier-a:#a67c52;--tier-b:#7d8471;--tier-c:#9e9688;
  --q1:#5a7247;--q2:#8a7d3e;--q3:#a6653f;--q4:#8c4a4a;
  --up:#5a7247;--down:#8c4a4a;--new:#3d6b8a;--neutral:#8a8578;
  --font-display:'Cormorant Garamond',Georgia,serif;
  --font-body:'DM Sans','Segoe UI',sans-serif;
  --font-mono:'JetBrains Mono',Consolas,monospace;
  --shadow-sm:0 1px 3px rgba(26,24,21,.06);
  --shadow-md:0 4px 12px rgba(26,24,21,.08);
  --shadow-lg:0 8px 24px rgba(26,24,21,.12);
  --radius:6px;--radius-lg:10px;
}
html{font-size:15px;-webkit-font-smoothing:antialiased}
body{font-family:var(--font-body);color:var(--charcoal);background:var(--sand);min-height:100vh;display:flex}
h1,h2,h3,h4{font-family:var(--font-display);font-weight:600;color:var(--ink)}

.sidebar{
  width:260px;min-height:100vh;background:var(--umber);color:var(--dust);
  padding:28px 20px;display:flex;flex-direction:column;gap:24px;
  position:fixed;left:0;top:0;bottom:0;overflow-y:auto;z-index:10;
}
.sidebar h1{color:var(--cream);font-size:1.4rem;line-height:1.2;letter-spacing:-.01em}
.sidebar .subtitle{font-size:.75rem;color:var(--stone);margin-top:4px;font-family:var(--font-mono);text-transform:uppercase;letter-spacing:.08em}
.sidebar label{font-size:.7rem;text-transform:uppercase;letter-spacing:.1em;color:var(--stone);margin-bottom:4px;display:block}
.sidebar select{
  width:100%;padding:8px 10px;border:1px solid rgba(255,255,255,.12);border-radius:var(--radius);
  background:rgba(255,255,255,.06);color:var(--cream);font-family:var(--font-body);font-size:.85rem;
  cursor:pointer;appearance:none;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1l5 5 5-5' stroke='%23b8b0a2' fill='none' stroke-width='1.5'/%3E%3C/svg%3E");
  background-repeat:no-repeat;background-position:right 10px center;
}
.sidebar select:focus{outline:none;border-color:var(--rust-light)}
.sidebar select option{background:var(--umber);color:var(--cream)}
.nav{display:flex;flex-direction:column;gap:3px;margin-top:4px}
.nav-btn{
  padding:10px 14px;border:none;border-radius:var(--radius);cursor:pointer;
  font-family:var(--font-body);font-size:.82rem;font-weight:500;
  text-align:left;color:var(--stone);background:transparent;transition:all .15s;
  display:flex;align-items:center;gap:10px;
}
.nav-btn:hover{background:rgba(255,255,255,.06);color:var(--cream)}
.nav-btn.active{background:var(--rust);color:var(--warm-white)}
.nav-btn .icon{font-size:1rem;width:20px;text-align:center;opacity:.7}
.nav-btn.active .icon{opacity:1}
.sidebar .field-stats{
  margin-top:auto;padding-top:16px;border-top:1px solid rgba(255,255,255,.08);
  font-size:.72rem;color:var(--stone);line-height:1.7;font-family:var(--font-mono);
}
.sidebar .field-stats span{color:var(--cream);font-weight:500}

.main{margin-left:260px;flex:1;padding:32px 36px;max-width:1200px}
.view{display:none}
.view.active{display:block}
.view-header{margin-bottom:28px}
.view-header h2{font-size:1.8rem;color:var(--ink);letter-spacing:-.02em}
.view-header .desc{color:var(--muted);font-size:.85rem;margin-top:6px;max-width:680px;line-height:1.5}

.stat-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:14px;margin-bottom:28px}
.stat-card{
  background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);
  padding:16px 18px;box-shadow:var(--shadow-sm);
}
.stat-card .label{font-size:.68rem;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);margin-bottom:6px;font-family:var(--font-mono)}
.stat-card .value{font-family:var(--font-display);font-size:1.6rem;font-weight:700;color:var(--ink)}
.stat-card .sub{font-size:.72rem;color:var(--muted);margin-top:2px}
.stat-card.accent{border-left:3px solid var(--rust)}
.stat-card.sage-accent{border-left:3px solid var(--sage)}

.table-wrap{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);overflow:hidden;box-shadow:var(--shadow-sm);margin-bottom:24px}
.table-title{padding:14px 18px 10px;font-family:var(--font-display);font-size:1.1rem;font-weight:600;color:var(--ink);border-bottom:1px solid var(--dust)}
.table-title .count{font-family:var(--font-mono);font-size:.72rem;color:var(--muted);margin-left:8px;font-weight:400}
table{width:100%;border-collapse:collapse;font-size:.8rem}
thead{background:var(--cream)}
th{padding:10px 14px;text-align:left;font-weight:600;font-size:.7rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);border-bottom:1px solid var(--dust);white-space:nowrap}
td{padding:9px 14px;border-bottom:1px solid rgba(212,207,195,.4)}
tr:last-child td{border-bottom:none}
tr:hover{background:var(--rust-faint)}
td.journal-name{font-weight:500;max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
td.mono{font-family:var(--font-mono);font-size:.78rem}
td.num{text-align:right;font-family:var(--font-mono);font-size:.78rem}
table.sortable thead th{cursor:pointer;user-select:none;position:relative}
table.sortable thead th.sort-asc::after{content:' \u25B2';font-size:.6em;opacity:.7}
table.sortable thead th.sort-desc::after{content:' \u25BC';font-size:.6em;opacity:.7}
table.sortable thead th:hover{background:rgba(0,0,0,.03)}
.table-filter{width:100%;padding:6px 10px;border:1px solid var(--dust);border-radius:var(--radius);font-family:var(--font-body);font-size:.78rem;background:var(--warm-white);color:var(--charcoal);margin-bottom:6px}
.table-filter::placeholder{color:var(--stone)}
.tag{display:inline-block;padding:2px 8px;border-radius:3px;font-size:.7rem;font-weight:500;font-family:var(--font-mono)}
.tag-astar{background:rgba(139,94,60,.12);color:var(--tier-astar)}
.tag-a{background:rgba(166,124,82,.1);color:var(--tier-a)}
.tag-b{background:var(--sage-faint);color:var(--sage)}
.tag-c{background:rgba(158,150,136,.12);color:var(--tier-c)}
.tag-removed{background:rgba(140,74,74,.1);color:var(--q4)}
.tag-up{background:rgba(90,114,71,.1);color:var(--up)}
.tag-down{background:rgba(140,74,74,.1);color:var(--down)}
.tag-new{background:rgba(61,107,138,.1);color:var(--new)}
.tag-sjr{background:rgba(166,93,63,.1);color:var(--rust)}

.heatmap-grid{display:grid;gap:2px;margin-bottom:24px}
.heatmap-cell{
  padding:10px 8px;text-align:center;font-family:var(--font-mono);font-size:.78rem;
  border-radius:3px;cursor:default;transition:transform .1s;position:relative;
}
.heatmap-cell:hover{transform:scale(1.05);z-index:2}
.heatmap-cell .cell-count{font-weight:600;font-size:.95rem}
.heatmap-cell .cell-label{font-size:.6rem;opacity:.7;margin-top:2px}
.heatmap-header{font-weight:600;font-size:.7rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);display:flex;align-items:center;justify-content:center}

.scatter-container{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:20px;box-shadow:var(--shadow-sm);margin-bottom:24px;position:relative}
.scatter-container h3{font-size:1.1rem;margin-bottom:16px}
.scatter-svg{width:100%;overflow:visible}
.scatter-dot{cursor:pointer;transition:r .15s}
.scatter-dot:hover{r:7}
.scatter-tooltip{
  position:absolute;background:var(--ink);color:var(--cream);padding:10px 14px;
  border-radius:var(--radius);font-size:.78rem;pointer-events:none;z-index:100;
  box-shadow:var(--shadow-lg);max-width:320px;line-height:1.5;display:none;
  font-family:var(--font-body);
}
.scatter-tooltip .tt-title{font-weight:600;font-size:.85rem;margin-bottom:4px}
.scatter-tooltip .tt-row{display:flex;justify-content:space-between;gap:16px}
.scatter-tooltip .tt-label{color:var(--stone)}
.scatter-tooltip .tt-value{font-family:var(--font-mono);color:var(--cream)}
.zone-label{font-family:var(--font-mono);font-size:.6rem;text-transform:uppercase;letter-spacing:.08em;fill:var(--muted);opacity:.5}

.portfolio-input{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:20px;margin-bottom:24px;box-shadow:var(--shadow-sm)}
.portfolio-input textarea{
  width:100%;min-height:90px;padding:12px;border:1px solid var(--dust);border-radius:var(--radius);
  font-family:var(--font-body);font-size:.85rem;resize:vertical;background:var(--cream);color:var(--charcoal);
}
.portfolio-input textarea:focus{outline:none;border-color:var(--rust-light)}
.portfolio-input .pi-help{font-size:.72rem;color:var(--muted);margin-top:8px;line-height:1.5}
.portfolio-input button{
  margin-top:12px;padding:10px 24px;background:var(--rust);color:var(--warm-white);border:none;
  border-radius:var(--radius);font-family:var(--font-body);font-size:.82rem;font-weight:600;
  cursor:pointer;transition:background .15s;
}
.portfolio-input button:hover{background:var(--rust-light)}
.portfolio-summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin-bottom:24px}
.whatif-section{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:20px;box-shadow:var(--shadow-sm);margin-bottom:24px}
.whatif-section h3{font-size:1.1rem;margin-bottom:14px}
.whatif-item{display:flex;align-items:baseline;gap:8px;padding:8px 0;border-bottom:1px solid rgba(212,207,195,.3);font-size:.82rem}
.whatif-item:last-child{border-bottom:none}
.whatif-item .arrow{color:var(--up);font-weight:700}
.whatif-item .journal{font-weight:600}
.whatif-item .gain{font-family:var(--font-mono);color:var(--rust);font-weight:600}

.section-head{font-size:.72rem;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);font-family:var(--font-mono);margin:28px 0 12px;padding-bottom:6px;border-bottom:1px solid var(--dust)}

td.journal-name{cursor:pointer;transition:color .15s}
td.journal-name:hover{color:var(--rust)}

.modal-overlay{position:fixed;inset:0;background:rgba(26,24,21,.55);z-index:100;display:none;align-items:center;justify-content:center;backdrop-filter:blur(2px)}
.modal-overlay.active{display:flex}
.modal-card{background:var(--warm-white);border-radius:var(--radius-lg);box-shadow:var(--shadow-lg);max-width:720px;width:92%;max-height:85vh;overflow-y:auto;padding:28px 32px;position:relative}
.modal-header{display:flex;align-items:flex-start;gap:10px;margin-bottom:14px}
.modal-header h2{font-family:var(--font-display);font-size:1.45rem;flex:1;line-height:1.25}
.modal-close{background:none;border:none;font-size:1.5rem;color:var(--muted);cursor:pointer;padding:0 4px;line-height:1}
.modal-close:hover{color:var(--ink)}
.modal-meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:18px;font-size:.82rem;color:var(--muted)}
.modal-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:20px}
.modal-field{padding:10px 14px;background:var(--cream);border-radius:var(--radius);font-size:.8rem}
.modal-field .mf-label{font-size:.65rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:3px}
.modal-field .mf-value{font-weight:600;color:var(--ink);font-family:var(--font-mono);font-size:.9rem}
.modal-full{grid-column:1/-1}

.badge{display:inline-block;padding:3px 10px;border-radius:3px;font-size:.68rem;font-weight:600;font-family:var(--font-mono);letter-spacing:.03em}
.badge-ft50{background:rgba(166,93,63,.15);color:var(--rust)}
.badge-utd24{background:rgba(61,107,138,.12);color:var(--new)}
.badge-abs{background:rgba(125,132,113,.12);color:var(--sage)}

.search-wrap{position:relative}
.search-input{width:100%;padding:8px 10px;border:1px solid rgba(255,255,255,.12);border-radius:var(--radius);background:rgba(255,255,255,.06);color:var(--cream);font-family:var(--font-body);font-size:.82rem}
.search-input:focus{outline:none;border-color:var(--rust-light)}
.search-input::placeholder{color:var(--stone)}
.search-results{position:absolute;top:100%;left:0;right:0;background:var(--umber);border:1px solid rgba(255,255,255,.15);border-top:none;border-radius:0 0 var(--radius) var(--radius);max-height:340px;overflow-y:auto;z-index:20;display:none}
.search-results.active{display:block}
.search-item{padding:8px 12px;cursor:pointer;font-size:.8rem;color:var(--dust);border-bottom:1px solid rgba(255,255,255,.06);display:flex;align-items:center;gap:8px}
.search-item:hover,.search-item.focused{background:rgba(255,255,255,.08);color:var(--cream)}
.search-item .si-title{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.search-item .si-meta{font-family:var(--font-mono);font-size:.68rem;color:var(--stone);white-space:nowrap}

.bookmark-btn{background:none;border:none;font-size:1.2rem;color:var(--dust);cursor:pointer;padding:2px;line-height:1;transition:color .15s}
.bookmark-btn:hover{color:var(--rust-light)}
.bookmark-btn.active{color:var(--rust)}
.bm-section{font-size:.72rem;color:var(--stone);padding-top:10px;border-top:1px solid rgba(255,255,255,.08)}
.bm-section h4{font-size:.68rem;text-transform:uppercase;letter-spacing:.1em;color:var(--stone);margin-bottom:6px;font-family:var(--font-mono)}
.bm-item{padding:3px 0;cursor:pointer;color:var(--dust);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.72rem}
.bm-item:hover{color:var(--cream)}

.nav-sep{height:1px;background:rgba(255,255,255,.08);margin:6px 0}

.signal{display:inline-flex;align-items:center;gap:5px;padding:3px 10px;border-radius:3px;font-size:.7rem;font-weight:600;font-family:var(--font-mono)}
.signal-rs{background:rgba(90,114,71,.15);color:var(--up)}
.signal-ri{background:rgba(90,114,71,.08);color:var(--sage)}
.signal-ns{background:rgba(61,107,138,.12);color:var(--new)}
.signal-pw{background:rgba(166,93,63,.1);color:var(--rust)}

.dd-search-wrap{max-width:420px;position:relative;margin-bottom:24px}
.dd-search{width:100%;padding:12px 16px;border:1px solid var(--dust);border-radius:var(--radius);font-family:var(--font-body);font-size:.9rem;background:var(--warm-white);color:var(--charcoal)}
.dd-search:focus{outline:none;border-color:var(--rust-light)}
.dd-results{position:absolute;top:100%;left:0;right:0;background:var(--warm-white);border:1px solid var(--dust);border-top:none;border-radius:0 0 var(--radius) var(--radius);max-height:300px;overflow-y:auto;z-index:20;display:none;box-shadow:var(--shadow-md)}
.dd-results.active{display:block}
.dd-result{padding:10px 16px;cursor:pointer;font-size:.85rem;border-bottom:1px solid rgba(212,207,195,.3)}
.dd-result:hover{background:var(--cream)}
.dd-result:last-child{border-bottom:none}
.comps-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px;margin-top:12px}
.comp-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius);padding:14px;cursor:pointer;transition:border-color .15s}
.comp-card:hover{border-color:var(--rust-light)}
.comp-card .cc-title{font-weight:600;font-size:.85rem;margin-bottom:6px}
.comp-card .cc-meta{font-family:var(--font-mono);font-size:.72rem;color:var(--muted);display:flex;gap:10px;flex-wrap:wrap}

.prestige-filters{display:flex;gap:8px;margin-bottom:20px;flex-wrap:wrap}
.pf-btn{padding:6px 14px;border:1px solid var(--dust);border-radius:var(--radius);background:var(--warm-white);cursor:pointer;font-family:var(--font-body);font-size:.78rem;font-weight:500;color:var(--muted);transition:all .15s}
.pf-btn:hover{border-color:var(--rust-light);color:var(--ink)}
.pf-btn.active{background:var(--rust);color:var(--warm-white);border-color:var(--rust)}

.heatmap-cell{cursor:pointer}
.scatter-dot.pinned{stroke:var(--ink);stroke-width:2}
.scatter-tooltip.pinned{pointer-events:auto;display:block}

.sparkline{display:inline-block;vertical-align:middle}
.sparkline svg{overflow:visible}
.oa-badge{display:inline-block;padding:2px 8px;border-radius:3px;font-size:.68rem;font-weight:600;font-family:var(--font-mono);letter-spacing:.03em}
.oa-gold{background:rgba(180,155,50,.15);color:#8a7520}
.oa-hybrid{background:rgba(100,150,80,.12);color:#5a7247}
.oa-closed{background:rgba(158,150,136,.12);color:var(--muted)}
.trend-badge{display:inline-flex;align-items:center;gap:3px;padding:2px 8px;border-radius:3px;font-size:.68rem;font-weight:600;font-family:var(--font-mono)}
.trend-rising{background:rgba(90,114,71,.12);color:var(--up)}
.trend-declining{background:rgba(140,74,74,.1);color:var(--q4)}
.trend-stable{background:rgba(158,150,136,.1);color:var(--muted)}
.citation-card{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin:12px 0}
.citation-card .cc-item{padding:8px 10px;background:var(--cream);border-radius:var(--radius);text-align:center}
.citation-card .cc-label{font-size:.6rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:2px}
.citation-card .cc-val{font-family:var(--font-mono);font-weight:600;color:var(--ink);font-size:.88rem}
.traj-pills{display:flex;gap:3px;align-items:center}
.traj-pill{padding:2px 6px;border-radius:2px;font-size:.65rem;font-family:var(--font-mono);font-weight:500}
.traj-arrow{color:var(--muted);font-size:.6rem}

.editors-controls{display:flex;gap:14px;align-items:center;margin-bottom:20px;flex-wrap:wrap}
.multi-badge{display:inline-block;padding:2px 7px;border-radius:3px;font-size:.65rem;font-weight:600;font-family:var(--font-mono);background:rgba(166,93,60,.15);color:var(--rust)}
.aau-badge{display:inline-block;padding:2px 7px;border-radius:3px;font-size:.65rem;font-weight:600;font-family:var(--font-mono);background:rgba(184,140,62,.15);color:#b88c3e}
.kw-tag{display:inline-block;padding:1px 6px;margin:1px;background:var(--sand);border-radius:8px;font-size:.68rem;color:var(--charcoal)}
.role-tag{display:inline-block;padding:1px 6px;border-radius:2px;font-size:.62rem;font-weight:500;font-family:var(--font-mono);letter-spacing:.02em}
.role-eic{background:rgba(139,94,60,.12);color:var(--tier-astar)}
.role-se{background:rgba(166,124,82,.1);color:var(--tier-a)}
.role-ae{background:var(--sage-faint);color:var(--sage)}
.role-bm{background:rgba(158,150,136,.12);color:var(--tier-c)}
.role-adv{background:rgba(61,107,138,.12);color:var(--new)}
.board-section{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);margin-bottom:12px;overflow:hidden}
.board-section-header{padding:12px 16px;cursor:pointer;display:flex;align-items:center;gap:10px;font-size:.85rem;font-weight:600;color:var(--ink);user-select:none;transition:background .15s}
.board-section-header:hover{background:var(--cream)}
.board-section-header .chevron{font-size:.7rem;color:var(--muted);transition:transform .2s}
.board-section-header.open .chevron{transform:rotate(90deg)}
.board-section-header .count-badge{font-family:var(--font-mono);font-size:.7rem;color:var(--muted);font-weight:400}
.board-section-body{display:none;border-top:1px solid var(--dust)}
.board-section-body.open{display:block}
.board-member-row{padding:8px 16px;border-bottom:1px solid rgba(212,207,195,.3);font-size:.8rem;display:flex;gap:12px;align-items:baseline}
.board-member-row:last-child{border-bottom:none}
.board-member-row .bm-name{font-weight:500;color:var(--ink);min-width:180px}
.board-member-row .bm-inst{color:var(--muted);font-size:.78rem;flex:1}
.board-member-row .bm-dept{color:var(--stone);font-size:.72rem;font-style:italic}
.editors-grid{display:grid;grid-template-columns:1fr 340px;gap:20px;margin-top:20px}
.editors-sidebar-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);margin-bottom:14px}
.editors-sidebar-card h4{font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:10px}
.sidebar-list-item{padding:5px 0;font-size:.78rem;display:flex;justify-content:space-between;border-bottom:1px solid rgba(212,207,195,.2)}
.sidebar-list-item:last-child{border-bottom:none}
.sidebar-list-item .sl-name{font-weight:500;color:var(--ink)}
.sidebar-list-item .sl-count{font-family:var(--font-mono);color:var(--rust);font-weight:600;font-size:.75rem}
.donut-wrap{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.donut-legend{font-size:.72rem;display:flex;flex-direction:column;gap:3px}
.donut-legend-item{display:flex;align-items:center;gap:6px}
.donut-legend-item .dot{width:8px;height:8px;border-radius:50%}
.net-heatmap{display:inline-block;margin-bottom:24px}
.net-heatmap table{border-collapse:collapse}
.net-heatmap th{padding:3px;font-size:.58rem;font-family:var(--font-mono);color:var(--muted);font-weight:500;text-align:center;min-width:32px;max-width:38px}
.net-heatmap th.row-label{text-align:right;padding-right:6px;min-width:50px;max-width:60px}
.net-heatmap td{width:34px;height:32px;text-align:center;font-family:var(--font-mono);font-size:.68rem;font-weight:600;border-radius:2px;cursor:pointer;transition:transform .1s;position:relative}
.net-heatmap td:hover{transform:scale(1.15);z-index:2}
.net-heatmap td.diag{border:1px solid var(--dust)}
.net-popover{position:fixed;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);box-shadow:var(--shadow-lg);padding:16px;z-index:200;max-width:420px;max-height:320px;overflow-y:auto;font-size:.8rem}
.net-popover h4{font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:8px}
.net-popover .pop-row{display:flex;gap:8px;padding:4px 0;border-bottom:1px solid rgba(212,207,195,.2);align-items:baseline}
.net-popover .pop-row:last-child{border-bottom:none}
.net-popover .pop-name{font-weight:500;min-width:140px}
.net-popover .pop-roles{font-size:.72rem;color:var(--muted)}
.net-popover-close{position:absolute;top:6px;right:10px;background:none;border:none;cursor:pointer;color:var(--muted);font-size:1rem}
.network-controls{display:flex;gap:16px;margin:8px 0 12px 0;font-size:.72rem;align-items:center}
.network-controls label{cursor:pointer;display:flex;align-items:center;gap:4px}
.network-controls input[type="checkbox"]{cursor:pointer}
.scatter-tooltip{z-index:1000;line-height:1.5}
.scatter-legend{display:flex;gap:16px;margin:8px 0;font-size:.72rem;color:var(--charcoal)}
.legend-dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:4px}
.gk-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px;margin-bottom:24px}
.gk-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm)}
.gk-card .gk-name{font-weight:600;font-size:.92rem;color:var(--ink);margin-bottom:2px}
.gk-card .gk-inst{font-size:.76rem;color:var(--muted);margin-bottom:8px}
.gk-card .gk-score{font-family:var(--font-mono);font-size:.68rem;color:var(--rust);margin-bottom:8px}
.gk-card .gk-connections{display:flex;flex-wrap:wrap;gap:6px}
.gk-card .gk-conn{display:inline-flex;align-items:center;gap:4px;padding:3px 8px;background:var(--cream);border-radius:var(--radius);font-size:.72rem}
.gk-card .gk-conn .gk-jname{font-weight:500;color:var(--ink)}
.inst-bar-wrap{margin-bottom:24px}
.inst-bar-row{display:flex;align-items:center;gap:10px;margin-bottom:4px;font-size:.78rem}
.inst-bar-row .ib-name{min-width:200px;max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500;color:var(--ink);text-align:right;cursor:pointer}
.inst-bar-row .ib-name:hover{color:var(--rust)}
.inst-bar-row .ib-bar{height:18px;border-radius:2px;transition:width .3s}
.inst-bar-row .ib-val{font-family:var(--font-mono);font-size:.72rem;color:var(--muted);min-width:36px}
.inst-detail-pop{position:fixed;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);box-shadow:var(--shadow-lg);padding:16px;z-index:200;max-width:480px;max-height:400px;overflow-y:auto;font-size:.8rem}
.network-grid{display:grid;grid-template-columns:1fr 360px;gap:20px;margin-top:4px}
.tier-badge{display:inline-block;padding:1px 6px;border-radius:2px;font-size:.6rem;font-weight:600;font-family:var(--font-mono);letter-spacing:.03em;margin-left:6px;vertical-align:middle}
.tb-r1elite{background:rgba(100,30,30,.14);color:#7a1c1c;font-weight:700}
.tb-r1{background:rgba(166,93,60,.12);color:var(--rust)}
.tb-elite{background:rgba(61,107,138,.14);color:var(--new)}
.tb-r2{background:rgba(90,114,71,.12);color:var(--sage)}
.tier-power-section{margin-bottom:28px}
.tier-power-section .section-head{font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:12px;font-weight:500}
.tier-stacked-bar{height:32px;display:flex;border-radius:var(--radius);overflow:hidden;margin-bottom:6px}
.tier-stacked-bar div{height:100%;display:flex;align-items:center;justify-content:center;font-family:var(--font-mono);font-size:.65rem;font-weight:600;color:var(--warm-white);transition:width .4s}
.tier-legend{display:flex;gap:16px;margin-bottom:16px;flex-wrap:wrap}
.tier-legend-item{display:flex;align-items:center;gap:5px;font-size:.72rem}
.tier-legend-item .tl-dot{width:10px;height:10px;border-radius:2px}
.tier-role-chart{margin-bottom:20px}
.tier-role-row{display:flex;align-items:center;gap:10px;margin-bottom:6px}
.tier-role-row .trr-label{font-family:var(--font-mono);font-size:.68rem;font-weight:500;min-width:28px;color:var(--charcoal)}
.tier-role-row .trr-bars{flex:1;display:flex;height:22px;border-radius:2px;overflow:hidden}
.tier-role-row .trr-bars div{height:100%;display:flex;align-items:center;justify-content:center;font-size:.58rem;font-family:var(--font-mono);font-weight:600;color:var(--warm-white)}
.openness-table{width:100%;border-collapse:collapse;font-size:.78rem}
.openness-table th{text-align:left;padding:6px 10px;font-size:.65rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-family:var(--font-mono);border-bottom:2px solid var(--dust)}
.openness-table td{padding:6px 10px;border-bottom:1px solid rgba(212,207,195,.2)}
.openness-table tr:hover{background:var(--cream)}
.openness-table .ot-journal{font-weight:500;color:var(--ink);cursor:pointer}
.openness-table .ot-journal:hover{color:var(--rust)}
.openness-table .ot-bar{width:100px;height:14px;background:var(--cream);border-radius:2px;overflow:hidden;display:inline-block;vertical-align:middle}
.openness-table .ot-bar div{height:100%;border-radius:2px}
.openness-detail-pop{position:fixed;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);box-shadow:var(--shadow-lg);padding:16px;z-index:200;max-width:500px;max-height:400px;overflow-y:auto;font-size:.8rem}
.jm-grid{display:grid;grid-template-columns:1fr 360px;gap:20px}
.jm-demand-row{display:flex;align-items:center;gap:10px;margin-bottom:5px;font-size:.78rem}
.jm-demand-row .jm-year{font-family:var(--font-mono);font-size:.7rem;color:var(--muted);min-width:70px;text-align:right}
.jm-demand-row .jm-bar-wrap{flex:1;display:flex;height:22px;border-radius:2px;overflow:hidden;background:var(--cream)}
.jm-demand-row .jm-bar-wrap div{height:100%;display:flex;align-items:center;justify-content:center;font-size:.54rem;font-family:var(--font-mono);font-weight:600;color:var(--warm-white);min-width:0}
.jm-demand-row .jm-total{font-family:var(--font-mono);font-size:.72rem;color:var(--charcoal);min-width:36px;font-weight:600}
.jm-salary-table{width:100%;border-collapse:collapse;font-size:.78rem}
.jm-salary-table th{text-align:left;padding:6px 10px;font-size:.65rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-family:var(--font-mono);border-bottom:2px solid var(--dust)}
.jm-salary-table td{padding:5px 10px;border-bottom:1px solid rgba(212,207,195,.2);font-family:var(--font-mono);font-size:.74rem}
.jm-salary-table tr:hover{background:var(--cream)}
.jm-power-table{width:100%;border-collapse:collapse;font-size:.78rem}
.jm-power-table th{text-align:left;padding:6px 10px;font-size:.65rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-family:var(--font-mono);border-bottom:2px solid var(--dust)}
.jm-power-table td{padding:5px 10px;border-bottom:1px solid rgba(212,207,195,.2)}
.jm-power-table tr:hover{background:var(--cream)}
.jm-power-table tr.jm-boise{background:rgba(90,114,71,.06);border-left:3px solid var(--sage)}
.jm-pipeline-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);margin-bottom:16px}
.jm-pipeline-card h4{font-size:.78rem;font-family:var(--font-display);font-weight:600;color:var(--ink);margin-bottom:10px}
.jm-pipe-row{display:flex;align-items:center;gap:8px;padding:4px 0;border-bottom:1px solid rgba(212,207,195,.15);font-size:.74rem}
.jm-pipe-row:last-child{border-bottom:none}
.jm-pipe-row .jm-pipe-name{flex:1;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--ink)}
.jm-pipe-row .jm-pipe-count{font-family:var(--font-mono);font-size:.72rem;color:var(--charcoal);font-weight:600;min-width:24px;text-align:right}
.jm-pipe-row .jm-pipe-bs{font-size:.58rem;font-family:var(--font-mono);padding:1px 4px;border-radius:2px;background:rgba(61,107,138,.08);color:var(--new)}
.jm-boise-card{background:rgba(90,114,71,.04);border:1px solid rgba(90,114,71,.2);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);margin-bottom:16px}
.jm-boise-card h4{font-size:.78rem;font-family:var(--font-display);font-weight:600;color:var(--sage);margin-bottom:10px}
.jm-insight{background:rgba(166,93,63,.04);border-left:3px solid var(--rust-light);padding:10px 14px;border-radius:0 var(--radius) var(--radius) 0;font-size:.78rem;font-style:italic;color:var(--brown);margin-bottom:16px;line-height:1.5}
.jm-hire-badge{font-size:.58rem;background:rgba(90,114,71,.1);color:var(--sage);padding:1px 4px;border-radius:2px;font-family:var(--font-mono);font-weight:600;margin-left:4px}
.jm-orient-bar{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.jm-orient-bar .jm-orient-label{font-family:var(--font-mono);font-size:.68rem;color:var(--muted);min-width:70px;text-align:right}
.jm-orient-bar .jm-orient-fill{height:22px;border-radius:2px;display:flex;align-items:center;padding-left:8px;font-family:var(--font-mono);font-size:.68rem;font-weight:600;color:var(--warm-white)}
.jm-orient-bar .jm-orient-meta{font-size:.68rem;color:var(--muted);font-family:var(--font-mono);margin-left:6px}
.jm-sparkline{display:inline-block;vertical-align:middle;margin-left:6px}
.jm-jf-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);margin-bottom:16px}
.jm-jf-card h4{font-size:.78rem;font-family:var(--font-display);font-weight:600;color:var(--ink);margin-bottom:10px}
.jm-jf-row{display:flex;gap:6px;padding:3px 0;font-size:.72rem;border-bottom:1px solid rgba(212,207,195,.1)}
.jm-jf-row .jm-jf-name{font-weight:600;min-width:50px;font-family:var(--font-mono);color:var(--ink)}
.jm-jf-row .jm-jf-fields{color:var(--muted)}
/* ── Geographic Power Map (D3) ── */
.geo-grid{display:grid;grid-template-columns:1fr 320px;gap:20px}
.geo-map-wrap{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:12px;box-shadow:var(--shadow-sm);margin-bottom:20px;overflow:hidden;position:relative}
.geo-map-controls{display:flex;gap:8px;align-items:center;margin-bottom:10px;flex-wrap:wrap}
.geo-map-controls button{padding:4px 12px;font-size:.7rem;font-family:var(--font-mono);border:1px solid var(--dust);border-radius:3px;background:var(--cream);color:var(--charcoal);cursor:pointer;transition:all .15s}
.geo-map-controls button.active{background:var(--rust);color:var(--warm-white);border-color:var(--rust)}
.geo-map-controls button:hover:not(.active){border-color:var(--rust-light)}
.geo-map-controls select{padding:4px 8px;font-size:.7rem;font-family:var(--font-mono);border:1px solid var(--dust);border-radius:3px;background:var(--cream);color:var(--charcoal)}
.geo-map-svg{width:100%;height:auto;background:var(--cream)}
.geo-map-svg .state-path{fill:var(--sand);stroke:var(--dust);stroke-width:.5;transition:fill .15s}
.geo-map-svg .state-path:hover{fill:rgba(166,93,63,.1)}
.geo-map-svg .country-path{fill:var(--sand);stroke:var(--dust);stroke-width:.3}
.geo-map-svg .marker{cursor:pointer;transition:opacity .15s}
.geo-map-svg .marker circle.marker-bg{stroke:var(--warm-white);stroke-width:1.5}
.geo-map-svg .marker:hover circle.marker-bg{stroke:var(--ink);stroke-width:2}
.geo-map-svg .marker text{font-family:var(--font-mono);font-size:7px;fill:var(--charcoal);pointer-events:none;text-anchor:middle}
.geo-tooltip{position:fixed;background:var(--ink);color:var(--cream);padding:10px 14px;border-radius:var(--radius);font-size:.72rem;line-height:1.5;pointer-events:none;z-index:9999;max-width:280px;box-shadow:0 4px 16px rgba(0,0,0,.3);display:none}
.geo-tooltip .gt-name{font-family:var(--font-display);font-size:.88rem;font-weight:600;margin-bottom:4px}
.geo-tooltip .gt-loc{color:var(--stone);font-size:.66rem;margin-bottom:6px}
.geo-tooltip .gt-sep{border-top:1px solid rgba(255,255,255,.15);margin:6px 0}
.geo-tooltip .gt-row{display:flex;justify-content:space-between;gap:12px}
.geo-tooltip .gt-label{color:var(--stone)}
.geo-tooltip .gt-val{font-family:var(--font-mono);font-weight:600}
.geo-detail-panel{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);margin-bottom:16px;display:none}
.geo-detail-panel.active{display:block}
.geo-detail-panel h4{font-size:.88rem;font-family:var(--font-display);font-weight:600;color:var(--ink);margin-bottom:8px}
.geo-detail-panel .gdp-loc{font-size:.7rem;color:var(--muted);margin-bottom:10px}
.geo-detail-panel .gdp-stats{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:12px}
.geo-detail-panel .gdp-stat{font-size:.7rem}
.geo-detail-panel .gdp-stat .gdp-label{color:var(--muted);font-size:.62rem;text-transform:uppercase;letter-spacing:.04em}
.geo-detail-panel .gdp-stat .gdp-val{font-family:var(--font-mono);font-weight:600;color:var(--ink)}
.geo-detail-panel .gdp-sparkline{margin:8px 0}
.geo-detail-panel .gdp-areas{margin:8px 0}
.geo-detail-panel .gdp-board-list{font-size:.68rem;margin-top:8px;max-height:150px;overflow-y:auto}
.geo-detail-panel .gdp-board-item{padding:3px 0;border-bottom:1px solid rgba(212,207,195,.1);display:flex;justify-content:space-between}
.geo-detail-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);margin-bottom:16px}
.geo-detail-card h4{font-size:.78rem;font-family:var(--font-display);font-weight:600;color:var(--ink);margin-bottom:10px}
.geo-bar-row{display:flex;align-items:center;gap:8px;margin-bottom:6px;font-size:.76rem}
.geo-bar-row .geo-country{min-width:90px;text-align:right;font-weight:500;font-size:.72rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.geo-bar-row .geo-bar-wrap{flex:1;display:flex;height:20px;border-radius:2px;overflow:hidden;background:var(--cream)}
.geo-bar-row .geo-bar-jobs{height:100%;background:var(--rust);display:flex;align-items:center;justify-content:center;font-size:.54rem;font-family:var(--font-mono);font-weight:600;color:var(--warm-white);min-width:0}
.geo-bar-row .geo-bar-board{height:100%;background:var(--sage);display:flex;align-items:center;justify-content:center;font-size:.54rem;font-family:var(--font-mono);font-weight:600;color:var(--warm-white);min-width:0}
.geo-bar-row .geo-total{font-family:var(--font-mono);font-size:.7rem;color:var(--charcoal);font-weight:600;min-width:40px}
.geo-legend{display:flex;gap:16px;margin-bottom:16px;font-size:.72rem;color:var(--muted)}
.geo-legend span{display:flex;align-items:center;gap:4px}
.legend-dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;vertical-align:middle}
.geo-legend .swatch{display:inline-block;width:12px;height:12px;border-radius:2px}
.geo-us-region{display:flex;align-items:center;gap:6px;padding:4px 0;font-size:.72rem;border-bottom:1px solid rgba(212,207,195,.15)}
.geo-us-region:last-child{border-bottom:none}
.geo-us-region .geo-rname{flex:1;font-weight:500;color:var(--ink)}
.geo-us-region .geo-rcount{font-family:var(--font-mono);font-size:.7rem;color:var(--charcoal);font-weight:600}
.geo-ties-legend{display:flex;align-items:center;gap:6px;padding:4px 12px;font-size:.66rem;font-family:var(--font-mono);color:var(--muted);background:var(--cream);border-radius:3px;margin-top:-6px;margin-bottom:10px}
.geo-ties-status{font-size:.65rem;padding:4px 8px;border-radius:3px;margin-bottom:6px;display:none}
.geo-skills-legend{display:flex;align-items:center;gap:8px;padding:6px 12px;font-size:.68rem;color:var(--muted);background:var(--cream);border-radius:3px;margin-top:-6px;margin-bottom:10px;flex-wrap:wrap}
.geo-skills-legend span{display:flex;align-items:center;gap:4px}
.geo-skills-legend .legend-title{font-weight:600;color:var(--charcoal);margin-right:4px}
.geo-ties-status.error{background:rgba(140,74,74,.1);color:var(--q4);border:1px solid rgba(140,74,74,.2);display:block}
.geo-ties-status.warning{background:rgba(138,125,62,.08);color:var(--q2);border:1px solid rgba(138,125,62,.15);display:block}
.geo-ties-status.success{background:rgba(106,154,78,.08);color:var(--q3);border:1px solid rgba(106,154,78,.15);display:block}
.geo-detail-panel{position:fixed;right:-400px;top:0;width:380px;height:100vh;background:var(--warm-white);box-shadow:-4px 0 20px rgba(0,0,0,.12);z-index:10000;transition:right .3s cubic-bezier(.4,0,.2,1);overflow-y:auto;padding:24px}
.geo-detail-panel.active{right:0}
.geo-detail-panel h4{font-family:var(--font-display);font-size:1.4rem;font-weight:700;color:var(--ink);margin:0 0 20px}
.geo-detail-close{position:absolute;top:20px;right:20px;width:32px;height:32px;border:none;background:var(--dust);border-radius:50%;cursor:pointer;font-size:1.2rem;color:var(--charcoal);display:flex;align-items:center;justify-content:center;transition:all .15s}
.geo-detail-close:hover{background:var(--rust);color:white}
.gdp-stats-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0}
.gdp-stat-label{font-size:.62rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-bottom:4px}
.gdp-stat-val{font-family:var(--font-display);font-size:1.4rem;font-weight:700;color:var(--ink)}
.gdp-section-title{font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:16px 0 8px;font-weight:600}
.gdp-inst-row{display:flex;align-items:center;justify-content:space-between;padding:6px 8px;border-bottom:1px solid rgba(212,207,195,.15);transition:background .15s;border-radius:3px}
.gdp-inst-row:hover{background:rgba(106,154,78,.08)}
.gdp-inst-name{font-size:.74rem;font-weight:500;color:var(--ink)}
.gdp-inst-stats{font-family:var(--font-mono);font-size:.7rem;color:var(--charcoal)}
.gdp-ext-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:8px 0}
.gdp-ext-label{font-size:.68rem;color:var(--muted);display:block;margin-bottom:2px}
.gdp-ext-val{font-family:var(--font-mono);font-size:.78rem;font-weight:600;color:var(--charcoal)}

/* ── COBE Department Publishing ── */
.cobe-grid{display:grid;grid-template-columns:1fr 340px;gap:20px}
.cobe-trend-chart{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:20px;box-shadow:var(--shadow-sm);margin-bottom:20px}
.cobe-fac-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);margin-bottom:14px;cursor:pointer;transition:all .15s}
.cobe-fac-card:hover{border-color:var(--rust-light);box-shadow:var(--shadow-md)}
.cobe-fac-card.expanded{border-color:var(--rust)}
.cobe-fac-name{font-family:var(--font-display);font-size:1.05rem;font-weight:600;color:var(--ink)}
.cobe-fac-meta{display:flex;gap:12px;margin-top:4px;font-size:.72rem;color:var(--muted);font-family:var(--font-mono)}
.cobe-fac-meta .cobe-pts{color:var(--rust);font-weight:600}
.cobe-fac-detail{margin-top:12px;padding-top:12px;border-top:1px solid var(--dust);display:none}
.cobe-fac-card.expanded .cobe-fac-detail{display:block}
.cobe-pub-row{display:flex;align-items:flex-start;gap:8px;padding:5px 0;border-bottom:1px solid rgba(212,207,195,.15);font-size:.74rem}
.cobe-pub-row:last-child{border-bottom:none}
.cobe-pub-year{font-family:var(--font-mono);font-size:.68rem;color:var(--muted);min-width:36px;padding-top:2px}
.cobe-pub-pts{font-family:var(--font-mono);font-size:.68rem;font-weight:600;min-width:28px;text-align:right;padding-top:2px}
.cobe-pub-journal{font-weight:500;color:var(--ink);flex:1}
.cobe-pub-rating{font-size:.62rem;font-family:var(--font-mono);padding:1px 5px;border-radius:2px;font-weight:600}
.cobe-sparkline-wrap{display:inline-block;vertical-align:middle;margin-left:6px}
.cobe-sidebar-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);margin-bottom:16px}
.cobe-sidebar-card h4{font-size:.78rem;font-family:var(--font-display);font-weight:600;color:var(--ink);margin-bottom:10px}
.cobe-rank-row{display:flex;align-items:center;gap:6px;padding:4px 0;font-size:.72rem;border-bottom:1px solid rgba(212,207,195,.15)}
.cobe-rank-row:last-child{border-bottom:none}
.cobe-rank-row .cobe-rname{flex:1;font-weight:500;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cobe-rank-row .cobe-rval{font-family:var(--font-mono);font-size:.7rem;color:var(--charcoal);font-weight:600}
.cobe-tier-bar{display:flex;height:18px;border-radius:2px;overflow:hidden;margin-top:4px;margin-bottom:8px}
.cobe-tier-bar div{height:100%;display:flex;align-items:center;justify-content:center;font-size:.5rem;font-family:var(--font-mono);font-weight:700;color:var(--warm-white)}
.cobe-fac-card.former{opacity:.65;border-style:dashed}
.cobe-fac-card.former:hover{opacity:.85}
.cobe-former-toggle{cursor:pointer;font-size:.72rem;color:var(--muted);padding:6px 0;margin-bottom:8px;display:flex;align-items:center;gap:6px}
.cobe-former-toggle:hover{color:var(--rust)}
.cobe-yr-table{width:100%;border-collapse:collapse;font-size:.68rem;margin-top:8px}
.cobe-yr-table th{text-align:left;padding:3px 6px;font-size:.6rem;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);font-family:var(--font-mono);border-bottom:1px solid var(--dust)}
.cobe-yr-table td{padding:3px 6px;border-bottom:1px solid rgba(212,207,195,.1);font-family:var(--font-mono)}
.cobe-yr-table td.num{text-align:right}
.cobe-window-viz{display:flex;gap:3px;align-items:flex-end;height:40px;margin:8px 0}
.cobe-window-bar{display:flex;flex-direction:column;align-items:center;flex:1}
.cobe-window-bar .cwb-fill{width:100%;background:var(--rust);border-radius:2px 2px 0 0;min-height:2px}
.cobe-window-bar .cwb-label{font-size:.55rem;font-family:var(--font-mono);color:var(--muted);margin-top:2px}
.cobe-status-badge{font-size:.58rem;font-family:var(--font-mono);padding:1px 5px;border-radius:2px;background:var(--dust);color:var(--muted);margin-left:6px}

/* ── System Dynamics (View 13) ── */
.sd-section{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:20px;box-shadow:var(--shadow-sm);margin-bottom:20px}
.sd-title{font-family:var(--font-display);font-size:1.1rem;font-weight:600;color:var(--ink);margin-bottom:2px}
.sd-subtitle{font-size:.72rem;color:var(--muted);margin-bottom:16px}
.sd-callout{border-radius:var(--radius-sm);padding:12px 16px;font-size:.78rem;line-height:1.5;margin-bottom:14px}
.sd-callout-halo{background:rgba(168,115,66,.08);border-left:3px solid var(--rust)}
.sd-callout-insight{background:rgba(90,114,71,.08);border-left:3px solid var(--sage)}
.sd-pub-bars{margin-bottom:12px}
.sd-pub-bar-row{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.sd-pub-name{min-width:180px;max-width:180px;font-size:.74rem;font-weight:500;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sd-pub-bar{flex:1;display:flex;height:22px;border-radius:2px;overflow:hidden;background:var(--cream)}
.sd-seg{height:100%;display:flex;align-items:center;justify-content:center;font-size:.56rem;font-family:var(--font-mono);font-weight:600;color:var(--warm-white);min-width:0}
.sd-seg-astar{background:var(--rust)}
.sd-seg-a{background:rgba(168,115,66,.75)}
.sd-seg-b{background:rgba(166,155,130,.65)}
.sd-seg-c{background:rgba(180,175,165,.5)}
.sd-pub-total{min-width:32px;font-family:var(--font-mono);font-size:.72rem;font-weight:600;color:var(--charcoal);text-align:right}
.sd-legend{font-size:.7rem;color:var(--muted);display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.sd-leg{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:2px}
.sd-scatter-wrap{overflow-x:auto;margin:12px 0}
.sd-scatter{display:block;margin:0 auto}
.sd-pipeline-grid{display:grid;grid-template-columns:1fr 280px;gap:20px}
.sd-pipeline-bars{min-width:0}
.sd-pipe-row{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.sd-pipe-name{min-width:160px;max-width:160px;font-size:.74rem;font-weight:500;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sd-pipe-bar-wrap{flex:1;height:18px;background:var(--cream);border-radius:2px;overflow:hidden}
.sd-pipe-bar{height:100%;background:rgba(61,107,138,.7);border-radius:2px}
.sd-pipe-val{min-width:36px;text-align:right;font-family:var(--font-mono);font-size:.72rem;font-weight:600;color:var(--charcoal)}
.sd-pipeline-metrics{display:flex;flex-direction:column;gap:12px}
.sd-metric-card{background:var(--cream);border-radius:var(--radius-sm);padding:14px;text-align:center}
.sd-metric-label{font-size:.65rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-family:var(--font-mono);margin-bottom:4px}
.sd-metric-val{font-family:var(--font-display);font-size:1.5rem;font-weight:700;color:var(--ink)}
.sd-metric-sub{font-size:.68rem;color:var(--muted);margin-top:2px}
.sd-conc-cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px}
.sd-conc-card{background:var(--cream);border-radius:var(--radius-sm);padding:14px;text-align:center}
.sd-conc-label{font-size:.65rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-family:var(--font-mono);margin-bottom:4px}
.sd-conc-val{font-family:var(--font-display);font-size:1.3rem;font-weight:700;color:var(--ink)}
.sd-conc-sub{font-size:.62rem;color:var(--muted);margin-top:2px}
.sd-country-bar{display:flex;height:32px;border-radius:3px;overflow:hidden}
.sd-country-seg{display:flex;align-items:center;justify-content:center;color:var(--warm-white);font-size:.62rem;font-family:var(--font-mono);font-weight:600;min-width:0}
.sd-callout-bsu{background:rgba(90,114,71,.08);border-left:3px solid var(--sage);font-size:.78rem;line-height:1.5;padding:12px 16px;border-radius:var(--radius-sm);margin-bottom:14px}
.sd-callout-bsu strong{color:var(--sage)}
.bsu-board-table{width:100%}
.bsu-board-table th{font-size:.65rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-family:var(--font-mono);padding:6px 8px;text-align:left;border-bottom:2px solid var(--dust)}
.bsu-board-table td{font-size:.76rem;padding:6px 8px;border-bottom:1px solid var(--cream);color:var(--ink)}
.bsu-board-table tr.bsu-highlight{background:rgba(90,114,71,.06)}
.verdict-apply{background:var(--sage);color:var(--warm-white);font-size:.62rem;font-family:var(--font-mono);padding:2px 6px;border-radius:2px;font-weight:600}
.verdict-network{background:rgba(61,107,138,.85);color:var(--warm-white);font-size:.62rem;font-family:var(--font-mono);padding:2px 6px;border-radius:2px;font-weight:600}
.verdict-longshot{background:rgba(180,175,165,.5);color:var(--warm-white);font-size:.62rem;font-family:var(--font-mono);padding:2px 6px;border-radius:2px;font-weight:600}
.bsu-r2-mini{margin-top:12px}
.bsu-r2-mini table{width:100%;font-size:.74rem}
.bsu-r2-mini th{font-size:.62rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-family:var(--font-mono);padding:4px 6px;border-bottom:2px solid var(--dust)}
.bsu-r2-mini td{padding:4px 6px;border-bottom:1px solid var(--cream)}
.bsu-r2-mini tr.bsu-row{background:rgba(90,114,71,.08);font-weight:600}
.bsu-youarehere{fill:var(--sage);font-family:var(--font-mono);font-size:10px;font-weight:700}
/* ── Strategic Navigator (View 14) ── */
.nav-input-panel{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:20px;box-shadow:var(--shadow-sm);margin-bottom:20px}
.nav-input-row{display:flex;gap:16px;align-items:flex-end;flex-wrap:wrap}
.nav-input-group{display:flex;flex-direction:column;gap:4px}
.nav-input-group label{font-size:.68rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-family:var(--font-mono)}
.nav-text-input{font-family:var(--font-mono);font-size:.82rem;padding:6px 10px;border:1px solid var(--dust);border-radius:var(--radius-sm);background:var(--cream);color:var(--ink);width:260px}
.nav-text-input:focus{outline:none;border-color:var(--rust)}
.nav-toggle-group{display:flex;gap:0}
.nav-toggle{font-family:var(--font-mono);font-size:.72rem;padding:6px 12px;border:1px solid var(--dust);background:var(--cream);color:var(--muted);cursor:pointer;transition:all .15s}
.nav-toggle:first-child{border-radius:var(--radius-sm) 0 0 var(--radius-sm)}
.nav-toggle:last-child{border-radius:0 var(--radius-sm) var(--radius-sm) 0}
.nav-toggle:not(:first-child){border-left:none}
.nav-toggle.active{background:var(--rust);color:var(--warm-white);border-color:var(--rust)}
.nav-pts-val{font-weight:700;color:var(--rust)}
.nav-run-wrap{align-self:flex-end}
.nav-run-btn{font-family:var(--font-display);font-size:.88rem;font-weight:600;padding:7px 24px;background:var(--rust);color:var(--warm-white);border:none;border-radius:var(--radius-sm);cursor:pointer;transition:background .15s}
.nav-run-btn:hover{background:var(--ink)}
.nav-preset-btn{transition:all .15s}
.nav-preset-btn:hover{background:var(--charcoal)!important;color:var(--cream)!important}
.nav-preset-btn.active{background:var(--charcoal)!important;color:var(--cream)!important;border-color:var(--charcoal)!important}
.nav-picks{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:20px}
.nav-pick-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;box-shadow:var(--shadow-sm);position:relative}
.nav-pick-rank{position:absolute;top:10px;right:14px;font-family:var(--font-display);font-size:1.6rem;font-weight:700;color:rgba(168,115,66,.15)}
.nav-pick-title{font-family:var(--font-display);font-size:.92rem;font-weight:600;color:var(--ink);margin-bottom:6px;cursor:pointer}
.nav-pick-title:hover{color:var(--rust)}
.nav-pick-meta{font-size:.72rem;margin-bottom:8px}
.nav-pick-score{font-family:var(--font-display);margin-bottom:6px}
.nav-score-num{font-size:1.6rem;font-weight:700;color:var(--rust)}
.nav-pick-bar{margin-bottom:8px}
.nav-score-bar{display:flex;height:8px;border-radius:4px;overflow:hidden;background:var(--cream)}
.nav-score-bar div{height:100%;min-width:2px}
.nav-pick-why{font-size:.72rem;color:var(--muted);line-height:1.4}
/* ── Gatekeeping Analysis (View 15) ── */
.gk-section{margin-bottom:32px}
.gk-section-head{font-family:var(--font-display);font-size:1.15rem;font-weight:700;color:var(--ink);margin-bottom:4px;padding-bottom:6px;border-bottom:2px solid var(--dust)}
.gk-section-sub{font-family:var(--font-body);font-size:.76rem;color:var(--muted);margin-bottom:16px;line-height:1.4}
.gk-tabs{display:flex;gap:0;margin-bottom:20px;border-bottom:2px solid var(--dust);flex-wrap:wrap}
.gk-tab{font-family:var(--font-mono);font-size:.72rem;letter-spacing:.04em;padding:8px 16px;cursor:pointer;color:var(--muted);border-bottom:2px solid transparent;margin-bottom:-2px;transition:all .15s;text-transform:uppercase;background:none;border-top:none;border-left:none;border-right:none}
.gk-tab:hover{color:var(--ink)}
.gk-tab.active{color:var(--rust);border-bottom-color:var(--rust);font-weight:600}
.gk-panel{display:none}
.gk-panel.active{display:block}
.gk-finding{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px 20px;margin-bottom:16px;box-shadow:var(--shadow-sm)}
.gk-finding-title{font-family:var(--font-display);font-size:.95rem;font-weight:600;color:var(--ink);margin-bottom:6px}
.gk-finding-body{font-size:.82rem;color:var(--charcoal);line-height:1.55}
.gk-finding-body strong{color:var(--rust)}
.gk-metric{display:inline-block;font-family:var(--font-mono);font-size:.78rem;padding:2px 8px;border-radius:3px;margin:0 2px}
.gk-metric-up{background:rgba(90,114,71,.12);color:var(--q1)}
.gk-metric-down{background:rgba(140,74,74,.1);color:var(--q4)}
.gk-metric-neutral{background:rgba(138,133,120,.1);color:var(--muted)}
.gk-bar-wrap{margin:8px 0}
.gk-bar-label{font-family:var(--font-mono);font-size:.68rem;color:var(--muted);margin-bottom:2px;display:flex;justify-content:space-between}
.gk-bar{height:6px;border-radius:3px;background:var(--cream);overflow:hidden}
.gk-bar-fill{height:100%;border-radius:3px;transition:width .4s ease}
.gk-coeff-row{display:flex;align-items:center;gap:8px;margin:6px 0;font-size:.78rem}
.gk-coeff-name{font-family:var(--font-mono);width:140px;color:var(--charcoal);font-size:.72rem}
.gk-coeff-bar-wrap{flex:1;height:8px;background:var(--cream);border-radius:4px;position:relative}
.gk-coeff-bar{height:100%;border-radius:4px;position:absolute;top:0}
.gk-coeff-val{font-family:var(--font-mono);font-size:.7rem;width:60px;text-align:right;color:var(--muted)}
.gk-ri-row{display:flex;align-items:center;gap:8px;margin:4px 0;font-size:.76rem}
.gk-ri-country{font-family:var(--font-body);width:100px;font-weight:500;color:var(--charcoal)}
.gk-ri-bar-wrap{flex:1;height:10px;background:var(--cream);border-radius:5px;position:relative;overflow:visible}
.gk-ri-bar{height:100%;border-radius:5px;position:absolute;top:0;left:0;transition:width .4s ease}
.gk-ri-val{font-family:var(--font-mono);font-size:.7rem;width:40px;text-align:right}
.gk-ri-marker{position:absolute;top:-2px;width:2px;height:14px;background:var(--ink);border-radius:1px}
.gk-accessible-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius);padding:10px 14px;margin-bottom:6px;display:flex;align-items:center;gap:12px;transition:border-color .15s}
.gk-accessible-card:hover{border-color:var(--rust-light)}
.gk-acc-rank{font-family:var(--font-display);font-size:1.3rem;font-weight:700;color:rgba(168,115,66,.18);width:28px;text-align:center}
.gk-acc-info{flex:1}
.gk-acc-title{font-family:var(--font-display);font-size:.88rem;font-weight:600;color:var(--ink);cursor:pointer}
.gk-acc-title:hover{color:var(--rust)}
.gk-acc-meta{font-family:var(--font-mono);font-size:.68rem;color:var(--muted);margin-top:2px}
.gk-acc-z{font-family:var(--font-mono);font-size:.82rem;font-weight:600;padding:4px 10px;border-radius:var(--radius);min-width:50px;text-align:center}
.gk-mover-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:12px 0}
.gk-mover-card{background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:14px;text-align:center;box-shadow:var(--shadow-sm)}
.gk-mover-type{font-family:var(--font-mono);font-size:.68rem;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);margin-bottom:6px}
.gk-mover-val{font-family:var(--font-display);font-size:1.5rem;font-weight:700;color:var(--ink)}
.gk-mover-sub{font-family:var(--font-mono);font-size:.68rem;color:var(--muted);margin-top:4px}
.gk-trend-row{display:flex;align-items:baseline;gap:6px;font-size:.76rem;margin:4px 0}
.gk-trend-country{font-weight:500;width:80px}
.gk-trend-vals{display:flex;gap:2px;flex:1}
.gk-trend-cell{font-family:var(--font-mono);font-size:.68rem;padding:2px 6px;border-radius:2px;text-align:center;flex:1}
@media(max-width:1100px){.editors-grid{grid-template-columns:1fr}.network-grid{grid-template-columns:1fr}.jm-grid{grid-template-columns:1fr}.geo-grid{grid-template-columns:1fr}.cobe-grid{grid-template-columns:1fr}.sd-pipeline-grid{grid-template-columns:1fr}.sd-conc-cards{grid-template-columns:repeat(2,1fr)}.nav-picks{grid-template-columns:1fr}}
@media(max-width:860px){
  .sidebar{width:220px;padding:20px 14px}
  .main{margin-left:220px;padding:24px 20px}
}
</style>
</head>
<body>
<nav class="sidebar">
  <div>
    <h1>The Game</h1>
    <div class="subtitle">Strategic Publication Targeting</div>
  </div>
  <div class="search-wrap">
    <input type="text" id="globalSearch" class="search-input" placeholder="Search journals... (/)">
    <div class="search-results" id="searchResults"></div>
  </div>
  <div>
    <label>Field of Research</label>
    <select id="fieldSelect">
      <option value="all">All Fields (2,659 journals)</option>
    </select>
  </div>
  <div class="nav">
    <button class="nav-btn active" data-view="landscape"><span class="icon">&#9638;</span>Field Landscape</button>
    <button class="nav-btn" data-view="mismatch"><span class="icon">&#9670;</span>Rating Mismatch</button>
    <button class="nav-btn" data-view="portfolio"><span class="icon">&#9632;</span>Portfolio Scorer</button>
    <div class="nav-sep"></div>
    <button class="nav-btn" data-view="deepdive"><span class="icon">&#9673;</span>Journal Deep Dive</button>
    <button class="nav-btn" data-view="signals"><span class="icon">&#8599;</span>Rising Signals</button>
    <button class="nav-btn" data-view="prestige"><span class="icon">&#9733;</span>Prestige Lists</button>
    <button class="nav-btn" data-view="editors"><span class="icon">&#9998;</span>Editorial Boards</button>
    <button class="nav-btn" data-view="network"><span class="icon">&#9671;</span>Editorial Networks</button>
    <button class="nav-btn" data-view="jobmarket"><span class="icon">&#8862;</span>Job Market</button>
    <button class="nav-btn" data-view="geomap"><span class="icon">&#9789;</span>Power Geography</button>
    <button class="nav-btn" data-view="cobe"><span class="icon">&#9830;</span>COBE Publishing</button>
    <div class="nav-sep"></div>
    <button class="nav-btn" data-view="navigator"><span class="icon">&#9678;</span>Strategic Navigator</button>
    <button class="nav-btn" data-view="gatekeeping"><span class="icon">&#9764;</span>Gatekeeping Analysis</button>
    <button class="nav-btn" data-view="aipolicy"><span class="icon">&#9881;</span>AI Policy</button>
    <button class="nav-btn" data-view="predictions"><span class="icon">&#9733;</span>Predictive Intel</button>
  </div>
  <div class="bm-section" id="bmSection" style="display:none">
    <h4>My Targets</h4>
    <div id="bmList"></div>
  </div>
  <div class="field-stats" id="fieldStats"></div>
</nav>
<div class="main">
  <div class="view active" id="view-landscape">
    <div class="view-header"><h2>Field Landscape</h2><div class="desc">Competitive structure: tier distribution, publisher concentration, ABDC&times;SJR cross-tabulation, and quality spread within tiers.</div></div>
    <div class="stat-row" id="landscapeStats"></div>
    <div class="section-head">ABDC Rating &times; SJR Quartile</div>
    <div id="heatmapContainer"></div>
    <div id="heatmapDrilldown"></div>
    <div class="section-head">Quality Spread by Tier (SJR Percentile)</div>
    <div id="qualitySpread"></div>
    <div class="section-head">Top SJR Categories in Field</div>
    <div class="table-wrap" id="categoryTable"></div>
  </div>
  <div class="view" id="view-mismatch">
    <div class="view-header"><h2>Rating Mismatch Scanner</h2><div class="desc">Where ABDC and SJR sharply disagree. Undervalued = SJR outperforms ABDC (point arbitrage). Overvalued = ABDC exceeds SJR (downgrade risk).</div></div>
    <div class="stat-row" id="mismatchStats"></div>
    <div class="scatter-container" id="scatterContainer">
      <h3>ABDC Tier vs. SJR Percentile</h3>
      <div class="scatter-tooltip" id="scatterTooltip"></div>
      <svg id="scatterSvg" class="scatter-svg"></svg>
    </div>
    <div class="section-head">Undervalued: SJR &gt; ABDC (Point Arbitrage)</div>
    <div class="table-wrap" id="undervaluedTable"></div>
    <div class="section-head">Overvalued: ABDC &gt; SJR (Downgrade Risk)</div>
    <div class="table-wrap" id="overvaluedTable"></div>
  </div>
  <div class="view" id="view-portfolio">
    <div class="view-header"><h2>Portfolio Scorer</h2><div class="desc">Enter your publications to score under dual ABDC/SJR systems. See optimal claims, portfolio statistics, and where to publish next for maximum marginal gain.</div></div>
    <div class="portfolio-input">
      <textarea id="portfolioInput" placeholder="Enter journal names, comma-separated or one per line:&#10;Academy of Management Journal&#10;Strategic Management Journal&#10;Journal of Management"></textarea>
      <div class="pi-help">Accepts full names, common abbreviations (AMJ, SMJ, ASQ, JOM, JIBS, OS, JMS, JBV, ETP, JBE, LQ, JWB, MOR), or partial titles.</div>
      <button onclick="scorePortfolio()">Score Portfolio</button>
    </div>
    <div id="portfolioResults" style="display:none">
      <div class="section-head">Publication Scores</div>
      <div class="table-wrap" id="portfolioScoreTable"></div>
      <div class="section-head">Portfolio Summary</div>
      <div class="portfolio-summary" id="portfolioSummary"></div>
      <div class="section-head">Next Paper Recommendations</div>
      <div class="whatif-section" id="whatifSection"></div>
    </div>
  </div>
  <div class="view" id="view-deepdive">
    <div class="view-header"><h2>Journal Deep Dive</h2><div class="desc">Search for any journal to see full scoring breakdown, prestige list membership, similar journals, and strategic positioning.</div></div>
    <div class="dd-search-wrap">
      <input type="text" id="ddSearch" class="dd-search" placeholder="Type a journal name...">
      <div class="dd-results" id="ddResults"></div>
    </div>
    <div id="ddContent"></div>
  </div>
  <div class="view" id="view-signals">
    <div class="view-header"><h2>Rising Signals</h2><div class="desc">Journals showing momentum: ABDC upgrades with strong SJR performance, new high-impact inclusions, and quiet powerhouses in the top percentiles.</div></div>
    <div class="stat-row" id="signalsStats"></div>
    <div id="signalsContent"></div>
  </div>
  <div class="view" id="view-prestige">
    <div class="view-header"><h2>Prestige Lists</h2><div class="desc">Where Financial Times 50, UTD 24, and CABS/ABS ratings overlap with the ABDC list. Multi-list membership signals institutional consensus on journal quality.</div></div>
    <div class="stat-row" id="prestigeStats"></div>
    <div class="prestige-filters" id="prestigeFilters"></div>
    <div id="prestigeContent"></div>
  </div>
  <div class="view" id="view-editors">
    <div class="view-header"><h2>Editorial Boards</h2><div class="desc">Who edits where: search all 852 journals' editorial boards (43,815 members) by person, institution, role, or ABDC tier. Find multi-board editors (strategic connectors) and institutional strongholds.</div></div>
    <div class="stat-row" id="editorsStats"></div>
    <div class="editors-controls">
      <input type="text" id="editorSearch" class="dd-search" placeholder="Search by name or institution..." style="max-width:400px">
      <div class="prestige-filters" id="editorFilters" style="margin-bottom:0"></div>
    </div>
    <div id="editorsSidebar"></div>
    <div id="editorsContent"></div>
  </div>
  <div class="view" id="view-network">
    <div class="view-header"><h2>Editorial Networks</h2><div class="desc">Hidden influence structures: which institutions dominate editorial power, which editors bridge multiple journals, and how editorial communities overlap.</div></div>
    <div class="stat-row" id="networkStats"></div>
    <div id="networkContent"></div>
  </div>
  <div class="view" id="view-jobmarket">
    <div class="view-header"><h2>Job Market Intelligence</h2><div class="desc">10 years of management PhD job market data: hiring demand, compensation benchmarks, institutional power, and PhD pipeline &mdash; cross-referenced with editorial board influence.</div></div>
    <div class="stat-row" id="jmStats"></div>
    <div id="jmContent"></div>
  </div>
  <div class="view" id="view-geomap">
    <div class="view-header"><h2>Power Geography</h2><div class="desc">Geographic distribution of hiring demand and editorial board concentration. Combined power score = hiring volume &plus; editorial influence, revealing where management scholarship is produced and controlled.</div></div>
    <div class="stat-row" id="geoStats"></div>
    <div id="geoContent"></div>
  </div>
  <div class="view" id="view-cobe">
    <div class="view-header"><h2>COBE Department Publishing</h2><div class="desc">College of Business &amp; Economics &mdash; Management Department publication records and quality points. Department-level trends and individual faculty scorecards, cross-referenced with The Game journal database.</div></div>
    <div class="stat-row" id="cobeStats"></div>
    <div id="cobeContent"></div>
  </div>
  <div class="view" id="view-navigator">
    <div class="view-header"><h2>Strategic Navigator: Your Next Submission</h2><div class="desc">Personalized journal targeting for Boise State faculty: composite scoring weighted toward your research areas, accessible editorial boards, and the dual-points system that rewards strategic SJR arbitrage.</div></div>
    <div class="stat-row" id="navStats"></div>
    <div id="navContent"></div>
  </div>
  <div class="view" id="view-gatekeeping">
    <div class="view-header"><h2>Gatekeeping Analysis</h2><div class="desc">Who holds editorial power, how they got it, and where the openings are. Eight empirical probes into the structural dynamics of academic journal gatekeeping.</div></div>
    <div class="stat-row" id="gkStats"></div>
    <div id="gkContent"></div>
  </div>
  <div class="view" id="view-aipolicy">
    <div class="view-header"><h2>AI Policy Landscape</h2>
      <div class="desc">How 854 journals regulate AI use: stance distributions by tier and publisher, policy adoption timeline, and searchable policy excerpts.</div></div>
    <div class="stat-row" id="aipStats"></div>
    <div class="editors-controls">
      <input type="text" id="aipSearch" class="dd-search" placeholder="Search journals by name, publisher, or stance..." style="max-width:400px">
      <div class="prestige-filters" id="aipFilters" style="margin-bottom:0"></div>
    </div>
    <div id="aipContent"></div>
  </div>
  <div class="view" id="view-predictions">
    <div class="view-header"><h2>Predictive Intelligence</h2>
      <div class="desc">Board-composition-driven SJR predictions, competitor paper radar, and board turnover alerts. Your weekly intelligence briefing.</div></div>
    <div class="stat-row" id="predStats"></div>
    <div id="predContent"></div>
  </div>
</div>
<div class="modal-overlay" id="journalModal">
  <div class="modal-card" id="modalCard"></div>
</div>
<script>
''')

# Inject data — core data parsed immediately, heavy datasets deferred as JSON strings
core_json = json.dumps({
    "j": journals,
    "r": removed,
    "fc": raw["for_codes"],
    "m": raw["metadata"],
}, separators=(",", ":"))

# Heavy datasets stored as unparsed JSON strings — only parsed on first access
boards_json = json.dumps(compact_boards, separators=(",", ":")) if compact_boards else "null"
jm_json = json.dumps(jm_data, separators=(",", ":")) if jm_data else "null"
geo_json = json.dumps(geo_data, separators=(",", ":")) if geo_data else "null"
fac_json = json.dumps(fac_data, separators=(",", ":")) if fac_data else "null"
xa_json = json.dumps(xa_data, separators=(",", ":")) if xa_data else "null"
probe_json = json.dumps(probe_data, separators=(",", ":")) if probe_data else "null"
u3_json = json.dumps(u3_data, separators=(",", ":")) if u3_data else "null"
ux_json = json.dumps(ux_data, separators=(",", ":")) if ux_data else "null"
def _sanitize_for_embed(obj):
    """Replace quotes in string values so JSON embeds safely in JS single-quoted strings."""
    if isinstance(obj, str):
        return obj.replace("'", "\u2019").replace('"', "\u201c")
    if isinstance(obj, dict):
        return {k: _sanitize_for_embed(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_for_embed(v) for v in obj]
    return obj

aip_json = json.dumps(_sanitize_for_embed(aip_data), separators=(",", ":")) if aip_data else "null"
pred_json = json.dumps(_sanitize_for_embed(pred_data), separators=(",", ":")) if pred_data else "null"

parts.append("const RAW = ")
parts.append(core_json)
parts.append(";\n")
# Heavy datasets stored as JSON strings — parsed on first access
parts.append("const _EB_JSON = '")
parts.append(boards_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _JM_JSON = '")
parts.append(jm_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _GEO_JSON = '")
parts.append(geo_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _FAC_JSON = '")
parts.append(fac_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _XA_JSON = '")
parts.append(xa_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _PROBE_JSON = '")
parts.append(probe_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _U3_JSON = '")
parts.append(u3_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _UX_JSON = '")
parts.append(ux_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _AIP_JSON = '")
parts.append(aip_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")
parts.append("const _PRED_JSON = '")
parts.append(pred_json.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n"))
parts.append("';\n")

# Now write all JS as a plain string — NO f-strings
parts.append(r'''
const ALL = RAW.j;
const REMOVED = RAW.r;
const FOR_CODES = RAW.fc;
let _BOARDS, _JM, _GEO, _FAC, _XA, _PROBE, _U3, _UX, _AIP, _PRED;
function _lazyParse(s) { try { return JSON.parse(s); } catch(e) { return null; } }
Object.defineProperty(window, 'BOARDS', { get() { if (_BOARDS === undefined) _BOARDS = _EB_JSON !== 'null' ? _lazyParse(_EB_JSON) || [] : []; return _BOARDS; } });
Object.defineProperty(window, 'JM', { get() { if (_JM === undefined) _JM = _JM_JSON !== 'null' ? _lazyParse(_JM_JSON) : null; return _JM; } });
Object.defineProperty(window, 'GEO', { get() { if (_GEO === undefined) _GEO = _GEO_JSON !== 'null' ? _lazyParse(_GEO_JSON) : null; return _GEO; } });
Object.defineProperty(window, 'FAC', { get() { if (_FAC === undefined) _FAC = _FAC_JSON !== 'null' ? _lazyParse(_FAC_JSON) : null; return _FAC; } });
Object.defineProperty(window, 'XA', { get() { if (_XA === undefined) _XA = _XA_JSON !== 'null' ? _lazyParse(_XA_JSON) : null; return _XA; } });
Object.defineProperty(window, 'PROBE', { get() { if (_PROBE === undefined) _PROBE = _PROBE_JSON !== 'null' ? _lazyParse(_PROBE_JSON) : null; return _PROBE; } });
Object.defineProperty(window, 'U3', { get() { if (_U3 === undefined) _U3 = _U3_JSON !== 'null' ? _lazyParse(_U3_JSON) : null; return _U3; } });
Object.defineProperty(window, 'UX', { get() { if (_UX === undefined) _UX = _UX_JSON !== 'null' ? _lazyParse(_UX_JSON) : null; return _UX; } });
Object.defineProperty(window, 'AIP', { get() { if (_AIP === undefined) _AIP = _AIP_JSON !== 'null' ? _lazyParse(_AIP_JSON) : null; return _AIP; } });
Object.defineProperty(window, 'PRED', { get() { if (_PRED === undefined) _PRED = _PRED_JSON !== 'null' ? _lazyParse(_PRED_JSON) : null; return _PRED; } });

// ═══ DEBOUNCE UTILITY ═══
function debounce(fn, ms) {
  let t; return function(...a) { clearTimeout(t); t = setTimeout(() => fn.apply(this, a), ms); };
}

// Create JOURNALS lookup by title for quick access
const JOURNALS = {};
ALL.forEach(j => { JOURNALS[j.t] = j; });
const TIERS = ["A*","A","B","C"];
const QUARTILES = ["Q1","Q2","Q3","Q4"];
const ABBREVS = {
  "AMJ":"Academy of Management Journal","AMR":"Academy of Management Review",
  "SMJ":"Strategic Management Journal","ASQ":"Administrative Science Quarterly",
  "JOM":"Journal of Management","JIBS":"Journal of International Business Studies",
  "JBV":"Journal of Business Venturing","OS":"Organization Science","Org Science":"Organization Science",
  "JMS":"Journal of Management Studies","SBE":"Small Business Economics",
  "ETP":"Entrepreneurship Theory and Practice","JWB":"Journal of World Business",
  "JBE":"Journal of Business Ethics","MOR":"Management and Organization Review",
  "LQ":"Leadership Quarterly","OrgStudies":"Organization Studies",
};

let currentField = "all";
let currentView = "landscape";
let bookmarks = JSON.parse(localStorage.getItem("thegame-bm") || "[]");
let pinnedScatter = null;

// ═══ UTILITIES ═══
function filterJournals(field) {
  if (field === "all") return ALL;
  return ALL.filter(j => j.f === field);
}
function tierTag(r) {
  const cls = r === "A*" ? "astar" : r === "Removed" ? "removed" : r.toLowerCase();
  return `<span class="tag tag-${cls}">${r}</span>`;
}
function changeTag(ct) {
  if (ct === "upgrade") return '<span class="tag tag-up">Upgraded</span>';
  if (ct === "downgrade") return '<span class="tag tag-down">Downgraded</span>';
  if (ct === "new") return '<span class="tag tag-new">New</span>';
  return "";
}
function pct(n,d) { return d ? (n/d*100).toFixed(1) : "0.0"; }
function median(arr) {
  if (!arr.length) return 0;
  const s = [...arr].sort((a,b) => a-b);
  const m = Math.floor(s.length/2);
  return s.length % 2 ? s[m] : (s[m-1]+s[m])/2;
}
function quartiles(arr) {
  if (!arr.length) return {min:0,q1:0,med:0,q3:0,max:0};
  const s = [...arr].sort((a,b) => a-b);
  const q = (p) => {
    const i = (s.length-1)*p;
    const lo = Math.floor(i), hi = Math.ceil(i);
    return s[lo] + (s[hi]-s[lo])*(i-lo);
  };
  return {min:s[0],q1:q(.25),med:q(.5),q3:q(.75),max:s[s.length-1]};
}
function escHtml(s) {
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}
function badges(j) {
  let h = "";
  if (j.ft) h += '<span class="badge badge-ft50">FT50</span>';
  if (j.ut) h += '<span class="badge badge-utd24">UTD24</span>';
  if (j.ab) h += '<span class="badge badge-abs">ABS ' + j.ab + '</span>';
  return h;
}
function findSimilar(journal, topN) {
  topN = topN || 8;
  const cats = new Set(journal.sc);
  if (!cats.size) return [];
  return ALL.filter(j => j.t !== journal.t && j.sc.length > 0)
    .map(j => {
      const jc = new Set(j.sc);
      const overlap = [...cats].filter(c => jc.has(c)).length;
      const union = new Set([...cats, ...jc]).size;
      return Object.assign({}, j, {sim: union ? overlap/union : 0, olap: overlap});
    })
    .filter(j => j.sim > 0)
    .sort((a,b) => b.sim - a.sim || (b.sp||0) - (a.sp||0))
    .slice(0, topN);
}

// ═══ ENRICHMENT HELPERS ═══
function sparkline(history, width, height) {
  // history is an object like {"2020": 0.5, "2021": 0.6, ...} or counts_by_year array
  width = width || 80; height = height || 20;
  let points;
  if (Array.isArray(history)) {
    // counts_by_year format: [{year, works_count, cited_by_count}]
    points = history.sort((a,b) => a.year - b.year).map(e => e.cited_by_count || 0);
  } else if (history && typeof history === "object") {
    const years = Object.keys(history).sort();
    points = years.map(y => history[y]);
  } else {
    return "";
  }
  if (points.length < 2) return "";
  const max = Math.max(...points), min = Math.min(...points);
  const range = max - min || 1;
  const step = width / (points.length - 1);
  const coords = points.map((v, i) => `${(i * step).toFixed(1)},${(height - ((v - min) / range) * height).toFixed(1)}`);
  const last = points[points.length - 1];
  const first = points[0];
  const color = last > first ? "var(--up)" : last < first ? "var(--q4)" : "var(--muted)";
  return `<span class="sparkline"><svg width="${width}" height="${height}"><polyline points="${coords.join(" ")}" fill="none" stroke="${color}" stroke-width="1.5" stroke-linecap="round"/></svg></span>`;
}

function oaBadge(j) {
  if (j.oa === true) {
    const cost = j.apc ? "$" + j.apc.toLocaleString() : "Free";
    return `<span class="oa-badge oa-gold" title="Open Access (APC: ${cost})">OA ${cost}</span>`;
  } else if (j.oa === false) {
    return `<span class="oa-badge oa-closed">Subscription</span>`;
  }
  return "";
}

function trendBadge(j) {
  if (!j.sT || j.sT === "insufficient_data") return "";
  const cls = j.sT === "rising" ? "trend-rising" : j.sT === "declining" ? "trend-declining" : "trend-stable";
  const arrow = j.sT === "rising" ? "\u2197" : j.sT === "declining" ? "\u2198" : "\u2192";
  const slope = j.sS ? ` (${j.sS > 0 ? "+" : ""}${j.sS.toFixed(3)}/yr)` : "";
  return `<span class="trend-badge ${cls}">${arrow} ${j.sT}${slope}</span>`;
}

function aiPolicyBadge(j) {
  if (!AIP) return "";
  var aipJ = (AIP.journals || []).find(function(a){return a.is === j.is;});
  if (!aipJ || !aipJ.st) return "";
  var colors = {disclosure_required:"#c0392b", no_authorship:"#8e44ad", conditional:"#27ae60", defers_to_publisher:"#f39c12", silent:"#95a5a6", unclear:"#3498db"};
  var labels = {disclosure_required:"Disclosure Req", no_authorship:"No AI Authorship", conditional:"Conditional", defers_to_publisher:"Defers to Pub", silent:"Silent", unclear:"Unclear"};
  var col = colors[aipJ.st] || "#95a5a6";
  return '<span style="background:' + col + '18;color:' + col + ';padding:2px 8px;border-radius:10px;font-size:.68rem;font-weight:500;margin-left:4px" title="' + escHtml((aipJ.exc||"").substring(0,200)) + '">' + (labels[aipJ.st]||aipJ.st) + '</span>';
}

function predSJRBadge(j) {
  if (!PRED || !PRED.sjr_predictions) return "";
  var rs = (PRED.sjr_predictions.rising_stars || []).find(function(s){return s.is === j.is;});
  if (rs) return '<span style="background:#27ae6018;color:#27ae60;padding:2px 8px;border-radius:10px;font-size:.68rem;font-weight:500;margin-left:4px">Predicted Rising</span>';
  return "";
}

function abdcTrajectory(j) {
  if (!j.rH || j.rH.length < 2) return "";
  const ratingColors = {"A*":"var(--tier-astar)","A":"var(--tier-a)","B":"var(--tier-b)","C":"var(--tier-c)"};
  let html = '<span class="traj-pills">';
  j.rH.forEach((r, i) => {
    const bg = ratingColors[r] || "var(--muted)";
    html += `<span class="traj-pill" style="background:${bg}20;color:${bg}">${r}</span>`;
    if (i < j.rH.length - 1) html += '<span class="traj-arrow">\u2192</span>';
  });
  html += '</span>';
  return html;
}

function citationMetrics(j) {
  if (!j.hi && !j.cc && !j.mc) return "";
  let html = '<div class="citation-card">';
  if (j.hi != null) html += `<div class="cc-item"><div class="cc-label">H-Index</div><div class="cc-val">${j.hi}</div></div>`;
  if (j.i10 != null) html += `<div class="cc-item"><div class="cc-label">i10-Index</div><div class="cc-val">${j.i10}</div></div>`;
  if (j.mc != null) html += `<div class="cc-item"><div class="cc-label">2yr Citedness</div><div class="cc-val">${j.mc.toFixed(2)}</div></div>`;
  if (j.cc != null) html += `<div class="cc-item"><div class="cc-label">Total Cites</div><div class="cc-val">${j.cc.toLocaleString()}</div></div>`;
  if (j.wc != null) html += `<div class="cc-item"><div class="cc-label">Total Works</div><div class="cc-val">${j.wc.toLocaleString()}</div></div>`;
  if (j.xa != null) html += `<div class="cc-item"><div class="cc-label">Avg/Year</div><div class="cc-val">${j.xa}</div></div>`;
  if (j.xt != null) html += `<div class="cc-item"><div class="cc-label">Turnaround</div><div class="cc-val">${j.xt}d</div></div>`;
  html += '</div>';
  return html;
}

function editorInfo(j) {
  if (!j.ed) return "";
  let html = `<div style="font-size:.82rem;color:var(--charcoal);margin:8px 0"><strong>Editor-in-Chief:</strong> ${escHtml(j.ed)}`;
  if (j.ei) html += ` <span style="color:var(--muted)">(${escHtml(j.ei)})</span>`;
  if (j.eb) html += ` <span style="color:var(--muted)">| Board: ${j.eb} members</span>`;
  html += '</div>';
  return html;
}

function roleTag(role) {
  const map = {editor_in_chief:["EIC","role-eic"],senior_editor:["SE","role-se"],associate_editor:["AE","role-ae"],board_member:["ERB","role-bm"],advisory:["ADV","role-adv"]};
  const [label,cls] = map[role] || [role,"role-bm"];
  return `<span class="role-tag ${cls}">${label}</span>`;
}
function tierBadge(tier) {
  if (tier === 'R1_elite') return '<span class="tier-badge tb-r1elite">R1★</span>';
  if (tier === 'R1') return '<span class="tier-badge tb-r1">R1</span>';
  if (tier === 'intl_elite') return '<span class="tier-badge tb-elite">ELITE</span>';
  if (tier === 'R2') return '<span class="tier-badge tb-r2">R2</span>';
  return '';
}

function roleName(role) {
  const map = {editor_in_chief:"Editors-in-Chief",senior_editor:"Senior Editors",associate_editor:"Associate Editors",board_member:"Editorial Review Board",advisory:"Advisory Board"};
  return map[role] || role;
}

function getBoardForJournal(j) {
  return BOARDS.find(b => b.is === j.is || b.t === j.t);
}

function buildBoardSections(board) {
  if (!board || !board.b || !board.b.length) return "";
  const groups = {};
  const order = ["editor_in_chief","senior_editor","associate_editor","board_member","advisory"];
  board.b.forEach(m => { if (!groups[m.r]) groups[m.r] = []; groups[m.r].push(m); });
  let html = '<div class="section-head">Editorial Board</div>';
  order.forEach(role => {
    const members = groups[role];
    if (!members) return;
    const id = "bs-" + Math.random().toString(36).substr(2,6);
    const isOpen = role === "editor_in_chief" || role === "senior_editor";
    html += `<div class="board-section"><div class="board-section-header ${isOpen?"open":""}" onclick="this.classList.toggle('open');this.nextElementSibling.classList.toggle('open')"><span class="chevron">&#9654;</span>${roleName(role)}<span class="count-badge">(${members.length})</span></div>`;
    html += `<div class="board-section-body ${isOpen?"open":""}">`;
    members.forEach(m => {
      html += `<div class="board-member-row"><span class="bm-name">${escHtml(m.n)}</span>`;
      if (m.i) html += `<span class="bm-inst">${escHtml(m.i)}</span>`;
      if (m.d) html += `<span class="bm-dept">${escHtml(m.d)}</span>`;
      if (m.k && m.k.length) html += `<span class="bm-keywords">${m.k.slice(0,4).map(k=>'<span class="kw-tag">'+escHtml(k)+'</span>').join("")}</span>`;
      html += '</div>';
    });
    html += '</div></div>';
  });
  return html;
}

// ═══ INIT ═══
function init() {
  const sel = document.getElementById("fieldSelect");
  Object.entries(FOR_CODES).sort((a,b) => a[1].localeCompare(b[1])).forEach(([code,name]) => {
    const count = ALL.filter(j => j.f === code).length;
    const opt = document.createElement("option");
    opt.value = code;
    opt.textContent = `${code} ${name} (${count})`;
    sel.appendChild(opt);
  });
  sel.addEventListener("change", (e) => { currentField = e.target.value; updateAll(); });
  document.querySelectorAll(".nav-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      currentView = btn.dataset.view;
      document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
      document.getElementById("view-"+currentView).classList.add("active");
      updateAll();
    });
  });
  // Event delegation: click journal names anywhere
  document.addEventListener("click", (e) => {
    const cell = e.target.closest("td.journal-name");
    if (!cell) return;
    const title = cell.textContent.trim();
    const j = ALL.find(x => x.t === title) || REMOVED.find(x => x.t === title);
    if (j) showJournalCard(j);
  });
  // Global search
  setupSearch();
  // Deep dive search
  setupDeepDive();
  // Keyboard
  setupKeyboard();
  // Load portfolio from localStorage
  const savedPortfolio = localStorage.getItem("thegame-portfolio");
  if (savedPortfolio) document.getElementById("portfolioInput").value = savedPortfolio;
  // Render bookmarks
  renderBookmarks();
  updateAll();
}

function updateAll() {
  updateFieldStats();
  if (currentView === "landscape") updateLandscape();
  else if (currentView === "mismatch") updateMismatch();
  else if (currentView === "signals") updateSignals();
  else if (currentView === "prestige") updatePrestige();
  else if (currentView === "editors") updateEditors();
  else if (currentView === "network") updateNetwork();
  else if (currentView === "jobmarket") updateJobMarket();
  else if (currentView === "geomap") updateGeoMap();
  else if (currentView === "cobe") updateCOBE();
  else if (currentView === "navigator") updateNavigator();
  else if (currentView === "gatekeeping") updateGatekeeping();
  else if (currentView === "aipolicy") updateAIPolicy();
  else if (currentView === "predictions") updatePredictions();
}

function updateFieldStats() {
  const jj = filterJournals(currentField);
  const matched = jj.filter(j => j.sm).length;
  const arb = jj.filter(j => j.bs === "SJR").length;
  const ups = jj.filter(j => j.ct === "upgrade").length;
  const dns = jj.filter(j => j.ct === "downgrade").length;
  document.getElementById("fieldStats").innerHTML =
    `<span>${jj.length}</span> journals<br>` +
    `<span>${matched}</span> SJR matched (${pct(matched,jj.length)}%)<br>` +
    `<span>${arb}</span> arbitrage opportunities<br>` +
    `<span>${ups}</span> upgrades / <span>${dns}</span> downgrades`;
}

// ═══ SEARCH ═══
function setupSearch() {
  const input = document.getElementById("globalSearch");
  const box = document.getElementById("searchResults");
  let focusIdx = -1;
  input.addEventListener("input", debounce(() => {
    const q = input.value.trim().toLowerCase();
    focusIdx = -1;
    if (q.length < 2) { box.classList.remove("active"); return; }
    const resolved = ABBREVS[input.value.trim()] || ABBREVS[input.value.trim().toUpperCase()];
    let results;
    if (resolved) {
      const m = ALL.find(j => j.t === resolved);
      results = m ? [m] : [];
    } else {
      results = ALL.filter(j => j.t.toLowerCase().includes(q))
        .sort((a,b) => {
          const as = a.t.toLowerCase().startsWith(q) ? 0 : 1;
          const bs = b.t.toLowerCase().startsWith(q) ? 0 : 1;
          return as - bs || b.po - a.po;
        }).slice(0, 12);
    }
    if (!results.length) { box.classList.remove("active"); return; }
    box.innerHTML = results.map((j,i) =>
      `<div class="search-item" data-idx="${i}"><span class="si-title">${escHtml(j.t)}</span><span class="si-meta">${tierTag(j.r5)} ${j.po}pts</span></div>`
    ).join("");
    box.classList.add("active");
    box.querySelectorAll(".search-item").forEach((el,i) => {
      el.addEventListener("click", () => { showJournalCard(results[i]); box.classList.remove("active"); input.value = ""; });
    });
  }, 150));
  input.addEventListener("keydown", (e) => {
    const items = box.querySelectorAll(".search-item");
    if (!items.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); focusIdx = Math.min(focusIdx+1, items.length-1); items.forEach((el,i) => el.classList.toggle("focused", i===focusIdx)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); focusIdx = Math.max(focusIdx-1, 0); items.forEach((el,i) => el.classList.toggle("focused", i===focusIdx)); }
    else if (e.key === "Enter" && focusIdx >= 0) { items[focusIdx].click(); }
    else if (e.key === "Escape") { box.classList.remove("active"); input.blur(); }
  });
  input.addEventListener("blur", () => { setTimeout(() => box.classList.remove("active"), 200); });
}

// ═══ MODAL ═══
function showJournalCard(j) {
  const modal = document.getElementById("journalModal");
  const card = document.getElementById("modalCard");
  const bmActive = bookmarks.includes(j.t) ? "active" : "";
  const catStr = j.sc.length ? j.sc.join(", ") : "No SJR categories";
  const similar = findSimilar(j, 6);
  let simHtml = "";
  if (similar.length) {
    simHtml = '<div class="section-head" style="margin-top:20px">Similar Journals (Category Overlap)</div><div class="comps-grid">';
    similar.forEach(s => {
      simHtml += `<div class="comp-card" onclick="showJournalCard(ALL.find(x=>x.t===this.dataset.t)||REMOVED.find(x=>x.t===this.dataset.t))" data-t="${escHtml(s.t)}">` +
        `<div class="cc-title">${escHtml(s.t)}</div>` +
        `<div class="cc-meta">${tierTag(s.r5)}<span>Pctl ${s.sp!==null?s.sp.toFixed(1):"\u2014"}</span><span>${s.po} pts</span><span>${(s.sim*100).toFixed(0)}% overlap</span></div></div>`;
    });
    simHtml += "</div>";
  }
  // Build sparkline for SJR history
  const sjrSpk = j.sH ? sparkline(j.sH, 100, 22) : "";
  const citSpk = j.cy && j.cy.length > 1 ? sparkline(j.cy, 100, 22) : "";
  const trajHtml = abdcTrajectory(j);

  card.innerHTML =
    `<div class="modal-header"><h2>${escHtml(j.t)}</h2><button class="bookmark-btn ${bmActive}" onclick="toggleBookmark('${j.t.replace(/'/g,"\\'")}',this)">&#9733;</button><button class="modal-close" onclick="closeModal()">&times;</button></div>` +
    `<div class="modal-meta"><span>${escHtml(j.p)}</span>${badges(j)}${oaBadge(j)}${trendBadge(j)}${changeTag(j.ct)}${aiPolicyBadge(j)}${predSJRBadge(j)}</div>` +
    editorInfo(j) +
    citationMetrics(j) +
    `<div class="modal-grid">` +
    `<div class="modal-field"><div class="mf-label">ABDC 2025</div><div class="mf-value">${tierTag(j.r5)}</div></div>` +
    `<div class="modal-field"><div class="mf-label">ABDC 2022</div><div class="mf-value">${j.r2 ? tierTag(j.r2) : "\u2014"}</div></div>` +
    `<div class="modal-field"><div class="mf-label">SJR Percentile</div><div class="mf-value">${j.sp !== null ? j.sp.toFixed(1) : "\u2014"} ${sjrSpk}</div></div>` +
    `<div class="modal-field"><div class="mf-label">SJR Quartile</div><div class="mf-value">${j.sq || "\u2014"}</div></div>` +
    `<div class="modal-field"><div class="mf-label">SJR Score</div><div class="mf-value">${j.ss !== null ? j.ss.toFixed(3) : "\u2014"}</div></div>` +
    `<div class="modal-field"><div class="mf-label">H-Index (SJR)</div><div class="mf-value">${j.sh || "\u2014"}</div></div>` +
    `<div class="modal-field" style="border-left:3px solid var(--rust)"><div class="mf-label">Optimal Points</div><div class="mf-value">${j.po} <span style="font-size:.72rem;color:var(--muted)">via ${j.bs}</span></div></div>` +
    `<div class="modal-field"><div class="mf-label">ABDC Pts / SJR Pts</div><div class="mf-value">${j.pa} / ${j.ps}</div></div>` +
    (trajHtml ? `<div class="modal-field modal-full"><div class="mf-label">ABDC Trajectory</div><div class="mf-value">${trajHtml}</div></div>` : "") +
    (citSpk ? `<div class="modal-field modal-full"><div class="mf-label">Citation Trend (10yr)</div><div class="mf-value">${citSpk}</div></div>` : "") +
    `<div class="modal-field modal-full"><div class="mf-label">SJR Categories</div><div class="mf-value" style="font-size:.78rem;font-weight:400">${catStr}</div></div>` +
    `</div>` + simHtml;
  modal.classList.add("active");
}
function showJournal(title) { var j = ALL.find(x => x.t === title) || REMOVED.find(x => x.t === title); if (j) showJournalCard(j); }
function closeModal() { document.getElementById("journalModal").classList.remove("active"); }
document.getElementById("journalModal").addEventListener("click", (e) => { if (e.target === e.currentTarget) closeModal(); });

// ═══ BOOKMARKS ═══
function toggleBookmark(title, btn) {
  const idx = bookmarks.indexOf(title);
  if (idx >= 0) { bookmarks.splice(idx, 1); if(btn) btn.classList.remove("active"); }
  else { bookmarks.push(title); if(btn) btn.classList.add("active"); }
  localStorage.setItem("thegame-bm", JSON.stringify(bookmarks));
  renderBookmarks();
}
function renderBookmarks() {
  const sec = document.getElementById("bmSection");
  const list = document.getElementById("bmList");
  if (!bookmarks.length) { sec.style.display = "none"; return; }
  sec.style.display = "block";
  list.innerHTML = bookmarks.map(t =>
    `<div class="bm-item" onclick="showJournalCard(ALL.find(j=>j.t==='${t.replace(/'/g,"\\'")}'))">${escHtml(t)}</div>`
  ).join("");
}

// ═══ KEYBOARD ═══
function setupKeyboard() {
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") return;
    if (e.key === "/" && !e.ctrlKey) { e.preventDefault(); document.getElementById("globalSearch").focus(); }
    if (e.key === "Escape") closeModal();
    if (e.key >= "1" && e.key <= "9" && !e.ctrlKey && !e.altKey) {
      const btns = document.querySelectorAll(".nav-btn");
      const idx = parseInt(e.key) - 1;
      if (btns[idx]) btns[idx].click();
    }
    if (e.key === "0" && !e.ctrlKey && !e.altKey) {
      const btns = document.querySelectorAll(".nav-btn");
      if (btns[9]) btns[9].click();
    }
  });
}

// ═══ LANDSCAPE ═══
function updateLandscape() {
  const jj = filterJournals(currentField);
  const matched = jj.filter(j => j.sm);
  const tierDist = {};
  TIERS.forEach(t => tierDist[t] = jj.filter(j => j.r5===t).length);
  const ptsDist = {};
  [13,10,8,5].forEach(p => ptsDist[p] = jj.filter(j => j.po===p).length);
  const arb = jj.filter(j => j.bs==="SJR").length;
  const boardSet = new Set(BOARDS.map(b => b.t));
  const withBoards = jj.filter(j => boardSet.has(j.t)).length;

  document.getElementById("landscapeStats").innerHTML =
    `<div class="stat-card accent"><div class="label">Journals</div><div class="value">${jj.length}</div><div class="sub">${pct(matched.length,jj.length)}% SJR matched</div></div>` +
    `<div class="stat-card"><div class="label">A* / A</div><div class="value">${tierDist["A*"]} / ${tierDist["A"]}</div><div class="sub">${pct(tierDist["A*"]+tierDist["A"],jj.length)}% upper tier</div></div>` +
    `<div class="stat-card"><div class="label">B / C</div><div class="value">${tierDist["B"]} / ${tierDist["C"]}</div><div class="sub">${pct(tierDist["B"]+tierDist["C"],jj.length)}% lower tier</div></div>` +
    `<div class="stat-card sage-accent"><div class="label">Arbitrage</div><div class="value">${arb}</div><div class="sub">${pct(arb,jj.length)}% SJR > ABDC</div></div>` +
    `<div class="stat-card"><div class="label">13-pt Journals</div><div class="value">${ptsDist[13]}</div><div class="sub">${pct(ptsDist[13],jj.length)}% of field</div></div>` +
    `<div class="stat-card"><div class="label">With Boards</div><div class="value">${withBoards}</div><div class="sub">${pct(withBoards,jj.length)}% editorial data</div></div>`;

  buildHeatmap(jj);
  buildQualitySpread(matched);
  buildCategoryTable(matched);
}

function buildHeatmap(jj) {
  const container = document.getElementById("heatmapContainer");
  const drilldown = document.getElementById("heatmapDrilldown");
  const cols = [...QUARTILES, "No SJR"];
  const grid = {};
  let maxVal = 0;
  TIERS.forEach(t => {
    grid[t] = {};
    cols.forEach(q => {
      let list;
      if (q === "No SJR") list = jj.filter(j => j.r5===t && !j.sm);
      else list = jj.filter(j => j.r5===t && j.sq===q);
      grid[t][q] = list;
      if (list.length > maxVal) maxVal = list.length;
    });
  });
  window._hmGrid = grid;
  const tierColors = {"A*":"139,94,60","A":"166,124,82","B":"125,132,113","C":"158,150,136"};
  let html = '<div class="heatmap-grid" style="grid-template-columns:80px repeat('+cols.length+',1fr)">';
  html += '<div></div>';
  cols.forEach(q => { html += `<div class="heatmap-header">${q}</div>`; });
  TIERS.forEach(t => {
    html += `<div class="heatmap-header">${t}</div>`;
    cols.forEach(q => {
      const v = grid[t][q].length;
      const intensity = maxVal ? Math.max(.05, v/maxVal) : 0;
      const bg = `rgba(${tierColors[t]},${(intensity*.6+.04).toFixed(2)})`;
      const color = intensity > .4 ? "var(--ink)" : "var(--muted)";
      html += `<div class="heatmap-cell" style="background:${bg};color:${color}" onclick="drillHeatmap('${t}','${q}')"><div class="cell-count">${v}</div><div class="cell-label">${pct(v,jj.length)}%</div></div>`;
    });
  });
  html += '</div>';
  container.innerHTML = html;
  drilldown.innerHTML = "";
}

function drillHeatmap(tier, quartile) {
  const list = window._hmGrid[tier][quartile];
  const dd = document.getElementById("heatmapDrilldown");
  if (!list || !list.length) { dd.innerHTML = ""; return; }
  let html = `<div class="table-wrap" style="margin-top:12px"><div class="table-title">${tier} &times; ${quartile} <span class="count">${list.length} journals</span></div>`;
  html += '<table><thead><tr><th>Journal</th><th>SJR Pctl</th><th>Pts</th><th>Source</th></tr></thead><tbody>';
  list.sort((a,b) => (b.sp||0) - (a.sp||0)).forEach(j => {
    html += `<tr><td class="journal-name">${escHtml(j.t)}</td><td class="num">${j.sp!==null?j.sp.toFixed(1):"\u2014"}</td><td class="num">${j.po}</td><td class="mono">${j.bs}</td></tr>`;
  });
  html += '</tbody></table></div>';
  dd.innerHTML = html;
}

function buildQualitySpread(matched) {
  const container = document.getElementById("qualitySpread");
  let html = '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin-bottom:8px">';
  const tierColors = {"A*":"var(--tier-astar)","A":"var(--tier-a)","B":"var(--tier-b)","C":"var(--tier-c)"};
  TIERS.forEach(t => {
    const vals = matched.filter(j => j.r5===t && j.sp!==null).map(j => j.sp);
    const q = quartiles(vals);
    const mean = vals.length ? vals.reduce((a,b)=>a+b,0)/vals.length : 0;
    const std = vals.length > 1 ? Math.sqrt(vals.reduce((s,v) => s+Math.pow(v-mean,2),0)/(vals.length-1)) : 0;
    const wide = std > 20;
    html += `<div class="stat-card" style="border-left:3px solid ${tierColors[t]}">` +
      `<div class="label">${t}-Rated (${vals.length} journals)</div>` +
      `<div style="display:flex;align-items:center;gap:8px;margin:10px 0">` +
      `<div style="flex:1;height:24px;background:var(--cream);border-radius:3px;position:relative;overflow:visible">` +
      `<div style="position:absolute;left:${q.q1}%;right:${100-q.q3}%;top:4px;bottom:4px;background:${tierColors[t]};opacity:.25;border-radius:2px"></div>` +
      `<div style="position:absolute;left:${q.med}%;top:0;bottom:0;width:2px;background:${tierColors[t]}"></div>` +
      `<div style="position:absolute;left:${q.min}%;top:10px;bottom:10px;width:1px;background:var(--dust)"></div>` +
      `<div style="position:absolute;left:${q.max}%;top:10px;bottom:10px;width:1px;background:var(--dust)"></div>` +
      `</div></div>` +
      `<div style="display:flex;justify-content:space-between;font-family:var(--font-mono);font-size:.68rem;color:var(--muted)">` +
      `<span>${q.min.toFixed(0)}</span><span>Q1:${q.q1.toFixed(0)}</span><span>Med:${q.med.toFixed(0)}</span><span>Q3:${q.q3.toFixed(0)}</span><span>${q.max.toFixed(0)}</span></div>` +
      `<div style="font-size:.68rem;color:${wide?'var(--rust)':'var(--muted)'};margin-top:4px;font-family:var(--font-mono)">` +
      `SD: ${std.toFixed(1)}${wide ? " \u2014 wide spread, heterogeneous tier" : ""}</div></div>`;
  });
  html += '</div>';
  container.innerHTML = html;
}

function buildCategoryTable(matched) {
  const catMap = {};
  matched.forEach(j => {
    j.sc.forEach(c => {
      if (!catMap[c]) catMap[c] = {count:0,tiers:new Set()};
      catMap[c].count++;
      catMap[c].tiers.add(j.r5);
    });
  });
  const cats = Object.entries(catMap).sort((a,b) => b[1].count - a[1].count).slice(0,15);
  let html = `<div class="table-title">SJR Category Distribution <span class="count">${Object.keys(catMap).length} unique categories</span></div>`;
  html += '<table class="sortable"><thead><tr><th>Category</th><th>Journals</th><th>Spans Tiers</th></tr></thead><tbody>';
  cats.forEach(([name,data]) => {
    const tierStr = [...data.tiers].sort().join(", ");
    html += `<tr><td>${name}</td><td class="num">${data.count}</td><td class="mono">${tierStr}</td></tr>`;
  });
  html += '</tbody></table>';
  document.getElementById("categoryTable").innerHTML = html;
  initSortableTables();
}

// ═══ MISMATCH ═══
function updateMismatch() {
  const jj = filterJournals(currentField);
  const matched = jj.filter(j => j.sm && j.sp !== null);
  const undervalued = jj.filter(j => j.bs === "SJR").sort((a,b) => (b.ps-b.pa) - (a.ps-a.pa) || b.sp - a.sp);
  const thresholds = {"A*":80,"A":70,"B":50};
  const overvalued = matched.filter(j => {
    const thresh = thresholds[j.r5];
    return thresh && j.sp < thresh;
  }).sort((a,b) => (thresholds[b.r5] - b.sp) - (thresholds[a.r5] - a.sp));

  document.getElementById("mismatchStats").innerHTML =
    `<div class="stat-card accent"><div class="label">Undervalued</div><div class="value">${undervalued.length}</div><div class="sub">SJR > ABDC (point arbitrage)</div></div>` +
    `<div class="stat-card sage-accent"><div class="label">Overvalued</div><div class="value">${overvalued.length}</div><div class="sub">ABDC > SJR (downgrade risk)</div></div>` +
    `<div class="stat-card"><div class="label">Avg Arbitrage Gain</div><div class="value">${undervalued.length ? "+" + (undervalued.reduce((s,j)=>s+(j.ps-j.pa),0)/undervalued.length).toFixed(1) : "0"}</div><div class="sub">points per journal</div></div>` +
    `<div class="stat-card"><div class="label">SJR Matched</div><div class="value">${matched.length}</div><div class="sub">of ${jj.length} (${pct(matched.length,jj.length)}%)</div></div>`;

  buildScatter(matched);

  let html = `<div class="table-title">SJR Outperforms ABDC <span class="count">${undervalued.length} journals</span></div>`;
  html += '<table class="sortable"><thead><tr><th>Journal</th><th>ABDC</th><th>SJR Pctl</th><th>2yr Cite</th><th>Gap</th><th>Trend</th><th>Momentum</th></tr></thead><tbody>';
  undervalued.slice(0,30).forEach(j => {
    const mc = j.mc != null ? j.mc.toFixed(2) : "\u2014";
    html += `<tr><td class="journal-name">${escHtml(j.t)}</td><td>${tierTag(j.r5)}</td><td class="num">${j.sp !== null ? j.sp.toFixed(1) : "\u2014"}</td><td class="num">${mc}</td><td class="num" style="color:var(--up);font-weight:600">+${j.ps-j.pa}</td><td>${trendBadge(j)}</td><td>${changeTag(j.ct)}</td></tr>`;
  });
  html += '</tbody></table>';
  document.getElementById("undervaluedTable").innerHTML = html;

  html = `<div class="table-title">ABDC Exceeds SJR <span class="count">${overvalued.length} journals</span></div>`;
  html += '<table class="sortable"><thead><tr><th>Journal</th><th>ABDC</th><th>Expected Floor</th><th>SJR Pctl</th><th>Gap</th><th>Quartile</th></tr></thead><tbody>';
  overvalued.slice(0,30).forEach(j => {
    const thresh = thresholds[j.r5];
    const gap = thresh - j.sp;
    html += `<tr><td class="journal-name">${escHtml(j.t)}</td><td>${tierTag(j.r5)}</td><td class="num">${thresh}th</td><td class="num">${j.sp.toFixed(1)}</td><td class="num" style="color:var(--down);font-weight:600">-${gap.toFixed(1)}</td><td class="mono">${j.sq || "\u2014"}</td></tr>`;
  });
  html += '</tbody></table>';
  document.getElementById("overvaluedTable").innerHTML = html;
  initSortableTables();
}

function buildScatter(matched) {
  const svg = document.getElementById("scatterSvg");
  const tooltip = document.getElementById("scatterTooltip");
  const W = 760, H = 380, PAD = {t:30,r:30,b:45,l:55};
  const plotW = W-PAD.l-PAD.r, plotH = H-PAD.t-PAD.b;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const tierY = {"A*":0,"A":1,"B":2,"C":3};
  const tierLabelY = (t) => PAD.t + (tierY[t]+.5) * (plotH/4);
  const xScale = (pctl) => PAD.l + (pctl/100)*plotW;
  const thresholds = {"A*":80,"A":70,"B":50};
  let seed = 42;
  function seededRandom() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }
  let svgContent = '';
  svgContent += `<rect x="${PAD.l}" y="${PAD.t}" width="${xScale(50)-PAD.l}" height="${plotH}" fill="rgba(140,74,74,.04)"/>`;
  svgContent += `<rect x="${xScale(90)}" y="${PAD.t}" width="${xScale(100)-xScale(90)}" height="${plotH}" fill="rgba(90,114,71,.04)"/>`;
  svgContent += `<text x="${xScale(25)}" y="${PAD.t+14}" class="zone-label" text-anchor="middle">Overvalued Zone</text>`;
  svgContent += `<text x="${xScale(95)}" y="${PAD.t+14}" class="zone-label" text-anchor="middle">Premium Zone</text>`;
  [0,25,50,70,80,90,100].forEach(v => {
    const x = xScale(v);
    svgContent += `<line x1="${x}" y1="${PAD.t}" x2="${x}" y2="${PAD.t+plotH}" stroke="var(--dust)" stroke-width=".5" ${v===50||v===70||v===80||v===90 ? 'stroke-dasharray="4,3"' : ''}/>`;
    svgContent += `<text x="${x}" y="${H-8}" text-anchor="middle" fill="var(--muted)" font-size="10" font-family="var(--font-mono)">${v}</text>`;
  });
  svgContent += `<text x="${PAD.l+plotW/2}" y="${H}" text-anchor="middle" fill="var(--muted)" font-size="10" font-family="var(--font-mono)">SJR Within-Category Percentile</text>`;
  TIERS.forEach((t,i) => {
    const y = PAD.t + i*(plotH/4);
    if (i>0) svgContent += `<line x1="${PAD.l}" y1="${y}" x2="${PAD.l+plotW}" y2="${y}" stroke="var(--dust)" stroke-width=".5"/>`;
    svgContent += `<text x="${PAD.l-8}" y="${y+plotH/8+4}" text-anchor="end" fill="var(--muted)" font-size="11" font-weight="600" font-family="var(--font-display)">${t}</text>`;
    if (thresholds[t]) {
      const tx = xScale(thresholds[t]);
      svgContent += `<line x1="${tx}" y1="${y+4}" x2="${tx}" y2="${y+plotH/4-4}" stroke="var(--rust)" stroke-width="1.5" stroke-dasharray="3,3" opacity=".5"/>`;
    }
  });
  window._scatterData = matched;
  matched.forEach((j,i) => {
    if (tierY[j.r5] === undefined) return;
    const x = xScale(j.sp);
    const jitterAmt = (seededRandom()-.5)*((plotH/4)*.6);
    const y = tierLabelY(j.r5) + jitterAmt;
    const isSJR = j.bs === "SJR";
    const isOver = thresholds[j.r5] && j.sp < thresholds[j.r5];
    const color = isSJR ? "var(--up)" : isOver ? "var(--q4)" : "var(--stone)";
    const r = isSJR || isOver ? 4.5 : 3;
    const opacity = isSJR || isOver ? .8 : .3;
    svgContent += `<circle class="scatter-dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}" fill="${color}" opacity="${opacity}" data-idx="${i}" onclick="clickDot(event,${i})" onmouseenter="showTT(event,${i})" onmouseleave="maybeHideTT(${i})"/>`;
  });
  svg.innerHTML = svgContent;
}
function showTT(e, idx) {
  if (pinnedScatter !== null && pinnedScatter !== idx) return;
  const j = window._scatterData[idx];
  if (!j) return;
  const tt = document.getElementById("scatterTooltip");
  tt.innerHTML =
    `<div class="tt-title">${escHtml(j.t)}</div>` +
    `<div class="tt-row"><span class="tt-label">ABDC</span><span class="tt-value">${j.r5}</span></div>` +
    `<div class="tt-row"><span class="tt-label">SJR Pctl</span><span class="tt-value">${j.sp.toFixed(1)}</span></div>` +
    `<div class="tt-row"><span class="tt-label">Optimal</span><span class="tt-value">${j.po} pts via ${j.bs}</span></div>` +
    `${badges(j) ? '<div style="margin-top:6px">'+badges(j)+'</div>' : ''}` +
    `<div style="margin-top:6px;font-size:.68rem;color:var(--stone);cursor:pointer" onclick="showJournalCard(window._scatterData[${idx}]);pinnedScatter=null">Click dot to pin / click here for details</div>`;
  tt.style.display = "block";
  const container = document.getElementById("scatterContainer");
  const rect = container.getBoundingClientRect();
  tt.style.left = Math.min(e.clientX - rect.left + 14, rect.width - 330) + "px";
  tt.style.top = (e.clientY - rect.top - 10) + "px";
}
function maybeHideTT(idx) {
  if (pinnedScatter === idx) return;
  document.getElementById("scatterTooltip").style.display = "none";
}
function clickDot(e, idx) {
  e.stopPropagation();
  if (pinnedScatter === idx) { pinnedScatter = null; document.getElementById("scatterTooltip").style.display = "none"; return; }
  pinnedScatter = idx;
  showTT(e, idx);
}

// ═══ PORTFOLIO ═══
function scorePortfolio() {
  const input = document.getElementById("portfolioInput").value.trim();
  if (!input) return;
  localStorage.setItem("thegame-portfolio", input);

  let names;
  if (input.includes(",")) names = input.split(",").map(s => s.trim()).filter(Boolean);
  else names = input.split("\n").map(s => s.replace(/^\d+[.)\s]+/,"").trim()).filter(Boolean);

  const results = names.map(name => {
    const resolved = ABBREVS[name] || ABBREVS[name.toUpperCase()] || name;
    const lower = resolved.toLowerCase();
    let match = ALL.find(j => j.t.toLowerCase() === lower);
    if (!match) match = ALL.find(j => j.t.toLowerCase().includes(lower));
    if (!match) match = REMOVED.find(j => j.t.toLowerCase() === lower || j.t.toLowerCase().includes(lower));
    return { input: name, match, resolved };
  });

  const matched = results.filter(r => r.match);
  const unmatched = results.filter(r => !r.match);

  if (!matched.length) {
    document.getElementById("portfolioResults").style.display = "block";
    document.getElementById("portfolioScoreTable").innerHTML = '<div class="table-title">No matches found</div><p style="padding:16px;color:var(--muted)">Try full journal names or abbreviations (AMJ, SMJ, etc.).</p>';
    document.getElementById("portfolioSummary").innerHTML = "";
    document.getElementById("whatifSection").innerHTML = "";
    return;
  }

  document.getElementById("portfolioResults").style.display = "block";

  let html = `<div class="table-title">Publication Scores <span class="count">${matched.length} matched${unmatched.length ? ", "+unmatched.length+" unmatched" : ""}</span></div>`;
  html += '<table class="sortable"><thead><tr><th>#</th><th>Journal</th><th>ABDC</th><th>SJR Pctl</th><th>ABDC Pts</th><th>SJR Pts</th><th>Optimal</th><th>Claim Via</th></tr></thead><tbody>';
  matched.forEach((r,i) => {
    const j = r.match;
    const sourceTag = j.bs === "SJR" ? '<span class="tag tag-sjr">SJR</span>' : '<span class="tag tag-b">ABDC</span>';
    html += `<tr><td class="num">${i+1}</td><td class="journal-name">${escHtml(j.t)}</td><td>${tierTag(j.r5)}</td><td class="num">${j.sp !== null ? j.sp.toFixed(1) : "\u2014"}</td><td class="num">${j.pa}</td><td class="num">${j.ps}</td><td class="num" style="font-weight:700">${j.po}</td><td>${sourceTag}</td></tr>`;
  });
  const totalOpt = matched.reduce((s,r) => s+r.match.po, 0);
  html += `<tr style="background:var(--cream);font-weight:600"><td></td><td>TOTAL</td><td></td><td></td><td></td><td></td><td class="num" style="font-size:.95rem">${totalOpt}</td><td></td></tr>`;
  html += '</tbody></table>';
  if (unmatched.length) {
    html += '<div style="padding:12px 18px;font-size:.78rem;color:var(--muted)"><strong>Unmatched:</strong> ' + unmatched.map(r => r.input).join(", ") + '</div>';
  }
  document.getElementById("portfolioScoreTable").innerHTML = html;

  const pts = matched.map(r => r.match.po);
  const avg = totalOpt / matched.length;
  const med = median(pts);
  const abdc_only = matched.reduce((s,r) => s+r.match.pa, 0);
  const sjrClaimed = matched.filter(r => r.match.bs === "SJR").length;
  const effGain = abdc_only > 0 ? ((totalOpt - abdc_only)/abdc_only*100) : 0;

  document.getElementById("portfolioSummary").innerHTML =
    `<div class="stat-card accent"><div class="label">Total Optimal</div><div class="value">${totalOpt}</div><div class="sub">${matched.length} publications</div></div>` +
    `<div class="stat-card"><div class="label">Average</div><div class="value">${avg.toFixed(1)}</div><div class="sub">per publication</div></div>` +
    `<div class="stat-card"><div class="label">Median</div><div class="value">${med}</div><div class="sub">min ${Math.min(...pts)}, max ${Math.max(...pts)}</div></div>` +
    `<div class="stat-card sage-accent"><div class="label">Efficiency Gain</div><div class="value">+${effGain.toFixed(1)}%</div><div class="sub">${sjrClaimed} of ${matched.length} via SJR</div></div>`;

  const fieldFilter = currentField !== "all" ? currentField : null;
  const portfolioTitles = new Set(matched.map(r => r.match.t));
  let candidates = ALL.filter(j => !portfolioTitles.has(j.t) && j.sm);
  if (fieldFilter) candidates = candidates.filter(j => j.f === fieldFilter);
  candidates = candidates.map(j => {
    const newTotal = totalOpt + j.po;
    const newAvg = newTotal / (matched.length + 1);
    return Object.assign({}, j, { newAvg, gain: newAvg - avg });
  }).sort((a,b) => b.gain - a.gain).slice(0,8);

  let whtml = '<h3>If You Publish Next In\u2026</h3>';
  if (!candidates.length) {
    whtml += '<p style="color:var(--muted);font-size:.82rem;padding:8px 0">Select a field to see targeted recommendations.</p>';
  } else {
    candidates.forEach(c => {
      whtml += `<div class="whatif-item"><span class="arrow">+</span><span class="journal" style="cursor:pointer" onclick="showJournalCard(ALL.find(x=>x.t==='${c.t.replace(/'/g,"\\'")}'))">${escHtml(c.t)}</span><span style="color:var(--muted)">(${c.r5}, ${c.po} pts)</span><span style="flex:1"></span><span>avg ${avg.toFixed(1)}</span><span class="arrow">\u2192</span><span class="gain">${c.newAvg.toFixed(1)}</span></div>`;
    });
  }
  document.getElementById("whatifSection").innerHTML = whtml;
}

// ═══ DEEP DIVE ═══
function setupDeepDive() {
  const input = document.getElementById("ddSearch");
  const box = document.getElementById("ddResults");
  input.addEventListener("input", () => {
    const q = input.value.trim().toLowerCase();
    if (q.length < 2) { box.classList.remove("active"); return; }
    const resolved = ABBREVS[input.value.trim()] || ABBREVS[input.value.trim().toUpperCase()];
    let results;
    if (resolved) {
      const m = ALL.find(j => j.t === resolved);
      results = m ? [m] : [];
    } else {
      results = ALL.filter(j => j.t.toLowerCase().includes(q))
        .sort((a,b) => { const as = a.t.toLowerCase().startsWith(q)?0:1; const bs = b.t.toLowerCase().startsWith(q)?0:1; return as-bs||b.po-a.po; })
        .slice(0, 10);
    }
    if (!results.length) { box.classList.remove("active"); return; }
    box.innerHTML = results.map((j,i) =>
      `<div class="dd-result" data-idx="${i}">${escHtml(j.t)} <span style="color:var(--muted);font-size:.78rem">${tierTag(j.r5)} ${j.po}pts</span></div>`
    ).join("");
    box.classList.add("active");
    box.querySelectorAll(".dd-result").forEach((el,i) => {
      el.addEventListener("click", () => { showDeepDive(results[i]); box.classList.remove("active"); input.value = results[i].t; });
    });
  });
  input.addEventListener("keydown", (e) => { if (e.key === "Escape") box.classList.remove("active"); });
}

function showDeepDive(j) {
  const content = document.getElementById("ddContent");
  const similar = findSimilar(j, 8);
  const catStr = j.sc.length ? j.sc.join(", ") : "No SJR categories";
  const bmActive = bookmarks.includes(j.t) ? "active" : "";
  const sjrSpk = j.sH ? sparkline(j.sH, 120, 24) : "";

  let html = '<div class="stat-row">';
  html += `<div class="stat-card accent"><div class="label">Optimal Points</div><div class="value">${j.po}</div><div class="sub">via ${j.bs}</div></div>`;
  html += `<div class="stat-card"><div class="label">ABDC 2025</div><div class="value">${tierTag(j.r5)}</div><div class="sub">${j.r2 ? "was " + j.r2 : "new"} ${changeTag(j.ct)}</div></div>`;
  html += `<div class="stat-card"><div class="label">SJR Percentile</div><div class="value">${j.sp !== null ? j.sp.toFixed(1) : "\u2014"} ${sjrSpk}</div><div class="sub">${j.sq || ""} ${trendBadge(j)}</div></div>`;
  html += `<div class="stat-card"><div class="label">Publisher</div><div class="value" style="font-size:1rem">${escHtml(j.p)}</div></div>`;
  if (j.mc != null) {
    html += `<div class="stat-card sage-accent"><div class="label">2yr Citedness</div><div class="value">${j.mc.toFixed(2)}</div><div class="sub">IF proxy</div></div>`;
  }
  const turnLabel = j.xt ? (j.xt <= 90 ? "Fast" : j.xt <= 180 ? "Moderate" : "Slow") : null;
  const turnColor = j.xt ? (j.xt <= 90 ? 'var(--sage)' : j.xt <= 180 ? '#e8a935' : 'var(--q4)') : null;
  if (j.xt != null) {
    html += `<div class="stat-card" style="border-top:3px solid ${turnColor}"><div class="label">Review Speed</div><div class="value">${j.xt}d</div><div class="sub">${turnLabel}</div></div>`;
  }
  html += '</div>';

  html += '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:20px">';
  html += badges(j);
  html += oaBadge(j);
  html += `<button class="bookmark-btn ${bmActive}" onclick="toggleBookmark('${j.t.replace(/'/g,"\\'")}',this)" style="margin-left:auto">&#9733; ${bookmarks.includes(j.t) ? "Bookmarked" : "Bookmark"}</button>`;
  html += '</div>';

  // Editor info
  html += editorInfo(j);

  // Citation metrics card
  html += citationMetrics(j);

  // Full editorial board (collapsible sections)
  const ddBoard = getBoardForJournal(j);
  html += buildBoardSections(ddBoard);

  html += '<div class="modal-grid">';
  html += `<div class="modal-field"><div class="mf-label">ABDC Pts</div><div class="mf-value">${j.pa}</div></div>`;
  html += `<div class="modal-field"><div class="mf-label">SJR Pts</div><div class="mf-value">${j.ps}</div></div>`;
  html += `<div class="modal-field"><div class="mf-label">SJR Score</div><div class="mf-value">${j.ss !== null ? j.ss.toFixed(3) : "\u2014"}</div></div>`;
  html += `<div class="modal-field"><div class="mf-label">ISSN</div><div class="mf-value">${j.is || "\u2014"}</div></div>`;
  const trajHtml = abdcTrajectory(j);
  if (trajHtml) html += `<div class="modal-field modal-full"><div class="mf-label">ABDC Trajectory</div><div class="mf-value">${trajHtml}</div></div>`;
  html += `<div class="modal-field modal-full"><div class="mf-label">SJR Categories</div><div class="mf-value" style="font-size:.78rem;font-weight:400">${catStr}</div></div>`;
  html += '</div>';

  if (similar.length) {
    html += '<div class="section-head">Similar Journals (Category Overlap)</div>';
    html += '<div class="table-wrap"><table><thead><tr><th>Journal</th><th>ABDC</th><th>SJR Pctl</th><th>Pts</th><th>Overlap</th></tr></thead><tbody>';
    similar.forEach(s => {
      html += `<tr><td class="journal-name">${escHtml(s.t)}</td><td>${tierTag(s.r5)}</td><td class="num">${s.sp!==null?s.sp.toFixed(1):"\u2014"}</td><td class="num">${s.po}</td><td class="num">${(s.sim*100).toFixed(0)}%</td></tr>`;
    });
    html += '</tbody></table></div>';
  }

  content.innerHTML = html;
}

// ═══ RISING SIGNALS ═══
function classifySignal(j) {
  if (!j.sm || j.sp === null) return null;
  if (j.ct === "upgrade") {
    if (j.sp >= 80) return {tier:"rs",label:"Rising Star",desc:"Upgraded + SJR \u2265 80th"};
    if (j.sp >= 60) return {tier:"ri",label:"Rising",desc:"Upgraded + SJR 60\u201380th"};
    return null;
  }
  if (j.ct === "new") {
    if (j.sp >= 70) return {tier:"ns",label:"New & Strong",desc:"New inclusion + SJR \u2265 70th"};
    return null;
  }
  // Trajectory-based signal: rising SJR trend + high percentile
  if (j.sT === "rising" && j.sS > 0.05 && j.sp >= 85) {
    return {tier:"rs",label:"Rising Star",desc:"Rising SJR trajectory + \u2265 85th pctl"};
  }
  if (j.ct === "no_change" && j.sp >= 95) {
    return {tier:"pw",label:"Quiet Powerhouse",desc:"Unchanged + top 5% SJR"};
  }
  // Trajectory rising but not yet upgraded
  if (j.sT === "rising" && j.sS > 0.03 && j.sp >= 70 && j.ct === "no_change") {
    return {tier:"ri",label:"Rising",desc:"Rising SJR trajectory + \u2265 70th pctl"};
  }
  return null;
}

function updateSignals() {
  const jj = filterJournals(currentField);
  const signals = jj.map(j => { const s = classifySignal(j); return s ? Object.assign({}, j, {signal: s}) : null; }).filter(Boolean);
  const byTier = {rs:[], ri:[], ns:[], pw:[]};
  signals.forEach(s => byTier[s.signal.tier].push(s));

  document.getElementById("signalsStats").innerHTML =
    `<div class="stat-card accent"><div class="label">Rising Stars</div><div class="value">${byTier.rs.length}</div><div class="sub">Upgraded + high SJR</div></div>` +
    `<div class="stat-card"><div class="label">Rising</div><div class="value">${byTier.ri.length}</div><div class="sub">Upgraded + moderate SJR</div></div>` +
    `<div class="stat-card sage-accent"><div class="label">New & Strong</div><div class="value">${byTier.ns.length}</div><div class="sub">New + strong SJR</div></div>` +
    `<div class="stat-card"><div class="label">Quiet Powerhouses</div><div class="value">${byTier.pw.length}</div><div class="sub">Unchanged + top 5% SJR</div></div>`;

  let html = '<div class="table-wrap"><div class="table-title">All Signals <span class="count">' + signals.length + ' journals with momentum</span></div>';
  html += '<table class="sortable"><thead><tr><th>Journal</th><th>Signal</th><th>ABDC</th><th>SJR Pctl</th><th>SJR Trend</th><th>Citation Trend</th><th>Pts</th><th>Board Stability</th><th>Transition</th></tr></thead><tbody>';
  // Build turnover lookup
  var turnoverLookup = {};
  if (PRED && PRED.board_turnover && PRED.board_turnover.alerts) {
    PRED.board_turnover.alerts.forEach(function(a) { turnoverLookup[a.is] = a; turnoverLookup[a.t] = a; });
  }
  const order = {rs:0,ns:1,ri:2,pw:3};
  signals.sort((a,b) => order[a.signal.tier] - order[b.signal.tier] || (b.sp||0) - (a.sp||0));
  signals.forEach(s => {
    const spk = s.sH ? sparkline(s.sH, 60, 16) : "";
    const citSpk = s.cy && s.cy.length > 1 ? sparkline(s.cy, 60, 16) : "";
    // Citation momentum badge
    let citMomentum = "";
    if (s.cy && s.cy.length >= 3) {
      const sorted = s.cy.slice().sort((a,b) => a.year - b.year);
      const recent = sorted.slice(-3).map(e => e.cited_by_count || 0);
      const slope = recent[2] - recent[0];
      const avg = (recent[0] + recent[1] + recent[2]) / 3;
      if (avg > 0) {
        const pctChange = slope / avg;
        citMomentum = pctChange > 0.15 ? ' <span class="tag tag-up" style="font-size:.6rem">\u2197 Accel</span>' :
                      pctChange < -0.15 ? ' <span class="tag tag-down" style="font-size:.6rem">\u2198 Decel</span>' :
                      ' <span class="tag" style="font-size:.6rem;background:var(--cream);color:var(--muted)">\u2192 Stable</span>';
      }
    }
    // Board stability badge
    var turnInfo = turnoverLookup[s.is] || turnoverLookup[s.t];
    var stabilityBadge = '<span style="color:var(--muted);font-size:.72rem">Stable</span>';
    if (turnInfo) {
      if (turnInfo.new_eic) stabilityBadge = '<span style="color:#c0392b;font-weight:600;font-size:.72rem">New Leadership</span>';
      else if (turnInfo.pct > 15) stabilityBadge = '<span style="color:#f39c12;font-weight:600;font-size:.72rem">Churning (' + turnInfo.pct + '%)</span>';
      else stabilityBadge = '<span style="color:#27ae60;font-size:.72rem">Minor (' + turnInfo.pct + '%)</span>';
    }
    html += `<tr><td class="journal-name">${escHtml(s.t)}</td><td><span class="signal signal-${s.signal.tier}">${s.signal.label}</span></td><td>${tierTag(s.r5)}</td><td class="num">${s.sp.toFixed(1)}</td><td><span style="font-size:.55rem;color:var(--muted);display:block">SJR</span>${spk} ${trendBadge(s)}</td><td>${citSpk ? '<span style="font-size:.55rem;color:var(--muted);display:block">Cites</span>' + citSpk + citMomentum : '\u2014'}</td><td class="num">${s.po}</td><td>${stabilityBadge}</td><td class="mono">${s.tr || "\u2014"}</td></tr>`;
  });
  html += '</tbody></table></div>';
  document.getElementById("signalsContent").innerHTML = html;
  initSortableTables();

  // ═══ B/C MOMENTUM DEEP DIVE (folded from Rising B/C view) ═══
  if (U3) {
    var bcJJ = U3.journals;
    var fieldFilter = currentField;
    if (fieldFilter && fieldFilter !== 'all') {
      bcJJ = bcJJ.filter(function(j) {
        var mj = JOURNALS[j.j];
        return mj && mj.f === fieldFilter;
      });
    }
    var bcRising = bcJJ.filter(function(j){ return j.ri; });
    var bcFlat = bcJJ.filter(function(j){ return !j.ri; });
    var bcHtml = '<div class="section-head" style="margin-top:32px">B/C Momentum Deep Dive</div>';
    bcHtml += '<div class="gk-section-sub">Which B- and C-rated journals are gaining SJR momentum? ' + bcRising.length + ' rising vs ' + bcFlat.length + ' flat/declining.</div>';

    // Distance to A comparison
    var risingWithDist = bcRising.filter(function(j){return j.da !== null && j.da !== undefined;});
    var flatWithDist = bcFlat.filter(function(j){return j.da !== null && j.da !== undefined;});
    if (risingWithDist.length >= 3 && flatWithDist.length >= 3) {
      var risingMeanDist = risingWithDist.reduce(function(s,j){return s+j.da;},0) / risingWithDist.length;
      var flatMeanDist = flatWithDist.reduce(function(s,j){return s+j.da;},0) / flatWithDist.length;
      var maxDist = Math.max(risingMeanDist, flatMeanDist);
      bcHtml += '<div style="display:flex;gap:16px;margin:12px 0">';
      bcHtml += '<div style="flex:1;background:var(--warm-white);border-radius:var(--radius);padding:16px;border:1px solid var(--dust)">';
      bcHtml += '<div style="font-size:.75rem;color:var(--muted);margin-bottom:6px">Rising B/C (n=' + risingWithDist.length + ')</div>';
      bcHtml += '<div style="height:24px;background:var(--cream);border-radius:4px;overflow:hidden"><div style="height:100%;width:' + (risingMeanDist/maxDist*100) + '%;background:var(--up);border-radius:4px"></div></div>';
      bcHtml += '<div style="font-family:var(--font-mono);font-size:.85rem;margin-top:4px">' + risingMeanDist.toFixed(3) + ' dist to A centroid</div></div>';
      bcHtml += '<div style="flex:1;background:var(--warm-white);border-radius:var(--radius);padding:16px;border:1px solid var(--dust)">';
      bcHtml += '<div style="font-size:.75rem;color:var(--muted);margin-bottom:6px">Flat/Declining B/C (n=' + flatWithDist.length + ')</div>';
      bcHtml += '<div style="height:24px;background:var(--cream);border-radius:4px;overflow:hidden"><div style="height:100%;width:' + (flatMeanDist/maxDist*100) + '%;background:var(--down);border-radius:4px"></div></div>';
      bcHtml += '<div style="font-family:var(--font-mono);font-size:.85rem;margin-top:4px">' + flatMeanDist.toFixed(3) + ' dist to A centroid</div></div>';
      bcHtml += '</div>';
    }

    // Sortable table
    bcHtml += '<div class="table-wrap"><table class="sortable"><thead><tr>';
    bcHtml += '<th>Journal</th><th>Rating</th><th data-sort="num">SJR Slope</th><th data-sort="num">Board Size</th><th data-sort="num">Elite %</th><th data-sort="num">Multi-Board</th><th data-sort="num">Dist to A</th><th>Status</th>';
    bcHtml += '</tr></thead><tbody>';
    bcJJ.sort(function(a,b){ return b.sl - a.sl; });
    bcJJ.forEach(function(j) {
      var statusClass = j.ri ? 'up' : 'down';
      var statusLabel = j.ri ? 'Rising' : 'Flat/Declining';
      bcHtml += '<tr>';
      bcHtml += '<td class="journal-name">' + j.j + '</td>';
      bcHtml += '<td>' + j.r + '</td>';
      bcHtml += '<td class="mono">' + j.sl.toFixed(4) + '</td>';
      bcHtml += '<td class="mono">' + (j.bs || '\u2014') + '</td>';
      bcHtml += '<td class="mono">' + (j.es !== null ? j.es.toFixed(3) : '\u2014') + '</td>';
      bcHtml += '<td class="mono">' + (j.mb !== null ? j.mb.toFixed(3) : '\u2014') + '</td>';
      bcHtml += '<td class="mono">' + (j.da !== null ? j.da.toFixed(3) : '\u2014') + '</td>';
      bcHtml += '<td><span class="pill ' + statusClass + '">' + statusLabel + '</span></td>';
      bcHtml += '</tr>';
    });
    bcHtml += '</tbody></table></div>';

    document.getElementById("signalsContent").insertAdjacentHTML('beforeend', bcHtml);
    initSortableTables();
  }
}

// ═══ PRESTIGE LISTS ═══
let prestigeFilter = "any";
function updatePrestige() {
  const jj = filterJournals(currentField);
  const ft = jj.filter(j => j.ft);
  const ut = jj.filter(j => j.ut);
  const abs4s = jj.filter(j => j.ab === "4*");
  const abs4 = jj.filter(j => j.ab === "4");
  const abs3 = jj.filter(j => j.ab === "3");
  const anyPrestige = jj.filter(j => j.ft || j.ut || j.ab);
  const multi = jj.filter(j => (j.ft?1:0) + (j.ut?1:0) + (j.ab==="4*"?1:0) >= 2);

  document.getElementById("prestigeStats").innerHTML =
    `<div class="stat-card accent"><div class="label">FT50</div><div class="value">${ft.length}</div><div class="sub">Financial Times list</div></div>` +
    `<div class="stat-card"><div class="label">UTD24</div><div class="value">${ut.length}</div><div class="sub">UT Dallas list</div></div>` +
    `<div class="stat-card sage-accent"><div class="label">ABS 4*</div><div class="value">${abs4s.length}</div><div class="sub">World elite journals</div></div>` +
    `<div class="stat-card"><div class="label">Multi-List</div><div class="value">${multi.length}</div><div class="sub">On 2+ prestige lists</div></div>`;

  const filters = [
    {id:"any",label:"Any Prestige ("+anyPrestige.length+")"},
    {id:"ft50",label:"FT50 ("+ft.length+")"},
    {id:"utd24",label:"UTD24 ("+ut.length+")"},
    {id:"abs4s",label:"ABS 4* ("+abs4s.length+")"},
    {id:"abs4",label:"ABS 4 ("+abs4.length+")"},
    {id:"abs3",label:"ABS 3 ("+abs3.length+")"},
    {id:"multi",label:"Multi-List ("+multi.length+")"},
  ];
  document.getElementById("prestigeFilters").innerHTML = filters.map(f =>
    `<button class="pf-btn ${f.id===prestigeFilter?'active':''}" onclick="prestigeFilter='${f.id}';updatePrestige()">${f.label}</button>`
  ).join("");

  let filtered;
  if (prestigeFilter === "ft50") filtered = ft;
  else if (prestigeFilter === "utd24") filtered = ut;
  else if (prestigeFilter === "abs4s") filtered = abs4s;
  else if (prestigeFilter === "abs4") filtered = abs4;
  else if (prestigeFilter === "abs3") filtered = abs3;
  else if (prestigeFilter === "multi") filtered = multi;
  else filtered = anyPrestige;

  filtered.sort((a,b) => b.po - a.po || (b.sp||0) - (a.sp||0));

  let html = '<div class="table-wrap"><div class="table-title">Prestige List Journals <span class="count">' + filtered.length + ' journals</span></div>';
  html += '<table class="sortable"><thead><tr><th>Journal</th><th>ABDC</th><th>SJR Pctl</th><th>Pts</th><th>FT50</th><th>UTD24</th><th>ABS</th></tr></thead><tbody>';
  filtered.forEach(j => {
    const ftMark = j.ft ? '<span class="badge badge-ft50">FT50</span>' : '';
    const utMark = j.ut ? '<span class="badge badge-utd24">UTD24</span>' : '';
    const absMark = j.ab ? '<span class="badge badge-abs">'+j.ab+'</span>' : '';
    html += `<tr><td class="journal-name">${escHtml(j.t)}</td><td>${tierTag(j.r5)}</td><td class="num">${j.sp!==null?j.sp.toFixed(1):"\u2014"}</td><td class="num">${j.po}</td><td>${ftMark}</td><td>${utMark}</td><td>${absMark}</td></tr>`;
  });
  html += '</tbody></table></div>';
  document.getElementById("prestigeContent").innerHTML = html;
  initSortableTables();
}

// ═══ EDITORIAL BOARDS ═══
let editorRoleFilter = "all";
let editorSearchQuery = "";

function updateEditors() {
  if (!BOARDS.length) {
    document.getElementById("editorsStats").innerHTML = '<div class="stat-card"><div class="label">No Data</div><div class="value">0</div><div class="sub">Run editorial board collection first</div></div>';
    return;
  }

  // Build journal tier lookup
  const jTierLookup = {};
  ALL.forEach(j => { jTierLookup[j.t] = j.r; if (j.is) jTierLookup[j.is] = j.r; });

  // Apply tier filter
  if (typeof editorTierFilter === "undefined") window.editorTierFilter = "all";

  // Flatten all board members with journal context
  const allMembers = [];
  BOARDS.forEach(bj => {
    const jTier = jTierLookup[bj.is] || jTierLookup[bj.t] || "?";
    if (editorTierFilter !== "all" && jTier !== editorTierFilter) return;
    bj.b.forEach(m => {
      allMembers.push({
        name: m.n,
        role: m.r,
        institution: m.i,
        institution_tier: m.it,
        aau_member: m.aau === true,
        department: m.d,
        keywords: m.k,
        journal: bj.t,
        issn: bj.is,
        journalTier: jTier
      });
    });
  });

  // Find multi-board editors
  const personJournals = {};
  allMembers.forEach(m => {
    const key = m.name.toLowerCase();
    if (!personJournals[key]) personJournals[key] = {name: m.name, journals: new Set(), roles: new Set(), institution: m.institution};
    personJournals[key].journals.add(m.journal);
    personJournals[key].roles.add(m.role);
    if (m.institution && !personJournals[key].institution) personJournals[key].institution = m.institution;
  });
  const multiBoard = Object.values(personJournals).filter(p => p.journals.size >= 2).sort((a,b) => b.journals.size - a.journals.size);

  // Institution counts
  const instCounts = {};
  allMembers.forEach(m => {
    if (!m.institution) return;
    const inst = m.institution;
    if (!instCounts[inst]) instCounts[inst] = {name: inst, count: 0, journals: new Set()};
    instCounts[inst].count++;
    instCounts[inst].journals.add(m.journal);
  });
  const topInst = Object.values(instCounts).sort((a,b) => b.count - a.count).slice(0, 20);

  // Role distribution
  const roleCounts = {editor_in_chief:0, senior_editor:0, associate_editor:0, board_member:0, advisory:0};
  allMembers.forEach(m => { if (roleCounts[m.role] !== undefined) roleCounts[m.role]++; });

  // Stats
  document.getElementById("editorsStats").innerHTML =
    `<div class="stat-card accent"><div class="label">Board Members</div><div class="value">${allMembers.length}</div><div class="sub">across ${BOARDS.length} journals</div></div>` +
    `<div class="stat-card"><div class="label">Multi-Board</div><div class="value">${multiBoard.length}</div><div class="sub">serving on 2+ journals</div></div>` +
    `<div class="stat-card sage-accent"><div class="label">Institutions</div><div class="value">${Object.keys(instCounts).length}</div><div class="sub">represented</div></div>` +
    `<div class="stat-card"><div class="label">EICs + SEs</div><div class="value">${roleCounts.editor_in_chief + roleCounts.senior_editor}</div><div class="sub">top editorial positions</div></div>`;

  // Count AAU members
  const aauCount = allMembers.filter(m => m.aau_member).length;

  // Filters
  const filterOpts = [
    {id:"all",label:"All Roles ("+allMembers.length+")"},
    {id:"editor_in_chief",label:"EIC ("+roleCounts.editor_in_chief+")"},
    {id:"senior_editor",label:"Senior Ed ("+roleCounts.senior_editor+")"},
    {id:"associate_editor",label:"Assoc Ed ("+roleCounts.associate_editor+")"},
    {id:"board_member",label:"ERB ("+roleCounts.board_member+")"},
    {id:"advisory",label:"Advisory ("+roleCounts.advisory+")"},
  ];
  let filtersHtml = filterOpts.map(f =>
    `<button class="pf-btn ${f.id===editorRoleFilter?'active':''}" onclick="editorRoleFilter='${f.id}';window._edPage=1;updateEditors()">${f.label}</button>`
  ).join("");

  // Add tier filter
  const tierOpts = ["all","A*","A","B","C"];
  filtersHtml += '<span style="margin-left:16px;font-size:.72rem;color:var(--muted)">Tier:</span>';
  tierOpts.forEach(t => {
    filtersHtml += `<button class="pf-btn ${t===editorTierFilter?'active':''}" onclick="editorTierFilter='${t}';window._edPage=1;updateEditors()" style="padding:2px 8px;font-size:.72rem">${t === "all" ? "All" : t}</button>`;
  });

  // Add AAU checkbox filter
  if (typeof editorAAUFilter === "undefined") window.editorAAUFilter = false;
  filtersHtml += `<label style="margin-left:16px;font-size:.78rem;display:inline-flex;align-items:center;cursor:pointer">
    <input type="checkbox" id="editorAAUCheckbox" ${editorAAUFilter?'checked':''}
      onchange="window.editorAAUFilter=this.checked;window._edPage=1;updateEditors()"
      style="margin-right:4px">AAU Members Only (${aauCount})</label>`;

  document.getElementById("editorFilters").innerHTML = filtersHtml;

  // Search input
  const searchInput = document.getElementById("editorSearch");
  if (!searchInput._bound) {
    let _edDebounce; searchInput.addEventListener("input", () => { clearTimeout(_edDebounce); _edDebounce = setTimeout(() => { editorSearchQuery = searchInput.value.trim().toLowerCase(); window._edPage=1; updateEditors(); }, 150); });
    searchInput._bound = true;
  }

  // Filter members
  let filtered = allMembers;
  if (editorRoleFilter !== "all") filtered = filtered.filter(m => m.role === editorRoleFilter);
  if (editorAAUFilter) filtered = filtered.filter(m => m.aau_member === true);
  if (editorSearchQuery.length >= 2) {
    filtered = filtered.filter(m =>
      m.name.toLowerCase().includes(editorSearchQuery) ||
      (m.institution && m.institution.toLowerCase().includes(editorSearchQuery)) ||
      (m.keywords && m.keywords.some(k => k.toLowerCase().includes(editorSearchQuery)))
    );
  }

  // Sort by role importance then name
  const roleOrder = {editor_in_chief:0, senior_editor:1, associate_editor:2, board_member:3, advisory:4};
  filtered.sort((a,b) => roleOrder[a.role] - roleOrder[b.role] || a.name.localeCompare(b.name));

  // Main table with load-more pagination
  const PAGE_SIZE = 200;
  if (typeof window._edPage === "undefined") window._edPage = 1;
  const showCount = Math.min(filtered.length, window._edPage * PAGE_SIZE);
  const shown = filtered.slice(0, showCount);
  let thtml = '<div class="table-wrap"><div class="table-title">Board Members <span class="count">' + filtered.length + (showCount < filtered.length ? " (showing " + showCount + ")" : "") + '</span></div>';
  thtml += '<table class="sortable"><thead><tr><th>Name</th><th>Role</th><th>Institution</th><th>Keywords</th><th>Journal</th></tr></thead><tbody>';
  shown.forEach(m => {
    const mb = personJournals[m.name.toLowerCase()];
    const multiBadge = mb && mb.journals.size >= 2 ? ` <span class="multi-badge">${mb.journals.size} boards</span>` : "";
    const aauBadge = m.aau_member && (m.institution_tier === 'R1' || m.institution_tier === 'R1_elite') ? ' <span class="aau-badge" title="AAU Member">AAU</span>' : "";
    const kwHtml = m.keywords && m.keywords.length ? m.keywords.slice(0,3).map(k => `<span class="kw-tag">${escHtml(k)}</span>`).join("") : "";
    thtml += `<tr><td class="journal-name" style="cursor:default">${escHtml(m.name)}${multiBadge}${aauBadge}</td><td>${roleTag(m.role)}</td><td>${m.institution ? escHtml(m.institution) : '\u2014'}</td><td>${kwHtml}</td><td class="journal-name">${escHtml(m.journal)}</td></tr>`;
  });
  thtml += '</tbody></table>';
  if (showCount < filtered.length) {
    thtml += `<div style="text-align:center;padding:12px"><button class="pf-btn" onclick="window._edPage++;updateEditors()" style="padding:6px 24px">Load More (${filtered.length - showCount} remaining)</button></div>`;
  }
  thtml += '</div>';

  // Sidebar: multi-board editors (with journal names) + top keywords + top institutions + donut
  let shtml = '<div class="editors-sidebar-card"><h4>Multi-Board Editors</h4>';
  if (multiBoard.length) {
    multiBoard.slice(0, 15).forEach(p => {
      const jList = [...p.journals];
      const jnames = jList.map(j => j.replace(/^(Journal of |Academy of Management )/, "").substring(0,20)).join(", ");
      const jTitle = escHtml(jList.join(", "));
      shtml += '<div class="sidebar-list-item"><span class="sl-name">' + escHtml(p.name) + '</span><span class="sl-count" title="' + jTitle + '">' + p.journals.size + ' boards</span><div style="font-size:.66rem;color:var(--muted);margin-top:1px">' + escHtml(jnames) + '</div></div>';
    });
  } else {
    shtml += '<div style="color:var(--muted);font-size:.78rem">No multi-board editors found</div>';
  }
  shtml += '</div>';

  // Top Keywords sidebar
  const kwCounts = {};
  allMembers.forEach(m => { if (m.keywords) m.keywords.forEach(k => { const kl = k.toLowerCase(); kwCounts[kl] = (kwCounts[kl]||0) + 1; }); });
  const topKw = Object.entries(kwCounts).sort((a,b) => b[1] - a[1]).slice(0, 15);
  if (topKw.length) {
    shtml += '<div class="editors-sidebar-card"><h4>Top Research Topics</h4>';
    topKw.forEach(([kw, cnt]) => {
      const safeKw = kw.replace(/'/g, "\\'").replace(/"/g, "&quot;");
      shtml += '<div class="sidebar-list-item" style="cursor:pointer" onclick="document.getElementById(\'editorSearch\').value=\'' + safeKw + '\';editorSearchQuery=\'' + safeKw + '\';window._edPage=1;updateEditors()"><span class="sl-name">' + escHtml(kw) + '</span><span class="sl-count">' + cnt + '</span></div>';
    });
    shtml += '</div>';
  }

  shtml += '<div class="editors-sidebar-card"><h4>Top Institutions</h4>';
  topInst.slice(0, 12).forEach(inst => {
    shtml += `<div class="sidebar-list-item"><span class="sl-name">${escHtml(inst.name)}</span><span class="sl-count">${inst.count} seats</span></div>`;
  });
  shtml += '</div>';

  // Donut chart (SVG)
  const donutColors = ["#8b5e3c","#a67c52","#7d8471","#9e9688","#3d6b8a"];
  const donutLabels = ["EIC","Senior Ed","Assoc Ed","ERB","Advisory"];
  const donutValues = [roleCounts.editor_in_chief, roleCounts.senior_editor, roleCounts.associate_editor, roleCounts.board_member, roleCounts.advisory];
  const total = donutValues.reduce((a,b) => a+b, 0);
  let angle = 0;
  let paths = "";
  donutValues.forEach((v,i) => {
    if (v === 0) return;
    const pct = v / total;
    const startAngle = angle;
    angle += pct * 360;
    const endAngle = angle;
    const x1 = 50 + 40 * Math.cos((startAngle - 90) * Math.PI / 180);
    const y1 = 50 + 40 * Math.sin((startAngle - 90) * Math.PI / 180);
    const x2 = 50 + 40 * Math.cos((endAngle - 90) * Math.PI / 180);
    const y2 = 50 + 40 * Math.sin((endAngle - 90) * Math.PI / 180);
    const largeArc = pct > 0.5 ? 1 : 0;
    paths += `<path d="M50,50 L${x1},${y1} A40,40 0 ${largeArc},1 ${x2},${y2} Z" fill="${donutColors[i]}"/>`;
  });
  shtml += '<div class="editors-sidebar-card"><h4>Role Distribution</h4><div class="donut-wrap">';
  shtml += `<svg viewBox="0 0 100 100" width="90" height="90">${paths}<circle cx="50" cy="50" r="22" fill="var(--warm-white)"/></svg>`;
  shtml += '<div class="donut-legend">';
  donutLabels.forEach((label,i) => {
    if (donutValues[i] === 0) return;
    shtml += `<div class="donut-legend-item"><span class="dot" style="background:${donutColors[i]}"></span>${label}: ${donutValues[i]}</div>`;
  });
  shtml += '</div></div></div>';

  // Layout with grid
  document.getElementById("editorsContent").innerHTML = '<div class="editors-grid"><div>' + thtml + '</div><div>' + shtml + '</div></div>';
  initSortableTables();
}

// ═══ EDITORIAL NETWORKS (VIEW 9) ═══
function updateNetwork() {
  if (!BOARDS.length) {
    document.getElementById("networkStats").innerHTML = '<div class="stat-card"><div class="label">No Data</div><div class="value">0</div><div class="sub">Editorial board data required</div></div>';
    return;
  }

  const ROLE_WEIGHT = {editor_in_chief:5, senior_editor:4, associate_editor:3, board_member:2, advisory:1};
  function normalizeTierForDisplay(rawTier, instName) {
    if (rawTier && rawTier !== 'other') return rawTier;
    const n = (instName || '').toLowerCase();
    if (!n) return 'other';
    // Re-bucket obvious academic units that were left as "other".
    if (/(^|\\b)(university|universit[a-z]*|universidad|universidade|universite|polytechnic|state university|national university)(\\b|$)/.test(n)) return 'regional';
    if (/(^|\\b)(college|school|academy|institute of|department of)(\\b|$)/.test(n)) return 'teaching';
    return 'other';
  }
  const JABBR = {};
  BOARDS.forEach(bj => {
    const t = bj.t;
    const words = t.replace(/^(The |An? )/i,"").split(/[\s:]+/);
    let ab = "";
    if (t.includes("Administrative Science")) ab = "ASQ";
    else if (t.includes("Organization Science")) ab = "OS";
    else if (t.includes("Operations Research")) ab = "OR";
    else if (t.includes("Long Range")) ab = "LRP";
    else if (t.includes("Applied Psychology")) ab = "APIR";
    else if (t.includes("Research Policy")) ab = "RP";
    else if (t.includes("Global Strategy")) ab = "GSJ";
    else if (t.includes("Small Business")) ab = "SBE";
    else ab = words.filter(w => w.length > 2 && w[0] === w[0].toUpperCase()).map(w => w[0]).join("").substring(0,4);
    if (ab.length < 2) ab = t.substring(0,4).toUpperCase();
    JABBR[t] = ab;
  });

  // Build person map: lowercase name → {name, inst, tier, aau, journals: [{journal, role}], scholar data}
  const personMap = {};
  BOARDS.forEach(bj => {
    bj.b.forEach(m => {
      const key = m.n.toLowerCase().trim();
      const mtier = normalizeTierForDisplay(m.it || 'other', m.i || '');
      if (!personMap[key]) personMap[key] = {name: m.n, inst: m.i, tier: mtier, aau: false, journals: [], hIndex: null, cited: null, works: null, topics: null, smc: null};
      personMap[key].journals.push({journal: bj.t, role: m.r});
      if (m.i && !personMap[key].inst) { personMap[key].inst = m.i; personMap[key].tier = mtier; }
      if (m.aau && !personMap[key].aau) { personMap[key].aau = true; }
      if (m.sh && !personMap[key].hIndex) { personMap[key].hIndex = m.sh; personMap[key].cited = m.scb; personMap[key].works = m.sw; personMap[key].topics = m.st; personMap[key].smc = m.smc; }
    });
  });
  const uniquePeople = Object.keys(personMap).length;

  // Build network data: nodes and edges for journal connectivity graph
  const jNames = BOARDS.map(b => b.t);
  const N = jNames.length;

  // Build edge list (sparse structure)
  const edgesMap = {};
  Object.values(personMap).forEach(p => {
    if (p.journals.length < 2) return;
    for (let a = 0; a < p.journals.length; a++) {
      for (let b = a+1; b < p.journals.length; b++) {
        const j1 = p.journals[a].journal;
        const j2 = p.journals[b].journal;
        const edgeKey = [j1, j2].sort().join('||');
        if (!edgesMap[edgeKey]) {
          edgesMap[edgeKey] = {source: j1, target: j2, count: 0, people: []};
        }
        edgesMap[edgeKey].count++;
        edgesMap[edgeKey].people.push(p.name);
      }
    }
  });

  // Create nodes array
  const networkNodes = BOARDS.map(bj => ({
    id: bj.t,
    abbr: JABBR[bj.t] || bj.t.substring(0,10),
    size: bj.b.length,
    tier: (JOURNALS[bj.t] && JOURNALS[bj.t].r5) || 'C'
  }));

  // Create edges array (only keep edges with 2+ shared people for visibility)
  const networkEdges = Object.values(edgesMap)
    .filter(e => e.count >= 2)
    .map(e => ({source: e.source, target: e.target, count: e.count}));

  // For backwards compatibility, keep adj and sharedPeople for stats
  const adj = Array.from({length:N}, () => new Array(N).fill(0));
  const sharedPeople = Array.from({length:N}, () => Array.from({length:N}, () => []));
  BOARDS.forEach((bj,i) => { adj[i][i] = bj.b.length; });
  Object.entries(edgesMap).forEach(([key, edge]) => {
    const ia = jNames.indexOf(edge.source);
    const ib = jNames.indexOf(edge.target);
    if (ia >= 0 && ib >= 0) {
      adj[ia][ib] = edge.count;
      adj[ib][ia] = edge.count;
      sharedPeople[ia][ib] = edge.people.map(name => personMap[name.toLowerCase().trim()]).filter(Boolean);
      sharedPeople[ib][ia] = sharedPeople[ia][ib];
    }
  });

  // Find max shared for stats
  let maxShared = Math.max(...networkEdges.map(e => e.count), 0);
  let bestPairI = 0, bestPairJ = 1, bestPairCount = 0;
  for (let i = 0; i < N; i++) for (let j = i+1; j < N; j++) {
    if (adj[i][j] > maxShared) { maxShared = adj[i][j]; bestPairI = i; bestPairJ = j; bestPairCount = adj[i][j]; }
  }

  // Institutional weighted scores
  const instScores = {};
  BOARDS.forEach(bj => {
    bj.b.forEach(m => {
      if (!m.i) return;
      const w = ROLE_WEIGHT[m.r] || 1;
      const mtier = normalizeTierForDisplay(m.it || 'other', m.i || '');
      if (!instScores[m.i]) instScores[m.i] = {name: m.i, tier: mtier, weighted: 0, raw: 0, journals: new Set(), topRoles: []};
      instScores[m.i].weighted += w;
      instScores[m.i].raw++;
      instScores[m.i].journals.add(bj.t);
      if (w >= 3) instScores[m.i].topRoles.push({role: m.r, journal: JABBR[bj.t] || bj.t.substring(0,6)});
    });
  });
  const topInst = Object.values(instScores).sort((a,b) => b.weighted - a.weighted).slice(0, 25);
  const maxInstScore = topInst.length ? topInst[0].weighted : 1;

  // Gatekeepers: multi-board editors scored by numJournals × avgRoleWeight
  const gatekeepers = [];
  Object.values(personMap).forEach(p => {
    if (p.journals.length < 2) return;
    const avgW = p.journals.reduce((s,j) => s + (ROLE_WEIGHT[j.role]||1), 0) / p.journals.length;
    gatekeepers.push({name: p.name, inst: p.inst, journals: p.journals, score: p.journals.length * avgW, avgWeight: avgW, hIndex: p.hIndex, cited: p.cited});
  });
  gatekeepers.sort((a,b) => b.score - a.score);

  // Multi-board count
  const multiBoard = Object.values(personMap).filter(p => p.journals.length >= 2);

  // AAU member count among R1 + R1 Elite institutions
  const aauMembers = Object.values(personMap).filter(p => p.aau && (p.tier === 'R1' || p.tier === 'R1_elite'));
  const r1Members = Object.values(personMap).filter(p => (p.tier === 'R1' || p.tier === 'R1_elite'));
  const aauPct = r1Members.length > 0 ? (aauMembers.length / r1Members.length * 100).toFixed(1) : '0';

  // Tier power stats (for stats row and power section)
  const TIER_COLORS = {
    R1_elite:'rgba(100,30,30,.88)',
    R1:'rgba(166,93,60,.85)',
    intl_elite:'rgba(61,107,138,.85)',
    R2:'rgba(90,114,71,.85)',
    regional:'rgba(158,150,136,.7)',
    teaching:'rgba(200,180,150,.7)',
    non_academic:'rgba(140,120,100,.6)',
    other:'rgba(180,180,180,.5)'
  };
  const TIER_LABELS = {
    R1_elite:'R1 Elite (Ivy+)',
    R1:'R1',
    intl_elite:'Intl Elite',
    R2:'R2',
    regional:'Regional',
    teaching:'Teaching',
    non_academic:'Non-Academic',
    other:'Other'
  };
  const tierWeighted = {R1_elite:0, R1:0, intl_elite:0, R2:0, regional:0, teaching:0, non_academic:0, other:0};
  const tierCount = {R1_elite:0, R1:0, intl_elite:0, R2:0, regional:0, teaching:0, non_academic:0, other:0};
  const tierByRole = {
    editor_in_chief:{R1_elite:0,R1:0,intl_elite:0,R2:0,regional:0,teaching:0,non_academic:0,other:0},
    senior_editor:{R1_elite:0,R1:0,intl_elite:0,R2:0,regional:0,teaching:0,non_academic:0,other:0},
    associate_editor:{R1_elite:0,R1:0,intl_elite:0,R2:0,regional:0,teaching:0,non_academic:0,other:0},
    board_member:{R1_elite:0,R1:0,intl_elite:0,R2:0,regional:0,teaching:0,non_academic:0,other:0}
  };
  const tierByJournal = {};
  BOARDS.forEach(bj => {
    const jt = {R1_elite:0,R1:0,intl_elite:0,R2:0,regional:0,teaching:0,non_academic:0,other:0,total:0};
    bj.b.forEach(m => {
      const t = normalizeTierForDisplay(m.it || 'other', m.i || '');
      const w = ROLE_WEIGHT[m.r] || 1;
      tierWeighted[t] += w;
      tierCount[t]++;
      if (tierByRole[m.r]) tierByRole[m.r][t]++;
      jt[t]++;
      jt.total++;
    });
    tierByJournal[bj.t] = jt;
  });
  const totalWeighted = tierWeighted.R1_elite + tierWeighted.R1 + tierWeighted.intl_elite + tierWeighted.R2 + tierWeighted.regional + tierWeighted.teaching + tierWeighted.non_academic + tierWeighted.other;
  const r1Pct = totalWeighted ? ((tierWeighted.R1_elite+tierWeighted.R1)/totalWeighted*100).toFixed(1) : '0';
  const nonR1Count = tierCount.R2 + tierCount.other;
  const nonR1Journals = new Set();
  BOARDS.forEach(bj => {
    bj.b.forEach(m => {
      const t = normalizeTierForDisplay(m.it || 'other', m.i || '');
      if (t === 'R2' || t === 'other') nonR1Journals.add(bj.t);
    });
  });
  // Find most open journal
  let mostOpenJ = '', mostOpenPct = 0;
  Object.entries(tierByJournal).forEach(([jn, jt]) => {
    if (jt.total === 0) return;
    const openPct = ((jt.R2 + jt.other) / jt.total) * 100;
    if (openPct > mostOpenPct) { mostOpenPct = openPct; mostOpenJ = jn; }
  });

  // Stats row
  document.getElementById("networkStats").innerHTML =
    '<div class="stat-card accent"><div class="label">Unique People</div><div class="value">' + uniquePeople + '</div><div class="sub">deduplicated across ' + N + ' journals</div></div>' +
    '<div class="stat-card"><div class="label">R1 Share</div><div class="value">' + r1Pct + '%</div><div class="sub">of weighted editorial power</div></div>' +
    '<div class="stat-card"><div class="label">AAU Members</div><div class="value">' + aauMembers.length + '</div><div class="sub">' + aauPct + '% of R1 + R1 Elite editors</div></div>' +
    '<div class="stat-card sage-accent"><div class="label">Non-R1/Elite Editors</div><div class="value">' + nonR1Count + '</div><div class="sub">across ' + nonR1Journals.size + ' journals</div></div>' +
    '<div class="stat-card"><div class="label">Most Open Journal</div><div class="value" style="font-size:.9rem">' + escHtml(JABBR[mostOpenJ]||mostOpenJ.substring(0,12)) + '</div><div class="sub">' + mostOpenPct.toFixed(0) + '% non-R1/elite</div></div>' +
    (JM ? '<div class="stat-card"><div class="label">Hiring Overlap</div><div class="value">' + JM.mt.overlapPct + '%</div><div class="sub">of top hiring institutions have editorial seats</div></div>' : '');

  // ── NETWORK GRAPH ──
  let hhtml = '<div class="section-head">Journal Network — Shared Editorial Board Members <span style="font-weight:400;text-transform:none;letter-spacing:0">Force-directed graph showing connectivity. Node size = board size, color = ABDC tier. Drag to reposition.</span></div>';
  hhtml += '<div class="network-controls" style="display:flex;gap:16px;margin:8px 0 12px 0;font-size:.72rem;align-items:center">';
  hhtml += '<span style="color:var(--muted);font-weight:500">Filter by tier:</span>';
  hhtml += '<label style="cursor:pointer"><input type="checkbox" id="filter-astar" checked> <span style="color:var(--sage)">A*</span></label>';
  hhtml += '<label style="cursor:pointer"><input type="checkbox" id="filter-a" checked> <span style="color:var(--ocean)">A</span></label>';
  hhtml += '<label style="cursor:pointer"><input type="checkbox" id="filter-b" checked> <span style="color:var(--amber)">B</span></label>';
  hhtml += '<label style="cursor:pointer"><input type="checkbox" id="filter-c" checked> <span style="color:var(--rust)">C</span></label>';
  hhtml += '<span style="margin-left:20px;color:var(--muted);font-weight:500">Min connections:</span>';
  hhtml += '<input type="range" id="min-connections" min="3" max="30" value="10" style="width:100px">';
  hhtml += '<span id="min-conn-label" style="font-family:var(--font-mono);color:var(--charcoal);font-weight:600">10</span>';
  hhtml += '<span id="net-perf-warning" style="display:none;color:#d97706;font-size:.7rem;margin-left:8px">⚠️ Lower thresholds may cause performance issues</span>';
  hhtml += '<button id="net-stop-btn" style="margin-left:12px;padding:4px 10px;font-size:.7rem;border:1px solid var(--dust);background:var(--cream);color:var(--charcoal);border-radius:4px;cursor:pointer">Pause Simulation</button>';
  hhtml += '<span style="margin-left:12px;font-size:.7rem;color:var(--muted)">Showing <span id="net-node-count">0</span> journals, <span id="net-edge-count">0</span> connections</span>';
  hhtml += '</div>';
  hhtml += '<div id="network-container" style="width:100%;height:600px;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg)"></div>';

  // ── TIER POWER ANALYSIS ──
  let tphtml = '<div class="tier-power-section">';
  tphtml += '<div class="section-head">Editorial Power by Institution Tier <span style="font-weight:400;text-transform:none;letter-spacing:0">How concentrated is editorial influence at elite institutions?</span></div>';

  // Component 1: Tier Power Distribution (stacked bar)
  tphtml += '<div style="margin-bottom:20px"><div style="font-size:.72rem;font-weight:500;color:var(--charcoal);margin-bottom:6px">Weighted Influence Distribution</div>';
  tphtml += '<div class="tier-stacked-bar">';
  ['R1_elite','R1','intl_elite','R2','regional','teaching','non_academic','other'].forEach(t => {
    const pct = totalWeighted ? (tierWeighted[t]/totalWeighted*100) : 0;
    if (pct > 0) tphtml += '<div style="width:' + pct.toFixed(1) + '%;background:' + TIER_COLORS[t] + '">' + (pct >= 5 ? pct.toFixed(0) + '%' : '') + '</div>';
  });
  tphtml += '</div>';
  tphtml += '<div class="tier-legend">';
  ['R1_elite','R1','intl_elite','R2','regional','teaching','non_academic','other'].forEach(t => {
    tphtml += '<div class="tier-legend-item"><span class="tl-dot" style="background:' + TIER_COLORS[t] + '"></span>' + TIER_LABELS[t] + ': ' + tierCount[t] + ' (' + (totalWeighted ? (tierWeighted[t]/totalWeighted*100).toFixed(1) : 0) + '%)</div>';
  });
  tphtml += '</div>';

  // Add tier classification explanation
  const regionalPct = totalWeighted ? (tierWeighted.regional/totalWeighted*100).toFixed(1) : 0;
  const teachingPct = totalWeighted ? (tierWeighted.teaching/totalWeighted*100).toFixed(1) : 0;
  const nonAcadPct = totalWeighted ? (tierWeighted.non_academic/totalWeighted*100).toFixed(1) : 0;
  tphtml += '<div style="margin-top:12px;padding:10px 14px;background:rgba(90,114,71,.08);border-left:3px solid var(--sage);border-radius:4px;font-size:.72rem;line-height:1.5">';
  tphtml += '<strong style="color:var(--charcoal)">7-Tier Classification System:</strong> ';
  tphtml += '<strong>Regional</strong> (' + regionalPct + '%) = PhD-granting research universities (VU Amsterdam, Linköping, Surrey). ';
  tphtml += '<strong>Teaching</strong> (' + teachingPct + '%) = Primarily undergraduate/teaching-focused institutions. ';
  tphtml += '<strong>Non-Academic</strong> (' + nonAcadPct + '%) = Government agencies (Federal Reserve, World Bank), consulting firms, corporate labs. ';
  tphtml += 'This granular classification reveals the field\'s diversity beyond elite institutions.';
  tphtml += '</div></div>';

  // Component 2: Role × Tier Breakdown (grouped bars)
  tphtml += '<div class="tier-role-chart"><div style="font-size:.72rem;font-weight:500;color:var(--charcoal);margin-bottom:8px">Role \u00D7 Tier Distribution</div>';
  const roleOrder = ['editor_in_chief','senior_editor','associate_editor','board_member'];
  const roleAbbrMap = {editor_in_chief:'EIC',senior_editor:'SE',associate_editor:'AE',board_member:'ERB'};
  roleOrder.forEach(role => {
    const rd = tierByRole[role];
    const roleTotal = rd.R1_elite + rd.R1 + rd.intl_elite + rd.R2 + rd.regional + rd.teaching + rd.non_academic + rd.other;
    if (roleTotal === 0) return;
    tphtml += '<div class="tier-role-row"><span class="trr-label">' + roleAbbrMap[role] + '</span><div class="trr-bars">';
    ['R1_elite','R1','intl_elite','R2','regional','teaching','non_academic','other'].forEach(t => {
      const pct = (rd[t]/roleTotal*100);
      if (pct > 0) tphtml += '<div style="width:' + pct.toFixed(1) + '%;background:' + TIER_COLORS[t] + '">' + (pct >= 8 ? pct.toFixed(0) + '%' : '') + '</div>';
    });
    tphtml += '</div><span style="font-family:var(--font-mono);font-size:.62rem;color:var(--muted);min-width:28px">' + roleTotal + '</span></div>';
  });
  tphtml += '</div>';

  tphtml += '</div>';

  // ── BOARD QUALITY SCATTER PLOT (cross-analysis) ──
  if (XA && XA.bq && XA.ta) {
    tphtml += '<div style="margin-top:28px">';
    tphtml += '<div class="section-head">Board Quality vs Impact — SJR Percentile vs Elite % <span style="font-weight:400;text-transform:none;letter-spacing:0">Reveals correlation between journal impact and editorial board quality. Size = board size.</span></div>';
    tphtml += '<div class="scatter-legend" style="display:flex;gap:16px;margin:8px 0;font-size:.72rem;color:var(--charcoal)">';
    tphtml += '<span><span class="legend-dot" style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--sage);margin-right:4px"></span>A*</span>';
    tphtml += '<span><span class="legend-dot" style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--ocean);margin-right:4px"></span>A</span>';
    tphtml += '<span><span class="legend-dot" style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--amber);margin-right:4px"></span>B</span>';
    tphtml += '<span><span class="legend-dot" style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--rust);margin-right:4px"></span>C</span>';
    tphtml += '<span style="margin-left:20px;color:var(--muted)">Dashed lines = tier average elite %</span>';
    tphtml += '</div>';
    tphtml += '<div id="scatter-container" style="width:100%;height:480px"></div>';
    tphtml += '</div>';
  }

  // ── GATEKEEPER CARDS ──
  let ghtml = '<div class="section-head">Editorial Gatekeepers <span style="font-weight:400;text-transform:none;letter-spacing:0">Editors serving on 2+ journal boards, ranked by (boards \u00D7 avg role weight).</span></div>';
  ghtml += '<div class="gk-grid">';
  gatekeepers.slice(0, 20).forEach((gk, idx) => {
    const hBadge = gk.hIndex ? ' <span class="tag" style="background:rgba(90,114,71,.12);color:var(--up);margin-left:6px;font-size:.65rem">h=' + gk.hIndex + '</span>' : '';
    const citBadge = gk.cited ? ' <span style="font-size:.68rem;color:var(--muted);font-family:var(--font-mono);margin-left:4px">' + (gk.cited > 999 ? (gk.cited/1000).toFixed(1)+'k' : gk.cited) + ' cit.</span>' : '';
    ghtml += '<div class="gk-card"><div class="gk-name">' + escHtml(gk.name) + hBadge + citBadge + '</div>';
    ghtml += '<div class="gk-inst">' + (gk.inst ? escHtml(gk.inst) : '\u2014') + '</div>';
    ghtml += '<div class="gk-score">Score: ' + gk.score.toFixed(1) + ' (' + gk.journals.length + ' boards \u00D7 ' + gk.avgWeight.toFixed(1) + ' avg weight)</div>';
    ghtml += '<div class="gk-connections">';
    gk.journals.forEach(j => {
      ghtml += '<div class="gk-conn">' + roleTag(j.role) + ' <span class="gk-jname">' + escHtml(JABBR[j.journal] || j.journal.substring(0,6)) + '</span></div>';
    });
    ghtml += '</div></div>';
  });
  ghtml += '</div>';

  // ── INSTITUTIONAL RANKINGS (sidebar) ──
  const hirerMap = {};
  if (JM && JM.th) JM.th.forEach(h => { hirerMap[h.n.toLowerCase()] = h; });
  let ihtml = '<div class="editors-sidebar-card"><h4>Institutional Influence (Top 25)</h4>';
  ihtml += '<div style="font-size:.68rem;color:var(--muted);margin-bottom:10px">Weighted: EIC=5, SE=4, AE=3, ERB=2, Adv=1</div>';
  topInst.forEach(inst => {
    const barW = Math.round((inst.weighted / maxInstScore) * 100);
    const barColor = inst.weighted > maxInstScore * 0.6 ? 'var(--rust)' : inst.weighted > maxInstScore * 0.3 ? 'var(--rust-light)' : 'var(--sage-light)';
    const tb = tierBadge(inst.tier);
    const hm = hirerMap[inst.name.toLowerCase()];
    const hireBadge = hm ? '<span class="jm-hire-badge">' + hm.h + ' hires</span>' : '';
    ihtml += '<div class="inst-bar-row"><span class="ib-name" title="' + escHtml(inst.name) + '" onclick="showInstDetail(event,\'' + escHtml(inst.name).replace(/'/g,"\\'") + '\')">' + escHtml(inst.name.length > 30 ? inst.name.substring(0,28) + '\u2026' : inst.name) + tb + hireBadge + '</span>';
    ihtml += '<div style="flex:1;background:var(--cream);border-radius:2px;height:18px;overflow:hidden"><div class="ib-bar" style="width:' + barW + '%;background:' + barColor + '"></div></div>';
    ihtml += '<span class="ib-val">' + inst.weighted + '</span></div>';
  });
  ihtml += '</div>';

  // Layout: heatmap + tier analysis + gatekeepers on left, institutional rankings on right
  document.getElementById("networkContent").innerHTML = '<div class="network-grid"><div>' + hhtml + tphtml + ghtml + '</div><div>' + ihtml + '</div></div>';
  initSortableTables();

  // Store data for popover access
  window._netData = {jNames, adj, sharedPeople, personMap, JABBR, ROLE_WEIGHT, instScores};
  window.networkData = {nodes: networkNodes, edges: networkEdges, edgeDetails: edgesMap};

  // ── Render D3 force-directed network graph ──
  (function() {
    const nd = window.networkData;
    const container = document.getElementById('network-container');
    if (!container) return;
    const width = container.clientWidth;
    const height = 600;

    const svg = d3.select('#network-container').append('svg')
      .attr('width', width)
      .attr('height', height);

    const tierColors = {
      'A*': 'var(--sage)',
      'A': 'var(--ocean)',
      'B': 'var(--amber)',
      'C': 'var(--rust)'
    };

    let activeFilters = {astar: true, a: true, b: true, c: true};
    let minConn = parseInt((document.getElementById('min-connections') || {}).value) || 10;
    let currentSimulation = null;

    function updateGraph() {
      // Stop previous simulation if running
      if (currentSimulation) {
        currentSimulation.stop();
      }

      svg.selectAll('*').remove();

      const filteredNodes = nd.nodes.filter(n => {
        const tierKey = n.tier.toLowerCase().replace('*', 'star');
        return activeFilters[tierKey];
      });
      const nodeIds = new Set(filteredNodes.map(n => n.id));

      const filteredEdges = nd.edges.filter(e =>
        e.count >= minConn && nodeIds.has(e.source) && nodeIds.has(e.target)
      );

      // Update counts
      var nodeCountEl = document.getElementById('net-node-count');
      var edgeCountEl = document.getElementById('net-edge-count');
      if (nodeCountEl) nodeCountEl.textContent = filteredNodes.length;
      if (edgeCountEl) edgeCountEl.textContent = filteredEdges.length;

      // Performance guard: check edge count
      if (filteredEdges.length > 250) {
        var msg = 'Network too dense (' + filteredEdges.length + ' connections). Increase minimum threshold.';
        svg.append('text')
          .attr('x', width/2)
          .attr('y', height/2)
          .attr('text-anchor', 'middle')
          .attr('font-size', '14px')
          .attr('fill', 'var(--muted)')
          .text(msg);
        return;
      }
      // Between 100–250 edges: show advisory but still render
      if (filteredEdges.length > 100) {
        document.getElementById('net-perf-warning').style.display = 'inline';
        document.getElementById('net-perf-warning').textContent =
          'Large graph (' + filteredEdges.length + ' connections) — may be slow.';
      } else {
        document.getElementById('net-perf-warning').style.display = 'none';
      }

      if (filteredNodes.length === 0) return;

      const simulation = d3.forceSimulation(filteredNodes)
        .force('link', d3.forceLink(filteredEdges).id(d => d.id).distance(d => 150 / Math.sqrt(d.count)))
        .force('charge', d3.forceManyBody().strength(-300))
        .force('center', d3.forceCenter(width/2, height/2))
        .force('collision', d3.forceCollide().radius(d => Math.sqrt(d.size) * 1.5 + 8))
        .alphaMin(0.05)      // Stop simulation faster (default 0.001)
        .alphaDecay(0.03);   // Decay faster (default 0.0228)

      // Store simulation for pause/resume
      currentSimulation = simulation;

      const link = svg.append('g').selectAll('line')
        .data(filteredEdges)
        .enter().append('line')
        .attr('stroke', 'var(--muted)')
        .attr('stroke-width', d => Math.min(Math.sqrt(d.count) * 1.5, 6))
        .attr('opacity', 0.5);

      const node = svg.append('g').selectAll('circle')
        .data(filteredNodes)
        .enter().append('circle')
        .attr('r', d => Math.sqrt(d.size) * 1.5)
        .attr('fill', d => tierColors[d.tier])
        .attr('stroke', 'var(--warm-white)')
        .attr('stroke-width', 2)
        .style('cursor', 'pointer')
        .call(d3.drag()
          .on('start', dragstarted)
          .on('drag', dragged)
          .on('end', dragended))
        .on('mouseover', function(event, d) {
          d3.select(this).attr('stroke-width', 4).attr('stroke', 'var(--charcoal)');
          link.attr('opacity', e => (e.source.id === d.id || e.target.id === d.id) ? 0.9 : 0.1);
          link.attr('stroke', e => (e.source.id === d.id || e.target.id === d.id) ? 'var(--charcoal)' : 'var(--muted)');
        })
        .on('mouseout', function() {
          d3.select(this).attr('stroke-width', 2).attr('stroke', 'var(--warm-white)');
          link.attr('opacity', 0.5).attr('stroke', 'var(--muted)');
        })
        .on('click', function(event, d) {
          showNetworkNodePopover(event, d, filteredEdges);
        });

      const label = svg.append('g').selectAll('text')
        .data(filteredNodes)
        .enter().append('text')
        .text(d => d.abbr)
        .attr('font-size', '9px')
        .attr('text-anchor', 'middle')
        .attr('dy', '.35em')
        .attr('font-family', 'var(--font-mono)')
        .attr('font-weight', '600')
        .attr('fill', 'var(--charcoal)')
        .attr('pointer-events', 'none');

      // Throttle tick handler for performance
      let tickCount = 0;
      simulation.on('tick', () => {
        tickCount++;
        // Skip every other tick when simulation is hot (alpha > 0.3)
        if (tickCount % 2 !== 0 && simulation.alpha() > 0.3) return;

        link
          .attr('x1', d => d.source.x)
          .attr('y1', d => d.source.y)
          .attr('x2', d => d.target.x)
          .attr('y2', d => d.target.y);
        node
          .attr('cx', d => d.x)
          .attr('cy', d => d.y);
        label
          .attr('x', d => d.x)
          .attr('y', d => d.y);
      });

      function dragstarted(event, d) {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        d.fx = d.x; d.fy = d.y;
      }
      function dragged(event, d) {
        d.fx = event.x; d.fy = event.y;
      }
      function dragended(event, d) {
        if (!event.active) simulation.alphaTarget(0);
        d.fx = null; d.fy = null;
      }
    }

    updateGraph();

    var fAS = document.getElementById('filter-astar');
    var fA = document.getElementById('filter-a');
    var fB = document.getElementById('filter-b');
    var fC = document.getElementById('filter-c');
    var mC = document.getElementById('min-connections');
    var stopBtn = document.getElementById('net-stop-btn');

    if (fAS) fAS.addEventListener('change', function(e) { activeFilters.astar = e.target.checked; updateGraph(); });
    if (fA) fA.addEventListener('change', function(e) { activeFilters.a = e.target.checked; updateGraph(); });
    if (fB) fB.addEventListener('change', function(e) { activeFilters.b = e.target.checked; updateGraph(); });
    if (fC) fC.addEventListener('change', function(e) { activeFilters.c = e.target.checked; updateGraph(); });
    if (mC) mC.addEventListener('input', function(e) {
      minConn = parseInt(e.target.value);
      document.getElementById('min-conn-label').textContent = minConn;
      updateGraph();
    });

    // Pause/Resume button
    if (stopBtn) {
      stopBtn.addEventListener('click', function() {
        if (currentSimulation) {
          if (currentSimulation.alpha() > 0) {
            currentSimulation.stop();
            this.textContent = 'Resume Simulation';
          } else {
            currentSimulation.alpha(0.3).restart();
            this.textContent = 'Pause Simulation';
          }
        }
      });
    }
  })();

  // ── Render D3 scatter plot (Board Quality vs Impact) ──
  // Clean up old scatter tooltips from previous renders
  document.querySelectorAll('.scatter-tooltip-net').forEach(function(el) { el.remove(); });
  if (XA && XA.bq && XA.ta) {
    (function() {
      var scatterData = XA.bq.map(function(b) {
        return {
          journal: b.t,
          abbr: JABBR[b.t] || b.t.substring(0,15),
          sjr: b.sp || 0,
          elite: b.ep || 0,
          tier: b.r || 'C',
          size: b.sz || 30,
          surplus: b.su || 0,
          r1p: b.r1p || 0
        };
      });
      var tierBaselines = XA.ta;

      var container = document.getElementById('scatter-container');
      if (!container) return;
      var margin = {top: 20, right: 40, bottom: 50, left: 60};
      var width = container.clientWidth - margin.left - margin.right;
      var height = 480 - margin.top - margin.bottom;

      var svg = d3.select('#scatter-container').append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom)
        .append('g')
        .attr('transform', 'translate(' + margin.left + ',' + margin.top + ')');

      var tierColors = {
        'A*': 'var(--sage)',
        'A': 'var(--ocean)',
        'B': 'var(--amber)',
        'C': 'var(--rust)'
      };

      var xScale = d3.scaleLinear().domain([0, 100]).range([0, width]);
      var yScale = d3.scaleLinear().domain([0, 100]).range([height, 0]);

      svg.append('g')
        .attr('transform', 'translate(0,' + height + ')')
        .call(d3.axisBottom(xScale).ticks(10))
        .style('font-family', 'var(--font-mono)')
        .style('font-size', '10px');

      svg.append('text')
        .attr('x', width / 2)
        .attr('y', height + 40)
        .attr('text-anchor', 'middle')
        .attr('font-size', '11px')
        .attr('font-weight', '500')
        .attr('fill', 'var(--charcoal)')
        .text('SJR Percentile (Impact)');

      svg.append('g')
        .call(d3.axisLeft(yScale).ticks(10))
        .style('font-family', 'var(--font-mono)')
        .style('font-size', '10px');

      svg.append('text')
        .attr('transform', 'rotate(-90)')
        .attr('y', -45)
        .attr('x', -height / 2)
        .attr('text-anchor', 'middle')
        .attr('font-size', '11px')
        .attr('font-weight', '500')
        .attr('fill', 'var(--charcoal)')
        .text('Elite % (Board Quality)');

      Object.entries(tierBaselines).forEach(function(entry) {
        var tier = entry[0], stats = entry[1];
        svg.append('line')
          .attr('x1', 0).attr('x2', width)
          .attr('y1', yScale(stats.ep)).attr('y2', yScale(stats.ep))
          .attr('stroke', tierColors[tier])
          .attr('stroke-width', 1.5)
          .attr('stroke-dasharray', '5 3')
          .attr('opacity', 0.4);
        svg.append('text')
          .attr('x', width - 5)
          .attr('y', yScale(stats.ep) - 5)
          .attr('text-anchor', 'end')
          .attr('font-size', '9px')
          .attr('font-family', 'var(--font-mono)')
          .attr('fill', tierColors[tier])
          .text(tier + ' avg: ' + stats.ep.toFixed(1) + '%');
      });

      var tooltip = d3.select('body').append('div')
        .attr('class', 'scatter-tooltip scatter-tooltip-net')
        .style('position', 'absolute')
        .style('padding', '10px')
        .style('background', 'var(--charcoal)')
        .style('color', 'var(--warm-white)')
        .style('border-radius', '6px')
        .style('font-size', '11px')
        .style('font-family', 'var(--font-sans)')
        .style('pointer-events', 'none')
        .style('opacity', 0)
        .style('z-index', 1000);

      svg.selectAll('circle')
        .data(scatterData)
        .enter().append('circle')
        .attr('cx', function(d) { return xScale(d.sjr); })
        .attr('cy', function(d) { return yScale(d.elite); })
        .attr('r', function(d) { return Math.sqrt(d.size) * 0.9; })
        .attr('fill', function(d) { return tierColors[d.tier]; })
        .attr('opacity', 0.7)
        .attr('stroke', 'var(--warm-white)')
        .attr('stroke-width', 1.5)
        .style('cursor', 'pointer')
        .on('mouseover', function(event, d) {
          d3.select(this).attr('opacity', 1).attr('stroke-width', 3).attr('stroke', 'var(--charcoal)');
          tooltip.transition().duration(150).style('opacity', 1);
          tooltip.html(
            '<strong>' + d.journal + '</strong><br>' +
            'Tier: ' + d.tier + '<br>' +
            'SJR: ' + d.sjr + 'th percentile<br>' +
            'Elite %: ' + d.elite.toFixed(1) + '%<br>' +
            'R1 %: ' + d.r1p.toFixed(1) + '%<br>' +
            'Surplus: ' + (d.surplus > 0 ? '+' : '') + d.surplus.toFixed(1) + '<br>' +
            'Board Size: ' + d.size + '<br>' +
            '<div style="margin-top:6px;font-size:.65rem;color:rgba(255,255,255,.6)">Click to open journal</div>'
          )
            .style('left', (event.pageX + 12) + 'px')
            .style('top', (event.pageY - 12) + 'px');
        })
        .on('mouseout', function() {
          d3.select(this).attr('opacity', 0.7).attr('stroke-width', 1.5).attr('stroke', 'var(--warm-white)');
          tooltip.transition().duration(150).style('opacity', 0);
        })
        .on('click', function(event, d) {
          var j = ALL.find(function(x) { return x.t === d.journal; });
          if (j) showJournalCard(j);
        });

      var outliers = scatterData.filter(function(d) { return Math.abs(d.surplus) > 15; }).slice(0, 6);
      svg.selectAll('.scatter-label')
        .data(outliers)
        .enter().append('text')
        .attr('class', 'scatter-label')
        .attr('x', function(d) { return xScale(d.sjr) + Math.sqrt(d.size) * 0.9 + 4; })
        .attr('y', function(d) { return yScale(d.elite) + 3; })
        .attr('font-size', '8px')
        .attr('font-family', 'var(--font-mono)')
        .attr('font-weight', '600')
        .attr('fill', 'var(--charcoal)')
        .text(function(d) { return d.abbr; });
    })();
  }
}

// Popover for heatmap cell click
function showNetPopover(event, i, j) {
  const d = window._netData;
  if (!d) return;
  // Remove existing popover
  const old = document.querySelector('.net-popover');
  if (old) old.remove();
  if (i === j) {
    // Diagonal: show board size info
    const jName = d.jNames[i];
    const board = BOARDS.find(b => b.t === jName);
    if (!board) return;
    const pop = document.createElement('div');
    pop.className = 'net-popover';
    pop.innerHTML = '<button class="net-popover-close" onclick="this.parentElement.remove()">\u00D7</button><h4>' + escHtml(jName) + '</h4><div style="font-size:.78rem;color:var(--muted);margin-bottom:6px">' + board.b.length + ' board members</div>';
    const roles = {};
    board.b.forEach(m => { roles[m.r] = (roles[m.r]||0) + 1; });
    Object.entries(roles).forEach(([r,c]) => { pop.innerHTML += '<div class="pop-row"><span>' + roleTag(r) + '</span><span class="pop-roles">' + c + '</span></div>'; });
    pop.style.left = Math.min(event.clientX + 10, window.innerWidth - 440) + 'px';
    pop.style.top = Math.min(event.clientY + 10, window.innerHeight - 340) + 'px';
    document.body.appendChild(pop);
    return;
  }
  const shared = d.sharedPeople[i][j];
  if (!shared || !shared.length) return;
  const pop = document.createElement('div');
  pop.className = 'net-popover';
  const jA = d.jNames[i], jB = d.jNames[j];
  let html = '<button class="net-popover-close" onclick="this.parentElement.remove()">\u00D7</button>';
  html += '<h4>' + escHtml(d.JABBR[jA]) + ' \u2194 ' + escHtml(d.JABBR[jB]) + ' (' + shared.length + ' shared)</h4>';
  shared.forEach(p => {
    const rA = p.journals.find(x => x.journal === jA);
    const rB = p.journals.find(x => x.journal === jB);
    html += '<div class="pop-row"><span class="pop-name">' + escHtml(p.name) + '</span><span class="pop-roles">' + (rA ? roleTag(rA.role) : '') + ' ' + escHtml(d.JABBR[jA]) + ' | ' + (rB ? roleTag(rB.role) : '') + ' ' + escHtml(d.JABBR[jB]) + '</span></div>';
  });
  pop.innerHTML = html;
  pop.style.left = Math.min(event.clientX + 10, window.innerWidth - 440) + 'px';
  pop.style.top = Math.min(event.clientY + 10, window.innerHeight - 340) + 'px';
  document.body.appendChild(pop);
}

// Popover for network graph node click
function showNetworkNodePopover(event, node, edges) {
  // Remove existing popover
  const old = document.querySelector('.net-popover');
  if (old) old.remove();

  // Find all connections for this node
  const connections = edges.filter(e => e.source.id === node.id || e.target.id === node.id);

  if (connections.length === 0) {
    // No connections - show board info only
    const board = BOARDS.find(b => b.t === node.id);
    if (!board) return;

    const pop = document.createElement('div');
    pop.className = 'net-popover';
    pop.innerHTML = '<button class="net-popover-close" onclick="this.parentElement.remove()">\u00D7</button><h4>' + escHtml(node.id) + '</h4><div style="font-size:.78rem;color:var(--muted);margin-bottom:6px">' + node.size + ' board members</div><div style="font-size:.72rem;color:var(--rust)">No shared editorial connections (2+ editors)</div>';
    pop.style.left = Math.min(event.clientX + 10, window.innerWidth - 440) + 'px';
    pop.style.top = Math.min(event.clientY + 10, window.innerHeight - 340) + 'px';
    document.body.appendChild(pop);
    return;
  }

  // Build popover content
  const pop = document.createElement('div');
  pop.className = 'net-popover';
  let html = '<button class="net-popover-close" onclick="this.parentElement.remove()">\u00D7</button>';
  html += '<h4>' + escHtml(node.abbr) + ' — ' + connections.length + ' Connection' + (connections.length > 1 ? 's' : '') + '</h4>';
  html += '<div style="font-size:.72rem;color:var(--muted);margin-bottom:8px">Board size: ' + node.size + ' | Tier: ' + node.tier + '</div>';

  // Sort connections by count (descending)
  connections.sort((a, b) => b.count - a.count);

  connections.forEach(conn => {
    const otherNode = conn.source.id === node.id ? conn.target : conn.source;
    const otherAbbr = conn.source.id === node.id ? conn.target.abbr : conn.source.abbr;
    const edgeKey = [node.id, otherNode.id].sort().join('||');
    const edgeDetail = window.networkData.edgeDetails[edgeKey];

    html += '<div class="pop-row" style="margin-bottom:6px">';
    html += '<span class="pop-name" style="font-weight:600">' + escHtml(otherAbbr) + '</span>';
    html += '<span class="pop-roles" style="font-size:.68rem;color:var(--muted)">' + conn.count + ' shared editor' + (conn.count > 1 ? 's' : '') + '</span>';
    html += '</div>';
  });

  pop.innerHTML = html;
  pop.style.left = Math.min(event.clientX + 10, window.innerWidth - 440) + 'px';
  pop.style.top = Math.min(event.clientY + 10, window.innerHeight - 340) + 'px';
  document.body.appendChild(pop);
}

// Popover for institutional detail
function showInstDetail(event, instName) {
  const d = window._netData;
  if (!d) return;
  const old = document.querySelector('.inst-detail-pop');
  if (old) old.remove();
  // Find all members at this institution
  const members = [];
  BOARDS.forEach(bj => {
    bj.b.forEach(m => {
      if (m.i && m.i === instName) members.push({name: m.n, role: m.r, journal: d.JABBR[bj.t] || bj.t.substring(0,6)});
    });
  });
  members.sort((a,b) => (d.ROLE_WEIGHT[b.role]||1) - (d.ROLE_WEIGHT[a.role]||1));
  const pop = document.createElement('div');
  pop.className = 'inst-detail-pop';
  let html = '<button class="net-popover-close" onclick="this.parentElement.remove()">\u00D7</button>';
  html += '<h4 style="font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:8px">' + escHtml(instName) + '</h4>';
  html += '<div style="font-size:.72rem;color:var(--muted);margin-bottom:8px">' + members.length + ' board seats</div>';
  members.forEach(m => {
    html += '<div class="pop-row"><span class="pop-name">' + escHtml(m.name) + '</span><span class="pop-roles">' + roleTag(m.role) + ' ' + escHtml(m.journal) + '</span></div>';
  });
  pop.innerHTML = html;
  pop.style.left = Math.min(event.clientX + 10, window.innerWidth - 500) + 'px';
  pop.style.top = Math.min(event.clientY + 10, window.innerHeight - 420) + 'px';
  document.body.appendChild(pop);
}


// Popover for openness table journal click
function showOpenDetail(event, journalName) {
  const old = document.querySelector('.openness-detail-pop');
  if (old) old.remove();
  const board = BOARDS.find(b => b.t === journalName);
  if (!board) return;
  const nonElite = board.b.filter(m => m.it === 'R2' || m.it === 'other' || !m.it);
  nonElite.sort((a,b) => {
    const rw = {editor_in_chief:5,senior_editor:4,associate_editor:3,board_member:2,advisory:1};
    return (rw[b.r]||1) - (rw[a.r]||1);
  });
  const pop = document.createElement('div');
  pop.className = 'openness-detail-pop';
  let html = '<button class="net-popover-close" onclick="this.parentElement.remove()">\u00D7</button>';
  html += '<h4 style="font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:4px">' + escHtml(journalName) + '</h4>';
  html += '<div style="font-size:.72rem;color:var(--muted);margin-bottom:8px">' + nonElite.length + ' non-R1/non-elite editors</div>';
  nonElite.forEach(m => {
    const tb = m.it === 'R2' ? '<span class="tier-badge tb-r2">R2</span>' : '';
    html += '<div class="pop-row"><span class="pop-name">' + escHtml(m.n) + tb + '</span><span class="pop-roles">' + roleTag(m.r) + ' ' + (m.i ? escHtml(m.i.length > 35 ? m.i.substring(0,33)+'\u2026' : m.i) : '\u2014') + '</span></div>';
  });
  pop.innerHTML = html;
  pop.style.left = Math.min(event.clientX + 10, window.innerWidth - 520) + 'px';
  pop.style.top = Math.min(event.clientY - 100, window.innerHeight - 420) + 'px';
  document.body.appendChild(pop);
}

// Close network popovers on outside click
document.addEventListener('click', function(e) {
  if (!e.target.closest('.net-popover') && !e.target.closest('.net-heatmap td') && !e.target.closest('.ib-name') && !e.target.closest('.inst-detail-pop') && !e.target.closest('.openness-detail-pop') && !e.target.closest('.ot-journal')) {
    const pops = document.querySelectorAll('.net-popover,.inst-detail-pop,.openness-detail-pop');
    pops.forEach(p => p.remove());
  }
});

// ═══ JOB MARKET INTELLIGENCE (View 10) ═══
function updateJobMarket() {
  if (!JM) {
    document.getElementById("jmStats").innerHTML = '<div class="stat-card"><div class="label">No Data</div><div class="value">0</div><div class="sub">Run prepare_job_market_data.py first</div></div>';
    return;
  }

  const AREA_COLORS = {
    'ENT':'var(--rust)','OB':'rgba(61,107,138,.85)','Strategy':'var(--sage)',
    'OB/HR':'rgba(166,124,82,.8)','Management':'rgba(90,114,71,.85)','HR':'rgba(158,150,136,.75)',
    'IB':'rgba(139,94,60,.7)','Ethics/CSR':'rgba(168,120,168,.8)','Open Field':'rgba(200,185,160,.7)','Other':'rgba(180,175,165,.4)'
  };

  const mt = JM.mt;
  const yrs = JM.y;
  const lastYr = yrs[yrs.length - 1];
  const firstYr = yrs[0];
  const lastSal = JM.ca[lastYr] || JM.ca[yrs[yrs.length - 2]];
  const firstSal = JM.ca[firstYr];
  const salGrowth = lastSal && firstSal ? Math.round((lastSal.med - firstSal.med) / firstSal.med * 100) : 0;
  const bc = JM.bc;

  // ── Stats row ──
  document.getElementById("jmStats").innerHTML =
    '<div class="stat-card accent"><div class="label">Positions Tracked</div><div class="value">' + mt.jobsN.toLocaleString() + '</div><div class="sub">' + yrs.length + ' years, ' + mt.instN.toLocaleString() + ' institutions</div></div>' +
    '<div class="stat-card"><div class="label">Median Salary (' + lastYr.split('-')[0] + ')</div><div class="value">$' + (lastSal ? Math.round(lastSal.med/1000) + 'K' : '?') + '</div><div class="sub">' + (salGrowth > 0 ? '+' : '') + salGrowth + '% since ' + firstYr.split('-')[0] + '</div></div>' +
    '<div class="stat-card"><div class="label">Hottest Field</div><div class="value">' + mt.hotArea + ' ' + mt.hotAreaPct + '%</div><div class="sub">' + mt.hotAreaN.toLocaleString() + ' postings</div></div>' +
    '<div class="stat-card sage-accent"><div class="label">Boise State</div><div class="value">' + bc.hires + ' hires</div><div class="sub">R2 \u2014 ' + bc.bs + ' editorial board seat' + (bc.bs !== 1 ? 's' : '') + '</div></div>';

  // ══ LEFT COLUMN ══

  // ── Component 1: Hiring Demand Trends ──
  let dhtml = '<div class="table-wrap"><div class="table-title">Hiring Demand Trends <span class="count">by focus area, ' + firstYr + ' \u2013 ' + lastYr + '</span></div><div style="padding:16px">';

  // Area legend
  dhtml += '<div class="tier-legend" style="margin-bottom:14px">';
  JM.a.forEach(area => {
    dhtml += '<div class="tier-legend-item"><span class="tl-dot" style="background:' + (AREA_COLORS[area]||'#ccc') + '"></span>' + area + '</div>';
  });
  dhtml += '</div>';

  const maxDemand = Math.max(...Object.values(JM.dt));
  yrs.forEach(yr => {
    const yd = JM.d[yr] || {};
    const total = JM.dt[yr] || 0;
    dhtml += '<div class="jm-demand-row"><span class="jm-year">' + yr.split('-')[0] + '</span><div class="jm-bar-wrap">';
    JM.a.forEach(area => {
      const count = yd[area] || 0;
      if (count === 0) return;
      const pct = (count / maxDemand * 100).toFixed(1);
      dhtml += '<div style="width:' + pct + '%;background:' + (AREA_COLORS[area]||'#ccc') + '" title="' + area + ': ' + count + '">' + (count >= 30 ? count : '') + '</div>';
    });
    dhtml += '</div><span class="jm-total">' + total + '</span></div>';
  });
  dhtml += '</div></div>';

  // ── Component 1b: "Other" Breakout Analysis ──
  if (JM.ob) {
    const ob = JM.ob;
    dhtml += '<div class="table-wrap" style="margin-top:16px"><div class="table-title">\u201cOther\u201d Category Breakout <span class="count">formerly hidden patterns</span></div><div style="padding:16px">';

    // Trend line: Open Field + Ethics/CSR as % of total
    dhtml += '<div style="font-size:.72rem;font-weight:600;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:12px">Unspecified + Emerging Fields as % of Total Postings</div>';

    // SVG area chart
    const obPcts = yrs.map(yr => ob.trend[yr] ? ob.trend[yr].pct : 0);
    const obOF = yrs.map(yr => ob.trend[yr] ? ob.trend[yr].of : 0);
    const obEC = yrs.map(yr => ob.trend[yr] ? ob.trend[yr].ec : 0);
    const maxPct = Math.max(...obPcts, 5);
    const svgW = 480, svgH = 120, padL = 32, padR = 8, padT = 12, padB = 24;
    const plotW = svgW - padL - padR, plotH = svgH - padT - padB;

    dhtml += '<svg width="100%" viewBox="0 0 ' + svgW + ' ' + svgH + '" style="max-width:520px;display:block;margin:0 auto">';

    // Y-axis gridlines
    for (let g = 0; g <= maxPct; g += 5) {
      const gy = padT + plotH - (g / maxPct * plotH);
      dhtml += '<line x1="' + padL + '" y1="' + gy.toFixed(1) + '" x2="' + (svgW - padR) + '" y2="' + gy.toFixed(1) + '" stroke="rgba(0,0,0,.06)" stroke-width=".5"/>';
      dhtml += '<text x="' + (padL - 4) + '" y="' + (gy + 3).toFixed(1) + '" text-anchor="end" font-size="8" font-family="var(--font-mono)" fill="var(--muted)">' + g + '%</text>';
    }

    // Build stacked area paths (Open Field on bottom, Ethics/CSR on top)
    const xStep = yrs.length > 1 ? plotW / (yrs.length - 1) : plotW;
    const ofPoints = [];
    const ecPoints = [];
    yrs.forEach((yr, i) => {
      const x = padL + i * xStep;
      const total = JM.dt[yr] || 1;
      const ofPct = (obOF[i] / total) * 100;
      const ecPct = (obEC[i] / total) * 100;
      const ofY = padT + plotH - (ofPct / maxPct * plotH);
      const ecY = padT + plotH - ((ofPct + ecPct) / maxPct * plotH);
      ofPoints.push({x, y: ofY, ofPct, ecPct});
      ecPoints.push({x, y: ecY});
    });

    // Open Field area
    let ofPath = 'M' + ofPoints[0].x.toFixed(1) + ',' + (padT + plotH);
    ofPoints.forEach(p => ofPath += 'L' + p.x.toFixed(1) + ',' + p.y.toFixed(1));
    ofPath += 'L' + ofPoints[ofPoints.length-1].x.toFixed(1) + ',' + (padT + plotH) + 'Z';
    dhtml += '<path d="' + ofPath + '" fill="rgba(200,185,160,.45)"/>';

    // Ethics/CSR area (stacked on top)
    let ecPath = 'M' + ofPoints[0].x.toFixed(1) + ',' + ofPoints[0].y.toFixed(1);
    ecPoints.forEach(p => ecPath += 'L' + p.x.toFixed(1) + ',' + p.y.toFixed(1));
    for (let i = ofPoints.length - 1; i >= 0; i--) ecPath += 'L' + ofPoints[i].x.toFixed(1) + ',' + ofPoints[i].y.toFixed(1);
    ecPath += 'Z';
    dhtml += '<path d="' + ecPath + '" fill="rgba(168,120,168,.35)"/>';

    // Combined trend line
    let trendLine = '';
    yrs.forEach((yr, i) => {
      const x = padL + i * xStep;
      const y = padT + plotH - (obPcts[i] / maxPct * plotH);
      trendLine += (i === 0 ? 'M' : 'L') + x.toFixed(1) + ',' + y.toFixed(1);
    });
    dhtml += '<polyline points="' + trendLine.replace(/[ML]/g, function(m,i) { return i === 0 ? '' : ' '; }).trim() + '" fill="none" stroke="var(--charcoal)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>';

    // Data points with labels
    yrs.forEach((yr, i) => {
      const x = padL + i * xStep;
      const y = padT + plotH - (obPcts[i] / maxPct * plotH);
      dhtml += '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="2.5" fill="var(--charcoal)"/>';
      if (i === 0 || i === yrs.length - 1 || obPcts[i] >= 15) {
        dhtml += '<text x="' + x.toFixed(1) + '" y="' + (y - 6).toFixed(1) + '" text-anchor="middle" font-size="8" font-family="var(--font-mono)" fill="var(--charcoal)" font-weight="600">' + obPcts[i].toFixed(0) + '%</text>';
      }
      // X-axis year labels
      dhtml += '<text x="' + x.toFixed(1) + '" y="' + (svgH - 4) + '" text-anchor="middle" font-size="7" font-family="var(--font-mono)" fill="var(--muted)">' + yr.split("-")[0].slice(2) + '</text>';
    });

    dhtml += '</svg>';

    // Legend
    dhtml += '<div style="display:flex;gap:16px;justify-content:center;margin:8px 0 16px;font-size:.68rem;font-family:var(--font-mono)">';
    dhtml += '<span><span style="display:inline-block;width:10px;height:10px;background:rgba(200,185,160,.7);border-radius:2px;margin-right:4px;vertical-align:middle"></span>Open Field</span>';
    dhtml += '<span><span style="display:inline-block;width:10px;height:10px;background:rgba(168,120,168,.6);border-radius:2px;margin-right:4px;vertical-align:middle"></span>Ethics/CSR</span>';
    dhtml += '</div>';

    // Year-by-year detail table
    dhtml += '<table class="jm-salary-table sortable" style="margin-top:8px"><thead><tr><th>Cycle</th><th style="text-align:right">Open Field</th><th style="text-align:right">Ethics/CSR</th><th style="text-align:right">Combined</th><th style="text-align:right">% of Total</th></tr></thead><tbody>';
    yrs.forEach(yr => {
      const t = ob.trend[yr];
      if (!t) return;
      const cls = t.pct >= 15 ? ' style="font-weight:600;color:var(--rust)"' : '';
      dhtml += '<tr><td>' + yr.split('-')[0] + '</td><td style="text-align:right;font-family:var(--font-mono)">' + t.of + '</td><td style="text-align:right;font-family:var(--font-mono)">' + t.ec + '</td><td style="text-align:right;font-family:var(--font-mono);font-weight:600">' + t.total + '</td><td style="text-align:right;font-family:var(--font-mono)"' + cls + '>' + t.pct + '%</td></tr>';
    });
    dhtml += '</tbody></table>';

    // Top institutions hiring Open Field
    dhtml += '<div style="font-size:.72rem;font-weight:600;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin:20px 0 10px">Top \u201cOpen Field\u201d Institutions</div>';
    dhtml += '<table class="jm-salary-table sortable"><thead><tr><th>Institution</th><th style="text-align:right">Open Hires</th><th style="text-align:right">Board Seats</th><th style="text-align:right">Influence</th></tr></thead><tbody>';
    ob.top.slice(0, 15).forEach(inst => {
      dhtml += '<tr><td style="font-weight:500">' + escHtml(inst.n.length > 35 ? inst.n.substring(0,33) + '\u2026' : inst.n) + '</td>';
      dhtml += '<td style="text-align:right;font-family:var(--font-mono);font-weight:600">' + inst.c + '</td>';
      dhtml += '<td style="text-align:right;font-family:var(--font-mono)">' + (inst.bs || '\u2014') + '</td>';
      dhtml += '<td style="text-align:right;font-family:var(--font-mono)">' + (inst.inf || '\u2014') + '</td></tr>';
    });
    dhtml += '</tbody></table>';

    // Micro/Macro split
    const mmTotal = (ob.mm.Micro || 0) + (ob.mm.Macro || 0);
    const macroPct = mmTotal ? Math.round((ob.mm.Macro || 0) / mmTotal * 100) : 0;
    dhtml += '<div style="margin-top:14px;display:flex;gap:12px;align-items:center">';
    dhtml += '<div style="font-size:.68rem;font-family:var(--font-mono);color:var(--muted)">Micro/Macro split:</div>';
    dhtml += '<div style="flex:1;height:18px;display:flex;border-radius:var(--radius);overflow:hidden">';
    dhtml += '<div style="width:' + (100 - macroPct) + '%;background:rgba(61,107,138,.5);font-size:.6rem;color:white;display:flex;align-items:center;justify-content:center;font-family:var(--font-mono)">Micro ' + (ob.mm.Micro || 0) + '</div>';
    dhtml += '<div style="width:' + macroPct + '%;background:rgba(90,114,71,.6);font-size:.6rem;color:white;display:flex;align-items:center;justify-content:center;font-family:var(--font-mono)">Macro ' + (ob.mm.Macro || 0) + '</div>';
    dhtml += '</div></div>';

    // ── Emerging Field Signals ──
    if (ob.em) {
      dhtml += '<div style="margin-top:22px"><div style="font-size:.72rem;font-weight:600;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:4px">Emerging Field Signals</div>';
      dhtml += '<div style="font-size:.64rem;color:var(--muted);font-family:var(--font-mono);margin-bottom:14px">Cross-cutting keyword signals in raw posting descriptions \u2014 these span multiple canonical areas</div>';

      const emSignals = Object.keys(ob.em);
      const emColors = {
        'Innovation/Tech/AI': '#b45a3c',
        'Analytics/Data': '#3d6b8a',
        'Sustainability/ESG': '#5a7247',
        'DEI/Diversity': '#8a5a8a',
        'Supply Chain/Ops': '#4a8a8a'
      };
      // Find max value for Y-axis scaling
      let emMax = 1;
      emSignals.forEach(sig => {
        yrs.forEach(yr => {
          const v = ob.em[sig][yr] || 0;
          if (v > emMax) emMax = v;
        });
      });
      emMax = Math.ceil(emMax / 5) * 5 || 5;  // round up to nearest 5

      // Multi-line SVG chart
      const emW = 480, emH = 140, emPadL = 32, emPadR = 8, emPadT = 14, emPadB = 26;
      const emPlotW = emW - emPadL - emPadR, emPlotH = emH - emPadT - emPadB;
      dhtml += '<svg width="100%" viewBox="0 0 ' + emW + ' ' + emH + '" style="max-width:520px;display:block;margin:0 auto">';

      // Y-axis gridlines
      for (let g = 0; g <= emMax; g += 5) {
        const gy = emPadT + emPlotH - (g / emMax * emPlotH);
        dhtml += '<line x1="' + emPadL + '" y1="' + gy.toFixed(1) + '" x2="' + (emW - emPadR) + '" y2="' + gy.toFixed(1) + '" stroke="rgba(0,0,0,.06)" stroke-width=".5"/>';
        dhtml += '<text x="' + (emPadL - 4) + '" y="' + (gy + 3).toFixed(1) + '" text-anchor="end" font-size="8" font-family="var(--font-mono)" fill="var(--muted)">' + g + '</text>';
      }

      // X-axis year labels
      const emXStep = yrs.length > 1 ? emPlotW / (yrs.length - 1) : emPlotW;
      yrs.forEach((yr, i) => {
        const x = emPadL + i * emXStep;
        dhtml += '<text x="' + x.toFixed(1) + '" y="' + (emH - 4) + '" text-anchor="middle" font-size="7" font-family="var(--font-mono)" fill="var(--muted)">' + yr.split("-")[0].slice(2) + '</text>';
      });

      // Draw lines for each signal
      emSignals.forEach(sig => {
        const color = emColors[sig] || '#999';
        let linePath = '';
        yrs.forEach((yr, i) => {
          const x = emPadL + i * emXStep;
          const v = ob.em[sig][yr] || 0;
          const y = emPadT + emPlotH - (v / emMax * emPlotH);
          linePath += (i === 0 ? 'M' : 'L') + x.toFixed(1) + ',' + y.toFixed(1);
        });
        dhtml += '<polyline points="' + linePath.replace(/[ML]/g, function(m, off) { return off === 0 ? '' : ' '; }).trim() + '" fill="none" stroke="' + color + '" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" opacity=".85"/>';

        // End-of-line dot + value label
        const lastYr = yrs[yrs.length - 1];
        const lastV = ob.em[sig][lastYr] || 0;
        const lastX = emPadL + (yrs.length - 1) * emXStep;
        const lastY = emPadT + emPlotH - (lastV / emMax * emPlotH);
        dhtml += '<circle cx="' + lastX.toFixed(1) + '" cy="' + lastY.toFixed(1) + '" r="2.5" fill="' + color + '"/>';
      });

      dhtml += '</svg>';

      // Legend row
      dhtml += '<div style="display:flex;flex-wrap:wrap;gap:12px;justify-content:center;margin:8px 0 14px;font-size:.62rem;font-family:var(--font-mono)">';
      emSignals.forEach(sig => {
        const color = emColors[sig] || '#999';
        dhtml += '<span><span style="display:inline-block;width:16px;height:3px;background:' + color + ';border-radius:2px;margin-right:4px;vertical-align:middle;opacity:.85"></span>' + sig + '</span>';
      });
      dhtml += '</div>';

      // Totals callout row
      dhtml += '<div style="display:flex;flex-wrap:wrap;gap:10px;justify-content:center;margin:4px 0 6px">';
      emSignals.forEach(sig => {
        const total = ob.emt[sig] || 0;
        const color = emColors[sig] || '#999';
        dhtml += '<div style="text-align:center;padding:6px 12px;background:rgba(0,0,0,.02);border-radius:var(--radius);border:1px solid rgba(0,0,0,.05)">';
        dhtml += '<div style="font-size:1.1rem;font-weight:700;font-family:var(--font-mono);color:' + color + '">' + total + '</div>';
        dhtml += '<div style="font-size:.58rem;font-family:var(--font-mono);color:var(--muted);line-height:1.3">' + sig + '</div>';
        dhtml += '</div>';
      });
      dhtml += '</div>';
      dhtml += '<div style="font-size:.58rem;color:var(--muted);font-family:var(--font-mono);text-align:center;margin-top:4px">Totals are cross-cutting \u2014 postings may match multiple signals and are already counted in canonical areas (Strategy, Ethics/CSR, etc.)</div>';

      dhtml += '</div>';
    }

    // ── Lightcast Emerging Signals Trends ──
    if (JM.es) {
      dhtml += '<div style="margin-top:22px"><div style="font-size:.72rem;font-weight:600;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:4px">Lightcast Emerging Field Signals</div>';
      dhtml += '<div style="font-size:.64rem;color:var(--muted);font-family:var(--font-mono);margin-bottom:14px">Institutions with high skill indices in emerging areas (AI, DEI, Analytics) \u2014 based on 828K Lightcast postings</div>';

      const lcSignals = ['ai', 'dei', 'analytics'];
      const lcLabels = {'ai': 'AI/ML', 'dei': 'DEI', 'analytics': 'Analytics/Data', 'sustainability': 'Sustainability'};
      const lcColors = {'ai': '#8e5ba0', 'dei': '#a878a8', 'analytics': '#3a8a8a', 'sustainability': '#6a9a4e'};

      // Find max value for consistent Y-axis
      let lcMax = 1;
      lcSignals.forEach(sig => {
        yrs.forEach(yr => {
          const v = JM.es[sig][yr] || 0;
          if (v > lcMax) lcMax = v;
        });
      });

      // Sparkline for each signal
      lcSignals.forEach(sig => {
        if (!JM.es[sig]) return;
        const vals = yrs.map(yr => JM.es[sig][yr] || 0);
        const latest = vals[vals.length - 1];
        const first = vals[0];
        const growth = first > 0 ? Math.round((latest - first) / first * 100) : 0;

        dhtml += '<div style="display:flex;align-items:center;gap:12px;padding:8px 0;border-bottom:1px solid var(--dust)">';
        dhtml += '<div style="width:120px;font-size:.74rem;font-weight:600;color:var(--ink)">' + lcLabels[sig] + '</div>';
        dhtml += '<div style="flex:1;display:flex;align-items:flex-end;gap:2px;height:40px">';
        vals.forEach((v, i) => {
          const h = (v / lcMax) * 100;
          dhtml += '<div style="flex:1;background:'+(lcColors[sig]||'var(--sage)')+';border-radius:2px 2px 0 0;height:'+h+'%;cursor:pointer;transition:all .3s" title="'+yrs[i]+': '+v+' institutions"></div>';
        });
        dhtml += '</div>';
        dhtml += '<div style="width:40px;text-align:right;font-family:var(--font-mono);font-size:.78rem;font-weight:700;color:var(--charcoal)">' + latest + '</div>';
        dhtml += '<div style="width:50px;text-align:right;font-family:var(--font-mono);font-size:.68rem;color:'+(growth>0?'var(--sage)':'var(--muted)')+'">'+(growth>0?'+':'')+growth+'%</div>';
        dhtml += '</div>';
      });

      dhtml += '<div style="font-size:.58rem;color:var(--muted);font-family:var(--font-mono);margin-top:8px">Count = institutions per year with skill index above threshold (AI/Analytics >= 0.7, DEI >= 0.6)</div>';
      dhtml += '</div>';
    }

    // Insight
    const firstPct = ob.trend[yrs[0]] ? ob.trend[yrs[0]].pct : 0;
    const lastPctOb = ob.trend[yrs[yrs.length-1]] ? ob.trend[yrs[yrs.length-1]].pct : 0;
    const ecLast = ob.trend[yrs[yrs.length-1]] ? ob.trend[yrs[yrs.length-1]].ec : 0;
    const ecFirst = ob.trend[yrs[0]] ? ob.trend[yrs[0]].ec : 0;
    dhtml += '<div class="jm-insight" style="margin-top:14px">';
    dhtml += '<strong>Open Field positions grew from ' + firstPct.toFixed(0) + '% to ' + lastPctOb.toFixed(0) + '% of all postings</strong> over the tracked period. ';
    dhtml += 'These are predominantly elite institutions (Harvard, MIT, Oxford, Northwestern) posting area-agnostic positions \u2014 suggesting top schools increasingly value research quality over field specialization. ';
    if (ecLast > ecFirst) {
      dhtml += '<strong>Ethics/CSR is an emerging hiring category</strong>, growing from ' + ecFirst + ' to ' + ecLast + ' postings per cycle. ';
    }
    dhtml += 'The ' + macroPct + '% Macro lean indicates these open positions skew toward strategy/OT-adjacent departments.';
    dhtml += '</div>';

    dhtml += '</div></div>';
  }

  // ── Component 2: Compensation Intelligence ──
  let chtml = '<div class="table-wrap"><div class="table-title">Compensation Intelligence <span class="count">' + mt.compN + ' records</span></div><div style="padding:16px">';

  // 2a: Salary Timeline
  chtml += '<div style="font-size:.72rem;font-weight:600;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:8px">Salary Timeline</div>';
  chtml += '<table class="jm-salary-table sortable"><thead><tr><th>Cycle</th><th>N</th><th>Mean</th><th>Median</th><th>Trend</th></tr></thead><tbody>';

  // Collect medians for sparkline
  const medians = [];
  yrs.forEach(yr => {
    const s = JM.ca[yr];
    if (s) medians.push(s.med);
  });
  const sMin = Math.min(...medians);
  const sMax = Math.max(...medians);
  const sRange = sMax - sMin || 1;

  yrs.forEach((yr, idx) => {
    const s = JM.ca[yr];
    if (!s) return;
    // Mini sparkline: just this year's position as a bar
    const sparkPct = ((s.med - sMin) / sRange * 100).toFixed(0);
    chtml += '<tr><td>' + yr.split('-')[0] + '</td><td style="text-align:right">' + s.n + '</td><td style="text-align:right">$' + Math.round(s.mean/1000) + 'K</td><td style="text-align:right;font-weight:600">$' + Math.round(s.med/1000) + 'K</td>';
    chtml += '<td><div style="width:80px;height:10px;background:var(--cream);border-radius:2px;overflow:hidden;display:inline-block;vertical-align:middle"><div style="width:' + sparkPct + '%;height:100%;background:var(--rust-light);border-radius:2px"></div></div></td></tr>';
  });
  chtml += '</tbody></table>';

  // SVG sparkline for overall trend
  if (medians.length >= 3) {
    const svgW = 200, svgH = 36, pad = 4;
    let pts = medians.map((v, i) => {
      const x = pad + (i / (medians.length - 1)) * (svgW - 2 * pad);
      const y = svgH - pad - ((v - sMin) / sRange) * (svgH - 2 * pad);
      return x.toFixed(1) + ',' + y.toFixed(1);
    }).join(' ');
    chtml += '<div style="margin:10px 0 18px;text-align:center"><svg width="' + svgW + '" height="' + svgH + '" class="jm-sparkline"><polyline points="' + pts + '" fill="none" stroke="var(--rust)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>';
    // First and last dots
    const fx = pad, fy = svgH - pad - ((medians[0] - sMin) / sRange) * (svgH - 2 * pad);
    const lx = pad + ((medians.length - 1) / (medians.length - 1)) * (svgW - 2 * pad);
    const ly = svgH - pad - ((medians[medians.length-1] - sMin) / sRange) * (svgH - 2 * pad);
    chtml += '<circle cx="' + fx.toFixed(1) + '" cy="' + fy.toFixed(1) + '" r="3" fill="var(--rust)"/>';
    chtml += '<circle cx="' + lx.toFixed(1) + '" cy="' + ly.toFixed(1) + '" r="3" fill="var(--rust)"/>';
    chtml += '<text x="' + (fx + 6) + '" y="' + (fy - 4) + '" font-size="9" font-family="var(--font-mono)" fill="var(--muted)">$' + Math.round(medians[0]/1000) + 'K</text>';
    chtml += '<text x="' + (lx - 30) + '" y="' + (ly - 4) + '" font-size="9" font-family="var(--font-mono)" fill="var(--rust)">$' + Math.round(medians[medians.length-1]/1000) + 'K</text>';
    chtml += '</svg></div>';
  }

  // 2b: Salary by School Type (using tier classification)
  chtml += '<div style="font-size:.72rem;font-weight:600;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-family:var(--font-mono);margin-bottom:8px">Salary by School Type</div>';
  const tierColors = {
    'R1_elite':'#7a1c1c', 'R1':'var(--rust)', 'intl_elite':'var(--ocean)', 'R2':'var(--sage)',
    'regional':'var(--muted)', 'teaching':'var(--sand)', 'non_academic':'var(--brown)', 'other':'var(--stone)',
    // Legacy 3-tier mappings for backwards compatibility with job market data
    'Research':'var(--rust)', 'Balanced':'var(--rust-light)', 'Teaching':'var(--sage)'
  };
  const tiers = JM.co ? Object.keys(JM.co) : ['Research','Balanced','Teaching'];
  const maxTierSal = Math.max(...tiers.map(t => JM.co[t] ? JM.co[t].mean : 0));

  tiers.forEach(tier => {
    const s = JM.co[tier];
    const t = JM.tl[tier];
    if (!s) return;
    const pct = (s.mean / maxTierSal * 100).toFixed(0);
    const tierLabel = {R1_elite:'R1 Elite★', R1:'R1', intl_elite:'Intl Elite', R2:'R2', regional:'Regional', teaching:'Teaching', non_academic:'Non-Academic', other:'Other', Research:'Research', Balanced:'Balanced', Teaching:'Teaching'}[tier] || tier;
    chtml += '<div class="jm-orient-bar"><span class="jm-orient-label">' + tierLabel + '</span>';
    chtml += '<div class="jm-orient-fill" style="width:' + pct + '%;background:' + (tierColors[tier]||'var(--dust)') + '">$' + Math.round(s.mean/1000) + 'K</div>';
    chtml += '<span class="jm-orient-meta">n=' + s.n + (t ? ' \u00B7 ' + t.med + ' courses' : '') + '</span></div>';
  });

  chtml += '</div></div>';

  // ── Component 3: Institutional Power Map ──
  let phtml = '<div class="table-wrap"><div class="table-title">Institutional Power Map <span class="count">hiring + editorial influence, top 40</span></div>';
  phtml += '<input type="text" class="table-filter" placeholder="Filter institutions..." oninput="filterTable(this)">';
  phtml += '<table class="jm-power-table sortable"><thead><tr><th>Institution</th><th>Hires</th><th style="text-align:right">Board</th><th style="text-align:right">Influence</th><th style="text-align:right">Dean (LC)</th><th>Top Skill (LC)</th></tr></thead><tbody>';

  // Standardized quadrant classification using z-scores
  // Compute mean and stddev of hires and influence across all th entries
  var allH = JM.th.map(function(x){return x.h || 0;});
  var allE = JM.th.map(function(x){return x.inf || 0;});
  var meanH = allH.reduce(function(a,b){return a+b;},0) / (allH.length || 1);
  var meanE = allE.reduce(function(a,b){return a+b;},0) / (allE.length || 1);
  var sdH = Math.sqrt(allH.reduce(function(a,b){return a + (b-meanH)*(b-meanH);},0) / (allH.length || 1)) || 1;
  var sdE = Math.sqrt(allE.reduce(function(a,b){return a + (b-meanE)*(b-meanE);},0) / (allE.length || 1)) || 1;

  // Sort by z_hires * 0.3 + z_influence * 0.7
  const sorted = JM.th.slice().map(function(inst) {
    var zh = (inst.h - meanH) / sdH;
    var ze = (inst.inf - meanE) / sdE;
    return Object.assign({}, inst, {zh: zh, ze: ze, zCombo: zh * 0.3 + ze * 0.7});
  }).sort(function(a,b){return b.zCombo - a.zCombo;}).slice(0, 40);

  // Quadrant boundary at z=0 (the mean)
  sorted.forEach(function(inst) {
    var isBoise = inst.n.toLowerCase().indexOf('boise state') >= 0;
    var cls = isBoise ? ' class="jm-boise"' : '';
    var journals = inst.j.length ? inst.j.join(', ') : '\u2014';
    var qBadge = '';
    if (inst.zh >= 0 && inst.ze >= 0) qBadge = '<span class="tag" style="background:rgba(168,115,66,.12);color:var(--rust);font-size:.58rem;margin-left:4px" title="Above-avg hiring + above-avg editorial (z_h=' + inst.zh.toFixed(1) + ', z_e=' + inst.ze.toFixed(1) + ')">Empire</span>';
    else if (inst.zh < 0 && inst.ze >= 0) qBadge = '<span class="tag" style="background:rgba(61,107,138,.12);color:rgba(61,107,138,.85);font-size:.58rem;margin-left:4px" title="Below-avg hiring but above-avg editorial (z_h=' + inst.zh.toFixed(1) + ', z_e=' + inst.ze.toFixed(1) + ')">Kingmaker</span>';
    else if (inst.zh >= 0 && inst.ze < 0) qBadge = '<span class="tag" style="background:rgba(90,114,71,.1);color:var(--sage);font-size:.58rem;margin-left:4px" title="Above-avg hiring but below-avg editorial (z_h=' + inst.zh.toFixed(1) + ', z_e=' + inst.ze.toFixed(1) + ')">Consumer</span>';
    else qBadge = '<span class="tag" style="background:rgba(180,175,165,.12);color:var(--muted);font-size:.58rem;margin-left:4px" title="Below-avg hiring + below-avg editorial (z_h=' + inst.zh.toFixed(1) + ', z_e=' + inst.ze.toFixed(1) + ')">Invisible</span>';

    // Lightcast dean hiring
    var deanCell = inst.lc_dean ? '<td style="text-align:right;font-family:var(--font-mono)">' + inst.lc_dean + '</td>' : '<td style="text-align:right;color:var(--muted)">\u2014</td>';

    // Lightcast skill profile sparkbar
    var skillCell = '<td style="color:var(--muted);font-size:.68rem">\u2014</td>';
    if (inst.lc_skills && Object.keys(inst.lc_skills).length > 0) {
      var entries = Object.entries(inst.lc_skills).sort(function(a,b){return b[1]-a[1];});
      var topSkill = entries[0];
      var skillPct = Math.round(topSkill[1] * 100);
      var skillColors = {'research':'#6a9a4e','teaching':'#c47850','innovation':'#8e5ba0','dei':'#a878a8','technology':'#3a8a8a','leadership':'#b88c3e'};
      var skillColor = skillColors[topSkill[0]] || 'var(--sage)';
      skillCell = '<td><div style="position:relative;height:16px;background:var(--dust);border-radius:3px;overflow:hidden;min-width:80px">';
      skillCell += '<div style="position:absolute;left:0;top:0;height:100%;width:' + skillPct + '%;background:' + skillColor + ';transition:width .3s"></div>';
      skillCell += '<span style="position:absolute;left:4px;top:50%;transform:translateY(-50%);font-size:.62rem;color:var(--ink);font-weight:600;z-index:1">' + topSkill[0] + ' ' + skillPct + '%</span>';
      skillCell += '</div></td>';
    }

    phtml += '<tr' + cls + '><td style="font-weight:500">' + escHtml(inst.n.length > 35 ? inst.n.substring(0,33) + '\u2026' : inst.n) + qBadge + '</td>';
    phtml += '<td style="font-family:var(--font-mono);font-weight:600">' + inst.h + '</td>';
    phtml += '<td style="text-align:right;font-family:var(--font-mono)">' + (inst.bs || '\u2014') + '</td>';
    phtml += '<td style="text-align:right;font-family:var(--font-mono)">' + (inst.inf || '\u2014') + '</td>';
    phtml += deanCell;
    phtml += skillCell;
    phtml += '</tr>';
  });
  phtml += '</tbody></table></div>';

  // Insight callout
  phtml += '<div class="jm-insight">' + mt.overlapPct + '% of the top ' + JM.th.length + ' hiring institutions also hold seats on editorial boards of the 19 tracked journals \u2014 suggesting that hiring power and editorial gatekeeping are deeply intertwined.</div>';

  // ══ RIGHT COLUMN ══
  let rhtml = '';

  // ── Component 4a: PhD Programs ──
  rhtml += '<div class="jm-pipeline-card"><h4>Top PhD Programs <span style="font-weight:400;font-size:.68rem;color:var(--muted)">by candidate count</span></h4>';
  JM.pp.slice(0, 20).forEach(p => {
    const bsBadge = p.bs > 0 ? '<span class="jm-pipe-bs">' + p.bs + ' seats</span>' : '';
    rhtml += '<div class="jm-pipe-row"><span class="jm-pipe-name" title="' + escHtml(p.n) + '">' + escHtml(p.n.length > 30 ? p.n.substring(0,28) + '\u2026' : p.n) + '</span>' + bsBadge + '<span class="jm-pipe-count">' + p.c + '</span></div>';
  });
  rhtml += '</div>';

  // ── Component 4b: Placement Destinations ──
  rhtml += '<div class="jm-pipeline-card"><h4>Top Placements <span style="font-weight:400;font-size:.68rem;color:var(--muted)">placement destinations</span></h4>';
  JM.pt.slice(0, 20).forEach(p => {
    const bsBadge = p.bs > 0 ? '<span class="jm-pipe-bs">' + p.bs + ' seats</span>' : '';
    rhtml += '<div class="jm-pipe-row"><span class="jm-pipe-name" title="' + escHtml(p.n) + '">' + escHtml(p.n.length > 30 ? p.n.substring(0,28) + '\u2026' : p.n) + '</span>' + bsBadge + '<span class="jm-pipe-count">' + p.p + '</span></div>';
  });
  rhtml += '</div>';

  // ── Boise State Context Card ──
  rhtml += '<div class="jm-boise-card"><h4>Boise State Context</h4>';
  rhtml += '<div style="font-size:.74rem;line-height:1.7;color:var(--charcoal)">';
  rhtml += '<div><strong>' + bc.hires + '</strong> hires over ' + yrs.length + ' cycles</div>';
  // Area breakdown
  const bAreas = Object.entries(bc.areas).sort((a,b) => b[1] - a[1]);
  if (bAreas.length) {
    rhtml += '<div style="margin:6px 0">';
    bAreas.forEach(([area, count]) => {
      rhtml += '<span style="display:inline-block;padding:2px 6px;margin:2px;border-radius:2px;font-size:.68rem;font-family:var(--font-mono);background:' + (AREA_COLORS[area]||'var(--dust)') + ';color:var(--warm-white)">' + area + ' ' + count + '</span>';
    });
    rhtml += '</div>';
  }
  rhtml += '<div><strong>' + bc.bs + '</strong> editorial board seat' + (bc.bs !== 1 ? 's' : '') + ' (influence: ' + bc.inf + ')</div>';
  if (bc.bench) {
    rhtml += '<div style="margin-top:6px;padding-top:6px;border-top:1px solid rgba(90,114,71,.15)">Balanced/R2 salary benchmark:<br><strong>$' + Math.round(bc.bench.med/1000) + 'K</strong> median (n=' + bc.bench.n + ')</div>';
  }
  rhtml += '</div></div>';

  // ── Journal-Field Reference Card ──
  rhtml += '<div class="jm-jf-card"><h4>Journal\u2013Field Alignment</h4>';
  Object.entries(JM.jf).forEach(([j, fields]) => {
    rhtml += '<div class="jm-jf-row"><span class="jm-jf-name">' + j + '</span><span class="jm-jf-fields">' + fields.join(', ') + '</span></div>';
  });
  rhtml += '</div>';

  // ── Assemble layout ──
  document.getElementById("jmContent").innerHTML = '<div class="jm-grid"><div>' + dhtml + chtml + phtml + '</div><div>' + rhtml + '</div></div>';
  initSortableTables();
}

// ═══ GEOGRAPHIC POWER MAP (View 11) ═══
let geoMapInitialized = false;
let geoProjection = null;
let geoSvg = null;
let geoActiveFilter = 'all';
let geoActiveArea = '';
let geoMapMode = 'us';
let geoShowTies = false;
let geoActiveTier = '';
let geoActivePrestige = '';
let geoShowSkillProfile = false;
let geoIndividualsData = null;

function normalizeGeoInstitutionName(name) {
  if (!name) return '';
  return String(name)
    .toLowerCase()
    .replace(/&/g, ' and ')
    .replace(/[^a-z0-9]+/g, ' ')
    .replace(/\b(the|of|at|for|and)\b/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function buildGeoIndividualsData() {
  if (geoIndividualsData !== null) return geoIndividualsData;

  const out = {
    byInst: {},
    totalMentions: 0,
    mappedMentions: 0,
    uniquePeople: 0,
    mappedUniquePeople: 0,
    mappedInstitutions: 0,
    coveragePct: 0
  };
  if (!BOARDS || !BOARDS.length || !GEO || !GEO.institutions || !GEO.institutions.length) {
    geoIndividualsData = out;
    return out;
  }

  const instByNorm = {};
  const normPairs = [];
  (GEO.institutions || []).forEach(function(inst, idx) {
    const norm = normalizeGeoInstitutionName(inst.n);
    if (!norm) return;
    if (instByNorm[norm] === undefined) instByNorm[norm] = idx;
    normPairs.push([norm, idx]);
  });

  const allPeople = new Set();
  const mappedPeople = new Set();
  const roleWeight = {editor_in_chief: 5, senior_editor: 4, associate_editor: 3, board_member: 2, advisory: 1};
  const roleLabel = {editor_in_chief: 'EIC', senior_editor: 'SE', associate_editor: 'AE', board_member: 'ERB', advisory: 'ADV'};

  BOARDS.forEach(function(journal) {
    (journal.b || []).forEach(function(m) {
      const name = (m.n || '').trim();
      const inst = (m.i || '').trim();
      if (!name || !inst) return;

      out.totalMentions++;
      const personKey = name.toLowerCase() + '||' + inst.toLowerCase();
      allPeople.add(personKey);

      const normInst = normalizeGeoInstitutionName(inst);
      if (!normInst) return;

      let idx = instByNorm[normInst];
      if (idx === undefined) {
        for (let i = 0; i < normPairs.length; i++) {
          const pairNorm = normPairs[i][0];
          if (pairNorm.length < 8 || normInst.length < 8) continue;
          if (pairNorm.indexOf(normInst) >= 0 || normInst.indexOf(pairNorm) >= 0) {
            idx = normPairs[i][1];
            break;
          }
        }
      }
      if (idx === undefined) return;

      out.mappedMentions++;
      mappedPeople.add(personKey);
      if (!out.byInst[idx]) out.byInst[idx] = {mentions: 0, members: {}};

      const rec = out.byInst[idx];
      rec.mentions++;
      const nk = name.toLowerCase();
      if (!rec.members[nk]) rec.members[nk] = {name: name, roles: {}, journals: {}};
      const p = rec.members[nk];
      const r = m.r || 'board_member';
      p.roles[r] = (p.roles[r] || 0) + 1;
      if (journal.t) p.journals[journal.t] = 1;
    });
  });

  out.uniquePeople = allPeople.size;
  out.mappedUniquePeople = mappedPeople.size;
  out.coveragePct = out.uniquePeople ? (out.mappedUniquePeople / out.uniquePeople * 100) : 0;

  Object.keys(out.byInst).forEach(function(idxStr) {
    const rec = out.byInst[idxStr];
    const people = Object.values(rec.members).map(function(p) {
      const roles = Object.keys(p.roles);
      const roleStr = roles
        .sort(function(a, b) { return (roleWeight[b] || 0) - (roleWeight[a] || 0); })
        .map(function(r) { return roleLabel[r] || r; })
        .join('/');
      const jCount = Object.keys(p.journals).length;
      const score = roles.reduce(function(sum, r) { return sum + (roleWeight[r] || 1) * (p.roles[r] || 0); }, 0) + jCount;
      return {name: p.name, roleStr: roleStr, journalCount: jCount, score: score};
    }).sort(function(a, b) { return b.score - a.score || a.name.localeCompare(b.name); });
    rec.people = people;
    rec.uniqueCount = people.length;
    if (people.length > 0) out.mappedInstitutions++;
  });

  geoIndividualsData = out;
  return out;
}

function updateGeoMap() {
  if (!GEO) { document.getElementById("geoContent").innerHTML = '<div class="jm-insight">Geographic data not available. Run prepare_geo_data.py first.</div>'; return; }

  const countries = GEO.countries;
  const totals = GEO.totals;
  const usRegions = GEO.us_regions || [];
  const institutions = GEO.institutions || [];
  const geoIndividuals = buildGeoIndividualsData();
  const ipedsCovered = institutions.filter(function(i){ return (i.ip_fte || 0) > 0; }).length;
  const ncsesCovered = institutions.filter(function(i){ return (i.nh_rd || 0) > 0 || (i.ng_gs || 0) > 0 || (i.ng_pd || 0) > 0 || (i.ng_nf || 0) > 0; }).length;

  // Stats row
  document.getElementById("geoStats").innerHTML =
    '<div class="stat-card accent"><div class="label">Institutions</div><div class="value">' + (totals.institutions || institutions.length) + '</div><div class="sub">mapped on D3 projection</div></div>' +
    '<div class="stat-card"><div class="label">Total Jobs</div><div class="value">' + totals.jobs.toLocaleString() + '</div><div class="sub">across 10 year cycles</div></div>' +
    '<div class="stat-card"><div class="label">Board Members</div><div class="value">' + totals.board.toLocaleString() + '</div><div class="sub">across ' + totals.boardJournals + ' journals</div></div>' +
    '<div class="stat-card"><div class="label">Mapped Individuals</div><div class="value">' + geoIndividuals.mappedUniquePeople.toLocaleString() + '</div><div class="sub">' + geoIndividuals.coveragePct.toFixed(1) + '% of people with institution match</div></div>' +
    '<div class="stat-card"><div class="label">IPEDS Coverage</div><div class="value">' + ipedsCovered.toLocaleString() + '</div><div class="sub">institutions with staff denominator</div></div>' +
    '<div class="stat-card"><div class="label">NCSES Coverage</div><div class="value">' + ncsesCovered.toLocaleString() + '</div><div class="sub">institutions with HERD or GSS metrics</div></div>' +
    '<div class="stat-card sage-accent"><div class="label">Countries</div><div class="value">' + totals.countries + '</div><div class="sub">with hiring or editorial presence</div></div>';

  // Build the layout: map + sidebar
  let html = '';

  // Controls bar
  html += '<div class="geo-map-wrap">';
  html += '<div class="geo-map-controls">';
  html += '<button class="active" id="geoToggleUS" onclick="switchGeoMap(\'us\')">US</button>';
  html += '<button id="geoToggleWorld" onclick="switchGeoMap(\'world\')">World</button>';
  html += '<select id="geoAreaFilter" onchange="filterGeoArea(this.value)">';
  html += '<option value="">All Areas</option>';
  var geoAreas = ["ENT","OB","Strategy","OB/HR","Management","HR","IB"];
  geoAreas.forEach(function(a) { html += '<option value="' + a + '">' + a + '</option>'; });
  html += '</select>';
  html += '<button class="active" id="geoLayerAll" onclick="filterGeoLayer(\'all\')">All</button>';
  html += '<button id="geoLayerHire" onclick="filterGeoLayer(\'hiring\')">Hiring</button>';
  html += '<button id="geoLayerBoard" onclick="filterGeoLayer(\'editorial\')">Editorial</button>';
  html += '<button id="geoLayerIndividuals" onclick="filterGeoLayer(\'individuals\')">Individuals</button>';
  html += '<button id="geoLayerDean" onclick="filterGeoLayer(\'dean\')">Dean/Admin</button>';
  html += '<button id="geoLayerFaculty" onclick="filterGeoLayer(\'faculty\')">Faculty</button>';
  html += '<button id="geoLayerIpedsFte" onclick="filterGeoLayer(\'ipeds_fte\')">IPEDS FTE</button>';
  html += '<button id="geoLayerIpedsComp" onclick="filterGeoLayer(\'ipeds_comp\')">IPEDS CIP52</button>';
  html += '<button id="geoLayerIpedsSalary" onclick="filterGeoLayer(\'ipeds_salary\')">IPEDS Salary</button>';
  html += '<button id="geoLayerIpedsFinance" onclick="filterGeoLayer(\'ipeds_finance\')">IPEDS Finance</button>';
  html += '<button id="geoLayerNcsesHerd" onclick="filterGeoLayer(\'ncses_herd\')">NCSES HERD</button>';
  html += '<button id="geoLayerNcsesGss" onclick="filterGeoLayer(\'ncses_gss\')">NCSES GSS</button>';
  html += '<button id="geoToggleTies" onclick="toggleGeoTies()" title="Show editorial network ties">Ties</button>';
  html += '<button id="geoToggleSkills" onclick="toggleSkillProfile()" title="Color by dominant skill">Skills</button>';
  html += '<select id="geoPrestigeFilter" onchange="filterGeoPrestige(this.value)" style="display:none">';
  html += '<option value="">All Prestige</option>';
  html += '<option value="ft50">FT50 Heavy (5+)</option>';
  html += '<option value="elite">Elite (70%+ A*/A)</option>';
  html += '<option value="broad">Broad (50%+ B/C)</option>';
  html += '</select>';
  html += '</div>';
  html += '<div id="geoTiesLegend" class="geo-ties-legend" style="display:none">';
  html += '<div id="geoTiesStatus" class="geo-ties-status"></div>';
  html += '<span style="margin-right:12px"><svg width="24" height="8" style="vertical-align:middle"><line x1="0" y1="4" x2="24" y2="4" stroke="var(--charcoal)" stroke-width="2"/></svg> FT50-heavy</span>';
  html += '<span style="margin-right:12px"><svg width="24" height="8" style="vertical-align:middle"><line x1="0" y1="4" x2="24" y2="4" stroke="var(--charcoal)" stroke-width="1.5" stroke-dasharray="8,4"/></svg> Elite (A*/A)</span>';
  html += '<span><svg width="24" height="8" style="vertical-align:middle"><line x1="0" y1="4" x2="24" y2="4" stroke="var(--charcoal)" stroke-width="1" stroke-dasharray="4,3"/></svg> Mixed</span>';
  html += '</div>';
  html += '<div id="geoSkillsLegend" class="geo-skills-legend" style="display:none">';
  html += '<span class="legend-title">Dominant Skill:</span>';
  html += '<span style="margin-left:12px"><svg width="14" height="14" style="vertical-align:middle"><circle cx="7" cy="7" r="6" fill="#6a9a4e"/></svg> Research</span>';
  html += '<span><svg width="14" height="14" style="vertical-align:middle"><circle cx="7" cy="7" r="6" fill="#c47850"/></svg> Teaching</span>';
  html += '<span><svg width="14" height="14" style="vertical-align:middle"><circle cx="7" cy="7" r="6" fill="#8e5ba0"/></svg> Innovation</span>';
  html += '<span><svg width="14" height="14" style="vertical-align:middle"><circle cx="7" cy="7" r="6" fill="#a878a8"/></svg> DEI</span>';
  html += '<span><svg width="14" height="14" style="vertical-align:middle"><circle cx="7" cy="7" r="6" fill="#3a8a8a"/></svg> Technology</span>';
  html += '<span><svg width="14" height="14" style="vertical-align:middle"><circle cx="7" cy="7" r="6" fill="#b88c3e"/></svg> Leadership</span>';
  html += '</div>';

  // SVG map container
  html += '<svg id="geoMapSvg" class="geo-map-svg" viewBox="0 0 960 600" preserveAspectRatio="xMidYMid meet">';
  html += '<g id="geoStatesGroup"></g>';
  html += '<g id="geoTiesGroup"></g>';
  html += '<g id="geoMarkersGroup"></g>';
  html += '</svg>';
  html += '</div>';

  // Tooltip div (appended to body later)

  // Tables below map
  // Country ranking
  const ranked = countries.filter(function(c) { return c.c !== "Unknown" && (c.jt > 0 || c.bt > 0); });
  const maxCombined = Math.max.apply(null, ranked.map(function(c) { return c.jt + c.bt * 2; }));

  // Hiring trends table
  var trendCountries = ranked.filter(function(c) { return Object.keys(c.jy).length >= 3; }).slice(0, 8);
  if (trendCountries.length > 0) {
    var trendYearSet = {};
    trendCountries.forEach(function(c) { Object.keys(c.jy).forEach(function(y) { trendYearSet[y] = 1; }); });
    var allYears = Object.keys(trendYearSet).sort();
    html += '<div class="table-wrap"><div class="table-title">Hiring Trends by Country <span class="count">jobs per cycle</span></div>';
    html += '<table class="sortable"><thead><tr><th>Country</th>';
    allYears.forEach(function(y) { html += '<th style="text-align:right;font-size:.6rem">' + y + '</th>'; });
    html += '<th style="text-align:right">Trend</th></tr></thead><tbody>';
    trendCountries.forEach(function(c) {
      html += '<tr><td class="journal-name">' + escHtml(c.c) + '</td>';
      var vals = allYears.map(function(y) { return c.jy[y] || 0; });
      allYears.forEach(function(y) { html += '<td class="num">' + (c.jy[y] || '\u2014') + '</td>'; });
      var recent = vals.slice(-3).reduce(function(a,b){return a+b;}, 0) / 3;
      var early = vals.slice(0,3).reduce(function(a,b){return a+b;}, 0) / 3;
      var trend = early > 0 ? ((recent - early) / early * 100) : 0;
      var trendIcon = trend > 10 ? '\u2191' : trend < -10 ? '\u2193' : '\u2192';
      var trendColor = trend > 10 ? 'var(--up)' : trend < -10 ? 'var(--down)' : 'var(--muted)';
      html += '<td class="num" style="color:' + trendColor + '">' + trendIcon + ' ' + (trend >= 0 ? '+' : '') + Math.round(trend) + '%</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // ── RIGHT COLUMN ──
  let rhtml = '';

  // Detail panel (populated on marker click)
  rhtml += '<div class="geo-detail-panel" id="geoDetailPanel"><div id="geoDetailContent">Click a marker on the map to see institution details.</div></div>';

  // Legend — clickable tier toggles (7 categories for full institution type breakdown)
  rhtml += '<div class="geo-detail-card"><h4>Marker Legend</h4>';
  rhtml += '<div style="font-size:.7rem;line-height:1.8">';
  rhtml += '<div class="geo-legend-item" data-tier="R1_elite" onclick="toggleGeoTier(\'R1_elite\')" style="cursor:pointer;padding:2px 4px;border-radius:3px;transition:background .15s"><span class="legend-dot" style="background:rgba(122,28,28,.85)"></span> R1 Elite</div>';
  rhtml += '<div class="geo-legend-item" data-tier="R1" onclick="toggleGeoTier(\'R1\')" style="cursor:pointer;padding:2px 4px;border-radius:3px;transition:background .15s"><span class="legend-dot" style="background:rgba(166,93,60,.85)"></span> R1</div>';
  rhtml += '<div class="geo-legend-item" data-tier="intl_elite" onclick="toggleGeoTier(\'intl_elite\')" style="cursor:pointer;padding:2px 4px;border-radius:3px;transition:background .15s"><span class="legend-dot" style="background:rgba(61,107,138,.85)"></span> Intl Elite</div>';
  rhtml += '<div class="geo-legend-item" data-tier="R2" onclick="toggleGeoTier(\'R2\')" style="cursor:pointer;padding:2px 4px;border-radius:3px;transition:background .15s"><span class="legend-dot" style="background:rgba(90,114,71,.85)"></span> R2</div>';
  rhtml += '<div class="geo-legend-item" data-tier="regional" onclick="toggleGeoTier(\'regional\')" style="cursor:pointer;padding:2px 4px;border-radius:3px;transition:background .15s"><span class="legend-dot" style="background:rgba(158,150,136,.7)"></span> Regional</div>';
  rhtml += '<div class="geo-legend-item" data-tier="teaching" onclick="toggleGeoTier(\'teaching\')" style="cursor:pointer;padding:2px 4px;border-radius:3px;transition:background .15s"><span class="legend-dot" style="background:rgba(200,180,150,.7)"></span> Teaching</div>';
  rhtml += '<div class="geo-legend-item" data-tier="non_academic" onclick="toggleGeoTier(\'non_academic\')" style="cursor:pointer;padding:2px 4px;border-radius:3px;transition:background .15s"><span class="legend-dot" style="background:rgba(140,120,100,.6)"></span> Non-Academic</div>';
  rhtml += '<div class="geo-legend-item" data-tier="other" onclick="toggleGeoTier(\'other\')" style="cursor:pointer;padding:2px 4px;border-radius:3px;transition:background .15s"><span class="legend-dot" style="background:rgba(180,180,180,.5)"></span> Other</div>';
  rhtml += '<div style="margin-top:6px"><div style="font-size:.62rem;color:var(--muted);margin-bottom:2px">Network Ties by Discipline (toggle: Ties)</div>';
  ['ENT','OB','Strategy','Management','HR','IB','OB/HR'].forEach(function(d) {
    var hex = DISC_HEX[d];
    rhtml += '<div style="display:inline-block;margin:1px 4px"><span style="display:inline-block;width:14px;border-top:2.5px dashed ' + hex + ';margin-right:3px;vertical-align:middle"></span><span style="font-size:.6rem">' + d + '</span></div>';
  });
  rhtml += '</div>';
  rhtml += '<div style="margin-top:4px;color:var(--muted)">Bubble size = selected layer (power or mapped individuals)</div>';
  rhtml += '<div style="margin-top:2px;color:var(--muted);font-size:.62rem">Click tiers above to filter</div>';
  rhtml += '</div></div>';

  // Top 15 institutions list
  rhtml += '<div class="geo-detail-card"><h4>Top 15 Institutions</h4>';
  institutions.slice(0, 15).forEach(function(inst, i) {
    rhtml += '<div class="geo-us-region" style="cursor:pointer" onclick="showGeoDetail(' + i + ')">';
    rhtml += '<span class="geo-rname">' + (i+1) + '. ' + escHtml(inst.n.length > 32 ? inst.n.substring(0,30) + '\u2026' : inst.n) + '</span>';
    rhtml += '<span class="geo-rcount">' + inst.jt + '/' + inst.bt + '</span>';
    rhtml += '</div>';
  });
  rhtml += '</div>';

  // US Regional breakdown
  rhtml += '<div class="geo-detail-card"><h4>US Regional Distribution</h4>';
  var totalUS = usRegions.reduce(function(s, r) { return s + r.t; }, 0);
  usRegions.slice(0, 12).forEach(function(r) {
    var pct = totalUS > 0 ? (r.t / totalUS * 100) : 0;
    rhtml += '<div class="geo-us-region"><span class="geo-rname">' + escHtml(r.r) + '</span><span class="geo-rcount">' + r.t + ' (' + Math.round(pct) + '%)</span></div>';
  });
  rhtml += '</div>';

  // Power concentration
  rhtml += '<div class="geo-detail-card"><h4>Power Concentration</h4>';
  var usData = countries.find(function(c) { return c.c === "USA"; });
  var usB = usData ? usData.bt : 0;
  var usJ = usData ? usData.jt : 0;
  rhtml += '<div style="font-size:.74rem;line-height:1.8;color:var(--charcoal)">';
  rhtml += '<div>US hiring share: <strong>' + Math.round(usJ/totals.jobs*100) + '%</strong></div>';
  rhtml += '<div>US editorial share: <strong>' + Math.round(usB/totals.board*100) + '%</strong></div>';
  var top5J = ranked.slice(0,5).reduce(function(s,c){return s+c.jt;},0);
  var top5B = ranked.slice(0,5).reduce(function(s,c){return s+c.bt;},0);
  rhtml += '<div>Top 5 countries: <strong>' + Math.round(top5J/totals.jobs*100) + '%</strong> hiring, <strong>' + Math.round(top5B/totals.board*100) + '%</strong> editorial</div>';
  rhtml += '</div></div>';

  rhtml += '<div class="jm-insight">Bubble size reflects combined power: hiring volume (30%) + editorial influence (70%). Larger bubbles indicate institutions that both hire frequently and hold editorial board positions at top journals.</div>';

  document.getElementById("geoContent").innerHTML = '<div class="geo-grid"><div>' + html + '</div><div>' + rhtml + '</div></div>';

  // Add tooltip div if not exists
  if (!document.getElementById('geoTooltip')) {
    var tt = document.createElement('div');
    tt.id = 'geoTooltip';
    tt.className = 'geo-tooltip';
    document.body.appendChild(tt);
  }

  // Add detail panel if not exists
  if (!document.getElementById('geoDetailPanel')) {
    var panel = document.createElement('div');
    panel.id = 'geoDetailPanel';
    panel.className = 'geo-detail-panel';
    panel.innerHTML = '<button class="geo-detail-close" onclick="closeGeoDetail()">&times;</button><div id="geoDetailContent"></div>';
    document.body.appendChild(panel);
  }

  // Initialize D3 map
  initGeoMap();
  initSortableTables();
}

function initGeoMap() {
  var svgEl = document.getElementById('geoMapSvg');
  if (!svgEl) return;

  geoSvg = d3.select('#geoMapSvg');
  geoSvg.selectAll('*').remove();

  var statesG = geoSvg.append('g').attr('id', 'geoStatesGroup');
  var tiesG = geoSvg.append('g').attr('id', 'geoTiesGroup');
  var markersG = geoSvg.append('g').attr('id', 'geoMarkersGroup');

  // Zoom behavior
  var zoom = d3.zoom()
    .scaleExtent([1, 8])
    .on('zoom', function(event) {
      statesG.attr('transform', event.transform);
      tiesG.attr('transform', event.transform);
      markersG.attr('transform', event.transform);
    });
  geoSvg.call(zoom);

  loadGeoMapData('us');
}

function loadGeoMapData(mode) {
  geoMapMode = mode;
  var statesG = d3.select('#geoStatesGroup');
  var tiesG = d3.select('#geoTiesGroup');
  var markersG = d3.select('#geoMarkersGroup');
  statesG.selectAll('*').remove();
  tiesG.selectAll('*').remove();
  markersG.selectAll('*').remove();

  // Reset zoom
  geoSvg.transition().duration(300).call(
    d3.zoom().scaleExtent([1,8]).on('zoom', function(event) {
      statesG.attr('transform', event.transform);
      tiesG.attr('transform', event.transform);
      markersG.attr('transform', event.transform);
    }).transform,
    d3.zoomIdentity
  );

  if (mode === 'us') {
    geoProjection = d3.geoAlbersUsa().scale(1100).translate([480, 300]);
    d3.json('https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json').then(function(us) {
      var path = d3.geoPath().projection(geoProjection);
      var states = topojson.feature(us, us.objects.states).features;

      // Calculate max state R&D for color scaling
      var maxStateRD = 0;
      if (GEO.states) {
        GEO.states.forEach(function(s) {
          if (s.rd_spend && s.rd_spend > maxStateRD) maxStateRD = s.rd_spend;
        });
      }

      statesG.selectAll('path')
        .data(states)
        .enter().append('path')
        .attr('class', 'state-path')
        .attr('d', path)
        .attr('data-state-id', function(d) { return d.id; })
        .style('fill', function(d) {
          var stateData = getStateData(d.id);
          if (!stateData) return 'var(--sand)';

          // Color by R&D spending (user preference: "based on research funding")
          if (stateData.rd_spend && maxStateRD > 0) {
            var intensity = stateData.rd_spend / maxStateRD;
            var opacity = 0.1 + intensity * 0.4;
            return 'rgba(106,154,78,' + opacity + ')';
          }

          // Fallback: light sand if no R&D data
          return 'var(--sand)';
        })
        .on('mouseenter', handleStateHover)
        .on('mousemove', handleStateHoverMove)
        .on('mouseleave', handleStateHoverEnd)
        .on('click', handleStateClick);

      renderGeoMarkers();
    }).catch(function(err) {
      console.error('US map load failed:', err);
      renderGeoMarkers();
    });
  } else {
    geoProjection = d3.geoNaturalEarth1().scale(160).translate([480, 300]);
    d3.json('https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json').then(function(world) {
      var path = d3.geoPath().projection(geoProjection);
      var lands = topojson.feature(world, world.objects.countries).features;
      statesG.selectAll('path')
        .data(lands)
        .enter().append('path')
        .attr('class', 'country-path')
        .attr('d', path);
      renderGeoMarkers();
    }).catch(function(err) {
      console.error('World map load failed:', err);
      renderGeoMarkers();
    });
  }
}

function renderGeoMarkers() {
  var institutions = GEO.institutions || [];
  var geoIndividuals = buildGeoIndividualsData();
  var instIdxMap = new Map();
  institutions.forEach(function(inst, idx) { instIdxMap.set(inst, idx); });
  var memberCountForInst = function(inst) {
    var idx = instIdxMap.get(inst);
    if (idx === undefined) return 0;
    var rec = geoIndividuals.byInst[idx];
    return rec ? (rec.uniqueCount || 0) : 0;
  };

  var markersG = d3.select('#geoMarkersGroup');
  markersG.selectAll('*').remove();

  // Filter by area, layer, and orientation
  var filtered = institutions.filter(function(inst) {
    if (geoActiveArea) {
      var areas = inst.areas || {};
      if (!areas[geoActiveArea]) return false;
    }
    if (geoActiveFilter === 'hiring' && inst.jt < 1) return false;
    if (geoActiveFilter === 'editorial' && inst.bt < 1) return false;
    if (geoActiveFilter === 'individuals' && memberCountForInst(inst) < 1) return false;
    if (geoActiveFilter === 'dean' && (!inst.lc_dean || inst.lc_dean < 1)) return false;
    if (geoActiveFilter === 'faculty' && (!inst.lc_faculty || inst.lc_faculty < 1)) return false;
    if (geoActiveFilter === 'ipeds_fte' && (!inst.ip_fte || inst.ip_fte < 1)) return false;
    if (geoActiveFilter === 'ipeds_comp' && (!inst.ip_c52 || inst.ip_c52 < 1)) return false;
    if (geoActiveFilter === 'ipeds_salary' && (!inst.ip_sal || inst.ip_sal < 1)) return false;
    if (geoActiveFilter === 'ipeds_finance' && (!inst.ip_rev || inst.ip_rev < 1)) return false;
    if (geoActiveFilter === 'ncses_herd' && (!inst.nh_rd || inst.nh_rd < 1)) return false;
    if (geoActiveFilter === 'ncses_gss' && (!inst.ng_gs || inst.ng_gs < 1) && (!inst.ng_pd || inst.ng_pd < 1) && (!inst.ng_nf || inst.ng_nf < 1)) return false;
    if (geoActiveTier && inst.tier !== geoActiveTier) return false;
    return true;
  });

  // Compute power for sizing (adapt based on active filter)
  var sizeMetric = function(d) {
    if (geoActiveFilter === 'dean') return d.lc_dean || 0;
    if (geoActiveFilter === 'faculty') return d.lc_faculty || 0;
    if (geoActiveFilter === 'individuals') return memberCountForInst(d);
    if (geoActiveFilter === 'ipeds_fte') return d.ip_fte || 0;
    if (geoActiveFilter === 'ipeds_comp') return d.ip_c52 || 0;
    if (geoActiveFilter === 'ipeds_salary') return d.ip_sal || 0;
    if (geoActiveFilter === 'ipeds_finance') return d.ip_rev ? Math.log10(d.ip_rev + 1) : 0;
    if (geoActiveFilter === 'ncses_herd') return d.nh_rd ? Math.log10(d.nh_rd + 1) : 0;
    if (geoActiveFilter === 'ncses_gss') return (d.ng_gs || 0) + (d.ng_pd || 0) + (d.ng_nf || 0);
    return d.jt * 0.3 + d.inf * 0.7; // default: combined power
  };
  var maxPow = Math.max.apply(null, filtered.map(sizeMetric));
  if (maxPow < 1) maxPow = 1;
  var sizeScale = d3.scaleSqrt().domain([0, maxPow]).range([3, 22]);

  var tierColor = function(tier) {
    var colors = {
      'R1_elite': '#7a1c1c',
      'R1': 'var(--rust)',
      'intl_elite': 'var(--ocean)',
      'R2': 'var(--sage)',
      'regional': 'var(--muted)',
      'teaching': 'var(--sand)',
      'non_academic': 'var(--brown)',
      'other': 'var(--stone)'
    };
    return colors[tier] || 'var(--stone)';
  };

  var tooltip = document.getElementById('geoTooltip');

  var markers = markersG.selectAll('.marker')
    .data(filtered.filter(function(d) {
      var coords = geoProjection([d.lon, d.lat]);
      return coords !== null;
    }))
    .enter().append('g')
    .attr('class', 'marker')
    .attr('transform', function(d) {
      var c = geoProjection([d.lon, d.lat]);
      return c ? 'translate(' + c[0] + ',' + c[1] + ')' : 'translate(-999,-999)';
    })
    .on('mouseenter', function(event, d) {
      var h = '<div class="gt-name">' + escHtml(d.n) + '</div>';
      h += '<div class="gt-loc">' + escHtml((d.ci || '') + (d.st ? ', ' + d.st : '') + (d.cc ? ' \u00B7 ' + d.cc : '')) + '</div>';
      var tierLabels = {R1_elite:'R1 Elite★', R1:'R1', intl_elite:'Intl Elite', R2:'R2', regional:'Regional', teaching:'Teaching', non_academic:'Non-Academic', other:'Other'};
      if (d.tier) h += '<div style="font-size:.64rem;color:' + tierHex(d.tier) + '">' + (tierLabels[d.tier] || d.tier) + '</div>';
      h += '<div class="gt-sep"></div>';
      h += '<div class="gt-row"><span class="gt-label">Hires (10yr)</span><span class="gt-val">' + d.jt + '</span></div>';
      h += '<div class="gt-row"><span class="gt-label">Board Seats</span><span class="gt-val">' + d.bt + '</span></div>';
      var memberCount = memberCountForInst(d);
      if (memberCount > 0) h += '<div class="gt-row"><span class="gt-label">Mapped Individuals</span><span class="gt-val">' + memberCount + '</span></div>';
      if (d.lc_dean) h += '<div class="gt-row"><span class="gt-label">Dean/Admin (LC)</span><span class="gt-val">' + d.lc_dean + '</span></div>';
      if (d.lc_faculty) h += '<div class="gt-row"><span class="gt-label">Faculty (LC)</span><span class="gt-val">' + d.lc_faculty + '</span></div>';
      if (d.ip_fte) h += '<div class="gt-row"><span class="gt-label">IPEDS Staff FTE</span><span class="gt-val">' + Math.round(d.ip_fte).toLocaleString() + '</span></div>';
      if (d.ip_ttf) h += '<div class="gt-row"><span class="gt-label">IPEDS TT FTE</span><span class="gt-val">' + Math.round(d.ip_ttf).toLocaleString() + '</span></div>';
      if (d.ip_tts) h += '<div class="gt-row"><span class="gt-label">IPEDS TT Share</span><span class="gt-val">' + Math.round(d.ip_tts * 1000) / 10 + '%</span></div>';
      if (d.ip_c52) h += '<div class="gt-row"><span class="gt-label">IPEDS CIP52 Completions</span><span class="gt-val">' + Math.round(d.ip_c52).toLocaleString() + '</span></div>';
      if (d.ip_sal) h += '<div class="gt-row"><span class="gt-label">IPEDS Avg Salary</span><span class="gt-val">$' + Math.round(d.ip_sal/1000) + 'K</span></div>';
      if (d.ip_rev) h += '<div class="gt-row"><span class="gt-label">IPEDS Revenue</span><span class="gt-val">$' + Math.round(d.ip_rev/1000000).toLocaleString() + 'M</span></div>';
      if (d.nh_rd) h += '<div class="gt-row"><span class="gt-label">NCSES HERD R&D</span><span class="gt-val">$' + Math.round(d.nh_rd/1000).toLocaleString() + 'M</span></div>';
      if (d.ng_gs) h += '<div class="gt-row"><span class="gt-label">NCSES GSS Grad Students</span><span class="gt-val">' + Math.round(d.ng_gs).toLocaleString() + '</span></div>';
      if (d.ng_pd) h += '<div class="gt-row"><span class="gt-label">NCSES GSS Postdocs</span><span class="gt-val">' + Math.round(d.ng_pd).toLocaleString() + '</span></div>';
      if (d.ng_nf) h += '<div class="gt-row"><span class="gt-label">NCSES GSS Nonfaculty</span><span class="gt-val">' + Math.round(d.ng_nf).toLocaleString() + '</span></div>';
      if (d.sal) h += '<div class="gt-row"><span class="gt-label">Salary</span><span class="gt-val">$' + Math.round(d.sal.mean/1000) + 'K (n=' + d.sal.n + ')</span></div>';
      if (d.tl) h += '<div class="gt-row"><span class="gt-label">Load</span><span class="gt-val">' + d.tl + ' courses</span></div>';
      if (d.lc_skills) {
        var topSkills = Object.entries(d.lc_skills).sort(function(a,b){return b[1]-a[1];}).slice(0,3).map(function(e){return e[0]+' ('+Math.round(e[1]*100)+'%)';}).join(', ');
        h += '<div class="gt-row"><span class="gt-label">Top Skills</span><span class="gt-val" style="font-size:.62rem">' + topSkills + '</span></div>';
      }
      if (d.areas) {
        var topA = Object.entries(d.areas).sort(function(a,b){return b[1]-a[1];}).slice(0,3).map(function(e){return e[0]+' ('+e[1]+')';}).join(', ');
        h += '<div class="gt-row"><span class="gt-label">Top Areas</span><span class="gt-val" style="font-size:.62rem">' + topA + '</span></div>';
      }
      var idx = instIdxMap.get(d);
      var peopleRec = idx !== undefined ? geoIndividuals.byInst[idx] : null;
      if (peopleRec && peopleRec.people && peopleRec.people.length) {
        var topNames = peopleRec.people.slice(0, 3).map(function(p) { return p.name; }).join(', ');
        h += '<div class="gt-row"><span class="gt-label">Top People</span><span class="gt-val" style="font-size:.62rem">' + escHtml(topNames) + '</span></div>';
      }
      if (d.bj && d.bj.length) h += '<div class="gt-row"><span class="gt-label">Journals</span><span class="gt-val" style="font-size:.62rem">' + d.bj.join(', ') + '</span></div>';
      tooltip.innerHTML = h;
      tooltip.style.display = 'block';
      tooltip.style.left = (event.clientX + 12) + 'px';
      tooltip.style.top = (event.clientY - 10) + 'px';
    })
    .on('mousemove', function(event) {
      tooltip.style.left = (event.clientX + 12) + 'px';
      tooltip.style.top = (event.clientY - 10) + 'px';
    })
    .on('mouseleave', function() {
      tooltip.style.display = 'none';
    })
    .on('click', function(event, d) {
      event.stopPropagation();
      var idx = (GEO.institutions || []).indexOf(d);
      if (idx >= 0) showGeoDetail(idx);
    });

  var tierHex = function(tier) {
    var colors = {
      'R1_elite': '#7a1c1c',     // deep burgundy — Ivy/elite prestige
      'R1': '#a65d3f',           // rgba(166,93,60,.85) - rust/brown
      'intl_elite': '#3d6b8a',   // rgba(61,107,138,.85) - ocean/blue
      'R2': '#5a7247',           // rgba(90,114,71,.85) - sage/green
      'regional': '#9e9688',     // rgba(158,150,136,.7) - muted/taupe
      'teaching': '#c8b496',     // rgba(200,180,150,.7) - warm sand
      'non_academic': '#8c7864', // rgba(140,120,100,.6) - dark stone
      'other': '#b4b4b4'         // rgba(180,180,180,.5) - light gray
    };
    return colors[tier] || '#b4b4b4';  // default to gray
  };

  var skillColor = function(d) {
    if (!d.lc_skills) return tierHex(d.tier);
    var skills = d.lc_skills;
    var dominant = Object.keys(skills).reduce(function(a, b) {
      return skills[a] > skills[b] ? a : b;
    });
    var colorMap = {
      'research': '#6a9a4e', 'teaching': '#c47850', 'innovation': '#8e5ba0',
      'dei': '#a878a8', 'technology': '#3a8a8a', 'leadership': '#b88c3e',
      'fundraising': '#a87850', 'partnership': '#7d8a7d', 'accreditation': '#b0a890'
    };
    return colorMap[dominant] || tierHex(d.tier);
  };

  markers.append('circle')
    .attr('class', 'marker-bg')
    .attr('cx', 0).attr('cy', 0)
    .attr('r', function(d) { return sizeScale(sizeMetric(d)); })
    .style('fill', function(d) { return geoShowSkillProfile ? skillColor(d) : tierHex(d.tier); })
    .style('fill-opacity', 0.7);

  // Re-render ties if enabled
  if (geoShowTies) renderGeoTies();
}

function switchGeoMap(mode) {
  document.getElementById('geoToggleUS').className = mode === 'us' ? 'active' : '';
  document.getElementById('geoToggleWorld').className = mode === 'world' ? 'active' : '';
  loadGeoMapData(mode);
}

function filterGeoArea(area) {
  geoActiveArea = area;
  renderGeoMarkers();
  if (geoShowTies) renderGeoTies();
}

function filterGeoLayer(layer) {
  geoActiveFilter = layer;
  ['All','Hire','Board','Individuals','Dean','Faculty','IpedsFte','IpedsComp','IpedsSalary','IpedsFinance','NcsesHerd','NcsesGss'].forEach(function(l) {
    var el = document.getElementById('geoLayer' + l);
    if (el) el.className = '';
  });
  var layerMap = {
    'all': 'All',
    'hiring': 'Hire',
    'editorial': 'Board',
    'individuals': 'Individuals',
    'dean': 'Dean',
    'faculty': 'Faculty',
    'ipeds_fte': 'IpedsFte',
    'ipeds_comp': 'IpedsComp',
    'ipeds_salary': 'IpedsSalary',
    'ipeds_finance': 'IpedsFinance',
    'ncses_herd': 'NcsesHerd',
    'ncses_gss': 'NcsesGss'
  };
  var activeEl = document.getElementById('geoLayer' + layerMap[layer]);
  if (activeEl) activeEl.className = 'active';
  renderGeoMarkers();
}

function toggleSkillProfile() {
  geoShowSkillProfile = !geoShowSkillProfile;
  var btn = document.getElementById('geoToggleSkills');
  if (btn) btn.className = geoShowSkillProfile ? 'active' : '';
  var legend = document.getElementById('geoSkillsLegend');
  if (legend) legend.style.display = geoShowSkillProfile ? 'flex' : 'none';
  renderGeoMarkers();
}

function toggleGeoTies() {
  geoShowTies = !geoShowTies;
  var btn = document.getElementById('geoToggleTies');
  if (btn) btn.className = geoShowTies ? 'active' : '';
  var pf = document.getElementById('geoPrestigeFilter');
  if (pf) pf.style.display = geoShowTies ? 'inline-block' : 'none';
  var legend = document.getElementById('geoTiesLegend');
  if (legend) legend.style.display = geoShowTies ? 'flex' : 'none';
  renderGeoTies();
}

function filterGeoPrestige(val) {
  geoActivePrestige = val;
  renderGeoTies();
}

function toggleGeoTier(tier) {
  geoActiveTier = geoActiveTier === tier ? '' : tier;
  // Update legend highlight
  document.querySelectorAll('.geo-legend-item').forEach(function(el) {
    var t = el.getAttribute('data-tier');
    if (!geoActiveTier || t === geoActiveTier) {
      el.style.background = geoActiveTier === t ? 'rgba(0,0,0,.06)' : 'transparent';
      el.style.opacity = '1';
    } else {
      el.style.background = 'transparent';
      el.style.opacity = '0.4';
    }
  });
  renderGeoMarkers();
}

var DISC_HEX = {
  'ENT':'#c0623a', 'OB':'#2e78a0', 'Strategy':'#6a9a4e',
  'OB/HR':'#b88c3e', 'Management':'#8e5ba0', 'HR':'#c47850',
  'IB':'#3a8a8a', 'Ethics/CSR':'#a878a8', 'Open Field':'#c8b9a0', 'Other':'#a09890'
};

// Global tracking for ties rendering
var geoTiesError = null;
var geoTiesWarning = null;
var geoTiesStats = {rendered: 0, skipped: 0, reasons: {}};

function renderGeoTies() {
  var tiesG = d3.select('#geoTiesGroup');
  tiesG.selectAll('*').remove();
  geoTiesError = null;
  geoTiesWarning = null;
  geoTiesStats = {rendered: 0, skipped: 0, reasons: {}};

  if (!geoShowTies) return;

  // Check data availability
  if (!GEO || !GEO.edges) {
    geoTiesError = "Network data unavailable";
    console.error("GEO.edges missing:", GEO);
    updateTiesStatusUI();
    return;
  }

  if (GEO.edges.length === 0) {
    geoTiesWarning = "No institutional ties in dataset";
    updateTiesStatusUI();
    return;
  }

  var institutions = GEO.institutions || [];
  var edges = GEO.edges;
  var tooltip = document.getElementById('geoTooltip');
  var coordFailures = [];

  edges.forEach(function(edge, idx) {
    var iA = institutions[edge[0]];
    var iB = institutions[edge[1]];

    // Check institution validity
    if (!iA || !iB) {
      geoTiesStats.skipped++;
      geoTiesStats.reasons.invalid_inst = (geoTiesStats.reasons.invalid_inst || 0) + 1;
      return;
    }

    // Project coordinates
    var cA = geoProjection([iA.lon, iA.lat]);
    var cB = geoProjection([iB.lon, iB.lat]);

    if (!cA || !cB) {
      geoTiesStats.skipped++;
      geoTiesStats.reasons.coord_fail = (geoTiesStats.reasons.coord_fail || 0) + 1;
      if (coordFailures.length < 10) {
        coordFailures.push({
          edge_idx: idx,
          inst_a: iA.n,
          inst_b: iB.n,
          coords_a: [iA.lon, iA.lat],
          coords_b: [iB.lon, iB.lat]
        });
      }
      return;
    }

    // Parse edge data with defaults for incomplete arrays
    var shared = edge[2] || 2;
    var disc = edge[3] || 'Other';
    var allDiscs = (edge[4] || '').split(',').filter(function(d) { return d.length > 0; });
    var prestigeScore = edge.length > 5 ? (edge[5] || 0) : 0;
    var ft50Count = edge.length > 6 ? (edge[6] || 0) : 0;
    var tierStr = edge.length > 7 ? (edge[7] || '0/0/0/0') : '0/0/0/0';

    // Apply filters with logging
    if (geoActiveArea && allDiscs.length > 0 && allDiscs.indexOf(geoActiveArea) === -1) {
      geoTiesStats.skipped++;
      geoTiesStats.reasons.disc_filter = (geoTiesStats.reasons.disc_filter || 0) + 1;
      return;
    }

    if (geoActivePrestige === 'ft50' && ft50Count < 5) {
      geoTiesStats.skipped++;
      geoTiesStats.reasons.prestige_filter = (geoTiesStats.reasons.prestige_filter || 0) + 1;
      return;
    }

    if (geoActivePrestige === 'elite' && prestigeScore < 70) {
      geoTiesStats.skipped++;
      geoTiesStats.reasons.prestige_filter = (geoTiesStats.reasons.prestige_filter || 0) + 1;
      return;
    }

    if (geoActivePrestige === 'broad') {
      var tiers = tierStr.split('/').map(Number);
      var bc = (tiers[2] || 0) + (tiers[3] || 0);
      var total = tiers.reduce(function(a,b){return a+b;},0);
      if (total < 1 || bc / total < 0.5) {
        geoTiesStats.skipped++;
        geoTiesStats.reasons.prestige_filter = (geoTiesStats.reasons.prestige_filter || 0) + 1;
        return;
      }
    }

    // Render tie (existing code)
    var color = DISC_HEX[geoActiveArea || disc] || '#b4afa5';
    var dashArray = '4,3';
    if (ft50Count >= 5) dashArray = 'none';
    else if (prestigeScore >= 70) dashArray = '8,4';
    var width = 0.5 + (prestigeScore / 100) * 2.0;
    var opacity = 0.25 + (prestigeScore / 100) * 0.35;

    var line = tiesG.append('line')
      .attr('x1', cA[0]).attr('y1', cA[1])
      .attr('x2', cB[0]).attr('y2', cB[1])
      .style('stroke', color)
      .style('stroke-width', width + 'px')
      .style('stroke-dasharray', dashArray)
      .style('stroke-opacity', opacity)
      .style('cursor', 'pointer');

    var hitLine = tiesG.append('line')
      .attr('x1', cA[0]).attr('y1', cA[1])
      .attr('x2', cB[0]).attr('y2', cB[1])
      .style('stroke', 'transparent')
      .style('stroke-width', '8px')
      .style('cursor', 'pointer');

    var tParts = tierStr.split('/').map(Number);
    var ttipHtml = '<div class="gt-name">' + escHtml(iA.n) + ' \u2194 ' + escHtml(iB.n) + '</div>'
      + '<div class="gt-sep"></div>'
      + '<div class="gt-row"><span class="gt-label">Shared journals</span><span class="gt-val">' + shared + '</span></div>'
      + '<div class="gt-row"><span class="gt-label">Disciplines</span><span class="gt-val" style="font-size:.62rem">' + allDiscs.join(', ') + '</span></div>'
      + '<div class="gt-sep"></div>'
      + '<div class="gt-row"><span class="gt-label">FT50</span><span class="gt-val">' + ft50Count + ' journals</span></div>'
      + '<div class="gt-row"><span class="gt-label">A*</span><span class="gt-val">' + tParts[0] + '</span></div>'
      + '<div class="gt-row"><span class="gt-label">A</span><span class="gt-val">' + tParts[1] + '</span></div>'
      + '<div class="gt-row"><span class="gt-label">B</span><span class="gt-val">' + tParts[2] + '</span></div>'
      + '<div class="gt-row"><span class="gt-label">C</span><span class="gt-val">' + tParts[3] + '</span></div>'
      + '<div class="gt-sep"></div>'
      + '<div class="gt-row"><span class="gt-label">Prestige score</span><span class="gt-val">' + prestigeScore + '/100</span></div>';

    function showEdgeTooltip(event) {
      tooltip.innerHTML = ttipHtml;
      tooltip.style.display = 'block';
      tooltip.style.left = (event.clientX + 12) + 'px';
      tooltip.style.top = (event.clientY - 10) + 'px';
      line.style('stroke-opacity', Math.min(opacity + 0.3, 0.9));
      line.style('stroke-width', (width + 1) + 'px');
    }
    function moveEdgeTooltip(event) {
      tooltip.style.left = (event.clientX + 12) + 'px';
      tooltip.style.top = (event.clientY - 10) + 'px';
    }
    function hideEdgeTooltip() {
      tooltip.style.display = 'none';
      line.style('stroke-opacity', opacity);
      line.style('stroke-width', width + 'px');
    }

    hitLine.on('mouseenter', showEdgeTooltip)
      .on('mousemove', moveEdgeTooltip)
      .on('mouseleave', hideEdgeTooltip);
    line.on('mouseenter', showEdgeTooltip)
      .on('mousemove', moveEdgeTooltip)
      .on('mouseleave', hideEdgeTooltip);

    geoTiesStats.rendered++;
  });

  // Log detailed statistics
  console.log('Ties Rendering Stats:', {
    total_edges: edges.length,
    rendered: geoTiesStats.rendered,
    skipped: geoTiesStats.skipped,
    skip_reasons: geoTiesStats.reasons,
    coord_failures_sample: coordFailures
  });

  // Update user-facing status
  if (geoTiesStats.skipped > 0 && geoTiesStats.rendered === 0) {
    geoTiesError = "All " + geoTiesStats.skipped + " ties filtered out or failed to render";
  } else if (geoTiesStats.skipped > geoTiesStats.rendered * 0.5) {
    geoTiesWarning = geoTiesStats.rendered + " ties shown, " + geoTiesStats.skipped + " filtered/hidden";
  }

  updateTiesStatusUI();
}

function updateTiesStatusUI() {
  var statusEl = document.getElementById('geoTiesStatus');
  if (!statusEl) return;

  if (geoTiesError) {
    statusEl.className = 'geo-ties-status error';
    statusEl.innerHTML = '\u26A0 ' + geoTiesError;
  } else if (geoTiesWarning) {
    statusEl.className = 'geo-ties-status warning';
    statusEl.innerHTML = '\u2139 ' + geoTiesWarning;
  } else if (geoTiesStats.rendered > 0) {
    statusEl.className = 'geo-ties-status success';
    statusEl.innerHTML = '\u2713 ' + geoTiesStats.rendered + ' ties rendered';
  } else {
    statusEl.className = 'geo-ties-status';
    statusEl.innerHTML = '';
  }
}

// State ID to code mapping (topojson ID to state abbreviation)
var STATE_ID_MAP = {
  1: "AL", 2: "AK", 4: "AZ", 5: "AR", 6: "CA", 8: "CO", 9: "CT", 10: "DE",
  11: "DC", 12: "FL", 13: "GA", 15: "HI", 16: "ID", 17: "IL", 18: "IN",
  19: "IA", 20: "KS", 21: "KY", 22: "LA", 23: "ME", 24: "MD", 25: "MA",
  26: "MI", 27: "MN", 28: "MS", 29: "MO", 30: "MT", 31: "NE", 32: "NV",
  33: "NH", 34: "NJ", 35: "NM", 36: "NY", 37: "NC", 38: "ND", 39: "OH",
  40: "OK", 41: "OR", 42: "PA", 44: "RI", 45: "SC", 46: "SD", 47: "TN",
  48: "TX", 49: "UT", 50: "VT", 51: "VA", 53: "WA", 54: "WV", 55: "WI", 56: "WY"
};

function getStateData(topoId) {
  var stateCode = STATE_ID_MAP[topoId];
  if (!stateCode || !GEO.states) return null;
  return GEO.states.find(function(s) { return s.s === stateCode; });
}

function handleStateHover(event, d) {
  var stateData = getStateData(d.id);
  if (!stateData) return;

  var tooltip = document.getElementById('geoTooltip');
  var html = '<div class="gt-name">' + escHtml(stateData.n) + '</div>';
  html += '<div class="gt-sep"></div>';
  html += '<div class="gt-row"><span class="gt-label">Institutions</span><span class="gt-val">' + stateData.inst_count + '</span></div>';
  html += '<div class="gt-row"><span class="gt-label">Hires (10yr)</span><span class="gt-val">' + stateData.jt + '</span></div>';
  html += '<div class="gt-row"><span class="gt-label">Board Seats</span><span class="gt-val">' + stateData.bt + '</span></div>';

  if (stateData.rd_spend) {
    html += '<div class="gt-sep"></div>';
    html += '<div class="gt-row"><span class="gt-label">R&D Spending</span><span class="gt-val">$' + stateData.rd_spend.toLocaleString() + 'M</span></div>';
  }

  if (stateData.stem_emp) {
    html += '<div class="gt-row"><span class="gt-label">STEM Jobs</span><span class="gt-val">' + stateData.stem_emp.toLocaleString() + '</span></div>';
  }

  if (stateData.top_inst) {
    html += '<div class="gt-sep"></div>';
    html += '<div style="font-size:.62rem;color:var(--muted)">Top: ' + escHtml(stateData.top_inst) + '</div>';
  }

  html += '<div style="font-size:.6rem;color:var(--muted);text-align:center;margin-top:6px">Click for details</div>';

  tooltip.innerHTML = html;
  tooltip.style.display = 'block';
  tooltip.style.left = (event.clientX + 12) + 'px';
  tooltip.style.top = (event.clientY - 10) + 'px';

  // Highlight state
  d3.select(event.currentTarget)
    .style('stroke', 'var(--sage)')
    .style('stroke-width', '2px');
}

function handleStateHoverMove(event) {
  var tooltip = document.getElementById('geoTooltip');
  tooltip.style.left = (event.clientX + 12) + 'px';
  tooltip.style.top = (event.clientY - 10) + 'px';
}

function handleStateHoverEnd(event, d) {
  document.getElementById('geoTooltip').style.display = 'none';
  d3.select(event.currentTarget)
    .style('stroke', 'var(--dust)')
    .style('stroke-width', '.5');
}

function handleStateClick(event, d) {
  event.stopPropagation();
  var stateData = getStateData(d.id);
  if (!stateData) return;

  document.getElementById('geoTooltip').style.display = 'none';
  showStateDetail(stateData);
}

function showStateDetail(stateData) {
  var panel = document.getElementById('geoDetailPanel');
  if (!panel) return;
  panel.className = 'geo-detail-panel active';

  var html = '<h4>' + escHtml(stateData.n) + ' <span style="font-size:.7rem;color:var(--muted);font-weight:400">' + stateData.s + '</span></h4>';

  // Stats grid
  html += '<div class="gdp-stats-grid">';
  html += '<div><div class="gdp-stat-label">Institutions</div><div class="gdp-stat-val">' + stateData.inst_count + '</div></div>';
  html += '<div><div class="gdp-stat-label">Hires (10yr)</div><div class="gdp-stat-val">' + stateData.jt + '</div></div>';
  html += '<div><div class="gdp-stat-label">Board Seats</div><div class="gdp-stat-val">' + stateData.bt + '</div></div>';
  html += '</div>';

  // External data section
  if (stateData.rd_spend || stateData.stem_emp) {
    html += '<div class="gdp-section-title">External Metrics</div>';
    html += '<div class="gdp-ext-grid">';

    if (stateData.rd_spend) {
      html += '<div><span class="gdp-ext-label">R&D Spending (FY2023)</span><span class="gdp-ext-val">$' + stateData.rd_spend.toLocaleString() + 'M</span></div>';
      if (stateData.rd_inst) {
        html += '<div><span class="gdp-ext-label">R&D Institutions</span><span class="gdp-ext-val">' + stateData.rd_inst + '</span></div>';
      }
    }

    if (stateData.stem_emp) {
      html += '<div><span class="gdp-ext-label">STEM Employment (2024)</span><span class="gdp-ext-val">' + stateData.stem_emp.toLocaleString() + '</span></div>';
      if (stateData.stem_wage) {
        html += '<div><span class="gdp-ext-label">Mean STEM Wage</span><span class="gdp-ext-val">$' + Math.round(stateData.stem_wage/1000) + 'K</span></div>';
      }
    }

    html += '</div>';
    html += '<div style="font-size:.58rem;color:var(--muted);margin-top:8px">Sources: NSF HERD, BLS OEWS</div>';
  }

  // Institutions list
  if (stateData.inst_count > 0) {
    var stateInsts = (GEO.institutions || []).filter(function(i) { return i.st === stateData.s; });
    stateInsts.sort(function(a,b) { return b.inf - a.inf; });

    html += '<div class="gdp-section-title">Institutions (' + stateInsts.length + ')</div>';
    stateInsts.slice(0, 12).forEach(function(inst) {
      var instIndex = (GEO.institutions || []).indexOf(inst);
      html += '<div class="gdp-inst-row" onclick="showGeoDetail(' + instIndex + ')" style="cursor:pointer">';
      html += '<span class="gdp-inst-name">' + escHtml(inst.n) + '</span>';
      html += '<span class="gdp-inst-stats">' + inst.jt + '/' + inst.bt + '</span>';
      html += '</div>';
    });

    if (stateInsts.length > 12) {
      html += '<div style="font-size:.65rem;color:var(--muted);margin-top:6px;text-align:center">... and ' + (stateInsts.length - 12) + ' more</div>';
    }
  }

  document.getElementById('geoDetailContent').innerHTML = html;
}

function closeGeoDetail() {
  var panel = document.getElementById('geoDetailPanel');
  if (panel) panel.className = 'geo-detail-panel';
}

function showGeoDetail(idx) {
  var inst = (GEO.institutions || [])[idx];
  if (!inst) return;
  var geoIndividuals = buildGeoIndividualsData();
  var peopleRec = geoIndividuals.byInst[idx] || null;
  var panel = document.getElementById('geoDetailPanel');
  if (panel) panel.className = 'geo-detail-panel active';

  var h = '<h4>' + escHtml(inst.n);
  if (inst.aau && inst.tier === 'R1') h += ' <span class="aau-badge" style="font-size:.65rem;margin-left:6px">AAU</span>';
  h += '</h4>';
  h += '<div class="gdp-loc">' + escHtml((inst.ci || '') + (inst.st ? ', ' + inst.st : '') + (inst.cc ? ' \u00B7 ' + inst.cc : ''));
  if (inst.tier) h += ' \u00B7 ' + inst.tier;
  if (inst.aau && inst.tier === 'R1') h += ' <span style="color:#b88c3e;font-weight:600">(AAU)</span>';
  h += '</div>';

  h += '<div class="gdp-stats">';
  h += '<div class="gdp-stat"><div class="gdp-label">Hires (10yr)</div><div class="gdp-val">' + inst.jt + '</div></div>';
  h += '<div class="gdp-stat"><div class="gdp-label">Board Seats</div><div class="gdp-val">' + inst.bt + '</div></div>';
  if (peopleRec && peopleRec.uniqueCount > 0) h += '<div class="gdp-stat"><div class="gdp-label">Mapped Individuals</div><div class="gdp-val">' + peopleRec.uniqueCount + '</div></div>';
  h += '<div class="gdp-stat"><div class="gdp-label">Influence</div><div class="gdp-val">' + inst.inf + '</div></div>';
  if (inst.sal) h += '<div class="gdp-stat"><div class="gdp-label">Salary</div><div class="gdp-val">$' + Math.round(inst.sal.mean/1000) + 'K med $' + Math.round(inst.sal.med/1000) + 'K (n=' + inst.sal.n + ')</div></div>';
  if (inst.tl) h += '<div class="gdp-stat"><div class="gdp-label">Teaching Load</div><div class="gdp-val">' + inst.tl + ' courses</div></div>';
  if (inst.lc_dean && inst.lc_dean > 0) h += '<div class="gdp-stat"><div class="gdp-label">Dean/Admin (Lightcast)</div><div class="gdp-val">' + inst.lc_dean + '</div></div>';
  if (inst.lc_total && inst.lc_total > 0) h += '<div class="gdp-stat"><div class="gdp-label">Total Postings (Lightcast)</div><div class="gdp-val">' + inst.lc_total + '</div></div>';
  if (inst.ip_fte && inst.ip_fte > 0) h += '<div class="gdp-stat"><div class="gdp-label">IPEDS Staff FTE</div><div class="gdp-val">' + Math.round(inst.ip_fte).toLocaleString() + '</div></div>';
  if (inst.ip_ttf && inst.ip_ttf > 0) h += '<div class="gdp-stat"><div class="gdp-label">IPEDS TT FTE</div><div class="gdp-val">' + Math.round(inst.ip_ttf).toLocaleString() + '</div></div>';
  if (inst.ip_tts && inst.ip_tts > 0) h += '<div class="gdp-stat"><div class="gdp-label">IPEDS TT Share</div><div class="gdp-val">' + (Math.round(inst.ip_tts * 1000) / 10) + '%</div></div>';
  if (inst.ip_c52 && inst.ip_c52 > 0) h += '<div class="gdp-stat"><div class="gdp-label">IPEDS CIP52 Completions</div><div class="gdp-val">' + Math.round(inst.ip_c52).toLocaleString() + '</div></div>';
  if (inst.ip_sal && inst.ip_sal > 0) h += '<div class="gdp-stat"><div class="gdp-label">IPEDS Avg Salary</div><div class="gdp-val">$' + Math.round(inst.ip_sal/1000) + 'K</div></div>';
  if (inst.ip_rev && inst.ip_rev > 0) h += '<div class="gdp-stat"><div class="gdp-label">IPEDS Revenue</div><div class="gdp-val">$' + Math.round(inst.ip_rev/1000000).toLocaleString() + 'M</div></div>';
  if (inst.ip_exp && inst.ip_exp > 0) h += '<div class="gdp-stat"><div class="gdp-label">IPEDS Expense</div><div class="gdp-val">$' + Math.round(inst.ip_exp/1000000).toLocaleString() + 'M</div></div>';
  if (inst.nh_rd && inst.nh_rd > 0) h += '<div class="gdp-stat"><div class="gdp-label">NCSES HERD R&D</div><div class="gdp-val">$' + Math.round(inst.nh_rd/1000).toLocaleString() + 'M</div></div>';
  if (inst.ng_gs && inst.ng_gs > 0) h += '<div class="gdp-stat"><div class="gdp-label">NCSES GSS Grad Students</div><div class="gdp-val">' + Math.round(inst.ng_gs).toLocaleString() + '</div></div>';
  if (inst.ng_pd && inst.ng_pd > 0) h += '<div class="gdp-stat"><div class="gdp-label">NCSES GSS Postdocs</div><div class="gdp-val">' + Math.round(inst.ng_pd).toLocaleString() + '</div></div>';
  if (inst.ng_nf && inst.ng_nf > 0) h += '<div class="gdp-stat"><div class="gdp-label">NCSES GSS Nonfaculty</div><div class="gdp-val">' + Math.round(inst.ng_nf).toLocaleString() + '</div></div>';
  h += '</div>';

  // Lightcast skill profile grid
  if (inst.lc_skills && Object.keys(inst.lc_skills).length > 0) {
    h += '<div style="margin:12px 0"><div style="font-size:.6rem;color:var(--muted);margin-bottom:6px;font-weight:600">Institutional Profile (Lightcast Skill Indices)</div>';
    h += '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">';
    var skillOrder = ['research', 'teaching', 'innovation', 'technology', 'dei', 'leadership', 'fundraising', 'partnership', 'accreditation'];
    skillOrder.forEach(function(skill) {
      if (!inst.lc_skills[skill]) return;
      var score = inst.lc_skills[skill];
      h += '<div style="padding:4px">';
      h += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:2px">';
      h += '<div style="font-size:.64rem;text-transform:capitalize;color:var(--muted)">' + skill + '</div>';
      h += '<div style="font-family:var(--font-mono);font-size:.68rem;font-weight:600;color:var(--charcoal)">' + Math.round(score * 100) + '%</div>';
      h += '</div>';
      h += '<div style="height:4px;background:var(--dust);border-radius:2px;overflow:hidden">';
      h += '<div style="height:100%;background:var(--sage);width:' + (score * 100) + '%;transition:width .3s"></div>';
      h += '</div></div>';
    });
    h += '</div></div>';
  }

  // Lightcast emerging signals badges
  if (inst.lc_signals && (inst.lc_signals.ai || inst.lc_signals.dei || inst.lc_signals.analytics || inst.lc_signals.sustainability)) {
    h += '<div style="margin:10px 0"><div style="font-size:.6rem;color:var(--muted);margin-bottom:4px;font-weight:600">Emerging Field Signals</div>';
    h += '<div style="display:flex;gap:6px;flex-wrap:wrap">';
    if (inst.lc_signals.ai) h += '<span style="padding:3px 8px;background:rgba(142,91,160,.12);color:#8e5ba0;font-size:.62rem;border-radius:3px;font-weight:600">🤖 AI/ML</span>';
    if (inst.lc_signals.analytics) h += '<span style="padding:3px 8px;background:rgba(58,138,138,.12);color:#3a8a8a;font-size:.62rem;border-radius:3px;font-weight:600">📊 Analytics</span>';
    if (inst.lc_signals.dei) h += '<span style="padding:3px 8px;background:rgba(168,120,168,.12);color:#a878a8;font-size:.62rem;border-radius:3px;font-weight:600">✨ DEI</span>';
    if (inst.lc_signals.sustainability) h += '<span style="padding:3px 8px;background:rgba(106,154,78,.12);color:#6a9a4e;font-size:.62rem;border-radius:3px;font-weight:600">🌱 Sustainability</span>';
    h += '</div></div>';
  }

  // Hiring sparkline
  if (inst.jy && Object.keys(inst.jy).length >= 2) {
    var yrs = Object.keys(inst.jy).sort();
    var vals = yrs.map(function(y){ return inst.jy[y]; });
    var maxV = Math.max.apply(null, vals) || 1;
    var sw = 200, sh = 36;
    var step = sw / Math.max(vals.length - 1, 1);
    h += '<div class="gdp-sparkline"><div style="font-size:.6rem;color:var(--muted);margin-bottom:2px">Hiring by Year</div>';
    h += '<svg width="' + sw + '" height="' + (sh+14) + '">';
    var coords = vals.map(function(v,i){ return (i*step).toFixed(1) + ',' + (sh - (v/maxV*sh)).toFixed(1); });
    h += '<polyline points="' + coords.join(' ') + '" fill="none" stroke="var(--rust)" stroke-width="1.5"/>';
    vals.forEach(function(v,i) {
      if (v > 0) h += '<circle cx="' + (i*step).toFixed(1) + '" cy="' + (sh-(v/maxV*sh)).toFixed(1) + '" r="2.5" fill="var(--rust)"/>';
    });
    yrs.forEach(function(y,i) {
      if (i % 2 === 0 || yrs.length <= 6) h += '<text x="' + (i*step).toFixed(1) + '" y="' + (sh+12) + '" font-size="7" fill="var(--muted)" text-anchor="middle" font-family="var(--font-mono)">' + y + '</text>';
    });
    h += '</svg></div>';
  }

  // Area breakdown
  if (inst.areas) {
    var aEntries = Object.entries(inst.areas).sort(function(a,b){return b[1]-a[1];});
    var aTotal = aEntries.reduce(function(s,e){return s+e[1];},0);
    h += '<div class="gdp-areas"><div style="font-size:.6rem;color:var(--muted);margin-bottom:4px">Focus Areas</div>';
    h += '<div class="cobe-tier-bar" style="height:18px">';
    var aColors = {ENT:'var(--tier-astar)',OB:'var(--tier-a)',Strategy:'var(--tier-b)','OB/HR':'var(--q2)',Management:'var(--sage)',HR:'var(--new)',IB:'var(--stone)','Ethics/CSR':'rgba(168,120,168,.8)','Open Field':'rgba(200,185,160,.7)',Other:'var(--dust)'};
    aEntries.forEach(function(e) {
      var pct = e[1]/aTotal*100;
      h += '<div style="width:'+pct+'%;background:'+(aColors[e[0]]||'var(--dust)')+'">'+( pct > 12 ? e[0] : '')+'</div>';
    });
    h += '</div></div>';
  }

  // Editorial individuals mapped to this institution
  if (peopleRec && peopleRec.people && peopleRec.people.length) {
    h += '<div style="font-size:.6rem;color:var(--muted);margin-top:8px;margin-bottom:4px">Mapped Editorial Individuals</div>';
    h += '<div class="gdp-board-list">';
    peopleRec.people.slice(0, 40).forEach(function(p) {
      h += '<div class="gdp-board-item"><span>' + escHtml(p.name) + '</span><span style="color:var(--muted)">' + escHtml(p.roleStr) + ' \u00B7 ' + p.journalCount + ' journals</span></div>';
    });
    if (peopleRec.people.length > 40) {
      h += '<div style="font-size:.62rem;color:var(--muted);padding-top:4px">... and ' + (peopleRec.people.length - 40) + ' more</div>';
    }
    h += '</div>';
  } else if (inst.bt > 0 && BOARDS) {
    // Fallback heuristic when normalized person mapping is unavailable for this institution
    h += '<div style="font-size:.6rem;color:var(--muted);margin-top:8px;margin-bottom:4px">Editorial Board Members</div>';
    h += '<div class="gdp-board-list">';
    var instLower = inst.n.toLowerCase();
    BOARDS.forEach(function(jrnl) {
      (jrnl.b || []).forEach(function(m) {
        var mi = (m.i || '').toLowerCase();
        if (mi && (mi.indexOf(instLower) >= 0 || instLower.indexOf(mi) >= 0 || (mi.length > 10 && instLower.indexOf(mi.split(',')[0]) >= 0))) {
          var roleLabel = {editor_in_chief:'EIC',senior_editor:'SE',associate_editor:'AE',board_member:'ERB',advisory:'Adv'};
          h += '<div class="gdp-board-item"><span>' + escHtml(m.n) + '</span><span style="color:var(--muted)">' + (roleLabel[m.r]||m.r) + ' \u00B7 ' + escHtml(jrnl.t.length > 20 ? jrnl.t.substring(0,18)+'\u2026' : jrnl.t) + '</span></div>';
        }
      });
    });
    h += '</div>';
  }

  document.getElementById('geoDetailContent').innerHTML = h;
}

// ═══ COBE DEPARTMENT PUBLISHING (View 12) ═══
let cobeShowFormer = false;
function updateCOBE() {
  if (!FAC) { document.getElementById("cobeContent").innerHTML = '<div class="jm-insight">Faculty data not available. Run parse_faculty_workload.py first.</div>'; return; }

  const faculty = FAC.faculty;
  const dept = FAC.dept;

  const activeFaculty = faculty.filter(function(f) { return !f.st; });
  const formerFaculty = faculty.filter(function(f) { return !!f.st; });

  // Stats row
  const recentPts = faculty.reduce(function(s,f){return s+(f.rp||0);}, 0);
  const avgPts = activeFaculty.length > 0 ? (activeFaculty.reduce(function(s,f){return s+f.tp;},0) / activeFaculty.length) : 0;
  const activePub = activeFaculty.filter(function(f){return f.np>0;}).length;
  document.getElementById("cobeStats").innerHTML =
    '<div class="stat-card accent"><div class="label">Total Points</div><div class="value">' + Math.round(dept.total_pts) + '</div><div class="sub">' + dept.total_pubs + ' publications, ' + (dept.years[0]||'') + '\u2013' + (dept.years[dept.years.length-1]||'') + '</div></div>' +
    '<div class="stat-card"><div class="label">Active Faculty</div><div class="value">' + activePub + '/' + activeFaculty.length + '</div><div class="sub">active publishers' + (formerFaculty.length ? ' + ' + formerFaculty.length + ' former' : '') + '</div></div>' +
    '<div class="stat-card"><div class="label">5-Year Points</div><div class="value">' + Math.round(recentPts) + '</div><div class="sub">2021\u20132025 window</div></div>' +
    '<div class="stat-card sage-accent"><div class="label">Avg Pts/Faculty</div><div class="value">' + Math.round(avgPts) + '</div><div class="sub">active faculty career avg</div></div>';

  let html = '';

  // ── Department Trend Chart ──
  html += '<div class="cobe-trend-chart"><h3 style="font-family:var(--font-display);font-size:1.1rem;margin-bottom:4px">Department Publishing Trend</h3>';
  html += '<div style="font-size:.72rem;color:var(--muted);margin-bottom:16px">Annual points and publication count</div>';
  const years = dept.years.filter(function(y){return y >= 2014 && y <= 2025;});
  const maxYearPts = Math.max.apply(null, years.map(function(y){return dept.pts_by_year[y]||0;}).concat([1]));
  years.forEach(function(yr) {
    const pts = dept.pts_by_year[yr] || 0;
    const pubs = dept.pubs_by_year[yr] || 0;
    const w = pts / maxYearPts * 100;
    html += '<div class="geo-bar-row">';
    html += '<span class="geo-country">' + yr + '</span>';
    html += '<div class="geo-bar-wrap">';
    html += '<div class="geo-bar-jobs" style="width:' + Math.max(w, 0.5) + '%;background:var(--rust)">' + (w > 12 ? Math.round(pts) + ' pts' : '') + '</div>';
    html += '</div>';
    html += '<span class="geo-total" style="min-width:60px">' + pubs + ' pubs</span>';
    html += '</div>';
  });
  html += '</div>';

  // ── Active Faculty Cards ──
  const ratingColors = {'A*':'var(--tier-astar)','A':'var(--tier-a)','B':'var(--tier-b)','C':'var(--tier-c)','Removed':'var(--muted)','Unrated':'var(--dust)'};
  const sortedActive = activeFaculty.slice().sort(function(a,b){return b.tp-a.tp;});

  html += '<div class="section-head">Active Faculty <span style="font-weight:400;text-transform:none;letter-spacing:0;font-size:.75rem;color:var(--muted)">click to expand</span></div>';
  html += buildFacultyCards(sortedActive, ratingColors, false);

  // ── Former Faculty (collapsed by default) ──
  if (formerFaculty.length > 0) {
    html += '<div class="cobe-former-toggle" onclick="cobeShowFormer=!cobeShowFormer;document.getElementById(\'cobeFormerSection\').style.display=cobeShowFormer?\'block\':\'none\';this.querySelector(\'span\').textContent=cobeShowFormer?\'\u25BC\':\'\u25B6\'">';
    html += '<span>\u25B6</span> Former Faculty (' + formerFaculty.length + ')';
    html += '</div>';
    html += '<div id="cobeFormerSection" style="display:none">';
    const sortedFormer = formerFaculty.slice().sort(function(a,b){return b.tp-a.tp;});
    html += buildFacultyCards(sortedFormer, ratingColors, true);
    html += '</div>';
  }

  // ── RIGHT COLUMN ──
  let rhtml = '';

  // Points leaderboard (active only)
  rhtml += '<div class="cobe-sidebar-card"><h4>Points Leaderboard</h4>';
  sortedActive.filter(function(f){return f.np>0;}).forEach(function(f,i) {
    rhtml += '<div class="cobe-rank-row">';
    rhtml += '<span style="font-family:var(--font-mono);font-size:.65rem;color:var(--muted);min-width:18px">' + (i+1) + '</span>';
    rhtml += '<span class="cobe-rname">' + escHtml(f.n.split(',')[0]) + '</span>';
    rhtml += '<span class="cobe-rval">' + Math.round(f.tp) + '</span>';
    rhtml += '</div>';
  });
  rhtml += '</div>';

  // Efficiency: points per publication
  rhtml += '<div class="cobe-sidebar-card"><h4>Efficiency (Pts/Pub)</h4>';
  var effSorted = activeFaculty.filter(function(f){return f.np>=3;}).slice().sort(function(a,b){return (b.ppp||0)-(a.ppp||0);});
  effSorted.forEach(function(f,i) {
    rhtml += '<div class="cobe-rank-row">';
    rhtml += '<span style="font-family:var(--font-mono);font-size:.65rem;color:var(--muted);min-width:18px">' + (i+1) + '</span>';
    rhtml += '<span class="cobe-rname">' + escHtml(f.n.split(',')[0]) + '</span>';
    rhtml += '<span class="cobe-rval">' + (f.ppp || 0) + '</span>';
    rhtml += '</div>';
  });
  rhtml += '</div>';

  // 5-year leaderboard
  rhtml += '<div class="cobe-sidebar-card"><h4>5-Year Window (2021\u20132025)</h4>';
  var recent5 = faculty.filter(function(f){return f.rp>0;}).slice().sort(function(a,b){return b.rp-a.rp;});
  recent5.forEach(function(f,i) {
    var badge = f.st ? '<span class="cobe-status-badge">' + f.st + '</span>' : '';
    rhtml += '<div class="cobe-rank-row">';
    rhtml += '<span style="font-family:var(--font-mono);font-size:.65rem;color:var(--muted);min-width:18px">' + (i+1) + '</span>';
    rhtml += '<span class="cobe-rname">' + escHtml(f.n.split(',')[0]) + badge + '</span>';
    rhtml += '<span class="cobe-rval" style="color:var(--rust)">' + Math.round(f.rp) + ' <span style="color:var(--muted);font-size:.6rem">(' + f.nr + ')</span></span>';
    rhtml += '</div>';
  });
  rhtml += '</div>';

  // Best single year
  rhtml += '<div class="cobe-sidebar-card"><h4>Best Single Year</h4>';
  faculty.filter(function(f){return f.by;}).slice().sort(function(a,b){return b.by.pts-a.by.pts;}).slice(0,10).forEach(function(f,i) {
    rhtml += '<div class="cobe-rank-row">';
    rhtml += '<span style="font-family:var(--font-mono);font-size:.65rem;color:var(--muted);min-width:18px">' + (i+1) + '</span>';
    rhtml += '<span class="cobe-rname">' + escHtml(f.n.split(',')[0]) + ' <span style="color:var(--muted);font-size:.6rem">' + f.by.y + '</span></span>';
    rhtml += '<span class="cobe-rval">' + Math.round(f.by.pts) + '</span>';
    rhtml += '</div>';
  });
  rhtml += '</div>';

  // Top journals
  rhtml += '<div class="cobe-sidebar-card"><h4>Most-Used Journals</h4>';
  var journalCounts = {};
  faculty.forEach(function(f) { (f.pubs || []).forEach(function(p) {
    var j = p.j;
    if (!journalCounts[j]) journalCounts[j] = {count: 0, pts: 0, rating: p.r || null};
    journalCounts[j].count++;
    journalCounts[j].pts += p.p;
    if (p.r && !journalCounts[j].rating) journalCounts[j].rating = p.r;
  }); });
  var topJournals = Object.entries(journalCounts).sort(function(a,b){return b[1].count-a[1].count;}).slice(0, 15);
  topJournals.forEach(function(entry) {
    var jname = entry[0], data = entry[1];
    var rBadge = data.rating ? ' <span style="font-size:.58rem;font-family:var(--font-mono);color:' + ({'A*':'var(--tier-astar)','A':'var(--tier-a)','B':'var(--tier-b)','C':'var(--tier-c)'}[data.rating] || 'var(--muted)') + '">' + data.rating + '</span>' : '';
    rhtml += '<div class="cobe-rank-row">';
    rhtml += '<span class="cobe-rname" title="' + escHtml(jname) + '">' + escHtml(jname.length > 28 ? jname.substring(0,26) + '\u2026' : jname) + rBadge + '</span>';
    rhtml += '<span class="cobe-rval">' + data.count + '</span>';
    rhtml += '</div>';
  });
  rhtml += '</div>';

  // Quality Distribution
  rhtml += '<div class="cobe-sidebar-card"><h4>Quality Distribution</h4>';
  var deptRatings = {};
  faculty.forEach(function(f) { Object.entries(f.rd || {}).forEach(function(e) { deptRatings[e[0]] = (deptRatings[e[0]] || 0) + e[1]; }); });
  var totalDeptPubs = Object.values(deptRatings).reduce(function(s,n){return s+n;}, 0);
  var ratingOrder = ['A*','A','B','C','Removed','Unrated'];
  if (totalDeptPubs > 0) {
    // A*/A share
    var topQuality = (deptRatings['A*']||0) + (deptRatings['A']||0);
    rhtml += '<div style="font-size:.72rem;color:var(--charcoal);margin-bottom:8px">A*/A share: <strong>' + Math.round(topQuality/totalDeptPubs*100) + '%</strong> (' + topQuality + '/' + totalDeptPubs + ')</div>';
    rhtml += '<div class="cobe-tier-bar" style="height:22px;margin-bottom:12px">';
    ratingOrder.forEach(function(r) {
      var n = deptRatings[r] || 0;
      if (n > 0) {
        var pct = n / totalDeptPubs * 100;
        rhtml += '<div style="width:' + pct + '%;background:' + (ratingColors[r] || 'var(--dust)') + '">' + (pct > 8 ? r + ' ' + n : '') + '</div>';
      }
    });
    rhtml += '</div>';
  }
  ratingOrder.forEach(function(r) {
    var n = deptRatings[r] || 0;
    if (n > 0) {
      rhtml += '<div class="cobe-rank-row"><span class="cobe-rname">' + r + '</span><span class="cobe-rval">' + n + ' (' + Math.round(n/totalDeptPubs*100) + '%)</span></div>';
    }
  });
  rhtml += '</div>';

  rhtml += '<div class="jm-insight">Active faculty: ' + activePub + ' publishers. 5-year window shows ' + Math.round(recentPts) + ' points from ' + faculty.reduce(function(s,f){return s+(f.nr||0);},0) + ' publications.' + (formerFaculty.length ? ' ' + formerFaculty.length + ' former faculty are shown separately.' : '') + '</div>';

  document.getElementById("cobeContent").innerHTML = '<div class="cobe-grid"><div>' + html + '</div><div>' + rhtml + '</div></div>';
  initSortableTables();
}

function buildFacultyCards(facList, ratingColors, isFormer) {
  var html = '';
  facList.forEach(function(fac) {
    if (fac.np === 0) return;
    var rd = fac.rd || {};
    var totalPubs = fac.np;
    var pyEntries = Object.entries(fac.py || {}).sort(function(a,b){return parseInt(a[0])-parseInt(b[0]);});
    var cardClass = 'cobe-fac-card' + (isFormer ? ' former' : '');

    html += '<div class="' + cardClass + '" onclick="this.classList.toggle(\'expanded\')">';
    html += '<div style="display:flex;justify-content:space-between;align-items:flex-start">';
    html += '<div><div class="cobe-fac-name">' + escHtml(fac.n);
    if (fac.st) html += '<span class="cobe-status-badge">' + fac.st + '</span>';
    html += '</div>';
    html += '<div class="cobe-fac-meta">';
    html += '<span class="cobe-pts">' + Math.round(fac.tp) + ' pts</span>';
    html += '<span>' + fac.np + ' pubs</span>';
    if (fac.yr) html += '<span>' + fac.yr[0] + '\u2013' + fac.yr[1] + '</span>';
    html += '<span>5yr: ' + Math.round(fac.rp || 0) + ' pts (' + (fac.nr || 0) + ')</span>';
    if (fac.ppp) html += '<span>' + fac.ppp + ' pts/pub</span>';
    if (fac.ay) html += '<span>' + fac.ay + ' active yrs</span>';
    html += '</div></div>';

    // Mini sparkline
    if (pyEntries.length >= 2) {
      var vals = pyEntries.map(function(e){return e[1];});
      var maxV = Math.max.apply(null, vals.concat([1]));
      var w = 80, h = 24;
      var step = w / Math.max(vals.length - 1, 1);
      var coords = vals.map(function(v,i){return (i*step).toFixed(1)+','+(h-(v/maxV*h)).toFixed(1);});
      html += '<svg width="'+w+'" height="'+(h+2)+'" style="margin-top:4px"><polyline points="'+coords.join(' ')+'" fill="none" stroke="var(--rust)" stroke-width="1.5"/>';
      vals.forEach(function(v,i) {
        if (v > 0) html += '<circle cx="'+(i*step).toFixed(1)+'" cy="'+(h-(v/maxV*h)).toFixed(1)+'" r="2" fill="var(--rust)"/>';
      });
      html += '</svg>';
    }
    html += '</div>';

    // Rating distribution bar
    if (totalPubs > 0) {
      html += '<div class="cobe-tier-bar" style="margin-top:8px">';
      Object.entries(rd).sort(function(a,b) {
        var order = ['A*','A','B','C','Removed','Unrated'];
        return order.indexOf(a[0]) - order.indexOf(b[0]);
      }).forEach(function(entry) {
        var rating = entry[0], count = entry[1];
        var pct = count / totalPubs * 100;
        html += '<div style="width:'+pct+'%;background:'+(ratingColors[rating]||'var(--dust)')+'">'+(pct>10?rating:'')+'</div>';
      });
      html += '</div>';
    }

    // Expandable detail
    html += '<div class="cobe-fac-detail">';

    // 5-year rolling window visualization
    var windowYrs = [2021,2022,2023,2024,2025];
    var ys = fac.ys || {};
    var windowPts = windowYrs.map(function(y){return (ys[y]||{}).pts||0;});
    var windowPubs = windowYrs.map(function(y){return (ys[y]||{}).np||0;});
    var windowTotal = windowPts.reduce(function(a,b){return a+b;},0);
    var windowPubTotal = windowPubs.reduce(function(a,b){return a+b;},0);
    var maxWP = Math.max.apply(null, windowPts.concat([1]));

    html += '<div style="font-size:.68rem;font-weight:600;color:var(--charcoal);margin-bottom:4px">5-Year Window: ' + Math.round(windowTotal) + ' pts (' + windowPubTotal + ' pubs)</div>';
    html += '<div class="cobe-window-viz">';
    windowYrs.forEach(function(y,i) {
      var pts = windowPts[i];
      var h2 = pts > 0 ? Math.max(pts/maxWP*36, 3) : 2;
      html += '<div class="cobe-window-bar"><div class="cwb-fill" style="height:'+h2+'px;background:'+(pts>0?'var(--rust)':'var(--dust)')+'"></div><div class="cwb-label">'+y+'</div></div>';
    });
    html += '</div>';

    // Per-year summary table
    if (fac.ys && Object.keys(fac.ys).length > 0) {
      html += '<table class="cobe-yr-table sortable"><thead><tr><th>Year</th><th style="text-align:right">Pubs</th><th style="text-align:right">Points</th><th>Best</th></tr></thead><tbody>';
      Object.keys(fac.ys).sort(function(a,b){return parseInt(b)-parseInt(a);}).forEach(function(yr) {
        var yd = fac.ys[yr];
        var brTag = yd.br ? '<span class="cobe-pub-rating" style="background:'+(ratingColors[yd.br]||'var(--dust)')+';color:var(--warm-white)">'+yd.br+'</span>' : '\u2014';
        html += '<tr><td>'+yr+'</td><td class="num">'+yd.np+'</td><td class="num">'+Math.round(yd.pts)+'</td><td>'+brTag+'</td></tr>';
      });
      html += '</tbody></table>';
    }

    // Publication list
    html += '<div style="margin-top:10px;font-size:.64rem;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.04em">Publication Detail</div>';
    var pubsByYear = {};
    (fac.pubs || []).forEach(function(p) {
      if (!pubsByYear[p.y]) pubsByYear[p.y] = [];
      pubsByYear[p.y].push(p);
    });
    Object.keys(pubsByYear).sort(function(a,b){return parseInt(b)-parseInt(a);}).forEach(function(yr) {
      pubsByYear[yr].forEach(function(p) {
        var rTag = p.r ? '<span class="cobe-pub-rating" style="background:'+(ratingColors[p.r]||'var(--dust)')+';color:var(--warm-white)">'+p.r+'</span>' : '';
        var dpTag = (p.dp !== undefined && p.dp !== null) ? '<span style="font-size:.58rem;color:var(--muted);font-family:var(--font-mono);margin-left:4px">[optimal '+p.dp+'pts]</span>' : '';
        html += '<div class="cobe-pub-row">';
        html += '<span class="cobe-pub-year">'+yr+'</span>';
        html += '<span class="cobe-pub-pts" style="color:'+(p.p>=10?'var(--rust)':p.p>=5?'var(--tier-a)':'var(--muted)')+'">'+Math.round(p.p)+'</span>';
        html += '<span class="cobe-pub-journal">'+escHtml(p.j)+' '+rTag+dpTag+'</span>';
        html += '</div>';
      });
    });
    html += '</div></div>';
  });
  return html;
}

// ═══ SYSTEM DYNAMICS REMOVED ═══

// ═══ STRATEGIC NAVIGATOR (View 14) ═══
var NAV_WEIGHTS = {pts: 25, acc: 20, topic: 20, turn: 15, mo: 15, vol: 5};
var NAV_PRESETS = {
  "Default":        {pts:25, acc:20, topic:20, turn:15, mo:15, vol:5,  desc:"Balanced scoring across all factors"},
  "Tenure Speed":   {pts:15, acc:15, topic:10, turn:35, mo:15, vol:10, desc:"Fast decisions + high volume output"},
  "Elite Signal":   {pts:35, acc:10, topic:15, turn:5,  mo:25, vol:10, desc:"Max prestige + momentum journals"},
  "Job Market Hedge":{pts:20, acc:25, topic:25, turn:10, mo:15, vol:5, desc:"Board access + topic alignment"}
};
function applyPreset(name) {
  var p = NAV_PRESETS[name];
  if (!p) return;
  NAV_WEIGHTS = {pts:p.pts, acc:p.acc, topic:p.topic, turn:p.turn, mo:p.mo, vol:p.vol};
  document.querySelectorAll('.nav-preset-btn').forEach(function(b){b.classList.toggle('active', b.dataset.preset === name);});
  updateWeightDisplay();
  runNavigator();
}
function updateWeightDisplay() {
  var el = document.getElementById('navWeightDisplay');
  if (!el) return;
  var labels = {pts:'Points', acc:'Access', topic:'Topic', turn:'Speed', mo:'Momentum', vol:'Volume'};
  var html = Object.keys(NAV_WEIGHTS).map(function(k) {
    return '<span style="font-size:.7rem;color:var(--muted)">' + labels[k] + ':' + NAV_WEIGHTS[k] + '%</span>';
  }).join(' ');
  el.innerHTML = html;
}
function updateNavigator() {
  var content = document.getElementById("navContent");

  // Build input panel if not already present
  if (!document.getElementById("navInputPanel")) {
    var panel = '';
    // Preset buttons
    panel += '<div class="nav-presets" style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px">';
    Object.keys(NAV_PRESETS).forEach(function(name) {
      var isDefault = name === "Default" ? " active" : "";
      panel += '<button class="nav-preset-btn' + isDefault + '" data-preset="' + name + '" onclick="applyPreset(\'' + name + '\')" title="' + NAV_PRESETS[name].desc + '" style="padding:4px 12px;border-radius:16px;border:1px solid var(--muted);background:' + (isDefault ? 'var(--charcoal);color:var(--cream)' : 'var(--cream);color:var(--charcoal)') + ';cursor:pointer;font-size:.75rem;font-family:var(--font-body)">' + name + '</button>';
    });
    panel += '</div>';
    panel += '<div id="navWeightDisplay" style="margin-bottom:10px"></div>';
    panel += '<div class="nav-input-panel" id="navInputPanel">';
    panel += '<div class="nav-input-row">';
    panel += '<div class="nav-input-group"><label>Keywords</label><input type="text" id="navKeywords" value="entrepreneurship, organizational behavior, strategy" class="nav-text-input"></div>';
    panel += '<div class="nav-input-group"><label>Risk Tolerance</label><div class="nav-toggle-group">';
    panel += '<button class="nav-toggle" data-risk="reach">Reach</button>';
    panel += '<button class="nav-toggle active" data-risk="realistic">Realistic</button>';
    panel += '<button class="nav-toggle" data-risk="safety">Safety</button>';
    panel += '</div></div>';
    panel += '<div class="nav-input-group"><label>Min Points <span id="navPtsVal" class="nav-pts-val">8</span></label><input type="range" id="navPtsSlider" min="1" max="13" value="8" step="1"></div>';
    panel += '<div class="nav-input-group"><label>Field</label><select id="navFieldSelect"><option value="all">All Fields</option></select></div>';
    panel += '<div class="nav-input-group"><label>AI Policy</label><select id="navAIFilter"><option value="any">Any</option><option value="ai_friendly">AI Friendly</option><option value="disclosure_required">Disclosure Req</option><option value="prohibited">AI Prohibited</option><option value="silent">Silent/Unknown</option></select></div>';
    panel += '<div class="nav-input-group"><label>COI Check</label><input type="text" id="navCOIName" placeholder="Your name" class="nav-text-input" style="max-width:160px"><input type="text" id="navCOIInst" placeholder="Your institution" class="nav-text-input" style="max-width:160px;margin-left:4px"></div>';
    panel += '<div class="nav-input-group nav-run-wrap"><button class="nav-run-btn" onclick="runNavigator()">Find Journals</button></div>';
    panel += '</div></div>';
    panel += '<div id="navResults"></div>';
    content.innerHTML = panel;
    updateWeightDisplay();

    // Wire up controls
    document.querySelectorAll('.nav-toggle').forEach(function(btn) {
      btn.addEventListener('click', function() {
        document.querySelectorAll('.nav-toggle').forEach(function(b){b.classList.remove('active');});
        btn.classList.add('active');
      });
    });
    var ptsSlider = document.getElementById('navPtsSlider');
    ptsSlider.addEventListener('input', function() {
      document.getElementById('navPtsVal').textContent = ptsSlider.value;
    });
    // Populate field select
    var navFieldSel = document.getElementById('navFieldSelect');
    FOR_CODES.forEach(function(fc) {
      var opt = document.createElement('option');
      opt.value = fc;
      opt.textContent = fc;
      navFieldSel.appendChild(opt);
    });
  }

  // Auto-run on view switch if results are empty
  if (!document.getElementById('navResults').innerHTML.trim()) {
    runNavigator();
  }
}

function runNavigator() {
  var keywords = (document.getElementById('navKeywords').value || '').toLowerCase().split(/[,;\s]+/).filter(function(k){return k.length>1;});
  var riskBtn = document.querySelector('.nav-toggle.active');
  var risk = riskBtn ? riskBtn.getAttribute('data-risk') : 'realistic';
  var minPts = parseInt(document.getElementById('navPtsSlider').value) || 5;
  var field = document.getElementById('navFieldSelect').value;

  // Filter base journals
  var base = field === 'all' ? ALL.slice() : ALL.filter(function(j){return j.f === field;});

  // Risk filter
  if (risk === 'reach') {
    base = base.filter(function(j){return j.r5 === 'A*' || j.r5 === 'A';});
  } else if (risk === 'safety') {
    base = base.filter(function(j){return j.r5 === 'B' || j.r5 === 'C';});
  }

  // Min points filter
  base = base.filter(function(j){return j.po >= minPts;});

  // AI policy filter
  var aiFilter = document.getElementById('navAIFilter') ? document.getElementById('navAIFilter').value : 'any';
  if (aiFilter !== 'any' && AIP) {
    var aipLookup = {};
    (AIP.journals || []).forEach(function(aj) { aipLookup[aj.is] = aj.st; });
    base = base.filter(function(j) {
      var stance = aipLookup[j.is] || 'unknown';
      if (aiFilter === 'ai_friendly') return stance === 'conditional' || stance === 'defers_to_publisher';
      if (aiFilter === 'disclosure_required') return stance === 'disclosure_required';
      if (aiFilter === 'prohibited') return stance === 'no_authorship';
      if (aiFilter === 'silent') return stance === 'silent' || stance === 'unclear' || stance === 'unknown';
      return true;
    });
  }

  // COI check setup
  var coiName = (document.getElementById('navCOIName') ? document.getElementById('navCOIName').value : '').toLowerCase().trim();
  var coiInst = (document.getElementById('navCOIInst') ? document.getElementById('navCOIInst').value : '').toLowerCase().trim();

  // Build JSC lookup (index matches RAW.j)
  var jscMap = {};
  if (XA && XA.jsc) {
    ALL.forEach(function(j, idx) {
      if (XA.jsc[idx]) {
        jscMap[j.t] = XA.jsc[idx];
      }
    });
  }

  // Build board keyword index
  var boardKeywords = {};
  var boardBSI = {};
  BOARDS.forEach(function(bj) {
    var kws = [];
    bj.b.forEach(function(m) {
      if (m.k) {
        m.k.forEach(function(k) { kws.push(k.toLowerCase()); });
      }
    });
    boardKeywords[bj.t] = kws;
  });

  // Score each journal
  var scored = base.map(function(j) {
    var jsc = jscMap[j.t] || {};
    var score = 0;
    var factors = {};

    // Factor 1: Boise State points optimization (weighted)
    var wPts = NAV_WEIGHTS.pts;
    var ptsFactor = j.po >= 13 ? wPts : j.po >= 10 ? Math.round(wPts*0.8) : j.po >= 8 ? Math.round(wPts*0.6) : j.po >= 5 ? Math.round(wPts*0.32) : Math.round(wPts*0.08);
    factors.pts = ptsFactor;
    score += ptsFactor;

    // Factor 2: Editorial access / BSU connection (weighted)
    var wAcc = NAV_WEIGHTS.acc;
    var bsiFactor = Math.min(Math.round((jsc.bsi || 0) / 100 * wAcc), wAcc);
    var boardJ = BOARDS.find(function(b){return b.t === j.t || b.is === j.is;});
    var aauPct = 0;
    if (boardJ) {
      var r2Other = boardJ.b.filter(function(m){return m.it === 'R2' || m.it === 'other';}).length;
      var openness = r2Other / Math.max(boardJ.b.length, 1);
      var openScore = Math.round(openness * Math.round(wAcc*0.75));

      // AAU member bonus (20% boost to accessibility score)
      // R1_elite members count as R1 for AAU purposes
      var aauMembers = boardJ.b.filter(function(m){return m.aau === true && (m.it === 'R1' || m.it === 'R1_elite');}).length;
      var r1Members = boardJ.b.filter(function(m){return m.it === 'R1' || m.it === 'R1_elite';}).length;
      if (r1Members > 0) {
        aauPct = (aauMembers / r1Members * 100);
        var aauBonus = Math.round(aauPct / 100 * Math.ceil(wAcc*0.15)); // Scaled AAU bonus
        openScore += aauBonus;
      }

      // Boost for shared FOR code with BSU hiring fields
      var bsuFieldCodes = ['1503'];
      if (bsuFieldCodes.indexOf(j.f) >= 0) openScore += 3;
      // Boost for same publisher family as BSU-published journals
      var bsuPubs = ['SAGE Publications', 'Wiley'];
      if (bsuPubs.indexOf(j.p) >= 0) openScore += 2;
      bsiFactor = Math.max(bsiFactor, Math.min(openScore, wAcc));
    }
    factors.acc = bsiFactor;
    factors.aauPct = aauPct;
    score += bsiFactor;

    // Factor 3: Topic fit / keyword overlap (weighted)
    var wTopic = NAV_WEIGHTS.topic;
    var topicFactor = 0;
    if (keywords.length > 0) {
      // Check board keywords
      var bkws = boardKeywords[j.t] || [];
      var kwHits = 0;
      keywords.forEach(function(kw) {
        if (bkws.some(function(bk){return bk.includes(kw);})) kwHits++;
      });
      if (kwHits > 0) topicFactor = Math.min(Math.round(kwHits / keywords.length * Math.round(wTopic*0.75)), Math.round(wTopic*0.75));

      // Check SJR categories
      var cats = (j.sc || []).map(function(c){return c.toLowerCase();});
      var catHits = 0;
      keywords.forEach(function(kw) {
        if (cats.some(function(c){return c.includes(kw);})) catHits++;
      });
      topicFactor = Math.min(topicFactor + Math.round(catHits / Math.max(keywords.length,1) * Math.round(wTopic*0.5)), wTopic);
    } else {
      topicFactor = Math.round(wTopic*0.5); // No keywords = neutral
    }
    factors.topic = topicFactor;
    score += topicFactor;

    // Factor 4: Turnaround speed (weighted)
    var wTurn = NAV_WEIGHTS.turn;
    var turnFactor = 0;
    if (j.xt && j.xt > 0) {
      if (j.xt <= 60) turnFactor = wTurn;
      else if (j.xt <= 90) turnFactor = Math.round(wTurn*0.8);
      else if (j.xt <= 120) turnFactor = Math.round(wTurn*0.6);
      else if (j.xt <= 180) turnFactor = Math.round(wTurn*0.4);
      else if (j.xt <= 365) turnFactor = Math.round(wTurn*0.2);
      else turnFactor = Math.round(wTurn*0.07);
    } else {
      turnFactor = Math.round(wTurn*0.47); // Unknown = median assumption
    }
    factors.turn = turnFactor;
    score += turnFactor;

    // Factor 5: Momentum (weighted)
    var wMo = NAV_WEIGHTS.mo;
    var moFactor = Math.round((jsc.mo || 30) / 100 * wMo);
    factors.mo = moFactor;
    score += moFactor;

    // Factor 6: Acceptance proxy (weighted)
    var wVol = NAV_WEIGHTS.vol;
    var accFactor = 0;
    if (j.xa && j.xa > 0) {
      if (j.xa >= 200) accFactor = wVol;
      else if (j.xa >= 100) accFactor = Math.round(wVol*0.8);
      else if (j.xa >= 50) accFactor = Math.round(wVol*0.6);
      else accFactor = Math.round(wVol*0.4);
    } else {
      accFactor = Math.round(wVol*0.4);
    }
    factors.vol = accFactor;
    score += accFactor;

    // COI risk (bonus for LOW coi -- no conflicts is good)
    var coiRisk = 0;
    if (coiName && boardJ) {
      boardJ.b.forEach(function(m) {
        if ((m.n||"").toLowerCase().includes(coiName)) coiRisk += 10;
        if (coiInst && (m.i||"").toLowerCase().includes(coiInst)) {
          if (m.r === "editor_in_chief") coiRisk += 7;
          else coiRisk += 3;
        }
      });
    }
    factors.coi = coiRisk;

    // Predicted SJR (from PRED data)
    var predLabel = "";
    if (PRED && PRED.sjr_predictions) {
      var rs = (PRED.sjr_predictions.rising_stars || []).find(function(s){return s.is === j.is;});
      if (rs) predLabel = "Rising";
    }
    factors.predSJR = predLabel;

    // AI policy stance (for display)
    if (AIP) {
      var aipJ = (AIP.journals || []).find(function(aj){return aj.is === j.is;});
      factors.aiStance = aipJ ? aipJ.st : "unknown";
    }

    return {j: j, score: score, factors: factors, jsc: jsc};
  });

  // Sort by composite score
  scored.sort(function(a,b){return b.score - a.score;});

  var results = scored.slice(0, 50);
  var html = '';

  // Stats
  document.getElementById('navStats').innerHTML =
    '<div class="stat-card accent"><div class="label">Journals Scored</div><div class="value">' + scored.length + '</div><div class="sub">from ' + base.length + ' matching filters</div></div>' +
    '<div class="stat-card"><div class="label">Top Score</div><div class="value">' + (results[0] ? results[0].score : 0) + '/100</div><div class="sub">' + (results[0] ? escHtml(results[0].j.t.substring(0,30)) : '') + '</div></div>' +
    '<div class="stat-card"><div class="label">Median Score</div><div class="value">' + (scored.length ? scored[Math.floor(scored.length/2)].score : 0) + '</div><div class="sub">across all scored journals</div></div>' +
    '<div class="stat-card sage-accent"><div class="label">Risk Mode</div><div class="value">' + risk.charAt(0).toUpperCase() + risk.slice(1) + '</div><div class="sub">\u2265' + minPts + ' points' + (field !== 'all' ? ', ' + field : '') + '</div></div>';

  // Top 3 pick cards
  html += '<div class="nav-picks">';
  results.slice(0, 3).forEach(function(r, idx) {
    var j = r.j;
    var why = buildWhyExplanation(r);
    html += '<div class="nav-pick-card">';
    html += '<div class="nav-pick-rank">#' + (idx+1) + '</div>';
    html += '<div class="nav-pick-title jlink" onclick="showJournalCard(ALL.find(function(jj){return jj.t===\'' + j.t.replace(/'/g,"\\'") + '\'}))">' + escHtml(j.t) + '</div>';
    html += '<div class="nav-pick-meta">' + tierTag(j.r5) + ' ' + j.po + 'pts ' + badges(j) + (j.xt ? ' <span style="font-size:.7rem;color:var(--muted)">' + j.xt + 'd turnaround</span>' : '') + '</div>';
    html += '<div class="nav-pick-score"><span class="nav-score-num">' + r.score + '</span>/100</div>';
    html += '<div class="nav-pick-bar">' + scoreBar(r.factors) + '</div>';
    html += '<div class="nav-pick-why">' + why + '</div>';
    html += '</div>';
  });
  html += '</div>';

  // Ranked table (top 50)
  html += '<div class="table-wrap" style="margin-top:20px"><input class="table-filter" placeholder="Filter results\u2026" oninput="filterTable(this)"><table class="sortable"><thead><tr>' +
    '<th>#</th><th>Journal</th><th>Tier</th><th>Points</th><th>Score</th><th>Breakdown</th><th>SJR</th><th>Speed</th><th>Momentum</th>' +
    '</tr></thead><tbody>';
  results.forEach(function(r, idx) {
    var j = r.j;
    var moBadge = r.jsc.mo >= 70 ? '<span class="tag tag-up">\u2197</span>' : r.jsc.mo >= 40 ? '<span class="tag" style="background:var(--cream);color:var(--muted)">\u2192</span>' : r.jsc.mo > 0 ? '<span class="tag tag-down">\u2198</span>' : '';
    html += '<tr><td>' + (idx+1) + '</td>';
    html += '<td class="jlink" onclick="showJournalCard(ALL.find(function(jj){return jj.t===\'' + j.t.replace(/'/g,"\\'") + '\'}))">' + escHtml(j.t.length > 45 ? j.t.substring(0,43) + '\u2026' : j.t) + '</td>';
    html += '<td>' + tierTag(j.r5) + '</td>';
    html += '<td data-v="' + j.po + '">' + j.po + '</td>';
    html += '<td data-v="' + r.score + '" style="font-weight:600">' + r.score + '</td>';
    html += '<td>' + scoreBar(r.factors) + '</td>';
    html += '<td data-v="' + (j.sp||0) + '">' + (j.sp ? j.sp + 'th' : '\u2014') + '</td>';
    html += '<td data-v="' + (j.xt||999) + '">' + (j.xt ? j.xt + 'd' : '\u2014') + '</td>';
    html += '<td>' + moBadge + '</td>';
    html += '</tr>';
  });
  html += '</tbody></table></div>';

  // ── Institutional Power Matrix ──
  if (XA && XA.phd && XA.phd.length > 0 && JM && JM.th) {
    html += '<div class="sd-section" style="margin-top:24px"><h3 class="sd-title">Institutional Power Matrix</h3>';
    html += '<div class="sd-subtitle">Hiring power vs editorial power \u2014 where does BSU sit, and what\u2019s the path forward?</div>';

    // Build combined data: institution → {hiring, editorial}
    var instPower = {};
    JM.th.forEach(function(h) {
      if (!instPower[h.n]) instPower[h.n] = {hire:0, edit:0};
      instPower[h.n].hire = h.h;
    });
    XA.phd.forEach(function(p) {
      if (!instPower[p.n]) instPower[p.n] = {hire:0, edit:0};
      instPower[p.n].edit = p.inf;
    });

    var instList = Object.keys(instPower).map(function(n) {
      return {n: n, h: instPower[n].hire, e: instPower[n].edit};
    }).filter(function(i){return i.h > 0 || i.e > 0;});

    var maxH = Math.max.apply(null, instList.map(function(i){return i.h;}).concat([1]));
    var maxE = Math.max.apply(null, instList.map(function(i){return i.e;}).concat([1]));

    // Compute mean for quadrant dividers (same z=0 logic as View 10)
    var sumH = 0, sumE = 0;
    instList.forEach(function(i){sumH += i.h; sumE += i.e;});
    var meanH14 = sumH / (instList.length || 1);
    var meanE14 = sumE / (instList.length || 1);
    // Compute stddev for z-score tooltips
    var varH = 0, varE = 0;
    instList.forEach(function(i){varH += (i.h-meanH14)*(i.h-meanH14); varE += (i.e-meanE14)*(i.e-meanE14);});
    var sdH14 = Math.sqrt(varH / (instList.length || 1)) || 1;
    var sdE14 = Math.sqrt(varE / (instList.length || 1)) || 1;

    var mW = 600, mH = 400, mPad = {t:30,r:30,b:45,l:55};
    var mPlotW = mW - mPad.l - mPad.r, mPlotH = mH - mPad.t - mPad.b;

    html += '<div class="sd-scatter-wrap"><svg width="' + mW + '" height="' + mH + '" class="sd-scatter">';
    // Quadrant lines at mean values
    var qxLine = mPad.l + (meanH14 / maxH) * mPlotW;
    var qyLine = mPad.t + mPlotH - (meanE14 / maxE) * mPlotH;
    html += '<line x1="' + qxLine + '" y1="' + mPad.t + '" x2="' + qxLine + '" y2="' + (mH-mPad.b) + '" stroke="var(--dust)" stroke-dasharray="4,4"/>';
    html += '<line x1="' + mPad.l + '" y1="' + qyLine + '" x2="' + (mW-mPad.r) + '" y2="' + qyLine + '" stroke="var(--dust)" stroke-dasharray="4,4"/>';

    // Quadrant labels
    html += '<text x="' + (mPad.l+8) + '" y="' + (mPad.t+15) + '" font-size="10" fill="var(--muted)" font-family="var(--font-mono)" opacity=".6">Kingmakers</text>';
    html += '<text x="' + (mW-mPad.r-8) + '" y="' + (mPad.t+15) + '" font-size="10" fill="var(--muted)" font-family="var(--font-mono)" text-anchor="end" opacity=".6">Empires</text>';
    html += '<text x="' + (mPad.l+8) + '" y="' + (mH-mPad.b-8) + '" font-size="10" fill="var(--muted)" font-family="var(--font-mono)" opacity=".6">Invisible</text>';
    html += '<text x="' + (mW-mPad.r-8) + '" y="' + (mH-mPad.b-8) + '" font-size="10" fill="var(--muted)" font-family="var(--font-mono)" text-anchor="end" opacity=".6">Consumers</text>';

    // Axes
    html += '<text x="' + (mPad.l + mPlotW/2) + '" y="' + (mH-5) + '" text-anchor="middle" font-size="11" fill="var(--muted)">Hiring Power (jobs posted)</text>';
    html += '<text x="15" y="' + (mPad.t + mPlotH/2) + '" text-anchor="middle" font-size="11" fill="var(--muted)" transform="rotate(-90,15,' + (mPad.t+mPlotH/2) + ')">Editorial Power (influence)</text>';

    // Plot institutions — find BSU for annotation
    var bsuDot = null;
    instList.forEach(function(inst) {
      var x = mPad.l + (inst.h / maxH) * mPlotW;
      var y = mPad.t + mPlotH - (inst.e / maxE) * mPlotH;
      var combined = inst.h + inst.e;
      var radius = Math.max(3, Math.min(10, Math.sqrt(combined) * 1.2));
      // z-score based quadrant (same logic as View 10)
      var zh = (inst.h - meanH14) / sdH14;
      var ze = (inst.e - meanE14) / sdE14;
      var quad = '';
      if (zh >= 0 && ze >= 0) quad = 'empire';
      else if (zh < 0 && ze >= 0) quad = 'kingmaker';
      else if (zh >= 0 && ze < 0) quad = 'consumer';
      else quad = 'invisible';
      var qColors = {empire:'var(--rust)',kingmaker:'rgba(61,107,138,.85)',consumer:'var(--sage)',invisible:'rgba(180,175,165,.5)'};
      var isBoise = inst.n.toLowerCase().indexOf('boise') >= 0;
      if (isBoise) {
        bsuDot = {x:x, y:y, r:radius, quad:quad, h:inst.h, e:inst.e};
      }
      var color = isBoise ? 'var(--sage)' : qColors[quad];
      var strokeW = isBoise ? '3' : '1';
      var stroke = isBoise ? 'var(--ink)' : 'var(--warm-white)';
      var dotR = isBoise ? Math.max(radius, 8) : radius;
      html += '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + dotR.toFixed(1) + '" fill="' + color + '" opacity="' + (isBoise ? '1' : '.8') + '" stroke="' + stroke + '" stroke-width="' + strokeW + '"><title>' + escHtml(inst.n) + ' \u2014 Hires: ' + inst.h + ', Editorial: ' + inst.e + ' (z_h=' + zh.toFixed(1) + ', z_e=' + ze.toFixed(1) + ', ' + quad + ')</title></circle>';
      // Label top institutions and nearby peers
      if (combined > (maxH + maxE) * 0.15 || isBoise) {
        var shortName = inst.n.replace(/University of /,'U ').replace(/University$/,'U').substring(0,18);
        html += '<text x="' + (x+dotR+3).toFixed(1) + '" y="' + (y-2).toFixed(1) + '" font-size="8" fill="var(--ink)" font-family="var(--font-mono)">' + escHtml(shortName) + '</text>';
      }
    });

    // BSU "You are here" annotation with arrow and callout box
    if (bsuDot) {
      var annX = bsuDot.x + 50;
      var annY = bsuDot.y - 40;
      // Keep annotation within bounds
      if (annX + 140 > mW - mPad.r) annX = bsuDot.x - 190;
      if (annY < mPad.t + 10) annY = bsuDot.y + 30;

      // Arrow line from annotation to dot
      html += '<line x1="' + (annX).toFixed(1) + '" y1="' + (annY + 12).toFixed(1) + '" x2="' + (bsuDot.x + bsuDot.r + 2).toFixed(1) + '" y2="' + bsuDot.y.toFixed(1) + '" stroke="var(--sage)" stroke-width="1.5" marker-end="none" stroke-dasharray="3,2"/>';

      // Callout box
      html += '<rect x="' + (annX - 4).toFixed(1) + '" y="' + (annY - 10).toFixed(1) + '" width="170" height="48" rx="4" fill="rgba(90,114,71,.08)" stroke="var(--sage)" stroke-width="1"/>';
      html += '<text class="bsu-youarehere" x="' + annX.toFixed(1) + '" y="' + (annY + 3).toFixed(1) + '">YOU ARE HERE</text>';

      // Determine accessible targets for callout
      var bsuOpenJ = (XA.bsu && XA.bsu.open) ? XA.bsu.open.filter(function(o){return o.op > 15;}).slice(0,3) : [];
      var targetNames = bsuOpenJ.map(function(o){return o.t.split(/[\s:]+/).filter(function(w){return w.length>2;}).slice(0,2).join(' ');}).join(', ');

      var quadLabel = bsuDot.quad === 'consumer' ? 'Consumer' : bsuDot.quad === 'invisible' ? 'Invisible' : bsuDot.quad.charAt(0).toUpperCase() + bsuDot.quad.slice(1);
      html += '<text x="' + annX.toFixed(1) + '" y="' + (annY + 16).toFixed(1) + '" font-size="7.5" fill="var(--ink)" font-family="var(--font-mono)">' + quadLabel + ': high hiring, low editorial</text>';
      html += '<text x="' + annX.toFixed(1) + '" y="' + (annY + 28).toFixed(1) + '" font-size="7.5" fill="var(--muted)" font-family="var(--font-mono)">Gain 2\u20133 board seats to advance</text>';
    }

    html += '</svg></div>';
    html += '<div class="sd-legend"><span class="sd-leg" style="background:var(--rust)"></span>Empires <span class="sd-leg" style="background:rgba(61,107,138,.85)"></span>Kingmakers <span class="sd-leg" style="background:var(--sage)"></span>Consumers/BSU <span class="sd-leg" style="background:rgba(180,175,165,.5)"></span>Invisible</div>';

    // BSU path callout below chart
    if (bsuDot) {
      var bsuOpenTargets = (XA.bsu && XA.bsu.open) ? XA.bsu.open.filter(function(o){return o.op > 15;}).slice(0,3) : [];
      if (bsuOpenTargets.length > 0) {
        html += '<div class="sd-callout sd-callout-bsu" style="margin-top:12px"><strong>Path to Kingmaker:</strong> BSU is currently a ' + (bsuDot.quad.charAt(0).toUpperCase() + bsuDot.quad.slice(1)) + ' (hires: ' + bsuDot.h + ', editorial influence: ' + bsuDot.e + '). Gaining 2\u20133 more board seats on accessible journals like ';
        html += bsuOpenTargets.map(function(o){return '<strong>' + escHtml(o.t) + '</strong>';}).join(', ');
        html += ' would shift BSU toward Kingmaker status.</div>';
      }
    }
    html += '</div>';
  }

  document.getElementById('navResults').innerHTML = html;
  initSortableTables();
}

function buildWhyExplanation(r) {
  var parts = [];
  var f = r.factors;
  var j = r.j;
  var bsu = (XA && XA.bsu) || {};
  var bsuJournals = bsu.journals || [];

  if (f.pts >= 20) parts.push(j.po + '-point optimal value (' + (j.bs === 'SJR' ? 'SJR arbitrage' : 'ABDC-based') + ')');
  if (f.acc >= 10) {
    // Check if BSU is on this journal's board or a sibling journal
    if (bsuJournals.indexOf(j.t) >= 0) {
      parts.push('you already sit on this board');
    } else {
      var boardJ = BOARDS.find(function(b){return b.t === j.t || b.is === j.is;});
      if (boardJ) {
        var hasBsu = boardJ.b.some(function(m){return (m.i||'').toLowerCase().indexOf('boise') >= 0;});
        if (hasBsu) parts.push('BSU represented on this board');
        else parts.push('accessible board for R2 faculty');
        // Add AAU percentage if available
        if (f.aauPct && f.aauPct > 0) {
          parts.push(Math.round(f.aauPct) + '% AAU members on R1 editorial board');
        }
      } else {
        parts.push('accessible editorial board');
      }
    }
  }
  if (f.topic >= 12) parts.push('matches your ENT/OB/Strategy focus');
  if (f.turn >= 10 && j.xt) parts.push(j.xt + ' days \u2014 hear back within a semester');
  else if (f.turn >= 10) parts.push('estimated fast turnaround');
  if (f.mo >= 10) parts.push('rising momentum');
  if (f.vol >= 4) parts.push('high publication volume');
  if (j.ft) parts.push('FT50 prestige');
  if (j.ut) parts.push('UTD24 prestige');
  if (!parts.length) parts.push('balanced across all factors');
  return parts.join(' \u00B7 ');
}

function scoreBar(factors) {
  var total = factors.pts + factors.acc + factors.topic + factors.turn + factors.mo + factors.vol;
  if (total === 0) return '';
  var colors = {pts:'var(--rust)',acc:'rgba(61,107,138,.85)',topic:'var(--sage)',turn:'rgba(166,124,82,.8)',mo:'rgba(90,114,71,.85)',vol:'rgba(158,150,136,.6)'};
  var labels = {pts:'Points',acc:'Access',topic:'Topic',turn:'Speed',mo:'Momentum',vol:'Volume'};
  var html = '<div class="nav-score-bar">';
  ['pts','acc','topic','turn','mo','vol'].forEach(function(k) {
    var w = factors[k] / total * 100;
    if (w > 0) {
      html += '<div style="width:' + w.toFixed(1) + '%;background:' + colors[k] + '" title="' + labels[k] + ': ' + factors[k] + '"></div>';
    }
  });
  html += '</div>';
  return html;
}

// ═══ SORTABLE TABLES ═══
function makeSortable(table) {
  var headers = table.querySelectorAll('thead th');
  headers.forEach(function(th, colIdx) {
    th.setAttribute('data-sort-dir', '');
    th.addEventListener('click', function() {
      var tbody = table.querySelector('tbody');
      if (!tbody) return;
      var rows = Array.from(tbody.querySelectorAll('tr'));
      var dir = th.getAttribute('data-sort-dir') === 'asc' ? 'desc' : 'asc';
      headers.forEach(function(h) {
        h.setAttribute('data-sort-dir', '');
        h.classList.remove('sort-asc', 'sort-desc');
      });
      th.setAttribute('data-sort-dir', dir);
      th.classList.add('sort-' + dir);
      rows.sort(function(a, b) {
        var aCell = a.cells[colIdx], bCell = b.cells[colIdx];
        if (!aCell || !bCell) return 0;
        var aVal = aCell.getAttribute('data-v') || aCell.textContent.trim();
        var bVal = bCell.getAttribute('data-v') || bCell.textContent.trim();
        var aNum = parseFloat(aVal.replace(/[,$%]/g, ''));
        var bNum = parseFloat(bVal.replace(/[,$%]/g, ''));
        if (!isNaN(aNum) && !isNaN(bNum)) {
          return dir === 'asc' ? aNum - bNum : bNum - aNum;
        }
        return dir === 'asc' ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
      });
      rows.forEach(function(r) { tbody.appendChild(r); });
    });
  });
}

function initSortableTables() {
  document.querySelectorAll('table.sortable').forEach(makeSortable);
}

const filterTable = debounce(function(input) {
  var table = input.nextElementSibling;
  if (!table || table.tagName !== 'TABLE') return;
  var filter = input.value.toLowerCase();
  var rows = table.querySelectorAll('tbody tr');
  rows.forEach(function(r) {
    r.style.display = r.textContent.toLowerCase().indexOf(filter) >= 0 ? '' : 'none';
  });
}, 150);

// ═══════════════════════════════════════════════════════════════════
// VIEW 15: GATEKEEPING ANALYSIS
// ═══════════════════════════════════════════════════════════════════

function updateGatekeeping() {
  if (!PROBE) {
    document.getElementById("gkContent").innerHTML = '<div class="jm-insight">Probe data not available. Run prepare_probes_compact.py first.</div>';
    return;
  }
  var P = PROBE;
  var p1 = P.p1b, p2 = P.p2b, p3 = P.p3b, p4 = P.p4b, p5 = P.p5b;
  var p6 = P.p06 || {}, p7 = P.p07 || {}, p8 = P.p08 || {}, p9 = P.p09 || {}, p10 = P.p10 || {}, p11 = P.p11 || {};
  var p12 = P.p12 || {}, p13 = P.p13 || {}, p14 = P.p14 || {};
  var paper = P.paper || {};

  // ── Stats row ──
  var upMover = p2.movers.find(function(m){return m.type==='Upward';}) || {};
  var neMover = p2.movers.find(function(m){return m.type==='Lateral (non-elite)';}) || {};
  var credR2 = p7.r2 ? (p7.r2 * 100).toFixed(1) : '?';
  var usStint = p11.us_stint || {};
  var usGap = usStint.astar_with && usStint.astar_without ? Math.round((usStint.astar_with - usStint.astar_without) * 100) : '?';
  document.getElementById("gkStats").innerHTML =
    '<div class="stat-card accent"><div class="label">Elite Institution Effect</div><div class="value">' + (p2.odds_ratio || '?') + '\u00d7 more likely</div><div class="sub">to serve on A* journal boards</div></div>' +
    '<div class="stat-card"><div class="label">Board \u2192 Journal Quality</div><div class="value">' + (p4.r2 * 100).toFixed(1) + '%</div><div class="sub">of SJR trajectory explained by board makeup</div></div>' +
    '<div class="stat-card"><div class="label">Geographic Gaps</div><div class="value">' + p3.n_over + ' over \u00b7 ' + p3.n_under + ' under</div><div class="sub">countries vs. fair representation</div></div>' +
    '<div class="stat-card"><div class="label">US Hiring \u2194 Boards</div><div class="value">r = ' + p1.corr + '</div><div class="sub">correlation across ' + p1.n_matched + ' institutions</div></div>' +
    '<div class="stat-card"><div class="label">Credentials Matter?</div><div class="value">' + credR2 + '%</div><div class="sub">of board access explained by h-index + tier</div></div>' +
    '<div class="stat-card"><div class="label">US Stint Premium</div><div class="value">+' + usGap + 'pp</div><div class="sub">boost to A* access for non-US scholars</div></div>';

  var html = '';

  // ── Tab navigation ──
  html += '<div class="gk-tabs">';
  var tabs = [
    {id:'mobility', label:'Mobility & Access'},
    {id:'momentum', label:'Board \u2192 Momentum'},
    {id:'openness', label:'Openness & Targets'},
    {id:'geography', label:'Geographic Power'},
    {id:'power', label:'Institutional Power'},
    {id:'empires', label:'Institutional Empires'},
    {id:'scholars', label:'Scholar Anomalies'},
    {id:'topology', label:'Network Topology'},
    {id:'temporal', label:'Temporal Dynamics'},
    {id:'paper', label:'Paper: Boards \u2192 Trajectories'},
  ];
  tabs.forEach(function(tab, i) {
    html += '<button class="gk-tab' + (i===0?' active':'') + '" data-panel="gk-' + tab.id + '" onclick="switchGkTab(this)">' + tab.label + '</button>';
  });
  html += '</div>';

  // ══════════════════════════════════════════════════
  // PANEL 1: Mobility & Access (Probe 2b)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel active" id="gk-mobility">';

  html += '<div class="gk-finding"><div class="gk-finding-title">Moving to an elite institution doubles your odds of serving on an A* board</div>';
  html += '<div class="gk-finding-body">Among ' + p2.n_movers.toLocaleString() + ' scholars who changed institutions, those who moved <strong>up to elite</strong> institutions serve on journals averaging tier ' + upMover.mean_tier + ' (A\u2013A* range). Those who stayed <strong>lateral at non-elite</strong> average ' + neMover.mean_tier + '. ';
  html += 'The logit odds ratio is <strong>' + p2.odds_ratio + '</strong> \u2014 controlling for h-index and career length, being at an elite institution doubles A* board probability. ';
  html += 'H-index itself is <strong>not significant</strong> (p=' + p2.h_index_p + '): your address matters more than your citation count.</div></div>';

  // Mover type cards
  html += '<div class="gk-mover-grid">';
  var moverColors = {'Upward':'var(--up)','Lateral (elite)':'var(--ocean)','Lateral (non-elite)':'var(--muted)','Downward':'var(--down)'};
  p2.movers.forEach(function(m) {
    html += '<div class="gk-mover-card" style="border-top:3px solid ' + (moverColors[m.type]||'var(--dust)') + '">';
    html += '<div class="gk-mover-type">' + m.type + '</div>';
    html += '<div class="gk-mover-val">' + m.mean_tier.toFixed(2) + '</div>';
    html += '<div class="gk-mover-sub">mean journal tier</div>';
    html += '<div style="margin-top:8px">';
    html += '<div class="gk-bar-label"><span>A* access</span><span>' + Math.round(m.pct_astar*100) + '%</span></div>';
    html += '<div class="gk-bar"><div class="gk-bar-fill" style="width:' + (m.pct_astar*100) + '%;background:' + (moverColors[m.type]||'var(--dust)') + '"></div></div>';
    html += '</div>';
    html += '<div class="gk-mover-sub">' + m.n.toLocaleString() + ' scholars (' + Math.round(m.n/p2.n_movers*100) + '%)</div>';
    html += '</div>';
  });
  html += '</div>';

  html += '<div class="gk-finding" style="margin-top:16px;background:var(--rust-faint);border-color:var(--rust-light)">';
  html += '<div class="gk-finding-title" style="color:var(--rust)">ECR Implication</div>';
  html += '<div class="gk-finding-body">If you aspire to editorial influence on top journals, <strong>institutional mobility matters more than publishing more</strong>. The OR of ' + p2.odds_ratio + ' means being at an elite institution doubles your odds \u2014 and h-index cannot compensate for this structural advantage.</div></div>';

  html += '</div>'; // end panel

  // ══════════════════════════════════════════════════
  // PANEL 2: Board Composition -> SJR Momentum (Probe 4b)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-momentum">';

  html += '<div class="gk-finding"><div class="gk-finding-title">Board diversity predicts which journals are rising</div>';
  html += '<div class="gk-finding-body">Board composition explains <strong>' + (p4.r2 * 100).toFixed(1) + '%</strong> of a journal\u2019s SJR trajectory (R\u00b2 = ' + p4.r2 + '). Journals with <strong>concentrated boards</strong> (few institutions) and <strong>high elite share</strong> tend to lose ground, while diverse boards correlate with rising impact.</div></div>';

  // Coefficient visualization
  html += '<div class="gk-section-head">What predicts SJR trajectory?</div>';
  html += '<div class="gk-section-sub">Standardized OLS coefficients (HC1 robust SEs). Positive = journal rising.</div>';

  var coeffLabels = {'mean_h':'Avg. Editor h-index','mean h':'Avg. Editor h-index',
    'elite_share':'Elite Institution Share','elite share':'Elite Institution Share',
    'board_size':'Board Size','board size':'Board Size',
    'inst_hhi':'Institutional Concentration','inst hhi':'Institutional Concentration',
    'multi_board':'Multi-Board Editors','multi board':'Multi-Board Editors'};
  var maxAbsCoef = 0;
  p4.coeffs.forEach(function(c){ if (Math.abs(c.coef) > maxAbsCoef) maxAbsCoef = Math.abs(c.coef); });
  if (maxAbsCoef === 0) maxAbsCoef = 0.1;

  p4.coeffs.forEach(function(c) {
    var pct = Math.abs(c.coef) / maxAbsCoef * 45;
    var isPos = c.coef >= 0;
    var sig = c.p < 0.01 ? '**' : c.p < 0.05 ? '*' : c.p < 0.10 ? '\u2020' : '';
    var barColor = c.p < 0.10 ? (isPos ? 'var(--up)' : 'var(--down)') : 'var(--dust)';
    var label = coeffLabels[c.var] || c.var.replace('_', ' ');
    html += '<div class="gk-coeff-row">';
    html += '<div class="gk-coeff-name">' + label + '</div>';
    html += '<div class="gk-coeff-bar-wrap">';
    if (isPos) {
      html += '<div class="gk-coeff-bar" style="left:50%;width:' + pct + '%;background:' + barColor + ';border-radius:0 4px 4px 0"></div>';
    } else {
      html += '<div class="gk-coeff-bar" style="right:50%;width:' + pct + '%;background:' + barColor + ';border-radius:4px 0 0 4px"></div>';
    }
    html += '<div style="position:absolute;left:50%;top:0;width:1px;height:100%;background:var(--charcoal);opacity:.2"></div>';
    html += '</div>';
    html += '<div class="gk-coeff-val">' + (isPos?'+':'') + c.coef.toFixed(3) + sig + '</div>';
    html += '</div>';
  });
  html += '<div style="font-family:var(--font-mono);font-size:.64rem;color:var(--muted);margin-top:4px">** p&lt;0.01 &nbsp; * p&lt;0.05 &nbsp; \u2020 p&lt;0.10</div>';

  // Shapley decomposition
  html += '<div class="gk-section-head" style="margin-top:24px">Variance decomposition</div>';
  html += '<div class="gk-section-sub">Which board characteristics explain the most SJR trajectory variance?</div>';
  var maxDr2 = p4.shapley.length > 0 ? p4.shapley[0].dr2 : 0.01;
  p4.shapley.forEach(function(s) {
    var pct = s.dr2 / maxDr2 * 100;
    var totalR2 = p4.shapley.reduce(function(a,b){return a+b.dr2;},0);
    var pctOfR2 = totalR2 > 0 ? Math.round(s.dr2/totalR2*100) : 0;
    var sLabel = coeffLabels[s.var] || s.var.replace('_',' ');
    html += '<div class="gk-coeff-row">';
    html += '<div class="gk-coeff-name">' + sLabel + '</div>';
    html += '<div class="gk-coeff-bar-wrap"><div class="gk-coeff-bar" style="left:0;width:' + pct + '%;background:var(--ocean);border-radius:4px"></div></div>';
    html += '<div class="gk-coeff-val">' + pctOfR2 + '% of R\u00b2</div>';
    html += '</div>';
  });

  // --- Publisher Type Effects (from paper2) ---
  var p2d = P.paper2 || null;
  if (p2d) {
    html += '<div class="gk-section-head" style="margin-top:24px">Publisher Type Effects</div>';
    html += '<div class="gk-section-sub">How board composition varies by publisher type (Commercial, Society, University Press)</div>';
    var a1c = p2d.a1_composition || {};
    if (a1c.type_stats) {
      var ptColors = {'Commercial':'var(--rust)','Society/Association':'var(--ocean)','University Press':'var(--sage)','Other':'var(--dust)'};
      html += '<div class="gk-mover-grid">';
      a1c.type_stats.forEach(function(ts) {
        html += '<div class="gk-mover-card" style="border-top:3px solid ' + (ptColors[ts.type]||'var(--dust)') + '">';
        html += '<div class="gk-mover-type">' + ts.type + '</div>';
        html += '<div class="gk-mover-val">' + (ts.n || 0) + '</div>';
        html += '<div class="gk-mover-sub">journals</div>';
        html += '<div style="margin-top:8px;font-size:.73rem;line-height:1.6">';
        html += 'Mean h: ' + (ts.mean_h_mean || '\u2014') + '<br>';
        html += 'Elite: ' + (ts.elite_share_mean != null ? (ts.elite_share_mean*100).toFixed(0) + '%' : '\u2014') + '<br>';
        html += 'Countries: ' + (ts.n_countries_mean || '\u2014');
        html += '</div></div>';
      });
      html += '</div>';
    }
    var a5i = p2d.a5_interaction || {};
    if (a5i.delta_r2 != null) {
      html += '<div style="font-size:.78rem;color:var(--stone);margin-top:8px">Board composition effects differ by publisher type: \u0394R\u00b2 = ' + a5i.delta_r2 + ' from interactions (F=' + (a5i.f_test || '?') + ', p=' + (a5i.f_p || '?') + ').</div>';
    }
  }

  html += '</div>'; // end panel

  // ══════════════════════════════════════════════════
  // PANEL 3: Openness & Targets (Probe 5b)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-openness">';

  html += '<div class="gk-finding"><div class="gk-finding-title">Openness works differently at every tier</div>';
  html += '<div class="gk-finding-body">The overall correlation between openness and SJR trajectory is near zero (r = \u22120.04) \u2014 but that masks opposite effects at different tiers. Scoring openness <strong>within tier</strong> reveals the real dynamics:</div></div>';

  // Tier correlation cards
  html += '<div class="gk-mover-grid">';
  var tierColors = {'A*':'var(--tier-astar)','A':'var(--tier-a)','B':'var(--tier-b)','C':'var(--tier-c)'};
  p5.tier_corrs.forEach(function(tc) {
    var sig = tc.p !== null && tc.p < 0.05 ? ' *' : tc.p !== null && tc.p < 0.10 ? ' \u2020' : '';
    var interp = '';
    if (tc.r !== null) {
      if (tc.tier === 'A*' && tc.r < -0.05) interp = 'Closed A* rising';
      else if (tc.r > 0.1) interp = 'Open journals rising';
      else if (tc.r < -0.1) interp = 'Closed journals rising';
      else interp = 'No clear pattern';
    }
    html += '<div class="gk-mover-card" style="border-top:3px solid ' + (tierColors[tc.tier]||'var(--dust)') + '">';
    html += '<div class="gk-mover-type">' + tc.tier + ' journals</div>';
    html += '<div class="gk-mover-val">' + (tc.r !== null ? (tc.r >= 0 ? '+' : '') + tc.r.toFixed(3) : '\u2014') + '</div>';
    html += '<div class="gk-mover-sub">r (openness \u2192 SJR slope)' + sig + '</div>';
    html += '<div style="margin-top:6px;font-size:.72rem;color:var(--charcoal)">' + interp + '</div>';
    html += '<div class="gk-mover-sub">n = ' + tc.n + '</div>';
    html += '</div>';
  });
  html += '</div>';

  html += '<div class="gk-finding" style="margin-top:16px;background:var(--sage-faint);border-color:var(--sage-light)">';
  html += '<div class="gk-finding-title" style="color:var(--sage)">What this means</div>';
  html += '<div class="gk-finding-body">A* journals are rewarded for <strong>exclusivity</strong> \u2014 gatekeeping maintains brand scarcity. But at the A tier, <strong>open journals are the ones gaining prestige</strong>. For ECRs building a portfolio, the A-tier accessible list below identifies journals that are both high-quality AND structurally receptive.</div></div>';

  // Accessible journal lists
  var tierLabels = {'A*':'A* Journals','A':'A Journals','B':'B Journals'};
  ['A*','A','B'].forEach(function(tier) {
    var journals = (p5.accessible || {})[tier] || [];
    if (journals.length === 0) return;
    html += '<div class="gk-section-head" style="margin-top:20px">Most Accessible ' + tierLabels[tier] + '</div>';
    html += '<div class="gk-section-sub">Highest within-tier openness z-score: structurally open for their quality level.</div>';
    journals.forEach(function(j, i) {
      var zColor = j.z > 0.5 ? 'var(--up)' : j.z > 0 ? 'var(--sage)' : 'var(--muted)';
      var zBg = j.z > 0.5 ? 'rgba(90,114,71,.1)' : j.z > 0 ? 'rgba(125,132,113,.08)' : 'rgba(138,133,120,.06)';
      html += '<div class="gk-accessible-card">';
      html += '<div class="gk-acc-rank">' + (i+1) + '</div>';
      html += '<div class="gk-acc-info">';
      html += '<div class="gk-acc-title" onclick="showJournalCard(\'' + j.j.replace(/'/g, "\\'") + '\')">' + j.j + '</div>';
      html += '<div class="gk-acc-meta">SJR ' + (j.sjr||'\u2014') + 'th pct &middot; ' + j.countries + ' countries &middot; ' + Math.round(j.ne*100) + '% non-elite</div>';
      html += '</div>';
      html += '<div class="gk-acc-z" style="color:' + zColor + ';background:' + zBg + '">+' + j.z.toFixed(2) + '</div>';
      html += '</div>';
    });
  });

  html += '</div>'; // end panel

  // ══════════════════════════════════════════════════
  // PANEL 4: Geographic Power (Probe 3b)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-geography">';

  html += '<div class="gk-finding"><div class="gk-finding-title">Representation Index: board power vs. publication output</div>';
  html += '<div class="gk-finding-body">RI = 1.0 means a country holds editorial seats proportional to its publication output. <strong>RI &gt; 1.5 = overrepresented</strong> (more board power than output justifies). <strong>RI &lt; 0.67 = underrepresented</strong> (more output than board power). Computed from ' + p3.n_records.toLocaleString() + ' board members across ' + p3.n_countries + ' countries.</div></div>';

  // RI bar chart
  html += '<div class="gk-section-head">Representation Index by Country</div>';
  html += '<div class="gk-section-sub">Countries with 10+ board seats. Bar shows RI; marker at 1.0 = fair.</div>';
  var maxRI = 2.5;
  p3.countries.forEach(function(c) {
    var riCapped = Math.min(c.ri, maxRI);
    var pct = riCapped / maxRI * 100;
    var barColor = c.ri > 1.5 ? 'var(--down)' : c.ri < 0.67 ? 'var(--ocean)' : 'var(--sage)';
    var status = c.ri > 1.5 ? 'OVER' : c.ri < 0.67 ? 'UNDER' : '';
    html += '<div class="gk-ri-row">';
    html += '<div class="gk-ri-country">' + c.c + '</div>';
    html += '<div class="gk-ri-bar-wrap">';
    html += '<div class="gk-ri-bar" style="width:' + pct + '%;background:' + barColor + ';opacity:.7"></div>';
    html += '<div class="gk-ri-marker" style="left:' + (1.0/maxRI*100) + '%"></div>';
    html += '</div>';
    html += '<div class="gk-ri-val" style="color:' + barColor + '">' + c.ri.toFixed(2) + '</div>';
    if (status) html += '<div style="font-family:var(--font-mono);font-size:.62rem;font-weight:700;color:' + barColor + ';width:36px">' + status + '</div>';
    else html += '<div style="width:36px"></div>';
    html += '</div>';
  });

  // Trend
  if (p3.trend && Object.keys(p3.trend).length > 0) {
    html += '<div class="gk-section-head" style="margin-top:24px">Who is gaining share?</div>';
    html += '<div class="gk-section-sub">Board member share by career-start era. Newer cohorts show the direction of change.</div>';
    var eras = ['pre2000','2000s','2010s','2020s'];
    var eraLabels = {'pre2000':'Pre-2000','2000s':'2000\u20132009','2010s':'2010\u20132019','2020s':'2020+'};
    html += '<div style="display:flex;gap:6px;margin-bottom:6px"><div style="width:80px"></div>';
    eras.forEach(function(e){html += '<div style="flex:1;font-family:var(--font-mono);font-size:.64rem;color:var(--muted);text-align:center">' + eraLabels[e] + '</div>';});
    html += '</div>';
    Object.keys(p3.trend).forEach(function(country) {
      var vals = p3.trend[country];
      var earliest = vals[eras[0]] || 0;
      var latest = vals[eras[eras.length-1]] || 0;
      var delta = latest - earliest;
      html += '<div class="gk-trend-row">';
      html += '<div class="gk-trend-country">' + country + '</div>';
      html += '<div class="gk-trend-vals">';
      eras.forEach(function(e) {
        var v = vals[e];
        if (v !== undefined) {
          var intensity = Math.min(v * 3, 1);
          html += '<div class="gk-trend-cell" style="background:rgba(166,93,63,' + (intensity * 0.3) + ')">' + (v*100).toFixed(1) + '%</div>';
        } else {
          html += '<div class="gk-trend-cell">\u2014</div>';
        }
      });
      html += '</div>';
      var deltaColor = delta > 0.02 ? 'var(--up)' : delta < -0.02 ? 'var(--down)' : 'var(--muted)';
      var deltaStr = (delta >= 0 ? '+' : '') + (delta*100).toFixed(1) + 'pp';
      html += '<div style="font-family:var(--font-mono);font-size:.68rem;color:' + deltaColor + ';width:55px;text-align:right">' + deltaStr + '</div>';
      html += '</div>';
    });
  }

  // --- Gender Representation (from paper3) ---
  var p3g = P.paper3 || null;
  if (p3g) {
    var a1d = p3g.a1_descriptive || {};
    html += '<div class="gk-section-head" style="margin-top:24px">Gender Representation</div>';
    html += '<div class="gk-section-sub">Board gender composition from name-based inference (' + ((p3g.coverage || {}).coverage_pct || '?') + '% coverage)</div>';

    // Overall + by tier cards
    html += '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px">';
    html += '<div style="flex:1;min-width:100px;text-align:center;background:var(--warm-white);border:2px solid var(--rust);border-radius:var(--radius-lg);padding:14px">';
    html += '<div style="font-size:.8rem;font-weight:600">Overall</div>';
    html += '<div style="font-size:1.4rem;font-weight:700;color:var(--rust);margin:4px 0">' + (a1d.overall_pct_female != null ? (a1d.overall_pct_female*100).toFixed(1) + '%' : '?') + '</div>';
    html += '<div style="font-size:.72rem;color:var(--stone)">female</div></div>';
    if (a1d.by_tier) {
      a1d.by_tier.forEach(function(bt) {
        html += '<div style="flex:1;min-width:80px;text-align:center;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:14px">';
        html += '<div style="font-size:.8rem;font-weight:600">' + bt.tier + '</div>';
        html += '<div style="font-size:1.1rem;font-weight:700;color:var(--ink);margin:4px 0">' + (bt.pct_female*100).toFixed(1) + '%</div>';
        html += '<div style="font-size:.72rem;color:var(--stone)">n=' + bt.n + '</div></div>';
      });
    }
    html += '</div>';

    // Cohort trend
    var a5c = p3g.a5_cohort || {};
    if (a5c.cohorts && a5c.cohorts.length > 0) {
      html += '<div class="gk-section-head" style="margin-top:12px">Cohort Trend: % Female by PhD Decade</div>';
      html += '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">';
      a5c.cohorts.forEach(function(c) {
        html += '<div style="flex:1;min-width:80px;text-align:center;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:10px">';
        html += '<div style="font-size:.78rem;font-weight:600">' + c.decade + '</div>';
        html += '<div style="font-size:1.1rem;font-weight:700;color:var(--rust);margin:3px 0">' + (c.pct_female*100).toFixed(1) + '%</div>';
        html += '<div style="font-size:.68rem;color:var(--stone)">n=' + c.n + '</div></div>';
      });
      html += '</div>';
    }
  }

  html += '</div>'; // end panel

  // ══════════════════════════════════════════════════
  // PANEL 5: Institutional Power (Probe 1b)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-power">';

  html += '<div class="gk-finding"><div class="gk-finding-title">Within US/Canada, Carnegie tier predicts editorial power</div>';
  html += '<div class="gk-finding-body">' + p1.n_matched + ' institutions matched. r = ' + p1.corr + ' between hiring volume and editorial seats (R\u00b2 = ' + p1.r2 + '). Residuals reveal who punches above or below their Carnegie class \u2014 institutions with far more or fewer editorial seats than predicted by hiring + tier.</div></div>';

  // Tier summary
  html += '<div class="gk-section-head">Carnegie Tier Baseline</div>';
  html += '<div class="gk-section-sub">Median editorial seats by Carnegie classification.</div>';
  p1.tiers.forEach(function(tier) {
    var maxSeats = p1.tiers.reduce(function(a,b){return Math.max(a,b.ms);},1);
    var pct = tier.ms / maxSeats * 100;
    html += '<div class="gk-coeff-row">';
    html += '<div class="gk-coeff-name">' + tier.t + ' (n=' + tier.n + ')</div>';
    html += '<div class="gk-coeff-bar-wrap"><div class="gk-coeff-bar" style="left:0;width:' + pct + '%;background:var(--rust);opacity:.7;border-radius:4px"></div></div>';
    html += '<div class="gk-coeff-val">' + tier.ms + ' seats</div>';
    html += '</div>';
  });

  // Over/under tables
  html += '<div class="gk-section-head" style="margin-top:24px">Punching Above Weight</div>';
  html += '<div class="gk-section-sub">More editorial seats than Carnegie class predicts (positive OLS residual).</div>';
  html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Institution</th><th>Carnegie</th><th>Seats</th><th>Hiring</th><th>Residual</th></tr></thead><tbody>';
  p1.above.forEach(function(r) {
    html += '<tr><td>' + r.n + '</td><td>' + r.c + '</td><td class="mono">' + r.s + '</td><td class="mono">' + r.h.toLocaleString() + '</td><td class="mono" style="color:var(--up)">+' + r.r.toFixed(0) + '</td></tr>';
  });
  html += '</tbody></table></div>';

  html += '<div class="gk-section-head" style="margin-top:20px">Punching Below Weight</div>';
  html += '<div class="gk-section-sub">Fewer editorial seats than predicted (negative residual).</div>';
  html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Institution</th><th>Carnegie</th><th>Seats</th><th>Hiring</th><th>Residual</th></tr></thead><tbody>';
  p1.below.forEach(function(r) {
    html += '<tr><td>' + r.n + '</td><td>' + r.c + '</td><td class="mono">' + r.s + '</td><td class="mono">' + r.h.toLocaleString() + '</td><td class="mono" style="color:var(--down)">' + r.r.toFixed(0) + '</td></tr>';
  });
  html += '</tbody></table></div>';

  html += '</div>'; // end panel

  // ══════════════════════════════════════════════════
  // PANEL 6: Institutional Empires (Probes 6, 10)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-empires">';

  html += '<div class="gk-finding"><div class="gk-finding-title">Institutions cluster into ' + (p6.best_k || '?') + ' distinct editorial types (silhouette = ' + (p6.silhouette || '?') + ')</div>';
  html += '<div class="gk-finding-body">K-means clustering on ' + (p6.n_institutions || '?') + ' institutions with board presence reveals distinct editorial archetypes \u2014 from broad generalists to narrow specialists, from elite-dominated to open-access gateways.</div></div>';

  // Cluster cards — assign descriptive names based on centroid characteristics
  if (p6.clusters && p6.clusters.length > 0) {
    var clusterNames = {};
    p6.clusters.forEach(function(cl) {
      var c = cl.centroids || {};
      if (c.raw_seats > 150) clusterNames[cl.id] = 'Editorial Powerhouses';
      else if (c.raw_seats > 50) clusterNames[cl.id] = 'Major Players';
      else if (c.field_hhi > 0.5) clusterNames[cl.id] = 'Field Specialists';
      else if ((c.elite_pct || 0) < 0.7 && c.raw_seats > 10) clusterNames[cl.id] = 'Open-Access Gateways';
      else if (c.raw_seats > 10) clusterNames[cl.id] = 'Broad Generalists';
      else clusterNames[cl.id] = 'Niche Participants';
    });
    html += '<div class="gk-section-head">Editorial Archetypes</div>';
    html += '<div class="gk-section-sub">Each cluster represents a distinct pattern of editorial engagement.</div>';
    html += '<div class="gk-mover-grid">';
    var clusterColors = ['var(--rust)','var(--ocean)','var(--sage)','var(--amber)','var(--charcoal)'];
    p6.clusters.forEach(function(cl, ci) {
      var c = cl.centroids || {};
      var cName = clusterNames[cl.id] || ('Cluster ' + cl.id);
      html += '<div class="gk-mover-card" style="border-top:3px solid ' + (clusterColors[ci] || 'var(--dust)') + '">';
      html += '<div class="gk-mover-type">' + cName + ' (' + cl.n + ' institutions)</div>';
      html += '<div style="margin:6px 0;font-size:.72rem;color:var(--charcoal)">';
      html += '<div>Seats: ' + (c.raw_seats || 0).toFixed(1) + ' &middot; Journals: ' + (c.n_journals || 0).toFixed(1) + '</div>';
      html += '<div>A* share: ' + ((c.astar_pct || 0) * 100).toFixed(0) + '% &middot; Elite: ' + ((c.elite_pct || 0) * 100).toFixed(0) + '%</div>';
      html += '<div>Field HHI: ' + (c.field_hhi || 0).toFixed(3) + '</div>';
      html += '</div>';
      if (cl.top && cl.top.length > 0) {
        var cleanTop = cl.top.filter(function(t){ return t.indexOf('[Email') === -1 && t.indexOf('Originalpaper') === -1 && t.indexOf('OriginalPaper') === -1; });
        if (cleanTop.length > 0) html += '<div style="font-size:.68rem;color:var(--muted);margin-top:4px">Top: ' + cleanTop.join(', ') + '</div>';
      }
      html += '</div>';
    });
    html += '</div>';
  }

  // Field domination table (p10)
  if (p10.fields && p10.fields.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:24px">Field Domination</div>';
    html += '<div class="gk-section-sub">Which institutions dominate editorial boards in each field? HHI measures concentration (lower = more competitive).</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Field</th><th>HHI</th><th>Top 3 Share</th><th>Top Institution</th><th>Journals</th></tr></thead><tbody>';
    p10.fields.filter(function(f){ return (f.top_inst||'').indexOf('[Email') === -1 && (f.top_inst||'') !== 'Originalpaper' && (f.top_inst||'') !== 'OriginalPaper'; }).slice(0, 15).forEach(function(f) {
      var hhiColor = f.hhi > 0.05 ? 'color:var(--rust);font-weight:600' : f.hhi < 0.02 ? 'color:var(--sage)' : '';
      html += '<tr>';
      html += '<td>' + (f.field || '') + '</td>';
      html += '<td data-v="' + f.hhi + '" style="' + hhiColor + '">' + f.hhi.toFixed(4) + '</td>';
      html += '<td data-v="' + (f.top3 || 0) + '">' + ((f.top3 || 0) * 100).toFixed(1) + '%</td>';
      html += '<td>' + (f.top_inst || '\u2014') + '</td>';
      html += '<td data-v="' + (f.n_journals || 0) + '">' + (f.n_journals || 0) + '</td>';
      html += '</tr>';
    });
    html += '</tbody></table></div>';
  }

  html += '<div class="gk-finding" style="margin-top:16px;background:var(--rust-faint);border-color:var(--rust-light)">';
  html += '<div class="gk-finding-title" style="color:var(--rust)">ECR Implication</div>';
  html += '<div class="gk-finding-body">Some schools build editorial empires spanning dozens of journals; most don\u2019t. Identify which cluster your institution belongs to \u2014 it shapes what board seats are realistic targets.</div></div>';

  html += '</div>'; // end empires panel

  // ══════════════════════════════════════════════════
  // PANEL 7: Scholar Anomalies (Probes 7, 8, 11)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-scholars">';

  var r2Pct = p7.r2 ? (p7.r2 * 100).toFixed(1) : '?';
  var netPct = p7.r2 ? (100 - p7.r2 * 100).toFixed(1) : '?';
  html += '<div class="gk-finding"><div class="gk-finding-title">Credentials explain only ' + r2Pct + '% of board access. The other ' + netPct + '% = network position.</div>';
  html += '<div class="gk-finding-body">OLS regression of journal count on h-index and institution tier yields R\u00b2 = ' + (p7.r2 || '?') + '. Scholars with many more (or fewer) boards than predicted reveal who benefits from network effects vs. who is structurally excluded despite strong credentials.</div></div>';

  // Decile comparison cards
  if (p7.deciles) {
    var top10 = p7.deciles.top10 || {};
    var bot10 = p7.deciles.bot10 || {};
    html += '<div class="gk-section-head">Top vs Bottom Decile</div>';
    html += '<div class="gk-section-sub">Comparing the 10% with the most board seats to the 10% with the fewest (among scholars with h-index data).</div>';
    html += '<div style="display:flex;gap:16px;flex-wrap:wrap">';

    html += '<div class="gk-mover-card" style="flex:1;min-width:200px;border-top:3px solid var(--sage)">';
    html += '<div class="gk-mover-type">Top 10% (' + (top10.n || '?') + ' scholars)</div>';
    html += '<div class="gk-mover-val">' + (top10.mean_journals || '?') + '</div>';
    html += '<div class="gk-mover-sub">mean journals</div>';
    html += '<div style="margin-top:8px;font-size:.72rem;color:var(--charcoal)">';
    html += 'Mean h-index: ' + (top10.mean_h || '?') + '<br>';
    html += 'Elite institution: ' + ((top10.pct_elite || 0) * 100).toFixed(0) + '%';
    html += '</div></div>';

    html += '<div class="gk-mover-card" style="flex:1;min-width:200px;border-top:3px solid var(--rust)">';
    html += '<div class="gk-mover-type">Bottom 10% (' + (bot10.n || '?') + ' scholars)</div>';
    html += '<div class="gk-mover-val">' + (bot10.mean_journals || '?') + '</div>';
    html += '<div class="gk-mover-sub">mean journals</div>';
    html += '<div style="margin-top:8px;font-size:.72rem;color:var(--charcoal)">';
    html += 'Mean h-index: ' + (bot10.mean_h || '?') + '<br>';
    html += 'Elite institution: ' + ((bot10.pct_elite || 0) * 100).toFixed(0) + '%';
    html += '</div></div>';

    html += '</div>';
  }

  // Underdogs table (above predicted)
  if (p7.above && p7.above.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:20px">Underdogs: More Access Than Predicted</div>';
    html += '<div class="gk-section-sub">Scholars serving on far more boards than their h-index and institution tier would predict (positive residual).</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Scholar</th><th>Institution</th><th>Tier</th><th>h-index</th><th>Journals</th><th>Residual</th></tr></thead><tbody>';
    p7.above.forEach(function(s) {
      html += '<tr><td>' + escHtml(s.n) + '</td>';
      html += '<td>' + escHtml(s.i || '\u2014') + '</td>';
      html += '<td>' + (s.t || '\u2014') + '</td>';
      html += '<td class="mono">' + (s.h || 0) + '</td>';
      html += '<td class="mono">' + (s.j || 0) + '</td>';
      html += '<td class="mono" style="color:var(--up)">+' + (s.r || 0).toFixed(1) + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // Overlooked table (below predicted)
  if (p7.below && p7.below.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:20px">Overlooked: Less Access Than Predicted</div>';
    html += '<div class="gk-section-sub">High-credential scholars with fewer board seats than expected (negative residual).</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Scholar</th><th>Institution</th><th>Tier</th><th>h-index</th><th>Journals</th><th>Residual</th></tr></thead><tbody>';
    p7.below.forEach(function(s) {
      html += '<tr><td>' + escHtml(s.n) + '</td>';
      html += '<td>' + escHtml(s.i || '\u2014') + '</td>';
      html += '<td>' + (s.t || '\u2014') + '</td>';
      html += '<td class="mono">' + (s.h || 0) + '</td>';
      html += '<td class="mono">' + (s.j || 0) + '</td>';
      html += '<td class="mono" style="color:var(--down)">' + (s.r || 0).toFixed(1) + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // Career heatmap (p08)
  if (p8.heatmap) {
    html += '<div class="gk-section-head" style="margin-top:24px">Career Stage \u00d7 Institution Type</div>';
    html += '<div class="gk-section-sub">Mean board score by career stage and institution tier. Higher = more/better board seats.</div>';
    var stages = ['early','mid','senior','emeritus'];
    var stageLabels = {'early':'Early Career','mid':'Mid Career','senior':'Senior','emeritus':'Emeritus'};
    html += '<div style="display:grid;grid-template-columns:100px repeat(4,1fr);gap:2px;max-width:500px">';
    html += '<div></div>';
    stages.forEach(function(s){ html += '<div style="font-family:var(--font-mono);font-size:.64rem;color:var(--muted);text-align:center;padding:4px">' + stageLabels[s] + '</div>'; });
    ['elite','other'].forEach(function(instType) {
      html += '<div style="font-family:var(--font-mono);font-size:.68rem;color:var(--charcoal);padding:4px;font-weight:600">' + (instType === 'elite' ? 'Elite' : 'Other') + '</div>';
      stages.forEach(function(s) {
        var val = (p8.heatmap[s] || {})[instType];
        if (val !== undefined) {
          var intensity = Math.min((val - 3) / 3, 1);
          var bg = instType === 'elite' ? 'rgba(166,93,63,' + (0.15 + intensity * 0.35) + ')' : 'rgba(90,114,71,' + (0.1 + intensity * 0.3) + ')';
          html += '<div style="text-align:center;padding:8px 4px;font-family:var(--font-mono);font-size:.78rem;font-weight:600;background:' + bg + ';border-radius:4px">' + val.toFixed(1) + '</div>';
        } else {
          html += '<div style="text-align:center;padding:8px 4px;color:var(--muted)">\u2014</div>';
        }
      });
    });
    html += '</div>';
  }

  // Prestige persistence (p08)
  html += '<div class="gk-finding" style="margin-top:16px;background:rgba(61,107,138,.06);border-color:rgba(61,107,138,.2)">';
  html += '<div class="gk-finding-title" style="color:var(--ocean)">Prestige Persistence</div>';
  html += '<div class="gk-finding-body">A* retention among downward movers: <strong>' + ((p8.down_astar_rate || 0) * 100).toFixed(0) + '%</strong> still serve on A* boards after leaving elite institutions. Prestige is a one-way ratchet \u2014 once earned, board access persists even after institutional downgrade.</div></div>';

  // US stint premium (p11)
  if (usStint.n_intl) {
    html += '<div class="gk-finding" style="margin-top:12px;background:rgba(90,114,71,.06);border-color:rgba(90,114,71,.2)">';
    html += '<div class="gk-finding-title" style="color:var(--sage)">US Stint Premium</div>';
    html += '<div class="gk-finding-body">Among ' + usStint.n_intl.toLocaleString() + ' non-US scholars, those with a US institutional stint reach A* boards at <strong>' + ((usStint.astar_with || 0) * 100).toFixed(0) + '%</strong> vs <strong>' + ((usStint.astar_without || 0) * 100).toFixed(0) + '%</strong> without. A US affiliation adds +' + usGap + 'pp to A* access \u2014 even temporarily.</div></div>';
  }

  html += '<div class="gk-finding" style="margin-top:16px;background:var(--rust-faint);border-color:var(--rust-light)">';
  html += '<div class="gk-finding-title" style="color:var(--rust)">ECR Implication</div>';
  html += '<div class="gk-finding-body">Move institutions strategically. Get your first board seat early \u2014 career stage matters, and prestige persists even if you move down later. A US stint, even temporary, significantly boosts access.</div></div>';

  // --- Gender & Entry Bar (from paper3) ---
  var p3d = P.paper3 || null;
  if (p3d) {
    var a3h = p3d.a3_higher_bar || {};
    if (a3h.ols) {
      html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">Gender & Entry Bar</div>';
      html += '<div class="gk-finding-body">';
      var raw = a3h.raw || {};
      html += 'Women on editorial boards have a mean h-index of <strong>' + (raw.female_mean || '?') + '</strong> vs <strong>' + (raw.male_mean || '?') + '</strong> for men (n=' + (raw.n_female || '?') + ' women, ' + (raw.n_male || '?') + ' men). ';
      html += 'After controlling for tier and field: \u03b2=' + a3h.ols.female_coef + ' (p=' + a3h.ols.female_p + '). ';
      html += '<em>' + (a3h.ols.interpretation || '') + '</em>.</div></div>';
    }
  }

  // --- PhD Pedigree (from paper5) ---
  var p5d = P.paper5 || null;
  if (p5d) {
    var a1tp = p5d.a1_top_programs || {};
    if (a1tp.top30 && a1tp.top30.length > 0) {
      html += '<div class="gk-section-head" style="margin-top:24px">PhD Pedigree: Top Gatekeeper Factories</div>';
      html += '<div class="gk-section-sub">PhD programs producing the most editorial board members</div>';
      html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>#</th><th>PhD Program</th><th>Board Members</th><th>% A*</th><th>Mean h</th></tr></thead><tbody>';
      a1tp.top30.slice(0, 15).forEach(function(p, idx) {
        html += '<tr><td>' + (idx+1) + '</td><td>' + p.institution + '</td>';
        html += '<td class="mono" data-v="' + p.n + '">' + p.n + '</td>';
        html += '<td class="mono" data-v="' + p.pct_astar + '">' + (p.pct_astar*100).toFixed(0) + '%</td>';
        html += '<td class="mono" data-v="' + (p.mean_h||0) + '">' + (p.mean_h || '\u2014') + '</td></tr>';
      });
      html += '</tbody></table></div>';
    }

    var a3m = p5d.a3_mediation || {};
    if (a3m.pct_mediated != null) {
      html += '<div style="font-size:.78rem;color:var(--stone);margin-top:8px">Mediation: <strong>' + a3m.pct_mediated + '%</strong> of the PhD pedigree effect is mediated through current institution placement (bootstrap 95% CI: [' + a3m.bootstrap_ci[0] + ', ' + a3m.bootstrap_ci[1] + ']).</div>';
    }
  }

  html += '</div>'; // end scholars panel

  // ══════════════════════════════════════════════════
  // PANEL 8: Network Topology (Probes 9, 10)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-topology">';

  var pctIsolated = p9.n_journals ? ((p9.n_isolated || 0) / p9.n_journals * 100).toFixed(1) : '?';
  html += '<div class="gk-finding"><div class="gk-finding-title">' + pctIsolated + '% of journals are editorially isolated at the N=3 threshold</div>';
  html += '<div class="gk-finding-body">The editorial board overlap network connects ' + (p9.n_journals || '?') + ' journals via ' + (p9.n_edges || '?').toLocaleString() + ' shared-editor links (requiring 3+ shared members). ' + (p9.n_isolated || '?') + ' journals share no editors with any other journal \u2014 they operate as editorial islands.</div></div>';

  // Network stats cards
  html += '<div class="gk-mover-grid">';
  html += '<div class="gk-mover-card" style="border-top:3px solid var(--ocean)">';
  html += '<div class="gk-mover-type">Journals</div>';
  html += '<div class="gk-mover-val">' + (p9.n_journals || '?') + '</div>';
  html += '<div class="gk-mover-sub">in network</div></div>';
  html += '<div class="gk-mover-card" style="border-top:3px solid var(--sage)">';
  html += '<div class="gk-mover-type">Edges</div>';
  html += '<div class="gk-mover-val">' + (p9.n_edges || '?').toLocaleString() + '</div>';
  html += '<div class="gk-mover-sub">shared-editor links</div></div>';
  html += '<div class="gk-mover-card" style="border-top:3px solid var(--rust)">';
  html += '<div class="gk-mover-type">Isolated</div>';
  html += '<div class="gk-mover-val">' + (p9.n_isolated || '?') + '</div>';
  html += '<div class="gk-mover-sub">' + pctIsolated + '% of journals</div></div>';
  html += '</div>';

  // Connected journals table
  if (p9.top_connected && p9.top_connected.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:20px">Most Connected Journals</div>';
    html += '<div class="gk-section-sub">Journals sharing editors with the most other journals (highest degree centrality).</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Journal</th><th>Degree</th><th>ABDC</th></tr></thead><tbody>';
    p9.top_connected.forEach(function(j) {
      html += '<tr><td class="jlink" onclick="showJournalCard(ALL.find(function(jj){return jj.t===\'' + (j.j || '').replace(/'/g,"\\'") + '\'}))">' + escHtml(j.j || '') + '</td>';
      html += '<td data-v="' + (j.deg || 0) + '" class="mono">' + (j.deg || 0) + '</td>';
      html += '<td>' + tierTag(j.r || '') + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // Bridge scholars table
  if (p9.top_bridges && p9.top_bridges.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:20px">Field-Spanning Bridges</div>';
    html += '<div class="gk-section-sub">Fields whose shared editors bridge the most journal pairs \u2014 connectors across editorial silos.</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Field</th><th>Bridged Pairs</th><th>Journals</th></tr></thead><tbody>';
    p9.top_bridges.filter(function(b){ return (b.pairs||0) <= 200; }).forEach(function(b) {
      html += '<tr><td>' + escHtml(b.n || '') + '</td>';
      html += '<td data-v="' + (b.pairs || 0) + '" class="mono">' + (b.pairs || 0) + '</td>';
      html += '<td data-v="' + (b.nj || 0) + '" class="mono">' + (b.nj || 0) + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  html += '<div class="gk-finding" style="margin-top:16px;background:var(--rust-faint);border-color:var(--rust-light)">';
  html += '<div class="gk-finding-title" style="color:var(--rust)">ECR Implication</div>';
  html += '<div class="gk-finding-body">Target connected journals \u2014 they\u2019re rising and have more entry points. Highly connected journals share editors across many boards, meaning one relationship can unlock multiple opportunities. Isolated journals require dedicated networking with limited spillover.</div></div>';

  html += '</div>'; // end topology panel

  // ══════════════════════════════════════════════════
  // PANEL 9: Temporal Dynamics (Probes 12, 13, 14)
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-temporal">';

  // --- Section A: Career Pipeline ---
  html += '<div class="gk-finding"><div class="gk-finding-title">How long does it take to reach the top?</div>';
  html += '<div class="gk-finding-body">Years from PhD to current editorial board seat, by ABDC tier. One-way ANOVA F = ' + (p12.pipeline_anova_f || '?') + ' (p ' + (p12.pipeline_anova_p < 0.001 ? '< 0.001' : '= ' + (p12.pipeline_anova_p || '?')) + '). Tier matters: the path to an A* board seat takes about 17 years from PhD, but B-tier journals recruit later-career scholars (18yr) \u2014 they are not stepping stones staffed by junior academics.</div></div>';

  if (p12.pipeline && p12.pipeline.length > 0) {
    html += '<div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px">';
    var pipeColors = {'A*': 'var(--rust)', 'A': 'var(--ocean)', 'B': 'var(--sage)', 'C': 'var(--charcoal)'};
    p12.pipeline.forEach(function(pp) {
      html += '<div style="flex:1;min-width:140px;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:16px;text-align:center">';
      html += '<div style="font-family:var(--font-display);font-size:.85rem;font-weight:600;color:' + (pipeColors[pp.tier] || 'var(--ink)') + '">' + pp.tier + '</div>';
      html += '<div style="font-size:1.8rem;font-weight:700;color:var(--ink);margin:4px 0">' + pp.median_yrs + '</div>';
      html += '<div style="font-size:.75rem;color:var(--charcoal)">median years</div>';
      html += '<div style="font-size:.72rem;color:var(--stone);margin-top:4px">IQR: ' + pp.iqr[0] + '\u2013' + pp.iqr[1] + ' yr &middot; n=' + pp.n.toLocaleString() + '</div>';
      html += '</div>';
    });
    html += '</div>';
  }

  html += '<div class="gk-finding" style="background:var(--rust-faint);border-color:var(--rust-light)">';
  html += '<div class="gk-finding-title" style="color:var(--rust)">ECR Implication</div>';
  html += '<div class="gk-finding-body">Expect ~17 years from PhD to an A* board seat. B-tier journals take slightly longer (18yr) \u2014 they recruit later-career scholars, not less-qualified ones. The pipeline is long but predictable.</div></div>';

  // --- Section B: Are old-guard boards declining? ---
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">Are old-guard boards declining?</div>';
  var pd12 = p12.phd_decay || {};
  html += '<div class="gk-finding-body">Two PhD-era signals reach statistical significance across ' + (pd12.n || '?') + ' journals:<br>';
  html += '<strong>PhD generational spread \u2192 SJR decline:</strong> r = ' + (pd12.phd_std_r || '?') + ' (p = ' + (pd12.phd_std_p || '?') + '). Journals with wide generational gaps on their boards are losing ground.<br>';
  html += '<strong>Share of pre-2000 PhDs \u2192 SJR decline:</strong> r = ' + (pd12.pct_old_r || '?') + ' (p = ' + (pd12.pct_old_p || '?') + '). Higher share of old-guard PhDs correlates with falling impact.</div></div>';

  // Vintage-by-tier correlation cards
  if (p12.vintage_by_tier && p12.vintage_by_tier.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:16px">Board Vintage \u2192 SJR Trajectory, by Tier</div>';
    html += '<div class="gk-section-sub">Correlation between median PhD year (board "vintage") and SJR trend slope, within each ABDC tier.</div>';
    html += '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px">';
    p12.vintage_by_tier.forEach(function(vt) {
      var sig = vt.p !== null && vt.p < 0.05;
      var borderColor = sig ? 'var(--sage)' : 'var(--dust)';
      var note = '';
      if (vt.tier === 'A*') note = 'Elite journals insulated';
      else if (vt.tier === 'A' && vt.p && vt.p < 0.10) note = 'Fresher boards trending up';
      else if (vt.tier === 'C' && sig) note = 'Strong signal at lower tiers';
      html += '<div style="flex:1;min-width:130px;background:var(--warm-white);border:1px solid ' + borderColor + ';border-radius:var(--radius-lg);padding:14px;text-align:center' + (sig ? ';border-width:2px' : '') + '">';
      html += '<div style="font-family:var(--font-display);font-size:.85rem;font-weight:600">' + vt.tier + '</div>';
      html += '<div style="font-size:1.2rem;font-weight:700;color:var(--ink);margin:4px 0">r = ' + (vt.r !== null ? vt.r : '\u2014') + '</div>';
      html += '<div style="font-size:.72rem;color:var(--stone)">p = ' + (vt.p !== null ? vt.p : '\u2014') + ' &middot; n=' + vt.n + '</div>';
      if (note) html += '<div style="font-size:.7rem;color:var(--sage);margin-top:4px;font-style:italic">' + note + '</div>';
      html += '</div>';
    });
    html += '</div>';
  }

  // --- Section C: The Gatekeeper Myth ---
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">The gatekeeper myth: multi-board editors are NOT an entrenched old guard</div>';
  html += '<div class="gk-finding-body">Scholars serving on 5+ journal boards (' + (p13.n_gatekeepers || '?') + ' individuals) have a <strong>median PhD year of ' + (p13.gk_phd_median || '?') + '</strong>, compared to ' + (p13.sg_phd_median || '?') + ' for single-journal editors (p = ' + (p13.phd_p || '?') + '). ';
  html += 'The system selects for productivity and visibility, not seniority \u2014 gatekeepers are prolific mid-career scholars, not emeritus holdovers.</div></div>';

  // Decade distribution chart
  if (p13.decade_dist) {
    html += '<div class="gk-section-head" style="margin-top:16px">PhD Decade Distribution: Gatekeepers vs. Single-Journal Editors</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Decade</th><th>Gatekeepers (5+ boards)</th><th>Single-Journal</th><th>Gap</th></tr></thead><tbody>';
    var decades = ['1980s', '1990s', '2000s', '2010s', '2020s'];
    decades.forEach(function(d) {
      var dd = p13.decade_dist[d] || {};
      var gkPct = (dd.gk * 100).toFixed(1);
      var sgPct = (dd.sg * 100).toFixed(1);
      var gap = ((dd.gk - dd.sg) * 100).toFixed(1);
      var highlight = Math.abs(dd.gk - dd.sg) > 0.05;
      html += '<tr' + (highlight ? ' style="font-weight:600"' : '') + '>';
      html += '<td>' + d + '</td>';
      html += '<td class="mono">' + gkPct + '%</td>';
      html += '<td class="mono">' + sgPct + '%</td>';
      html += '<td class="mono" style="color:' + (parseFloat(gap) > 0 ? 'var(--sage)' : parseFloat(gap) < 0 ? 'var(--rust)' : 'var(--stone)') + '">' + (parseFloat(gap) > 0 ? '+' : '') + gap + 'pp</td>';
      html += '</tr>';
    });
    html += '</tbody></table></div>';
  }

  html += '<div class="gk-finding" style="margin-top:12px;background:var(--rust-faint);border-color:var(--rust-light)">';
  html += '<div class="gk-finding-title" style="color:var(--rust)">Why This Null Matters</div>';
  html += '<div class="gk-finding-body">The entrenchment narrative \u2014 that a small cohort of aging professors controls journal access \u2014 is not supported. Gatekeepers over-index on 2000s PhDs, suggesting the system rewards a specific career window: senior enough for visibility, active enough for productivity. This is a meritocratic filter, not a gerontocracy.</div></div>';

  // --- Section D: Institutional Editorial Pipelines ---
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">Which institutions are building editorial pipelines?</div>';
  html += '<div class="gk-finding-body">Institutions with 20+ board members, ranked by share of members whose careers started post-2015. Some actively place recent hires onto editorial boards; others rely on legacy connections from decades ago.</div></div>';

  if (p14.freshest && p14.stalest) {
    html += '<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px">';

    // Freshest column
    html += '<div>';
    html += '<div class="gk-section-head" style="color:var(--sage)">Freshest Pipelines</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Institution</th><th>Post-2015</th><th>n</th></tr></thead><tbody>';
    p14.freshest.forEach(function(inst) {
      html += '<tr><td>' + escHtml(inst.inst) + '</td>';
      html += '<td class="mono" data-v="' + inst.fresh + '">' + (inst.fresh * 100).toFixed(0) + '%</td>';
      html += '<td class="mono">' + inst.n + '</td></tr>';
    });
    html += '</tbody></table></div></div>';

    // Stalest column
    html += '<div>';
    html += '<div class="gk-section-head" style="color:var(--rust)">Legacy Pipelines</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Institution</th><th>Post-2015</th><th>Pre-2005</th></tr></thead><tbody>';
    p14.stalest.forEach(function(inst) {
      html += '<tr><td>' + escHtml(inst.inst) + '</td>';
      html += '<td class="mono" data-v="' + inst.fresh + '">' + (inst.fresh * 100).toFixed(0) + '%</td>';
      html += '<td class="mono" data-v="' + inst.old + '">' + (inst.old * 100).toFixed(0) + '%</td></tr>';
    });
    html += '</tbody></table></div></div>';

    html += '</div>'; // end grid
  }

  // --- Section E: Career Pathway Types (from paper4) ---
  var p4d = P.paper4 || null;
  if (p4d) {
    var clust = p4d.clustering || {};
    var profiles = p4d.a1_profiles || [];
    html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">Career Pathway Types</div>';
    html += '<div class="gk-finding-body">K-means clustering of ' + (p4d.sample ? p4d.sample.n_members || '?' : '?') + ' members with 3+ career positions reveals ' + (clust.best_k || '?') + ' distinct pathways (silhouette = ' + (clust.silhouette || '?') + '). Career type has a weak effect on board tier \u2014 h-index dominates placement.</div></div>';

    if (profiles.length > 0) {
      html += '<div class="gk-section-head">Cluster Profiles</div>';
      var clustColors = ['var(--rust)','var(--ocean)','var(--sage)','var(--dust)','#8B4513','#4682B4','#2E8B57','#DAA520'];
      html += '<div class="gk-mover-grid">';
      profiles.forEach(function(pr, idx) {
        var c = pr.centroids || {};
        html += '<div class="gk-mover-card" style="border-top:3px solid ' + (clustColors[idx % clustColors.length]) + '">';
        html += '<div class="gk-mover-type">' + (pr.label || 'Cluster ' + pr.cluster) + '</div>';
        html += '<div class="gk-mover-val">' + pr.n + '</div>';
        html += '<div class="gk-mover-sub">members</div>';
        html += '<div style="margin-top:8px;font-size:.73rem;line-height:1.6">';
        html += 'Span: ' + (c.career_span != null ? c.career_span.toFixed(0) + 'yr' : '\u2014') + '<br>';
        html += 'Elite: ' + (c.pct_elite != null ? (c.pct_elite*100).toFixed(0) + '%' : '\u2014') + '<br>';
        html += 'Countries: ' + (c.n_countries != null ? c.n_countries.toFixed(1) : '\u2014');
        html += '</div></div>';
      });
      html += '</div>';
    }

    var a2ct = p4d.a2_cluster_tier || {};
    if (a2ct.coefficients && a2ct.coefficients.length > 0) {
      html += '<div style="font-size:.78rem;color:var(--stone);margin-top:8px">Cluster \u2192 tier: pseudo R\u00b2 = ' + (a2ct.pseudo_r2 || a2ct.r2 || '?') + ' (n=' + (a2ct.n || '?') + '). h-index is the dominant predictor; career pathway type adds modest incremental value.</div>';
    }
  }

  html += '</div>'; // end temporal panel

  // ══════════════════════════════════════════════════
  // PANEL 10: Paper — Board Composition & Journal Trajectories
  // ══════════════════════════════════════════════════
  html += '<div class="gk-panel" id="gk-paper">';

  if (!paper || !paper.sample) {
    html += '<div class="gk-finding"><div class="gk-finding-body">Paper analysis data not available. Run paper_analyses.py first, then rebuild probes.</div></div>';
  } else {

  var a1 = paper.a1_upgraded_vs_stable || {};
  var a2 = paper.a2_trajectory_regression || {};
  var a3 = paper.a3_network_contagion || {};
  var a4 = paper.a4_topic_congruence || {};
  var a5 = paper.a5_robustness || {};
  var a6 = paper.a6_role_hierarchy || {};
  var a7 = paper.a7_multiboard_decomposition || {};
  var a8 = paper.a8_freshness_mobility || {};
  var a9 = paper.a9_propensity_matching || {};
  var smpl = paper.sample || {};

  // Paper title and abstract-level framing
  html += '<div style="background:linear-gradient(135deg,var(--ink) 0%,#2c1810 100%);color:var(--cream);border-radius:var(--radius-lg);padding:24px 28px;margin-bottom:20px">';
  html += '<div style="font-family:var(--font-display);font-size:1.15rem;font-weight:700;margin-bottom:8px">Who Shapes the Rising Journal?</div>';
  html += '<div style="font-size:.82rem;opacity:.85;line-height:1.6;font-style:italic">Editorial board composition as a leading indicator of journal quality trajectories in business and management</div>';
  html += '<div style="font-size:.75rem;opacity:.65;margin-top:10px">Sample: ' + (smpl.n_journals || '?') + ' journals \u00b7 ' + (smpl.n_upgraded || '?') + ' upgraded \u00b7 ' + (smpl.n_stable || '?') + ' stable \u00b7 ' + (smpl.n_fields || '?') + ' FoR fields \u00b7 ABDC 2019\u21922025 transitions</div>';
  html += '</div>';

  // ── Analysis 1: Upgraded vs Stable ──
  html += '<div class="gk-finding"><div class="gk-finding-title">1. What distinguishes journals that get upgraded?</div>';
  html += '<div class="gk-finding-body">Upgraded journals (ABDC rating increase 2019\u21922025) differ from stable journals in <strong>geographic diversity</strong> and <strong>elite representation</strong>, not board age or size.</div></div>';

  if (a1.comparisons && a1.comparisons.length > 0) {
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Feature</th><th>Upgraded (med)</th><th>Stable (med)</th><th>p-value</th><th>Sig</th></tr></thead><tbody>';
    a1.comparisons.forEach(function(c) {
      var sig = c.p_value < 0.01 ? '***' : (c.p_value < 0.05 ? '**' : (c.p_value < 0.10 ? '*' : ''));
      var rowStyle = c.significant ? ' style="font-weight:600;background:var(--sage-faint,rgba(107,142,35,0.06))"' : '';
      html += '<tr' + rowStyle + '>';
      html += '<td>' + c.feature.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono" data-v="' + c.upgraded_med + '">' + c.upgraded_med + '</td>';
      html += '<td class="mono" data-v="' + c.stable_med + '">' + c.stable_med + '</td>';
      html += '<td class="mono" data-v="' + c.p_value + '">' + c.p_value.toFixed(4) + '</td>';
      html += '<td>' + sig + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // Logit summary
  var logitFE = a1.logit_with_field_fe;
  var logitNoFE = a1.logit_without_field_fe;
  if (logitFE || logitNoFE) {
    html += '<div class="gk-mover-grid" style="margin-top:12px">';
    if (logitFE) {
      html += '<div class="gk-mover-card" style="border-top:3px solid var(--ocean)">';
      html += '<div class="gk-mover-type">Logit + Field FE</div>';
      html += '<div class="gk-mover-val">R\u00b2 = ' + (logitFE.pseudo_r2 || '?') + '</div>';
      html += '<div class="gk-mover-sub">' + (logitFE.method || 'MLE') + ', n=' + (logitFE.n || '?') + '</div></div>';
    }
    if (logitNoFE) {
      html += '<div class="gk-mover-card" style="border-top:3px solid var(--dust)">';
      html += '<div class="gk-mover-type">Logit (no FE)</div>';
      html += '<div class="gk-mover-val">R\u00b2 = ' + (logitNoFE.pseudo_r2 || '?') + '</div>';
      html += '<div class="gk-mover-sub">MLE, n=' + (logitFE ? logitFE.n : '?') + '</div></div>';
    }
    html += '</div>';
  }

  // ── Analysis 2: SJR Trajectory Regression ──
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">2. Board composition \u2192 SJR trajectory (OLS with progressive controls)</div>';
  html += '<div class="gk-finding-body">Five nested models: base \u2192 +field FE \u2192 +tier FE \u2192 +publisher type \u2192 +gender & PhD pedigree. <strong>Field FE</strong> triples explained variance. Within fields, <strong>multi-board share</strong> and <strong>institutional concentration</strong> remain the dominant board-level predictors across all specifications.</div></div>';

  // Model comparison cards (5 models)
  if (a2.models) {
    html += '<div class="gk-mover-grid">';
    var modelLabels = {'base': 'M1: Base', 'field_fe': 'M2: +Field FE', 'field_tier_fe': 'M3: +Tier FE', 'publisher_fe': 'M4: +Publisher FE', 'full': 'M5: +Gender+PhD'};
    var modelColors = {'base': 'var(--dust)', 'field_fe': 'var(--ocean)', 'field_tier_fe': 'var(--sage)', 'publisher_fe': 'var(--rust)', 'full': '#4682B4'};
    ['base', 'field_fe', 'field_tier_fe', 'publisher_fe', 'full'].forEach(function(mk) {
      var mod = a2.models[mk];
      if (!mod) return;
      html += '<div class="gk-mover-card" style="border-top:3px solid ' + modelColors[mk] + '">';
      html += '<div class="gk-mover-type">' + modelLabels[mk] + '</div>';
      html += '<div class="gk-mover-val">R\u00b2 = ' + mod.r2 + '</div>';
      html += '<div class="gk-mover-sub">Adj R\u00b2 = ' + mod.adj_r2 + ' \u00b7 n=' + mod.n + '</div></div>';
    });
    html += '</div>';
    html += '<div style="font-size:.76rem;color:var(--stone);margin-top:6px;font-style:italic">Publisher type, gender composition, and PhD pedigree tested as additional controls in M4\u2013M5 \u2014 main findings robust.</div>';
  }

  // Full model coefficients table
  var fullMod = a2.models ? (a2.models.full || a2.models.field_tier_fe) : null;
  if (fullMod && fullMod.coefficients) {
    html += '<div class="gk-section-head" style="margin-top:16px">Model 5 Coefficients (standardized)</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Variable</th><th>\u03b2</th><th>SE</th><th>p</th><th>Sig</th></tr></thead><tbody>';
    fullMod.coefficients.forEach(function(c) {
      var sig = c.p < 0.01 ? '***' : (c.p < 0.05 ? '**' : (c.p < 0.10 ? '*' : ''));
      var rowStyle = c.p < 0.05 ? ' style="font-weight:600;background:var(--sage-faint,rgba(107,142,35,0.06))"' : '';
      html += '<tr' + rowStyle + '><td>' + c.feature.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono" data-v="' + c.coef + '">' + c.coef.toFixed(4) + '</td>';
      html += '<td class="mono">' + c.se.toFixed(4) + '</td>';
      html += '<td class="mono" data-v="' + c.p + '">' + c.p.toFixed(4) + '</td>';
      html += '<td>' + sig + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // Shapley decomposition
  if (a2.shapley && a2.shapley.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:16px">Shapley R\u00b2 Decomposition</div>';
    html += '<div class="gk-section-sub">Marginal contribution of each variable to explained variance. Multi-board share dominates.</div>';
    var maxDr2 = Math.max.apply(null, a2.shapley.map(function(s){ return s.delta_r2; }));
    html += '<div style="display:flex;flex-direction:column;gap:6px;margin-bottom:16px">';
    a2.shapley.forEach(function(s) {
      var pct = maxDr2 > 0 ? (s.delta_r2 / maxDr2 * 100) : 0;
      html += '<div style="display:flex;align-items:center;gap:10px">';
      html += '<div style="width:140px;font-size:.78rem;text-align:right;color:var(--charcoal)">' + s.feature.replace(/_/g, ' ') + '</div>';
      html += '<div style="flex:1;background:var(--dust);border-radius:3px;height:18px;overflow:hidden">';
      html += '<div style="width:' + pct + '%;background:var(--ocean);height:100%;border-radius:3px;min-width:2px"></div></div>';
      html += '<div class="mono" style="width:65px;font-size:.72rem;color:var(--stone)">' + s.delta_r2.toFixed(5) + '</div>';
      html += '</div>';
    });
    html += '</div>';
  }

  // Within-tier results
  if (a2.within_tier && a2.within_tier.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:16px">Within-Tier Regressions</div>';
    html += '<div class="gk-section-sub">What predicts trajectory differs by tier \u2014 network centrality at A*, institutional diversity at A, geographic breadth at B.</div>';
    html += '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px">';
    a2.within_tier.forEach(function(wt) {
      html += '<div style="flex:1;min-width:200px;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:14px">';
      html += '<div style="font-family:var(--font-display);font-size:.9rem;font-weight:600;margin-bottom:6px">' + wt.tier + ' <span style="font-weight:400;color:var(--stone)">(n=' + wt.n + ', R\u00b2=' + wt.r2 + ')</span></div>';
      if (wt.coefficients) {
        wt.coefficients.forEach(function(c) {
          if (c.p > 0.10) return;
          var sig = c.p < 0.01 ? '***' : (c.p < 0.05 ? '**' : '*');
          html += '<div style="font-size:.75rem;color:var(--ink);margin-bottom:2px"><span class="mono">' + c.feature.replace(/_/g, ' ') + '</span>: \u03b2=' + c.coef.toFixed(3) + ' ' + sig + '</div>';
        });
      }
      html += '</div>';
    });
    html += '</div>';
  }

  // ── Analysis 3: Network Contagion ──
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">3. Network contagion: do connected journals move together?</div>';
  html += '<div class="gk-finding-body">';
  if (a3.bivariate_r) {
    html += 'Journals sharing 3+ editorial board members show correlated SJR trajectories (r=' + a3.bivariate_r + ', p=' + a3.bivariate_p + '). ';
    html += 'However, adding the spatial lag to a controlled model yields \u0394R\u00b2=' + a3.delta_r2 + ' (p=' + a3.lag_p + ') \u2014 the co-movement is largely explained by shared field and board composition, not the network connection itself.';
  }
  html += '</div></div>';

  html += '<div class="gk-mover-grid">';
  html += '<div class="gk-mover-card" style="border-top:3px solid var(--ocean)">';
  html += '<div class="gk-mover-type">Bivariate</div>';
  html += '<div class="gk-mover-val">r = ' + (a3.bivariate_r || '?') + '</div>';
  html += '<div class="gk-mover-sub">p = ' + (a3.bivariate_p || '?') + '</div></div>';
  html += '<div class="gk-mover-card" style="border-top:3px solid var(--sage)">';
  html += '<div class="gk-mover-type">With Controls</div>';
  html += '<div class="gk-mover-val">\u0394R\u00b2 = ' + (a3.delta_r2 || '?') + '</div>';
  html += '<div class="gk-mover-sub">p = ' + (a3.lag_p || '?') + '</div></div>';
  html += '<div class="gk-mover-card" style="border-top:3px solid var(--rust)">';
  html += '<div class="gk-mover-type">Network</div>';
  html += '<div class="gk-mover-val">' + (a3.n_edges || '?').toLocaleString() + ' edges</div>';
  html += '<div class="gk-mover-sub">' + (a3.n || '?') + ' journals with neighbors</div></div>';
  html += '</div>';

  // ── Analysis 4: Topic Congruence ──
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">4. Topic diversity: does research breadth on the board matter?</div>';
  html += '<div class="gk-finding-body">';
  if (a4.correlations) {
    html += 'Overall, topic diversity shows no significant relationship to SJR trajectory across ' + (a4.n_journals || '?') + ' journals. ';
    if (a4.within_tier) {
      var aTier = a4.within_tier.find(function(t){ return t.tier === 'A'; });
      if (aTier && aTier.p < 0.05) {
        html += 'Exception: within A-tier journals, higher topic concentration correlates with <em>declining</em> impact (r=' + aTier.r + ', p=' + aTier.p + ') \u2014 suggesting breadth helps aspirational journals.';
      }
    }
  }
  html += '</div></div>';

  if (a4.correlations) {
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Topic Measure</th><th>r vs SJR slope</th><th>p</th></tr></thead><tbody>';
    a4.correlations.forEach(function(c) {
      var sig = c.p < 0.05 ? '**' : (c.p < 0.10 ? '*' : '');
      html += '<tr><td>' + c.variable.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono">' + c.r + '</td>';
      html += '<td class="mono">' + c.p.toFixed(4) + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // ── Analysis 5: Robustness ──
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">5. Robustness: quantile regression, winsorization, subsample stability</div>';
  html += '<div class="gk-finding-body">Multi-board share is significant at Q25 (p=.013), Q50 (p=.064), and Q75 (p&lt;.001). Institutional HHI is significant at Q75 (p=.028) and under winsorization (p=.021). Results hold across tier exclusion subsamples.</div></div>';

  // Quantile summary cards
  if (a5.quantile) {
    html += '<div class="gk-section-head" style="margin-top:12px">Quantile Regression: Key Coefficients</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Variable</th><th>Q25 \u03b2</th><th>Q25 p</th><th>Q50 \u03b2</th><th>Q50 p</th><th>Q75 \u03b2</th><th>Q75 p</th></tr></thead><tbody>';
    var qFeats = ['multi_board', 'inst_hhi', 'geo_hhi', 'elite_share', 'board_size', 'mean_h', 'topic_density'];
    qFeats.forEach(function(feat) {
      var q25 = (a5.quantile.q25 || {})[feat] || {};
      var q50 = (a5.quantile.q50 || {})[feat] || {};
      var q75 = (a5.quantile.q75 || {})[feat] || {};
      var anySignificant = (q25.p < 0.05 || q50.p < 0.05 || q75.p < 0.05);
      html += '<tr' + (anySignificant ? ' style="font-weight:600"' : '') + '>';
      html += '<td>' + feat.replace(/_/g, ' ') + '</td>';
      [q25, q50, q75].forEach(function(q) {
        html += '<td class="mono">' + (q.coef != null ? q.coef.toFixed(4) : '\u2014') + '</td>';
        var pSig = q.p < 0.01 ? '***' : (q.p < 0.05 ? '**' : (q.p < 0.10 ? '*' : ''));
        html += '<td class="mono">' + (q.p != null ? q.p.toFixed(3) + pSig : '\u2014') + '</td>';
      });
      html += '</tr>';
    });
    html += '</tbody></table></div>';
  }

  // Subsample stability
  if (a5.subsample) {
    html += '<div class="gk-section-head" style="margin-top:12px">Subsample Stability (exclude one tier)</div>';
    html += '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px">';
    ['excl_A*', 'excl_A', 'excl_B', 'excl_C'].forEach(function(k) {
      var ss = a5.subsample[k];
      if (!ss) return;
      html += '<div style="flex:1;min-width:110px;background:var(--warm-white);border:1px solid var(--dust);border-radius:var(--radius-lg);padding:12px;text-align:center">';
      html += '<div style="font-size:.8rem;font-weight:600">' + k.replace('excl_', 'Drop ') + '</div>';
      html += '<div style="font-size:1.1rem;font-weight:700;margin:4px 0">R\u00b2 = ' + ss.r2 + '</div>';
      html += '<div style="font-size:.72rem;color:var(--stone)">n = ' + ss.n + '</div></div>';
    });
    html += '</div>';
  }

  // ── Analysis 6: Role Hierarchy ──
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">6. Role hierarchy: do editors-in-chief matter more than board members?</div>';
  html += '<div class="gk-finding-body">';
  if (a6.r2 != null) {
    html += 'In a horse-race regression pitting EIC/senior editor characteristics against regular board member characteristics (n=' + (a6.n || '?') + '), neither group dominates (R\u00b2=' + a6.r2 + '). ';
    html += 'Journal trajectories appear driven by <strong>collective board composition</strong>, not the prestige of top editorial leadership alone.';
  } else {
    html += (a6.note || 'Insufficient data for role hierarchy analysis.');
  }
  html += '</div></div>';

  if (a6.coefficients && a6.coefficients.length > 0) {
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Variable</th><th>\u03b2</th><th>p</th></tr></thead><tbody>';
    a6.coefficients.forEach(function(c) {
      html += '<tr><td>' + c.feature.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono">' + c.coef.toFixed(4) + '</td>';
      html += '<td class="mono">' + c.p.toFixed(4) + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // ── Analysis 7: Multi-Board Decomposition ──
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">7. Multi-board decomposition: quantity vs quality</div>';
  html += '<div class="gk-finding-body">';
  if (a7.descriptive) {
    var mb = a7.descriptive.multi_board || {};
    var sb = a7.descriptive.single_board || {};
    html += 'Multi-board members (n=' + (mb.n||'?') + ') vs single-board (n=' + (sb.n||'?') + '): ';
    if (a7.h_index_test) html += 'median h-index ' + a7.h_index_test.multi_median + ' vs ' + a7.h_index_test.single_median + ' (p=' + a7.h_index_test.p + '). ';
    html += 'Elite share: ' + ((mb.elite_pct*100)||'?').toFixed?.(1) + '% vs ' + ((sb.elite_pct*100)||'?').toFixed?.(1) + '%.';
    if (a7.quality_model && a7.quality_model.coefficients) {
      var mb_coef = a7.quality_model.coefficients.find(function(c){ return c.feature === 'multi_board'; });
      if (mb_coef) html += '<br>After controlling for multi-board member <em>quality</em> (h-index, elite share, leadership): multi_board \u03b2=' + mb_coef.coef + ', p=' + mb_coef.p + '.';
    }
  }
  html += '</div></div>';

  // Descriptive comparison cards
  if (a7.descriptive) {
    html += '<div class="gk-mover-grid">';
    [a7.descriptive.multi_board, a7.descriptive.single_board].forEach(function(g) {
      if (!g) return;
      html += '<div class="gk-mover-card" style="border-top:3px solid ' + (g.label.indexOf('multi')>=0 ? 'var(--ocean)' : 'var(--dust)') + '">';
      html += '<div class="gk-mover-type">' + g.label + '</div>';
      html += '<div style="font-size:.78rem;color:var(--charcoal);line-height:1.7">';
      html += 'n = ' + (g.n||'?') + '<br>';
      html += 'Mean h: ' + (g.mean_h||'\u2014') + ' \u00b7 Median h: ' + (g.median_h||'\u2014') + '<br>';
      html += 'Elite: ' + ((g.elite_pct*100)||0).toFixed(1) + '% \u00b7 Leader: ' + ((g.leader_pct*100)||0).toFixed(1) + '%';
      html += '</div></div>';
    });
    html += '</div>';
  }

  // Quality model coefficients
  if (a7.quality_model && a7.quality_model.coefficients) {
    html += '<div class="gk-section-head" style="margin-top:12px">Quality Decomposition Model (R\u00b2=' + (a7.quality_model.r2||'?') + ', n=' + (a7.quality_model.n||'?') + ')</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Variable</th><th>\u03b2</th><th>SE</th><th>p</th><th>Sig</th></tr></thead><tbody>';
    a7.quality_model.coefficients.forEach(function(c) {
      var sig = c.p < 0.01 ? '***' : (c.p < 0.05 ? '**' : (c.p < 0.10 ? '*' : ''));
      var rowStyle = c.p < 0.05 ? ' style="font-weight:600;background:var(--sage-faint,rgba(107,142,35,0.06))"' : '';
      html += '<tr' + rowStyle + '><td>' + c.feature.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono">' + c.coef.toFixed(4) + '</td>';
      html += '<td class="mono">' + c.se.toFixed(4) + '</td>';
      html += '<td class="mono">' + c.p.toFixed(4) + '</td>';
      html += '<td>' + sig + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // ── Analysis 5 extension: Bootstrap + Permutation (B-3) ──
  if (a5.bootstrap || a5.permutation) {
    html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">5b. Bootstrap CIs & permutation test</div>';
    html += '<div class="gk-finding-body">';
    if (a5.permutation && a5.permutation.empirical_p != null) {
      html += 'Permutation test for multi_board (1000 shuffles): empirical p = ' + a5.permutation.empirical_p + '. ';
      html += 'Observed \u03b2 = ' + a5.permutation.observed_coef + ' vs null distribution mean = ' + (a5.permutation.perm_mean||0) + '.';
    }
    html += '</div></div>';
  }

  if (a5.bootstrap) {
    html += '<div class="gk-section-head" style="margin-top:12px">Bootstrap 95% Confidence Intervals (1000 iterations)</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Variable</th><th>Mean \u03b2</th><th>95% CI Low</th><th>95% CI High</th><th>Boot SE</th><th>Sig</th></tr></thead><tbody>';
    var bFeats = ['multi_board', 'inst_hhi', 'geo_hhi', 'elite_share', 'board_size', 'mean_h', 'topic_density'];
    bFeats.forEach(function(feat) {
      var b = a5.bootstrap[feat];
      if (!b) return;
      var sig = (b.ci_lo > 0 || b.ci_hi < 0) ? '*' : '';
      var rowStyle = sig ? ' style="font-weight:600;background:var(--sage-faint,rgba(107,142,35,0.06))"' : '';
      html += '<tr' + rowStyle + '><td>' + feat.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono">' + b.mean.toFixed(4) + '</td>';
      html += '<td class="mono">' + b.ci_lo.toFixed(4) + '</td>';
      html += '<td class="mono">' + b.ci_hi.toFixed(4) + '</td>';
      html += '<td class="mono">' + b.se.toFixed(4) + '</td>';
      html += '<td>' + sig + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // ── Analysis 8: Board Freshness + Career Mobility ──
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">8. Board freshness & career mobility</div>';
  html += '<div class="gk-finding-body">';
  if (a8.correlations && a8.correlations.length > 0) {
    html += 'Using ORCID employment histories to measure board turnover and member career mobility. ';
    a8.correlations.forEach(function(c) {
      if (c.p < 0.10) html += c.feature.replace(/_/g, ' ') + ': r=' + c.r + ' (p=' + c.p + ', n=' + c.n + '). ';
    });
  }
  html += '</div></div>';

  if (a8.correlations && a8.correlations.length > 0) {
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Feature</th><th>r vs SJR slope</th><th>p</th><th>n</th></tr></thead><tbody>';
    a8.correlations.forEach(function(c) {
      var sig = c.p < 0.01 ? '***' : (c.p < 0.05 ? '**' : (c.p < 0.10 ? '*' : ''));
      html += '<tr><td>' + c.feature.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono">' + c.r + '</td>';
      html += '<td class="mono">' + c.p.toFixed(4) + sig + '</td>';
      html += '<td class="mono">' + c.n + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  if (a8.model6_full) {
    html += '<div class="gk-section-head" style="margin-top:12px">Model 6: +Freshness +Mobility (R\u00b2=' + a8.model6_full.r2 + ', n=' + a8.model6_full.n + ')</div>';
    if (a8.model6_full.coefficients) {
      html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Variable</th><th>\u03b2</th><th>SE</th><th>p</th><th>Sig</th></tr></thead><tbody>';
      a8.model6_full.coefficients.forEach(function(c) {
        var sig = c.p < 0.01 ? '***' : (c.p < 0.05 ? '**' : (c.p < 0.10 ? '*' : ''));
        var rowStyle = c.p < 0.05 ? ' style="font-weight:600;background:var(--sage-faint,rgba(107,142,35,0.06))"' : '';
        html += '<tr' + rowStyle + '><td>' + c.feature.replace(/_/g, ' ') + '</td>';
        html += '<td class="mono">' + c.coef.toFixed(4) + '</td>';
        html += '<td class="mono">' + c.se.toFixed(4) + '</td>';
        html += '<td class="mono">' + c.p.toFixed(4) + '</td>';
        html += '<td>' + sig + '</td></tr>';
      });
      html += '</tbody></table></div>';
    }
  }

  // ── Analysis 9: Propensity Score Matching ──
  html += '<div class="gk-finding" style="margin-top:24px"><div class="gk-finding-title">9. Propensity score matching: upgraded vs stable</div>';
  html += '<div class="gk-finding-body">';
  if (a9.n_matched) {
    html += 'Matched ' + a9.n_matched + ' upgraded journals to similar stable journals on field, tier, board size, h-index, and elite share (caliper=0.1). ';
    if (a9.att) {
      var sig_atts = a9.att.filter(function(a){ return a.p < 0.10; });
      if (sig_atts.length > 0) {
        html += 'Significant differences in matched pairs: ';
        sig_atts.forEach(function(a) { html += a.variable.replace(/_/g, ' ') + ' (ATT=' + a.att.toFixed(3) + ', p=' + a.p.toFixed(3) + ') '; });
      } else {
        html += 'No individual board feature reaches significance after matching.';
      }
    }
  } else {
    html += (a9.note || 'PSM analysis not available.');
  }
  html += '</div></div>';

  // Balance table
  if (a9.balance) {
    html += '<div class="gk-section-head" style="margin-top:12px">Matching Balance (Std Diff &lt; 0.1 = good)</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Variable</th><th>Treated Mean</th><th>Control Mean</th><th>Std Diff</th></tr></thead><tbody>';
    a9.balance.forEach(function(b) {
      var balanced = Math.abs(b.std_diff) < 0.1;
      html += '<tr style="' + (balanced ? 'background:var(--sage-faint,rgba(107,142,35,0.06))' : '') + '">';
      html += '<td>' + b.variable.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono">' + b.treated_mean + '</td>';
      html += '<td class="mono">' + b.control_mean + '</td>';
      html += '<td class="mono">' + b.std_diff + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // ATT table
  if (a9.att && a9.att.length > 0) {
    html += '<div class="gk-section-head" style="margin-top:12px">Average Treatment Effect on Treated (ATT)</div>';
    html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Variable</th><th>Upgraded Mean</th><th>Matched Control</th><th>ATT</th><th>p</th><th>Sig</th></tr></thead><tbody>';
    a9.att.forEach(function(a) {
      var sig = a.p < 0.01 ? '***' : (a.p < 0.05 ? '**' : (a.p < 0.10 ? '*' : ''));
      var rowStyle = a.p < 0.05 ? ' style="font-weight:600;background:var(--sage-faint,rgba(107,142,35,0.06))"' : '';
      html += '<tr' + rowStyle + '><td>' + a.variable.replace(/_/g, ' ') + '</td>';
      html += '<td class="mono">' + a.treated_mean.toFixed(4) + '</td>';
      html += '<td class="mono">' + a.control_mean.toFixed(4) + '</td>';
      html += '<td class="mono">' + a.att.toFixed(4) + '</td>';
      html += '<td class="mono">' + a.p.toFixed(4) + '</td>';
      html += '<td>' + sig + '</td></tr>';
    });
    html += '</tbody></table></div>';
  }

  // ── Supplementary: PhD pedigree field heterogeneity + geographic reach (from paper5) ──
  var p5d_sup = P.paper5 || null;
  if (p5d_sup) {
    var a5fh = p5d_sup.a5_field_heterogeneity || {};
    if (a5fh.field_results && a5fh.field_results.length > 0) {
      html += '<div class="gk-section-head" style="margin-top:24px">Supplementary: PhD Pedigree Premium by Field</div>';
      html += '<div class="gk-section-sub">OLS: max board tier ~ PhD elite dummy + h-index, within top fields</div>';
      html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>Field</th><th>n</th><th>PhD elite \u03b2</th><th>p</th><th>R\u00b2</th></tr></thead><tbody>';
      a5fh.field_results.forEach(function(fr) {
        var sig = fr.phd_p < 0.01 ? '***' : (fr.phd_p < 0.05 ? '**' : (fr.phd_p < 0.10 ? '*' : ''));
        html += '<tr><td>' + fr.field + '</td>';
        html += '<td class="mono">' + fr.n + '</td>';
        html += '<td class="mono">' + fr.phd_coef + '</td>';
        html += '<td class="mono">' + fr.phd_p.toFixed(4) + sig + '</td>';
        html += '<td class="mono">' + fr.r2 + '</td></tr>';
      });
      html += '</tbody></table></div>';
    }

    var a7gr = p5d_sup.a7_geographic_reach || {};
    if (a7gr.programs && a7gr.programs.length > 0) {
      html += '<div class="gk-section-head" style="margin-top:16px">Supplementary: Geographic Reach of Top PhD Programs</div>';
      html += '<div class="gk-section-sub">Shannon entropy of countries where graduates hold board seats</div>';
      html += '<div class="table-wrap"><table class="sortable"><thead><tr><th>PhD Program</th><th>Graduates</th><th>Countries</th><th>Entropy</th></tr></thead><tbody>';
      a7gr.programs.slice(0, 10).forEach(function(p) {
        html += '<tr><td>' + p.institution + '</td>';
        html += '<td class="mono">' + p.n_grads + '</td>';
        html += '<td class="mono">' + p.n_countries + '</td>';
        html += '<td class="mono">' + p.entropy + '</td></tr>';
      });
      html += '</tbody></table></div>';
    }
  }

  // ── Paper summary ──
  html += '<div style="background:linear-gradient(135deg,#1a2e1a 0%,#2d1a1a 100%);color:var(--cream);border-radius:var(--radius-lg);padding:20px 24px;margin-top:24px">';
  html += '<div style="font-family:var(--font-display);font-size:.95rem;font-weight:700;margin-bottom:10px">Key Takeaways for Manuscript</div>';
  html += '<div style="font-size:.8rem;opacity:.9;line-height:1.65">';
  html += '<strong>1.</strong> Field structure explains 3\u00d7 more trajectory variance than board composition (R\u00b2 jumps from M1 to M2 with field FE).<br>';
  html += '<strong>2.</strong> Within fields, <strong>multi-board share</strong> is the dominant predictor (significant at all quantiles, confirmed by bootstrap CIs and permutation test) \u2014 network centrality through shared editors signals rising journals.<br>';
  html += '<strong>3.</strong> Multi-board members are measurably higher-quality (higher h-index, more elite institutions) \u2014 but the multi-board effect persists after controlling for member quality (A-7 decomposition).<br>';
  html += '<strong>4.</strong> Upgraded journals have <strong>more geographically diverse</strong> boards and <strong>more elite editors</strong>. PSM confirms board composition differences survive matching on observables.<br>';
  html += '<strong>5.</strong> Board freshness (recent appointments) and member career mobility tested as new predictors \u2014 see A-8 for whether ORCID employment data adds explanatory power.<br>';
  html += '<strong>6.</strong> Publisher type (M4), gender composition, and PhD pedigree (M5) tested as controls \u2014 <strong>main findings robust</strong> across 5+ specifications.<br>';
  html += '<strong>7.</strong> Neither board age/vintage nor EIC prestige predicts trajectory \u2014 it is the <strong>collective network position</strong> of the full board that matters.<br>';
  html += '<strong>Target:</strong> <em>Scientometrics</em> or <em>Quantitative Science Studies</em>';
  html += '</div></div>';

  } // end paper data check

  html += '</div>'; // end paper panel

  // Paper 2-5 standalone panels removed — findings distributed into existing tabs above

  document.getElementById('gkContent').innerHTML = html;
  initSortableTables();
}

function switchGkTab(btn) {
  document.querySelectorAll('.gk-tab').forEach(function(t){ t.classList.remove('active'); });
  document.querySelectorAll('.gk-panel').forEach(function(p){ p.classList.remove('active'); });
  btn.classList.add('active');
  var panel = document.getElementById(btn.getAttribute('data-panel'));
  if (panel) panel.classList.add('active');
}







// ═══ AI POLICY LANDSCAPE (View 15) ═══
let aipSearchQuery = "";
let aipStanceFilter = "all";

function updateAIPolicy() {
  if (!AIP) {
    document.getElementById("aipStats").innerHTML = '<div class="stat-card"><div class="label">No Data</div><div class="value">0</div><div class="sub">Run prepare_ai_policy_dashboard.py first</div></div>';
    return;
  }

  const s = AIP.summary;
  const journals = AIP.journals || [];

  // Stats
  document.getElementById("aipStats").innerHTML =
    `<div class="stat-card accent"><div class="label">Journals Scanned</div><div class="value">${s.total}</div><div class="sub">${s.fetched} guidelines fetched</div></div>` +
    `<div class="stat-card"><div class="label">AI Policy Found</div><div class="value">${s.policy_found}</div><div class="sub">${Math.round(s.policy_found/s.total*100)}% have explicit policy</div></div>` +
    `<div class="stat-card sage-accent"><div class="label">Disclosure Required</div><div class="value">${s.by_stance.disclosure_required || 0}</div><div class="sub">journals mandate AI disclosure</div></div>` +
    `<div class="stat-card"><div class="label">No Authorship</div><div class="value">${s.by_stance.no_authorship || 0}</div><div class="sub">AI cannot be listed as author</div></div>`;

  // Stance filter buttons
  const stances = ["all", "disclosure_required", "defers_to_publisher", "silent", "unclear", "no_authorship", "conditional"];
  const stanceLabels = {all:"All", disclosure_required:"Disclosure Req", defers_to_publisher:"Defers to Pub", silent:"Silent", unclear:"Unclear", no_authorship:"No Authorship", conditional:"Conditional"};
  let filtersHtml = stances.map(st => {
    const cnt = st === "all" ? journals.length : (s.by_stance[st] || 0);
    return `<button class="pf-btn ${st===aipStanceFilter?'active':''}" onclick="aipStanceFilter='${st}';updateAIPolicy()">${stanceLabels[st]} (${cnt})</button>`;
  }).join("");
  document.getElementById("aipFilters").innerHTML = filtersHtml;

  // Search + filter
  const q = aipSearchQuery.toLowerCase();
  let filtered = journals;
  if (aipStanceFilter !== "all") filtered = filtered.filter(j => j.st === aipStanceFilter);
  if (q.length >= 2) filtered = filtered.filter(j => (j.t||"").toLowerCase().includes(q) || (j.pub||"").toLowerCase().includes(q) || (j.st||"").toLowerCase().includes(q));

  // Build stance distribution by tier chart (stacked bar as HTML)
  const byTier = AIP.by_tier || {};
  const tiers = ["A*", "A", "B", "C"];
  const stanceCols = {disclosure_required:"#c0392b", defers_to_publisher:"#f39c12", silent:"#95a5a6", unclear:"#3498db", no_authorship:"#8e44ad", conditional:"#27ae60"};

  let tierChart = '<div style="margin:24px 0"><h3 style="font-size:.85rem;margin-bottom:12px">Stance Distribution by ABDC Tier</h3>';
  tiers.forEach(tier => {
    const td = byTier[tier] || {};
    const total = Object.values(td).reduce((a,b)=>a+b, 0) || 1;
    tierChart += `<div style="display:flex;align-items:center;margin-bottom:6px"><span style="width:30px;font-weight:600;font-size:.8rem">${tier}</span><div style="flex:1;height:24px;display:flex;border-radius:4px;overflow:hidden">`;
    Object.entries(stanceCols).forEach(([st, col]) => {
      const cnt = td[st] || 0;
      if (cnt > 0) tierChart += `<div style="width:${cnt/total*100}%;background:${col};display:flex;align-items:center;justify-content:center;font-size:.65rem;color:#fff" title="${stanceLabels[st]}: ${cnt}">${cnt>3?cnt:''}</div>`;
    });
    tierChart += `</div><span style="margin-left:8px;font-size:.72rem;color:var(--muted)">${total}</span></div>`;
  });
  tierChart += '<div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:8px;font-size:.7rem">';
  Object.entries(stanceCols).forEach(([st, col]) => { tierChart += `<span><span style="display:inline-block;width:10px;height:10px;background:${col};border-radius:2px;margin-right:3px"></span>${stanceLabels[st]}</span>`; });
  tierChart += '</div></div>';

  // Publisher breakdown
  const byPub = AIP.by_publisher || [];
  let pubHtml = '<div style="margin:24px 0"><h3 style="font-size:.85rem;margin-bottom:12px">Top Publishers by Policy Type</h3><table class="openness-table" style="width:100%"><thead><tr><th>Publisher</th><th>Journals</th><th>Disclosure</th><th>Defers</th><th>Silent</th></tr></thead><tbody>';
  byPub.slice(0,15).forEach(p => {
    pubHtml += `<tr><td style="font-weight:500">${escHtml(p.pub)}</td><td>${p.n}</td><td>${p.disclosure_required||0}</td><td>${p.defers_to_publisher||0}</td><td>${p.silent||0}</td></tr>`;
  });
  pubHtml += '</tbody></table></div>';

  // Journal table (paginated)
  const pageSize = 50;
  const page = window._aipPage || 1;
  const showCount = Math.min(page * pageSize, filtered.length);
  let tblHtml = `<div style="margin:24px 0"><h3 style="font-size:.85rem;margin-bottom:12px">All Journals (${filtered.length} shown)</h3><table class="openness-table" style="width:100%"><thead><tr><th>Journal</th><th>Tier</th><th>Publisher</th><th>Stance</th><th>SJR %</th><th>Excerpt</th></tr></thead><tbody>`;
  filtered.slice(0, showCount).forEach(j => {
    const stanceBadge = j.st === "disclosure_required" ? '<span style="color:#c0392b;font-weight:600">Disclosure Req</span>' :
                        j.st === "no_authorship" ? '<span style="color:#8e44ad;font-weight:600">No Authorship</span>' :
                        j.st === "conditional" ? '<span style="color:#27ae60">Conditional</span>' :
                        j.st === "defers_to_publisher" ? '<span style="color:#f39c12">Defers</span>' :
                        j.st === "silent" ? '<span style="color:#95a5a6">Silent</span>' :
                        j.st || "?";
    const exc = (j.exc || "").substring(0, 100);
    const safeT = (j.t||"").replace(/'/g, "\\'");
    tblHtml += `<tr><td style="cursor:pointer;font-weight:500" onclick="showJournal('${safeT}')">${escHtml(j.t)}</td><td>${tierTag(j.r||"")}</td><td style="font-size:.75rem">${escHtml(j.pub||"")}</td><td>${stanceBadge}</td><td>${j.sp != null ? j.sp.toFixed(1) : "-"}</td><td style="font-size:.7rem;color:var(--muted);max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${escHtml(j.exc||"")}">${escHtml(exc)}</td></tr>`;
  });
  tblHtml += '</tbody></table>';
  if (showCount < filtered.length) tblHtml += `<div style="text-align:center;padding:12px"><button class="pf-btn" onclick="window._aipPage=(window._aipPage||1)+1;updateAIPolicy()" style="padding:6px 24px">Load More (${filtered.length - showCount} remaining)</button></div>`;
  tblHtml += '</div>';

  document.getElementById("aipContent").innerHTML = tierChart + pubHtml + tblHtml;

  // Search binding
  const searchInput = document.getElementById("aipSearch");
  if (!searchInput._bound) {
    searchInput._bound = true;
    let _d; searchInput.addEventListener("input", () => { clearTimeout(_d); _d = setTimeout(() => { aipSearchQuery = searchInput.value.trim().toLowerCase(); window._aipPage=1; updateAIPolicy(); }, 150); });
  }
}

// ═══ PREDICTIVE INTELLIGENCE (View 16) ═══
function updatePredictions() {
  if (!PRED) {
    document.getElementById("predStats").innerHTML = '<div class="stat-card"><div class="label">No Data</div><div class="value">0</div><div class="sub">Run predict_sjr.py + competitor_watch.py first</div></div>';
    return;
  }

  const sjr = PRED.sjr_predictions || {};
  const comp = PRED.competitor_watch || {};
  const turn = PRED.board_turnover || {};
  const mi = sjr.model_info || {};

  // Stats
  document.getElementById("predStats").innerHTML =
    `<div class="stat-card accent"><div class="label">Rising Stars</div><div class="value">${(sjr.rising_stars||[]).length}</div><div class="sub">board quality predicts SJR increase</div></div>` +
    `<div class="stat-card"><div class="label">Competitor Papers</div><div class="value">${(comp.papers||[]).length}</div><div class="sub">${comp.last_scan ? "scanned " + comp.last_scan.substring(0,10) : "not yet scanned"}</div></div>` +
    `<div class="stat-card sage-accent"><div class="label">Turnover Alerts</div><div class="value">${(turn.alerts||[]).length}</div><div class="sub">journals with board changes</div></div>` +
    `<div class="stat-card"><div class="label">Model R-sq</div><div class="value">${mi.ols_r_squared != null ? mi.ols_r_squared.toFixed(3) : "N/A"}</div><div class="sub">OLS predictive power</div></div>`;

  let html = "";

  // Rising Stars table
  const stars = sjr.rising_stars || [];
  if (stars.length > 0) {
    html += '<div style="margin:24px 0"><h3 style="font-size:.85rem;margin-bottom:12px">Rising Star Predictions</h3><p style="font-size:.75rem;color:var(--muted);margin-bottom:8px">Journals where board composition quality predicts future SJR improvement.</p>';
    html += '<table class="openness-table" style="width:100%"><thead><tr><th>Journal</th><th>Current SJR %</th><th>Predicted Change</th><th>Board Quality</th></tr></thead><tbody>';
    stars.forEach(s => {
      const chg = s.pred_change || 0;
      const chgColor = chg > 0 ? "#27ae60" : chg < 0 ? "#c0392b" : "inherit";
      const safeSt = (s.t||"").replace(/'/g, "\\'");
      html += `<tr><td style="cursor:pointer;font-weight:500" onclick="showJournal('${safeSt}')">${escHtml(s.t||"")}</td><td>${s.sp != null ? s.sp.toFixed(1) : "-"}</td><td style="color:${chgColor};font-weight:600">${chg > 0 ? "+" : ""}${chg.toFixed(1)}</td><td>${s.bq_score != null ? s.bq_score.toFixed(1) : "-"}</td></tr>`;
    });
    html += '</tbody></table></div>';
  }

  // Feature importance
  const feats = mi.top_features || [];
  if (feats.length > 0) {
    html += '<div style="margin:24px 0"><h3 style="font-size:.85rem;margin-bottom:12px">Top Predictive Features</h3>';
    feats.slice(0,8).forEach(f => {
      const pct = (f.importance * 100).toFixed(1);
      html += `<div style="display:flex;align-items:center;margin-bottom:4px"><span style="width:200px;font-size:.78rem">${escHtml(f.var||f.feature||"")}</span><div style="flex:1;height:16px;background:var(--dust);border-radius:3px;overflow:hidden"><div style="width:${pct}%;height:100%;background:var(--sage);border-radius:3px"></div></div><span style="margin-left:8px;font-size:.72rem;font-family:var(--font-mono)">${pct}%</span></div>`;
    });
    html += '</div>';
  }

  // Competitor Watch
  const papers = comp.papers || [];
  if (papers.length > 0) {
    html += '<div style="margin:24px 0"><h3 style="font-size:.85rem;margin-bottom:12px">Competitor Paper Radar</h3>';
    html += '<table class="openness-table" style="width:100%"><thead><tr><th>Paper</th><th>Authors</th><th>Venue</th><th>Risk</th><th>Score</th><th>Topic</th></tr></thead><tbody>';
    papers.slice(0,30).forEach(p => {
      const riskColor = p.risk === "HIGH" ? "#c0392b" : p.risk === "MEDIUM" ? "#f39c12" : "#95a5a6";
      const authStr = Array.isArray(p.authors) ? p.authors.join(", ") : (p.authors || "");
      html += `<tr><td style="font-size:.78rem;max-width:250px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${p.url ? '<a href="'+escHtml(p.url)+'" target="_blank" style="color:var(--charcoal)">'+escHtml(p.title)+'</a>' : escHtml(p.title)}</td><td style="font-size:.72rem">${escHtml(authStr.substring(0,60))}</td><td style="font-size:.72rem">${escHtml(p.venue||"")}</td><td style="color:${riskColor};font-weight:600;font-size:.75rem">${p.risk||"-"}</td><td style="font-family:var(--font-mono);font-size:.75rem">${p.score||0}</td><td style="font-size:.7rem;color:var(--muted)">${escHtml(p.topic||"")}</td></tr>`;
    });
    html += '</tbody></table></div>';
  }

  // Board Turnover Alerts
  const alerts = turn.alerts || [];
  if (alerts.length > 0) {
    html += '<div style="margin:24px 0"><h3 style="font-size:.85rem;margin-bottom:12px">Board Turnover Alerts</h3>';
    html += '<table class="openness-table" style="width:100%"><thead><tr><th>Journal</th><th>Added</th><th>Removed</th><th>Turnover %</th><th>New EiC</th></tr></thead><tbody>';
    alerts.forEach(a => {
      const pctColor = a.pct > 15 ? "#c0392b" : a.pct > 5 ? "#f39c12" : "inherit";
      const safeAt = (a.t||"").replace(/'/g, "\\'");
      html += `<tr><td style="cursor:pointer;font-weight:500" onclick="showJournal('${safeAt}')">${escHtml(a.t||"")}</td><td style="color:#27ae60">+${a.added||0}</td><td style="color:#c0392b">-${a.removed||0}</td><td style="color:${pctColor};font-weight:600">${a.pct||0}%</td><td>${a.new_eic ? '<span style="color:#c0392b;font-weight:600">YES</span>' : '-'}</td></tr>`;
    });
    html += '</tbody></table></div>';
  }

  if (!html) html = '<div style="padding:40px;text-align:center;color:var(--muted)">No prediction data available yet. Run the analysis pipeline to generate predictions.</div>';

  document.getElementById("predContent").innerHTML = html;
}

init();
''')

parts.append('</script>\n</body>\n</html>')

html_content = "".join(parts)

with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    f.write(html_content)

print(f"Dashboard written to: {OUTPUT_PATH}")
print(f"File size: {os.path.getsize(OUTPUT_PATH)/1024:.0f} KB")
print(f"Embedded {len(journals)} active + {len(removed)} removed journals")
