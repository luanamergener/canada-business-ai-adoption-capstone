# W1-02: Reproduce Core transitions and temporal split

Taiga: **W1-02 — Reproduce Core transitions and temporal split**. Assigned to Fernando Vera; reviewer Carlos Villarreal. No verified Taiga URL is available locally.

## W1-01 dependency and pending review

This work starts at W1-01 commit `ec9965da1a4e4f9e3093fc09363beaf31c78915f` on `feature/W1-02-core-transitions`. W1-01 approval is assumed pending review, not certified. `config/W1-02_dependency.json` pins the dependency commit, approved-input manifest digest and reused implementation digest. The builder refuses drift in either digest. Incorporate subsequent reviewed W1-01 changes explicitly, update this record with evidence, and rerun both suites. Reconcile the dependent branch with the accepted main history after W1-01 merges, including squash-merge differences. No main change, commit, push or PR is part of this implementation phase.

## Source snapshot and interpretation

Reuse the original Q2 actual-use tables and metadata already pinned in `config/W1-01_approved_inputs.json`:

| Survey year | Statistics Canada table | Role |
| --- | --- | --- |
| 2024 | [33-10-0825-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501) | Development predictor |
| 2025 | [33-10-1004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401) | Development outcome and later test predictor |
| 2026 | [33-10-1167-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310116701) | Unscored temporal-test outcome, trusted preparation only |

The trusted builder reuses W1-01's independent approved-file checks, metadata membership validation, exact overall Yes-response selection, numeric validation, quality classification and source duplicate detection. Raw files are read only. Hash approval establishes equality with the reviewed local snapshot, not official authenticity, retrieval date, or historical release-vintage eligibility. No new sources or predictors are added.

Q2 survey years describe reported use during the preceding 12 months, not calendar-year adoption or a clean twelve-month forward forecast interval. These are repeated aggregate region-industry estimates, not longitudinal records of individual firms.

## Same-key joins and eligibility

Annual key: `(geography_code, industry_code, survey_year)` for 13 provinces/territories and the 16 CSBC industries approved in W1-01. Select only the overall affirmative actual-use response, not specific AI applications, Canada totals or marginal business characteristics. Match endpoints on geography and industry. The only allowed ordered transitions are 2024->2025 and 2025->2026. Each has 208 candidates, so 416 candidate transitions overall; 624 is the distinct annual observation universe, not the transition denominator.

Deterministic ID: `core:<geography_code>:<industry_code>:<predictor_year>:<target_year>`. Source table, coordinate and DGUID for both endpoints are preserved in the public eligibility audit; they are provenance, not join keys or permitted model features.

- **Primary:** both source rows present, both numeric percentages in [0,100], and both flags A, B, C or D.
- **Sensitivity:** both endpoints numeric and A-E. E never enters the primary datasets. Only eligibility/coverage is produced for sensitivity here; no sensitivity modeling or sensitivity-target release is performed.
- **F:** too unreliable to publish; blank estimate and excluded, not confidentiality suppression.
- **`..`:** unavailable, blank estimate and excluded.
- **Structurally absent:** separate row-presence indicators and blank original flags; never invented as a published flag or numeric zero.
- Unexpected flags, missing fields, duplicate keys, invalid years or numeric/flag contradictions fail before export. Current snapshot counts are assertions after construction, never filters used to manufacture a desired sample.

Zeros are valid numeric values. A zero-valued endpoint remains included whenever both endpoints meet the primary rules. The original source universe has 113 numeric zeros (verified by W1-01); it is not expected that all 113 appear in each transition dataset. Every exported eligible predictor/outcome is compared exactly with its source text, including numeric zeros. Missing values are never imputed as zero.

## Reconciliation

| Transition | Candidates | Primary retained | Primary excluded | Numeric A-E sensitivity pairs |
| --- | --- | --- | --- | --- |
| 2024->2025 | 208 | 156 | 52 | 193 |
| 2025->2026 | 208 | 146 | 62 | 188 |

