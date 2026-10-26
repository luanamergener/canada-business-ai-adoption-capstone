# Final Report Outline — DAMO 699 Capstone, Group 3

**Predictive Analytics of Artificial Intelligence Adoption Across Canadian Business Segments**

Deliverable for W1-08 (Luana Mergener). Structure only: no findings are stated here. Section order follows the *Capstone Final Report Checklist*. Owners and inputs follow the six-sprint work plan; the writing task is listed first, followed by the tasks that feed it.

> **Rubric priority.** Analytical methods (25 pts) and diagnostics/evaluation/validation (15 pts) account for 40 of 100 points. Sections 9 and 10 carry the most weight.

---

## Front Matter
- Cover page: title, team members, course, supervisor, submission date
- Table of contents; list of tables; list of figures
- **Owner:** W6-05 (Angelyza)

## Executive Summary
- Written last, from locked final outputs
- Problem and intended users; operational definition of AI adoption; unit of analysis (P/T × industry × year)
- Sources, period and methods in brief
- Two or three key findings; whether the model improved on persistence
- Main practical implication and main limitation
- **Owner:** W6-05 (Angelyza) · **Inputs:** W5-01, W5-07

## 1. Background, Problem and Decision Context
- 1.1 National trend in AI use (CSBC Q2 2024–2026)
- 1.2 Why national averages obscure regional and industry heterogeneity
- 1.3 Stakeholders: provincial policymakers and economic-development organizations (primary); industry associations and workforce organizations (secondary)
- 1.4 Decision supported: prioritizing readiness assessments, training assessments or further investigation
- 1.5 Scope: aggregate, predictive and descriptive; non-causal; low adoption ≠ unmet need
- **Owner:** W5-05 (Angelyza) · **Inputs:** W1-06, W2-05

## 2. Research Question and Objectives
- 2.1 Central research question
- 2.2 Objectives: descriptive, data audit, predictive, complementary (barriers and planned changes)
- 2.3 Method-to-objective mapping (see Traceability Matrix)
- 2.4 Rationale for not testing formal hypotheses
- **Owner:** W5-05 (Angelyza)

## 3. Literature Review
- 3.1 Business AI adoption: measurement and determinants
- 3.2 Regional and sectoral diffusion
- 3.3 Predictive approaches with short aggregate panels and persistence benchmarks
- **Owner:** W5-05 (Angelyza) · **Inputs:** W1-05, W2-05

## 4. Data Sources and Measure Definitions
- 4.1 Statistics Canada tables used (17 audited), with table IDs and citations
- 4.2 Outcome: Q2 reported use over the previous 12 months
- 4.3 Q3 planned use (next 12 months) versus actual use
- 4.4 Conditional populations: reasons (non-planners only); planned changes (planners only)
- 4.5 Years, geography, industries, categories and denominators per dataset
- 4.6 Canada totals and marginal categories kept separate from P/T × industry cells
- 4.7 Role of business counts and economic indicators (not respondent counts or weights)
- **Owner:** W5-03 (Carlos) · **Inputs:** W1-04, W1-05

## 5. Data Preparation and Analytical Readiness
- 5.1 Pipeline: raw files → category selection → harmonized keys → quality checks → analytical datasets
- 5.2 Joins, variable definitions, types, units and inclusion rules
- 5.3 Candidate versus usable observations per analysis: 624 segment-year keys (208 per year); 416 candidate transition pairs (208 per transition); Core A–D 156 development / 146 test; A/B A–D 142 / 132
- 5.4 Missingness, suppression, quality ratings and attrition by restriction
- 5.5 Published zeros retained; A–D primary sample and E sensitivity
- 5.6 Separate datasets per survey family (no blanket complete-case join)
- 5.7 Reproducibility: raw-file hashes, vintages, scripts, environment
- **Owner:** W5-03 (Carlos) · **Inputs:** W1-01, W1-02, W1-03, W1-07, W3-06

## 6. Analytics Lifecycle and Project Decisions
- 6.1 End-to-end workflow: problem definition → communication
- 6.2 Proposal-stage feasibility work versus final capstone analysis
- 6.3 Decision log: variables, quality rules, model comparisons
- 6.4 Predictor availability timeline relative to the April 1 cutoff
- 6.5 Integration of data, analysis, dashboard and report
- **Owner:** W5-03 (Carlos) · **Inputs:** W3-05, W3-08

## 7. Exploratory Analysis and Aggregate Associations
- 7.1 Adoption distributions by year, region and industry
- 7.2 Percentage-point gaps and within-segment changes
- 7.3 Coverage and quality as constraints on interpretation
- 7.4 Regression contrasts as aggregate associations (optional; not assigned in the six-sprint plan; owner to be confirmed)
- 7.5 Diagnostics: residuals, influence, regional dependence, collinearity, bounded rates
- **Owner:** W5-01 (Fernando) · **Inputs:** W2-01, W2-03, W2-04, W2-07, W2-08

