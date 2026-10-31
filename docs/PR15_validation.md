# PR #15 validation review

## Reviewed revisions

- 0e4576b: Week 2 heading and consolidated table outputs.
- f437b0b: Windows symlink test setup handling.
- 5545a93: Linux audit test workflow.

## Test evidence

Command:
python -B -m unittest discover -s tests -p "test_*audit*.py" -v

| Environment | Discovered | Passed | Skipped | Errors/failures |
|---|---:|---:|---:|---:|
| Local Windows | 73 | 70 | 3 | 0 |
| GitHub Actions Linux, Python 3.12 | 73 | 72 | 1 | 0 |

Windows skipped three symlink tests because symlink creation privilege was unavailable. All three rejection assertions were preserved, and all three tests passed on Linux.

Linux skipped the optional real-metadata regression because its external source root was not supplied. That regression passed locally with the R2 handoff; all 19 diagnostic tests passed locally.

Evidence above records the terminal and CI results reviewed during this session. It does not claim one environment executed all 73 tests without skips.

## Source-based diagnostic reproduction

The R2 source handoff was used for a local diagnostic run:
python -B -m src.data_audit --source-root . --include-diagnostics --output-root outputs/tables/review_pr15

Reported diagnostic status: COMPLETED_PERMITTED_SCOPE.
- 17 metadata sources checked.
- 12 observation sources assessed.
- 0 protected observation sources assessed.
- No diagnostic errors reported.
- No source rows exported.

These four outputs matched the submitted versions after UTF-8 decoding and line-ending normalization:
- label_drift.csv
- header_drift.csv
- metadata_member_presence.csv
- analytical_scope_summary.csv

The comparison established text equality, not byte-for-byte hash equality. The files were subsequently moved unchanged into outputs/tables/.

## Limits and remaining work

The overall audit correctly remains INCOMPLETE. Protected observation sources, the optional development export and broader acceptance remain outstanding.

See docs/PR15_label_review.md for category-handling restrictions. Detailed category equivalence and any production crosswalk require further evidence before harmonization.

This record supplements the historical shared_base_validation.json; it does not replace or retroactively update that evidence.
