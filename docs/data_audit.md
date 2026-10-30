# Shared data-audit base — provisional

This base audits source structure without cleaning data, fitting models or reopening the temporal test. It supplies the common loader/registry/audit interface. Label drift and analytical scope marking are intentionally reserved for Luana's follow-up; their absence is not concealed by local test success.

## Inputs and paths

Python 3.12 standard library only; no new package dependencies. Reuse the existing `docs/US-04_source_measurement_catalogue.csv`. Extract the pre-2026 source handoff at the repository root to populate `data/raw/`, or pass an external root and explicitly select `data_raw`. There is no fallback directory search. Do not extract the full all-year archive into a model-running environment.

The registry is `src/config/data_audit_sources.json`: 17 source definitions, full source-specific headers/keys and access roles. Only the 12 pre-2026 CSVs have raw-data loading permission; all 17 metadata files may be checked. CSV digests and historical ZIP digests are separate. The earlier discrepancy compared container hashes with CSV hashes; the 12 archived ZIPs and CSV members reconcile. A new source release requires an explicit reviewed contract update, not a silent hash refresh.

CSV-only execution uses the mandatory pinned CSV digest and exact schema; it does not require ZIPs absent from the handoff. `--verify-archive` additionally requires the historical ZIPs in the explicitly selected input directory. Results distinguish whether archives were checked in that run.

## Public interface

```python
from pathlib import Path
from src.data_audit import load_table, source_registry, run_data_audit

registry = source_registry()  # New ID-keyed dictionary, all 17 definitions.
with load_table('33100825', source_root=Path('.'), registry=registry) as reader:
    # reader is a csv.DictReader; identifiers remain strings. Consume it here.
    # Add authorized diagnostics to the stream; do not persist source rows.
    columns = reader.fieldnames

report = run_data_audit(
    source_root=Path('.'),
    catalogue=Path('docs/US-04_source_measurement_catalogue.csv'),
    source_contracts=list(registry.values()),
    raw_subdir='data/raw',
    output_root=Path('outputs/tables/audit'),
)
```

`load_table(table_id, *, source_root, registry=None, raw_subdir='data/raw')` returns a context manager yielding a DictReader. Protected/unknown table IDs are rejected before registry lookup or file access. Fingerprints and exact headers precede yielding any rows. It performs integrity/schema loading; row-level structural checks are the responsibility of `audit_source_rows` or `run_data_audit`. It is not an implicit model-training authorization.

`source_registry(contract_path=DEFAULT_SOURCE_CONTRACT)` returns a fresh dictionary. It requires exactly the 17 known IDs and rejects access roles that contradict the hardcoded boundary.

`run_data_audit(*, source_root=None, catalogue, output_root=DEFAULT_AUDIT_OUTPUT, source_contracts=None, raw_subdir='data/raw', verify_archive=False)` returns an aggregate report and writes inventory/summary. Pass the registry values to enable all permitted raw-source audits; `source_contracts=None` preserves the earlier metadata/development-only API. The output default is `outputs/tables/audit/`. This function does not exit the calling process; inspect `report['status']` and `report['exit_code']`.

The optional pinned development export remains at `data_cleaned/predictive_development_2024_2025.csv` under the supplied source root. A source-only handoff does not contain it: its check is BLOCKED rather than fabricated. No alternate development files are searched.

## Execution and tests

From the repository root:

```bash
python -m unittest discover -s tests -p 'test_data_audit.py' -v
python src/data_audit.py --source-root .
```

For the existing external archive, explicitly select its layout:

```bash
python src/data_audit.py --source-root /path/to/authorized/archive --raw-subdir data_raw --verify-archive
```

The CLI defaults to the existing W1 catalogue, this source registry and `outputs/tables/audit/`. It writes `dataset_inventory.csv` and `audit_summary.json`. Expected full permitted run: INCOMPLETE / exit 2, because five protected source audits and independent acceptance remain outstanding. Missing optional development input is separately BLOCKED. Exit 1 reports an observed failure; no exit 0 claim is made for the incomplete assignment. A source root omitted intentionally yields blocked checks, not fabricated success. Use a separate output directory for such missing-input checks rather than overwriting committed real-input evidence.

## Results and extension points

Local evidence is recorded in `outputs/validation/data_audit/shared_base_validation.json`; the inventory is `outputs/tables/audit/dataset_inventory.csv`. The large generated audit summary is reproducible locally and is not part of this minimal publication list. The completed permitted source audit covers 1,104,636 rows in 12 tables. All 17 metadata checks passed. Fifty-four software tests passed; these are distinct from earlier W3 tests. Source results reconcile with the previous validated package. Local structural success is not independent acceptance, population completeness, representativeness, exact survey variance, or historical-vintage certification.

Survey keys retain response categories; context keys retain employment-size, prices or measure dimensions as appropriate, plus reference date, geography, unit and scale. Identifiers are preserved as text. Missing/source symbols, numeric zero and suppression are distinguished without imputation. Context-source checks are structural; their economic semantics are not inferred from numeric ranges. Core selection is not rebuilt.

Luana can consume permitted rows via `load_table`, attach label-drift diagnostics using independently verified member correspondences, and add scope marking without altering the loader's access policy. COORDINATE member positions must not be assumed equivalent across tables. Neither extension is implemented in this base. No new main.py, charts or competing audit module is supplied.

## 2026 boundary

The five protected raw IDs are rejected before opening or hashing their observation files. Changing the source contract cannot expand this boundary. The inventory retains BLOCKED entries, not placeholders. No raw 2026 file is loaded and then stripped of VALUE. A future flags-only export needs a separately approved schema, custodian and independent safety review; STATUS alone does not establish every transition eligibility rule. Metadata checks are distinct from raw observation access. These application controls do not establish OS-level isolation or enable training.
