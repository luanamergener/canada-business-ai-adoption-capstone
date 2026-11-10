# PR #28 adapter update

Apply this four-file ZIP inside the existing `capstone-temporal-preparation`
worktree, on `feature/temporal-evaluation-preparation`. It adds new files only;
it does not replace the original temporal_evaluation.py or its tests.

1. Download Temporal_Feature_Handoff_Update.zip to Downloads.
2. In PowerShell, inside capstone-temporal-preparation:

```powershell
git status --short
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\Temporal_Feature_Handoff_Update.zip" -DestinationPath .
python -B -m unittest discover -s tests -p "test_temporal*.py" -v
python -B -m src.temporal_handoff prepare-features --result-dir outputs/model_results/development --feature-path outputs/core/model_package/temporal_test_features.csv --package-manifest outputs/core/model_package/package_manifest.json --panel-path data/processed/cleaned_analytical_dataset.csv --output-dir outputs/validation/temporal_bound_freeze_draft
git status --short
```

Expected: 28 passing temporal tests and a bound DRAFT packet. If the ZIP paths or
output directory already exist, stop and inspect; do not use `-Force` or delete
files automatically. Do not run real predict/score commands yet. Do not commit
the generated draft as an approval record. Read docs/temporal_file_handoff.md
for the remaining reviewer adoption, freeze and custodian requirements.

After reviewing, stage only these four new files:

```powershell
git add -- src/temporal_handoff.py tests/test_temporal_handoff.py docs/temporal_file_handoff.md INSTALL_TEMPORAL_ADAPTER.md
git diff --cached --check
git diff --cached --stat
```

A later commit/push to this same branch updates PR #28 automatically. Keep the
PR in Draft until code review and the applicable execution arrangements are
complete. Update the PR description: file adapters are implemented and tested;
real label mapping, custodian eligibility confirmation, freeze approvals and
actual prediction/scoring execution remain pending.
