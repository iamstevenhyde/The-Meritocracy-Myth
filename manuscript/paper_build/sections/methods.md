# Methods

## Data and Sample

We assembled a comprehensive dataset linking editorial board composition to journal quality trajectories across the management field. Our data draw on three primary sources: (1) editorial board membership data for 662 management journals, scraped from journal websites and enriched with bibliometric data from Google Scholar and ORCID; (2) the Australian Business Deans Council (ABDC) Journal Quality List, providing categorical quality ratings (A*, A, B, C) across five waves (2013, 2016, 2019, 2022, 2025); and (3) Scimago Journal Rankings (SJR), providing continuous impact metrics from 2020 to 2024.

Our final analytical sample comprises 548 journals with complete board and trajectory data, encompassing 28,403 individual board members across 17 fields. Of these journals, 48 were upgraded in the ABDC ratings between 2019 and 2025, 469 remained stable, and 9 were downgraded. Table 1 presents descriptive statistics by ABDC tier.

The scale of this dataset represents a significant advance over prior studies. Bedeian et al. (2009) examined boards of premier journals in a single field; Burgess and Shaw (2010) analyzed 2,952 memberships across the FT40; Goyanes et al. (2022) covered 281 journals with 13,084 members across six fields. Our 662-journal, 28,403-member sample is the largest study of editorial board composition in the management and social sciences to date, and the only one linking board composition to longitudinal quality trajectories.

## Measures

### Dependent Variables

**SJR trajectory (slope).** Our primary dependent variable is the ordinary least squares slope of each journal's SJR score over the five-year period from 2020 to 2024. This continuous measure captures the rate of change in journal impact, with positive slopes indicating improving impact and negative slopes indicating decline. We prefer this continuous trajectory measure over categorical ABDC transitions because it provides greater statistical power and captures within-tier variation that categorical measures obscure.

**ABDC upgrade (binary).** For our logistic regression of board placement predictors (H1-H2), we use a binary indicator of whether a journal was upgraded in the ABDC ratings between 2019 and 2025 (1 = upgraded, 0 = stable). We exclude the 9 downgraded journals from this analysis due to insufficient sample size for a three-category comparison.

### Independent Variables

**Elite share.** The proportion of board members affiliated with elite institutions, defined as R1 doctoral universities (Carnegie Classification) or their international equivalents (Russell Group, Go8, C9 League, etc.). This variable captures the degree to which a journal's board is composed of scholars from high-prestige institutions. Higher values indicate greater concentration of prestige.

**Institutional concentration (HHI).** The Herfindahl-Hirschman Index of institutional affiliations on the board, calculated as the sum of squared shares of each institution's representation. Higher values indicate that a small number of institutions dominate the board; lower values indicate broader institutional diversity.

**Geographic concentration (HHI).** The Herfindahl-Hirschman Index of board members' countries of current affiliation. Higher values indicate geographic insularity; lower values indicate international diversity.

**Multi-board share.** The proportion of board members who serve on three or more journal boards simultaneously. This variable captures network connectivity — the extent to which a journal's board is composed of scholars embedded in the broader editorial network. This is our key theorized predictor of journal trajectory (H4).

**Board size.** The total number of named individuals on the editorial board, including editors-in-chief, associate editors, and advisory board members. This controls for the mechanical relationship between board size and the likelihood of including multi-board members.

**Topic density.** The ratio of unique OpenAlex research topics represented by board members to the total board size. Higher values indicate that each board member brings a distinct research perspective; lower values indicate topical redundancy.

**Mean h-index.** The average Google Scholar h-index of board members with available bibliometric data. This variable directly captures scholarly productivity — the meritocratic criterion that boards are assumed to reflect. Due to incomplete bibliometric coverage (approximately 40% of journals lack sufficient h-index data for their boards), this variable is included as a robustness check rather than in the primary specification (see Robustness Checks).

### Control Variables

**Field fixed effects.** Dummy variables for each of the 17 ABDC field classifications, controlling for systematic differences in SJR levels and trajectories across fields.

**Tier fixed effects.** Dummy variables for 2025 ABDC rating (A*, A, B, C), controlling for baseline quality differences that may correlate with both board composition and trajectory.

