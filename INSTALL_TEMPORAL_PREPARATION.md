# Temporal evaluation preparation changes

Contains three additive repository files: prediction/scoring primitives, invented-data tests and implementation handoff. No existing file is overwritten. No real temporal prediction or scoring command is exposed yet.

## Apply on Windows

Save this ZIP to Downloads. From the existing repository terminal:

```powershell
git fetch origin
git worktree add -b feature/temporal-evaluation-preparation "../capstone-temporal-preparation" origin/feature/predictive-modeling
Set-Location "../capstone-temporal-preparation"
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\Temporal_Evaluation_Preparation.zip" -DestinationPath .
python -B -m unittest discover -s tests -p "test_temporal_evaluation.py" -v
python -B -m src.temporal_evaluation prepare-freeze --result-dir outputs/model_results/development --output-dir outputs/validation/temporal_freeze_draft
git status --short
```

Do not use `-Force` or discard files if extraction reports an existing path. Choose a new branch/worktree name if already present. The current virtual environment must have the modeling project's dependencies. The draft output directory must be new.

Read docs/temporal_evaluation_implementation.md for the remaining custodian adapter, approved feature/label digests, freeze acceptance and one-time execution steps. Do not represent the draft JSON as approval. Do not commit private labels, predictions linked to labels or private readiness evidence. Stage only the three intended source/test/doc files after reviewing the diff; generated draft output is optional and still unapproved.

## Verification performed

14 new tests passed using invented temporal inputs. Existing modeling tests were run separately. Draft preparation succeeded on verified saved development artifacts. All original uploaded files were compared byte for byte and remain unchanged. No real 2026 features, labels, predictions or scores were used.
