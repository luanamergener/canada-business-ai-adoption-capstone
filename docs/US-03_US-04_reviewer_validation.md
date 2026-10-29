# W1 scoped reviewer validation — provisional

Responds to Angelyza’s PR #1 review at commit 00d33243084edf01fd1fd41cb48b34aa76120813. This update modifies the owned validator and adds focused tests/documentation/evidence; analytical tables and figures are unchanged. It is not a new full-reproduction claim.

## Safe review entry points

```bash
python src/test_reviewer_validation.py
python src/validate_deliverables.py
```

The focused suite passes 9 tests. The validator returns exit 2 with status INCOMPLETE after successful synthetic, aggregate-table, dictionary and static checks. Exit 1 means a failed check; exit 0 is reserved for a complete passing run. Absent archive checks are BLOCKED, never PASSED. The fingerprint primitive still fails on a present file with changed bytes, as tested with an artificial fixture. Default review mode does not call it on original archive members: all 145 source fingerprints remain unverified. A source directory alone does not establish integrity.

The original archive is external and intentionally excluded from Git. Availability depends on the reviewer’s environment; no original archive member was opened or transferred for this update. The legacy full-manifest hash loop would read every file, including protected or mixed-year files, and the old metadata-join loader parses outcome-bearing files. Neither is executed. A later full-source audit requires an explicitly authorized safe execution arrangement; this patch provides no blanket source-access override.

Existing final_checks.json, notebook_execution.json and output_inventory.csv are preserved historical records, not fresh evidence for the modified validator. The notebook bound the original validator hash and is correctly BLOCKED for the changed script. No notebook/source rebuild was run to conceal that mismatch. Current evidence is reviewer_scoped_checks.json and outputs/validation/us03_us04/reviewer_candidate_inventory.csv. The candidate inventory excludes itself and Python caches.

## Reconciliation and acceptance boundaries

The historical W1 record predates the completed W2 reconciliation against Fernando’s PR #6 commit 8d6ca252799ccb57125ce8924ecc12a1538bec8c. See the separately published W2_input_reconciliation.md and team_input_reconciliation.json in PR #9 for that scoped development/metadata result. The current PR #6 head 124167708cd499bd8aacb18f2a722863c0c4cbd6 changes only documentation. This does not establish full raw-source reproduction, operational isolation or independent acceptance of W1.

No project models, original archive bytes or sealed numerical 2026 outcomes were accessed. Aggregate 2026 eligibility/quality counts are already-published metadata, not held-out adoption values. The Python workflow controls are not an operating-system boundary.
