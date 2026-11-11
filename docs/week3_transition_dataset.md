# Week 3: development transitions and initial changes

Luana's contribution consumes Carlos's explicit development-panel CSV, keyed
lineage CSV and manifest. It constructs only Q2 actual-use pairs for 2024→2025.
It does not import preprocessing code, re-audit the original sources, open a
2026 observation file, construct a 2025→2026 pair, or fit/score a model.

## Input and review contract

- Supply all five input paths explicitly. No directory search or latest-version
  selection occurs. The panel's 416 candidate rows must have unique
  `GEO × NAICS × Year` keys and preserve the full 13 × 16 grid in each year.
- `GEO` and `NAICS` remain strings; composite codes such as `31-33` are preserved.
  The `PANEL_TO_TRANSITION` mapping centralizes the two internal key names.
- Validate the manifest scope, source identities and CSV fingerprints; hash and
  parse the same bytes. Preserve the input `status` and `dataset_frozen` fields
  in the transition manifest. A frozen input is not acceptance of these outputs.
- Check the handoff's schema, finite percentages, quality/state/presence rules,
  one-to-one lineage keys and cross-file consistency. Current Q2 source status,
  DGUID, labels, unit, scalar and source fingerprint must agree with the panel.
  These are interface safeguards, not another source audit or independent review.
- Original VALUE symbols are checked separately from STATUS flags using the
  reviewed Q2 contract. For STATUS `F`, both an empty original VALUE and `..` are
  permitted and remain `quality_unpublished`; neither becomes zero or an
  available estimate. The letter `F` is not substituted as the original VALUE.
- Lineage columns are matched by their exact fourteen names, irrespective of
  column order, as permitted by the producer. Missing, extra or duplicate columns
  are rejected. The panel and model-export ordered contracts are unchanged.
- Names come from this bundle's keyed lineage: `original_geography` is checked
  against the canonical geography name; the terminal industry code is removed
  from `original_industry` after checking it. Conflicting industry labels stop
  processing for review; they are not automatically harmonized.
- The current provisional handoff uses the seven-column panel and fourteen-column
  lineage contracts. Explicit future paths can point at
  `data/processed/cleaned_analytical_dataset.csv`; a changed schema or manifest
  contract requires a reviewed adapter change, not a silent fallback.

## Pair rules and comparisons

Keep all 208 candidates in `transition_pairs.csv`. Join by codes and use exactly
`core:{geography_code}:{industry_code}:2024:2025` for `transition_id`.
Compute eligibility once from the panel: primary A–D at both endpoints;
sensitivity A–E at both endpoints, including the primary sample. Preserve
`predictor_only_ineligible`, `target_only_ineligible`, `both_ineligible` and the
empty reason for primary-eligible pairs. Reasons refer to **primary** eligibility.
Keep flags, availability, value states, source presence and source references
for both endpoints. Valid published zeros remain numeric; no missing estimate
is imputed, clipped or reconstructed.

Calculate `adoption_change_pp = next_q2_adoption_percent - prior_q2_adoption_percent`
with decimal arithmetic only when both endpoints are numeric. Directions are
`increase`, `decrease`, `no_change` and `not_comparable`. There is no stability or
significance threshold. `no_change` means equal published estimates, which may
be rounded. `zero_to_zero` identifies published 0%→0% pairs separately.

Reconcile every legacy eligibility field for all 208 IDs with
`outputs/tables/transition_eligibility_preliminary.csv`. Reconcile all 156 primary
IDs and endpoint values with `outputs/model_results/core_handoff/model_package/development.csv`.
Compare percentages numerically: `0` equals `0.0`. Row order is irrelevant.
Reference mismatches stop publication and are never fixed by forcing counts.
These are **pipeline consistency checks**, not independent validation: both
earlier paths and the panel builder reuse extraction logic. Fernando's separate
preprocessing/sample review and the team's freeze remain outstanding decisions.

## Deliverables

Publish a new directory, preferably under `data/interim/`, containing:

| File | Content |
| --- | --- |
| `transition_pairs.csv` | All 208 pairs, two estimates, changes, quality masks and source references |
| `change_summary.csv` | 60 overall/geography/industry rows: primary and sensitivity summaries |
| `development.csv` | Primary sample with the existing seven-column model contract |
| `sensitivity_development.csv` | A–E sample with the same column contract |
| `transition_findings.md` | Short preliminary findings and interpretation limits |
| `transition_manifest.json` | Input/output/module hashes, inherited status, counts, checks and pending review |

