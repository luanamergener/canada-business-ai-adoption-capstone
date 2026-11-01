# Current handoff: Level B provisional data

Actual 416-row development data, lineage and validation are now available. See [the current handoff](provisional_development_panel.md) for artifact links, reproduction and pending acceptance. Luana owns transition compatibility; Fernando’s review and explicit dataset freeze remain pending. The following Level A description is retained as historical preparation evidence and is superseded for current availability.

# Development-data handoff — Level A only

## Usable now

Luana and downstream owners can review the proposed schema, dictionary and reusable interface code in this Draft PR. No actual provisional panel (Level B) or accepted/frozen dataset (Level C) is delivered. No real source observations were read by this preparation and no model fitting occurred.

- [Schema](development_panel_schema.md)
- [Dictionary and lineage definitions](development_panel_dictionary.md)
- [Commands, adapter interfaces and limitations](development_panel_reproduction.md)
- [Current machine-check evidence](../outputs/validation/preprocessing/framework_checks.json)

The proposed grain is GEO × NAICS × Q2 cycle for 2024–2025; rates are percentages on 0–100. Missing, suppressed and structurally absent rows remain distinct. Annual numeric/quality coverage is not transition eligibility. Source-specific mappings, response selection, status conversions and grid expansion require agreement before actual source configuration and dataset execution.

## Actual checks and limits

The current checkpoint ran 11 source-shaped synthetic adapter/bundle checks. The existing 27 state/contract checks are reused unchanged evidence; they were not rerun in this checkpoint. Shared audit-tests CI does not establish that these new preprocessing checks ran. Run the documented test files locally for scoped verification. No new clean installation or Jupyter run is claimed.

The bundle writer requires the full proposed lineage schema, checks source identity/year/fingerprint shape and records configuration, environment, code and output fingerprints. It labels provenance as caller-supplied rather than independently authenticated. It stages a new directory and refuses overwrite/accepted locations. It remains a provisional mechanism, not a final accepted source/mapping provenance policy or OS-level security control. Source audit authentication, team scientific configuration and complete input/lineage review are separate requirements.

## Exact outstanding handoff decisions

| Requirement | Owner / evidence needed | Next operation |
| --- | --- | --- |
| Panel fields, types and downstream compatibility | Fernando, Luana and Angelyza confirm the existing linked schema proposal | Finalize versioned schema and dictionary |
| Crosswalks, response/status rules and candidate-grid policy | Source-specific rules reviewed by designated validators | Supply actual adapter configuration; no invented mappings |
| Development source versions/populations/units | Approved audit registry and agreed source scope | Verify actual input fingerprints through reviewed loader |
| Actual panel and keyed lineage | This contribution, after the preceding decisions | Execute development-only preprocessing and repeatability checks |
| Quality/transition acceptance and dataset freeze | Designated reviewers and explicit team approval | Assign accepted artifact/version and downstream handoff |
| Training permission and isolation | Separate modeling owner/protocol | Not authorized by this PR or dataset preparation |

The intended accepted file remains data/processed/cleaned_analytical_dataset.csv. It has not been produced by this framework. Do not treat synthetic temporary bundles as project results or use historical figures as regenerated from this absent artifact. Existing historical W2 outputs remain available for review; later statistical/visual owners regenerate accepted results from the approved frozen dataset.

No task swap has been accepted. Ownership remains preprocessing/sample validation here, Fernando reviewing and leading statistics, Luana modeling, and Angelyza visualization/Tableau.

## Review progress and lineage hardening — November 1, 2026

Fernando submitted APPROVE on commit 67eac7e6b63716ff826a53a5bc3f5bad0ee7e6a5 for the current provisional scope, explicitly retaining final compatibility/team validation before freeze. Luana's user-supplied screenshot reports byte-identical reproduction of both CSVs, all 416 records/lineage matching sources, and 208 candidate / 156 A–D / 193 A–E transition pairs with matching endpoints and changes. Her reported 44+10 test executions are third-party evidence, not checks executed in this correction. No corresponding Luana GitHub review was found at the refresh; the evidence is attributed to the screenshot.

The reported future-bundle lineage gap is corrected in the writer with an explicit consistency contract. Fourteen affected handoff tests and six builder regressions passed. All 416 delivered rows pass strengthened validation; panel, lineage and historical manifest hashes are unchanged. See [current consistency evidence](../outputs/validation/preprocessing/lineage_consistency_validation.json).

Fernando's approval covers the earlier provisional commit, not the new correction automatically. The appropriate next step is a scoped review of this validator fix, resolution of any remaining feedback, and explicit dataset-freeze approval. This is still Level B; no merge, freeze or training permission is inferred. The pinned transition dependency is unchanged pending Luana's future update.
