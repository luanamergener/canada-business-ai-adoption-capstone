# O1.4 statistical inference feasibility and descriptive robustness

## Executive assessment

Conventional Pearson tests, OLS t tests/pointwise confidence intervals and the
three nested partial F tests are mathematically computable. HC3 coefficient
uncertainty and joint Wald calculations are also estimable. **All inferential
calculations are classification B: exploratory only.** Available evidence does
not adequately support substantive population significance statements, even when
the computed reference p-values are small. Survey-design inference is C, and
automatic cluster inference is C under the current evidence. Descriptive
association and explicitly bounded robustness summaries are A for that purpose
only. No inferential procedure earns A for population significance.

The original research question is unchanged: how prior use, geography and
industry account for later aggregate variation, and how accurately they predict
a comparable later cycle. The local revised `Grp3_Project Proposal.pdf`, SHA-256
`3ccfda013b8c91747b3326103b8c8272b7655fe3cf2f6b210357bf3024b3b502`,
was read directly. Page3 gives the question/objectives and descriptive emphasis;
pages6–7 discuss uncertainty, diagnostics, quality sensitivity, aggregate-domain
limitations and separate temporal evaluation. No proposal wording was recreated
from memory. This assessment does not amend its scope or invent academic approval.

The original assessment baseline is `aa2086808e303eb89cfec4a51cd7306f0ce89edc`.
The publication branch was subsequently reconciled with main
`01e6e19e42063b01fa698816c43867de501ce5fa`, which includes PR35 and its follow-up.
That synchronization did not change the accepted O1.4 implementation or inputs.
Work is isolated on `codex/o1-4-inference-feasibility`. The current user explicitly
authorized temporary diagnostic fits of the existing accepted development
observations/specifications. These are covariance/reconciliation calculations,
not refits of the frozen predictive artifact for improvement. Existing execution
departures remain as documented in `o1_4_development_execution_record.md` and
`o1_4_nested_model_comparison.md`; no OS isolation, independent signoff or survey
validity is created by this assessment. No private2026 observed outcomes are
accessed and no temporal prediction/scoring is executed. Public PR35 artifacts
are hashed only to verify preservation; their results and receipts are untouched.

## Data, design and reconciliation

The unchanged seven-file accepted-development loader validates panel, lineage,
acceptance, primary/sensitivity transition exports, candidate pairs and exact
transition manifest against the recorded model input hashes. The 416 segment-year
panel yields208 candidate2024→2025 domains. Primary A–D has156 matched eligible
domains; A–E has193. Both endpoints must meet their quality regime, zeros remain
valid, and no missing value is imputed. A–D is an exact subset of A–E, with37
additional domains in the latter. These are overlapping analysis populations,
not independent samples or counts of surveyed businesses/respondents.

The response and prior are published aggregate percentages for actual AI use in
the preceding12months (Q2 collection), not calendar-year incidence or planned
adoption. Each regression row is one province/territory × broad NAICS domain.
All13 geographies and16 industries occur, with unequal support. Equal domain
weights are retained; this is not a business-population-weighted regression.

Temporary QR least-squares fits use exactly the historical additive specifications:

| Model | Predictors besides intercept | Parameters | A–D residual df | A–E residual df |
| --- | --- | --- | --- | --- |
|M0|2024 adoption|2|154|191|
|M1|Prior + geography|14|142|179|
|M2|Prior + industry|17|139|176|
|M3|Prior + geography + industry|29|127|164|

All are full rank. Geography reference is Newfoundland and Labrador(10); industry
reference is Agriculture, forestry, fishing and hunting(11). Original-unit prior
plus drop-first indicators is an affine-equivalent reparameterization of the
original standardized-prior design. Term order is checked against the historical
diagnostics. No extra predictor, interaction, weight, clipping or selection is
introduced. Reference-category zeros are identities, omitted from coefficient
tests rather than assigned fabricated standard errors or p-values.

