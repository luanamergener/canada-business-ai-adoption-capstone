# Development modeling and O1.4 handoff

Scope: accepted development-panel-v1, Q2 actual use, 2024 predictor and 2025 target. No 2026 files are opened and no temporal-test performance is claimed.

The Linear configuration is the documented current implementation, adopted for this work. The proposal implementation was not recovered; identical reproduction of its preliminary metrics is not claimed. That historical limitation does not prevent this reproducible development fit.

## Samples and predictive evaluation

| Sample | Model | n | Region-held-out MAE (pp) | RMSE (pp) | R-squared |
| --- | --- | ---: | ---: | ---: | ---: |
| primary_AD | training_mean | 156 | 6.059 | 7.952 | -0.048 |
| primary_AD | persistence | 156 | 4.469 | 7.169 | 0.148 |
| primary_AD | linear | 156 | 4.997 | 7.061 | 0.174 |
| primary_AD | ridge | 156 | 4.506 | 6.669 | 0.263 |
| sensitivity_AE | training_mean | 193 | 9.198 | 11.607 | -0.019 |
| sensitivity_AE | persistence | 193 | 6.449 | 9.926 | 0.255 |
| sensitivity_AE | linear | 193 | 5.799 | 8.113 | 0.502 |
| sensitivity_AE | ridge | 193 | 5.350 | 7.628 | 0.560 |

For the primary sample, compare the full metric table rather than assume that additional predictors outperform persistence. The Linear minus persistence MAE difference is +0.528 pp (positive means higher Linear error). In the A–E sensitivity sample the same difference is -0.650 pp. Differences between samples are not evidence of temporal improvement or causal sample-selection effects.

MAE/RMSE are pooled over matched held-out segments, not averages of region-level scores. Each outer fold holds out one region. Ridge uses nested regional holdouts; Linear is not selected or reconfigured from these scores. An unseen region receives the training reference code and has no learned regional effect; this is geographic development validation, not next-year validation. Raw predictions and errors are never clipped.

## O1.4: descriptive adjusted associations

The full-development Linear fits are separate from held-out scoring. Do not average fold coefficients. The model is 2025 adoption = intercept + 2024 adoption + region indicators + industry indicators, with no interactions and equal weight per eligible aggregate segment. The prior coefficient is exported per +1 percentage point in 2024; category contrasts are differences in fitted 2025 adoption in percentage points, holding the other terms fixed.

- **primary_AD**: n = 156; excluded = 52; design rank 29/29; references: Newfoundland and Labrador and Agriculture, forestry, fishing and hunting.
  Prior-adoption slope: 0.346 pp per +1 pp in 2024. Outside-range full-fit predictions: 19/156; high-leverage flags: 3; Cook flags: 15. Groups with n < 5: Information and cultural industries, Finance and insurance.
- **sensitivity_AE**: n = 193; excluded = 15; design rank 29/29; references: Newfoundland and Labrador and Agriculture, forestry, fishing and hunting.
  Prior-adoption slope: 0.448 pp per +1 pp in 2024. Outside-range full-fit predictions: 17/193; high-leverage flags: 0; Cook flags: 15. Groups with n < 5: none.

All 13 regions and 16 industries are listed with support; all within-dimension pairwise contrasts are retained, not just favorable or large results. Non-estimable contrasts have empty estimates. Reference-category coefficients of zero are coding identities, not evidence of no association. n < 5 is a descriptive support flag. Prior-rate range overlap and shared categories flag weak comparison support; overlapping ranges do not establish full common support.

A–D and A–E are separately fitted samples. Differences can reflect sample composition and fit changes; they do not establish selection bias. Published zeros are preserved; no unavailable values are imputed. The 208 candidate segments are not individual firms, and unweighted fits are not national estimates.

Residuals, leverage, Cook's distance, singular values, rank and coding-dependent VIFs are supplied. Diagnostic flags do not trigger removal or assert significance. Regional/industry dependence, survey-estimate uncertainty, sparse groups, possible nonlinearity and predictions outside 0–100 limit interpretation. No causal effects, survey-design confidence intervals or unsupported p-values are claimed.

## Reproduction and review

Run the explicit development CLI documented in docs/fernando_linear_handoff.md. model_configuration.json records the adopted specification; manifest.json pins all seven inputs, configuration, module and output hashes. Coefficients and numerical CSVs retain calculation precision; only the prose table rounds to three decimals. Independent peer review and shared main.py integration remain team integration tasks. This run does not alter upstream acceptance or authorize a future test.
