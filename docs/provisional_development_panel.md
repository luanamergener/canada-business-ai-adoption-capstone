# Provisional Q2 actual-use development panel — version 1

**Level B: actual development data, not accepted or frozen.** The user supplied Luana's October 31 messages confirming a full 416-row canonical-code panel, explicit quality/missingness, separate lineage and 2024–2025 actual-use scope. Luana will construct transitions, lags, percentage-point changes and eligibility, and check compatibility before freeze. This is a scoped handoff agreement, not Fernando's independent review or permission to train.

## Accessible artifacts

- [416-row panel](../data/interim/development_panel_provisional_v1/development_panel.csv)
- [416-row keyed lineage](../data/interim/development_panel_provisional_v1/source_lineage.csv)
- [Bundle manifest and fingerprints](../data/interim/development_panel_provisional_v1/manifest.json)
- [Actual source validation](../outputs/validation/preprocessing/provisional_panel_validation.json)
- [Dictionary](development_panel_dictionary.md)
- [Versioned build configuration](../config/development_panel_build.json)

Accepted data/processed/cleaned_analytical_dataset.csv is deliberately not created. Do not substitute this provisional bundle for approved model input or independent acceptance.

## Delivered schema

Key: GEO, NAICS, Year. GEO uses the reviewed two-character geography codes. NAICS uses the existing 16 CSBC industry categories; composite codes remain strings. Year is Q2 survey cycle, 2024 or 2025. actual_use_pct is a percentage from 0–100 or missing. actual_quality retains STATUS. actual_value_state distinguishes numeric, quality_unpublished, unavailable and other supported nonnumeric states. source_row_present is true for all 416 rows because both verified sources contain the full candidate grid; no absent record was invented. Load GEO and NAICS as strings to preserve key semantics.

Do not filter the panel to A–D. It retains all candidate rows, including E-quality and unavailable/unpublished estimates. The A–D count in the manifest is an annual segment-year diagnostic, not transition eligibility. Annual numeric availability does not establish usable consecutive-year pairs.

Lineage path: data/interim/development_panel_provisional_v1/source_lineage.csv. Columns are GEO, NAICS, Year, source_table_id, source_coordinate, source_dguid, original_geography, original_industry, original_status, original_nonnumeric_symbol, source_sha256, source_population_id, source_unit and source_scalar. Original nonnumeric symbols are preserved. Numerical estimates are not duplicated in lineage. This confirms a concrete proposed handoff path/column contract for Luana's compatibility review; it is not a claim of independent lineage acceptance.

## Actual verification

| Survey cycle | Candidate rows | Numeric estimates | Quality unpublished | Unavailable | Published zeros |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2024 | 208 | 201 | 5 | 2 | 53 |
| 2025 | 208 | 199 | 7 | 2 | 37 |

All 416 panel keys are unique and match lineage; all 13 geographies and 16 industries occur in both years. All 416 records were reparsed locally against the exact two source CSVs, checking numeric value equivalence or original nonnumeric symbol, status, cycle, DGUID and original labels. This second local check is not independent teammate review. Three bundle files, including the manifest, were byte-identical across two actual builds. Six synthetic builder tests passed; the previous 38 framework/handoff checks were reused unchanged, not rerun. No full notebook suite or unrelated source analysis was repeated.

No confidential-suppression or not-applicable source rows occur in this delivered scope. Those states remain supported without being synthesized. Numerical 2026 outcomes, conditional survey profiles, raw archives, models and transition results are excluded.

## Reproduction without outcome-bearing checkout

Use Python 3.12 with the existing W2 pandas/numpy dependencies. The builder and its dependencies require no modeling library. Supply a safe source root containing only the two pinned files at data/raw/33100825.csv and data/raw/33101004.csv. Existing safe package layouts may include other authorized pre-2026 files, but the builder requests only these two and never scans the directory. The reviewed audit loader enforces the source fingerprints recorded in the pinned registry.

The explicit --shared-src directory must contain these three reviewed files from main commit ea48cb7310ef983e3baca8e7f329a0738757464b:
- data_audit.py
- transition_dataset.py
- config/data_audit_sources.json

Their exact SHA-256 values are recorded in config/development_panel_build.json and verified before module import. If those files already exist in an authorized checkout, copy only these allowlisted files into a separate reviewed-code directory. In an existing Git repository with the commit available locally, extract them using git show for those exact paths; do not clone/export a full outcome-bearing repository or expand the allowlist. Failure to access that commit is a dependency, not permission to bypass access controls. No teammate module is edited.

From the PR branch root:

```bash
python -B src/build_development_panel.py \
  --source-root /absolute/path/to/verified-safe-source-package \
  --shared-src /absolute/path/to/reviewed-shared-src \
  --destination /absolute/path/to/new-provisional-bundle

DAMO_PANEL_SHARED_SRC=/absolute/path/to/reviewed-shared-src \
  python -B -m unittest discover -s tests -p test_development_panel_build.py -v
```

Use a new destination; existing bundle overwrite and accepted processed locations are refused. The build reuses the reviewed extractor's actual-use response, geography/DGUID and industry selection, unit/scalar checks and quality classification. It does not call transition construction or eligibility functions. All 208 expected source candidates must be present per year; unexpected absence fails for review rather than being imputed. Original sources are unchanged.

## Attribution, publication and limits

Adapted from Statistics Canada, Tables 33-10-0825-01 (2024) and 33-10-1004-01 (2025). This does not constitute an endorsement by Statistics Canada of this product. Published source rates and identifiers are reproduced as a small derived development extract; no raw source archive or identifying microdata is included. Source redistribution/adaptation terms: https://www.statcan.gc.ca/en/terms-conditions/open-licence (checked October 31, 2026). The source licence is not a declaration of a software licence for this repository.

Fingerprint verification establishes consistency with the archived approved snapshot, not independent authentication of its original retrieval date or historical vintage. Published aggregate estimates are not business-level observations. Unweighted segment summaries do not establish population representativeness. Missing/suppressed values remain unknown; quality bands do not provide exact uncertainty variances. Interface compatibility must still be checked by Luana, and Fernando's preprocessing/sample validation remains required. Dataset freeze needs explicit approval after feedback is resolved. Training and temporal evaluation remain separately gated.
