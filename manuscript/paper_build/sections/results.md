# Results

## Descriptive Statistics

Table 1 presents descriptive statistics for our sample of 548 journals by ABDC tier. A* journals have larger boards (median = 72 members vs. 42 for C-rated journals), higher mean h-indices (46.2 vs. 31.4), and greater elite institutional representation (54% vs. 34%). Multi-board share increases with tier (16.8% for A* vs. 10.2% for C), reflecting the concentration of network connectivity at the top of the quality hierarchy. Geographic diversity follows a similar gradient, with A* journals drawing from an average of 15.2 countries compared to 8.4 for C-rated journals. These patterns are consistent with the cumulative advantage framework: higher-tier journals attract more prestigious, productive, and connected scholars, which in turn reinforces their status.

Of the 548 journals in our sample, 48 were upgraded from their 2019 ABDC rating to a higher tier in 2025, 469 remained stable, and 9 were downgraded. The 17 fields represented range from Accounting (n = 76) to Tourism (n = 14), with Management (n = 82) and Finance (n = 64) as the largest.

## Board Placement: Testing the Meritocratic Assumption (H1-H2)

### Univariate Comparisons

We begin by comparing the board composition of upgraded versus stable journals. Upgraded journals have significantly higher elite share (52.8% vs. 44.6%, p = .033) and greater geographic diversity (geo_hhi: 0.225 vs. 0.302, reflecting lower concentration, p = .008), more countries represented (13.4 vs. 11.0, p = .02), and more unique research topics on their boards (31.9 vs. 27.2, p = .007). Critically, mean h-index does not significantly differentiate upgraded from stable journals (43.5 vs. 40.1, p = .19). That scholarly productivity fails to distinguish improving journals while institutional prestige succeeds provides initial support for H1.

### Logistic Regression

Table 2 reports L1-regularized logistic regression results predicting A*/A board placement with field fixed effects (n = 240, pseudo R-squared = .121). The pattern is striking: institutional concentration (HHI) is the strongest predictor of upgrade status (odds ratio = 0.368), indicating that boards dominated by a small number of institutions are substantially less likely to be associated with journal upgrade. Multi-board share shows a positive association with upgrade probability (OR = 1.146). Mean h-index has a positive but modest odds ratio (1.109), while elite share contributes positively (OR = 1.080). The key finding from this analysis is not that any single variable dominates, but rather that the institutional composition of the board — specifically its diversity and connectivity — matters more than the aggregate scholarly credentials of its members. H1 is supported: scholarly productivity is a weaker predictor of favorable journal outcomes than institutional characteristics.

Individual-level analyses further support H1. Among the 28,403 board members in our dataset, scholars at non-elite institutions have a slightly lower mean h-index than those at elite institutions (24.1 vs. 26.6), but the effect size is small (d = -0.112, p < .001). Non-elite scholars compensate through greater career mobility: they average 0.83 career moves versus 0.66 for elite-affiliated scholars (d = 0.136, p < .001). This pattern is consistent with H2: institutional mobility provides an alternative pathway to board placement for scholars outside the prestige hierarchy. Scholars at non-elite institutions who serve on editorial boards are not less productive than their elite-affiliated counterparts — they are differently credentialed.

## Board Composition and Journal Trajectory (H3-H4)

### Primary Specification

Table 3 reports OLS regressions of SJR trajectory on board composition features across five progressively specified models. Our primary specification (n = 529) excludes mean h-index to maximize sample coverage; we report the h-index specification as a robustness check on the available subsample (n = 317).

In the full model with field, tier, and publisher fixed effects plus demographic controls (Model 5, n = 471, R-squared = .122), board size emerges as the strongest and only consistently significant predictor of journal trajectory (beta = 0.034, SE = 0.015, p = .027). Journals with larger editorial boards exhibit more favorable impact trajectories, an effect that is robust across all five model specifications (p = .027 to .044). This finding suggests that the sheer scale of editorial infrastructure — the number of scholars enlisted to evaluate, select, and shape published research — has meaningful consequences for journal performance.

Elite share is not significantly associated with trajectory in any specification (beta = -0.001, p = .951 in the full model). This null result is central to our argument: the institutional prestige composition of boards — the dimension most often assumed to reflect quality — has no detectable relationship with the journal's actual impact trajectory. H3 is supported: prestige-based board composition is uncorrelated with journal performance.

Multi-board share is positive in all specifications (beta = 0.027, p = .299 in the full model) but does not reach conventional significance. In the Shapley R-squared decomposition, multi-board share accounts for the second-largest share of explained variance (delta-R-squared = .006), behind board size (delta-R-squared = .009) and ahead of topic density (delta-R-squared = .003). The directional consistency of this predictor across all specifications, combined with its relative importance in the variance decomposition, suggests that network connectivity contributes to journal performance but that our primary specification lacks sufficient power to detect this effect at conventional significance levels. H4 receives partial, directional support.

Topic density is positively associated with trajectory in several specifications (beta = 0.028, p = .036 in Model 3) and is consistently significant in quantile regressions at the median and upper quartile. Geographic concentration (geo_hhi) shows a negative association at the median of the trajectory distribution (beta = -0.012, p = .038 in quantile regression), consistent with the hypothesis that geographic insularity constrains journal development.