## 8. Barrier and Planned-Change Profiles
- 8.1 Coverage and quality of selected features
- 8.2 Barrier profiles (non-planners only)
- 8.3 Planned-change profiles (planners only; intentions, not completed changes; not assigned in the six-sprint plan; owner to be confirmed)
- 8.4 Clustering: features, scaling, k selection, stability; go/no-go decision
- 8.5 Descriptive fallback where clustering is unstable
- **Owner:** W5-01 (Fernando) · **Inputs:** W4-03, W4-04

## 9. Predictive Methods and Justification
- 9.1 Target definition: later-cycle aggregate AI-use rate
- 9.2 Core predictors: prior use, region, industry
- 9.3 Benchmarks: training mean and persistence
- 9.4 Linear and Ridge: roles and justification
- 9.5 Exploratory feature sets (planned use, counts) and why they were not retained
- 9.6 Exclusions: GDP/productivity (timing); conditional measures (population mismatch)
- 9.7 Leakage control: preprocessing and tuning inside training folds
- **Owner:** W5-03 (Carlos) · **Inputs:** W3-01, W3-03, W3-05

## 10. Diagnostics, Validation and Analytical Rigour
- 10.1 Leave-one-region-out development validation
- 10.2 Model freeze and one-time 2026 temporal test
- 10.3 MAE, RMSE and R² (where interpretable) against benchmarks
- 10.4 Errors by region and industry; residual patterns; train–validation gaps
- 10.5 Sensitivity: E-quality estimates and territories
- 10.6 Statistical versus decision-relevant improvement; stakeholder tolerance
- **Owner:** W5-01 (Fernando) · **Inputs:** W3-02, W3-04, W3-07, W3-08, W4-01, W4-02, W4-07

## 11. Integrated Results and Interpretation
- 11.1 Results by objective
- 11.2 Linking gaps, predictions and profiles without conflating their populations
- 11.3 Strength of evidence: strong, exploratory, inconclusive
- 11.4 Unexpected patterns and large prediction errors
- **Owner:** W5-01 (Fernando) · **Inputs:** W4-05, W5-02

## 12. Dashboard and Recommendations
- 12.1 Intended user, decision and guiding questions
- 12.2 Main views and their interpretation (adoption gaps, model evaluation, conditional profiles, data quality)
- 12.3 Communication of uncertainty and quality flags
- 12.4 Conditional recommendations for investigation and readiness assessment
- **Owner:** W5-07 (Luana) · **Inputs:** W2-06, W4-06, W4-08, W5-08

## 13. Limitations and Ethics
- 13.1 Sampling uncertainty, quality ratings, suppression, nonresponse, self-reporting
- 13.2 Repeated segments, two annual transitions, single temporal test
- 13.3 Population drift across cycles
- 13.4 Statistics Canada licensing and attribution; no reconstruction of suppressed cells
- 13.5 TCPS and institutional requirements (verified status only)
- **Owner:** W5-06 (Angelyza) · **Inputs:** W1-06, W3-02

## 14. Conclusion
- 14.1 Answer to the research question
- 14.2 What the evidence supports versus what requires further investigation
- **Owner:** W5-07 (Luana)

## References
- APA 7; every in-text citation matched
- **Owner:** W6-05 (Angelyza)

## Appendices
- A. Data dictionary — W1-04
- B. Source register — W1-05
- C. Coverage and quality figures — W1-07
- D. Cleaning rules and exclusion decisions — W1-02, W1-03
- E. Detailed model diagnostics — W3-04, W4-02
- F. Freeze packet and temporal-test log — W3-08, W4-01
- G. Environment and reproducibility certificate — W3-06, W6-01
- H. Numbers audit — W5-04

---

## Traceability Matrix

| Objective | Report sections | Planned figures / tables | Source tasks |
|---|---|---|---|
| RQ: prior use, industry and region as explanators and predictors of later adoption | 2, 9–11, 14 | Model comparison table; regional error chart | W3-01, W3-03, W4-01 |
| 1. Describe adoption gaps and changes | 7, 11.1 | Distribution plots; region × industry gap heatmap; trend charts | W2-01, W2-03, W2-07, W2-08 |
| 2. Audit coverage, quality, denominators and predictor availability | 4, 5, 6.4 | Coverage heatmap; retained/excluded chart; availability timeline | W1-01–W1-04, W1-07 |
| 3. Compare baselines and parsimonious models | 9, 10 | Benchmark vs. model MAE/RMSE; residual diagnostics; E-sensitivity table | W3-01–W3-04, W3-07, W4-01, W4-02, W4-07 |
| 4. Conditional profiles and decision guidance | 8, 12 | Barrier profile chart; cluster stability table; findings-to-decisions matrix | W2-06, W4-03, W4-04, W4-06, W5-07 |

## Open Items
- Confirm whether the official DAMO 699 template requires additional sections (e.g., project management, team reflection).
- Assign owners for 7.4 (regression contrasts) and 8.3 (planned-change profiles); neither is assigned in the six-sprint plan (traceability matrix O1.4 and O4.3).

## Decisions Recorded
- Dashboard tool: Tableau (Taiga task 44).
