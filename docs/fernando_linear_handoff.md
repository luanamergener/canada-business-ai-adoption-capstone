# Fernando: Linear handoff for O1.4

This package answers the requested descriptive adjusted-association analysis using the accepted 2024–2025 development data. The outcome is 2025 actual AI adoption; the controls are 2024 actual adoption, region and industry. Rows represent aggregate region–industry segments, not individual businesses.

## Visual summary

Start with the six-page landscape PDF in presentation/Linear_Handoff_Visual_Summary.pdf inside the archive (or output/pdf/ in this local source package). It contains the model-comparison table, region and industry coefficient views, predictive comparison and both diagnostic panels. Five figures are also provided in PNG (300 dpi) and SVG. Figure source text is at least 11 pt; its smallest effective size in the PDF is approximately 8.76 pt. All six PDF pages were rendered and visually inspected.

The three presentation figures are derived from the checked CSVs without refitting. Their backing points, exact source-manifest hash and clipping/font checks are in presentation/presentation_manifest.json. The original diagnostic panels now use larger fonts. Numerical CSVs are unchanged by these presentation improvements.

## Files to use

| File in the development result directory | Purpose |
| --- | --- |
| findings.md | Read first: scope, predictive summary and interpretation limits. |
| linear_coefficients.csv | Original-unit OLS coefficients, both reference categories, labels, units and support. Filter by sample before use. |
| linear_contrasts.csv | Every region–region and industry–industry adjusted comparison, with direction, estimability and support. |
| linear_group_support.csv | Included/excluded counts for all 13 regions and 16 industries; prior-rate ranges and n < 5 flags. |
| sample_membership.csv | All 208 candidate pairs in each sample, endpoint flags, inclusion and exclusion reason. |
| linear_residuals.csv | Full-fit observed/fitted values, residuals, leverage, internally studentized residuals and Cook's distance. |
| linear_diagnostics.json | Rank, condition numbers, VIFs, references, fitted IDs, scaling, original/transformed coefficients and residual summaries. |
| linear_diagnostics_primary_AD.png / .svg | Primary residual, Q–Q, leverage and influence panels; backing rows are in linear_residuals.csv. |
| linear_diagnostics_sensitivity_AE.png / .svg | The same views for the separately fitted sensitivity sample. |
| model_comparison.csv | Matched region-held-out prediction errors for all four methods. These are not the full-fit training errors. |
| group_metrics.csv, fold_metrics.csv | Held-out support/error breakdowns and train/holdout error gaps. |
| oof_predictions.csv | One raw held-out prediction per included pair and model, without clipping. |
| sample_sensitivity.csv | Separate common-pair/additional-pair predictive comparisons. |
| fit_evidence.json, ridge_tuning.json | Fold membership, training-fitted transformations, warnings and nested Ridge tuning evidence. |
| model_configuration.json, accepted_input_verification.json, manifest.json | Exact adopted specification, checked frozen inputs, environment and input/output/module hashes. |

## Tableau handoff: Model Evaluation page

Use the existing files under outputs/model_results/development/. Do not point the page to week4_synthetic_demo or create another copy of the analytical results. This section specifies the data handoff; it does not claim that the Tableau workbook has been imported, rendered or tested.

### Sources, row grain and keys

| Existing source | Rows in this release | One row represents / unique key | Intended use |
| --- | ---: | --- | --- |
| [model_comparison.csv](../outputs/model_results/development/model_comparison.csv) | 8 | sample + model; group_type=overall and group_code=all | Four-method overall MAE/RMSE/R-squared comparison, separately for each sample. |
| [oof_predictions.csv](../outputs/model_results/development/oof_predictions.csv) | 1,396 | sample + model + transition_id; fold_id identifies the reserved region | Observed versus held-out prediction, residuals/errors and prediction-range inspection. |
| [group_metrics.csv](../outputs/model_results/development/group_metrics.csv) | 264 | sample + model + group_type + group_code | Precomputed geography, industry, province/territory-domain and prior-rate-group metrics. |
| [fold_metrics.csv](../outputs/model_results/development/fold_metrics.csv) | 104 | sample + model + held_out_geography | Training/held-out sample sizes, errors and their gaps. |
| [sample_membership.csv](../outputs/model_results/development/sample_membership.csv) | 416 | sample + transition_id | All 208 candidate segments per sample, endpoint quality flags, inclusion and exclusions. |
| [linear_group_support.csv](../outputs/model_results/development/linear_group_support.csv) | 58 | sample + dimension + code | Region/industry labels and support. Treat its support fields as sample descriptors, not weights. |
| [manifest.json](../outputs/model_results/development/manifest.json) | One JSON record | Recorded model-result release | Input/output hashes, software/configuration/module identity, sample counts and result status; provenance rather than a prediction fact table. |

