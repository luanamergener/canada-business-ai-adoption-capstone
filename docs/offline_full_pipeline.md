# Run the complete analytical model locally

Open the project root in VS Code, select its `.venv` interpreter, open Run and
Debug and select **Capstone: FULL offline model (choose 2026 labels)**. Press F5.
Alternatively open `run_pipeline.py` and click **Run Python File**. Both launch
`src.main run`; no PowerShell commands need to be typed to execute the workflow.

Dependencies must already be installed before disconnecting from the internet
(`requirements_closure.txt`). The pipeline blocks network connections while it
runs. No downloads or automatic package installation occur.

## First run

The file picker asks for the PRIVATE 2026 scoring labels: either a CSV or a ZIP
containing exactly one scoring CSV with these columns:

`transition_id, geography_code, industry_code, target_year, observed_percent`

Keep that file outside Git and outside the output parent. On the reported
Windows machine, `C:/Users/IAN` itself contains `.git`, so Downloads and the usual
Temp folder are also inside that Git worktree. A separate directory such as
`C:/capstone-private` avoids this. Move the private file using File Explorer;
do not delete or change the unrelated home-directory `.git` entry.

No label values or private file paths are saved in public exports or error logs.
Only aggregate temporal metrics and hashes are exported. The ZIP is read in
memory, never extracted. The file picker selects a path without opening labels.
The data is opened only after predictions are saved and hashed.

## Ordered workflow

1. Check the exact seven accepted development inputs, original model settings,
   unchanged estimator implementation and the fixed 146-segment temporal cohort.
2. Apply the state-aware development preparation and reconstruct the transition
   exports. Compare them exactly with the accepted input CSVs. Preserve unavailable
   cells, quality flags, all 416 candidates and both 156/193 matched populations.
3. Recalculate descriptive statistics; reproduce the separate historical pinned
   findings packet with its original provenance/status intact.
4. Train training-mean, persistence, Linear and Ridge development models using
   the existing regional holdouts, training-only preprocessing and nested tuning.
5. Recalculate full-development adjusted associations and M0–M3 in-sample R².
6. Predict the fixed 2026 cohort with Linear plus the two frozen baselines.
   Save predictions and a hash-bound freeze before opening target labels.
7. Score all 146 segments without dropping rows, clipping or refitting. Export
   pooled, regional and industry metrics and baseline comparisons.
8. Generate actual-use charts, model-evaluation figures and Tableau CSV exports.
   Cached context tables/charts are copied with explicit reuse provenance, or
   regenerated from local raw sources when configured below.
9. Publish the complete fresh run and its file/hash manifest. Failed runs do not
   publish a partial final directory. Existing project results stay unchanged.

This is a local reproduction of a transition already evaluated by the team,
not a new untouched test or a claim of newly established OS isolation or
independent signoff. Historical execution/readiness exceptions are not erased.
The historical model configuration's execution_basis is retained as provenance
of that specification; the new pipeline manifest describes this new execution.
No model or parameter is selected using 2026 scores.

## Input modes and scope

The default `data_mode: "accepted"` starts from the frozen cleaned dataset
already in the repository. It runs preparation checks, transition rebuilding,
all analytical fits, prediction, scoring and exports. It does not claim to have
reacquired or rebuilt original source CSVs.

Set `data_mode: "raw"` and `source_root` to a folder containing `data/raw` to
add a reconstruction from the locally cached 2024/2025 actual-use source CSVs.
The existing audit loader verifies hashes and schemas. Rebuilt panel and lineage
must match the accepted release; a mismatch stops the run, rather than silently
accepting new data. The original acceptance record is never regenerated.

The default `context_mode: "cached"` deliberately reuses the existing Q3/national
context tables and images. These are not inputs to model fitting. Every reused
file is labelled `REUSED_CACHED_CONTEXT` with its hash in the export lineage.
This lets the full model run without possessing the original Q3 raw files.
Set `context_mode: "raw"` and `source_root` to rebuild those displays from the
existing local source adapters. No automatic fallback or download occurs.

The original Week 1 audit utilities, transfer/probe tools and historical notebooks
are not blindly executed: some require raw sources, network, separate runtimes
or private custody operations. This entry point integrates the current analytical
workflow using their established preparation/model/statistical components.

## Configuration

Tracked defaults: `config/offline_pipeline.json`. For local input locations,
copy it to `config/offline_pipeline.local.json`, which Git ignores. The root
launcher uses that local file when present. Set `private_labels` to an absolute
CSV/ZIP path to avoid selecting it each run. Relative paths are resolved from the
project root, not the location of the configuration file.

`mode: "full"` requires labels. `mode: "predict-only"` deliberately omits scoring
and reports `COMPLETED_PREDICTION_ONLY`; it never claims evaluated accuracy.
`render_figures: false` still writes all analytical tables and Tableau data.

The original synthetic-demo, verify-development and verify-closure commands
remain available. The new entry point is also usable as:

```text
python -m src.main run --config config/offline_pipeline.local.json
python -m src.main run --config config/offline_pipeline.local.json --check
```

`--check` fits no model, opens no private outcomes and creates no run directory.

## Outputs

Default parent: `../capstone-runs` beside the project, with a new timestamp and
random suffix per execution. Each complete run contains:

| Folder | Contents |
| --- | --- |
| figures | Actual-use and temporal charts; clearly recorded Q3 cached images |
| tables | Descriptive statistics, adjusted associations, nested R² and Tableau CSVs |
| model_results/development | Complete newly fitted development model exports |
| model_results/temporal_2026 | Newly reproduced predictions, aggregate metrics and comparisons |
| validation | Reconstruction evidence, prediction freeze, scoring receipt, export lineage and pipeline manifest |

Point Tableau to the tables in the desired completed run. The Python workflow
does not modify the Tableau workbook, publish a dashboard or overwrite recorded
repository results. Dataset and model packages keep their necessary structures.

## Validation

`tests/test_offline_pipeline.py` exercises the complete workflow with the actual
accepted development release and INVENTED 2026 outcomes. It checks reproduction
of the 438 existing predictions, ordering before private-label access, no model
creation after outcomes, immutable inputs/results, nested fit, annual eligibility,
output hashes, offline networking and CSV/ZIP rejection cases. It is not an
independent verification of real 2026 label values. Raw adapters need the local
raw files for an original-source execution; no such files are included here.

The saved-only closure verifier deliberately excludes this new execution suite:
it refits development data and must not be labelled a no-refit review. A dedicated
offline-pipeline CI workflow runs it separately. The ordinary full unittest
discovery includes both sets of tests.
