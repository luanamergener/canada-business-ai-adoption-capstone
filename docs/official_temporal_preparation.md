# Official-source temporal preparation and execution handoff

## Scope and verified source contract

This implementation extends the existing pipeline; it does not fit models or
replace accepted analyses. The starting main commit is
`b68a377a0d1d862497e9e55c6769710b1c2056d6`. The isolated implementation branch is
`codex/official-temporal-preparation`. Dashboard work is excluded.

Official WDS metadata and download locators were retrieved on 2026-11-10.
HEAD requests confirmed HTTP 200 for all three official ZIP downloads without
requesting observation bodies. Original metadata responses and their hashes are
under `data/reference/temporal_preparation/official_metadata/`.

| Cycle | Statistics Canada table | Release | Collection | Measure |
| --- | --- | --- | --- | --- |
|2024|33-10-0825-01|2024-05-27|April 2–May 6, 2024|Actual AI use in producing goods/delivering services over the last 12 months|
|2025|33-10-1004-01|2025-05-27|April 1–May 5, 2025|Same overall-use construct|
|2026|33-10-1167-01|2026-05-27|April 1–May 6, 2026|Same overall-use construct|

Authoritative endpoints:

- https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata (POST the three product IDs).
- https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/33101167/en
- https://www150.statcan.gc.ca/n1/tbl/csv/33101167-eng.zip
- https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310116701
- https://www.statcan.gc.ca/en/developers/wds/user-guide

The January 1 WDS reference date labels a survey cycle; it is neither release
date nor the observation window. The rolling twelve-month responses are not
calendar-year point-in-time adoption. The unit is percent (WDS code 239), the
response is overall Yes, and scalar ID must be 0. Planned future adoption is
never substituted. Thirteen provinces/territories and sixteen canonical broad
industry groups define 208 domains; Canada totals and other business-size
dimensions are excluded. Member labels, classification codes and classification
type 74 are checked across all three cycles. This establishes the checked code
contract, not an independently inferred NAICS edition.

ZIP Last-Modified dates can postdate publication. They do not prove a numerical
revision. Current raw-file hash equality remains unverified until authorized
acquisition. Private preparation records current raw hashes and compares the
source CSV with the archived `source_reconciliation.json`; it preserves both
versions and reports drift.

## Implemented integration

`src/temporal_preparation.py` provides four operations:

1. `acquire-metadata`: official metadata and download locators, optional HEAD
   availability probes; no observation ZIP is downloaded.
2. `prepare-inputs`: accepted 2024–2025 panel/lineage plus pinned metadata-only
   eligibility produce deterministic development/features, domain mapping,
   exclusions, coverage denominators and provenance. No local outcome file is
   required. The archived mapping is an executable fallback, explicitly labeled
   `ARCHIVED_METADATA_ONLY`, not current-source authentication.
3. `acquire-private-source`: after externally verified source-preparation custody
   authorization, retrieve original official 2026 ZIP bytes into fresh private
   storage outside every Git worktree.
4. `prepare-private-outcomes`: in the authorized trusted preparer context, reuse
   existing source selectors, transition constructor and independent validation.
   Write only metadata/predictors publicly, and separately store original Core
   labels plus the five-column label adapter consumed by the existing scorer.
   No prediction or scoring occurs in either preparation operation.

The existing `core_model_data`, `core_transitions`, `coverage_matrix`,
`temporal_handoff` and `temporal_evaluation` contracts are reused. Accepted
development bytes, four frozen execution modules, frozen specifications,
coefficients and saved results are unchanged.

Counts are calculated from normalized source keys and A–D numeric eligibility
at both endpoints. Missingness, duplicates, unknown codes, wrong periods,
units, coordinates/DGUIDs and contradictory quality metadata fail validation.
Current counts are compared with historical expectations, never forced to them.
Changed cohorts are retained as candidate preparation evidence but cannot enter
the fixed accepted adapter without an explicit methodological decision.

`core_runtime --temporal-freeze` adds a version-2, fifteen-file target-free
transfer bundle containing the existing prediction modules, frozen model files,
model package, draft freeze, checker and unapproved policy. Schema-1 seven-file
exports remain supported. Exact inventories, every file hash, feature/package
bindings and cohort membership are verified. The transfer bundle is not an
isolated environment and authorizes no execution. Trusted acquisition code is
excluded from its runtime inventory.

