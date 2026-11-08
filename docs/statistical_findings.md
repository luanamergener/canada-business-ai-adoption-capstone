# Reproducing the provisional statistical interpretation

This follow-up consumes existing summaries; it does not replace Angel's descriptive module, Luana's transitions, or Carlos's panel. The two generated artifacts serve different uses: the CSV is a machine-readable claim/provenance layer, and the Markdown is a reusable report interpretation. No observation-level data are vendored.

## Offline inputs and trust boundary

`config/statistical_findings_sources.json` records nine exact small files (33,242 bytes combined): six descriptive CSVs, value accounting and validation metadata from PR #20 at `f2bea677ec640902d4bc98551f86c778e0342bd2`, and the matched-summary CSV from PR #18 at `161975d25b220e3142aa6e77cabe1aae6870376f`. Their original bytes are tracked under `data/reference/statistical_findings/`. Original paths, SHA-256 and Git blob IDs remain in the manifest. This deliberately small snapshot avoids requiring network access, untracked private files, upstream feature-branch merges, or copying an analytical dataset.

The PR #9 population/lineage definitions at `5b7cd0024035b6191c014e511932f79216e6dbf4` and upstream methodological documents are recorded as reference metadata, not runtime inputs. They are not copied or re-audited. All selected data concern Q2 2024–2025. The full observation panel, raw sources, Git history exports, restricted labels and 2026 outcomes are not inputs.

The reviewed manifest is a version-control trust anchor. Checksums establish identity with the supplied reviewed bytes and the recorded Git blob; they do not independently authenticate Statistics Canada retrieval/vintage, prevent coordinated edits to code and manifest, or establish OS/network isolation. Source PR approval, dataset freeze and modeling authorization are distinct. To adopt new inputs, review the source commit, population contract, hashes and affected findings explicitly; never silently refresh a checksum.

PR #20's validation JSON records the CRLF representation of its two input CSVs. PR #9's canonical GitHub bytes use LF. Both pairs of hashes and this distinction are retained in the consumer manifest/report. The copied PR #20 evidence is historical and unchanged, not rewritten to imply a new execution. The consumer pins each summary's actual bytes rather than treating those historical panel hashes as acceptance of an arbitrary file.

## Commands

Python 3.10+ and the standard library suffice. From the repository root:

```text
python -B -m src.statistical_findings
python -B -m src.statistical_findings --check
python -B -m unittest discover -s tests -p test_statistical_findings.py -v
```

To reproduce the two outputs in a separate destination, pass `--output-root PATH`. No source files are written. No packages, source archives, environment variables or GitHub credentials are required. Source validation completes before output generation; malformed or changed sources block the run. `--check` compares exact output bytes without writing. It exits nonzero for stale/missing outputs. Existing files at the two owned output paths are regenerated only by a normal run.

## Selection and validation

- Annual grain is survey cycle × optional industry/geography × quality regime. Candidate denominators are 208 overall, 13 per industry and 16 per geography. Values include unweighted mean, median, between-segment SD and quartiles; SD is not survey standard error.
- Matched grain is transition × dimension × category × quality regime. Only 2024→2025 is accepted. Primary eligibility requires A–D at both endpoints; A–E sensitivity contains the primary sample. Candidate denominators are 208 overall, 13 per industry and 16 per geography.
- Checks enforce reviewed source versions/paths/bytes, required columns, keys, complete category grids, permitted years/samples, counts, denominators, missing-value semantics and basic internal population accounting. They do not recalculate upstream statistics, eligibility or lineage, repeat source audits, or establish independent scientific acceptance of every upstream calculation.
- F01 selects manufacturing and health; F02 Ontario and Saskatchewan; F03 overall primary; F04 overall and Saskatchewan primary/sensitivity; F05 annual primary means and matched primary change. The explicit selectors require usable evidence in the verified summaries. Manufacturing and health illustrate positive matched changes with different eligible geographic samples; Ontario and Saskatchewan illustrate contrasting regional patterns, and Saskatchewan also illustrates quality-regime sensitivity. These are non-exhaustive illustrative comparisons, not a comprehensive ranking, representative selection, formally preregistered procedure or causal explanation. The selectors remain unchanged. A candidate missing usable selected evidence is excluded in full and its reason is recorded in the report; no replacement is invented.
- Each evidence row holds one metric from one source row. Multiple rows belong to one finding. Full source values are preserved; report display normally uses one decimal. A nonzero mean change that would round to zero is described as a near-zero mean change, retaining its original source value in parentheses and in the evidence table. For Saskatchewan's primary sample this preserves -0.014 percentage points, without claiming no change or statistical significance. Source digits establish traceability, not additional statistical precision. No new model, regression, p-value, confidence interval, precision weight or fitted comparison is produced.
- Counts and regimes overlap. Do not sum sample counts across evidence rows or join the findings table one-to-many into segment facts in Tableau. Use it as a filtered explanation/provenance table; use the original summaries for quantitative views.

