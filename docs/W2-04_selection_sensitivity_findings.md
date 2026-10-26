# W2-04 — Selection sensitivity findings memo

**Project:** DAMO 699 Group 3  
**Date:** October 25, 2026  
**Status:** Provisional, locally validated; not independently accepted or published.

## Question and descriptive design

How do prespecified quality restrictions change the number and composition of usable 2024→2025 aggregate domains, and what can be observed about excluded domains? The candidate universe is 208 pairs: 13 geographical domains × 16 industry categories. Both rates must be numeric. A–C is a stricter descriptive rule, A–D remains the primary team rule, and A–E is a caution sensitivity. These alternatives do not select a predictive model or redefine the approved Core.

The outcome is Q2 reported actual AI use over the preceding 12 months, not intended use (Statistics Canada, 2024, 2025). All means, medians and quartiles describe available domain percentages without business weights. Excluded-domain summaries use only observed outcomes, with their denominator shown separately from the full excluded count. No missing, confidential or unreliable value is reconstructed.

## Results verified against the frozen local archive

| Both-cycle quality rule | Retained / 208 | Retention | Observed 2025 mean (%) | Median (%) |
| --- | ---: | ---: | ---: | ---: |
| A–C, stricter | 132 | 63.46% | 4.23 | 2.50 |
| A–D, primary | 156 | 75.00% | 6.37 | 3.20 |
| A–E, caution sensitivity | 193 | 92.79% | 9.86 | 4.70 |

Under A–D, 52 domains are excluded: 15 lack a numeric rate in at least one cycle and 37 have two numeric rates but at least one E-quality rate. Among those 52, **43** have an observed 2025 rate and **9** have an unknown 2025 rate. The 43 observed rates have mean 21.44% and median 21.60%; retained mean/median are 6.37%/3.20%. The observed mean difference is 15.07 pp. It is not a bias estimate, an effect of filtering, or a mean for all 52 excluded domains.

The 43 observed excluded outcomes comprise 32 E-quality, 7 A-quality, 2 B-quality and 2 C-quality 2025 estimates. A good-quality target can still be excluded because its 2024 lag fails the paired rule. The nine unknown outcomes have seven F and two unavailable (`..`) statuses. None is treated as zero. This quality composition constrains comparisons between retained and excluded groups.

When A–E is allowed, the remaining 15 excluded pairs have only six observed 2025 rates (mean 2.22%) and nine unknown rates. The group changes with the rule, so the large primary observed gap cannot be generalized to every exclusion mechanism. Wider inclusion also admits less precise estimates.

## Geographical and industry composition

Retention uses 16 industry candidates per geography and 13 geographical candidates per industry. Under A–D, geographical retention ranges from 9/16 (56.25%, Nova Scotia and Prince Edward Island) to 15/16 (93.75%, Alberta and Ontario). Industry retention ranges from 3/13 (23.08%, finance/insurance) to 13/13 (100%, agriculture and construction). These are coverage diagnostics; regional adoption interpretations remain Fernando's responsibility.

For each regime and dimension, selected share is the category's retained count divided by all retained domains, candidate share is its candidate count divided by 208, and representation ratio is selected share / candidate share. This compares the selected sample with the balanced candidate grid; it does not compare with the population of Canadian firms.

Total variation distance is 0.5 × Σ|selected share − candidate share|. A value of zero means identical category composition. It is neither a survey-response-rate measure nor an estimate of adoption-rate selection bias.

| Regime | Geography composition distance | Industry composition distance |
| --- | ---: | ---: |
| A–C | 0.0408 | 0.1667 |
| A–D | 0.0769 | 0.1250 |
| A–E | 0.0538 | 0.0291 |

A–E is closer to the industry candidate composition but does not uniformly minimize geographical distance. This demonstrates sensitivity across dimensions rather than establishing an optimal quality threshold. No rule is chosen on predictive performance.

## Interpretation for nontechnical readers

The primary sample covers three quarters of the planned industry–geography combinations, but coverage is uneven. The excluded combinations with available estimates often report higher AI-use percentages, although most of these estimates carry caution-quality flags. We cannot determine what the nine unknown outcomes would show. The available evidence therefore supports transparent coverage caveats and further validation; it does not support estimating the missing values, attributing adoption differences to exclusion, or choosing a policy intervention.

## Traceability and remaining dependencies

- Figure W2-04: `outputs/figures/selection_sensitivity_report.png` and SVG.
- Tables: `selection_sensitivity_regimes.csv`, `selection_sensitivity_observed.csv`, `selection_sensitivity_quality.csv`, `selection_sensitivity_composition.csv`, and `selection_sensitivity_distances.csv` in `outputs/tables/`.
- Executable analysis: `notebooks/selection_sensitivity.ipynb` and `src/week2_workflow.py`.
- Fernando: PR #6 development keys, flags, eligibility masks and primary values have been reconciled at the pinned commit. Remaining integration needs are a versioned baseline prediction interface and confirmation of historical settings. A separate temporal handoff is not needed to run these notebooks.
- Angelyza: independent review of definitions, arithmetic, quality interpretations, missingness and bounded conclusions.
- Luana: agreed figure conventions and incorporation into her report narrative. No full EDA narrative is authored here.

## References

Statistics Canada. (2024). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2024* (Table 33-10-0825-01). https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501

Statistics Canada. (2025). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2025* (Table 33-10-1004-01). https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401

## Visualization integration update

The notebooks generate the report and presentation variants using `src/visualization_workflow.py`. Original figures remain preserved. See [visualization review](visualization_audit.md) and [input reconciliation](W2_input_reconciliation.md). Results remain provisional; PR #6 development reconciliation is verified locally; independent review remains incomplete.

## Updated dependency evidence — October 26, 2026

[PR #6 reconciliation](W2_input_reconciliation.md) now verifies all 208 candidate keys, exact quality flags, 132/156/193 eligibility masks and all 156 primary development values. Earlier handoff-pending statements describe the prior review stage; they are superseded by this dated result. Independent review, retrieval/vintage limitations and operational model-runtime isolation remain pending. The W2 package is ready for provisional publication approval, not final acceptance. Draft visual standards have been assessed without automatically redrawing figures.