Ordered IDs and response fingerprints match every existing nested-model row.
Endpoint values agree exactly as Decimals with saved M3 residual exports. All
eight SSE/R²/rank/df results reconcile at absolute and relative tolerance1e-8.
Maximum SSE discrepancy is below2e-12; maximum R² discrepancy below1.1e-15.
For M3, maximum coefficient discrepancy is below7.2e-14 and maximum fitted-value
discrepancy below5.5e-13pp; leverage also reconciles. The unchanged93 preservation
hashes and the exact source/input fingerprints are recorded in provenance.

## Q1: prior and subsequent aggregate association

| Population | n | Pearson r | M0 R² |
| --- | --- | --- | --- |
|A–D|156|0.526696|0.277409|
|A–E|193|0.633635|0.401493|

The positive descriptive association is reproducible; r² agrees with M0 R².
`pearson.csv` includes conventional two-sided p-values and Fisher intervals for
transparency, always labeled exploratory. Their reference distributions require
independent, suitably normal paired observations; potentially dependent,
survey-estimated domains with error at both endpoints do not establish those
conditions. A positive correlation is neither causation nor a validated
business-level population relationship. Including E changes the population and
measurement reliability, so the larger r is not a formal test of a changed effect.

## Q2/Q3: conditional geography and industry information

All comparisons use identical observations within each regime, full-rank matrices
and exact column restrictions. These mathematical prerequisites are verified.
With q additional parameters and full-model residual df d:

`F = ((SSE_reduced - SSE_full)/q)/(SSE_full/d)`.

| Comparison | q | A–D F (d=127) | A–E F (d=164) |
| --- | --- | --- | --- |
|M3 versus M0: joint geography/industry|27|4.912227|6.817614|
|M3 versus M2: geography given industry|12|3.755103|2.558244|
|M3 versus M1: industry given geography|15|5.882177|10.540813|

These F-reference p-values are exploratory, not substantive significance findings.
Exact conventional F assumes independent normal homoskedastic errors under the
conditional mean model. Heteroskedasticity and unknown aggregate sampling
covariance undermine that reference. Positive ΔR² quantifies descriptive
incremental fit; it does not itself establish significance.

`nested_tests.csv` also reports HC3 joint Wald statistics `b_R' V_R^-1 b_R`, using
an explicitly asymptotic chi-square(q) reference. All required restriction
covariances are estimable here. These are not finite-sample exact F tests. HC3
permits heteroskedasticity under independent-domain asymptotics; it does not solve
cross-domain dependence, errors in the prior estimate, selection or survey design.

## Coefficient uncertainty and Q4 robustness

Conventional covariance is `SSE/(n-p) * (X'X)^-1`. HC3 uses sandwich covariance
with squared residual weights `e_i²/(1-h_i)²`. Conventional coefficient ratios
use Student t(n-p); HC3 ratios use an explicitly asymptotic normal reference.
Both produce pointwise95% intervals. HC3 normal-reference statistics must not be
mistaken for exact finite-sample t tests.

| M3 prior slope | Estimate | Conventional SE | HC3 SE | Conventional95% interval | HC3 exploratory95% interval |
| --- | --- | --- | --- | --- | --- |
|A–D|0.345796|0.117844|0.134428|[0.112604,0.578988]|[0.082323,0.609269]|
|A–E|0.447851|0.087663|0.114383|[0.274758,0.620945]|[0.223665,0.672038]|

Units are pp of2025 adoption per additional prior-year pp. These intervals
condition on model assumptions and observed domain estimates; they are not survey
confidence intervals. Their failure to cross zero does not justify a population
significance claim under unsupported dependence/measurement assumptions.

All free coefficients for all four models and two regimes are retained in
`model_inference.csv`; there is no p-driven shortlist. The only additional
contrasts are the two pre-existing O1.4 priorities, not all396 possible contrasts:
Ontario35−Saskatchewan47 changes from4.728892 to2.630788pp; manufacturing31–33−
health62 changes from−3.219063 to−3.017136pp. All M3 point-estimate/HC3-SE changes
are in diagnostic_summary.json. These overlapping-regime differences are
descriptive sensitivity, not independent-sample effect-change tests.