## Reproduce safe preparation

Use Python 3.13 and `requirements_closure.lock.txt` in the supported pinned
environment. Choose fresh output directories outside Git worktrees. Commands
below use shell-neutral placeholders; substitute actual absolute paths/hashes.

```text
python -B -m src.temporal_preparation acquire-metadata --probe-downloads --output-dir <fresh-metadata>
python -B -m src.temporal_preparation prepare-inputs --metadata-dir <fresh-metadata> --target-metadata-path docs/temporal_review/evidence/temporal_id_mapping_METADATA_ONLY.csv --target-metadata-sha256 e45e63d25f641edd04ae25506b6f925357c07b606a3bb8f94ca31f706e9a40f1 --output-dir <fresh-public>
python -B -m src.temporal_handoff prepare-features --result-dir outputs/model_results/development --feature-path <fresh-public>/model_package/temporal_test_features.csv --package-manifest <fresh-public>/model_package/package_manifest.json --panel-path data/processed/cleaned_analytical_dataset.csv --output-dir <fresh-draft>
python -B -m src.core_runtime --package-root <fresh-public>/model_package --temporal-freeze <fresh-draft>/temporal_bound_freeze.json --result-dir outputs/model_results/development --output-dir <fresh-transfer>
python -B scripts/run_closure_tests.py --profile complete --output-dir <fresh-test-evidence>
python -B -m src.main verify-closure --profile integrated --output-dir <fresh-saved-verification>
```

The current archived metadata yields 167 eligible 2025 predictors, 146 retained,
21 excluded (11 E, 10 F), with 41 already ineligible from 208 domains. The 438
rows are an expectation for three frozen methods, not generated predictions.
The regenerated feature file differs in textual numeric serialization from the
historical feature bytes; IDs and Decimal predictor values are checked separately.
New bytes require freeze decisions on the new packet. Old approvals do not
transfer automatically. Original packets and accepted results are preserved.

## Authorized custodian continuation

No additional approval has been verified. Do not manufacture an approved record.
Before protected-source acquisition, the designated custodian must establish and
independently verify an external authorization record with these exact fields:

- `schema`: `temporal-source-preparation-authorization-v1`;
- `status`: `APPROVED_FOR_THIS_PREPARATION`, phase `TRUSTED_SOURCE_PREPARATION`;
- `table_id`: `33101167`, actual `runtime_identity` host and user;
- `custodian`, `custody_acceptance_reference`, `source_access_authorization_reference`;
- `metadata_manifest_sha256`: exact metadata acquisition manifest digest;
- `prediction_authorized`: false and `scoring_authorized`: false.

Hashing that record checks integrity; it does not authenticate or create a human
decision. The operator must verify the referenced authority. Records and private
data stay outside Git. The software validates the record before network access
to the ZIP or reading private source bytes.

```text
python -B -m src.temporal_preparation acquire-private-source --metadata-dir <metadata> --authorization <approved-preparation-record> --authorization-sha256 <verified-record-hash> --output-dir <fresh-private-source>
python -B -m src.temporal_preparation prepare-private-outcomes --metadata-dir <metadata> --authorization <approved-preparation-record> --authorization-sha256 <verified-record-hash> --private-source-dir <private-source> --public-dir <fresh-public> --private-dir <fresh-private-labels>
```

Review current hashes, exclusions, population coverage and source revisions.
Require an explicit decision for any cohort or definition change. Then use the
existing `prepare-features` and transfer commands above on the resulting public
bundle. Carlos accepts custody and validates exact ID/label mapping; Fernando
independently reviews real runtime identity, mounts, denied access and network
isolation; Carlos, Fernando, Angelyza and Luana decide on the same exact frozen
packet and execution arrangement. Role assignments and CI are not approvals.

Use the existing `src.temporal_handoff predict` adapter only after a valid
separate PREDICT_ONLY record exists; confirm actual command options with `--help`.
Move only target-free features, frozen models/code and verified authorization
into the approved runtime. Never mount labels or source ZIPs there. Freeze and
hash predictions before the custodian's separately authorized `score` command.
The scorer consumes the private `temporal_observed_labels.csv`, never an
improvised substitute, and uses the required once-only receipt. No refit,
retuning, model selection, clipping or baseline change is permitted.

