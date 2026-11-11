# O1.4 same-sample nested OLS comparison

## Status and analytical objective

REAL DEVELOPMENT ANALYSIS EXECUTED AND NUMERICALLY RECONCILED — pending independent peer review. This local evidence addresses [Angelyza's PR27 review](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/27#pullrequestreview-5819205014): how much geography and industry add to in-sample explanatory variation beyond prior adoption. It is not a competing predictive model or a final academic Results/Discussion section.

## Actual execution and operational limitation

Fernando explicitly instructed execution of this academic development analysis on 2026-11-09, with actual departures recorded and no claim of W1-02 compliance. The exact instruction, scope, actual host/user and disclosed controls are recorded in `config/o1_4_development_execution.json` and copied into the nested provenance. W1-02 is unchanged. No team exception, accepted custody arrangement, independent readiness signoff, offline runtime or OS-level isolation was established. The workstation accessed GitHub to acquire the fixed allowlist before fitting. This is a documented execution departure, not an adopted amendment or retrospective compliance declaration. The original readiness path remains locked; the distinct explicit-user path verifies the exact pinned record and actual host/user before reading model inputs.

Luana's historical PR25 deviation and unadopted proposal remain separate. Neither successful reconciliation nor dataset freeze proves operational compliance. No protected 2026 outcomes were requested, loaded or evaluated. No access/network-denial probes were performed; absence of protected inputs does not establish their OS inaccessibility.

## Accepted data and immutable references

Dataset: development-panel-v1; canonical accepted release Git objects at `3c503f16c3bc0c41ac2abcf69a689667f7dc8818`. Historical authoritative full Core source: PR25 `c31b5be1dce53448431a602132520f420c551b38`. Transition bytes: reviewed PR25 `d9ea55c0994234b9397c82545ed38ec0260937e8`.

Seven fixed input roles are panel, keyed lineage, accepted release manifest, primary transition export, sensitivity transition export, candidate pairs and exact transition manifest. Required hashes and original filenames are in nested provenance and the original source modeling manifest. Inputs were retrieved through GitHub raw content at exact commits, hashed before use, and written only to the allowlisted execution-input directory outside the repository. Frozen working files were not normalized or changed; this avoids Windows CRLF altering accepted bytes.

Panel/lineage/manifest paths are `data/processed/cleaned_analytical_dataset.csv`, `cleaned_analytical_dataset_lineage.csv` and `cleaned_analytical_dataset_manifest.json`. Transition CSVs retain `data/interim/week3_transitions_provisional_v4/`; the exact accepted-run manifest is `data/reference/week4_modeling/transition_manifest.json`. The historical v4 manifest is not substituted.

The accepted-input reader verified 416 segment-year records, 208 candidate 2024-to-2025 pairs, numeric eligible endpoints, canonical codes, unique keys, freeze/acceptance metadata and hash links. Primary A–D has 156 matched segments; sensitivity A–E has 193. Allowed quality is required at both endpoints. Zeros remain numeric, missing endpoints are not imputed, and populations remain separate. Exact IDs and decimal-equal 2024/2025 values were matched against the immutable full-fit residual exports before any fit. Both populations contain 13 geographies and 16 industries with unequal support. Unit: aggregate GEO × NAICS segment, not individual business. Q2 actual use refers to the survey's previous-twelve-month actual-use measure; no Q3 planned measure enters.

## Model construction

All models use Q2 2025 actual adoption in percent as response and Q2 2024 actual adoption in percent as predictor. Additive, unweighted OLS, intercept, no interactions, imputation, clipping or extra predictors:

- M0: AI_2025 ~ 1 + AI_2024.
- M1: AI_2025 ~ 1 + AI_2024 + geography.
- M2: AI_2025 ~ 1 + AI_2024 + industry.
- M3: AI_2025 ~ 1 + AI_2024 + geography + industry.

The unchanged, SHA-256-verified Luana module supplies `load_accepted_development_inputs`, `feature_array`, `numeric_targets`, `build_candidate_pipeline`, `regression_predictions` and `metrics`. One temporary M3 pipeline fit per population validates the historical reference. Its training-fitted design uses scaled prior adoption and unscaled drop-first category indicators. M0–M2 are exact column restrictions of that same design and use sklearn LinearRegression with intercept. This affine scaling preserves original-unit OLS fit; no predictor or reference redesign occurs. Geography reference is code 10; industry reference is code 11. Original-unit slopes/intercept are recovered only for historical reconciliation. Historical coefficients, predictions, diagnostics, source snapshots and modeling code were not overwritten.

## Model metrics

SSE = sum((observed - fitted)^2); SST = sum((observed - mean(observed))^2).
R2 = 1 - SSE/SST. Adjusted R2 = 1 - (SSE/(n-rank))/(SST/(n-1)). Parameter counts include the intercept. All designs were full rank with positive residual degrees of freedom. CSVs retain full numeric precision and include SSE/SST, formula, predictor blocks, ID/response fingerprints and warnings.

| Population | Model | n | Parameters | Rank | Residual df | R2 | Adjusted R2 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| primary_AD | M0 | 156 | 2 | 2 | 154 | 0.277408831586 | 0.272716681141 |
| primary_AD | M1 | 156 | 14 | 14 | 142 | 0.400973953425 | 0.346133540710 |
| primary_AD | M2 | 156 | 17 | 17 | 139 | 0.521126749758 | 0.466004649011 |
| primary_AD | M3 | 156 | 29 | 29 | 127 | 0.646539195889 | 0.568610829629 |
| sensitivity_AE | M0 | 193 | 2 | 2 | 191 | 0.401492909839 | 0.398359364864 |
| sensitivity_AE | M1 | 193 | 14 | 14 | 179 | 0.446136263942 | 0.405911523335 |
| sensitivity_AE | M2 | 193 | 17 | 17 | 176 | 0.665220146706 | 0.634785614589 |
| sensitivity_AE | M3 | 193 | 29 | 29 | 164 | 0.718006172431 | 0.669860884797 |

## Incremental explained variation

Joint: M3−M0. Geography conditional on industry: M3−M2. Industry conditional on geography: M3−M1. Sequential geography after prior: M1−M0. Sequential industry after prior: M2−M0.

| Population | Comparison | Type | Delta R2 | Percentage points of variance explained |
| --- | --- | --- | ---: | ---: |
| primary_AD | joint_geography_industry | joint | 0.369130364304 | 36.913036430 |
| primary_AD | geography_given_industry | conditional | 0.125412446131 | 12.541244613 |
| primary_AD | industry_given_geography | conditional | 0.245565242465 | 24.556524246 |
| primary_AD | geography_after_prior | sequential | 0.123565121839 | 12.356512184 |
| primary_AD | industry_after_prior | sequential | 0.243717918173 | 24.371791817 |
| sensitivity_AE | joint_geography_industry | joint | 0.316513262592 | 31.651326259 |
| sensitivity_AE | geography_given_industry | conditional | 0.052786025724 | 5.278602572 |
| sensitivity_AE | industry_given_geography | conditional | 0.271869908488 | 27.186990849 |
| sensitivity_AE | geography_after_prior | sequential | 0.044643354103 | 4.464335410 |
| sensitivity_AE | industry_after_prior | sequential | 0.263727236867 | 26.372723687 |

Units are changes in proportion/percentage points of in-sample outcome variance explained, not percentage-point changes in adoption. Conditional contributions are not an additive decomposition. Sequential increments depend on the variable-entry order. Comparisons never cross A–D/A–E populations.

## M3 reconciliation and numerical validation

| Population | Historical R2 | Reproduced R2 | Max coefficient absolute error | Max fitted-value error (pp) |
| --- | ---: | ---: | ---: | ---: |
| primary_AD | 0.6465391958893221 | 0.6465391958893221 | 2.487e-14 | 3.553e-14 |
| sensitivity_AE | 0.7180061724305067 | 0.7180061724305067 | 2.132e-14 | 4.263e-14 |

For each population all 29 original-unit coefficients, reference categories, exact IDs, endpoints, full-design term order, rank 29, SSE and R2 reconciled. Relative and absolute tolerance are 1e-8, separately from any range-classification tolerance; realized errors are around 1e-14, comfortably below the threshold. These are numerical tolerances, not statistical uncertainty. SSE differences are below 1e-12. Original rank/order/category checks are exact.

R2 was independently checked against sklearn r2_score and Luana's metrics; adjusted R2 used equivalent SSE/df and R2 formulas. All specifications share ID/response fingerprints and SST; all nested increments are nonnegative. Two executions of the final source produced byte-identical numerical CSVs. Provenance commands differ by destination and are not claimed byte-identical. These were same-operator runs, not independent peer reproduction. Focused real-artifact tests verify 8/10-row inventories, arithmetic, membership, hashes and source reconciliation; earlier tests alone do not establish new empirical estimates.

## Technical interpretation and limitations

Prior adoption alone explains 27.741% of observed in-sample variation in A–D and 40.149% in A–E. Adding geography and industry jointly raises those figures to 64.654% and 71.801%, increments of 36.913 and 31.651 variance-explained percentage points. Conditional industry contributions (24.557 and 27.187 points) exceed conditional geography contributions (12.541 and 5.279 points) in both populations. Geography's conditional contribution is more sample-sensitive; the joint gain remains positive but smaller in A–E. This describes eligibility changes and separate refitting, not a causal effect of including quality E. The greater number of industry indicators also prevents interpreting larger gains as a complexity-neutral ranking of real-world importance; adjusted R2 is provided alongside raw fit.

These are unweighted aggregate observational associations. They do not establish causality, significance, national population-weighted prevalence, individual-business effects or protected temporal performance. Survey quality letters are not exact sampling variances. Sparse groups, geographic/industry dependence, unobserved confounding, bounded outcomes, influential observations and negative historical M3 fitted values remain limitations. No influence-deletion robustness, inferential intervals or external predictive improvement is claimed. Reference coding affects category coefficients, while equivalent full-rank recoding preserves fit. In-sample explanatory gains must not be confused with LORO validation or future generalization.

## Reproduction and local validation

Actual runtime: Windows, Python 3.13.5, NumPy 2.3.2, SciPy 1.16.2, sklearn 1.7.2; these differ from Luana's historical numerical dependency versions (2.1.3/1.15.3/1.6.1), and the comparison above verifies numerical agreement on this runtime. No packages were installed.

From the repository root, recreate only the exact seven allowlisted paths from the recorded Git commits plus the original model module, preserving raw bytes. The input root used here is `../../o1_4_verified_execution_inputs`; it is a local execution bundle, not a canonical data source. The current execution record is pinned to this actual host/user and does not authorize another operator or environment. A future operator must obtain an honestly applicable execution instruction and record; do not copy identity or fabricate controls to satisfy checks.

```text
python -B -X utf8 -m src.o1_4_nested_models --execute --user-authorized-development-run --approval-file config/o1_4_development_execution.json --model-source-root ../../o1_4_verified_execution_inputs --input-root ../../o1_4_verified_execution_inputs --output-dir ../../o1_4_execution_verified_1
```

Destinations must be fresh. Repeat to a second fresh directory, compare the two numerical hashes, then copy validated numerical CSVs to outputs/tables and provenance JSON to outputs/validation. The repository provenance records the actual final command, source/dependency hashes, exact memberships, operational departure and repeatability. Enrichment adds output units, acquisition commits and repeatability without changing numerical CSVs. Output hashes:

- `o1_4_incremental_r2.csv`: `1139897d5519f708db82d69b3d686ca31136838ce1ee19248c892c9782808724`.
- `o1_4_nested_model_metrics.csv`: `86d02ba620086b160a79cdc0938eb0938381ca7d043b3ac1ce1dbec18887bd6c`.

Validation commands (no synthetic datasets generated):

```text
python -B -m unittest discover -s tests -p "test_o1_4*.py" -v
python -B -m unittest discover -s tests -p test_statistical_findings.py -v
python -B -m src.o1_4_evidence --check
git diff --check
```

## Tableau and peer-review handoff

Use outputs/tables/o1_4_nested_model_metrics.csv (8 rows, grain sample × model) and o1_4_incremental_r2.csv (10 rows, grain sample × comparison). Join metadata only at compatible grain; do not multiply rows or average precomputed R2 as a filtered fit. Keep sample, n, formula/predictor blocks, comparison type and provenance visible. Recommended displays: grouped R2/adjusted-R2 bars M0–M3 by population; separate joint and conditional incremental bars; paired A–D/A–E comparisons. Display labels: “Prior adoption only”, “Prior + geography”, “Prior + industry”, “Full Core”; incremental units: “percentage points of in-sample variance explained”. No Tableau workbook was changed.

The numerical evidence is ready for independent review of PR27. Operational departure and PR25's unresolved team disposition must remain visible; technical reconciliation is not team acceptance. Subsequent contextual research and APA 7 writing remain separate. No final Results or Discussion is drafted here.

## Current local test evidence

2026-11-09: 48 O1.4 tests and 23 statistical-findings tests passed (71 total); evidence --check and git diff --check passed. This includes seven new real-output/execution-record checks beyond the preceding 64-test preparation baseline. Numerical repeatability was exercised separately through two final-source real-data runs. No independent human peer reproduction is claimed.

The final pre-publication audit repeated all 71 tests without refitting models and independently checked raw-input SST and design ranks. The historical execution-record validation test uses the recorded host/user under a mock so peers can run the tests on another machine; the separate mismatch test still rejects an unrecorded execution identity. This test portability correction does not authorize execution on a peer's machine or change model results.