Analytic leave-one-domain deletion identities retain the same columns and yield
prior-slope ranges0.306532–0.387983(A–D) and0.392309–0.476409(A–E). This supports
directional descriptive stability to individual-domain deletion, not population
robustness. It is not a new fitted/published predictive model, automatic removal
of influential points, or exhaustive sensitivity to joint/group deletions.

## Diagnostics and dependence

M3 maximum VIF is2.1749(A–D) and2.1077(A–E); full rank does not imply valid
inference. Original/standardized-prior condition numbers, residual quantiles,
skew/excess kurtosis, leverage and Cook's distance are recorded for all models.
A–D has3 leverage flags at2p/n and15 Cook flags at4/n; A–E has0 and15. Maximum
leverage is0.4083 and0.2862 respectively. These are descriptive flags, not formal
outlier tests or deletion instructions. Industry51 has only4 A–D observations;
industry52 has3. The prior distribution and category contrasts may be unstable
under alternative joint exclusions even if individual deletion ranges are moderate.

M3 residual skew is about0.66 in both regimes. Squared-residual auxiliary R² is
0.3395(A–D) and0.2495(A–E), suggesting nonconstant residual scale worth reporting.
Its nR²/Koenker statistic is diagnostic only; no calibrated diagnostic p-value is
claimed under unresolved dependence. Normality and constant-variance assumptions
are not established by a nonsignificant diagnostic or a visual appearance.
Negative fitted percentages and above100 flags remain explicitly recorded;
bounded outcomes and linear extrapolation limit interpretation. All original
values are preserved, with no clipping, winsorization or logit redesign.

Domains share geography/industry context and may share survey calibration,
nonresponse/imputation processes and annual respondent histories. Those facts
motivate dependence concerns but do not identify an exact covariance structure.
Fixed effects remove additive means, not arbitrary covariance. Residual group
means near zero arise from OLS orthogonality and cannot validate independence.

With13 geographic and16 industry clusters, asymptotic cluster procedures need
careful finite-cluster and dependence justification. Cluster-score ranks are
explicitly diagnosed: geographic rank12 and industry rank13 for M3, versus27
joint categorical restrictions. A one-way joint27-df Wald covariance is therefore
singular. This does not prove every smaller cluster test impossible. Two-way
clustering, CR2 or a suitably designed wild bootstrap could be investigated after
justifying the independent sampling/cluster unit, restricted hypotheses and small
sample calibration. They are not automatic solutions, and no cluster covariance
or p-value was selected to obtain a desired result here.

## Survey-design information: available versus missing

Statistics Canada's Q2 [2024 methodology](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1538792)
and [2025 methodology](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1566926)
describe cross-sectional stratified establishment sampling, inverse-probability
weights, nonresponse adjustment and calibration. These descriptions do not supply
actual respondent/replicate weights or a domain-by-year covariance matrix in the
accepted analysis package. Published categories classify SE ranges: A below2.5,
B2.5–<5, C5–<7.5, D7.5–<10, E10–<15 percentage points; F is suppressed at15 or
above. These are broad SE bands for percentage estimates, not exact CV values.

The [2025 table33-10-1004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401)
provides estimates/quality context, not the joint uncertainty needed here. No
exact domain SE/CV, respondent weights, replicate weights, cross-domain sampling
covariance or cross-year error covariance is supplied by the reviewed accepted
inputs. This is an evidence-scope finding, not a claim that controlled/custom
access can never supply them. Quality-band midpoints, endpoint choices, support
counts and equal weights are not substitute sampling variances or survey weights.

Both predictor and outcome are estimated: measurement error may affect slopes
and uncertainty; shared errors across years need not yield simple attenuation.
Quality-based inclusion is nonrandom. Design-valid inference would require an
explicit estimand and actual joint design/error information, or a validated
design-aware replicate/measurement-error approach. HC3 estimates model residual
uncertainty and cannot reconstruct that missing survey covariance.

## Multiplicity and reporting recommendation

