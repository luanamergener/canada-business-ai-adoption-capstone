# PR35 temporal validation follow-up

This supplement addresses V08, V09, V10 and V12. It preserves the existing prediction, metric and execution-record bytes. It is technical evidence for Fernando's review, not a claim that his HOLD has been lifted or that prior approvals existed.

## V08: Original observed values and metric arithmetic

`scripts/verify_temporal_source_results.py` is a separate standard-library audit implementation. It does not import the model or scoring modules, fit or predict, change the selected sample, or modify the original scoring receipt.

The audit parses the original 2026 CSV and its metadata, reconstructs the 146 retained label rows in memory and checks the resulting exact SHA-256 against the scored-label fingerprint. A matching cryptographic fingerprint establishes the same bytes were reconstructed; the optional `--labels` argument additionally compares the actual private file byte for byte. No row-level outcomes are exported.

It independently calculates MAE, RMSE, R2, sample counts, undefined-R2 states, range counts and baseline improvements. All 90 saved metric rows and both baseline comparison rows agree, with numerical comparisons at relative/absolute tolerance 1e-12 and exact count/key comparisons. This is an arithmetic validation of the saved run, not a new temporal scoring attempt or model selection exercise.

Evidence: `outputs/validation/temporal_2026/source_metric_audit.json`. This assistant-executed technical evidence does not replace independent human review. The Windows rerun can be saved alongside it with a distinct filename.

## V09: Source snapshot and canonical mapping

- Statistics Canada table: **33-10-1167-01**, Q2 2026.
- Source URL: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310116701
- CSV SHA-256: `f1a913a677f60c599db0e6a4341b403428b85303337284f6a4bc70e78a22735f`.
- Metadata SHA-256: `f5d60c4d7fe6844901f1907bb5fba09ae0246db0e68673203163f08ae952cfc7`.
- Scored label SHA-256: `6789c961b971c5cc693a07b6249f46329487072642db69fc0932614aa3ddf976`.
- Prediction SHA-256: `253b5b3f59249d848699fbe5c1dcc5635af139ee94230987251160f88213557a`.

Metadata supplies the canonical geography/industry labels, codes and dimension member coordinates. The audit checks all 208 original-source domains, exact source coordinates, geography DGUIDs, reference year, AI-use response, percentage units, and quality/value-state consistency. It checks the 2025 predictor endpoints against the accepted panel and the source-backed 167-row mapping. Exactly 146 domains are retained; the 21 exclusions consist of 11 E-quality numeric estimates and ten F-quality unpublished values. Nothing unavailable is converted to zero. Composite industry codes remain strings.

These hashes identify the exact supplied snapshot. The check does **not** independently authenticate its historical download date or guarantee that the live Statistics Canada table still has identical bytes. A current download must not silently replace the pinned snapshot. If original retrieval-vintage evidence is required, it remains a separate source-custody item.

## V10: Actual execution chronology and limitation

The prediction run used implementation `b68a377a0d1d862497e9e55c6769710b1c2056d6` and candidate `12d13c1789c5c04f2bb81892d0c05d19610b0537820c31a74a673f0b11a5c040`.

- Prediction execution record: `outputs/model_results/temporal_2026/prediction_execution_record.json`, timestamp **2026-11-10 19:17:06.730396 UTC**.
- Scoring receipt: `outputs/model_results/temporal_2026/scoring_receipt.json`, started **19:20:35.357079 UTC**, completed **19:20:35.385476 UTC** on the same date.

Execution proceeded under Angelyza's direct instruction before the outstanding four-member freeze and independent readiness decisions were recorded. The prediction script verified bundle, runtime-module, feature and development-artifact hashes, then invoked the prediction primitives directly rather than the phase-approval adapter. The scoring script likewise invoked the scoring primitive directly after hash, membership and range validation and creation of a separate one-time receipt. Private labels were accessed for scoring on the host, outside the prediction Sandbox. Readiness probes supplied preparation evidence but did not establish independent signoff or a separately approved scoring arrangement.

Therefore this was **not a protocol-compliant, team-approved execution under W1-02**. Technical review, successful checks and PR merge do not retrospectively establish prior approval. Both original records are retained unchanged, and later validation must be described as later validation. The 2026 outcomes have now been used for evaluation; they cannot be treated as a fresh unseen test for further tuning. No retuning is proposed.

## V12: Final interpretation and limitations

| Method | Segments | MAE (pp) | RMSE (pp) | Temporal R2 | Predictions below zero |
|---|---:|---:|---:|---:|---:|
| Frozen Linear | 146 | 6.836 | 9.544 | 0.307 | 19 |
| Persistence | 146 | 7.084 | 10.227 | 0.204 | 0 |
| Development training mean | 146 | 8.676 | 12.783 | -0.243 | 0 |

The frozen Linear model has the smallest MAE and RMSE on this single 2025-to-2026 temporal test. Relative to persistence, MAE decreases by 0.248 percentage points (3.5%) and RMSE by 0.683 percentage points. The improvement is modest; no significance or general superiority claim follows from these point estimates. Temporal R2 is an out-of-sample comparison against the test-outcome mean and must not be presented as causal explanation or as the development in-sample R2. Negative training-mean R2 means it has greater squared error than the test-outcome mean benchmark.

Nineteen Linear predictions (13.0%) are below zero; none is above 100. Values are retained without clipping. A negative prediction is not a valid negative adoption rate and limits direct segment-level use. Errors remain material despite the benchmark improvement.

The sample includes only 146 eligible matched regional-industry domains, not individual businesses and not a business-weighted national sample. Quality-based exclusions can affect representativeness. Survey-estimate uncertainty, repeated/related domains, small group counts and one observed temporal transition limit generalization. Group MAEs/RMSEs/R2 must not be summed or averaged to reproduce pooled results. Undefined group R2 remains undefined. Group comparisons need their sample counts.

The results support cautious decision support alongside actual data and contextual evidence, not causal intervention claims, funding rules based only on predictions, or guaranteed performance in future years. Later independent numerical validation cannot remove the execution-protocol limitation documented above.

## Review disposition

- V08: original-source hash binding and arithmetic evidence supplied; Fernando's review pending.
- V09: exact snapshot and canonical mapping evidence supplied; original retrieval date is not authenticated.
- V10: execution deviation and original records documented without retrospective approval claims.
- V12: interpretation and analytical/procedural limitations supplied for review.

Fernando should record whether each item is accepted, accepted with the stated limitation, or requires further evidence. Do not replace the review status with CLOSED merely because this supplement exists.
