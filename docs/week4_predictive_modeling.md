# Week 4 predictive modeling

## Scope and adopted specification

Use only accepted, frozen Q2 actual-use observations for the 2024-to-2025 development transition. The target is published 2025 adoption percent; predictors are 2024 adoption percent, canonical geography code and canonical industry code. No planned-use profiles, context variables or future outcomes enter this model.

`config/week4_model_configuration.json` is the exact current specification. Original proposal code was not located in the consulted files/history. This analysis makes no claim of reproducing that original implementation or its preliminary score. Luana requested the current reproducible development analysis on 2026-11-07; recovering the old code is not a prerequisite for this deliverable.

OLS uses an intercept, one additive slope, observed-category reference coding and no interactions or survey/quality weights. Categories are string codes sorted by the fitted encoder; the first observed code is the reference. Scaling is fitted within each training split, and coefficients for the full-development O1.4 handoff are converted back to original units. See [scikit-learn LinearRegression](https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LinearRegression.html).

## Input contract

The loader reads seven explicit fixed-role files: accepted panel CSV, lineage CSV and accepted manifest, plus reconciled development CSV, sensitivity CSV, pair CSV and transition manifest. It checks the independently supplied accepted-manifest digest, chained file hashes, acceptance/freeze, schemas, unique 2024/2025 keys, full 416-row candidate panel, endpoint values/quality flags, sample membership and canonical 13-region/16-industry dimensions. Metadata-member order is immaterial; duplicate, missing, non-string and unknown members fail. Codes remain strings, including composite industry codes.

The input validator does not fit models or change official-input status. The execution runner separately records the explicit request and the transition-export selection for this analysis. Upstream acceptance/transition records are never rewritten. The model output manifest records that upstream `official_model_input` was false while these reconciled files were selected for this run. This is transparent provenance, not a claim of group merge/acceptance.

A–D primary eligibility is required at both endpoints; A–E sensitivity is fitted separately. Published zeros are retained, and unpublished observations are excluded without imputation. Actual counts are derived and reconciled: 208 candidates, 156 primary and 193 sensitivity.

## Predictive evaluation

Four models use exactly matched outer region-held-out folds:

| Model | Training rule |
| --- | --- |
| Training mean | Mean 2025 target in the training fold only. |
| Persistence | Use the segment's published 2024 adoption as the prediction. |
| Linear | OLS with the three Core predictors and intercept. |
| Ridge | SVD solver; alpha from 0.1, 1 or 10 selected by pooled inner region-held-out MAE; smallest alpha within 1e-10 of best. |

All preprocessing is fitted inside its training split, including inner Ridge tuning. The outer target never enters preprocessing, tuning or fitting. An unseen geography uses the training reference code and has no learned regional effect. Thus regional holdout performance depends on this declared convention and is not temporal forecasting validation. A fold's missing industry is treated the same way and recorded. Fit warnings, ranks, coefficient names/scales, references and train/held-out IDs are retained.

MAE/RMSE pool segment-level errors; they are not averages of region scores. R-squared is undefined for fewer than two observations or a constant target. Group metrics include sample sizes; n < 5 is a descriptive warning. Matched improvements against persistence are reported without a usefulness/significance threshold. A–D/A–E differences include sample-composition and refitting effects.

Raw predictions, residuals and metrics are never clipped. A 1e-10 percentage-point band distinguishes numerical boundary effects from materially outside-range predictions. It is not survey uncertainty or a substantive tolerance.

## O1.4 full-development Linear fits

Fit once on all primary pairs and once on all sensitivity pairs using the same OLS family and transformation as the evaluation. These fits provide descriptive adjusted coefficients and pairwise within-dimension contrasts; they are not averaged cross-validation coefficients. Their fitted residuals and training metrics are explicitly separated from held-out performance.

Export all 13 regions and 16 industries with support, and all 198 pairwise contrasts per sample. Empty/non-estimable comparisons have empty estimates. Test estimability through the design row space, not the fact that a numerical solver returned a coefficient. Original-unit coefficients reconstruct the raw fitted values. Intercept interpretation is the reference region and industry at 0% prior adoption. Reference zero coefficients are coding identities.

Residual exports include leverage, internally studentized residuals and Cook's distance. Full diagnostics include rank, singular values, condition numbers, residual degrees of freedom and coding-dependent individual-column VIFs. Conventional 2p/n and 4/n flags prompt inspection only; no row is automatically removed. Perfect numerical fits/unit leverage/no residual degrees of freedom have undefined influence statistics. See [OLS influence diagnostics](https://www.statsmodels.org/stable/generated/statsmodels.stats.outliers_influence.OLSInfluence.html) and [VIF definition](https://www.statsmodels.org/stable/generated/statsmodels.stats.outliers_influence.variance_inflation_factor.html).

No survey-design standard errors, p-values, confidence intervals or causal claims are manufactured. Aggregate segment dependence, sparse groups and weak common support remain interpretation limitations.

## Reproduction, tests and publication

See `docs/fernando_linear_handoff.md` for the complete development CLI. Install `requirements_week4.txt` for figure rendering; the historical `requirements_week4_synthetic.txt` supplies numerical/unit-test dependencies. Run:

```bash
python -B -m unittest discover -s tests -p 'test*model*.py' -v
python -B -m src.predictive_modeling --synthetic-demo --output-dir /tmp/week4-fresh-synthetic
```

Output directories must be fresh. All files are staged, the hash manifest is written last and the complete directory is renamed into place. A render/export failure leaves no partial published bundle. Exact PNG/SVG bytes can vary by rendering environment; numeric values, input/configuration/module hashes and environment versions are recorded.

The existing separate workflow runs unit tests and an invented-data CLI without accessing accepted project files. New handoff tests cover mathematical coefficient recovery, contrast direction, non-estimability, leverage/influence, sample support, raw outside-range predictions, configuration restrictions and validation-before-fit.

Assigned branch remains `feature/predictive-modeling`. No Git operation is run by the analysis. Local completion is distinct from peer review, PR acceptance and shared `main.py` integration. The sealed 2025-to-2026 evaluation remains separate work.

## Visual review and presentation

The development diagnostic panels use 11-pt minimum text at 11 x 8 inches and 300 dpi, also exported as SVG. scripts/render_handoff_charts.py verifies result hashes before rendering two coefficient views and a matched predictive comparison, with 11-pt minimum text and bounding-box checks. scripts/build_handoff_summary_pdf.py combines these with the diagnostic panels in a six-page landscape PDF; its minimum effective figure text remains above 8.5 pt. Presentation generation does not refit models. Both scripts record their source/output hashes separately from the analytical model manifest.

The additional independent reviewer now recomputes all 1,396 held-out predictions and 936 inner Ridge fits using manual NumPy designs/normal equations, alongside the full-fit and statsmodels diagnostics checks. The malformed-configuration settings guard is regression-tested. These review refinements leave all ten analytical CSVs byte-identical.