## Dependencies and academic use

PRs #9, #18 and #20 are separately versioned contributions, not assumed integrated. The snapshots permit provisional work before integration. The accepted dataset freeze, coordinated transition-module pin update and official output refresh remain upstream/team decisions. Numerical findings must be checked against any accepted replacement snapshot before final publication. No freeze is authorized by these artifacts.

The interpretation supports proposal Objectives 1 and 2 and report sections 7 and 11. It supplies evidence for later decision synthesis, but it does not replace Objective 4's separate conditional Q3 profiles or justify intervention from low adoption alone. Measurement definitions and constraints follow the submitted proposal, pp. 3–7. Results, discussion and limitations follow the functions identified in the final-report template, pp. 10–12; no academic references are invented.

O1.4 adjusted aggregate associations remain deferred. A later task may consume an authorized Core + Linear development artifact, accepted data, reviewed preprocessing/coding and estimable contrasts with diagnostics. It must not fit another model here, turn marginal averages into adjusted effects, average LORO coefficients into one regional association, or inspect temporal-test outcomes.

## Local validation record — November 2, 2026

Base commit: `ea48cb7310ef983e3baca8e7f329a0738757464b`. Execution used the existing bundled CPython 3.12.14; no dependencies were installed.

| Executed command | Observed result |
| --- | --- |
| `python -B -m unittest discover -s tests -p test_statistical_findings.py -v` | 23 passed, no failures or skips |
| `python -B -m unittest discover -s tests -p test_data_quality.py -v` | 23 passed, no failures or skips |
| `python -B -m unittest discover -s tests -p test_transition_dataset.py -v` | 8 passed, one external-source integration test skipped, no failures |
| `python -B -m src.statistical_findings` | Five candidates, 86 evidence rows, no exclusions |
| `python -B -m src.statistical_findings --check` | Both output files match generated bytes |
| `python -I -B src/statistical_findings.py --check` in a fresh staged-component checkout | Passed without `.git`, private source directories or site-package imports |
| Focused findings suite in that fresh checkout | 23 passed; CLI generated outputs in a separate empty destination and verified `--check` |

The fresh checkout contained only this contribution and the existing empty `src/__init__.py`; it did not copy outcome-bearing repository outputs or require the upstream commits locally. Repeated generation produced identical CSV/Markdown bytes. Staged snapshot SHA-256 values matched all nine manifest pins. AST syntax, whitespace and credential/absolute-path scans passed. No upstream module or analytical output was modified relative to the base.

The first focused test attempt encountered sandbox TEMP-directory permission errors. Test fixtures now use self-cleaning temporary directories inside their checkout; subsequent focused and clean-checkout runs passed. Existing regression tests used a writable temporary root, with external-source variables absent so the source integration test was explicitly skipped. These results are local execution evidence, not GitHub CI results or a rerun of the full project pipeline.
