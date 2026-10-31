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
