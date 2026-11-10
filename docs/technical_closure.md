# Technical closure and reproducibility handoff

Status: integration candidate on `codex/technical-closure`; independent review
and merge decisions remain open. No PR has been merged by this work.

## Fixed integration inputs

| Contribution | Exact reviewed source |
| --- | --- |
| Remote main | `9efcff3374b11d88f21929f44495488a99d7c4ca` |
| PR25 development comparison | `d9ea55c0994234b9397c82545ed38ec0260937e8` |
| PR27 O1.4 evidence | `5bc89225dee82686b2623a54bd22cf4e77823423` |
| PR28 preparation | `885221c66fa4d512af0228f54914f53f696ad0fd` |
| Dedicated Task 1A CI | `bc0dbc5cd550fbec6657a932c207dfccbebe3bb0` |

The isolated candidate retains these histories. The `.gitattributes` conflict
was resolved by retaining both additions. Accepted data, nine O1.4 snapshots,
historical statistical snapshots, model specifications and analytical outputs
remain unchanged. `config/technical_closure_sources.json` pins 93 saved files
to the initial local integration commit. Updating that inventory requires
review; matching hashes establish identity, not scientific or execution approval.

## Reproduce the safe verification

Use a new Python 3.13 virtual environment. Install
`requirements_closure.lock.txt`; `requirements_closure.txt` documents its direct
dependencies. The modeling versions retain the PR25 requirements. pandas 2.2.3
and Pillow 11.0.0 provide Python 3.13 verification dependencies; their use does
not refit models or update published estimates. Original module environments
remain historical records. The lock includes transitive versions.

From the repository root, with fresh destinations **outside the checkout**:

```text
python -m pip install -r requirements_closure.lock.txt
python -B scripts/run_closure_tests.py --output-dir ../closure-test-evidence
python -B -m src.main verify-closure --output-dir ../closure-artifact-evidence
```

On restricted Windows hosts, set `TEMP` and `TMP` to a writable directory
outside the checkout before running tests. The test runner creates its fixture
directories under its evidence destination, clears inherited source-archive
variables, and supplies only seven explicit accepted 2024-2025 input files.
It refuses missing suites and zero-test passes. Tests that fit or score models
use invented observations. Actual source archives and temporal outcomes are
not inputs. Existing actual-data integration checks that require unavailable
external references remain explicit skips, never counted as passes.

`verify-closure` performs the following without project-data fitting:

1. Check all 93 preservation hashes.
2. Validate accepted panel/lineage and exact seven-input binding to saved
   development predictions, folds, metrics, contrasts and diagnostics.
3. Reproduce the existing statistical-findings and O1.4 evidence bytes in memory.
4. Recompute annual descriptive summaries and matched-change summaries from
   the accepted 2024-2025 panel using existing producer rules.
5. Reconcile historical v3/v4 summaries and CRLF/LF provenance; preserve their
   historical provisional statuses and source pins.
6. Check nested-model arithmetic/output hashes and the visualization loader's
   accepted-release contract.
7. Recheck preservation hashes and publish a new verification directory.

The report is saved-artifact integration evidence. It does not claim a new
raw-source rebuild, historical retrieval-vintage authentication, independent
human review, OS isolation or temporal authorization. The current coverage is
the development panel, transitions, descriptive findings, predictive handoff,
O1.4 and the visualization consumer. Legacy archive-driven W1/W2 notebooks and
Q3 raw-source reproduction are outside this executed verification.

## CI coverage

`.github/workflows/temporal-synthetic-tests.yml` checks out only six source/test
files and runs the two temporal suites with `-S` and standard-library fixtures.
Task 1A's [GitHub job passed](https://github.com/luanamergener/canada-business-ai-adoption-capstone/actions/runs/42828760928/job/129872910661).

`.github/workflows/closure-verification.yml` adds focused O1.4,
statistical-findings, panel/transition, modeling and visualization coverage,
plus no-refit shared verification. Its sparse checkout excludes raw archives,
outcome-bearing coverage files, `outputs/core`, private labels and actual
temporal prediction/scoring outputs. The temporal synthetic job and saved-data
verification job have different scopes. Existing audit CI remains unchanged.

## Historical evidence disposition

The accepted release is `development-panel-v1`, 416 segment-year records.
Matched development samples are 156 A-D and 193 A-E of 208 candidates. Annual
eligibility differs: A-D is 194/167 and A-E is 201/199 for 2024/2025.
Those populations and their denominators must remain distinct.

