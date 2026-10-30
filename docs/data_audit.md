# Shared data audit and Week 1 diagnostics

This module audits source structure without cleaning data, fitting models or reopening the temporal test. It retains Carlos's common loader/registry/audit interface and adds Luana's opt-in label, header, presence and analytical scope diagnostics. Structural correspondence is not semantic approval or automatic harmonization.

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

`run_data_audit(*, source_root=None, catalogue, output_root=DEFAULT_AUDIT_OUTPUT, source_contracts=None, raw_subdir='data/raw', verify_archive=False, include_diagnostics=False)` returns an aggregate report and writes inventory/summary. Pass the registry values to enable all permitted raw-source audits; without diagnostics, `source_contracts=None` preserves the earlier metadata/development-only API. With diagnostics enabled and no explicit contracts, the function uses the shared default source registry. The output default is `outputs/tables/audit/`. This function does not exit the calling process; inspect `report['status']` and `report['exit_code']`.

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

Luana's additions consume permitted rows via `load_table` without altering its access policy. Enable the new diagnostics with `--include-diagnostics` or `include_diagnostics=True`. No new main.py, charts or competing audit module is supplied. The earlier 54-test count above describes the original base; current extension validation is recorded separately.

## Definition and label diagnostics

All 17 pinned metadata files may be read, including 2026 definitions. Only the 12 permitted pre-2026 observation files may enter the diagnostic reader, after a successful structural audit. CSV fingerprints and schemas are checked again through the existing loader.

Metadata parser checks include table identity, exact declared dimensions, unique member IDs and valid parent hierarchies. Comparisons are within a survey family or the business-count family, between adjacent annual tables. GDP and productivity are single multi-year tables and are not treated as separate annual metadata releases.

Category correspondence uses unique classification codes where available, followed by unique whitespace-normalized names within their ancestor context. Remaining same-ID pairs are review candidates only when classification codes do not conflict and names are unambiguous. An unconfirmed parent relationship produces `correspondence_review_required`, not an approved wording match or automatic addition/removal. Repeated names with ambiguous context are not resolved using IDs. Original text, codes, IDs and parent relationships are retained.

`label_drift.csv` distinguishes unchanged labels, formatting-only differences, wording-change candidates, added/removed definition candidates and matching labels with shifted member IDs. Separate fields record matching method, review status, ID changes, formatting changes and metadata evidence. A wording candidate, including the terminology change from LGBTQ2 to 2SLGBTQ+, requires human semantic review. No automatic alias is applied.

The planned-use 2024-to-2025 comparison also changes metadata hierarchy: 18 AI-type members have no parent in the 2024 metadata and are children of the overall Yes member in 2025. These are flagged as correspondence/hierarchy review candidates. All 21 response labels differ in text; the output distinguishes the three wording-only candidates from the 18 candidates that also change hierarchy. No respondent routing or denominator equivalence is inferred solely from metadata hierarchy.

The 2026 Q3 insertion is a regression case: one added ownership category shifts 25 existing IDs. Those shifts extend into international-activity categories. A separate wording candidate remains at the earlier ownership member. Matching study-region and industry definitions are reported as structural stability, not proof of invariant questions, populations or published observations.

`header_drift.csv` compares original headers for permitted sources whose schemas were observed. If either source is metadata-only, it compares declared metadata dimension names and explicitly labels that evidence; it does not fabricate or claim observation of a protected CSV header. Trailing spaces are reported without changing source files or source contracts.

## Definition versus observed presence

`metadata_member_presence.csv` retains only member labels, classification codes and aggregate occurrence counts. Same-table COORDINATE components are checked against that table's own member IDs and labels; they are not used as global cross-table keys. Defined-but-unobserved categories are distinct from removed definitions. Business-count NAICS definitions remain at 1,368 members, while observed presence is assessed separately. Protected or otherwise unassessed counts are blank, never zero. An observed row need not contain a usable numeric estimate.

## Analytical scope rules

- Study years for observation scope marking are 2024 and 2025. Earlier context years remain counted as outside the study-period scope.
- Survey sources require one of the 13 provinces/territories and one of the 16 CSBC industry classification codes. Canada totals and other business-characteristic groups remain counted outside that study scope.
- Actual and planned adoption use only the overall Yes response for the adoption-rate scope. Application types and other responses remain counted outside that measure scope.
- Reasons and intended changes retain every response category within their own conditional population. Scope counts do not imply common denominators, mutually exclusive answers or percentages summing to 100.
- Business counts, GDP and productivity mark study geography but leave industry/grain mapping pending for Week 2. Employment size, price basis and productivity-measure selection are not silently selected or aggregated here.
- The combined Northwest Territories including Nunavut geography in productivity is flagged for review separately from the two individual territories. It is not relabelled as either territory.

`analytical_scope_summary.csv` contains aggregate source-row counts by year, period status, geography status, industry status, response role and scope status. All assessed partitions reconcile to the source audit's row count. These are not business counts, valid-estimate counts or estimates of population coverage. Protected sources receive explicit not-assessed entries with blank counts.

## Running and interpreting the extension

```bash
python -B -m src.data_audit --source-root /path/to/source/package --include-diagnostics
python -B -m unittest discover -s tests -p 'test_*audit*.py' -v
```

The source package should contain the CSV-only R2 handoff under `data/raw/`. ZIP verification remains an explicit optional operation. Use `DAMO_AUDIT_SOURCE_ROOT=/path/to/source/package` with the test command to enable the additional real-metadata regression.

With the permitted handoff, the diagnostic subsection reports `COMPLETED_PERMITTED_SCOPE`; the overall audit remains `INCOMPLETE` with exit code 2. Five protected observation sources, the optional derived development export and independent acceptance remain unresolved. Do not interpret exit code 2 as a failed extension or replace it with a success claim for the whole assignment.

The existing `dataset_inventory.csv` and `audit_summary.json` are updated when diagnostics are enabled. The inventory adds definition/scope status columns. The summary adds diagnostic status, per-source outcomes, output fingerprints and limitations. The large summary remains a local reproducible artifact and is not included in the publication bundle. New CSVs contain definitions and aggregate counts only. No source observation records, values, weights or fitted results are persisted.

## 2026 boundary

The five protected raw IDs are rejected before opening or hashing their observation files. Changing the source contract cannot expand this boundary. The inventory retains BLOCKED entries, not placeholders. No raw 2026 file is loaded and then stripped of VALUE. A future flags-only export needs a separately approved schema, custodian and independent safety review; STATUS alone does not establish every transition eligibility rule. Metadata checks are distinct from raw observation access. These application controls do not establish OS-level isolation or enable training.