| Mutually exclusive primary exclusion | 2024->2025 | 2025->2026 |
| --- | --- | --- |
| Predictor endpoint only ineligible | 11 | 20 |
| Target endpoint only ineligible | 38 | 21 |
| Both endpoints ineligible | 3 | 21 |

Candidate target estimates unavailable/unpublished: nine in 2025 and sixteen in 2026; zero missing outcomes remain in either primary sample. Target-quality/availability selection can introduce sample-selection bias. Counts and eligibility identities must be reported; they must not be tuned using target magnitudes. Shared segments across the two transitions are expected, not duplicate transition IDs. Using 2025 as both development outcome and later predictor is intentional temporal ordering, not permission to use 2026 values during selection.

The independent reconciliation oracle uses explicit endpoint joins and status membership separately from the construction classifier. It validates primary and sensitivity identities, reason totals, original flags, source locators, numeric availability and exact exported endpoint values. It never prints individual restricted rates.

After technical review, the audit validator also reconstructs IDs from geography/industry/year fields, enforces composite-key uniqueness independently of IDs, requires the exact candidate-key universe, and compares endpoint metadata with the source-key oracle. Mutated metadata and duplicate/permuted composite keys fail. The delivered eligibility CSV is unchanged by this validation correction.

## Three separate roles and artifacts

### A. Trusted preparation

`src/core_transitions.py` reads all original sources, including 2026, and constructs restricted labels in memory. Only a trusted preparer/reviewer should run it. This is not model selection and does not compute target relationships, prediction errors or performance. `notebooks/core_build.ipynb` calls that same implementation and displays only reconciliation and access-status summaries. Do not add label previews, data-frame displays, target distributions, changes or residuals to its outputs.

Public outputs under `outputs/model_results/core_handoff/`:

- `transition_eligibility.csv`: 416 candidate transitions, original quality flags, presence/availability, primary/sensitivity decisions, reasons and source locators; **no adoption values**.
- `core_reconciliation.json`: counts, validation results and explicit unverified-isolation status.
- `core_manifest.json`: dependency, approved-source provenance, script/loader/config digests and public output digests. No restricted label values, absolute restricted paths or restricted package contents are included.

### B. Model-facing audit package

`outputs/model_results/core_handoff/model_package/` contains exactly:

- `development.csv`: 156 rows, with `transition_id`, `geography_code`, `industry_code`, `predictor_year`, `target_year`, `prior_q2_adoption_percent` (2024), and `next_q2_adoption_percent` (2025).
- `temporal_test_features.csv`: 146 rows, same fields **without** `next_q2_adoption_percent`; its prior rate is from 2025. There is no 2026 outcome, target-derived change, target-quality predictor or future-source feature.
- `package_manifest.json`: fixed schema, file digests, feature allowlist and `isolation_verified: false`.

The standalone `src/core_model_data.py` imports only the standard library. Its audit loader accepts only the dedicated three-file package, fixed filenames, exact column schemas, approved years, unique IDs, expected counts and matching digests. It rejects extra files/directories, symlink package roots/files, label paths and full-year coverage directories. It never opens a raw source, a parent-directory artifact or a restricted label file. Feature extraction returns only `geography_code`, `industry_code`, and `prior_q2_adoption_percent`; IDs, years and outcomes are not features.

`load_model_package(package_root)` is an **audit read**, not authorization to fit models. `load_model_package(package_root, for_model_selection=True)` raises `PermissionError` before opening any file. There is no ready/override flag to bypass that gate in this implementation. Provision and review an isolated runtime in a later authorized task before changing the gate.

### C. External restricted package

The caller must supply `--restricted-dir` **outside every Git working tree**, outside the original sources and disjoint from public outputs. There is deliberately no default repository label path. The builder creates `core_test_labels.csv` (146 primary targets, keyed and source-traceable) and `core_restricted_manifest.json` (private label digest and matching feature digest). Their contents are never printed or copied into public manifests/notebook outputs. The future evaluator must validate these digests and exact ID alignment before combining frozen predictions and labels.

