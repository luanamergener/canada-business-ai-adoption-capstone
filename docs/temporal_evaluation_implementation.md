# 2025→2026 temporal evaluation: implementation handoff

## Delivered and execution status

This change adds `src/temporal_evaluation.py` and `tests/test_temporal_evaluation.py`.
It implements original-unit frozen Linear prediction, persistence and the fixed
development training-mean benchmark; exact temporal key matching; pooled,
regional and industry MAE/RMSE/R²; range diagnostics; and benchmark gains.
No fitting, tuning, clipping or outcome-dependent sample selection is performed.
Ridge is not added to the temporal model set: Core Linear is the proposal's frozen
challenger. Development winner rankings do not reopen temporal model selection.

The CLI provides **draft freeze preparation only**. The pure prediction and
scoring functions are tested building blocks, not an authorized production
scoring command or a completed 2026 evaluation. No real temporal feature file,
2026 outcome, or temporal score was opened/generated during implementation.
Development artifact checks and draft generation used existing 2024–2025 files.

## Current protocol and remaining work

Follow `docs/W1-02_reviewer_evaluation_protocol.md`, especially its reviewer-
controlled freeze section. It requires four-member freeze approval, independently
reviewed input/feature/label hashes, runtime controls and accepted roles. Carlos
performs one-time scoring in his label-custodian session. No role acceptance,
readiness or approval is inferred here. Existing development-results acceptance
does not authorize a temporal test.

Before real prediction or scoring, the team must:

1. Review and accept reuse of the original-unit **primary_AD** full-development
   coefficient export as the frozen Linear artifact. This uses the existing
   accepted fit without another fitting run. Retain coefficient/configuration/
   development-source hashes and document acceptance of this representation.
2. Validate the authoritative target-free test package and independently pin its
   exact 146 primary test IDs and feature-file hash. Do not infer test eligibility
   from numeric availability or reselect after viewing outcomes. This module does
   not authenticate the historical test package or its membership by itself.
3. Complete the actual runtime/control and four-member approval records.
4. In the authorized prediction session, call `predict_frozen` with the approved
   target-free rows, coefficients, development mean and exact ID list. Capture a
   deterministic prediction CSV and SHA-256 outside the repository; bind it to
   approved source/configuration/implementation hashes. The custodian must verify
   this exact prediction-file digest and membership before scoring.
5. In Carlos's authorized label session, verify the independently approved label
   hash/schema and prediction digest, then call `score_predictions` exactly once.
   The returned row-level outputs include outcomes and must remain in custodian
   storage. Agree which aggregate summaries may be released. Do not publish the
   returned residual rows automatically.
6. Add the reviewer-specific I/O adapter and one-time execution log once the
   accepted custody environment, label schema, evidence references and approved
   hashes are known. Do not invent approval-file formats or change the existing
   `src/main.py` development commands to accept temporal outcomes.

A JSON digest or four nonempty name fields cannot establish independent
approval or OS isolation. The draft deliberately contains null acceptance and
readiness fields. No real scoring CLI is exposed before that handoff is settled.
The expected 146 count is a protocol expectation, not a fresh source audit.

## Commands available now

From the repository root in the existing project environment:

```powershell
python -B -m unittest discover -s tests -p "test_temporal_evaluation.py" -v
python -B -m src.temporal_evaluation prepare-freeze --result-dir outputs/model_results/development --output-dir outputs/validation/temporal_freeze_draft
```

Use a fresh output directory. Freeze preparation verifies saved development
artifacts, checks primary coefficient inventory and computes the training mean
from the 156 primary development outcomes. It does not open test features or
labels, change inputs, authorize execution or fit models.

## Computational contract

`predict_frozen(features, coefficients, development_mean, expected_ids)` accepts
target-free six-column `core_model_data.TEST_FIELDS` rows for 2025→2026 only.
It reuses original-unit coefficients; no scaler is learned on test features.
Raw negative or above-100 predictions remain raw. Range flags use the frozen
1e-10 pp tolerance. All three methods predict the identical approved sample.

`score_predictions(predictions, labels, expected_ids)` requires label columns:
`transition_id, geography_code, industry_code, target_year, observed_percent`.
This is an explicit adapter contract, not a claim about the current private
label-file layout. Any custodian conversion must be reviewed and recorded.
Missing, duplicate, extra or mismatched IDs stop evaluation; no inner join drops
rows. Labels must be finite percentages and target year 2026. Predicted minus
observed defines signed error. MAE/RMSE and absolute benchmark gains use adoption
percentage points. Positive gains mean lower Linear error. Relative MAE gains
are percentage reductions; zero baseline error produces an undefined relative
gain. R² is undefined for single or constant-outcome groups and can be negative
otherwise. It is not a percentage-point adoption gap or a causal estimate.

Primary evaluation is implemented. A separate A–E temporal sensitivity run needs
its own reviewed feature/label membership, frozen fit and declared reporting
plan; the existing 193 development rows do not establish that test sample.

## Local evidence

- 14 invented-data tests passed, including hand-calculated metrics, sample/key
  rejection, coefficient-source checks, raw range violations, CSV Boolean flags,
  undefined R² and no real scoring CLI.
- Draft preparation succeeded against the unchanged saved development artifacts.
- No real 2026 inputs, outcomes, predictions or performance results were used.

This is a preparation branch for peer review. Do not describe it as a completed
or scored temporal evaluation in the report/dashboard.