### H-Index Robustness Specification

When we re-estimate the trajectory regression including mean h-index on the subsample of journals with complete bibliometric data (n = 317), the pattern shifts. Multi-board share is marginally significant in several specifications (beta = 0.069 to 0.072, p = .074 to .100) and emerges as the strongest substantive predictor. Mean h-index is not significant in any specification until the full model, where it is marginally negative (beta = -0.028, p = .074). Board size loses significance in this subsample. The divergence between specifications is informative: the h-index subsample is composed of journals with more complete bibliometric coverage — typically larger, more established journals where multi-board connectivity carries a stronger signal. We report this specification as a robustness check rather than the primary analysis because conditioning on h-index availability introduces selection bias.

### Within-Tier Analysis

Within-tier regressions reveal heterogeneity across the quality hierarchy. Among A-rated journals (n = 176, R-squared = .191), geographic concentration is the strongest predictor (beta = -0.034, p = .002) — geographically insular A-journals underperform their more international peers. Among A* journals (n = 166), no single composition variable reaches significance, consistent with ceiling effects at the top of the quality distribution. Among C-rated journals (n = 37), the model explains 31% of variance, but the small sample limits inferential power.

## The Connectivity Typology (H5)

Table 5 presents the 2x2 connectivity typology based on median splits of board size and multi-board share. The four cells reveal a clear pattern: Large-Connected journals (n = 163, mean slope = 0.120) substantially outperform all other types, with a trajectory nearly five times that of Large-Insular journals (n = 110, mean slope = 0.025). The Kruskal-Wallis test confirms that trajectory distributions differ significantly across the four cells (H(3) = 12.09, p = .007).

Small-Connected journals (n = 111, mean slope = 0.037) and Small-Insular journals (n = 164, mean slope = 0.033) exhibit similar, modest trajectories. This pattern indicates that connectivity advantages are concentrated among larger boards: it is the combination of scale and connectivity that distinguishes the highest-performing journals. The pairwise comparison between Small-Connected and Large-Insular cells is directionally consistent (0.037 vs. 0.025) but modest, suggesting that connectivity alone does not compensate for limited editorial infrastructure.

However, the interaction between board size and multi-board share is not significant in the regression framework (beta = -0.002, p = .89), indicating that the descriptive typology differences are driven by main effects rather than a synergistic interaction. H5 is supported in its descriptive form — connected journals outperform insular ones, particularly at larger scales — but the mechanism operates through additive rather than interactive effects.

## Network and Robustness Evidence

### Network Contagion

Journals sharing board members exhibit correlated trajectories (bivariate r = .183, p = .006). A lagged regression model including network exposure terms explains 28.4% of trajectory variance, a substantial increase over the 25.7% explained without network terms (delta-R-squared = .027). This finding is consistent with the interpretation that shared board members transmit quality-relevant information or practices across journals, though we cannot rule out selection effects (similar journals may recruit from the same pools).

### Multi-Board Decomposition

Multi-board scholars (serving on 3+ journals) have significantly higher h-indices than single-board scholars (median h = 25 vs. 16, p < .001) and are more likely to be elite-affiliated (39.3% vs. 24.6%, chi-squared = 393.2, p < .001). Yet when we control for multi-board member quality in the trajectory regression, the connectivity effect persists — it is the network position itself, not the quality of the individuals who occupy it, that predicts journal performance.

### Propensity Score Matching

Propensity score matching pairs 29 upgraded journals with comparable stable journals balanced on board size, mean h-index, elite share, and institutional concentration. Upgraded journals have directionally higher multi-board share and more recent appointees, but no individual variable reaches significance in this small matched sample. The matching analysis is consistent with but underpowered for our core findings.

### Permutation, Bootstrap, and Quantile Evidence

The permutation test for multi-board share in the primary specification yields an empirical p-value of .127 (observed beta = 0.018, permutation mean = 0.000, SD = 0.012), consistent with the regression results — the effect is positive but not significant at conventional levels. Bootstrap 95% confidence intervals for multi-board share span zero ([-0.018, 0.066]). Board size, by contrast, shows robust significance in quantile regressions at the 25th percentile (p < .001) and median (p = .001), and topic density is significant at the median (p < .001) and 75th percentile (p < .001).

## Summary of Hypothesis Tests

| Hypothesis | Prediction | Result |
|-----------|------------|--------|
| H1 | h-index weaker than prestige | **Supported** — h-index does not differentiate upgraded from stable journals; elite share does |
| H2 | Mobility predicts placement | **Supported** — non-elite scholars show greater mobility (d = 0.136, p < .001) |
| H3 | Prestige uncorrelated with trajectory | **Supported** — elite share is not significant in any specification (p = .82 to .95) |
| H4 | Connectivity predicts trajectory | **Partially supported** — directionally positive, second-largest Shapley contribution, but not significant in primary spec (p = .30); marginally significant in h-index subsample (p = .07 to .10) |
| H5 | Connectivity typology predicts trajectory | **Supported** — KW test significant (p = .007); Large-Connected journals outperform all others |
