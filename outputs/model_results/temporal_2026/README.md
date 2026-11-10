# 2026 temporal evaluation results

Source implementation: b68a377a0d1d862497e9e55c6769710b1c2056d6.
Candidate SHA-256: 12d13c1789c5c04f2bb81892d0c05d19610b0537820c31a74a673f0b11a5c040.

Saved predictions cover the same 146 primary A-D segments for frozen Linear,
persistence and development training mean: 438 prediction rows.

Pooled results:
- Linear: MAE 6.836195079 pp; RMSE 9.543531284 pp; R2 0.307094162.
- Persistence: MAE 7.084246575 pp; RMSE 10.226821437 pp; R2 0.204321975.
- Training mean: MAE 8.676106428 pp; RMSE 12.782774861 pp; R2 -0.243100661.

Linear has 19 below-zero predictions, retained without clipping.
No models were refitted or retuned using the temporal results.

temporal_metrics.csv contains pooled, geography and industry rows.
Filter dimension=pooled for the overall comparison. Do not sum group metrics.

Metric and comparison CSVs are byte-identical copies of the private scoring
outputs, renamed for sharing. The original filenames and hashes are retained
in scoring_receipt.json. Private observed labels are not included.

Execution occurred under Angelyza's direct instruction before the outstanding
team freeze/readiness decisions were recorded. Original execution records are
included unchanged. Numerical validation does not establish protocol compliance.

Independent validation is pending. Review the saved outputs and hashes without
rerunning model selection or overwriting the original scoring receipt.
