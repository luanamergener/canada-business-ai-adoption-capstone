# Development-panel framework: provisional software handoff

This addition implements explicit in-memory preprocessing and sample-validation contracts. It does not load raw files, create the cleaned dataset, approve mappings, freeze data or fit models. Canonical identifiers, allowed years and quality/state combinations are caller-supplied and remain subject to team review.

## Reproduction

Use Python 3.12 with the existing W2 numpy/pandas environment. From the repository root:

```bash
python -B -m unittest discover -s tests -p 'test_panel_contract.py' -v
python -B -m unittest discover -s tests -p 'test_state_panel.py' -v
```

The local execution used a separately installed minimal Python 3.12.7 environment with numpy 1.26.4 and pandas 2.2.2. All 22 tests passed without skips. The earlier 13-test clean-install evidence is historical; the current 22-test run reused that environment. No notebook or project model was run.

## Interfaces

`prepare_analytical_dataset(frame, PanelContract)` maps and validates an exact five-column compatible-population projection. It preserves missing values and rows, and rejects unmapped IDs and duplicate mapped keys. It is not a raw-source parser.

`validate_state_panel(frame, geography_keys=..., industry_keys=..., years=..., state_quality_rules=...)` validates the exact seven-column schema proposed in [the schema document](development_panel_schema.md). `validate_state_sample(..., retained_quality=...)` reports grid accounting, explicit value states, valid zeros and retained numeric rows. Absent grid keys and explicitly marked absent rows remain distinguishable. No record expansion, status conversion or inferred eligibility occurs.

The Python year guard checks 2024/2025 before processing estimates; it cannot establish operating-system protection or undo prior input access. State/quality rules in the tests are fictional explicit fixtures, not an approved source mapping. Lineage and source-content fingerprints remain required before actual dataset preparation.

## Retained PR scope

Earlier W2 notebooks and EDA/selection outputs are retained as provisional historical work. They have not been regenerated from a frozen cleaned dataset. Existing reusable processing/checks remain available for the revised team workflow; this addition does not duplicate Fernando’s statistical module or Luana’s predictive models. After schema agreement, implement the approved source-to-panel adapter, validate quality/transition compatibility, and seek dataset freeze. Downstream owners then regenerate analyses from the frozen artifact.

The separately prepared visual patch is deliberately excluded. No cleaned CSV or original dataset is added. Final schema, data dictionary/state mappings, crosswalks, lineage contract, independent validation and freeze are pending. Fernando is requested to review the framework; this is not a claim of acceptance.


## Source-adapter boundary and contract hardening

`prepare_development_panel(years=..., load_endpoint=..., adapt_endpoint=..., geography_keys=..., industry_keys=..., state_quality_rules=...)` provides orchestration only. It rejects unsupported/duplicate requested years before invoking callbacks, validates each adapted endpoint against the requested cycle, and checks the combined panel. The callback loader must wrap the separately reviewed audit interface, and the scientific mapping callback must implement agreed rules and preserve lineage. Neither is supplied or authorized by this scaffolding; no actual source is opened here.

Duplicate contract years and malformed/empty/duplicated quality-code collections are now explicitly rejected. Fourteen state/adapter checks and the thirteen existing contract checks passed in the publication checkout using the previously installed minimal environment (27 checks total). This is not a new fresh installation or independent review. The shared audit-tests workflow is not claimed to execute these new tests; the two named local commands above are the verified coverage.

No further schema reminder is posted: the existing linked proposal remains unanswered. Real-source callbacks, lineage, schema/state-rule approval, development execution, quality/transition review and dataset freeze remain pending. The generic orchestration is reusable software preparation, not a completed real-source adapter.

## Configured source adapter and provisional bundle writer

`src/panel_handoff.py` adds three reviewable mechanisms:

- `load_development_rows` requests exactly one of 33100825 (2024) or 33101004 (2025) through the supplied reviewed audit module and registry. It checks family, reference year, pre-2026 access and presence of a pinned fingerprint before calling the loader. The actual audit module must enforce source integrity; a callback or registry supplied by a caller is not intrinsically trusted.
- `adapt_source_rows` requires explicit column roles, geography/industry maps, actual-use response filter, state-token rules, numeric quality flags, source population, fingerprint, unit and scalar. It retains keyed source lineage and nonnumeric symbols. No real mapping or status configuration is supplied here. It does not expand absent candidates, infer rounded-zero semantics or authorize scientific rules. Pass its result through state-panel validation before use.
- `write_provisional_bundle` validates the state panel and matching lineage keys, stages a new directory, writes the panel, lineage and manifest, then renames the directory. It refuses existing destinations, symlinked paths and processed/accepted locations. This is workflow protection, not OS security or a guarantee against concurrent filesystem attacks. Provenance values supplied by a caller are traceability, not independently authenticated source evidence.

