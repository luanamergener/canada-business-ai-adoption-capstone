# Canonical development-panel handoff

## Current release

Version proposed: `development-panel-v1`. Current status:
`PROVISIONAL_NOT_ACCEPTED`, `dataset_frozen=false`. Publication and software
approval do not establish acceptance, dataset freeze or permission to fit models.
Angelyza accepted the unchanged panel for visualization in her PR26 review;
remaining acceptance confirmations are requested in that discussion.

Canonical paths:

- `data/processed/cleaned_analytical_dataset.csv`
- `data/processed/cleaned_analytical_dataset_lineage.csv`
- `data/processed/cleaned_analytical_dataset_manifest.json`

The manifest records the two CSV hashes under these filenames. The CSV bytes
are unchanged from `data/interim/development_panel_provisional_v1/`.
The original bundle and manifest remain historical artifacts. Original build
provenance is distinct from later integration/release references.

For source reproduction, see `docs/development_panel_reproduction.md`.
For field definitions, see `docs/development_panel_dictionary.md`.
The panel comprises 416 unique 2024–2025 segment-year records, 208 per year.
Quality flags, unavailable observations, published zeros and keyed lineage are
retained. No new imputation or A–D-only panel restriction is applied.

## Consumer contract

PR22 at a8ab014 supports explicit panel, lineage and manifest paths with hash
verification. Its supported release pairs are PROVISIONAL_NOT_ACCEPTED/false
and ACCEPTED/true. The current package uses the former. The latter may be set
only after the applicable acceptance and freeze decisions are recorded.
An accepted-but-unfrozen lifecycle would require an explicitly reviewed reader
contract adjustment; do not falsely mark a dataset frozen to satisfy a reader.

The merged transition reader accepts the canonical filenames and manifest.
Historical/canonical endpoint comparisons produced the same 208 candidate,
156 A–D primary and 193 A–E sensitivity pairs. These are domain-pair counts,
not respondent counts. This reader check does not constitute a new source rebuild.

## Q3 measurement boundaries

Q3 inputs remain separate from Q2 actual-use panel acceptance.

The [2024 official questionnaire](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V18)
uses Q27 for next-twelve-month AI intentions, including Yes, No and unknown.
Application types are asked within Yes; reasons are within No. Only Yes
respondents proceed to the employment and intended-change questions, Q28–Q29.
Reasons and intended changes permit multiple responses, with explicit alternative
unknown/none or relevance choices. Do not stack their substantive categories
as mutually exclusive shares or require their sum to equal 100%.

The [2025 official questionnaire](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V22)
places the corresponding planning item at Q32, employment at Q33 and intended
changes at Q34. Routing again separates non-planners' reasons from planners'
intended changes. These are intentions over the following twelve months,
not realized adoption. Preserve the overall planning denominator rather than
renormalizing it to known Yes/No answers. This scoped comparison does not
establish full questionnaire invariance or a longitudinal respondent panel.

Table-response normalization and original source responses remain distinguishable.
Independent reconciliation of PR22 a8ab014 matched six registry source hashes
and 11,424 exported cells for values, flags, original responses, primary-display
eligibility, expected members and population labels. It does not authenticate
original retrieval vintage or independently certify every normalization label.

## Remaining release steps

Record applicable acceptance and freeze decisions with links; align version,
status, freeze and summary metadata; preserve historical provenance and CSV
bytes; rerun affected consumer checks; obtain independent review of final
changes before integration. No protected temporal evaluation or model fitting
is authorized by this handoff.
