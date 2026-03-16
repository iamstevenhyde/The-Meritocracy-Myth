# The Meritocracy Myth on Editorial Boards

## Paper Identity

- **Title:** "The Meritocracy Myth on Editorial Boards: Why the Prestige Reproduction that Governs Academic Publishing Undermines the Journals It Purports to Serve"
- **Authors:** Steven Hyde & Logan Steele
- **Target Journal:** Academy of Management Learning & Education (AMLE)
- **Status:** Results complete. Manuscript drafted with tracked changes from Mar 16, 2026 data update.

## The Argument in Four Steps

1. **Boards are not meritocracies.** Institutional tier dominates h-index for A*/A board placement. Career mobility is an independent path in. (H1, H2)
2. **Prestige hurts.** Mean h-index is *negatively* associated with journal trajectory (beta = -.031, p = .038). Elite share shows zero relationship. (H3)
3. **Connectivity is what matters.** Multi-board share is the #1 Shapley predictor (1.22% of variance). Permutation test confirms significance (p = .022). Board size is robust (p = .035). Breadth cluster explains 2.2x the prestige cluster. (H4, H5)
4. **Partial causal evidence.** Split-trajectory robustness test: prestige penalty survives temporal control (elite_share p < .001). Connectivity is cross-sectional only.

## Repository Structure

```
The-Meritocracy-Myth/
  analysis/                     # Reproducible analysis scripts
    paper_analyses.py           # Core analyses a1-a10 (run this to regenerate paper_results.json)
    underdog_analyses.py        # Supplementary analyses u1-u8
    build_dashboard.py          # Rebuilds dashboard.html from data
    paper_results.json          # Output: all paper statistics
    underdog_results.json       # Output: supplementary statistics
  data/                         # Source data (LFS-tracked for large files)
    editorial_boards.json       # 28,403 board members across 548+ journals (114MB)
    abdc_sjr_combined.json      # ABDC ratings + SJR percentiles + trajectories (9MB)
    institution_controls.csv    # IPEDS/NCSES institutional controls
    game.duckdb                 # Pre-joined DuckDB database (faster ad-hoc queries)
    u3_compact.json             # Rising B/C journal data (dashboard)
    u6_compact.json             # Editorial network data (dashboard)
    u8_compact.json             # Carnegie movers data (dashboard)
    underdog_extended_compact.json
    probes_compact.json         # Exploratory probe data (dashboard)
  manuscript/                   # Paper drafts
    Hyde_Steele_Meritocracy_Myth_AMLE.docx  # Current draft (tracked changes from Mar 16 update)
    results_story.html          # Visual results walkthrough
    paper_build/                # Assembly pipeline
      sections/                 # Section drafts as markdown (abstract, intro, theory, methods, results, discussion)
      figures/                  # Figure 1 (coefficient plot), Figure 2 (typology boxplot)
      assemble_paper.py         # Assembles final .docx from sections + tables
      paper_tables.py           # Table 1-5 generators
      paper_figures.py          # Figure renderers
      paper_styles.py           # AMLE formatting templates
  dashboard/
    dashboard.html              # Interactive research dashboard (open in browser)
  literature/                   # Reference materials
    AMLE_STYLE_GUIDE.md         # AMLE formatting and style conventions
    LITERATURE_INDEX.md         # 107 papers indexed with relevance ratings
    pdf_manifest.json           # PDF locations for reference papers
```

## How to Reproduce

### Prerequisites
Python 3.10+ with: `numpy`, `pandas`, `statsmodels`, `scipy`, `gender_guesser`

```bash
pip install numpy pandas statsmodels scipy gender-guesser
```

### Run the analyses
```bash
cd analysis/

# Core paper analyses (a1-a10) - generates paper_results.json
# Reads from ../data/editorial_boards.json and ../data/abdc_sjr_combined.json
python paper_analyses.py

# Supplementary analyses (u1-u8) - generates underdog_results.json
python underdog_analyses.py

# Rebuild dashboard - generates ../dashboard/dashboard.html
python build_dashboard.py
```

**Important:** The analysis scripts expect the data files in `../data/` relative to where they run. The `BASE` variable in each script points to the parent of the script directory. If you move files around, update the paths.

### View results
- Open `dashboard/dashboard.html` in any browser (standalone, no server needed)
- Open `manuscript/results_story.html` for the visual results narrative
- `analysis/paper_results.json` has all statistics referenced in the manuscript

## Key Results (paper_results.json)

