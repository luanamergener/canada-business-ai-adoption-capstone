# PR #15 label review

## Scope and evidence

Reviewed outputs/tables/label_drift.csv alongside:
- docs/US-04_measurement_note.md
- docs/US-04_official_source_verification.md

The notes support overall AI constructs and conditional routing. They do not establish detailed application-category invariance. No new independent verification of the linked questionnaires was performed during this review.

## Decisions

| Change | Handling |
|---|---|
| AI expanded to artificial intelligence (AI) | Display-label alias permitted only where this is the sole wording difference and hierarchy is unchanged. Preserve original labels. This does not certify population or denominator equivalence. |
| chatbots changed to chat bots | Display spelling alias permitted; preserve original labels. |
| other changed to other type | Do not automatically harmonize without category-definition evidence. |
| LGBTQ2 changed to 2SLGBTQ+ | Do not assume identical population definitions or automatically map across years. |
| Planned application hierarchy changes | Keep application percentages separate by year until routing and published denominator evidence supports comparison. Do not infer denominator equivalence from parent IDs. |
| Newly defined ownership category | Preserve as newly defined. Do not replace earlier absence with zero. |
| Changed member IDs | Do not use member IDs as global cross-table join keys. |

## Implementation boundary

These are documented handling decisions, not implemented aliases or an approved analytical crosswalk. The generated label_drift.csv remains unchanged.

Any preprocessing that combines these categories must explicitly enforce the restrictions above. Unresolved detailed equivalence remains outside approval of this diagnostics-only PR.
