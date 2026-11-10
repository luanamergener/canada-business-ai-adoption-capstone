# Independent validation of submitted PR35 temporal artifacts

## Decision and scope

**D — HOLD**, pending authorized independent label-level arithmetic and source
mapping verification. This is not a rejection based solely on a protocol
exception. Saved predictions are independently reproducible and the submitted
aggregate arithmetic is internally consistent. Those findings cannot establish
correctness of the private labels or their use in the original scoring run.

Reviewed repository: `luanamergener/canada-business-ai-adoption-capstone`.
Current main: `aa2086808e303eb89cfec4a51cd7306f0ce89edc`.
PR35 head: `f03d998ef9ef779be506cdbaacf66f6de414adbe`, open, authored by
`antonioangelyza`. Its declared source implementation is
`b68a377a0d1d862497e9e55c6769710b1c2056d6`. No PR was merged, approved or
replaced during this review. This branch adds validation only, outside the
original result directory. It is not an independent human readiness signoff.

No PREDICT_ONLY or SCORE_ONCE command was executed. No real 2026 outcome or
private label file was accessed, downloaded, inferred or published. Original
prediction/results/records remain unchanged. No model fitting, selection,
retuning, clipping or dashboard change occurred.

## Executed numerical verification

`src/saved_temporal_validation.py` reads exactly six submitted files and the
target-free feature file. It checks the existing frozen coefficient/schema
contracts, independently applies the saved coefficient formula, validates the
saved groups, and recalculates baseline arithmetic. It does not call the real
execution adapters or `score_predictions` on actual data. Regression tests use
invented outcomes only.

All **438 predictions reproduce byte for byte**, including order, float
serialization and range flags. Maximum numerical difference is zero. There are
146 unique canonical GEO × NAICS IDs and one row for each of Linear, Persistence
and Training Mean per ID. No missing/duplicate identifiers, unexpected methods,
nonfinite values or feature mismatches were found. The same IDs match the frozen
candidate and archived metadata, not merely their counts. Prior percentages
match accepted 2025 panel values exactly as Decimals. Training Mean equals the
mean of the 156 accepted development outcomes: 6.371153846153846%.

Linear produces 19 negative predictions (13.01% of its146 predictions), ranging
from -3.9788946091% to35.7562493578%; none exceed100%. Persistence ranges0–39.2%.
The negative values are mathematically correct for the frozen unbounded OLS
model but infeasible as literal adoption percentages. Their flags and unmodified
values agree with the prespecified no-clipping contract. A clipped alternative
would be a different analysis and was not calculated or substituted.

The 90 metric rows cover3 pooled,39 geography and48 industry rows. All methods
use146 pooled segments. Geographic groups have7–14 segments; industries have
1–12. Schemas, unique groups, counts, metric finiteness, error inequalities,
undefined-R² status and prediction range counts passed. For each method and each
partition, pooled MAE equals the n-weighted subgroup MAE, and pooled MSE equals
the n-weighted subgroup MSE. All methods imply the same aggregate SST for each
defined group. These are strong internal consistency checks, not independent
proof of observed outcomes or original row-level error calculations.

Submitted pooled values, **not independently recalculated from labels**:

| Method | n | MAE pp | RMSE pp | R² |
| --- | --- | --- | --- | --- |
|Linear|146|6.836195078722486|9.543531283904821|0.3070941618509462|
|Persistence|146|7.084246575342465|10.226821437393378|0.204321975|
|Training Mean|146|8.676106427818757|12.782774861286282|-0.243100661|

Full saved precision remains in the original CSV. Only Linear's full R² is
shown here; rounded comparator R² values are labeled by their displayed precision.

Independently recomputed from the saved aggregate table:

| Linear versus | MAE gain pp | Relative MAE gain | RMSE gain pp | Relative RMSE gain |
| --- | --- | --- | --- | --- |
|Persistence|0.248051496619979|3.50145204549134%|0.683290153488557|6.68135410079785%|
|Training Mean|1.83991134909627|21.2066479866688%|3.23924357738146|25.3406917710159%|

Thus the stated3.5% relative MAE improvement is arithmetically correct. Linear's
MAE is lower than Persistence in9/13 geography groups and7/16 industries. This
does not imply a universal gain. Several group R² values are negative; pooled
R² around0.307 is a descriptive comparison to the temporal sample mean, not a
causal proportion or an unbiased prospective performance estimate. Training
Mean can have negative R² because it is fixed to the development mean, not the
test sample mean. Group R² is not additive and group metrics must not be summed.

