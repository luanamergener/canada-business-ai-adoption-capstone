# Analysis output organization

This change moves saved files; it does not refit models, calculate new statistics,
or refresh historical source pins. CSV files live in outputs/tables; JSON
validation/provenance lives in outputs/validation. All 17 saved files retain
identical bytes. Historical upstream paths inside evidence rows and provenance
are original identifiers and are not rewritten as current physical paths.

The active O1.4 exporter reproduces historical evidence, including the original
processor hash, from the preserved processor snapshot. This is explicitly
historical metadata, not a claim that today's routing module has that hash.
The exporter prints its current routing source hash separately. Original source
pins in the current preservation inventories now verify archived original
processors. Numerical/evidence algorithms and the original contracts are not
replaced. Current routing hashes and exact moves are recorded in
`data/reference/output_layout/analysis_migration.json`.

The supplementary O1.4 inference package keeps its CSV results, diagnostic
summary, provenance and validation evidence together in
[`outputs/analysis/o1_4_inference/`](../outputs/analysis/o1_4_inference/).
The 17 relocations below apply to the earlier analysis exports. The inference
reader uses the relocated nested-model metrics under `outputs/tables/`.

The nested fitting CLI still requires an explicit fresh external destination.
No model execution gate, fitting logic, model selection or outcome access changes.
Explicit custom descriptive --tables/--validation destinations remain supported.
CI sparse checkouts enumerate only the relocated development files, not every
file in outputs/tables or outputs/validation.

| Old path | Current path |
| --- | --- |
| `outputs/analysis/o1_4_adjusted_associations.csv` | `outputs/tables/o1_4_adjusted_associations.csv` |
| `outputs/analysis/o1_4_diagnostic_summary.csv` | `outputs/tables/o1_4_diagnostic_summary.csv` |
| `outputs/analysis/o1_4_incremental_r2.csv` | `outputs/tables/o1_4_incremental_r2.csv` |
| `outputs/analysis/o1_4_nested_model_metrics.csv` | `outputs/tables/o1_4_nested_model_metrics.csv` |
| `outputs/analysis/o1_4_nested_provenance.json` | `outputs/validation/o1_4_nested_provenance.json` |
| `outputs/analysis/o1_4_provenance.json` | `outputs/validation/o1_4_provenance.json` |
| `outputs/analysis/o1_4_sensitivity.csv` | `outputs/tables/o1_4_sensitivity.csv` |
| `outputs/analysis/provisional_descriptive_geography_primary_AD.csv` | `outputs/tables/provisional_descriptive_geography_primary_AD.csv` |
| `outputs/analysis/provisional_descriptive_geography_sensitivity_AE.csv` | `outputs/tables/provisional_descriptive_geography_sensitivity_AE.csv` |
| `outputs/analysis/provisional_descriptive_industry_primary_AD.csv` | `outputs/tables/provisional_descriptive_industry_primary_AD.csv` |
| `outputs/analysis/provisional_descriptive_industry_sensitivity_AE.csv` | `outputs/tables/provisional_descriptive_industry_sensitivity_AE.csv` |
| `outputs/analysis/provisional_descriptive_year_primary_AD.csv` | `outputs/tables/provisional_descriptive_year_primary_AD.csv` |
| `outputs/analysis/provisional_descriptive_year_sensitivity_AE.csv` | `outputs/tables/provisional_descriptive_year_sensitivity_AE.csv` |
| `outputs/analysis/provisional_statistical_value_accounting.csv` | `outputs/tables/provisional_statistical_value_accounting.csv` |
| `outputs/analysis/provisional_validation_summary.csv` | `outputs/tables/provisional_validation_summary.csv` |
| `outputs/analysis/statistical_findings.csv` | `outputs/tables/statistical_findings.csv` |
| `outputs/analysis/statistical_panel_checks.json` | `outputs/validation/statistical_panel_checks.json` |
