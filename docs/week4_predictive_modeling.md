# Week 4 predictive modeling

## Scope and adopted specification

Use only accepted, frozen Q2 actual-use observations for the 2024-to-2025 development transition. The target is published 2025 adoption percent; predictors are 2024 adoption percent, canonical geography code and canonical industry code. No planned-use profiles, context variables or future outcomes enter this model.

`config/week4_model_configuration.json` is the exact current specification. Original proposal code was not located in the consulted files/history. This analysis makes no claim of reproducing that original implementation or its preliminary score. Luana requested the current reproducible development analysis on 2026-11-07; recovering the old code is not a prerequisite for this deliverable.

OLS uses an intercept, one additive slope, observed-category reference coding and no interactions or survey/quality weights. Categories are string codes sorted by the fitted encoder; the first observed code is the reference. Scaling is fitted within each training split, and coefficients for the full-development O1.4 handoff are converted back to original units. See [scikit-learn LinearRegression](https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LinearRegression.html).

### Specification record and review state

The methodological resolution is to use the explicit current OLS specification, rather than infer missing proposal settings or claim reproduction of the preliminary proposal metrics. This resolution is recorded in [week4_model_configuration.json](../config/week4_model_configuration.json) and [week4_pending_decisions.json](../config/week4_pending_decisions.json). It describes the implemented analysis; peer acceptance of this specification remains a PR review decision. No new acceptance or execution approval is established by this documentation.

| Component | Adopted setting |
| --- | --- |
| Unit and outcome | One aggregate region-industry transition; published 2025 Q2 actual adoption percent. |
| Regression predictors | Published 2024 Q2 actual adoption percent, geography code and industry code; no target-derived predictors, planned-use profiles or context variables. |
| Linear estimator | Ordinary least squares with an intercept and additive main effects; no regularization. |
| Ridge estimator | Same regression design and intercept; positive L2 regularization with solver=svd and an unpenalized intercept. |
| Weights and missing data | Equal weight per eligible segment; no survey/quality weights or imputation. |
| Sample handling | Primary A-D (156 pairs) and sensitivity A-E (193 pairs), fitted and evaluated separately. |
| Prediction output | Original predicted values, including values outside 0-100; no clipping. Numerical range flags follow the separate documented tolerance. |

### Preprocessing and coefficient units

Only the prior-adoption predictor is centered and scaled, using StandardScaler fitted on the current training rows. The target remains in percentage units. Geography and industry use OneHotEncoder(drop=first, handle_unknown=ignore): observed string codes are sorted separately for each dimension, the first code is omitted as the reference, and the retained indicators remain 0/1 without standardization. Missing or unpublished endpoints are excluded by eligibility before fitting; they are never filled with zero.

Every outer and inner fit learns its own scaling statistics, observed categories and references from its training data. A category absent from that training set receives the all-zero code at prediction time, so no category-specific effect has been estimated for it. In particular, an entirely held-out region receives no learned regional effect; this is a reference-coding convention, not an estimate of that region's effect or a national-average effect.

Predictive fold coefficients for the numeric feature are per training standard deviation and are recorded with that scale in fit_evidence.json. The separate full-development OLS exports reverse the numeric scaling: the prior-adoption slope is in outcome percentage points per +1 percentage point of prior adoption, and category coefficients are adjusted percentage-point differences from the recorded reference. The intercept is also returned to original predictor units. Reference codes can differ by training fold; the two current full-development OLS fits both use geography 10 and industry 11. Ridge penalization depends on this declared scaling and reference-coded design, so its coefficients must not be treated as invariant to a different encoding.

## Input contract

The loader reads seven explicit fixed-role files: accepted panel CSV, lineage CSV and accepted manifest, plus reconciled development CSV, sensitivity CSV, pair CSV and transition manifest. It checks the independently supplied accepted-manifest digest, chained file hashes, acceptance/freeze, schemas, unique 2024/2025 keys, full 416-row candidate panel, endpoint values/quality flags, sample membership and canonical 13-region/16-industry dimensions. Metadata-member order is immaterial; duplicate, missing, non-string and unknown members fail. Codes remain strings, including composite industry codes.

