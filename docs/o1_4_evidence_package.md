# O1.4 technical evidence package

## Analytical objective
Organize descriptive adjusted aggregate associations of Q2 2025 actual AI use with Q2 2024 actual AI use, geography and industry. Q2 measures use over the previous twelve months, not new calendar-year adoption. This is technical evidence, not an academic Results or Discussion section.

## Data and populations
The accepted development-panel-v1 is the upstream dataset. The model handoff remains under peer review. Primary A-D and sensitivity A-E require eligible quality at both endpoints: 156 and 193 unique matched segments from 208 candidates; exclusions are 52 and 15. Both include 13 geographies and 16 industries. Published zero estimates remain valid. No missing-value imputation or new population construction is performed here. Source snapshots preserve the complete coefficient, contrast, support and membership tables.

## Model specification
Q2 2025 adoption (%) = intercept + beta * Q2 2024 adoption (%) + region indicators + industry indicators + error.
The upstream full-development OLS fits are additive and unweighted, with no interactions. References are identified from the exports and checked against diagnostics: Newfoundland and Labrador (10), and Agriculture, forestry, fishing and hunting (11). Exported prior coefficients are pp of 2025 adoption per +1 pp in 2024; categorical coefficients and contrasts are adjusted pp differences. Coefficients are not averaged across LORO folds. No historical Python implementation or exact reproduction of proposal feasibility scores is claimed.

## Verified statistical evidence
The associations table preserves all 62 coefficient/reference rows and 396 contrasts. Each row includes its source file and selector. The three priorities below were selected before this processor, following the reviewed handoff; they do not replace the complete tables or establish rankings.
The association `status` preserves `estimated` or `reference_coding` from the coefficient source; adjusted comparisons use `adjusted_contrast`. The sensitivity table retains both `primary_status` and `sensitivity_status`. Reference-category zeros are coding identities, not estimates of absent association. Status is determined by source metadata, never by whether an estimate equals zero. Reference rows remain in both exports for completeness; their zero differences are not empirical stability evidence.

| Sample | Evidence ID | Estimate | n fit | First-group n | Second-group n |
| --- | --- | ---: | ---: | ---: | ---: |
| primary_AD | coefficient:prior_q2_adoption_percent: | 0.34579590922593056 | 156 | 156 |  |
| primary_AD | contrast:geography_code:35:47 | 4.7288915165758105 | 156 | 15 | 14 |
| primary_AD | contrast:industry_code:31-33:62 | -3.2190633803104713 | 156 | 11 | 12 |
| sensitivity_AE | coefficient:prior_q2_adoption_percent: | 0.44785142321664184 | 193 | 193 |  |
| sensitivity_AE | contrast:geography_code:35:47 | 2.630788422748095 | 193 | 16 | 16 |
| sensitivity_AE | contrast:industry_code:31-33:62 | -3.0171358507155874 | 193 | 11 | 12 |

## Diagnostic evidence index

