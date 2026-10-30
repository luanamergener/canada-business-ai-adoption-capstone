> **Scoped validation update, October 27:** the reproduction commands and full-source fingerprint claims below describe the historical package. They must not be executed under the current no-protected-outcome-access restriction. Use docs/US-03_US-04_reviewer_validation.md for the safe partial validator, explicit BLOCKED states and non-success exit codes. Full source integrity is not certified. The development handoff has since been reconciled in the separately published PR #9; earlier “pending handoff” wording is historical, not the current integration status.

# US-03 and US-04 reproducibility after local restructuring

W1-03 / W1-04 · October 22, 2026. Current analytical source remains the local proposal-stage archive. Fernando's final US-01/US-02 has not been processed. All team integration and independent acceptance remain pending. No GitHub or Taiga changes were made in this revision.

## Review

Start with `docs/US-03_US-04_acceptance_status.md` for the acceptance matrix and dependencies. Then inspect the executed `notebooks/selection_diagnostics.ipynb`, two PNG/SVG figures and eight CSVs under `outputs/`, `docs/US-03_selection_findings.md` (including the nontechnical report paragraph), `docs/US-04_measurement_note.md`, the 98-row dictionary and 17-source catalogue. `docs/US-04_official_source_verification.md` and `outputs/validation/us03_us04/official_definition_checks.json` record the six official AI-module checks.

The dictionary adds variable-level definitions, units, denominators, quality, transformations and source-item lineage to Angelyza's source inventory. It does not replace or rewrite `docs/source_register.csv` in the team repository. Table IDs/URLs provide source-level cross-references; final shared field-name reconciliation remains pending.

## Reproduce the local analysis

Use Python 3.12 with the versions recorded in `src/requirements_us03_us04.txt`. The tested interpreter was `python` (3.12.7). No dependencies were installed during this work. Keep `src/config/us03_us04.json` portable. Set `DAMO699_SOURCE_ARCHIVE` to the separately authorized original archive, not a newly downloaded vintage. Relative config paths resolve from the repository root. The 145-file fingerprint baseline must match. From this workspace root:

```bash
export DAMO699_SOURCE_ARCHIVE="/absolute/path/to/authorized/original/archive"
export MPLCONFIGDIR="${TMPDIR:-/tmp}/damo699-matplotlib"
python src/selection_workflow.py
python src/measurement_workflow.py
python src/execute_notebook_inprocess.py
python src/test_integration_contract.py
python src/reconcile_handoff.py --self-test
python src/reconcile_handoff.py
python src/validate_deliverables.py
```

These commands write only Carlos's mapped local deliverables. `build_notebook.py` can regenerate the notebook source before execution if needed; it clears saved cell outputs, so always follow it with the executor. Dependencies are scoped in `src/requirements_us03_us04.txt`; no global team requirements are imposed. The notebook ran nine cells sequentially in fresh IPython with zero errors; conventional socket-backed Jupyter startup remains unverified due the environment's port-binding restriction. The measurement builder verifies immutable archive hashes before replacing generated definitions. The validator checks output partitions, percentages, group denominators, key/quality joins, dictionary semantics and exact script hashes from the execution record. Source paths are machine-local pointers; the source archive is not part of these deliverables.

No training/tuning/scoring or original pipeline runs occur. The 2026 and mixed-year analytical files are projected to explicitly allowed keys, quality and eligibility metadata. Numeric availability for the temporal cohort remains inherited. Unknown outcomes stay unknown; zero remains numeric. The new economic UOM checks used measure labels/units/scale only, never VALUE. SVG rendering has fixed IDs and no date field to support deterministic comparisons.

## Reconcile Fernando's future handoff

This is Carlos's **requested metadata export contract**, not an assertion about Fernando's current schema, methodology or results. Equivalent filenames are accepted. Explicit source-to-canonical column mappings may be supplied; there are no guessed aliases. A retained-only core sample is insufficient to reconcile exclusions and candidate denominators.

Required exports contain **only** these fields:

- Coverage metadata: `Year,GEO,NAICS,actual_quality,planned_quality`, covering all candidate domains in 2024/2025/2026. This procedure reconciles the actual/planned coverage fields used by Carlos, not the full contents of every source family in a wider US-01 matrix.
- Core metadata: `target_year,predictor_year,GEO,NAICS,target_quality,lag_actual_quality,core_numeric,core_AD`, covering all candidates, retained and excluded, for both transitions. Boolean flags must be true/false; quality must preserve published A-F/x/../... meanings. Do not include numeric adoption values or predictors, even from development, in these reconciliation exports.
- Versioned manifest: actual version/commit, source/retrieval provenance, retention-rule declaration, full-candidate scope, relative CSV paths and verified SHA-256 hashes. Supply construction/validation and temporal-separation notes with the handoff. Unknown retrieval dates must be declared unknown, not filled in.