Keep these different row grains separate. Joining an overall metric to every prediction repeats that metric; joining group tables without group_type can multiply records or combine different denominators. A row count of 1,396 is four models across 156 + 193 included pairs, not 1,396 distinct businesses. The sample column is essential because primary pairs also occur in sensitivity.

### Codes, labels and relationships

Keep geography_code, industry_code, group_code, transition_id, fold_id and code as strings, including industry codes such as 31-33 and 44-45. Use sample labels Primary A-D (full sample n=156) and Sensitivity A-E (full sample n=193), and model labels Training mean, Persistence, Linear regression and Ridge regression. Display the actual selected n separately when filters reduce the sample.

| Field family | Import/display type |
| --- | --- |
| sample, model, group_type, r2_status and identifier/code fields | Text categories; preserve codes exactly. |
| n, n_train, n_held_out and support/range counts | Integers; retain the stated row grain and denominator. |
| Adoption, prediction, error, MAE, RMSE and R-squared values | Decimal measures with the units below; blank numeric cells remain null. |
| small_group, included and prediction range flags | Boolean True/False. Check CSV inference instead of treating both text values as an affirmative flag. |

For names, use two separately filtered views of linear_group_support.csv: dimension=geography_code gives 26 unique sample/code labels; dimension=industry_code gives 32. Match each view on sample plus the corresponding geography_code or industry_code. For group_metrics, geography and industry rows use the appropriate filtered view on sample/group_code; never interpret a code without its dimension. Code 11, for example, belongs to different geographic and industrial categories. Province/territory-domain and prior-rate labels are separate: provinces, territories, zero (2024 adoption=0%) and nonzero (2024 adoption>0%).

The label lookup must resolve to exactly one label per row. Recheck prediction and metric keys/counts after attaching labels; this enrichment must not duplicate or remove observations. Keep candidate membership separate when displaying exclusions, because excluded pairs are absent from the prediction file.

### Filters, aggregation and display rules

- Select one sample before comparing models; do not pool primary and sensitivity or treat them as disjoint populations.
- For a precomputed metric, display the single row matching sample/model and, where relevant, group_type/group_code. Do not sum or take a simple average of precomputed MAE, RMSE or R-squared. Choose the group_type explicitly; the same segment participates in multiple groupings.
- Overall model_comparison metrics remain overall metrics. A region/industry filter must either select the corresponding precomputed group or recompute the metric from the matching oof_predictions rows. Do not relabel the global value as a filtered result. Multiple-group selections likewise require an appropriate prediction-level recalculation, not an average of group scores.
- Adoption/prediction fields are stored in percentage units: 20 means 20%, not 0.20. Use a percent suffix without multiplying values by 100; raw model predictions can fall outside 0-100. MAE/RMSE/residuals are in percentage points, squared_error_pp2 is in squared percentage points, and R-squared is unitless. Residual=observed minus predicted.
- Keep published zero as zero, undefined R-squared empty with r2_status available, and raw predictions outside 0-100 visible. Do not replace empty values with zero or clip negative predictions. Positive *_reduction_vs_persistence_pp means lower model error; negative means higher error.
- Show n, denominator_basis and small_group where available. n < 5 is a support warning, not a significance threshold. For a fold, distinguish n_train from n_held_out. Count unique transitions for segment totals; prediction row counts include one row per model.
- O1.4 linear_coefficients/linear_residuals are full-development descriptive outputs. They must not be substituted for oof_predictions or presented as held-out performance.

