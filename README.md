# Predictive Analytics of AI Adoption Across Canadian Business Segments

**DAMO-699-2 Capstone Project | Group 3 | Master of Data Analytics**  
**University of Niagara Falls**

## Project overview

This project examines how reported artificial intelligence use differs across Canadian provinces and territories, industries, and years. It also evaluates whether earlier aggregate information can predict adoption in a later comparable survey cycle more accurately than simple benchmarks.

The main outcome is the **percentage of businesses or organizations reporting AI use to produce goods or deliver services during the previous 12 months**, as published by Statistics Canada. This measure is distinct from plans to use AI in the following 12 months.

The project aims to support provincial policymakers and economic development organizations in prioritizing readiness assessments, training assessments, and further investigation. Industry associations and workforce organizations are secondary audiences. Low adoption alone does not establish a need for intervention.

## Research question and objectives

**Research question:** To what extent do prior AI use, industry, and province or territory account for variation in subsequent aggregate adoption rates, and how accurately can they predict a later comparable cycle?

The project has four objectives:

1. Describe adoption gaps and changes across comparable regional industry segments.
2. Audit data coverage, published quality, denominators, and predictor availability.
3. Compare simple benchmarks with parsimonious predictive models.
4. Examine separate conditional profiles of barriers and planned changes, and translate supported findings into decision guidance.

## Scope and unit of analysis

| Item | Definition |
| --- | --- |
| Unit of analysis | Province or territory × industry × year |
| Geography | 13 Canadian provinces and territories |
| Industries | 16 CSBC industry categories |
| Study years | 2024, 2025, and 2026 |
| Primary outcome | Q2 reported AI use during the previous 12 months |
| Development transition | 2024 information → Q2 2025 adoption |
| Temporal test transition | 2025 information → Q2 2026 adoption |

The proposed panel contains **624 candidate segment-year keys**. This is a structural count, not the final modeling sample. Usable observations differ by analysis because of missing values, suppression, quality restrictions, and temporal eligibility.

These observations are published aggregate estimates. They are not individual businesses or survey respondents. Canada-wide totals and marginal categories such as business size, age, and urban/rural location are not treated as additional independent regional industry observations.

## Project status

The following status is recorded in the project proposal and should be updated as reviewed work is added to this repository.

| Component | Status documented in the proposal |
| --- | --- |
| Source audit and preliminary feasibility work | Completed at the proposal stage |
| Preliminary development comparisons | Completed; distinct from final capstone results |
| Core predictive architecture | Finalized: prior Q2 use, region, and industry |
| Regression challenger | Linear regression, frozen for temporal evaluation |
| Primary predictive benchmark | Persistence: predict the previous adoption rate |
| Final EDA, interpretation, and dashboard | Proposed work |
| 2026 temporal performance evaluation | Unscored at the proposal stage |

The 2026 regional industry outcomes were loaded for export and availability/quality audits, and published national summaries were known. According to the proposal, 2026 target relationships, prediction errors, and performance were not used to choose features, models, parameters, or thresholds. The test is therefore described as **unscored**, rather than entirely unseen.

Final temporal results and recommendations will be documented after evaluation. Improved prediction is not assumed.

## Data sources

The proposal documents an audit of 17 Statistics Canada tables. The four AI survey families come from the **Canadian Survey on Business Conditions (CSBC)**. Business counts and economic indicators have separate definitions and analytical roles.

| Data family | 2024 | 2025 | 2026 |
| --- | --- | --- | --- |
| Actual AI use, Q2 | [33-10-0825-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501) | [33-10-1004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401) | [33-10-1167-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310116701) |
| Planned AI use, Q3 | [33-10-0878-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310087801) | [33-10-1045-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310104501) | [33-10-1207-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310120701) |
| Reasons for not planning AI use, Q3 | [33-10-0879-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310087901) | [33-10-1046-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310104601) | [33-10-1208-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310120801) |
| Changes planned when using AI, Q3 | [33-10-0881-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310088101) | [33-10-1048-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310104801) | [33-10-1210-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310121001) |
| Canadian Business Counts, with employees, June | [33-10-0761-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310076101) | [33-10-1014-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310101401) | [33-10-1174-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117401) |