P-values are exploratory audit outputs. Holm adjustment is supplied across240
nonintercept coefficient/contrast rows spanning models, regimes and covariance
variants; across12 nested tests; and separately across2 Pearson tests. Intercepts
remain unadjusted and are not hypothesis-search targets. These broad families
make the sensitivity to multiple examination visible. Holm can control familywise
error under valid marginal tests and arbitrary dependence, but cannot repair
invalid model/survey assumptions. Pointwise intervals are not simultaneous.
No coefficient is selected or described as significant based on either raw or
adjusted p-values. Practical magnitudes, support and stability take priority.

For the final Capstone report, retain r, adjusted slopes/contrasts, descriptive
ΔR², diagnostics and quality/influence sensitivity. State that prior use is
positively associated with later published domain estimates and that categorical
blocks add in-sample explanatory fit, with conditional/nonadditive increments.
Place exploratory p-values/intervals, if used, in a clearly labeled methods or
robustness appendix. Do not state that province, industry or a coefficient has a
statistically significant population effect, or infer causality. Out-of-sample
performance remains the separate development/temporal evaluation, not these fits.

## Reproduction and verification

The original temporal source-audit JSON artifacts are separate from this
assessment. Their committed Git blobs use LF bytes, matching the hashes in the
original validation evidence. A Windows export with automatic CRLF conversion
has different exact hashes even when LF-normalized content matches. Integration
now marks `outputs/validation/temporal_2026/source_metric_audit.json` and
`source_metric_audit_windows.json` as `-text` in Git attributes, preserving their
accepted blob bytes on checkout. The artifacts and historical hashes are not
rewritten. Previously converted exports establish normalized equivalence only;
a fresh checkout with this policy is required for an exact-byte claim. This
integrity correction neither recalculates temporal metrics nor establishes
prospective protocol compliance.

Use the existing pinned `requirements_closure.lock.txt` environment. The temporary
diagnostic module imports the existing accepted loader/reference validators; no
new dependency or parallel predictive pipeline is introduced. Output directories
must be fresh and outside Git, then only these new files are copied into
`outputs/analysis/o1_4_inference/`. Existing analytical outputs are never overwritten.

```text
python -B -m src.o1_4_inference --output-dir <fresh-external-assessment>
python -B -m unittest discover -s tests -p test_o1_4_inference.py -v
python -B scripts/run_closure_tests.py --profile complete --output-dir <fresh-external-tests>
python -B -m src.main verify-closure --profile integrated --output-dir <fresh-external-verification>
```

Set OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1 before deterministic executions.
Two complete real-development diagnostic executions were compared byte for byte.
The saved `provenance.json` records the diagnostic implementation in PR #37
(`src/o1_4_inference.py` at `20344ac`), the seven accepted input bindings and
the dependency versions used for those executions. The preserved artifact keys
record their paths at execution time. The reader introduced in PR #39 resolves
the relocated nested-model metrics through the [output layout](analysis_output_layout.md).
The [migration record](../data/reference/output_layout/analysis_migration.json)
maps the historical paths to the current files and archived processor snapshots.
Focused tests independently check SciPy simple-regression standard errors,
F=t² for one restriction, HC3 against exact leave-one-observation perturbations,
affine scaling, singularity/non-nesting failures, Holm arithmetic, deterministic
serialization and read-only accepted-membership/design/M3 replay. Real diagnostic
executions are recorded separately; CI tests fit invented data only. Actual test
counts, hashes and preservation evidence are in `validation_evidence.json`.
Verification recorded for PR #37 includes the 11 original focused tests, the complete safe suite,
and integrated saved-artifact verification. Explicit skips remain limitations,
not passed source-access or operational-isolation checks. There is no automatic
link from this assessment to predictive model selection, temporal execution or
dashboard production; only its tests join the existing safe runner.

Implementation references: [SciPy Pearson documentation](https://docs.scipy.org/doc/scipy-1.15.3/reference/generated/scipy.stats.pearsonr.html),
[HC3 definition](https://www.statsmodels.org/stable/generated/statsmodels.regression.linear_model.OLSResults.HC3_se.html),
and [Cameron and Miller's cluster-inference review](https://escholarship.org/uc/item/1jq5d0pq).
Statsmodels was consulted for the formula, not added as a dependency. No automatic
PR creation, merge, method selection or retrospective approval is part of delivery.
