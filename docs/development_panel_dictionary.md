# Proposed development panel and lineage dictionary

Status: proposed interface, awaiting schema/mapping approval; no project dataset produced. See development_panel_schema.md for populations and scientific decisions. The implemented validators do not establish that these decisions are accepted.

| Field | Type / missingness | Meaning / check |
| --- | --- | --- |
| GEO | required string | Reviewed canonical geography; mapping must be explicit |
| NAICS | required string | Reviewed industry category; composite codes remain strings |
| Year | required integer | Q2 survey-cycle year, 2024 or 2025 only |
| actual_use_pct | nullable float, percent 0–100 | Published actual-use estimate; numeric state requires finite value; all nonnumeric states require missing value |
| actual_quality | string | Source-derived quality; allowed values supplied explicitly per state; absent quality is never inferred as A–D |
| actual_value_state | required string | numeric, quality_unpublished, confidentiality_suppressed, unavailable, not_applicable, structurally_absent; exact source-symbol rules require approval |
| source_row_present | required boolean | True for an observed source row; false only for explicitly marked structural absence |

Panel key: GEO, NAICS, Year. Validation rejects duplicates; no automatic imputation, aggregation, deletion or grid expansion is provided. Rate changes are percentage points, not percent growth. Candidate-grid coverage is not respondent count or population representativeness.

## Keyed lineage produced by the configured adapter

Lineage key is identical to the panel key. Proposed fields: source_table_id, source_coordinate, source_dguid, original_geography, original_industry, original_status, original_nonnumeric_symbol, source_sha256, source_population_id, source_unit and source_scalar. Original numeric values are not duplicated. Empty original_nonnumeric_symbol on a numeric row means no nonnumeric token is retained, not source missingness. Field definitions inherit source metadata; cross-table coordinate equivalence is not assumed.

## Bundle files and status

A new explicitly provisional directory contains development_panel.csv, source_lineage.csv and manifest.json. Manifest records configuration and its SHA-256, output content SHA-256 values, supplied provenance, aggregate sample accounting, bundle-writer source fingerprint, PROVISIONAL_NOT_ACCEPTED and dataset_frozen=false. This is not the team's accepted data/processed/cleaned_analytical_dataset.csv. The manifest does not yet enforce a complete final source/mapping provenance schema; reviewers must agree that contract before project execution. A final scientific configuration, lineage acceptance and complete implementation fingerprint set remain part of the real-data handoff requirements.

Luana can review column/state/interface behavior now. She does not yet have a real provisional panel or accepted dataset from this contribution, and no modeling authorization follows from this framework.


## Provisional version 1 now delivered

The actual seven-column panel and 15-column keyed lineage are delivered at data/interim/development_panel_provisional_v1/. See provisional_development_panel.md for exact paths, 416-row validation and reproduction. The schema is implemented for this provisional handoff under Luana’s supplied requirements; independent acceptance and freeze remain pending. GEO and NAICS must be read as strings; source_scalar contains SCALAR_ID (0), with the units SCALAR_FACTOR checked by the reused extractor. All source_row_present values are true: neither source needs structural expansion. Original nonnumeric symbols are preserved in lineage; no empty estimate is a numerical zero. Earlier statements that no project data have been produced describe prior preparation checkpoints.
