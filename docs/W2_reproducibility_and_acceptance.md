# Week 2 — Reproduction guide and acceptance record

**Project:** DAMO 699 Group 3. **Status:** Local preparation complete for the scoped 2024–2025 analysis; scientific/team acceptance pending.

## Structure and dependencies

This local staging root uses the repository's existing `src/`, `notebooks/`, `docs/`, `outputs/figures/`, `outputs/tables/` and `outputs/validation/` conventions. It is not a proposed `contributions/` directory. Forty unchanged Group 3 Week 1 files provide the immutable base from Draft PR #1, commit `00d33243084edf01fd1fd41cb48b34aa76120813`. A separate local W3 preparation set is excluded from this Week 2 inventory. Only files listed in `outputs/validation/week2/new_file_inventory.csv` are new Week 2 candidates. The existing README and teammates' files have not been edited.

The Python version exercised is 3.12.7. `src/requirements_week2.txt` includes the unchanged Week 1 requirements and Pillow 10.4.0 for PNG verification: pandas 2.2.2, NumPy 1.26.4, Matplotlib 3.9.2, IPython 8.27.0, nbformat 5.10.4; nbclient 0.8.0 is inherited but not needed by the sequential executor. Dependencies were already available; this is not a fresh-environment installation test. Angelyza's Week 3 environment review remains separate.

Required external inputs, not distributed:

1. `data_cleaned/predictive_development_2024_2025.csv` from the authorized original archive; SHA-256 `aa45e26e4bdf5262cbc1f938787758e48eb680312878f28d5259872265bb532b`.
2. `data_raw/33100825_MetaData.csv` and `data_raw/33101004_MetaData.csv` for industry labels only; their hashes are recorded in `outputs/validation/week2/input_provenance.json`.
3. The inherited Week 1 `src/selection_workflow.py` and its configuration, reused unchanged for validation functions. The Week 2 workflow never invokes Week 1 `load_inputs()`.

The parser accepts a fixed development filename and fixed 11-column projection before opening it. It checks the frozen input hash, requires predictor year 2024/target year 2025, 208 unique GEO × NAICS keys and consistent quality/numeric flags. No temporal-test, combined-panel, raw survey-value, model-result or outcome file is parsed. The current scoped source-preservation check fingerprints only the permitted development input and two label metadata files. This workflow boundary is procedural, not operating-system isolation or evidence that the original archive was historically unseen.

## Reproduce

From this staging/repository root, using an authorized local archive path:

```bash
export DAMO699_SOURCE_ARCHIVE='/absolute/path/to/authorized/capstone-analysis'
export MPLCONFIGDIR=/private/tmp/damo-week2-mpl
export IPYTHONDIR=/private/tmp/damo-week2-ipython
/opt/anaconda3/bin/python src/week2_workflow.py
/opt/anaconda3/bin/python src/run_week2_notebooks.py
/opt/anaconda3/bin/python src/test_week2.py
/opt/anaconda3/bin/python src/validate_week2_release.py
```

A compatible Python interpreter can replace the tested absolute executable. To intentionally rebuild notebook source from the documented template, run `src/run_week2_notebooks.py --build`; ordinary execution preserves notebook markdown/source edits. Each notebook executes in a separate fresh IPython process and saves actual captured table/image outputs. Seven code cells in total executed without errors. A socket-backed Jupyter kernel/frontend launch was not tested in this run and is not claimed. Interactive notebook users must set the source environment variable before executing cells.

Tables and PNG/SVG figures are deterministic under the tested runtime. Execution logs retain actual run timestamps and are deliberately separate from the new-file inventory. The inventory hashes every new deliverable except itself; after any edit/rerun, rerun the release validator to refresh the inventory. The inventory is a review snapshot, not an assertion that run logs will never change. Raw inputs remain external; no credentials or raw copies are needed. The validator also uses Python standard-library modules and Pillow; no predictive-model library is imported by the new analysis.

## Numerical and output validation

`test_week2.py` exercises 18 tests: pre-parser rejection of forbidden filenames/projections; wrong years, duplicate keys, unknown quality, unreliable numeric values and out-of-range rates; 13/16/208 denominators; nested A–C/A–D/A–E rules; reconciliation with Week 1; numeric-zero preservation; missing-outcome counts; exhaustive quality partitions; matched-change arithmetic; composition shares and total variation including synthetic boundary cases; saved figure/table agreement; the three permitted source fingerprints; and empty-sample behavior.

The release validator additionally checks notebook format/execution, all new Markdown/notebook relative links, embedded outputs, figure dimensions, code syntax, deterministic analytical reruns, unchanged inherited files and the exact proposed inventory. Its saved records distinguish local machine checks from independent peer review. Figure layout has also been visually inspected.

## Acceptance matrix

