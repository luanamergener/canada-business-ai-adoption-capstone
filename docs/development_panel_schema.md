# Proposed development analytical panel — awaiting team confirmation

## Confirmed direction

Angelyza's COMMENT review on PR #9, October 31, confirms preprocessing, sample validation and the cleaned dataset as this contribution; Fernando reviews these modules and leads EDA/statistical analysis, Luana owns predictive modeling, and Angelyza owns Tableau requirements/visualization. The review requests the proposed schema before preparing data. See evidence/team_scope_confirmation.json for the exact review text and URL.

The intended team artifact is data/processed/cleaned_analytical_dataset.csv. This document proposes its development-only contract; it does not claim that the schema, crosswalks or dataset have been approved. The review confirms ownership but does not authorize creating unagreed data, freezing it, publishing or training.

## Proposed grain and boundaries

One explicit candidate row per GEO × NAICS × Year for Q2 actual use, limited to 2024 and 2025. If the full reviewed 13-region × 16-industry grid is approved, its structural size is 416 segment-years, with 208 candidate 2024→2025 pairs. Those are candidate denominators, not counts of observed/usable estimates or businesses. Absent source rows would be marked explicitly, not fabricated as observed rows or assigned estimates. The exact candidate-expansion policy must be approved before execution.

The development artifact contains no 2026 rows or numerical outcomes. Future test features, restricted labels, and custody arrangements are separate deliverables. Q3 planned use is a separate compatible-key source requiring an explicitly approved merge; conditional reasons/planned-change profiles remain separate response/population tables. Context indicators with different grains must not be joined by convenience or silently broadcast. This proposal does not approve a new predictor or model.

## Proposed columns

| Column | Type / nullability | Definition and validation |
| --- | --- | --- |
| GEO | string, required | Canonical geographic key; proposed compatibility with existing development/model keys. Exact source mapping requires review. |
| NAICS | string, required | One of the reviewed CSBC industry categories; preserve composite codes as strings. Do not infer mappings from repeated COORDINATE member IDs. |
| Year | integer, required | Q2 survey-cycle label, exactly 2024 or 2025. It is not a calendar-year adoption flow. |
| actual_use_pct | float, nullable | Published percentage of in-scope businesses/organizations reporting AI use in the previous 12 months; 0–100. No imputation, clipping or suppression reconstruction. |
| actual_quality | string, nullable | Source quality letter when present; never replace a missing quality letter with an invented A–D flag. |
| actual_value_state | string, required | Proposed explicit states: numeric, quality_unpublished, confidentiality_suppressed, unavailable, not_applicable, structurally_absent. Final source-symbol mappings require agreement. |
| source_row_present | boolean, required | Distinguishes an observed source row with an unavailable value from an absent candidate row. |

Proposed key: GEO, NAICS, Year. Duplicates or mapping collisions fail; no averaging or deletion. Valid zeros remain numeric. If a rounded-zero source symbol occurs, its exact interpretation must be agreed and preserved in lineage before numeric conversion. A numeric value without a source quality letter must not silently enter the primary A–D sample.

Keep states distinct from quality: F is unpublished for quality reasons and x is confidentiality suppression; neither becomes zero. Structurally absent rows have source_row_present=false and no estimate. Retention masks are derived under approved rules, not embedded as permanent eligibility claims. Annual A–D presence alone does not establish a valid transition pair.

## Proposed lineage companion

A separately agreed lineage artifact keyed by GEO, NAICS, Year should record source_table_id, source_coordinate, source_dguid where available, original geography/industry labels, original STATUS, original nonnumeric value symbol where applicable, source_version/SHA-256, source_population_id, UOM and scalar. No second copy of numerical source outcomes is required. The artifact path and exact columns remain to be agreed; it must not be assumed already delivered.

A manifest records ordered schema/version, reviewed crosswalk/configuration hashes, code hashes, input/output content fingerprints, execution scope, candidate/observed/retained counts and independent review state. Original archives remain unchanged and external.

## Interfaces and current implementation gap

The original PanelContract validates a five-column per-population projection. The state-aware validate_state_panel and validate_state_sample functions now validate the proposed seven-column interface using caller-supplied canonical keys and state/quality rules. Both interfaces are preparation, not approved scientific rules. Source-loader mapping, keyed lineage and actual panel construction remain pending schema approval; no candidate grid is silently expanded.

Existing transition_dataset.py consumes source-specific endpoint dictionaries and preserves quality classes/lineage. Do not replace its semantics: agree a panel-to-endpoint adapter or let the transition owner consume the approved panel through a reviewed interface. Its canonical code mapping and label-equivalence checks must remain explicit. Model inputs remain prior Q2 use plus region and industry under the agreed protocol; Tableau receives approved summaries/labels rather than independently changing cleaning rules.

## Decisions requested before project execution

1. Fernando: confirm candidate-grid expansion, geographic/industry mappings, value-state rules, required sample checks and review criteria.
2. Luana: confirm GEO/NAICS/Year compatibility and the transition/model-facing adapter requirements; no training authorization is implied.
3. Angelyza: confirm display-label/lineage needs and whether Tableau needs additional derived fields or a separate approved export.
4. Team: approve the seven-column schema or an explicit alternative, the lineage contract, development input versions, output paths, cleaning rules and the required freeze sign-offs.

Only after these decisions should the development panel be prepared, validated for quality and transition compatibility, assigned a versioned content fingerprint and proposed for freeze. EDA/statistical and visual outputs should subsequently be regenerated by their owners from the frozen artifact, as requested in the review.

## Concise GitHub reply proposal — not posted

I propose a development-only panel at data/processed/cleaned_analytical_dataset.csv with one GEO × NAICS × Year row for 2024–2025. The columns would be GEO, NAICS, Year, actual_use_pct, actual_quality, actual_value_state and source_row_present, with source lineage stored separately and conditional survey profiles kept separate. Could you confirm these fields and the mapping/state rules before I prepare the dataset?

PR #9 must remain Draft. The existing 18-file visual patch is now supporting preparation, not the immediate publication plan: revised retained scope, module migration and regenerated outputs from the future frozen dataset take priority. Do not publish that patch automatically or regenerate outputs from an unapproved panel.


## Provisional execution update

Luana’s user-supplied October 31 message confirms the full 13 × 16 grid per year (416 rows), canonical string codes, quality/unavailable retention, valid zeros, explicit missing states, separate lineage and pre-freeze compatibility check. The user acknowledged and Luana agreed. These scoped requirements plus the reviewed source definitions support the actual provisional build now documented in provisional_development_panel.md. The seven fields are delivered, not independently accepted or frozen. The concrete provisional lineage path and columns are documented there for compatibility review. Earlier requests resolved by these messages are historical; do not repeat them wholesale.