Run the new fixture suite from the repository root:

```bash
python -B -m unittest discover -s tests -p test_panel_handoff.py -v
```

Eight new tests passed in the existing minimal environment. The unchanged 27 contract checks are reused as previous evidence; do not describe this checkpoint as a newly executed 35-test full suite. No real source was opened or exported. Synthetic bundles exist only inside temporary test directories and are removed after each test. The panel handoff is interface preparation, not provisional real data or an accepted dataset.

## Current provenance-hardening checkpoint

Eleven affected source-shaped synthetic tests passed. Three added regressions cover malformed fingerprints/configuration, incomplete or inconsistent lineage, and complete implementation fingerprints. Bundle manifests now include the proposed schema version, Python/pandas/platform information, all three module fingerprints and an explicit caller-supplied-provenance disclaimer. The prior eight-test checkpoint and 27 contract checks remain historical/reused evidence; no new whole-suite claim is made. See [the scoped Level A handoff](development_panel_handoff.md) for current blockers and usable artifacts.

## Lineage consistency correction — November 1, 2026

Luana reported successful transition compatibility and byte-identical CSV reproduction in the user-supplied WhatsApp screenshot. She also demonstrated that future in-memory lineage could contradict panel quality, DGUID or units while passing the bundle writer. The actual published lineage was reported correct. This finding was reproduced locally with three fictional contradictions before changing the code.

`write_provisional_bundle` now requires an explicit `lineage_contract` and invokes `validate_lineage_consistency` before staging outputs. The current Q2 builder supplies canonical-GEO→DGUID, Percent unit, SCALAR_ID 0, source/year/fingerprint/population, and permitted nonnumeric symbol rules. Keyed checks reject inconsistent original status, DGUID, unit/scalar, source identity/fingerprint/population and symbol/state relationships. Generic fixtures declare their own fictional contract; Q2 assumptions are not imposed implicitly on arbitrary datasets.

Fourteen handoff tests and six builder regressions passed. All 416 existing published rows pass the new validator against the pinned reviewed source registry. Load lineage using dtype=str and keep_default_na=False, then convert only Year to integer; generic pandas inference can turn source table IDs into integers or blank symbols into missing values. The first local validation attempt exposed that ingestion issue; explicit types corrected it without changing any artifact.

The original panel, lineage and manifest bytes remain unchanged. Their manifest records their historical execution code, not the new validator. Current validation/code fingerprints are recorded separately in outputs/validation/preprocessing/lineage_consistency_validation.json. New future builds include the explicit lineage contract and therefore produce a new manifest; they must use a new destination/version. No source rebuild, transition construction or model fitting was performed for this correction.

The transition_dataset.py pin remains unchanged. The builder uses only the reviewed actual-use constants/selector/extractor, not transition construction. When Luana publishes changes, review the relevant safe code difference, confirm source-selection/classification compatibility, update pins deliberately, run affected checks and compare rebuilt panel/lineage hashes in an isolated destination. A manifest-only difference must not be described as changed data. Do not remove or automatically refresh the pin; the November 4 merged dependency reference is documented below.

## Merged transition dependency reference

This configuration references shared snapshot 62ae3f8019077c5de4001159c13eedd9b5e9d32c, the actual PR18 merge commit. Only the transition_dataset.py shared-file digest changes, to 581117e5f0e5b6b24c7b62684b63fae5eb24f4f534ce7cb0b2206f2c0df20467; the audit loader and registry hashes are unchanged. The builder calls the preserved extractor, not transition construction or model execution.

An isolated build with this configuration passed six builder and 14 handoff tests. The rebuilt panel and lineage CSVs are byte-identical to provisional v1. The new manifest differs because it records current validator/builder/configuration fingerprints, the explicit lineage contract, new shared snapshot and transition digest. No estimate, scope, input-source hash or acceptance status changed.

Preserve the original bundle and its manifest unchanged. Reproduce that historical bundle with its original code/configuration and shared snapshot ea48cb7310ef983e3baca8e7f329a0738757464b. For a new build under this configuration, extract only the three allowlisted shared files from 62ae3f8 and use a fresh output destination. Never overwrite provisional v1 or an accepted processed location. This dependency reference does not establish dataset acceptance, freeze or model-training authorization. Review and integration status must be checked in PR #9.
