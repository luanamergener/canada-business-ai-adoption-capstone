# W2-03 — Industry-level descriptive findings

**Project:** DAMO 699 Group 3  
**Date:** October 25, 2026  
**Status:** Locally executed, provisional; PR #6 reconciliation verified locally; independent peer review pending.

## Scope and measurement

The analysis describes Q2 reported AI use during the preceding 12 months in the 2024 and 2025 CSBC cycles (Statistics Canada, 2024, 2025). It covers 16 published CSBC industry categories and 13 provinces/territories, yielding 208 candidate domains per cycle. The source percentages represent in-scope employer establishments; broad industry labels do not override the survey's establishment exclusions. They are published domain estimates, not respondent-level observations.

`industry_eda_summary.csv` reports each industry's cycle-specific availability, all nine quality/status categories, and unweighted A–D mean, median, quartiles and range. `industry_eda_matched.csv` restricts both cycles to exactly the same A–D domains within each industry. Its change is the mean or median of paired percentage-point differences. The two summaries answer different questions and must not be interchanged.

The two archived source metadata files contain identical industry code/label mappings. Codes such as 31–33, 44–45 and 48–49 remain combined CSBC categories; no finer industry detail is inferred. All 16 development codes map to those labels. This confirms scoped classification compatibility, not full questionnaire invariance or repeated survey respondents.

## Verified local results

Figure W2-03 (`outputs/figures/industry_eda_report.png`, also SVG) displays matched-domain means beside cycle-specific A–D, E and nonnumeric coverage. All industry candidate denominators are 13 geographical domains. In this revision, A–D bars are solid and E bars are hatched in both years, matching the proposed dashboard quality convention; year is labelled separately. Numerical results are unchanged.

| Selected example | Matched A–D domains | 2024 mean (%) | 2025 mean (%) | Paired mean change (pp) |
| --- | ---: | ---: | ---: | ---: |
| Professional, scientific and technical services [54] | 6/13 | 8.00 | 21.87 | 13.87 |
| Finance and insurance [52] | 3/13 | 6.83 | 19.40 | 12.57 |
| Information and cultural industries [51] | 4/13 | 7.48 | 16.80 | 9.33 |
| Agriculture, forestry, fishing and hunting [11] | 13/13 | 0.32 | 1.26 | 0.94 |
| Construction [23] | 13/13 | 1.20 | 3.05 | 1.85 |

These are examples from the full 16-industry table, not a selected set of nationally ranked industries. The first three examples have the highest matched-domain 2025 means in this archive but sparse geographical coverage. Fourteen industries have positive paired mean changes; wholesale trade and other services have negative changes (−0.69 and −0.06 pp, respectively). Differences in the mean and median need not share the same sign because domain distributions are heterogeneous.

A numeric zero remains an observed value. A missing or suppressed rate remains unknown. A–D retention ranges from 3/13 in finance/insurance to 13/13 in agriculture and construction. The resulting industry means summarize different geographical subsets, so comparisons do not hold geography composition constant across industries. No uncertainty interval or significance claim is warranted from quality bands alone.

## Nontechnical interpretation and decision relevance

The available estimates suggest uneven reported AI use across the observed industry domains. However, some industries with high observed averages also lose many geographical domains under the primary quality rule. Before treating an apparent gap as grounds for prioritizing an intervention, stakeholders need to examine coverage, the original estimate's precision and the missing evidence. Low observed use alone does not establish unmet demand, a training deficit or policy effectiveness.

These outputs can inform a discussion of where evidence is more limited and which industry comparisons need caution. They do not measure business-level transitions, causal industry effects or national sector rates. They supply industry evidence to Luana's EDA narrative and Angelyza's decision synthesis; they do not replace those assigned tasks or Fernando's regional interpretation.

## Limitations and acceptance boundaries

- Only 2024–2025 values are examined. Any report-wide 2026 EDA remains gated by the temporal protocol and is outside this release.
- The source quality letters are standard-error bands, not exact variances, covariance estimates or respondent counts. Quality A–D includes estimates with standard errors approaching 10 percentage points.
- Domain averages are unweighted; no business-population weighting, statistical test or causal inference is performed.
- The source is the fingerprinted proposal-stage archive. The current PR #6 metadata and development export reconcile exact quality flags, all three selection masks and primary development values; independent acceptance remains pending.
- Relevant Week 1 Q2 wording/routing checks are reused; no claim of complete questionnaire invariance, exact historical retrieval vintage or independent approval is made.

## References

Statistics Canada. (2024). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2024* (Table 33-10-0825-01). https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501

Statistics Canada. (2025). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2025* (Table 33-10-1004-01). https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401

## Visualization integration update

The notebooks generate the report and presentation variants using `src/visualization_workflow.py`. Original figures remain preserved. See [visualization review](visualization_audit.md) and [input reconciliation](W2_input_reconciliation.md). Results remain provisional; PR #6 development reconciliation is verified locally; independent review remains incomplete.

## Updated dependency evidence — October 26, 2026

[PR #6 reconciliation](W2_input_reconciliation.md) now verifies all 208 candidate keys, exact quality flags, 132/156/193 eligibility masks and all 156 primary development values. Earlier handoff-pending statements describe the prior review stage; they are superseded by this dated result. Independent review, retrieval/vintage limitations and operational model-runtime isolation remain pending. The W2 package is ready for provisional publication approval, not final acceptance. Draft visual standards have been assessed without automatically redrawing figures.