The MAE advantage over Persistence is modest in absolute percentage points;
its practical importance needs a prespecified decision context, not an invented
threshold. Paired error differences, uncertainty intervals, tests and the impact
of negative predictions on actual errors require authorized labels/residuals.
No p-value, interval or statistical significance claim is justified by the
available aggregates alone. Aggregate domains are not individual businesses;
survey estimation uncertainty, small groups, geography/industry dependence,
quality selection and one temporal cycle limit generalization.

## Provenance classification

| Item | Classification | Evidence/limitation |
| --- | --- | --- |
|Candidate digest|INDEPENDENTLY VERIFIED|12d13c1789c5c04f2bb81892d0c05d19610b0537820c31a74a673f0b11a5c040; same bytes in both records and main|
|Prediction digest|INDEPENDENTLY VERIFIED|253b5b3f59249d848699fbe5c1dcc5635af139ee94230987251160f88213557a; both records match and replay is byte-identical|
|Metric digest|INDEPENDENTLY VERIFIED|8fcfe358836d2476ec63594181a857ac8313bce2fdf3c71b1c1a9e5d01e3e0c6 matches receipt's private-name entry|
|Comparison digest|INDEPENDENTLY VERIFIED|643facdaf9fba6dcf72ecfd6b04a37da830588425bd309d12e87bc1401b8d82e matches receipt's private-name entry|
|Label digest reference|INTERNALLY CONSISTENT, EXTERNALLY UNVERIFIED|6789c961b971c5cc693a07b6249f46329487072642db69fc0932614aa3ddf976 matches archived confirmation; no original labels hashed/read here|
|Prediction bundle inventory|UNAVAILABLE FOR INDEPENDENT RECOMPUTATION|1926225f596416e096d6937b17f5d8261b066f794b9ec61538755a115d6c92b1 is a reference only; original inventory/manifest not supplied in PR35|
|Declared source tree|INDEPENDENTLY VERIFIED AS COMPATIBLE|Frozen model artifacts and four imported execution modules match b68a377 and current main|
|Actual original runtime/entrypoint|UNAVAILABLE|README's source commit does not independently attest what code ran; original invocation/script/log/runtime inventory required|
|Recorded execution order|INTERNALLY CONSISTENT, EXTERNALLY UNVERIFIED|Prediction19:17:06Z precedes scoring19:20:35Z and publication19:38:27Z on2026-11-10; editable timestamps do not prove custody or sequence|
|Normal protected execution contract|CONTRADICTED BY SUPPLIED RECORD|Exception status is not APPROVED_FOR_THIS_EXECUTION and lacks normal phase/runtime authorization fields; the supplied record alone cannot pass the standard gated adapter|
|Direct instruction from Angelyza|EXTERNALLY UNVERIFIED|PR/records report it; the original instruction and its authority/scope are not authenticated here|

Hash matches establish integrity/cross-reference consistency, not statistical
correctness. The original custom execution script, if any, is not recreated or
silently assumed identical to the gated adapter.

## Source, cohort and methodological credibility

Fresh official WDS metadata and three ZIP HEAD checks succeeded on2026-11-10;
metadata response bytes match the PR34 cache. No observation body was requested.
The source contract is Statistics Canada33-10-1167-01: actual AI use in producing
goods/delivering services in the preceding12months, Q2 2026, overall Yes, percent,
canonical13 province/territory codes and16 broad industry codes. Collection was
April1–May6,2026; release wasMay27. The rolling window is not calendar-year2026.
Official API documentation: https://www.statcan.gc.ca/en/developers/wds/user-guide.

Reconciliation using accepted2025 values and archived target quality metadata
reproduces208 candidate domains,167 eligible prior observations,146 retained
and21 exclusions (11 E,10 F), with41 already ineligible. Coverage is87.425% of
eligible2025 domains and70.192% of the208-domain grid, not business-population
coverage or a survey response rate. Exact retained IDs match all three methods.
Current official raw source bytes, version and row-level outcome mapping remain
unverified; matching archived counts/IDs and current metadata cannot prove them.

Model artifact c31b5be was committed2026-11-07. Source-confirmation metadata
885221c records prior actual-outcome preparation and was committed2026-11-09;
the hardened candidate6aa9f9e followed on2026-11-10. These are repository dates,
not proof of the first outcome exposure or independent model-freeze decisions.
Predictors contain accepted2025 values only, and replay shows no outcome-derived
predictor. Global absence of outcome influence on model selection, preparation
or the original runtime cannot be established without exposure/access records.