Additional contextual sources:

- [GDP at basic prices by industry, provinces and territories — 36-10-0711-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610071101)
- [Labour productivity and related measures by province, territory, and industry — 36-10-0713-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610071301)

Download dates, file versions, source metadata, and release decisions should accompany the analytical datasets. Published tables can be revised, so reproducing the study requires the documented data versions.

## Data preparation and quality

The preparation workflow will preserve source definitions and support reproducible analysis:

- Harmonize region, industry, year, response categories, and units.
- Preserve published quality flags and distinguish missing or suppressed values from valid zeros.
- Use quality categories **A–D** for the primary analysis, with **E** included in sensitivity analysis.
- Report candidate and usable observations separately for each analytical dataset.
- Keep actual use, planned use, barriers, and planned changes in separate datasets with their appropriate denominators.
- Avoid a blanket complete-case join across every source and avoid constructing unsupported intersections from marginal categories.
- Check publication dates and revisions against the prediction cutoff; document why each variable is eligible or excluded.

Reasons for not planning AI use describe only that conditional population. Planned changes describe intentions among businesses planning AI use, not completed organizational changes. Employee-establishment counts are not CSBC respondent counts or survey weights.

## Analytical approach

### Exploratory analysis and aggregate associations

Compare adoption distributions, percentage-point gaps, and within-segment changes. Where appropriate, regression contrasts will describe aggregate associations. Interpret results alongside coverage, quality, influential observations, residuals, collinearity, and regional dependence.

Unweighted segment averages will not replace official national estimates. Published quality bands do not provide the exact variances and covariance needed for unrestricted survey inference; unsupported significance claims or invented precision weights will be avoided.

### Conditional profiles

Analyze barriers and planned changes separately. Candidate barrier features include cost, skills, knowledge, and privacy/security; candidate change features include training, equipment, cloud services, and workflows.

Clustering will be retained only where coverage, interpretation, and stability justify it. Checks include scaling, cluster sizes, candidate cluster counts, Silhouette criteria, initialization stability, and sensitivity to E-quality estimates. Unsupported segmentation will be reported as such. Resulting profiles describe aggregate conditional estimates, not confirmed types of individual businesses.

### Predictive modeling

The core architecture uses **prior Q2 adoption, region, and industry**. Persistence is the primary benchmark; the training mean provides an additional reference. Linear and Ridge regression were compared during preliminary development; **Linear regression is the frozen regression challenger specified for the final temporal evaluation**.

Prior planned use and business counts were tested for incremental value and remain exploratory or contextual after insufficient gains in the proposal-stage comparisons. GDP and productivity remain descriptive context because their publication timing and revised vintages fail the historical availability checks. Conditional Q3 reasons and planned changes are excluded from prediction.

### Validation and temporal evaluation

- Use **leave-one-region-out** development validation to assess regional transfer.
- Keep preprocessing and any parameter tuning inside training folds.
- Fix features, model settings, and decision criteria before scoring the 2026 temporal test.
- Evaluate the frozen model and benchmarks once on that test without changing them in response to test performance.
- Report MAE, RMSE, meaningful R², benchmark gains, regional errors, residual patterns, and training/validation gaps.
- Assess sensitivity to E-quality estimates and territories.

A small numerical gain does not automatically establish practical usefulness. The proposal's feasibility rule is not an externally preregistered or stakeholder-approved tolerance. Decision usefulness and acceptable error require review with the intended users. Failure to improve meaningfully on persistence is a valid finding.

## Planned repository structure

This is the intended organization; directories will be added as the corresponding work is reviewed.

```text
data/
  raw/          Original source files or a documented retrieval manifest
  processed/    Separate analytical datasets with quality flags
notebooks/      Exploration and documented analytical work
src/            Reusable preparation and analysis scripts
docs/           Data dictionary, source inventory, and decision log
outputs/        Generated tables, figures, and evaluation summaries
dashboard/      Dashboard files and supporting documentation
reports/        Report, poster, and presentation materials
```