The package is plaintext, external to Git, **not encrypted and not OS access-isolated**. Existing same-user filesystem privileges are not changed. `.gitignore` rules reject conventional restricted filenames as additional publication protection; ignore rules do not prevent reads and cannot prevent someone force-adding or renaming files. The trusted builder refuses restricted destinations anywhere beneath a Git working tree.

## Implemented safeguards versus acceptance blocker

Implemented and tested: separate outputs; target-free test-feature schema; explicit predictor allowlist; no raw/label access in the model-facing loader; dependency/input hashes; model-selection gate; held-out-magnitude invariance; deterministic exports; label/feature ID alignment; output round trips; no fitting/tuning/scoring.

**Full target inaccessibility is NOT established.** W1-01 already committed published 2026 rates in its all-year coverage CSV, and the raw sources and Git history remain accessible in this workspace. These outcomes are unscored, not historically unseen. A same-user Python process can bypass a library gate by reading files directly. A subprocess using isolated Python imports is only an import/dependency smoke test, not filesystem or network isolation.

Before actual model selection, the team must:

1. Provision an isolated account/container/runtime with only the standalone model loader and approved development package. Do not mount the full repository, its `.git` history, W1-01 coverage exports, trusted-preparation module, raw source root or external label directory. Release test features only under the approved workflow; never fit preprocessing on their distribution.
2. Restrict filesystem mounts/ACLs under a different principal and deny network access that could retrieve the public 2026 table or repository history. Verify denied reads using the actual model-running identity. No such environment is provisioned or verified here.
3. Assign label custody to a reviewer/evaluator with separate permissions; record access, source/feature/label hashes and a release procedure. Encryption is an option only if its key is absent from the model-selection runtime; no key management is implemented here.
4. Freeze features, preprocessing, model settings, selection criteria and prediction artifacts before later authorized temporal evaluation. Any fitting/tuning must use development training folds only. W1-02 does not implement those future modeling procedures or score 2026.

Acceptance status: unique joins and code-level leakage checks are verified by tests; the criterion that 2026 targets remain technically inaccessible to actual model selection remains **blocked pending verified isolation and custody**.

For the practical implementation and exact checks, see [reviewer-controlled isolation and evaluation protocol](W1-02_reviewer_evaluation_protocol.md). `src/core_runtime.py` exports a seven-file transfer bundle under `outputs/model_results/core_handoff/runtime_bundle/`; `src/core_isolation_check.py` is the standalone actual-identity/hash/file/network evidence probe. The template requires Carlos's independent approval, a pinned runtime manifest, confirmed forbidden locations and positive network baselines. The exporter and probe do not provision isolation or authorize model selection. No live deployment denial/network probe has been established by synthetic tests.

## Reproduction

Python 3.11+ and the standard library suffice for construction, audit loading and tests. No dependencies are installed. Use the same original approved snapshot. From the repository root:

```powershell
$env:CAPSTONE_SOURCE_ROOT = '<original-source-root>'
$env:CAPSTONE_RESTRICTED_ROOT = '<external-non-Git-restricted-directory>'
python -B -m src.core_transitions --source-root "$env:CAPSTONE_SOURCE_ROOT" --output-dir outputs/model_results/core_handoff --restricted-dir "$env:CAPSTONE_RESTRICTED_ROOT"
python -B -m unittest discover -s tests -v
```

The notebook requires nbformat/nbclient/ipykernel, already available in the existing Anaconda environment. Set both environment variables before starting its kernel. Run the notebook from the repository root or `notebooks/`. It does not embed personal paths, label values or restricted package contents.

Source integration tests require `CAPSTONE_SOURCE_ROOT`; without it their explicit skips do not constitute acceptance. Tests export to disposable external temporary directories and never alter original sources. Their diagnostics use counts, IDs or hashes rather than actual restricted target magnitudes.

## Required future PR description

When publication is authorized, populate the PR body directly through an authorized workflow. Include W1-02 objective and Taiga reference, W1-01 dependency/pending-review status, sources, methodology, deliverables, quantitative reconciliation, test evidence, reproducibility commands, limitations and isolation blocker, acceptance criteria and Carlos's reviewer checklist. Never publish restricted labels or values and never create a placeholder/empty body. No PR is created in this phase.