| Sample | Metric | Value | Basis |
| --- | --- | ---: | --- |
| primary_AD | n | 156 | extracted from source diagnostics |
| primary_AD | excluded_candidates | 52 | derived from published exports |
| primary_AD | rank | 29 | extracted from source diagnostics |
| primary_AD | design_columns | 29 | extracted from source diagnostics |
| primary_AD | residual_df | 127 | extracted from source diagnostics |
| primary_AD | condition_original | 91.69172284364005 | extracted from source diagnostics |
| primary_AD | condition_standardized | 16.47372178501634 | extracted from source diagnostics |
| primary_AD | maximum_vif | 2.174857174474398 | derived from published exports |
| primary_AD | residual_min_pp | -9.912294633172998 | derived from published exports |
| primary_AD | residual_q1_pp | -3.1893438855626357 | derived from published exports |
| primary_AD | residual_median_pp | -0.19391948047175767 | derived from published exports |
| primary_AD | residual_q3_pp | 2.403362814266856 | derived from published exports |
| primary_AD | residual_max_pp | 16.463759138351588 | derived from published exports |
| primary_AD | residual_mean_pp | 4.697097411875662e-17 | derived from published exports |
| primary_AD | fitted_below_zero | 19 | derived from published exports |
| primary_AD | fitted_above_100 | 0 | derived from published exports |
| primary_AD | high_leverage_flags | 3 | extracted from source diagnostics |
| primary_AD | cook_flags | 15 | extracted from source diagnostics |
| primary_AD | regions_present | 13 | derived from published exports |
| primary_AD | industries_present | 16 | derived from published exports |
| primary_AD | small_groups | 2 | derived from published exports |
| primary_AD | in_sample_mae_pp | 3.5634767136593166 | extracted from source diagnostics |
| primary_AD | in_sample_r2 | 0.6465391958893221 | extracted from source diagnostics |
| primary_AD | in_sample_rmse_pp | 4.618112640624709 | extracted from source diagnostics |
| sensitivity_AE | n | 193 | extracted from source diagnostics |
| sensitivity_AE | excluded_candidates | 15 | derived from published exports |
| sensitivity_AE | rank | 29 | extracted from source diagnostics |
| sensitivity_AE | design_columns | 29 | extracted from source diagnostics |
| sensitivity_AE | residual_df | 164 | extracted from source diagnostics |
| sensitivity_AE | condition_original | 149.85555824110062 | extracted from source diagnostics |
| sensitivity_AE | condition_standardized | 17.594788762047035 | extracted from source diagnostics |
| sensitivity_AE | maximum_vif | 2.1076596210858156 | derived from published exports |
| sensitivity_AE | residual_min_pp | -18.11923315740153 | derived from published exports |
| sensitivity_AE | residual_q1_pp | -3.3765158899007623 | derived from published exports |
| sensitivity_AE | residual_median_pp | -0.6912625035047668 | derived from published exports |
| sensitivity_AE | residual_q3_pp | 2.749524634832378 | derived from published exports |
| sensitivity_AE | residual_max_pp | 21.367760923842575 | derived from published exports |
| sensitivity_AE | residual_mean_pp | 2.4936874672280072e-15 | derived from published exports |
| sensitivity_AE | fitted_below_zero | 17 | derived from published exports |
| sensitivity_AE | fitted_above_100 | 0 | derived from published exports |
| sensitivity_AE | high_leverage_flags | 0 | extracted from source diagnostics |
| sensitivity_AE | cook_flags | 15 | extracted from source diagnostics |
| sensitivity_AE | regions_present | 13 | derived from published exports |
| sensitivity_AE | industries_present | 16 | derived from published exports |
| sensitivity_AE | small_groups | 0 | derived from published exports |
| sensitivity_AE | in_sample_mae_pp | 4.468830323925498 | extracted from source diagnostics |
| sensitivity_AE | in_sample_r2 | 0.7180061724305067 | extracted from source diagnostics |
| sensitivity_AE | in_sample_rmse_pp | 6.105353114051151 | extracted from source diagnostics |

## Sensitivity
The sensitivity table reports A-E minus A-D and directional changes for every coefficient/contrast. These are overlapping, separately fitted populations. Differences combine eligibility composition and refitting; they are not causal effects of quality E or independent-sample significance tests. Numerical estimability and preserved sign do not establish precision or influence robustness.

## Diagnostics
The long diagnostic table separates extracted fit diagnostics from summaries calculated from published residual/support exports. It includes rank, conditioning, VIF, residual quantiles, in-sample fit, range flags, leverage, Cook flags and coverage. In-sample R-squared is not LORO or temporal performance. Negative fitted values are retained as model limitations, not valid adoption percentages. Leverage/Cook thresholds are inspection flags; no observations are removed. Finance and Information have sparse primary support. No influential-observation deletion analysis is performed or claimed.

## Interpretation boundaries
Aggregate segments are not individual businesses. Equal-weight domain regressions are not national business-weighted estimates. No causal effects, unsupported policy conclusions, p-values or confidence intervals are produced. Quality letters do not identify exact sampling variances/covariances. Regional/industry dependence, bounded rates, influence, unequal support and specification constrain interpretation.