Document which datasets are stored in Git and how any externally stored files are retrieved. Keep generated caches and local environments out of version control through `.gitignore`.

## Reproducibility and execution

The reproducibility package will document raw-file hashes, source versions, preparation rules, dependencies, model configurations, seeds, and the sequence used to generate outputs.

Module-specific commands accompany the scripts and pinned dependencies. The intended full-project sequence is: retrieve documented source versions → prepare and audit datasets → run descriptive and conditional analyses → reproduce development comparisons → run the frozen temporal evaluation → generate final outputs. The shared commands below cover only their explicitly stated development scope; the later temporal step requires its separate approvals.

### Shared development entry point

The implemented shared entry point covers Week 4 synthetic execution and verification of the existing development handoff. It does not yet orchestrate every team module, rebuild raw sources or run the 2026 temporal test. From the repository root, install the pinned numerical dependencies and choose one explicit mode:

```bash
python -m pip install -r requirements_week4_synthetic.txt
python -B -m src.main synthetic-demo --output-dir /tmp/capstone-shared-synthetic
python -B -m src.main verify-development --output-dir /tmp/capstone-development-review
```

Use fresh destinations. synthetic-demo fits only invented data. verify-development validates the seven published accepted inputs, binds them to the recorded model configuration/results and runs arithmetic-only validation without fitting project-data models. It writes a new review directory and integration manifest, preserving all inputs and original results. The source-manifest digest is explicitly pinned; input/configuration/result paths can be supplied as command options. Run python -B -m src.main verify-development --help for them.

