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

## Diagnostics and interpretation

Both full designs have 29 columns including the intercept; rank, condition numbers and VIFs are reported rather than presumed. Individual dummy-column VIFs depend on reference coding. Leverage > 2p/n and Cook's distance > 4/n are inspection flags, not automatic exclusions or significance decisions. Undefined influence statistics remain empty for perfect numerical fits, unit leverage or no residual degrees of freedom.

No causal claims, unsupported p-values or survey-design confidence intervals are supplied. These aggregate published estimates have quality/survey uncertainty and possible regional/industry dependence; sparse support and model specification limit interpretation. Unweighted fits are not national business-weighted estimates.

The development comparison uses matched outer regional holdouts with training-only preprocessing and nested Ridge tuning. Raw predictions outside 0–100 are retained and flagged. The primary comparison against persistence and the A–E sensitivity results are both reported, without selecting favorable metrics or outcomes.

## Reproduce

Install the numerical/rendering dependencies:

~~~bash
python -m pip install -r requirements_week4.txt
python -B -m unittest discover -s tests -p 'test*model*.py' -v
~~~

### From a GitHub checkout

The exact transition manifest used in the development run is committed at:

- data/reference/week4_modeling/transition_manifest.json
- SHA-256: e650ce7bc7350db96f7a25064c6eb62e2043933d7c58d17728330c1191f55238

The three existing CSVs under data/interim/week3_transitions_provisional_v4/ are byte-identical to the input exports recorded by that manifest. Their historical directory name is retained; no historical file or manifest is overwritten. The accepted panel and lineage remain the canonical data/processed/ files. The transition manifest is preserved byte for byte, including its original review/official-input fields; publishing it does not manufacture an additional approval record.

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

No 2026 input is bundled or read. This is a local completed development handoff awaiting normal peer review and repository/report integration. It does not alter the accepted input manifests or perform a commit, push, merge or temporal evaluation.

## Reproduce the visual summary (optional)

Install requirements_week4_presentation.txt, then run from the archive root:

~~~bash
python -B scripts/render_handoff_charts.py results reproduced_presentation
python -B scripts/build_handoff_summary_pdf.py results reproduced_presentation reproduced_visual_summary.pdf
~~~

Choose fresh output destinations. This step reads checked result exports, not new datasets; it does not fit models. The main model CLI still regenerates the two diagnostic panels. The presentation scripts regenerate the three additional figures and the PDF. Image/PDF bytes may differ by platform; plotted numeric values are pinned and minimum text sizes are checked.
