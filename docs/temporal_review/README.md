# PR #28 metadata-only reconciliation and assigned responsibilities

## What the archived evidence establishes

The target-free file SHA-256 is
`60768a051d082b26ba3046908dbfc5d17aa708e8950a71e3485e27a4285c615a`,
matching the feature-bound draft previously published on PR #28. The supplied
historical metadata contains 208 candidate regional–industry domains:

| Stage | Domains |
| --- | ---: |
| 2025 endpoint eligible under primary A–D rule | 167 |
| Also eligible at the 2026 endpoint | 146 |
| Excluded from those 167 because of 2026 eligibility | 21 |
| Already ineligible at the 2025 endpoint | 41 |

The 21 additional exclusions consist of **11 numeric E-quality 2026 estimates**
and **10 F-quality 2026 estimates without a published numeric value**. E is
outside the primary A–D rule; F denotes unreliability, not confidentiality
suppression. No exclusions in this 21-row subset are due to an absent source row.
The retained 2026 metadata flags are A:36, B:37, C:40, D:33 (total 146).

The distinction matters: 62 domains in total are outside the primary temporal
sample, but Carlos's question concerns only the 21 lost from the 167 eligible
2025 endpoints. The 41 already ineligible 2025 domains are not additional losses
from that 167-row group.

## Exact ID mapping and evidence files

`evidence/temporal_id_mapping_METADATA_ONLY.csv` lists all 167 eligible 2025
IDs, their endpoint metadata and source coordinates, and whether each belongs
to the 146-row feature package. `evidence/temporal_21_exclusions_METADATA_ONLY.csv`
lists the 21 excluded IDs with their quality flags and human-readable reasons.
`evidence/temporal_metadata_reconciliation.json` records counts and input/output
hashes. Neither CSV includes adoption percentages or prediction errors.

The audit recomputed primary eligibility from endpoint presence, numeric-
availability indicators and A–D quality flags; it checked complete canonical
keys, unique IDs, exact feature membership and recorded exclusion reasons. It
verified the metadata and feature bytes against the supplied historical core
and package manifests. It never read raw 2026 sources or private labels.

This is an **archived-metadata reconciliation**, not an independent custodian
attestation, original-source authentication, readiness signoff or freeze
approval. Carlos must confirm that his actual current private label package
uses these exact IDs, eligibility rules and source mappings. No numeric label
values need to be shared to provide that confirmation.

The current assigned responsibilities are in `assigned_roles.json`. Those
assignments are not evidence that custody transfer, runtime configuration or
readiness verification has happened. They do not amend W1-02 or sign for anyone.

## Next records needed to authorize execution

All preparatory calculations and evidence above are supplied. The remaining
records require actual facts or decisions:

1. Carlos's metadata-only confirmation linking this mapping to his current
   private label package and independently retained label manifest; no values.
2. The actual model-runtime identity, access boundaries and private handoff
   arrangement, verified through the applicable W1-02 checks. Fernando records
   the independent readiness finding; code tests are not a substitute.
3. Four explicit member freeze decisions referencing the same exact packet
   digest, code/model/feature scope and applicable execution arrangement.
4. Independently approved phase-specific execution-record digests, private
   prediction/label handoff and one-time scoring receipt under the agreed roles.

No person should mark these completed without the underlying evidence. The
published freeze draft can remain unchanged; link this metadata evidence and
later reviewer decisions to it. If frozen code, features, models or membership
change, regenerate and review a new packet instead of retaining old approvals.

## Reproduce locally without outcome access

From capstone-temporal-preparation, after copying these additive files:

```powershell
python scripts/reconcile_temporal_metadata.py --root . --output outputs/validation/temporal_metadata_review
```

Use a fresh output directory. The script reads only four explicit metadata/
target-free files under outputs/core. It rejects unexpected columns in the
eligibility CSV, so numeric outcome columns cannot silently enter this audit.
It records the actual files it read. It does not scan raw inputs or labels.

Four mutation checks were exercised locally: changed eligibility, missing ID,
duplicate ID and incorrect ID mapping were rejected. The supplied valid archive
reconciled. Re-run the script on your current PR #28 checkout to establish the
local file agreement; do not claim this archive review certifies a newer source
revision automatically.
