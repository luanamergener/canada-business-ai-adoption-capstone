# W1-01: Q2 actual-adoption segment coverage

## Scope and denominator

This matrix enumerates 13 provinces/territories x 16 CSBC industries x three Q2 survey years (2024, 2025, 2026): 624 unique segment-year candidates, 208 per year. The study's industry subset is not every NAICS sector. Canada totals, marginal size/age/ownership/urban-rural categories, application types, and the "No" response are excluded.

These are Q2 survey-cycle observations of reported AI use during the previous 12 months, not calendar-year adoption estimates. Collection windows differ: April 2-May 6, 2024; April 1-May 5, 2025; April 1-May 6, 2026. They are aggregate survey estimates, not observations on individual businesses.

Retention is for primary **single-year coverage only**. It does not establish predictive temporal-transition eligibility, which requires eligible observations in both periods and is owned by W1-02. W1-01 computes no predictive performance or target relationships.

## Inputs and provenance

| Q2 year | Table | Local dataset folder |
| --- | --- | --- |
| 2024 | [33-10-0825-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501) | `01_Actual_Adoption_Q2_2024` |
| 2025 | [33-10-1004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401) | `02_Actual_Adoption_Q2_2025` |
| 2026 | [33-10-1167-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310116701) | `03_Actual_Adoption_Q2_2026` |

Each folder must contain its eight-digit table ID CSV and `_MetaData.csv`. The source root must also contain the supplied `Inventario.csv`. Supply the original local snapshot; no download or refresh is performed.

`config/W1-01_approved_inputs.json` is the repository's independently pinned approved-input manifest. Its six source/metadata SHA256 hashes, file sizes and inventory SHA256 were copied from the previously verified execution manifest, which was independently checked during the read-only W1-01 review. They were not established by recalculating approval hashes from current source files. This configuration is intended for version control alongside the implementation; it is separate from generated execution provenance and is never generated or updated by the pipeline.

Before parsing any external CSV or metadata, the pipeline checks all six source/metadata files against these pinned hashes and sizes, then checks `Inventario.csv` against its pinned hash. A changed estimate fails explicitly even if the adjacent inventory has been changed to match it. An inventory-only change also fails. The original inventory's entries are subsequently cross-checked as additional provenance, not used as the approval authority.

`outputs/validation/q2_coverage_manifest.json` is generated run provenance. It records the approved snapshot ID, approved-manifest path/hash, observed input hashes, relative filenames, official URLs, inventory hash, output hashes, implementation hash and Python version. The pipeline never replaces approved inputs with observed hashes. A new snapshot requires an explicit reviewed update to the approved-input configuration and reconciliation controls.

Repository `.gitattributes` preserves the exact bytes of the implementation, approved-input manifest and coverage outputs referenced by provenance. Git must not normalize those files' line endings during staging or checkout, since that would invalidate recorded SHA256 hashes. Other documentation and notebook JSON may use normal Git text handling.

Download dates cannot be established from the inventory and are explicitly unknown. Pinned hashes establish equality with the approved local byte snapshot; they do not independently authenticate Statistics Canada's website or validate statistical definitions, publication eligibility, sampling quality or causal interpretation. Anyone changing both code and the approved manifest can change that trust anchor; version review protects that boundary. Byte-level changes, including line-ending changes to raw CSVs, are intentionally rejected.

Raw sources are opened for reading only, hashes are checked again after export, and output paths inside the raw source root are rejected. Raw sources remain external to Git. Team members must obtain the same snapshot and point the command to their own source directory; this repository does not contain or retrieve that snapshot.

## Source-backed dimensions and selection

Geographies (Statistics Canada codes): Newfoundland and Labrador (10), Prince Edward Island (11), Nova Scotia (12), New Brunswick (13), Quebec (24), Ontario (35), Manitoba (46), Saskatchewan (47), Alberta (48), British Columbia (59), Yukon (60), Northwest Territories (61), Nunavut (62).

Industries: agriculture, forestry, fishing and hunting (11); mining, quarrying, oil and gas (21); construction (23); manufacturing (31-33); wholesale (41); retail (44-45); transportation/warehousing (48-49); information/cultural (51); finance/insurance (52); real estate/rental/leasing (53); professional/scientific/technical services (54); administrative/support/waste/remediation (56); health/social assistance (62); arts/entertainment/recreation (71); accommodation/food (72); other services except public administration (81). Full source labels are preserved in the CSV and constants.

The script validates these members against each metadata file, selects the exact overall "Yes, business used AI for producing goods or delivering services over the last 12 months" response, requires Percent/units, and rejects duplicate keys. It enumerates the approved Cartesian grid and joins source observations without inventing values, flags, or locators. Stable geographic and industry codes define keys; source table/coordinate/DGUID preserve traceability.

## Classification and data dictionary

| Original status / evidence | Coverage class | Numeric available | Primary | Sensitivity |
| --- | --- | --- | --- | --- |
| A, B, C or D with numeric estimate | `quality_A_D` | True | True | True |
| E with numeric estimate | `quality_E` | True | False | True |
| F, blank value | `unreliable_F` | False | False | False |
| `..`, blank value | `unavailable` | False | False | False |
| No matching source row | `structurally_absent` | False | False | False |

F means too unreliable to publish; it is **not confidentiality suppression**. `..` means unavailable for the reference period. No x confidentiality flags occur in this scope; an unexpected flag fails validation rather than being silently relabeled. A-D/E with blank/nonfinite/out-of-range values and F/`..` with numeric values also fail validation. Numeric zero is valid and never converted to missing. Original flags and numeric text are preserved; blank CSV numeric fields mean no published estimate, not zero.