### Combined filters and prediction-level calculations

group_metrics.csv contains one grouping dimension per row. It does not contain every geography-by-industry intersection or arbitrary multi-region/multi-industry selection. For such selections, filter oof_predictions within one sample and calculate each model's metric over exactly the same selected transition IDs. Do not combine separately precomputed region and industry scores. The following calculations evaluate saved held-out predictions; they do not retrain the models for the filtered population.

- n = number of selected unique transitions per model.
- MAE = sum(abs(observed - predicted)) / n.
- RMSE = sqrt(sum((observed - predicted)^2) / n).
- R-squared = 1 - sum((observed - predicted)^2) / sum((observed - mean(observed))^2), using the selected sample's observed mean. Leave it undefined when n < 2 or all selected observed values are equal. Negative values are valid.
- Persistence improvement = selected persistence error minus selected model error, calculated on those same IDs. Keep the matching persistence rows available for the calculation even if only the challenger is displayed.

An empty selection has n=0 and undefined metrics, not zero error. Recalculate the n < 5 support warning for custom selections; an unfiltered small_group flag does not describe a narrower selection. Keep the global 156/193 sample sizes distinguishable from the active selection's n. Validate these calculations and filter interactions inside the workbook before accepting the page.

### Status, provenance and acceptance checks

Use an explicit page note: "Development evaluation: Q2 actual AI adoption, 2024-to-2025 transitions, region-held-out validation. Primary A-D and sensitivity A-E are separate. This is not the 2026 temporal test."