Manifest structure (replace every placeholder with actual handoff information; no fabricated results):

```json
{
  "version": "ACTUAL_COMMIT_OR_RELEASE",
  "source_provenance": "ACTUAL_SOURCE_VERSIONS_AND_RETRIEVAL_RECORD",
  "retention_rule": "numeric_both_and_quality_AD_both",
  "coverage_scope": "full_candidate_grid",
  "transition_scope": "all_candidate_pairs",
  "coverage": {"path": "coverage_metadata.csv", "sha256": "ACTUAL_SHA256", "columns": {}},
  "core": {"path": "core_transition_metadata.csv", "sha256": "ACTUAL_SHA256", "columns": {}}
}
```

If actual headers differ, `columns` maps actual source names to the canonical names above. If the method/rule differs, stop and review that difference; do not relabel it as the expected rule. Wide or long source matrices need an explicit metadata-only export/adapter, never a silent inferred transformation.

```bash
python src/reconcile_handoff.py --self-test
python src/reconcile_handoff.py
python src/reconcile_handoff.py --manifest /absolute/path/to/actual_manifest.json
```

The first command runs ten synthetic checks and does not record real reconciliation. The second records `pending_real_handoff`, with no file substitution. The third rejects unsafe/unknown columns from the header before parsing records, checks hashes, uniqueness, temporal lags, full grids, quality consistency and Core eligibility, then reports differences against the current local metadata baseline. Differences or invalid input return exit code 2; compatible metadata remains pending independent review. The procedure writes only `outputs/validation/us03_us04/fernando_reconciliation.json`, never modifies Fernando's inputs or adopts them into config. It does not validate unavailable numeric outcomes, all 17 source-value matrices or his full construction notebook.

## Traceability and review versions

`outputs/validation/us03_us04/notebook_execution.json` records UTC execution time, runtime/packages, current script hashes and source-baseline hash. `outputs/validation/us03_us04/final_checks.json` records technical checks and synthetic reconciliation tests. `outputs/validation/us03_us04/output_inventory.csv` records local artifact sizes/hashes, excluding itself and caches. These records provide execution lineage, not external preregistration or independent approval.

This local tree adapts the validated Revision 3 evidence to the approved team paths. The original Revision 3 payload and ZIP remain unchanged historical evidence; their old proposed contributions paths are superseded by the current team-aligned paths. Historical review packages are not included in this contribution. External approval, final Fernando reconciliation and independent acceptance remain pending.

## External archive and execution boundaries

Use the environment variable above to point to the authorized archive outside the repository. The portable fingerprint CSV retains the logical `SOURCE_ARCHIVE_NOT_INCLUDED/` prefix, resolved against that variable at runtime. Do not add a raw-data directory or archive symlink to the publication set. Byte hashing verifies source integrity without interpreting held-out outcomes.

The nine tests in `src/test_integration_contract.py` and the ten reconciliation self-checks use synthetic fixtures only and do not need the original archive. Real reconciliation and full diagnostic reproduction require the authorized archive. A successful synthetic test never establishes that Fernando supplied or passed a handoff.

`docs/US-03_US-04_integration_and_decisions.md` contains the daily refresh procedure, methodological decision log, ownership boundaries and outstanding gates. Carlos's later-week private report draft and numerical auditor remain outside this US-03/US-04 contribution. No shared report is modified.

## Pull request review scope

This contribution is provisional and has no independent team acceptance. The existing GitHub README and teammates' files are preserved. The proposed branch contains only US-03/US-04 diagnostics, definitions, tests and reproducibility evidence; later-week report drafts, old review ZIPs, local planning/audit archives and raw datasets are excluded.

Full reproduction requires the separately authorized 145-file proposal-stage archive; hashes identify that version but do not supply missing retrieval dates or independently certify Fernando's final inputs. Notebook records use portable logical source paths. The original source archive is never stored under this repository. The nine integration tests and ten reconciliation self-checks need no original archive.

## Repository formatting

Owned CSV definitions and provenance records use LF line endings. SVG generation removes trailing XML indentation whitespace. Original source hashes, analytical table values, PNG pixels and SVG drawing content are preserved. These formatting changes do not modify the external archive or change any exclusion rule.