## Outstanding evidence gaps
The exact accepted transition manifest is now published at PR25 commit d1b48267dc53905eb57962ba8b104f3492c0e9d8, path `data/reference/week4_modeling/transition_manifest.json`, with verified SHA-256 `e650ce7bc7350db96f7a25064c6eb62e2043933d7c58d17728330c1191f55238`. The updated documentation at d9ea55c0994234b9397c82545ed38ec0260937e8 identifies all seven inputs. Original model outputs and the nine historical snapshots remain unchanged; the older handoff guide is preserved as reviewed evidence, not rewritten as current documentation.

PR25 explicitly documents its historical operational-control deviation; its proposed team decision remains separate from this contribution. Fernando explicitly instructed execution of the new development-only nested OLS comparison on 2026-11-09, with actual conditions and departures recorded rather than claiming W1-02 compliance or independent signoff. The eight model records and ten incremental comparisons are now available in `outputs/analysis/o1_4_nested_model_metrics.csv` and `outputs/analysis/o1_4_incremental_r2.csv`, with execution conditions, hashes and M3 reconciliation in `o1_4_nested_provenance.json`. See `docs/o1_4_nested_model_comparison.md` for results and limitations. The original association exports and nine snapshots remain unchanged. These numerical checks do not establish operational compliance, causal inference or independent peer reproduction.

Methods literature for the eventual academic narrative has not been independently verified here; no APA citations or final Results/Discussion are invented. Carlos's peer review and Fernando's report integration remain separate. The proposal and Revised Plan define the descriptive aggregate scope; no additional syllabus/student-guide requirements are asserted because those documents were not located in the available project workspace.

## Reproduce this evidence integration
Run `python -B -m src.o1_4_evidence` and then `python -B -m src.o1_4_evidence --check` from the repository root. This reads nine pinned snapshots, never fits a model and never reads 2026 outcomes. `--source-root PATH` can instead consume the same relative source paths from a reviewed checkout/archive; all pinned hashes must still match. `--output-root PATH` writes the evidence package outside the checkout if needed. Updating source pins requires a new explicit review.

## Source provenance
Source PR: #25; commit: `c31b5be1dce53448431a602132520f420c551b38`. Contract: `config/o1_4_sources.json`.

- `outputs/model_results/development/linear_coefficients.csv` — SHA-256 `475fa32f751f297b289ccedb9ad01cf2adab848b607aa2a32e7443cda87598e2`
- `outputs/model_results/development/linear_contrasts.csv` — SHA-256 `0b77de500eef390bb8569ebfff787b8be292b6e2387f8c4af9f578514bc5065a`
- `outputs/model_results/development/linear_group_support.csv` — SHA-256 `7f2782a7c669c3ff2ae16ca802a816a883cc8672c5fe3c78482e16b52187d391`
- `outputs/model_results/development/sample_membership.csv` — SHA-256 `620bf18ac56217708af7a57a0597dd3caf8aa65dfaf0c1b8e15db1012ef9e768`
- `outputs/model_results/development/linear_residuals.csv` — SHA-256 `46f9c648bedbfd2b409ad44e28e3b123012a414827565bfbe639bed09d7629c9`
- `outputs/model_results/development/linear_diagnostics.json` — SHA-256 `3b8cf7697e371ac1035343787b9711e366cf3fb9e7073fe90dd51172d0510482`
- `outputs/model_results/development/model_configuration.json` — SHA-256 `17fb72906942a60afa935c46902b09bbb80fd5d39c9b34616d641bee4fc474d9`
- `outputs/model_results/development/manifest.json` — SHA-256 `6c0444012b8ded2bad41db370824225e49f2ef20491249c1eca9d8f4dc1e42f6`
- `docs/fernando_linear_handoff.md` — SHA-256 `ae629d4e1071ab2fd0b232c6cd9f66484c02d40d20370df607ce1e3b9ea4cae7`
