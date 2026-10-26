# W1-02 validation evidence and acceptance boundary

Validated October 25, 2026 (America/New_York). Task owner Fernando Vera; reviewer Carlos Villarreal.

## Git and dependencies

- Created `feature/W1-02-core-transitions` from the exact W1-01 commit `ec9965da1a4e4f9e3093fc09363beaf31c78915f`.
- `config/W1-02_dependency.json` records the pending-review dependency, approved-input manifest hash, reused implementation hash and change policy. A regression rejects dependency drift.
- W1-01 source code, approved manifest, coverage CSV/figure and tests were reused unchanged. W1-02 adds its own trusted builder and standalone audit loader rather than copying W1-01 source classification.
- No main modification, merge, commit, push or PR is part of this delivery. Pending W1-01 review changes still require explicit incorporation and rerunning both suites.

## Executed checks

After independent-review remediation, **51 tests passed, zero failures/errors/skips**, in both bundled CPython 3.12.14 and existing Anaconda Python 3.13.5: 24 unchanged W1-01 tests plus 27 W1-02 tests. No dependency installation was performed.

With `CAPSTONE_SOURCE_ROOT` configured:

```text
python -B -m unittest discover -s tests -v
```

W1-02 checks cover duplicate source keys; exact record fields; unexpected flags; numeric bounds and missingness; source identifiers; year order/direction/lag; zero preservation; E-only sensitivity; F and unavailable exclusions; altered eligibility/value detection; duplicate transition IDs; deterministic row order; feature schemas/allowlist; synthetic held-out-magnitude invariance; dependency drift; restricted destination rejection; loader extra-file/symlink rejection; and the pre-read model-selection gate.

Review corrections add independently reconstructed audit IDs, separate composite-key uniqueness and source-oracle identity checks. Regression mutations of geography, industry, predictor year and target year, duplicate composite keys, and swapped metadata with a unique key set now fail. These checks do not alter the delivered audit rows or sample eligibility.

Original-source integration checks validate independent joins, exclusion identities/counts, delivered model rows/audit/provenance, deterministic repeated public/private exports, private feature/label alignment, and model-facing read boundaries. A modified package with a forbidden target column is rejected even after its own file hash is updated to match. Standalone-loader execution with isolated Python imports succeeds without importing trusted preparation; this is **not** an OS security test.

`notebooks/core_build.ipynb` executed all three code cells in the existing Anaconda notebook environment (nbformat 5.10.4, nbclient 0.10.2, ipykernel 6.30.0). Notebook schema validation passed; no error outputs. Saved outputs contain only reconciliation dictionaries, counts and gate-status messages, never actual target rows, values, distributions or private package contents.

## Quantitative reconciliation

| Transition | Candidate keys | Retained A-D | Excluded | Sensitivity A-E pairs | Retained missing outcomes |
| --- | --- | --- | --- | --- | --- |
| 2024->2025 development | 208 | 156 | 52 | 193 | 0 |
| 2025->2026 unscored test | 208 | 146 | 62 | 188 | 0 |

| Primary exclusion | Development | Test |
| --- | --- | --- |
| Predictor only ineligible | 11 | 20 |
| Target only ineligible | 38 | 21 |
| Both ineligible | 3 | 21 |

All annual source keys and all 416 candidate transition IDs are unique. Every retained prior value, development outcome and restricted outcome matches its original source value exactly. The original 624 annual observations and all 113 published numeric zeros are unchanged; zeros are not positive-value-filtered, while legitimate quality/missingness exclusions still apply at both endpoints.

After notebook execution and the full suites, all **51 original source-folder files** still matched `Inventario.csv`. The seven approved W1-01 inputs match the independent approval manifest. Public manifests' output/script/dependency hashes match the delivered files. The external private label digest, primary feature digest and all 146 label IDs/values were verified in trusted memory without printing any rates.

## Publication and access audit

- Public artifacts: 156 development rows with 2025 outcomes; 146 temporal-test feature rows with 2025 predictors only; 416 value-free eligibility records; fixed-schema package manifest; public reconciliation/provenance; source, tests, dependency record and documentation.
- Restricted outputs: `core_test_labels.csv` and `core_restricted_manifest.json` were created under the workspace-level external `restricted/W1-02` directory, outside the repository and every Git working tree. Their contents are not in the repository, saved notebook outputs or test logs. No restricted package files exist under the repository tree. Ignore patterns cover their conventional filenames as defense in depth.
- The audit loader opened exactly its three allowlisted model-package files in the monitored integration test. It did not open original sources, W1-01 coverage exports, parent artifacts or restricted labels. The test-feature schema has no target outcome/change column. Feature extraction is restricted to geography, industry and prior Q2 adoption.
- Changing synthetic 2026 magnitudes within valid published quality/availability classes changes only restricted labels; development, test features and the value-free eligibility audit remain identical. Changing availability or quality legitimately changes sample eligibility and is not a magnitude-invariance claim.
- Actual model-selection requests raise `PermissionError` before any package file read. No model was fitted/tuned/selected and no 2026 predictive score was calculated.