Each summary reports candidate denominator, paired n, means for the same paired
endpoints, mean and median percentage-point changes, direction counts and
zero-to-zero counts. `n < 5` is a documented descriptive review flag; no sample
size implies statistical validity. Empty groups retain n=0 and blank statistics.
Unweighted segment means are not national business-adoption estimates. Graphics
and broader EDA remain with Angelyza and Fernando.

Only the three mean columns in `change_summary.csv` are rounded on export to
three decimal places using `ROUND_HALF_UP`; rounded negative zero is written as
`0.000`. Internal decimal calculations, medians, individual paired estimates and
changes, and both model exports retain their precision. Rounding is presentation,
not an additional measurement-precision or significance claim. Independently
rounded means may differ by 0.001 when recomputing their displayed difference.

The model exports contain exactly:
`transition_id, geography_code, industry_code, predictor_year, target_year, prior_q2_adoption_percent, next_q2_adoption_percent`.
The predictor allowlist is only geography, industry and prior Q2 adoption.
Changes, target information and eligibility metadata are not predictors. No full
historical model-package loader is called because it also requests later-year
files. The new exports are provisional development inputs; replacing the
historical package as the official Week 4 input requires freeze and team agreement.

## Execution from the shared repository

Python 3.10+; the new route uses only the standard library. Example for the
reviewed provisional handoff:

```bash
python -B -m src.transition_dataset \
  --panel data/interim/development_panel_provisional_v1/development_panel.csv \
  --lineage data/interim/development_panel_provisional_v1/source_lineage.csv \
  --panel-manifest data/interim/development_panel_provisional_v1/manifest.json \
  --eligibility-reference outputs/tables/transition_eligibility_preliminary.csv \
  --model-reference outputs/model_results/core_handoff/model_package/development.csv \
  --output-root data/interim/week3_transitions_provisional_v4
```

The destination must not exist. All checks finish before writing; the complete
bundle is staged beside the destination, its manifest is written last, and the
directory is renamed into place. A write failure removes the stage. Existing
outputs and historical packages are never overwritten. Use a fresh versioned
destination for a repeat or frozen-input run.

The current local results are v4; if that directory is already present, supply a new
destination. The three input paths still use Carlos's **panel v1**, which is a
separate version from this task's transition outputs. For the freeze, preserve
the reviewed manifest configuration/scope and filename-keyed fingerprints, or
coordinate an explicit adapter change. Writing to `processed` or `model_package`
remains blocked in this provisional task; selecting and publishing a frozen
official model input is a separate integration step.

The legacy source-facing entry point and functions remain unchanged. The CLI
still supports `--source-root` and `--audit-src-dir` for that historical route;
it is separate from the Week 3 panel route.

## Carlos's pinned dependency

The original historical builder used transition SHA-256
`48093a71cb57b9000a634124b7a5527ff70021c7d7a5465ce937adcb21494dda`.
Carlos has since adopted merged PR #18 snapshot
`62ae3f8019077c5de4001159c13eedd9b5e9d32c`, with transition SHA-256
`581117e5f0e5b6b24c7b62684b63fae5eb24f4f534ce7cb0b2206f2c0df20467`.
The two local reader fixes require a follow-up PR because #18 is already merged.
They preserve all source-extraction functions/constants, and the builder can keep
using its existing immutable snapshot. A newer consumer does not automatically
require a newer producer pin. If adopting another dependency snapshot, coordinate
the exact commit/hash and verify identical rebuilt panel and lineage CSVs.
Manifest provenance may differ. This contribution changes no build configuration.

The tests compare the AST of every legacy function except CLI `main`, and its
shared constants, with the reviewed baseline. This protects implementation
compatibility but does not bypass the builder's fingerprint check.

## Testing

```bash
python -B -m unittest discover -s tests -p 'test*transition*.py' -v
```

Synthetic tests need no source archive. For real-bundle reconciliation and AST
checks, set `DAMO_WEEK3_BUNDLE_ROOT` to the reviewed three-file input directory and
`DAMO_WEEK3_BASELINE_ROOT` to a dedicated directory containing only the reviewed
`transition_dataset.py`, `transition_eligibility_preliminary.csv`, `development.csv`
and `core_model_data.py`. The model validator is used only for development rows;
its package loader is not invoked. To run the retained legacy source integration
test, additionally supply `DAMO_SOURCE_ROOT` and `DAMO_AUDIT_SRC` as documented
by that test. Optional tests are explicitly skipped when inputs are not supplied.

Matching hashes prove byte consistency with supplied inputs, not source
authenticity, independent scientific validation or dataset acceptance.