CSV fields:

- `geography_code`, `geography`, `industry_code`, `industry`, `survey_year`: candidate key and full labels. Read codes as strings.
- `survey_cycle`, `measure_id`: Q2 and past-12-month actual AI use.
- `source_table`, `source_coordinate`, `source_dguid`: original source locators; coordinate/DGUID are blank for structurally absent rows.
- `source_row_present`, `source_quality_flag`: row presence and unmodified published flag; absent rows have no invented flag.
- `coverage_class`, `numeric_available`: mutually exclusive evidence class and numeric availability.
- `published_value_percent`: unchanged published numeric text; blank for absent/unpublished estimates. This column includes Q2 2026 rates for audit reproducibility and must not be used for model selection. The heatmap displays no adoption values.
- `retained_primary_single_year`, `retained_sensitivity_single_year`: separate Boolean eligibility fields, serialized as True/False.
- `exclusion_reason`: primary exclusion reason, blank for A-D.
- `predictive_transition_eligibility`: always `not_assessed_W1_02`.

## Reconciliation controls for the approved snapshot

| Q2 year | Candidates | A-D primary | E | F | Unavailable (`..`) | Numeric | Published zeros |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2024 | 208 | 194 | 7 | 5 | 2 | 201 | 53 |
| 2025 | 208 | 167 | 32 | 7 | 2 | 199 | 37 |
| 2026 | 208 | 166 | 26 | 16 | 0 | 192 | 23 |
| Total | 624 | 527 | 65 | 28 | 4 | 592 | 113 |

There are no structurally absent keys in this snapshot. Primary exclusions total 97 (65 E + 28 F + 4 unavailable). Sensitivity includes 592 estimates, including the 527 primary estimates. Each year's classes sum to 208; pooled classes sum to 624. These are unweighted counts of segment-year estimates, not survey respondent counts or adoption percentages.

Observed counts are independently reconstructed from selected source rows and reconciled with the matrix before checking these fixed audited controls. A new snapshot or changed source classification fails rather than silently changing the approved baseline. Structurally absent rows are supported explicitly, but would fail the current snapshot controls and require review. `coverage_reconciliation.json` includes raw flags, classes, availability, zeros, and geographic/industry margins. The exported CSV is reopened and all fields compared to the in-memory results.

## Reproduce without installation

The pipeline and automated tests require Python 3.11+ and its standard library only. No pandas, plotting package, or pytest is required. The SVG is a vector image viewable in a browser and contains cell text as well as color. Run from the repository root:

```text
python -B -m src.coverage_matrix --source-root "<original-source-root>"
python -B -m unittest discover -s tests -v
```

To include real-source integration tests, set `CAPSTONE_SOURCE_ROOT` to the same input root before running tests. For example in PowerShell:

```powershell
$env:CAPSTONE_SOURCE_ROOT = '<original-source-root>'
python -B -m unittest discover -s tests -v
```

Without that variable the six source integration tests are explicitly skipped; unit checks still run. Tests use disposable temporary output directories and never write to original source data. Synthetic fixtures exercise edge cases only and are never included in delivered coverage outputs. Tests cover flags, numeric boundaries, valid zeros, structural absence, duplicate keys, units, metadata drift, source exclusions, raw-directory protection, source hashes, reconciliation, CSV serialization, and deterministic repeated exports.

The changed-estimate regression copies the approved inputs into a disposable directory, changes one published nonzero estimate and updates the copied inventory hash/size. It confirms that the former count-based controls still pass, then requires rejection against the independent approved manifest before metadata processing. Another regression rejects an inventory-only change.

Mixed-class heatmap fixtures cover A-D, E, F, unavailable and structurally absent cells across different geographies, industries and years. Independent test expectations check all 624 cell positions, source-derived categories, colors, text labels, full tooltips, panel/axis labels and accessible SVG title/description references. Mutation checks prove that wrong positions, colors, labels and tooltip years are detected. Source integration checks compare the delivered CSV with reconstructed original-source rows and compare every delivered SVG cell with that CSV; the same semantic checks run on freshly generated temporary outputs.

`notebooks/W1-01_coverage_matrix.ipynb` calls the same implementation. Its input root comes from `CAPSTONE_SOURCE_ROOT`; its default destinations are `outputs/tables`, `outputs/figures` and `outputs/validation`. Notebook execution additionally needs nbformat, nbclient and ipykernel; an existing Anaconda environment with these packages was found during implementation, so no dependencies were installed. Runtime versions used for verification are recorded in `docs/W1-01_validation.md`.

## Outputs and acceptance

- `outputs/tables/coverage_matrix.csv`: 624 source-traceable candidate rows.
- `outputs/figures/coverage_heatmap.svg`: three categorical 13-by-16 panels, explicit annual/pooled denominators, quality legend, source identifiers, survey-year and transition caveats. Industry codes map to the labels above; per-cell SVG tooltips contain full names. F is labeled unreliability, and X means structural absence.
- `outputs/validation/q2_coverage_reconciliation.json`: source/matrix reconciliation and margins.
- `outputs/validation/q2_coverage_manifest.json`: source and output provenance.

Rows reconcile to original tables through exact key/flag/value checks. Missing values remain blank and 113 numeric zeros remain numeric. Denominator definitions appear here, in the reconciliation report, in the notebook, and on the figure. No model fitting, temporal scoring, or predictive eligibility is performed.