## Implemented versus unverified safeguards

**Implemented:** dependency/source hashes; trusted/model/private separation; fixed schemas and filenames; explicit feature allowlist; duplicate/missing/zero checks; independent endpoint reconciliation; external-only private output paths; publication ignore patterns; label-feature alignment/digests; magnitude-invariance tests; deterministic exports; blocked model-selection API.

**Unverified/not provisioned:** separate OS identity/container, deny-read mounts/ACLs, restricted networking, encryption/key custody, independent reviewer custody, access logging and controlled final-evaluation release. The private package is plaintext and accessible to the current user. A Python gate and `.gitignore` do not establish filesystem isolation. The current repository, W1-01 outputs, raw sources and history already expose published 2026 rates. This is an unscored test, not an unseen-data claim.

## Practical isolation remediation evidence

The implementation now includes `src/core_runtime.py`, `src/core_isolation_check.py`, `tests/test_core_isolation.py`, the seven-file `outputs/core/runtime_bundle/`, and [Carlos's reviewer-controlled evaluation protocol](W1-02_reviewer_evaluation_protocol.md).

Implemented and locally verified:

- The exporter copies only the two model-facing CSVs, package manifest, standalone loader, standalone check script, unapproved policy template and runtime manifest. No raw 2026 source, private label, W1-01 coverage output, Git history or trusted construction code is in the bundle. Runtime inventory/hashes pass local verification; unexpected files/directories or changed code are rejected.
- The probe requires Carlos's external approval record, independently pinned runtime-manifest digest and exact OS principal. Four confirmed forbidden-file roles and three confirmed network-control roles are required. Unapproved/mismatched policies fail closed before probes.
- File probes never read contents. Permission denial is distinct from a missing file; `not_mounted` requires separate host-existence/no-mount confirmation. A successful open fails. Tests mock file opens, prove no content read, and cover both denial and false-positive missing paths.
- Network tests mock sockets only: connections fail offline readiness, unknown positive baselines cannot pass, and malformed direct-IP controls are rejected. Scoped success still returns pending Carlos signoff, never automatic modeling authorization or a full-isolation claim.
- The local real bundle with its unapproved template returned `NOT_VERIFIED`, with **zero file-denial probes and zero network probes attempted**. OS identity was obtained only to evaluate prerequisites; it is not published in the repository. No actual isolated model-running environment was tested. Mocked socket/permission outcomes are not live security evidence.
- All five pre-remediation data/package hashes were recorded before edits and compared after notebook/provenance regeneration: `transition_eligibility.csv`, `development.csv`, `temporal_test_features.csv`, external `core_test_labels.csv` and external `core_restricted_manifest.json` are **byte-identical**. Development remains 156, temporal test 146, exclusions 52/62 with the same breakdowns, and W1-01's original 113 numeric zeros remain preserved. No 2026 outcomes were introduced into model-facing schemas.
- Public output, implementation, dependency and runtime-file hashes reconcile. The trusted notebook re-executed three code cells with no errors and no label output. W1-01's source implementation, approved manifest, tests, methodology, validation record, notebook and coverage outputs have no diff against `ec9965da1a4e4f9e3093fc09363beaf31c78915f`.

Specified but awaiting participation: Carlos's custody acceptance, independent bundle approval, a clean offline VM or restricted separate computer, actual file-denial and network behavior under the model-running identity, reviewed OS topology and signed evidence, plus the later one-time evaluation procedure. No labels were transferred into Carlos's custody or new runtime in this task; custody remains pending. No actual fitting, selection or scoring was performed.

The separate 17-dataset lineage audit was **not** performed or claimed by this remediation. The work uses the already approved Q2 inputs and W1-01 regression checks only.

| W1-02 acceptance criterion | Status after remediation |
| --- | --- |
| Join keys are unique | Passed: both IDs and composite keys are checked independently against source keys |
| Leakage audit passes | Partially passed: schemas, export allowlist, negative probes and fail-closed tooling pass; deployed OS/network evidence is pending |
| 2026 target inaccessible to model selection | Not passed/Not established: Carlos's custody and actual isolated-runtime verification are required |

## Remaining actions before acceptance

1. Carlos reviews construction, exclusions, source/manifest evidence and the audit-only package boundary.
2. Incorporate any W1-01 review changes with updated explicit dependency evidence and rerun all tests.
3. Provision and verify an isolated model-running environment with no access to the raw/all-year data, full repository/history or private package, and no network route to retrieve those sources. Establish independent label custody and a later release protocol. Only then consider a separately reviewed change to the model-selection gate.
4. Review the implementation before authorizing any commit, push or PR. A later PR must include the complete evidence-based description specified in the task, with the unverified access boundary stated explicitly and no restricted values.

Unique joins and the **code/schema leakage audit pass**. The broader acceptance criterion of technical target inaccessibility remains **unverified and blocked pending isolation**. No execution test failed; no full security-isolation claim is made. Q2 rolling-reference periods, aggregate dependence, target-quality selection, only two annual transitions, and unverified historical vintages limit downstream interpretation.