Prespecified MAE/RMSE are percentage points, alongside R² where meaningful and
the existing persistence/development-mean baselines. Report metric sample sizes,
domain coverage, exclusions and prediction range. Regional holdout evidence is
not genuine temporal performance. Do not add unjustified uncertainty estimates.
Publish only authorized aggregates after disclosure/review; never raw outcomes.

## Research evidence and acceptance

The submitted `Grp3_Project Proposal.pdf` (SHA-256
`3ccfda013b8c91747b3326103b8c8272b7655fe3cf2f6b210357bf3024b3b502`),
pages 3 and 6–8, explicitly specifies frozen once-only 2025→2026 evaluation.
Its formal academic approval is not independently evidenced here. Proposal-only
exploratory metrics are not substituted for accepted model outputs.

| Objective | Evidence and method | Actual support | Limitations/status |
| --- | --- | --- | --- |
|O1 comparable adoption gaps/changes and adjusted associations|Accepted panel; `outputs/analysis/statistical_findings.csv`, `o1_4_*.csv`; annual/paired summaries and adjusted OLS|Saved development results verified without refitting|SUPPORTED for development; associations are not causal effects; group interpretation pending|
|O2 quality, coverage, denominators and predictors|416 accepted rows/lineage, preservation contract, official metadata, computed eligibility|Development and archived temporal reconciliation reproduced|PARTIALLY SUPPORTED; independently acquired current raw outcomes/version and legacy all-year source scope remain pending|
|O3 parsimonious predictions and later-cycle comparison|349 saved residuals, 1,396 saved OOF rows; regional holdouts; frozen temporal adapters|Development evidence verified; target-free inputs generated|PARTIALLY SUPPORTED; no actual temporal predictions, metrics or generalization evidence|
|O4 conditional profiles and decision guidance|Existing Q3 tables/measurement documentation and proposal|Existing contributions preserved|PARTIALLY SUPPORTED; no recreation of exploratory clustering; final interpretation/report/dashboard remain group work|

Executed evidence, exact file hashes, readiness requirements and AC01–AC16
statuses are in `outputs/validation/official_temporal_preparation/closure_register.json`.
The register distinguishes implemented and synthetic-tested private paths from
real execution. Local verification uses the existing pinned environment; it does
not claim a fresh dependency installation. CI on the exact proposed/final commit
is recorded separately in GitHub. Windows skips and unavailable raw-source
integrations are limitations, not passed empirical checks.

Technical implementation can be reviewed independently of execution approval.
End-to-end validation against current private source bytes and real temporal
scientific validation remain BLOCKED until the custody/freeze/readiness and
phase-specific authorizations above are evidenced. This workstream is not CLOSED
merely because code tests pass or a PR exists.

## Verified integration receipt and concurrent work

PR34 merged normally on 2026-11-10 at
`a6040894d695450d94c8332fb3646216eb45cd29`. Actual-main complete CI
[42888840721](https://github.com/luanamergener/canada-business-ai-adoption-capstone/actions/runs/42888840721)
passed: 530 tests, 515 passed and 15 explicit Linux skips, plus integrated
saved-artifact verification. Actual-main local Windows verification ran 530
tests, 511 passed and 19 skips; target-free replay was byte-identical and all
93 hashes matched. This later receipt changes documentation/evidence only.

During integration, Angelyza opened concurrent
[PR35](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/35),
head `f03d998ef9ef779be506cdbaacf66f6de414adbe`, claiming 2026 predictions and
scoring results. This workstream inspected only its changed filenames and two
execution records, not predictions, metrics or protected outcomes. Its prediction
record declares `USER_DIRECTED_PROTOCOL_EXCEPTION_NOT_TEAM_APPROVED`, with
independent readiness and four-member freeze explicitly false. Its scoring
receipt claims completion under direct user instruction in another context;
that authority and the results were not independently authenticated here.

PR35 was not changed, merged, closed or adopted by this workstream. The safe
implementation and source discovery reported above are independently verified;
they do not establish authorization or scientific validity of that concurrent
run. Before accepting results or attempting any real execution, the designated
custodian and decision owners must reconcile the claimed prior execution,
exception authority, provenance and once-only scoring receipt. Do not silently
repeat scoring or optimize models against outcomes. The register records this
additional gate and does not claim that no external execution has been reported.
