# Canada Business AI Adoption Dashboard

**DAMO-699-2 Capstone Project · Group 3 · University of Niagara Falls Canada**

This Tableau dashboard shows how reported AI use varies across Canadian industries, provinces, and territories. It also compares the project’s forecasts with a simple benchmark that carries forward the previous year’s adoption rate. The dashboard is intended for economic development agencies and industry associations assessing local AI readiness.

## Open the dashboard

1. Download [AI_Adoption_Dashboard.twbx](./AI_Adoption_Dashboard.twbx) from this folder.
2. Open the downloaded workbook in Tableau Desktop.
3. Use the dashboard tabs to move between the three views.

## Dashboard views

| View | What you can explore |
| --- | --- |
| **Executive Summary** | Compare national AI use in 2024 and 2025, then explore patterns by province or territory and industry. The reasons for non-use apply to businesses without AI adoption plans. |
| **Adoption Gaps** | Compare reported adoption across regions within the same industry. Check the number of eligible estimates and the sensitivity view before interpreting a gap. |
| **Model Evaluation** | Compare forecast errors against the previous-year benchmark and explore the regional breakdown. Lower MAE and RMSE indicate smaller errors. RMSE gives more weight to large misses. |

## Datasets and GitHub locations

The packaged workbook includes extracts for these eight data sources. The links point to the source CSVs in the GitHub repository.

| Dataset | GitHub location | Contents |
| --- | --- | --- |
| Combined dashboard data | [`outputs/tables/tableau_dashboard_provisional.csv`](../outputs/tables/tableau_dashboard_provisional.csv) | Reported AI use, planned use, reasons for having no plans, and expected organizational changes |
| Adjusted associations | [`outputs/tables/o1_4_adjusted_associations.csv`](../outputs/tables/o1_4_adjusted_associations.csv) | Estimated associations between later adoption and prior adoption, industry, and geography |
| Nested model metrics | [`outputs/tables/o1_4_nested_model_metrics.csv`](../outputs/tables/o1_4_nested_model_metrics.csv) | Development-sample model fit as predictor groups are added |
| Quality sensitivity | [`outputs/tables/o1_4_sensitivity.csv`](../outputs/tables/o1_4_sensitivity.csv) | Comparison of the primary A–D sample with the expanded A–E sample |
| Linear coefficients | [`outputs/model_results/development/linear_coefficients.csv`](../outputs/model_results/development/linear_coefficients.csv) | Coefficients from the development linear regression |
| Regional holdout predictions | [`outputs/model_results/development/oof_predictions.csv`](../outputs/model_results/development/oof_predictions.csv) | Predictions for regions held out during development validation |
| Temporal evaluation metrics | [`outputs/model_results/temporal_2026/temporal_metrics.csv`](../outputs/model_results/temporal_2026/temporal_metrics.csv) | Aggregate 2026 forecast performance, including MAE and RMSE |
| Temporal predictions | [`outputs/model_results/temporal_2026/temporal_predictions.csv`](../outputs/model_results/temporal_2026/temporal_predictions.csv) | 2026 forecasts by industry and region |

## Data and interpretation

- **Source.** Statistics Canada’s Canadian Survey on Business Conditions. See the [project README](../README.md#data-sources) for survey tables and the [analysis exports](../outputs/tables/) for supporting CSV files.
- **Quality.** The primary comparisons use A–D estimates. Coverage varies by industry, region, and survey cycle, so check the eligible counts when comparing views.
- **Scope.** Each segment represents an industry within a province or territory. The results describe groups of businesses, and the forecast was evaluated on one later survey cycle.