See the [integration scope and reproducibility evidence](docs/week4_predictive_modeling.md#shared-entry-point-and-reproducibility-scope) and [Fernando review clarifications](docs/fernando_linear_handoff.md#review-clarifications-for-fernando). The existing project-data modeling CLI remains a separately documented historical reproduction procedure; its execution requirements and recorded operational limitations are not overridden by this entry point. A no-refit review is not a new complete project-data model run or an independent approval.

## Team workflow and instructor guidance

Work is organized in shared stages: align the plan, prepare data, explore and review methods, validate and evaluate, then communicate results. Tasks are assigned within each stage, with a preparer, reviewer, deadline, and recorded next step.

Instructor checkpoints will guide scope and feasibility, methodological choices before temporal evaluation, interpretation, and the near-final report. Additional guidance can be requested whenever the evidence requires a change of direction.

Suggested contribution workflow for team agreement: use descriptive branches, explain changes in pull requests, and obtain another member's review before merging substantial changes into `main`. Everyone contributes to analysis, documentation, and review.

## Expected deliverables

- Audited analytical datasets, data dictionary, and reproducible scripts.
- Adoption-gap summaries and visualizations.
- Transparent benchmark and model comparisons.
- Conditional barrier and planned-change profiles where supported.
- A decision-support dashboard.
- A final report, poster, and professional presentation.

## Interpretation and ethical considerations

The study supports bounded conclusions about aggregate differences and predictive usefulness. Repeated segments, survey uncertainty, quality selection, differing populations, only two annual transitions, and one temporal test limit generalization and long-term forecasting.

Recommendations may prioritize further investigation or readiness assessments. They do not establish that an intervention will succeed. The project will attribute Statistics Canada data, document applicable source terms, preserve suppression, and follow relevant institutional requirements. No businesses will be identified and suppressed cells will not be reconstructed.

## Team and academic context

- Carlos Villarreal
- Fernando Vera
- Angelyza Antonio
- Luana Mergener

**Supervisor:** Bilal Eltoufaili  
**Course:** DAMO-699-2 Capstone Project  
**Program:** Master of Data Analytics  
**Institution:** University of Niagara Falls

The project proposal provides the methodological baseline. This README should be updated as reviewed datasets, execution instructions, and final results become available.

## W1-01: Q2 segment coverage

The Q2 2024-2026 coverage implementation, classification rules, source snapshot requirements, CSV data dictionary, and execution/test commands are documented in [W1-01 coverage methodology](docs/W1-01_coverage_methodology.md). Supply the original external data directory through `--source-root`; no personal paths or raw files are embedded in the repository.

The script in `src/coverage_matrix.py` generates `outputs/tables/coverage_matrix.csv`, a categorical SVG heatmap, reconciliation checks, and a provenance manifest. The companion notebook is `notebooks/W1-01_coverage_matrix.ipynb`. Retention describes single-year coverage, not predictive temporal-transition eligibility. See [validation evidence](docs/W1-01_validation.md) for the executed checks and limitations.

Approved source bytes are independently pinned in [the approved input manifest](config/W1-01_approved_inputs.json), separate from generated run provenance. The pipeline checks the three Q2 CSVs, their metadata, and the local inventory before processing; updating an external inventory cannot approve a changed estimate.

## W1-02: Core transitions and temporal split

The dependent W1-02 implementation reconstructs the 156 primary 2024->2025 development pairs and 146 primary 2025->2026 temporal-test pairs. See [methodology and access restrictions](docs/W1-02_core_methodology.md), [validation evidence](docs/W1-02_validation.md), and `notebooks/core_build.ipynb`. Trusted construction is in `src/core_transitions.py`; the standalone model-facing audit loader is `src/core_model_data.py`.

Public outputs are under `outputs/model_results/core_handoff/`, with development data and target-free temporal features in the dedicated `model_package/`. Restricted 2026 labels must be written outside all Git working trees, never committed or displayed in notebook outputs. **Actual model selection remains blocked pending a verified isolated runtime and separate label custody.** W1-01's existing all-year coverage data and Git history already contain published 2026 rates; this workspace cannot establish target inaccessibility. No W1-02 modeling or temporal scoring is performed.

The [reviewer-controlled evaluation protocol](docs/W1-02_reviewer_evaluation_protocol.md) describes proposed custody arrangements, a minimal offline runtime and reproducible denied-file/network checks under the model-running identity. Carlos has not accepted label custody; the custodian and environment operator require explicit agreement. The protocol clarifies baseline compatibility and recorded later-task responsibilities without reassigning evaluation to Carlos. `python -B -m src.core_runtime` prepares the allowlisted transfer bundle; it does not establish isolation. Unapproved policy templates fail closed, and no selection authorization is generated automatically.


### Output organization: Q2 coverage

The Q2 coverage CSV is now in `outputs/tables`, the SVG in `outputs/figures`,
and its reconciliation and historical provenance in `outputs/validation` with
`q2_` prefixes. The separate `outputs/tables/coverage_manifest.json` belongs to
the broader coverage visualization workflow and is unchanged. Saved evidence
bytes and historical hashes are preserved; basename-only entries in the old
Q2 manifest refer to the relocated CSV and SVG. New default coverage runs write
paths relative to the new manifest directory. Passing `--output-dir` explicitly
still produces a self-contained bundle. This cleanup does not rerun source data.


### Analysis output paths

Saved analysis CSVs now live in `outputs/tables`; analysis JSON records live in
`outputs/validation`. See [the migration guide](docs/analysis_output_layout.md)
for the exact mapping and historical-path interpretation. Saved results are
unchanged; this layout change performs no fitting or scoring.


The intact core handoff package is now under `outputs/model_results/core_handoff`.
See [core layout details](docs/core_output_layout.md) for the preserved package
structure, original-source snapshot and current default paths.


## One-click offline analytical model

Open `run_pipeline.py` in VS Code and click Run Python File, or select the
Capstone FULL offline model task and press F5. The workflow prepares and checks
data, trains development models, calculates associations and nested R2, freezes
2026 predictions, scores selected private labels, and produces charts/Tableau
exports in a fresh run folder. It blocks network access and keeps existing
results unchanged. See [setup, scope and input modes](docs/offline_full_pipeline.md).
