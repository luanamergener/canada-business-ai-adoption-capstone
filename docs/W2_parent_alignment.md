# W2 alignment with the accepted W1 parent

Accepted W1 merge: a45184d2b4489f8ab8098167f9163a274a81cd9b. Approved W1 head: 124477407985f0c9b325607dea05f17e97ddb76c. Main is incorporated through an ordinary merge; the W2 contribution targets main without rewriting shared history.

## Integrity and evidence

The original 40-file week1_base_manifest.csv remains byte-identical historical evidence. accepted_week1_manifest.csv identifies the 44 owned W1 files of the accepted parent; accepted_week1_version.json pins that manifest and the historical manifest. These cover the W1 contribution, not every file on main. The validator rejects mismatched content, incomplete version records, duplicate paths, traversal and symlink escapes. Digests establish traceability, not authentication or operational isolation.

Ten focused synthetic tests pass. All 44 accepted parent files match and all 25 published W2 tables/figures remain unchanged. Current verification is outputs/validation/week2/parent_alignment_checks.json. The six-member parent_alignment_inventory.csv records this integration patch and excludes itself.

Historical release_checks.json and new_file_inventory.csv describe the original 52-file publication, not a fresh validation of the updated branch. Historical source/notebook evidence remains at its recorded scope. W1 source integrity, metadata joins and the changed historical notebook binding remain explicitly incomplete. No independent team acceptance is implied.

## Safe checks

From the repository root with the W2 dependencies installed:

```bash
python src/test_parent_alignment.py
python -c "import sys; sys.path.insert(0, 'src'); from pathlib import Path; from validate_week2_release import verify_inherited_parent; print(len(verify_inherited_parent(Path('.'), Path('outputs/validation/week2'))))"
```

The second command checks only explicit parent fingerprints. Do not run the full release validator merely to verify parent incorporation: its existing downstream path reruns analytical workflows and source-dependent loaders. A full W2 release rerun, fresh installation and notebook execution were not performed for this integration-only correction.

## Scope and limitations

The existing W2 scientific methods, data, figures and interpretations are preserved. Raw sources, numerical 2026 outcomes, model training and teammates' file modifications are outside this patch. Incorporating main brings its existing coverage artifacts into branch history; they must remain outside any modeling runtime and must not be interpreted or loaded by these checks. No new raw or protected dataset is added by the W2 diff against main.

The revised Python plan still requires confirmed dates, role/interface agreement and final evaluation/Tableau placement. Existing local W3 code is preparation/handoff material. This PR remains provisional and pending independent review. PR #10 private-input verification remains separately blocked; this integration does not certify it.