**Publisher type fixed effects.** Dummy variables classifying publishers as Commercial, University Press, Society/Association, or Other, controlling for publisher-level resources and editorial infrastructure.

**Percent female.** The proportion of board members inferred to be female, based on first-name gender inference using the gender-guesser algorithm. Controls for gender diversity effects on board functioning.

**Median PhD tier.** The median prestige tier of board members' doctoral-granting institutions (Elite, Mid, Regional, Unknown), providing a measure of board members' training pedigree distinct from their current institutional affiliation.

## Analytical Approach

We test our hypotheses through a sequence of analyses that progressively disentangle the relationships among board composition, institutional prestige, and journal quality.

### Board Placement Analysis (H1-H2)

To test whether scholarly productivity predicts board placement independent of institutional prestige, we estimate logistic regressions predicting individual membership on A*/A-rated journal boards. We enter h-index and institutional tier sequentially to assess the incremental predictive power of each. We also test whether institutional mobility (career moves across organizations) independently predicts placement beyond both productivity and current affiliation. We employ L1-regularized (LASSO) logistic regression with field fixed effects to address the high-dimensional predictor space.

### Trajectory Regressions (H3-H4)

Our core analysis estimates OLS regressions of SJR trajectory on board composition features. We build models progressively:

- Model 1: Board composition features only (base)
- Model 2: + field fixed effects
- Model 3: + field and tier fixed effects
- Model 4: + publisher type fixed effects
- Model 5: + percent female and median PhD tier (full)

All continuous predictors are standardized (z-scored) to enable direct comparison of coefficient magnitudes. We employ heteroskedasticity-consistent standard errors (HC1) throughout. Standardized coefficients represent the expected change in SJR slope associated with a one-standard-deviation increase in each predictor, holding all other variables constant.

To quantify the relative importance of each predictor, we conduct a Shapley value decomposition of R-squared (Huettner & Sunder, 2012). This approach allocates the total explained variance to each predictor by averaging its marginal contribution across all possible orderings of predictors entering the model, providing an equitable measure of variable importance that accounts for multicollinearity.

### Within-Tier Analysis

We estimate separate trajectory regressions within each ABDC tier (A*, A, B, C) to assess whether the composition-trajectory relationship holds within quality strata or is driven primarily by between-tier differences.

### Connectivity Typology (H5)

Following the corporate governance literature on board structure (Ferris, Jagannathan, & Pritchard, 2003; Fich & Shivdasani, 2006), we construct a 2x2 typology based on median splits of board size and multi-board share: Large-Connected, Large-Insular, Small-Connected, and Small-Insular. We compare mean SJR trajectories across cells using Kruskal-Wallis tests and examine whether the connectivity effect operates as a main effect or an interaction with board size.

### Robustness Checks

We subject our core trajectory findings to extensive robustness testing:

1. **Permutation test.** We permute the multi-board share variable 1,000 times and re-estimate the trajectory regression to construct an empirical null distribution, testing whether the observed coefficient could arise by chance.

2. **Bootstrap confidence intervals.** We draw 1,000 bootstrap samples with replacement and re-estimate all coefficients to construct non-parametric 95% confidence intervals.

3. **Quantile regression.** We estimate the composition-trajectory relationship at the 25th, 50th, and 75th percentiles of the SJR slope distribution to assess whether our findings are robust across the trajectory distribution or driven by extreme values.

4. **Winsorized regression.** We winsorize the SJR slope at the 5th and 95th percentiles to assess sensitivity to outliers.

5. **Subsample exclusion.** We re-estimate the model excluding each ABDC tier in turn (e.g., excluding all A* journals) to verify that results are not driven by a single tier.

6. **H-index specification.** We re-estimate the trajectory regression including mean h-index as a predictor on the subset of journals with complete bibliometric data (n = 256). This specification serves as a direct test of whether scholarly productivity, when measured, contributes explanatory power beyond institutional and network characteristics.

7. **Propensity score matching.** We match upgraded journals to comparable stable journals on board size, mean h-index, elite share, and institutional concentration, then compare multi-board share and other composition features between matched pairs.

### Network Contagion Analysis

To examine whether board connectivity transmits quality signals through the editorial network, we construct a journal-journal network where edges represent shared board members. We test whether connected journals exhibit correlated trajectories beyond what their shared board features would predict, using lagged regression models with network exposure terms.