The [exact input inventory and connections](fernando_linear_handoff.md#exact-input-inventory-and-connections) lists all seven repository paths, their roles and their recorded states. The canonical source files are under data/processed/; the three selected model exports retain their historical data/interim/week3_transitions_provisional_v4/ directory; their exact manifest is data/reference/week4_modeling/transition_manifest.json. The accepted release manifest fingerprints the panel and lineage, the transition manifest links that same accepted release to the exports, and the result manifests record all seven input fingerprints. No source copies need to be renamed, overwritten or regenerated to reproduce this handoff.

The input validator does not fit models or change official-input status. The execution runner separately records the explicit request and the transition-export selection for this analysis. Upstream acceptance/transition records are never rewritten. The model output manifest records that upstream `official_model_input` was false while these reconciled files were selected for this run. This is transparent provenance, not a claim of group merge/acceptance.

In particular, the preserved transition manifest records `transition_review_status=PENDING_REVIEW` alongside `official_model_input=false`. Its accepted/frozen source state must not be mistaken for a completed official-export selection review. The result manifest distinguishes `upstream_official_model_input=false`, `transition_exports_selected_for_this_run=true` and `upstream_records_changed=false`. See [accepted source versus selected model exports](fernando_linear_handoff.md#accepted-source-versus-selected-model-exports). Dataset acceptance and matching fingerprints are not evidence of execution authorization or completed operational checks.

A–D primary eligibility is required at both endpoints; A–E sensitivity is fitted separately. Published zeros are retained, and unpublished observations are excluded without imputation. Actual counts are derived and reconciled: 208 candidates, 156 primary and 193 sensitivity.

The primary sample excludes 52 candidates; sensitivity excludes 15 and includes all primary pairs plus 37 additional pairs. The [eligibility and reconciliation rules](fernando_linear_handoff.md#eligibility-and-reconciliation) define the numeric-value and endpoint-flag requirements, seven-column export schema and primary exclusion reasons. The reader checks pair identities, values and membership, not only the three totals. Earlier-export agreement is a pipeline consistency check, not independent source validation.

### Adapter validation and regression coverage

The adapter is load_accepted_development_inputs in [predictive_modeling.py](../src/predictive_modeling.py); it returns primary_rows, sensitivity_rows, pair_rows, labels and evidence. It does not fit a model or write files. run_predictive_modeling calls it before model evaluation or full-development OLS fitting. A failed input check raises an error instead of substituting missing values, silently dropping records or continuing with partial inputs.

[test_model_inputs.py](../tests/test_model_inputs.py) covers the accepted-state/hash chain, CSV schemas, allowed years/codes, endpoint values/flags and primary/sensitivity membership. Additional regressions reject contradictory freeze/acceptance records, missing or duplicate lineage/pair keys, eligible pairs omitted even when hashes/counts are updated, incorrect manifest counts, missing files and symbolic-link inputs. The symlink-specific check may be skipped if the test environment cannot create symlinks. Published zero and 0.0 remain numerically equivalent without changing their source text; unpublished endpoints stay empty and excluded.

The invented fixture deliberately contains 206 primary and 207 sensitivity pairs, so its tests cannot pass merely by hard-coding the real sample's 156/193 totals. The opt-in AcceptedIntegrationTests uses the explicitly supplied accepted handoff and verifies the actual 208/156/193 counts, all seven recorded input hashes, unchanged input bytes and preserved official-selection/authorization flags. It instruments the adapter's Path.read_bytes calls and forbids the model evaluation, pipeline factory and full-fit functions during that validation. These are application-level checks, not evidence of operating-system isolation or independent execution approval.

Run the adapter-only suite with python -B -m unittest discover -s tests -p test_model_inputs.py -v. To include the accepted-file integration, supply DAMO_WEEK4_ACCEPTED_ROOT and DAMO_WEEK4_ACCEPTED_MANIFEST_SHA256 explicitly; otherwise that integration is skipped. The handoff root must contain data/processed/ with the three canonical source files and development_transitions/ with the three transition CSVs and transition_manifest.json. These test inputs are a development-only handoff, not a directory containing protected outcomes. No change to the adapter implementation, accepted data, configuration or recorded model outputs is needed for this regression coverage.

## Predictive evaluation

Four models use exactly matched outer region-held-out folds:

| Model | Training rule |
| --- | --- |
| Training mean | Mean 2025 target in the training fold only. |
| Persistence | Use the segment's published 2024 adoption as the prediction. |
| Linear | OLS with the three Core predictors and intercept. |
| Ridge | SVD solver; alpha from 0.1, 1 or 10 selected by pooled inner region-held-out MAE; smallest alpha within 1e-10 of best. |

### Ridge tuning and separation from O1.4

For each sample and each outer held-out region, tune alpha using only the remaining outer-training rows. For each candidate in [0.1, 1.0, 10.0], leave one represented training region out in turn, fit a fresh preprocessing/regression pipeline on the inner-training rows and collect all inner-held-out predictions. Compute one pooled MAE across those predictions, rather than an unweighted mean of regional MAEs. Select the smallest alpha whose pooled MAE is within 1e-10 percentage points of the best score, then fit that Ridge pipeline on all outer-training rows and predict the untouched outer region. No outer-held-out targets or 2026 outcomes enter tuning. Alpha is selected separately for each outer fold and sample; the grid is an adopted candidate set, not a claim of global optimality or a final temporal-model selection. ridge_tuning.json and fit_evidence.json retain scores, chosen alphas and training/held-out membership.

The four-method comparison uses matched held-out predictions within each sample. O1.4 instead uses one additional full-development OLS fit per sample for adjusted descriptive associations. Those full-fit coefficients are not averages of fold coefficients, and their in-sample residuals are not out-of-sample validation results. This contribution does not fit a final full-development Ridge model for a 2026 test or claim that the regional validation is that test.

All preprocessing is fitted inside its training split, including inner Ridge tuning. The outer target never enters preprocessing, tuning or fitting. An unseen geography uses the training reference code and has no learned regional effect. Thus regional holdout performance depends on this declared convention and is not temporal forecasting validation. A fold's missing industry is treated the same way and recorded. Fit warnings, ranks, coefficient names/scales, references and train/held-out IDs are retained.

MAE/RMSE pool segment-level errors; they are not averages of region scores. R-squared is undefined for fewer than two observations or a constant target. Group metrics include sample sizes; n < 5 is a descriptive warning. Matched improvements against persistence are reported without a usefulness/significance threshold. A–D/A–E differences include sample-composition and refitting effects.

Raw predictions, residuals and metrics are never clipped. A 1e-10 percentage-point band distinguishes numerical boundary effects from materially outside-range predictions. It is not survey uncertainty or a substantive tolerance.

## Development execution evidence and outstanding readiness review

The recorded development run has real_data_fitted=true and status=COMPLETED_DEVELOPMENT_HANDOFF_PENDING_PEER_REVIEW. Its outputs already exist; documenting them is not a new model run. The [execution review](../outputs/validation/week4_modeling/execution_review.json) checks existing artifacts without fitting models and separates analytical consistency from operational readiness.

| Requirement | Available record | Current interpretation |
| --- | --- | --- |
| Accepted inputs | Accepted release manifest, exact transition manifest and seven hashes in the result manifest. | File identity, release state and sample consistency are checked. Official transition-export selection remains a separate review record. |
| Model specification | Adopted configuration, generated configuration copy, configuration_sha256 and module_sha256. | Identifies the current implementation; does not establish exact proposal reproduction. |
| Request to execute | execution_basis in the configuration/result manifest records Luana's 2026-11-07 request. | Records Luana's request, not independent operational signoff or a team readiness decision. |
| Four-method evaluation | oof_predictions.csv, fold_metrics.csv, fit_evidence.json and ridge_tuning.json. | Separate A-D/A-E evaluations contain 1,396 matched held-out predictions, with training-only transformations and nested Ridge membership evidence. |
| Reproduction | Manifest: Python 3.13.5, NumPy 2.1.3, SciPy 1.15.3 and scikit-learn 1.6.1; pinned requirements and explicit CLI supplied. | Records software/procedure. Synthetic CI does not reproduce or approve project-data execution. |
| Operational boundary | W1-02 protocol and review comments below. | NOT_VERIFIED for this run: no linked OS identity/mount/ACL evidence, denied-file/network results or independent readiness signoff is established in this handoff. |

### Relation to the existing execution protocol

The [W1-02 protocol](W1-02_reviewer_evaluation_protocol.md) requires accepted custody/operator roles, independently approved fingerprints, OS identity and mount/ACL evidence, denied-file/network checks under the actual model-running identity and independent signoff before readiness can be claimed. It also places development reproduction after readiness approval; this contribution cannot treat those requirements as temporal-only. The [PR #6 clarification](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/6#issuecomment-6431305693) left training/selection blocked pending controls. The [dataset-freeze review](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/26#pullrequestreview-5812368272) kept execution separate from dataset acceptance. [Fernando's PR #25 question](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/25#issuecomment-6722008628) asks where execution authorization and operational checks are recorded.

The adapter, tests, hashes and Luana's request do not establish that those operational requirements were met. The result manifest's protected_outcomes_accessed=false is a recorded claim, not an independently verified OS access boundary. Checking artifacts now cannot retrospectively prove the environment of the earlier execution. Existing result manifests remain unchanged; no historical approval is added.

### Separation used in the recorded development run

The implemented separation was an explicit input boundary: the model received the accepted 2024-2025 panel, keyed lineage and release manifest, plus the 2024-to-2025 candidate/primary/sensitivity transition CSVs and their exact manifest. Their identities are recorded by the seven input hashes. The adapter validates the 2024/2025 years and 2024-to-2025 transition IDs, reads only those supplied files and does not scan other folders or import a mixed-year source loader. No 2026 outcome file was supplied as a modeling input.

This work did not establish a dedicated VM or model-specific OS access restriction, nor record denied-file/network checks for the original execution. Consequently, the evidence supports the input selection and development-only model design; it does not establish that other files on the computer were inaccessible or that the earlier operational protocol was fulfilled. No broader claim about prior human exposure to published data is made.

The completed development run and its original outputs are retained. This documentation clarifies the execution boundary and its limitation; it does not change model parameters, rerun the models or establish retrospective operational approval. The applicable controls must be agreed and documented before any future project-data fitting.

To close item 5 fully, the team/reviewer must locate execution-specific evidence and accepted responsibilities, or record an explicit agreed revision of the applicable development-execution arrangement. Until then, operational readiness remains unverified. No custodian/operator is assigned here and the existing protocol is not overridden. The protocol's four-member approval before the temporal test remains a separate future requirement.

Do not repeat project-data fitting solely to fill a documentation gap. Any further run needs a documented applicable execution arrangement before fitting and a fresh destination. New checks would establish evidence for that new execution only. The reproduction CLI below documents the procedure; it does not itself supply execution authorization.

## O1.4 full-development Linear fits

Fit once on all primary pairs and once on all sensitivity pairs using the same OLS family and transformation as the evaluation. These fits provide descriptive adjusted coefficients and pairwise within-dimension contrasts; they are not averaged cross-validation coefficients. Their fitted residuals and training metrics are explicitly separated from held-out performance.

Export all 13 regions and 16 industries with support, and all 198 pairwise contrasts per sample. Empty/non-estimable comparisons have empty estimates. Test estimability through the design row space, not the fact that a numerical solver returned a coefficient. Original-unit coefficients reconstruct the raw fitted values. Intercept interpretation is the reference region and industry at 0% prior adoption. Reference zero coefficients are coding identities.

Residual exports include leverage, internally studentized residuals and Cook's distance. Full diagnostics include rank, singular values, condition numbers, residual degrees of freedom and coding-dependent individual-column VIFs. Conventional 2p/n and 4/n flags prompt inspection only; no row is automatically removed. Perfect numerical fits/unit leverage/no residual degrees of freedom have undefined influence statistics. See [OLS influence diagnostics](https://www.statsmodels.org/stable/generated/statsmodels.stats.outliers_influence.OLSInfluence.html) and [VIF definition](https://www.statsmodels.org/stable/generated/statsmodels.stats.outliers_influence.variance_inflation_factor.html).

No survey-design standard errors, p-values, confidence intervals or causal claims are manufactured. Aggregate segment dependence, sparse groups and weak common support remain interpretation limitations.

## Result validation and interpretation

There are two distinct validation records. The historical [independent_development_review.json](../outputs/validation/week4_modeling/independent_development_review.json) records an alternate-estimator implementation using NumPy, with statsmodels cross-checks available in that run: 1,396 held-out predictions, 936 inner Ridge fits, 272 metric rows and 396 contrasts. That is implementation independence, not independent human approval or OS isolation.

The current [artifact_validation.json](../outputs/validation/week4_modeling/artifact_validation.json) complements it without refitting. The existing verifier now has an explicit --artifacts-only mode: it checks output/configuration hashes, unique matched prediction keys, observed endpoints, cached residual/errors, range flags, outer/inner membership, training-only scaling/categories, baseline formulas, saved-coefficient predictions, pooled/group MAE/RMSE/R-squared and persistence-improvement direction. It also checks original-unit coefficients/contrasts, full-fit residuals, rank/singular values/condition, leverage, defined or undefined studentized residuals/Cook values and coding-dependent VIFs for the full-rank designs. Numeric result comparisons use relative and absolute tolerances of 1e-8; the configured range tolerance and Boolean range flags must match exactly. Required file hashes and complete unique metric/coefficient/contrast/diagnostic keys are checked, so missing or duplicated table rows cannot silently pass. Full-fit diagnostics remain separate from predictive validation.

To repeat only this arithmetic review, without adjusting any model:

~~~bash
python -B scripts/verify_development_handoff.py outputs/model_results/development --artifacts-only
~~~

The historical default of that script performs alternate-estimator refits. The --artifacts-only flag is therefore required for the no-refit procedure described here. Tests forbid calls to that historical fitter and linear-system fitting routines in this mode. Mutation tests change residuals/baseline improvements, remove or duplicate summary rows, remove coefficient/contrast rows or change a prediction's range convention, then update the file hashes; semantic checks must still reject them. The report fingerprints both the result manifest and the validator. Existing analytical outputs and historical validation reports are preserved.

### Reading the results

| Model | Primary A-D MAE (pp) | Primary A-D RMSE (pp) | Sensitivity A-E MAE (pp) | Sensitivity A-E RMSE (pp) |
| --- | ---: | ---: | ---: | ---: |
| Training mean | 6.059 | 7.952 | 9.198 | 11.607 |
| Persistence | 4.469 | 7.169 | 6.449 | 9.926 |
| Linear | 4.997 | 7.061 | 5.799 | 8.113 |
| Ridge | 4.506 | 6.669 | 5.350 | 7.628 |

Within the primary sample, persistence has the lowest MAE; Ridge has the lowest RMSE. Linear's MAE is 0.528 pp higher than persistence, despite a slightly lower RMSE. In sensitivity, Linear's MAE is 0.650 pp lower than persistence and Ridge has the lowest MAE/RMSE. These comparisons are not interchangeable evidence that one model is universally better. The table uses three decimals for presentation; CSV values retain precision. Exported *_reduction_vs_persistence_pp fields use persistence error minus model error, so positive means improvement; the Linear-minus-persistence prose comparison has the opposite sign.

A-D and A-E are different samples with separate fits; their differences do not establish selection bias, causal effects or temporal improvement. Negative R-squared values are valid; undefined values are not replaced by zero. Sparse groups (n < 5), survey-estimate uncertainty, region/industry dependence, unknown-region reference coding and raw predictions outside 0-100 limit interpretation. Influence flags prompt inspection rather than automatic exclusion, and reference-zero coefficients are coding identities. O1.4 coefficients describe adjusted aggregate associations, not business-level causal effects or validated significance. No 2026 predictive performance is claimed, and item 5's operational limitation remains separate from this numerical review.

### Prediction-range limitations by evaluation type

Held-out predictions below zero are counted separately from full-development O1.4 fitted values:

| Evaluation | Model | Primary A-D | Sensitivity A-E |
| --- | --- | ---: | ---: |
| Held-out development predictions | Linear | 52/156 below zero | 43/193 below zero |
| Held-out development predictions | Ridge | 3/156 below zero | 7/193 below zero |
| O1.4 full-development fitted values | Linear | 19/156 outside 0-100 | 17/193 outside 0-100 |

The first two rows come from predictions_below_zero in model_comparison.csv and reconcile to oof_predictions.csv. None of these held-out Linear/Ridge predictions exceeds 100. The O1.4 counts describe a different fit and must not be substituted for held-out counts. Linear's negative held-out predictions are concentrated among lower prior-adoption segments: median 2024 adoption among those predictions is 0.15% in A-D and 0% in A-E, compared with 3.45% and 4.05% among its other held-out predictions. This is a descriptive pattern, not a causal explanation.

Ridge produces fewer negative predictions and has the lowest primary RMSE, while persistence retains the lowest primary MAE. Range violations, MAE and RMSE must be interpreted together; none alone selects the final temporal model. No prediction is clipped, no model is reconfigured and no 2026 result is used for this comparison.

### Repeatability within and between environments

The two recorded synthetic repetitions were byte-identical within the original macOS environment. This is not a cross-platform byte-identity guarantee. A separate assistant-run Linux reproduction of commit 85bc3f3 observed maximum absolute numeric differences of 1.6e-14 from the committed synthetic outputs, with the same flags and counts. It was not a review by a team member. This is one observed comparison, not a bound promised for every environment; the Linux reproduction was not independently repeated by the author.

The artifact verifier uses relative and absolute numeric tolerances of 1e-8. The separate range-classification band is 1e-10 percentage points, with exact convention/Boolean checks. These tolerances have different purposes and are not interchangeable. Input/source artifacts referenced by SHA-256 still require exact bytes; .gitattributes preserves the exact transition manifest and its supplementary findings across line-ending conversions.

## Tableau data handoff

The [Tableau handoff for Model Evaluation](fernando_linear_handoff.md#tableau-handoff-model-evaluation-page) documents the existing result files, exact row grains/keys, field types, labels, sample filters and metric aggregation rules. Use the 8-row model comparison, 1,396-row held-out predictions and 264-row group metrics from outputs/model_results/development/, with the original manifest as provenance. The 104-row fold table, 416-row candidate-membership table and 58-row group-support/label table are supporting sources; no duplicate analytical export is required.

Source acceptance/freeze and result review status are different. Keep A-D/A-E separate, preserve composite string codes, avoid joins that multiply rows, and do not average precomputed RMSE/R-squared or display an unchanged global metric as a filtered score. Predictive displays use held-out rows, not full-fit O1.4 residuals. Retain undefined values, support warnings, raw outside-range predictions and the documented execution limitation. No 2026 temporal outcome is part of this handoff.

Data-level handoff checks do not establish that the Tableau workbook has been imported or rendered correctly. The guide specifies workbook acceptance checks for the visualization owner. Existing result bytes/hashes are preserved; publication of the documentation/review changes requires a separate commit and push by Luana.

The [combined-filter calculations](fernando_linear_handoff.md#combined-filters-and-prediction-level-calculations) define prediction-level n, MAE, RMSE, R-squared and matched persistence improvements. The precomputed group table has only one grouping dimension per row, so arbitrary region/industry intersections require those calculations. Keep the active selection's support, empty/constant-outcome cases and baseline IDs explicit. These are evaluations of saved held-out predictions, not refits on a filtered population.

## Shared entry point and reproducibility scope

[src/main.py](../src/main.py) supplies an explicit shared command interface for this contribution. synthetic-demo executes the four methods on invented data and validates their exports. verify-development connects accepted-input validation, binding to the recorded model run and the arithmetic-only verifier; it has no project-data fitting or temporal-evaluation command. Other team modules/raw-source rebuilds are not silently called or claimed as integrated.

From the repository root, with requirements_week4_synthetic.txt installed:

~~~bash
python -B -m src.main synthetic-demo --output-dir /tmp/capstone-shared-synthetic
python -B -m src.main verify-development --output-dir /tmp/capstone-development-review
~~~

Both destinations must be new. The development command defaults to the exact seven repository paths in the handoff inventory, the recorded configuration/results and independently pinned accepted-manifest SHA-256. Explicit input/result/config overrides are available through --help. It checks the input hashes against the original result manifest, sample counts, configuration content and model-module identity. It also directly matches every full-fit and held-out row to the accepted primary/sensitivity exports: exact pair/model coverage, geography/industry keys and decimal-equal 2024/2025 endpoints. Missing, duplicated or altered observations are rejected before the arithmetic verifier, even if an output hash was updated. Only new verification reports are published; failure leaves no partial report directory. The integration manifest records these row counts and fingerprints the shared entry point, model module, validator, configuration and source result manifest. It never updates upstream acceptance records or supplies operational approval.

[test_model_integration.py](../tests/test_model_integration.py) covers the linked accepted-input/result chain using invented data, no-refit guards, invalid acceptance/configuration, output preservation, failure cleanup, synthetic repeatability and CLI routing. The existing synthetic CI workflow now exercises this shared entry point and watches its source/tests and the standalone verifier. CI still does not execute project-data fitting or establish an isolated environment.

The final integration stage requires an explicit PASSED report in ARTIFACTS_ONLY_NO_REFIT mode, new_model_fitting_performed=false and matching verifier/result-manifest fingerprints. A returned FAILED or unsupported report is rejected, just like an exception; it cannot produce a completed integration report. Regression tests cover these returned-status cases.

The [consolidated eight-item review](../outputs/validation/week4_modeling/integration_review/final_review.json) identifies the current source fingerprints, local test results, evidence for each review item and remaining boundaries. Older verification.json/test-results files are preserved historical records; their earlier test counts are not claims about the current suite. Current peer/official-export acceptance, operational limitations, Tableau workbook checks and whole-project integration are distinguished from the code/data checks completed locally.

The earlier [archive reproduction record](../outputs/validation/week4_modeling/archive_reproduction.json) reports successful reproduction of the modeling CLI with all ten analytical CSVs byte-identical. That historical record is preserved. The new integration evidence under outputs/validation/week4_modeling/integration_review/ concerns synthetic execution and no-refit verification on the currently installed pinned runtime. A fresh dependency installation, new full real-data model execution through the shared entry point and end-to-end integration of all team modules are not claimed. Item 8 is therefore partly demonstrated, with those scope limits and item 5's operational explanation explicit rather than relabeled as complete.

## Reproduction, tests and publication

See `docs/fernando_linear_handoff.md` for the complete development CLI. Install `requirements_week4.txt` for figure rendering; the historical `requirements_week4_synthetic.txt` supplies numerical/unit-test dependencies. Run:

```bash
python -B -m unittest discover -s tests -p 'test*model*.py' -v
python -B -m src.predictive_modeling --synthetic-demo --output-dir /tmp/week4-fresh-synthetic
```

Output directories must be fresh. All files are staged, the hash manifest is written last and the complete directory is renamed into place. A render/export failure leaves no partial published bundle. Exact PNG/SVG bytes can vary by rendering environment; numeric values, input/configuration/module hashes and environment versions are recorded.

The existing separate workflow runs unit tests and an invented-data CLI without accessing accepted project files. New handoff tests cover mathematical coefficient recovery, contrast direction, non-estimability, leverage/influence, sample support, raw outside-range predictions, configuration restrictions and validation-before-fit.

For the specification audit, compare the parsed JSON content of the adopted configuration with outputs/model_results/development/model_configuration.json. The generated copy uses normalized JSON formatting, so identical settings do not imply byte-identical files. The result manifest's configuration_sha256 fingerprints that generated copy; module_sha256 fingerprints the modeling implementation. The tuning and fit-evidence files record the realized fold-specific settings. Existing tests check configuration restrictions, training-only transformations, exclusion of held-out targets from tuning, the smallest-alpha tie rule and recovery of original-unit OLS coefficients. Documentation changes do not change those numerical settings or require refitting the recorded results.

Assigned branch remains `feature/predictive-modeling`. No Git operation is run by the analysis. Local completion is distinct from peer review and PR acceptance; the shared entry point has the limited integration scope documented above. The sealed 2025-to-2026 evaluation remains separate work.

## Visual review and presentation

The development diagnostic panels use 11-pt minimum text at 11 x 8 inches and 300 dpi, also exported as SVG. scripts/render_handoff_charts.py verifies result hashes before rendering two coefficient views and a matched predictive comparison, with 11-pt minimum text and bounding-box checks. scripts/build_handoff_summary_pdf.py combines these with the diagnostic panels in a six-page landscape PDF; its minimum effective figure text remains above 8.5 pt. Presentation generation does not refit models. Both scripts record their source/output hashes separately from the analytical model manifest.

The historical alternate-estimator review records the 1,396 held-out predictions and 936 inner Ridge fits using manual NumPy designs/normal equations, alongside full-fit and statsmodels checks. The later arithmetic-only review uses --artifacts-only and performs no new fitting. These evidence layers are separate from peer approval. The malformed-configuration guard is regression-tested, and all ten original analytical CSVs remain unchanged.