The manifest records dataset_version=development-panel-v1 and dataset_frozen=true for the source release, but the result status is COMPLETED_DEVELOPMENT_HANDOFF_PENDING_PEER_REVIEW. data_kind=ACCEPTED_DEVELOPMENT_2024_2025 identifies the accepted source scope; it does not mean that the models or operational controls have been approved. Keep the [execution explanation](#execution-status-and-limits) accessible from the handoff. Do not add 2026 segment outcomes to charts, tooltips, extracts or downloads. The team's [visual standards, Draft v0.2](visual_standards.md) cover quality/coverage encoding; they do not supply an approved model-comparison palette.

Before workbook acceptance, confirm: 8 unique overall metric rows; 264 unique group rows; 1,396 unique prediction keys; 104 unique fold rows; 416 candidate-membership rows; all labels resolve once; imported values match the CSVs; sample/model/group filters use the intended denominator; undefined values and small-group warnings display correctly. Verify the manifest hashes and the [artifact validation report](../outputs/validation/week4_modeling/artifact_validation.json). Angelyza's workbook-level import, filter, tooltip and rendering checks remain part of dashboard integration. Documentation preparation is not a commit, PR merge or Tableau publication, and does not revise the analytical files or their original manifest.

## Model and units

The two full-development models are fitted separately:

2025 adoption (%) = intercept + beta × 2024 adoption (%) + region indicators + industry indicators

- Primary **primary_AD**: both endpoint flags A–D; **156 pairs**.
- Sensitivity **sensitivity_AE**: both endpoint flags A–E; **193 pairs**.
- Equal weight per segment; no interactions, precision weights, clipping or missing-value imputation.
- References in both fits: **Newfoundland and Labrador (10)** and **Agriculture, forestry, fishing and hunting (11)**. They follow sorted code order, not observed outcomes.
- Prior-adoption slope: change in fitted 2025 adoption in percentage points per **+1 percentage point** of 2024 adoption.
- Category coefficient: adjusted percentage-point difference from its reference. Reference zeros are coding identities.
- Intercept: fitted 2025 adoption for the reference region and industry at 0% prior adoption; not a national mean.
- Every pairwise contrast is **first category minus second category**, controlling for 2024 adoption and the other categorical dimension. The additive model has one common prior slope.

All 198 within-dimension contrasts per sample are retained, including negative/small comparisons. Check estimability, group sizes, small-group flags, shared other-dimension categories and prior-range overlap before interpreting a comparison. Overlap of ranges is only a coarse support check. A group with n < 5 is flagged rather than silently dropped; that threshold is a descriptive convention.

The full-development fits provide associations. Do not average the cross-validation fold coefficients into one regional or industry effect. Do not present their in-sample error as predictive validation. The primary and sensitivity fits use different sample compositions and must remain separately labeled.

## Configuration and proposal history

The original proposal Linear source/configuration was not located in the files and Git history consulted. The current explicit OLS specification is adopted and reproducibly recorded here; recovering the old code is not required for this handoff. This package does **not** assert identical reproduction of the preliminary proposal metrics.

The documented current implementation controls for the three proposed Core predictors. Numeric scaling is fitted within each training split and reversed for coefficient export. Reference coding is fitted on observed categories, with lexicographically sorted string codes. In regional holdout prediction, an unseen region receives the training reference code and has no learned region effect. This limitation is recorded; regional holdout scores are not a 2025-to-2026 temporal test.

The complete [specification record and review state](week4_predictive_modeling.md#specification-record-and-review-state) and [preprocessing and coefficient units](week4_predictive_modeling.md#preprocessing-and-coefficient-units) document the implemented resolution. Only prior adoption is standardized; category indicators remain 0/1. No interactions, sample weights, imputation or prediction clipping are used. This is an explicit adopted implementation awaiting normal peer review, not a claim that the original proposal configuration has been recovered or that review approval has already been given.

For predictive comparison, the training-mean baseline uses only training targets, persistence copies the prior published rate, and Linear/Ridge share the same three predictors. Ridge uses solver=svd, an unpenalized intercept and alpha candidates [0.1, 1.0, 10.0]. Within each outer-training set and sample, inner region holdouts select the smallest alpha within 1e-10 percentage points of the best pooled inner MAE. Preprocessing is refitted inside every inner split. The outer-held-out region and all 2026 outcomes remain outside tuning. See [Ridge tuning and separation from O1.4](week4_predictive_modeling.md#ridge-tuning-and-separation-from-o14) for the full procedure and its limits; Ridge results are predictive comparisons, not the source of the O1.4 OLS coefficients.

The configuration copied to model_configuration.json in the development results has the same parsed JSON content as config/week4_model_configuration.json. Its normalized formatting differs, so the result manifest fingerprints the generated copy rather than asserting identical file bytes; it also fingerprints the modeling module. ridge_tuning.json and fit_evidence.json record realized fold settings. These records identify what was executed without requiring any change to the existing configuration or model outputs.

## Diagnostics and interpretation

Both full designs have 29 columns including the intercept; rank, condition numbers and VIFs are reported rather than presumed. Individual dummy-column VIFs depend on reference coding. Leverage > 2p/n and Cook's distance > 4/n are inspection flags, not automatic exclusions or significance decisions. Undefined influence statistics remain empty for perfect numerical fits, unit leverage or no residual degrees of freedom.

No causal claims, unsupported p-values or survey-design confidence intervals are supplied. These aggregate published estimates have quality/survey uncertainty and possible regional/industry dependence; sparse support and model specification limit interpretation. Unweighted fits are not national business-weighted estimates.

The development comparison uses matched outer regional holdouts with training-only preprocessing and nested Ridge tuning. Raw predictions outside 0–100 are retained and flagged. The primary comparison against persistence and the A–E sensitivity results are both reported, without selecting favorable metrics or outcomes.

### Prediction-range and repeatability context

Held-out Linear predictions below zero number 52/156 in A-D and 43/193 in A-E; Ridge has 3/156 and 7/193. These are the model_comparison.csv prediction counts, not the O1.4 full-fit outside-range counts of 19/156 and 17/193. See [prediction-range limitations](week4_predictive_modeling.md#prediction-range-limitations-by-evaluation-type) for the distinction and the lower-prior-adoption pattern. Ridge's smaller number of negative predictions and lower RMSE do not override persistence's better primary MAE or independently determine model selection.

Synthetic byte identity was verified only across repetitions within the original environment. The separate assistant-run Linux reproduction (maximum numeric difference 1.6e-14, matching flags/counts) is recorded separately from the verifier's tolerances and is not a general cross-platform guarantee or a review by a team member. See [repeatability within and between environments](week4_predictive_modeling.md#repeatability-within-and-between-environments).

## Review clarifications for Fernando

1. **Exact transition manifest.** It is committed at [data/reference/week4_modeling/transition_manifest.json](../data/reference/week4_modeling/transition_manifest.json), introduced by commit d1b48267dc53905eb57962ba8b104f3492c0e9d8. Its SHA-256 is e650ce7bc7350db96f7a25064c6eb62e2043933d7c58d17728330c1191f55238. The [immutable GitHub link](https://github.com/luanamergener/canada-business-ai-adoption-capstone/blob/d1b48267dc53905eb57962ba8b104f3492c0e9d8/data/reference/week4_modeling/transition_manifest.json) identifies the exact bytes; the input inventory and reproduction command below identify the matching CSVs. No new archive is required.
2. **Execution request and operational evidence.** execution_basis in config/week4_model_configuration.json and the original model-result manifest records Luana's request dated 2026-11-07. The [execution review](../outputs/validation/week4_modeling/execution_review.json) and [recorded separation explanation](week4_predictive_modeling.md#separation-used-in-the-recorded-development-run) document the seven explicit 2024-2025 inputs, year/hash checks and preserved results. No 2026 outcome file was supplied to the model, but this contribution did not establish a dedicated OS/VM denial boundary or record the protocol's denied-file/network checks and independent readiness signoff. Those requirements are not presented as fulfilled. The original run is retained with that limitation; this clarification does not provide retrospective approval.

These answers clarify the available evidence, not the reviewer's acceptance decision. The operational question requires the team's documented resolution as explained in the execution section. The new shared command verifies existing development inputs/results without refitting; synthetic integration and historical CLI reproduction are identified separately below.

The [current consolidated review](../outputs/validation/week4_modeling/integration_review/final_review.json) maps all eight review items to their evidence and scope limits. It also distinguishes current local tests from preserved historical reports. It does not mark operational controls, official-export selection or the Tableau workbook as approved.

## Reproduce

### Shared entry point without project-data refitting

With the pinned numerical dependencies installed, run from the repository root:

~~~bash
python -B -m src.main verify-development --output-dir /tmp/capstone-development-review
~~~

This executes input validation -> exact recorded-run binding -> arithmetic result review, then writes accepted_input_verification.json, artifact_validation.json and integration_manifest.json in the fresh destination. It reads the existing seven inputs/results and never fits project-data models. The [shared integration scope](week4_predictive_modeling.md#shared-entry-point-and-reproducibility-scope) documents synthetic execution, tests, preserved historical reproduction evidence and the limits of the new checks. The detailed project-data CLI later in this guide remains the recorded reproduction procedure, subject to its execution requirements; it is not automatically executed by this shared command.

### Numerical validation and interpretation

The [result validation and interpretation](week4_predictive_modeling.md#result-validation-and-interpretation) distinguishes the historical alternate-estimator check from the current [no-refit artifact review](../outputs/validation/week4_modeling/artifact_validation.json). The latter checks saved predictions/errors, matched folds, training-only transformation records, baseline comparisons and full-fit diagnostics without refitting or changing outputs. It is technical verification, not a peer approval or evidence of OS isolation.

Primary persistence has the lowest MAE (4.469 pp); primary Ridge has the lowest RMSE (6.669 pp). Linear's primary MAE is 0.528 pp higher than persistence, while its sensitivity MAE is 0.650 pp lower. Sensitivity Ridge has the lowest MAE/RMSE. Report both metrics and samples rather than select a favorable comparison. The CSV reduction fields are persistence minus model error; a positive reduction means lower model error. Descriptive O1.4 coefficients and their in-sample diagnostics remain separate from these held-out scores and from the future temporal test.

Use python -B scripts/verify_development_handoff.py outputs/model_results/development --artifacts-only for the no-refit review. Without that flag, the historical checker performs alternate-estimator refits. No original model output or historical review report is replaced by this clarification.

### Execution status and limits

The four-model development comparison has already been run; its outputs are available for analytical review. The [execution evidence and readiness review](week4_predictive_modeling.md#development-execution-evidence-and-outstanding-readiness-review) identifies the recorded request, accepted inputs, configuration, environment and matched-sample evidence. Its [execution review report](../outputs/validation/week4_modeling/execution_review.json) checks existing artifacts without refitting.

Luana's request is recorded in execution_basis, but the handoff does not establish the independent operational signoff, OS access-boundary evidence or denied-file/network checks required by the existing W1-02 protocol. Those controls are NOT_VERIFIED for this execution; dataset acceptance and adapter tests do not replace them. Item 5 remains partly open until the team/reviewer resolves the execution-evidence requirement. No past approval or isolation is claimed retrospectively.

The [separation used in the recorded run](week4_predictive_modeling.md#separation-used-in-the-recorded-development-run) was through seven explicit 2024-2025 development inputs and year/transition validation; the model did not receive a 2026 outcome file. This contribution did not establish a dedicated VM or model-specific OS denial of access to other files. Input separation is documented without claiming that protected outcomes were technically inaccessible. The completed run and outputs are preserved, as requested; no model rerun, parameter change or retrospective approval is introduced by this clarification. Any future execution must address the agreed controls beforehand.

The commands below describe reproduction and are not permission to bypass that requirement. Before any further project-data fitting, confirm the applicable execution arrangement and use a fresh destination. The sealed 2026 temporal test and its approvals remain separate; no temporal execution is performed by these documentation changes.

Install the numerical/rendering dependencies:

~~~bash
python -m pip install -r requirements_week4.txt
python -B -m unittest discover -s tests -p 'test*model*.py' -v
~~~

### From a GitHub checkout

The exact transition manifest used in the development run is committed at:

- data/reference/week4_modeling/transition_manifest.json
- SHA-256: e650ce7bc7350db96f7a25064c6eb62e2043933d7c58d17728330c1191f55238

The supplementary [transition_findings.md](../data/reference/week4_modeling/transition_findings.md) is included byte for byte with SHA-256 dbdf084583ae4b9491d4a7138d7107e3fcbbf74551db14802b2ea9981940eec1, matching the exact transition manifest. It is provenance/context, not an eighth modeling input. Its historical preliminary heading is preserved intentionally to keep the recorded bytes.

The reference manifest's four CSV outputs resolve to the historical v4 folder and match their hashes: transition_pairs.csv, development.csv, sensitivity_development.csv and change_summary.csv. The v4 folder's original manifest still says PROVISIONAL_NOT_ACCEPTED. It belongs to the earlier export and is not the accepted-run manifest passed to the modeling command. Its local transition_findings.md also describes that earlier status and has different bytes. Use the explicitly linked data/reference manifest and supplementary findings for the accepted-run record; do not substitute or overwrite the historical v4 manifest/findings.

The three existing CSVs under data/interim/week3_transitions_provisional_v4/ are byte-identical to the input exports recorded by that manifest. Their historical directory name is retained; no historical file or manifest is overwritten. The accepted panel and lineage remain the canonical data/processed/ files. The transition manifest is preserved byte for byte, including its original review/official-input fields; publishing it does not manufacture an additional approval record.

#### Exact input inventory and connections

All paths below are relative to the repository root. These are the seven inputs used for this development run; the archive is not needed to locate them.

| Input role | Repository path | Purpose and recorded state |
| --- | --- | --- |
| Panel | [data/processed/cleaned_analytical_dataset.csv](../data/processed/cleaned_analytical_dataset.csv) | Accepted, frozen panel: 416 segment-year records, covering 13 regions x 16 industries x 2 years. Retains quality flags and unavailable records. |
| Keyed lineage | [data/processed/cleaned_analytical_dataset_lineage.csv](../data/processed/cleaned_analytical_dataset_lineage.csv) | Source references and labels for the same panel keys; covered by the accepted release manifest. |
| Accepted release manifest | [data/processed/cleaned_analytical_dataset_manifest.json](../data/processed/cleaned_analytical_dataset_manifest.json) | Records development-panel-v1 as ACCEPTED with dataset_frozen=true, its acceptance evidence and the panel/lineage hashes. |
| Candidate transitions | [data/interim/week3_transitions_provisional_v4/transition_pairs.csv](../data/interim/week3_transitions_provisional_v4/transition_pairs.csv) | All 208 candidate 2024-to-2025 pairs, with endpoint values, flags, eligibility and exclusion reasons. Selected for this run. |
| Primary model input | [data/interim/week3_transitions_provisional_v4/development.csv](../data/interim/week3_transitions_provisional_v4/development.csv) | The 156 A-D eligible pairs, in the seven-column modeling schema. Selected for this run. |
| Sensitivity model input | [data/interim/week3_transitions_provisional_v4/sensitivity_development.csv](../data/interim/week3_transitions_provisional_v4/sensitivity_development.csv) | The 193 A-E eligible pairs, using the same schema and including the primary sample. Selected for this run. |
| Transition manifest | [data/reference/week4_modeling/transition_manifest.json](../data/reference/week4_modeling/transition_manifest.json) | Exact manifest of the reconciled transition exports: accepted/frozen source state, input/output hashes and counts; official_model_input=false and transition_review_status=PENDING_REVIEW are preserved. |

The fingerprint chain is: accepted release manifest -> panel and keyed lineage -> transition manifest -> the three transition CSVs -> modeling input validation -> result manifest. The transition manifest fingerprints the exact accepted release manifest as well as the panel and lineage. The result [accepted_input_verification.json](../outputs/model_results/development/accepted_input_verification.json) records the SHA-256 and filename for all seven roles; the result [manifest.json](../outputs/model_results/development/manifest.json) records those same inputs and the implementation/configuration used. Checksums establish file identity and consistency, not an additional approval.

#### Eligibility and reconciliation

- Scope: Q2 actual AI use only, predictor year 2024 and target year 2025; 208 region-industry candidate pairs. No planned-use profiles or 2026 inputs.
- Primary A-D: both endpoints must have a published numeric value and a quality flag in A-D. The checked export contains 156 pairs; 52 candidates are excluded from this sample.
- Sensitivity A-E: both endpoints must have a published numeric value and a quality flag in A-E. The checked export contains 193 pairs; 15 candidates are excluded. The sensitivity sample adds 37 pairs to the primary sample and is fitted separately.
- Published zeros are numeric observations. Unpublished or missing values remain missing and are not imputed or converted to zero. Primary exclusion reasons are predictor_only_ineligible, target_only_ineligible or both_ineligible; an included primary pair has an empty exclusion reason.
- Each model CSV uses exactly: transition_id, geography_code, industry_code, predictor_year, target_year, prior_q2_adoption_percent, next_q2_adoption_percent. IDs retain the core: prefix, and geography/industry codes remain strings, including composite industry codes.
- Validation checks individual keys, endpoint values, flags and sample membership against the panel; 208/156/193 are reconciliation controls, not substitutes for those checks. Agreement with earlier transition outputs is pipeline consistency evidence, not an independent source validation.

#### Accepted source versus selected model exports

The accepted panel release and the review status of its derived modeling exports are separate records. The preserved transition manifest carries status=ACCEPTED and dataset_frozen=true for its checked source release, while still carrying official_model_input=false and transition_review_status=PENDING_REVIEW. Publishing that exact file does not promote the derived exports to group-approved official model inputs.

For this analysis, the result manifest explicitly records upstream_official_model_input=false, transition_exports_selected_for_this_run=true and upstream_records_changed=false. These fields identify what was used without rewriting the upstream review history. A group-wide official-input designation must be supported by a recorded review decision; it must not be inferred from the dataset freeze, matching hashes or this run's outputs. Any later designation should preserve the historical manifest and run provenance rather than relabel them retrospectively.

Dataset acceptance and input-integrity validation do not themselves authorize model execution or establish that operational checks were performed. Execution authorization and operational evidence are separate review questions; this input inventory makes no additional claim about them.

Run from the repository root:

~~~bash
python -B -m src.predictive_modeling \
  --development-config config/week4_model_configuration.json \
  --panel-path data/processed/cleaned_analytical_dataset.csv \
  --lineage-path data/processed/cleaned_analytical_dataset_lineage.csv \
  --acceptance-manifest data/processed/cleaned_analytical_dataset_manifest.json \
  --development-csv data/interim/week3_transitions_provisional_v4/development.csv \
  --sensitivity-csv data/interim/week3_transitions_provisional_v4/sensitivity_development.csv \
  --transition-pairs-csv data/interim/week3_transitions_provisional_v4/transition_pairs.csv \
  --transition-manifest data/reference/week4_modeling/transition_manifest.json \
  --expected-acceptance-sha256 16ba7fc39cbd475184eb98e5d5010003b8920d3c92972ea2638e94978393e9e0 \
  --output-dir outputs/model_results/development_reproduced
~~~

Use a fresh destination on repeated runs. Reproduced outputs are local verification artifacts; they do not replace canonical files or need to be committed as another copy. This path uses only already published 2024-2025 inputs plus the exact transition manifest above; it does not require the downloadable archive or any 2026 files.

### From the shareable archive

The shareable archive includes the exact seven checked input files under inputs/ so the command below can run from its top-level folder. These copies are for reproducing this handoff, not replacement canonical files to commit to the repository. The frozen originals and their acceptance records remain unchanged. The archive also includes src/predictive_modeling.py, the adopted configuration, dependency files, tests, presentation scripts and this guide.

~~~bash
python -B -m src.predictive_modeling \
  --development-config config/week4_model_configuration.json \
  --panel-path inputs/cleaned_analytical_dataset.csv \
  --lineage-path inputs/cleaned_analytical_dataset_lineage.csv \
  --acceptance-manifest inputs/cleaned_analytical_dataset_manifest.json \
  --development-csv inputs/development.csv \
  --sensitivity-csv inputs/sensitivity_development.csv \
  --transition-pairs-csv inputs/transition_pairs.csv \
  --transition-manifest inputs/transition_manifest.json \
  --expected-acceptance-sha256 16ba7fc39cbd475184eb98e5d5010003b8920d3c92972ea2638e94978393e9e0 \
  --output-dir reproduced_development
~~~

The destination must not already exist. The output manifest fingerprints all seven inputs, generated files, implementation and configuration. Image bytes can vary between platforms; numerical table precision and software versions are recorded. Input acceptance and hash validation happen before fitting.

For input checking without model fitting, use the [adapter validation and regression coverage](week4_predictive_modeling.md#adapter-validation-and-regression-coverage). Its opt-in accepted-handoff test checks the seven-file read set, 208/156/193 membership counts, input fingerprints and unchanged source bytes with fitting functions forbidden. Synthetic regression fixtures exercise invalid hashes, release states, keys and eligibility separately. These checks establish application-level input validation, not execution authorization or operating-system isolation.

No 2026 input is bundled or read. This is a local completed development handoff awaiting normal peer review and repository/report integration. It does not alter the accepted input manifests or perform a commit, push, merge or temporal evaluation.

## Reproduce the visual summary (optional)

Install requirements_week4_presentation.txt, then run from the archive root:

~~~bash
python -B scripts/render_handoff_charts.py results reproduced_presentation
python -B scripts/build_handoff_summary_pdf.py results reproduced_presentation reproduced_visual_summary.pdf
~~~

Choose fresh output destinations. This step reads checked result exports, not new datasets; it does not fit models. The main model CLI still regenerates the two diagnostic panels. The presentation scripts regenerate the three additional figures and the PDF. Image/PDF bytes may differ by platform; plotted numeric values are pinned and minimum text sizes are checked.