| Key | What It Contains |
|-----|-----------------|
| `sample` | Sample sizes, trajectory counts, rating distribution |
| `a1_upgraded_vs_stable` | Upgraded vs stable journal comparison |
| `a2_trajectory_regression` | OLS models 1-5, Shapley decomposition, within-tier |
| `a3_network_contagion` | Journal-journal network analysis |
| `a4_topic_congruence` | Board topic alignment analysis |
| `a5_robustness` | Permutation, bootstrap, quantile, winsorized, subsample |
| `a6_role_hierarchy` | Editor vs board member decomposition |
| `a7_multiboard_decomposition` | Multi-board member quality analysis |
| `a8_freshness_mobility` | Board turnover and career mobility |
| `a9_propensity_matching` | PSM of upgraded vs stable journals |
| `a10_split_trajectory` | Split-trajectory robustness (reverse causality) |

## Manuscript Editing

The manuscript is a .docx with tracked changes (author="Steven"). To edit:

1. **Reading:** Use python-docx or the `/docx` skill if available
2. **Editing with tracked changes:** Use the OOXML workflow:
   - Unpack: `python ooxml/scripts/unpack.py manuscript.docx unpacked/`
   - Edit XML in `unpacked/word/document.xml`
   - Pack: `python ooxml/scripts/pack.py unpacked/ manuscript.docx`
3. **Important:** The document uses `ns0:` namespace prefix for wordprocessingml. Normalize to `w:` before editing with the Document library.
4. **Author attribution:** Use `author="Steven"` for Steven's edits, `author="Logan"` for Logan's.

## AMLE Submission Requirements

- **Desk-reject risk:** 70-75% at AMLE. Must ground in management learning & education.
- **Required AMLE self-citations:** Ozbilgin (2009), Bedeian et al. (2010), Rynes & Brown (2011), Ryazanova & McNamara (2019), Caza et al. (2024), Greenberg & Hibbert (2022), Lindebaum (2023), Tourish & Craig (2025)
- **Style:** No Greek letter equations in running text. Use "hypotheses" not "theoretical arguments." APA 7th edition.
- **Education chain framing:** Board composition -> what gets published -> what gets taught -> management practice

## Useful Claude Code Skills

### Steven's Custom Skills (anthropics-skills + research skills)

| Skill | Use For |
|-------|---------|
| `/docx` | Reading and editing the manuscript with tracked changes |
| `/revise` | Paper revision workflow (reviewer response) |
| `/research:citation-checker` | Verify citations, find gaps, strategic cites |
| `/research:reviewer-simulator` | Simulate likely reviewer concerns pre-submission |
| `/research:theory-checker` | Validate theory section against Whetten/Sutton & Staw/Bacharach |
| `/research:journal-style-analyzer` | Analyze AMLE exemplar articles for style patterns |
| `/research:submission-ready` | Pre-submission quality gate |
| `/research:read-aloud` | Convert draft to audio MP3 for review by listening |
| `/research:intro-builder` | Build introductions using Barney, Lange & Pfarrer, Grant & Pollock frameworks |
| `/my-voice` | Transform AI-generated text to match Steven's academic voice |
| `/analyze` | Full analysis pipeline runner |

### Scientific Skills Collection (claude-scientific-skills repo, if installed)

| Skill | Use For |
|-------|---------|
| `scientific-writing` | Research writing with verified citations |
| `citation-management` | Search Google Scholar, PubMed, CrossRef; generate BibTeX |
| `literature-review` | Systematic lit reviews with multi-database search |
| `peer-review` | Manuscript evaluation (methodology, stats, design) |
| `statistical-analysis` | Test selection, assumption checking, APA reporting |
| `doc-coauthoring` | Structured 3-stage co-authoring workflow |

## Useful MCP Servers

| MCP | Use For |
|-----|---------|
| `semantic-scholar` | Look up papers, verify citations, find related work |
| `zotero` | Access the shared Zotero library for references |
| `duckdb` | Ad-hoc SQL queries against data files |
| `github` | PR management, issue tracking |

## Co-Author Workflow

- **Steven** handles: data pipeline, analysis code, results interpretation, theory
- **Logan** handles: literature review, methods writing, practical implications
- Use tracked changes in the .docx with your own author name
- Commit frequently with descriptive messages
- Use GitHub Issues for questions/discussion
- The `paper_results.json` is the single source of truth for all statistics

## Data Notes

- `editorial_boards.json` was last enriched with Semantic Scholar data on **Mar 15, 2026**
- h-index data covers ~90% of board members from multiple sources (Google Scholar, Semantic Scholar, OpenAlex)
- SJR percentile history spans 2020-2024 (2,082 journals with year-by-year data)
- ABDC ratings span 2013, 2016, 2019, 2022, 2025
- The split-trajectory analysis (a10) divides SJR history into early (2020-2022) and late (2022-2024) windows