The records explicitly acknowledge no four-member freeze/readiness before
execution. Prediction and scoring separation is asserted and timestamps are
ordered, but OS custody/identity/network separation and the actual original
label digest remain externally unverified. The scoring receipt claims a consumed
COMPLETED attempt: preserve it and reconcile that attempt; do not rerun SCORE_ONCE
to repair missing validation evidence.

The study cannot currently be described as an independently verified unseen or
prospective test. A **retrospective, previously exposed temporal evaluation** may
be reportable, with explicit protocol deviations, if preserved-label arithmetic,
mapping, original-run provenance and permissible result use are established.
That decision must not retroactively manufacture approvals. Numerical reliability,
reproducibility and protocol compliance are separate assessments.

## Research-objective coverage

| Objective | Evidence/method | Review conclusion | Limitation |
| --- | --- | --- | --- |
|O1 adoption gaps/change and adjusted association|Accepted development outputs and existing O1.4|No original contribution replaced; this review does not establish new associations|Temporal prediction is not causal or adjusted-association evidence|
|O2 coverage, quality, denominators/predictors|Exact ID reconciliation and official metadata|SUPPORTED for saved predictor/archived cohort compatibility|Current raw outcome version/mapping and broader historical source scope remain unverified|
|O3 later-cycle predictive comparison|Exact frozen prediction replay and aggregate benchmark arithmetic|PARTIALLY SUPPORTED; numerical consistency established|Genuine verified temporal error estimates await authorized observed-label arithmetic and source mapping|
|O4 conditional profiles/decision guidance|Existing group outputs preserved; heterogeneity reviewed|PARTIALLY SUPPORTED as conditional descriptive interpretation|No clustering, policy-effect or universal benefit claim; dashboard/report belong to group|

## Required actions before acceptance

1. Custodian: provide an authorized controlled verification against the preserved
   original labels and frozen saved predictions. Independently calculate each
   pooled/group MAE, RMSE and R² with the same146 IDs; check each published row.
   This is a post-hoc arithmetic audit, not another prediction or SCORE_ONCE run.
   Release only aggregate discrepancy/status evidence and authorized provenance,
   never row-level outcomes or residuals.
2. Custodian/source owner: verify actual label bytes against the receipt, the
   original source CSV/metadata/version hashes and source-to-ID mapping, quality
   exclusions and observation definitions. Distinguish historical source version
   from today's public download; do not overwrite either.
3. Producer: supply original invocation/script hash, declared source checkout,
   bundle inventory bytes/hash algorithm and execution/custody chronology. Provide
   the actual instruction's scope and decision-owner disposition of the exception.
4. Research owners: decide permissible retrospective/exploratory reporting,
   disclose prior exposure and protocol exceptions, preserve no-clipping results,
   and limit claims to supported aggregate-domain evidence. Do not label these
   results prospective, independently approved, causal or statistically superior.

No demonstrated numerical correction to the original artifacts is requested.
HOLD concerns essential unverified evidence, not an automatic rejection of the
admitted exception. If the arithmetic/mapping checks pass and exception handling
is explicitly documented, **B — ACCEPT WITH EXPLICIT LIMITATIONS** is a possible
later disposition; unconditional ACCEPT is not supported by this review.

## Reproduction and test evidence

The versioned JSON report and V01–V15 matrix are under
`outputs/validation/pr35_independent/`. Original PR35 files are not copied into
this branch. Extract only the six explicit submitted paths from head f03d998 and
the target-free `outputs/core/model_package/temporal_test_features.csv` from
source b68a377 using binary Git blob reads, retaining their original bytes.
Never extract protected label or raw-source paths. The original file digests in
`validation_report.json` identify the exact inputs required.

```text
python -B -m src.saved_temporal_validation --result-dir <saved-PR35-files> --feature-path <pinned-target-free-features> --output-dir <fresh-external-validation>
python -B -m unittest discover -s tests -p test_saved_temporal_validation.py -v
python -B scripts/run_closure_tests.py --profile complete --output-dir <fresh-external-test-evidence>
python -B -m src.main verify-closure --profile integrated --output-dir <fresh-external-saved-verification>
```

Executed Windows complete suite:539 tests,520 passed/19 explicit skips, including
9 new deterministic mutation tests. Integrated saved-artifact verification passed
without refitting; all93 preservation hashes are unchanged. A Git merge-tree
simulation against current main is clean, with only additive .gitattributes
changes; no merge operation moved a branch or modified PR35. Exact-head Linux CI,
when available, is recorded separately and never inferred from the prior501-test
source-tree run. This validation branch does not change main or PR35.
