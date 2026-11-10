# Add the completed metadata review to PR #28

This ZIP contains an audit script, metadata-only evidence and assigned-role
record. No numeric 2026 outcomes or private labels are included.

1. Save PR28_Metadata_Review.zip to Downloads.
2. From capstone-temporal-preparation on feature/temporal-evaluation-preparation:

```powershell
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\PR28_Metadata_Review.zip" -DestinationPath .
python scripts/reconcile_temporal_metadata.py --root . --output outputs/validation/temporal_metadata_review
git status --short
```

Do not force overwrite existing paths. The expected reconciliation is 167 = 146
retained + 21 excluded (11 E, 10 F). If a hash or mapping differs, stop and inspect;
never overwrite the source or force counts to match.

Review the new docs/temporal_review files. The packaged evidence was produced
from the supplied historical archive; the local run verifies your checkout.
The source manifests are co-located historical checks, not independent approval.

Stage only these intended additions after successful local verification:

```powershell
git add -- scripts/reconcile_temporal_metadata.py docs/temporal_review INSTALL_METADATA_REVIEW.md
git diff --cached --check
git diff --cached --stat
```

No generated execution records or labels should be staged. Do not change the
existing freeze packet or its recorded approval/status fields. These additions
are review evidence; private label confirmation and readiness still require
actual verification by the assigned people.
