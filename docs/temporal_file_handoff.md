# Temporal feature-bound freeze and file adapters

This extends the preparation in PR #28 with `src.temporal_handoff`. The original
`src.temporal_evaluation` primitive/prepare-freeze CLI remains unchanged. No real
2026 labels, predictions or scores were used to develop this adapter.

## What is available

- `prepare-features`: verify saved development artifacts; validate the existing
  146-row target-free feature file against its package manifest and its 2025
  predictors against the accepted development panel; record exact features,
  IDs, coefficients, development mean, configuration and implementation hashes.
- `predict`: a separate file-based adapter for the authorized model session;
  applies frozen original-unit Linear coefficients, persistence and the fixed
  development training mean. All 146 rows receive all three predictions (438
  rows). No model fitting, new standardization, Ridge selection, clipping or
  label access occurs.
- `score`: a separate custodian adapter requiring the exact approved prediction
  and label hashes; reports pooled, geographic and industry metrics plus Linear
  gains against both baselines. Only private aggregate files are written. No
  labels, joined prediction/label rows or metric values are printed.

The primary A–D population only is implemented. A temporal A–E population needs
separate reviewed eligibility, coefficients and a declared reporting plan.

## Preparation command: safe to run before approval

From repository root in the existing project environment:

```powershell
python -B -m unittest discover -s tests -p "test_temporal*.py" -v
python -B -m src.temporal_handoff prepare-features --result-dir outputs/model_results/development --feature-path outputs/model_results/core_handoff/model_package/temporal_test_features.csv --package-manifest outputs/model_results/core_handoff/model_package/package_manifest.json --panel-path data/processed/cleaned_analytical_dataset.csv --output-dir outputs/validation/temporal_bound_freeze_draft
```

Choose a fresh output directory. Output contains `temporal_bound_freeze.json`
and `execution_record_TEMPLATE.json`. Both remain draft. Existing provisional
package provenance is not promoted to accepted temporal eligibility. The feature
SHA and exact IDs are bound; custodian confirmation of test eligibility remains
explicitly unverified. Published quality/reliability at the 2026 endpoint is not
checked here because that would require the label custodian's approved inputs.

If the panel has Windows CRLF but is exactly equal after LF normalization to the
historical accepted bytes, preparation accepts it for the read-only 2025 value
comparison and records both its actual working-byte hash and this limitation.
It never rewrites panel bytes. Feature-file bytes must match their own manifest
exactly; no feature normalization is performed.

## Reviewer adoption and four-member acceptance

The team must review the new record contract and adapters, including reuse of
the existing primary full-development coefficient representation, before real
execution. Freeze final code bytes after commit/checkout line endings stabilize.
All four member acceptance links must identify the same packet digest and scope.
The independently held execution record must also identify the actual host/user,
readiness signoff and custodian eligibility evidence. Use separate records for
`PREDICT_ONLY` and `SCORE_ONCE`; the latter pins prediction and label SHA-256 and
a single absolute `scoring_receipt_path` controlled by the reviewer.

The template cannot run. An approved record requires schema
`temporal-execution-record-v1` and status `APPROVED_FOR_THIS_EXECUTION`.
**Filling JSON fields or supplying a matching hash is not independent signoff,
authentication, four-member agreement or proof of isolation.** Those are real
external prerequisites under W1-02, not controls established by this software.
The operator supplies the record digest independently approved outside the
runtime; do not derive a new self-approval digest merely to pass a check.

Readiness roles, label custody and evidence references are not assigned by this
implementation. W1-02 remains unchanged. Prior PR #25/#27 reporting acceptance
is not authorization for this temporal test. Approval for prediction must not be
reused as approval for label scoring.

## After approval: file contracts

`python -B -m src.temporal_handoff predict --help` and `score --help` list exact
arguments. These commands are not to be run on real inputs until the separate
execution records and controls apply.

Prediction accepts the reviewed target-free six-column TEST_FIELDS CSV, a
reviewed freeze path, externally approved execution-record SHA and the pinned
development result directory. Its outputs are `temporal_predictions.csv` and
`prediction_manifest.json`, outside the repository. The reviewer must verify the
prediction digest, feature hash and exact memberships before signing the
custodian scoring record. No test rows may be added, dropped or repaired after
viewing outcomes.

The private label adapter contract is exactly:
`transition_id,geography_code,industry_code,target_year,observed_percent`.
The custodian must map the actual private label schema to this contract and
validate eligible IDs and quality beforehand; do not invent or infer missing
labels. Labels must be finite percentages for 2026, with exact 146 approved IDs.
The program does not scan directories for inputs. Private label paths are not
stored in public outputs.

Scoring emits three files outside the repository:

- `temporal_metrics_PRIVATE.csv`
- `temporal_baseline_comparisons_PRIVATE.csv`
- `temporal_evaluation_manifest_PRIVATE.json`

Regional/industry groups can be small or singleton, so **even aggregate outputs
remain private until disclosure review**. Undefined R² is blank, not zero. No
automatic Tableau publication occurs. The custodian releases only agreed
summaries; no protected rows should be committed.

## One-time receipt and failures

The exact fixed receipt path is part of the approved custodian record. It is
created exclusively before labels are read. Repeating scoring against that path
fails even with a different output directory. The receipt is deliberately
retained on failure: the reviewer must investigate and explicitly authorize any
recovery; do not delete it or choose another record/path to retry.

This is an application-level guard. An operator with filesystem write access
can remove files, modify records or copy environments. Independent custody,
access controls and the reviewer's authoritative execution log remain necessary.
The program cannot enforce a global one-time guarantee across machines.

## Local tests

28 temporal tests passed (14 existing computation tests plus 14 adapter tests).
Adapter tests use invented features, coefficients, labels and test-only execution
records, and mock the already separately tested development-artifact verifier
for fixture preparation. They do not establish real approvals or runtime
isolation. Feature-bound draft generation also succeeded against the unchanged
uploaded development artifacts and target-free package. No real predictions or
scores were generated.