PR21's nine source files retain their historical pins and provisional labels;
the current verification reconciles their numerical evidence to the accepted
panel without rewriting them. PR27 retains its original `c31b5be` modeling pin.
Reporting acceptance of existing #25/#27 results retains their documented
W1-02 execution departures and authorizes no additional model runs.

`outputs/validation/us03_us04/fernando_reconciliation.json` remains
`pending_real_handoff`. Its legacy contract requires full three-cycle
actual/planned quality metadata and all-candidate transitions. The accepted
Q2 development panel cannot supply the missing planned-quality/all-year
handoff. The current development reconciliation does not close that distinct
record. The group must provide a reviewed metadata-only handoff, or explicitly
decide that this legacy acceptance item is outside the final deliverable.
No outcome-bearing source is opened to manufacture that completion.

## Temporal hardening and freeze boundary

The hardened implementation pins `temporal_handoff.py`,
`temporal_evaluation.py`, `core_model_data.py` and `__init__.py`. It checks the
exact four-file development inventory, parses the same coefficient/residual
bytes whose hashes were verified, validates prediction records before label
access, and refuses private labels inside the checkout. Regression tests use
invented data and test-only records. Metric formulas, models, populations,
range tolerance and unclipped predictions are unchanged.

The original `outputs/validation/temporal_bound_freeze_draft/temporal_bound_freeze.json`
is preserved. Its two-module implementation map does not authorize this changed
code. A new feature-only candidate is in
`outputs/validation/technical_closure/temporal_candidate/temporal_bound_freeze.json`,
SHA-256 `12d13c1789c5c04f2bb81892d0c05d19610b0537820c31a74a673f0b11a5c040`.
It binds the unchanged target-free feature hash and 146 IDs to the four
stabilized runtime-module hashes. Preparation read saved development evidence
and target-free 2025 predictors only; it generated no temporal predictions or
scores. All member decisions/readiness fields remain unapproved. The candidate
requires independent review and all four members' approval for its exact digest
and execution arrangement. No old approval or readiness evidence carries
forward automatically. JSON strings/digests do not authenticate approval.

Keep prediction and custodian scoring separate. OS principal/mount/ACL,
network-control evidence, accepted custody, exact private-label mapping,
independent readiness and phase-specific execution records remain human gates
under W1-02. Host/user strings and synthetic tests do not establish those facts.
No approved execution record is created or modified here.

## Technical output contracts for report and Tableau

| Evidence | Paths | Grain and interpretation |
| --- | --- | --- |
| Accepted panel | `data/processed/cleaned_analytical_dataset.csv`, keyed lineage and manifest | GEO × NAICS × year; 416 rows; retain zeros, quality and unavailable states |
| Development evaluation | `outputs/model_results/development/model_comparison.csv`, `oof_predictions.csv`, `group_metrics.csv`, `fold_metrics.csv` | Sample/model and matched segment/fold grains; prediction errors in adoption percentage points |
| O1.4 associations | `outputs/analysis/o1_4_adjusted_associations.csv`, `o1_4_sensitivity.csv`, `o1_4_diagnostic_summary.csv` | Aggregate adjusted associations; separate reference identities, contrasts and populations |
| Nested explanatory comparison | `outputs/analysis/o1_4_nested_model_metrics.csv`, `o1_4_incremental_r2.csv` | Same-sample M0-M3 in-sample R²; explained-variance percentage points differ from adoption percentage points |
| Descriptive evidence | `outputs/analysis/statistical_findings.csv`, `reports/statistical_findings.md`, pinned source summaries | Claim/provenance table; avoid one-to-many duplication into segment facts |
| Existing visualization export | `outputs/tables/tableau_actual_use_provisional.csv` | Historical export; use canonical release-aware loader for current handoff metadata |

Final Tableau implementation and academic prose remain group deliverables.
The handoff does not introduce causal, weighted-national, survey-design
significance, business-level or protected temporal-performance claims.

## Closure checklist and decisions

The executed evidence and current completion states are recorded in
`outputs/validation/technical_closure/closure_checklist.json`. Passing software
checks completes only their stated technical scope. Final review/merge,
legacy-record disposition, custody/mapping attestation, readiness, four-member
temporal freeze and separate execution authorization remain open.