| Criterion | Local status | Evidence / remaining requirement |
| --- | --- | --- |
| W2-03: 16 industry categories, harmonized codes | Complete for 2024–2025 | Two metadata mappings match; 16 codes present; `industry_eda_summary.csv` |
| W2-03: documented measure, units and denominators | Complete locally | Notebook methods; inherited Week 1 definitions; 13 domains/industry; no national weighting |
| W2-03: missingness, quality and exclusions visible | Complete locally | Nine status counts, annual coverage, paired counts; Figure W2-03 |
| W2-03: executable notebook, figure and descriptive statistics | Complete locally | Executed notebook, PNG/SVG, annual and matched tables |
| W2-03: all project years if interpreted as including 2026 | Gated / outside authorized scope | No 2026 values accessed; await protocol-approved stage and team scope decision |
| W2-04: retained vs excluded observable distributions | Complete locally | Means, medians, quartiles/ranges and separate observed/unknown counts |
| W2-04: geography and industry selection sensitivity | Complete locally | Three prespecified rules, 87 category rows, six composition distances |
| W2-04: unknown outcomes explicit, none fabricated | Complete locally | Nine unknown 2025 outcomes; status breakdown; no imputation |
| Claims linked to evidence, caveats and decision relevance | Complete within the scoped scope | Two scoped findings documents and figures; no full team EDA narrative or policy matrix |
| Reconciliation with current US-01/US-02 | Verified locally against PR #6 | Exact flags, masks and primary development values agree; peer acceptance pending |
| Figure standards / report integration | Partial | Canonical paths; traceability mapping proposed; Luana review and template agreement pending |
| Independent peer review | Pending Angelyza Antonio | Reproduce, inspect definitions, exclusions and interpretations; record review and responses |
| Published artifact and Taiga evidence/status | Not performed; approval required | No new branch commit/push/PR or Taiga modification in this work |
| Sprint Definition of Done / acceptance | Not satisfied | Requires above integration, independent review and authorized evidence publication |

## Release restrictions

No 2026 test or predictive model is executed. No claim of future performance, final survey representativeness, causal effects or team approval is made. Do not close W1/W2 stories on the strength of local tests alone. Review pending original retrieval/vintage information and the latest shared schema before treating these results as final report findings.

## Output field definitions

| Field / family | Definition and denominator |
| --- | --- |
| `candidate_domains`, `candidate_pairs`, `candidate_n` | Structural domain/pair counts under the explicitly named year, industry or geography; not firms |
| `numeric_n`, `unknown_n` | Cycle-specific numeric / nonnumeric outcomes out of 13 industry domains |
| `AD_n`, `E_n`, `quality_*_n` | Cycle-specific counts by quality; `quality_*_n` partitions all 13 candidates |
| `matched_AD_n`, `retained_n`, `excluded_n`, `retention_pct` | Paired quality-rule selection counts; percent = retained / candidates × 100 |
| `observed_n` | Numeric values entering the summary: annual A–D domains in the industry table; available targets within the named retained/excluded group in sensitivity tables |
| `group_n`, `unknown_2025_n` | All domains in the named group / those with no publishable 2025 numeric value; observed + unknown = group count |
| `mean_pct`, `median_pct`, `q25_pct`, `q75_pct`, `min_pct`, `max_pct` | Unweighted distribution of observed domain percentages; quartiles use pandas linear interpolation |
| `mean_2024_pct`, `mean_2025_pct`, `median_2024_pct`, `median_2025_pct` | Same retained domains in both cycles; raw scale 0–100 |
| `mean_change_pp`, `median_change_pp` | Mean/median of per-domain 2025 minus 2024 rate differences, in percentage points |
| `regime`, `dimension`, `code`, `label` | Prespecified A–C/A–D/A–E rule and geography/industry category; broad source labels are preserved |
| `expected_candidate_n` | Structural denominator: 16 industries per geography or 13 geographies per industry |
| `candidate_share`, `selected_share`, `representation_ratio` | Candidate count / 208; selected category count / all retained; ratio of those shares |
| `domains_n`, `observed_2025_n`, `target_quality` | Quality composition within the named regime/group; counts are not additional independent samples |
| `total_variation` | Half the sum of absolute selected-minus-candidate category shares; composition distance only |

## Visualization integration update

The notebooks generate the report and presentation variants using `src/visualization_workflow.py`. Original figures remain preserved. See [visualization review](visualization_audit.md) and [input reconciliation](W2_input_reconciliation.md). Results remain provisional. Local reconciliation against PR #6, commit `8d6ca252799ccb57125ce8924ecc12a1538bec8c`, is complete: candidate keys, endpoint quality flags, selection masks and primary development values agree. Earlier incomplete-handoff statements describe the historical preparation stage; independent peer acceptance and final report integration remain pending.

## Current local validation scope

The integrated release has 52 candidate files, including the inventory. Eighteen W2 tests pass; the added calculation-only test ensures notebook execution does not regenerate legacy figures. The source-preservation test now hashes only the development CSV and two metadata files. Twelve integrated exports reproduce byte-for-byte and 154 plotted records match backing tables. The two unused optional coverage slides account for the difference from the earlier 172-record/eight-design review. Notebook-embedded report PNGs match the current exports byte-for-byte. No clean-environment installation or independent acceptance is claimed.

## Updated dependency evidence — October 26, 2026

[PR #6 reconciliation](W2_input_reconciliation.md) now verifies all 208 candidate keys, exact quality flags, 132/156/193 eligibility masks and all 156 primary development values. Earlier handoff-pending statements describe the prior review stage; they are superseded by this dated result. Independent review, retrieval/vintage limitations and operational model-runtime isolation remain pending. The W2 package is ready for provisional publication approval, not final acceptance. Draft visual standards have been assessed without automatically redrawing figures.
