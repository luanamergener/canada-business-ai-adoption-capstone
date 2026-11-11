# Core handoff output layout

The complete 13-file core handoff now lives in
`outputs/model_results/core_handoff`. Its internal `model_package` and
`runtime_bundle/model_package` directories are required by the package loader
and runtime integrity checks. Those relative paths are preserved; this is not
a flat collection of independent CSVs. This removes `outputs/core` without
breaking the transfer bundle or mixing its two model-package copies.

Every saved file, including historical manifests and embedded Python modules,
is unchanged. Its original and new path and SHA-256 are recorded in
`data/reference/output_layout/core_migration.json`. The original preparation
source is preserved separately because the historical core manifest pins it.
Current preparation/runtime defaults use the new location. Fresh preparation
still records its current implementation hash; the historical source hash is
never represented as a new preparation execution.

The standalone loader and isolation probe are unchanged. No model-selection
permission, runtime policy or readiness status changes. Moving a transfer bundle
does not establish isolation. No raw sources, private labels, preparation run,
model fit or scoring are needed for this layout migration. Historical validation
reports and commit-specific paths remain historical records. Current commands
are updated in the methodology, runtime protocol and temporal handoff guide.

The model_results/development, temporal_2026 and synthetic directories are
separate and unchanged by this migration.
