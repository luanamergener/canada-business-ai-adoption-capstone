# Analytical figures used in the report

Each PNG is the image embedded in the submitted Word report. Source paths below are relative to the repository root.

- **Figure 1 — Distribution of Eligible Regional–Industry Adoption Estimates**. Image: `figure_01.png`. Source: outputs/tables/coverage_matrix.csv.

- **Figure 2 — Mean Actual AI Use Across Eligible Regions Within Each Industry**. Image: `figure_02.png`. Source: outputs/tables/coverage_matrix.csv.

- **Figure 3 — Q2 2025 Actual AI Use by Province or Territory and Industry**. Image: `figure_03.png`. Source: outputs/tables/coverage_matrix.csv.

- **Figure 4 — Residuals and Influence in the Primary Development Fit**. Image: `figure_04.png`. Source: outputs/model_results/development/linear_residuals.csv.

- **Figure 5 — Selected Reasons and Expected Changes, Canada, Q3 2025**. Image: `figure_05.png`. Source: outputs/tables/week4_reasons_canada.csv and outputs/tables/week4_changes_canada.csv.

- **Figure 6 — Average Reported Barriers in the Two 2025 Profiles**. Image: `figure_06.png`. Source: reports/final_report_evidence/profiles/33101046.csv and reports/final_report_evidence/profiles/barrier_centroids.csv (run reports/final_report_evidence/profiles/reproduce_profiles.py).

- **Figure 7 — Temporal Errors and Observed Versus Predicted Adoption**. Image: `figure_07.png`. Source: outputs/model_results/temporal_2026/temporal_metrics.csv and reports/final_report_evidence/report_tables/quintile_means.csv.

- **Figure 8 — Mean Absolute Error by Province or Territory, 2025–2026**. Image: `figure_08.png`. Source: outputs/model_results/temporal_2026/temporal_metrics.csv (geography_code rows).

Table 8 lists the five lowest and five highest signed residuals in the primary development fit. Its source is `outputs/model_results/development/linear_residuals.csv`, with the selected records in `reports/final_report_evidence/report_tables/residual_cases.csv`. Figure 9 is the dashboard guide in the report.
