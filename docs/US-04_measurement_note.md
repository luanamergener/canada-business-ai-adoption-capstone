# Survey Measurement and Denominator Note

**Author:** Carlos Villarreal<br>
**Project:** Predictive Analytics of AI Adoption Across Canadian Business Segments<br>
**Deliverable:** W1-04 / US-04<br>
**Version:** Local review revision 3, October 22, 2026<br>
**Status:** Metadata extraction and scoped dictionary checks executed. Relevant AI constructs/routing checked in all six questionnaires; shared-schema reconciliation, historical vintage confirmation and independent review remain pending. Not published or approved.

## 1. Purpose and Scope

This note defines the measurements used in the project's aggregate data and selection diagnostics. The study unit is a province/territory × industry × survey-year domain. A domain estimate is not a record for an individual business. The 13 geographies, 16 industries and three years define 624 candidate keys, not 624 complete observations.

The dictionary distinguishes survey-population denominators from candidate-pair retention denominators and observable-domain summary counts. Field-level citations now separate actual and planned sources and identify specific development/temporal quality cycles.

This variable-level dictionary complements Angelyza's source register through shared table IDs/URLs and adds definitions, transformations and diagnostic denominators. It does not replace or edit her inventory.

The companion `source_measurement_catalogue.csv` contains exact archived source titles, dimensions, collection notes, source links, analytical roles and metadata fingerprints for all 17 tables. `data_dictionary.csv` expands these definitions for the fields used in Carlos's scoped workflow. It does not claim to document every unused legacy field in the original package. Fernando's published schema must be reconciled before final integration.

## 2. Source Families and Analytical Roles

| Family | 2024 | 2025 | 2026 | Role |
|---|---|---|---|---|
| Actual AI use, Q2 | 33-10-0825-01 | 33-10-1004-01 | 33-10-1167-01 | Overall prior-12-month use; prior rate and target in Core. No 2026 target values accessed here. |
| Planned AI use, Q3 | 33-10-0878-01 | 33-10-1045-01 | 33-10-1207-01 | Overall next-12-month intentions; prior-cycle exploratory candidate, not retained Core feature. |
| Reasons for not planning use | 33-10-0879-01 | 33-10-1046-01 | 33-10-1208-01 | Conditional descriptive profiles; excluded from prediction. |
| Changes planned when using AI | 33-10-0881-01 | 33-10-1048-01 | 33-10-1210-01 | Conditional intended organizational changes; excluded from prediction. |
| Business Counts, June | 33-10-0761-01 | 33-10-1014-01 | 33-10-1174-01 | Administrative context; not CSBC respondents, weights or a comparable growth series. |
| GDP at basic prices | 36-10-0711-01 | Same multi-year source | Same multi-year source | Economic-account context; current vintage/release timing excluded from predictive use. |
| Labour productivity | 36-10-0713-01 | Same multi-year source | Same multi-year source | Economic-account context; excluded from predictive use under the recorded timing protocol. |

Business Counts metadata explicitly warns against treating its successive counts as a time series: changes may reflect methodology and industrial-classification strategies. The GDP metadata says chained-dollar estimates do not represent nominal industry shares; do not calculate nominal economic shares from chained values. Broad NAICS joins establish code alignment only, not population equivalence.

## 3. Actual versus Planned AI Adoption

The actual-use measure is the published overall Yes response to use of AI for producing goods or delivering services during the preceding 12 months. It is a reported rolling-window measure, not the first date a business adopted AI, the intensity of its use, or a fixed calendar-year incidence rate.

Planned use describes intentions for the following 12 months. Intentions may not become realized adoption. The overall planned-use Yes percentage is distinct from the application-type responses asked of planners. Do not call the overall planned-use rate a conditional-planner percentage merely because the same source includes conditional application types.

All three Q2 overall-use modules and all three Q3 planning modules were checked in official questionnaires: Q2 Q22/Q28/Q33 and Q3 Q27/Q32/Q34 for 2024/2025/2026, respectively. Each Q2 overall item uses prior-twelve-month production/service use; Q3 reasons are nested under No and intended changes are routed to Yes planners. Unknown planning responses are separate. Do not renormalize overall Yes rates to only Yes/No respondents. Q3 intended changes must not be replaced by Q2 realized changes or barriers. Detailed application examples and surrounding modules vary; complete measurement invariance is not claimed. See `official_source_verification.md` and its linked primary sources.

## 4. Survey Populations and Conditional Denominators

CSBC methodology records for Q2 2024, Q2 2025 and Q2 2026 describe a stratified cross-sectional survey of active employer establishments in Canada. Proportions use calibrated sampling weights and response adjustment. They are estimates of domain populations, not unweighted percentages of respondents.

The checked Q2 population definitions exclude NAICS 22, 523990, 55, 611, 6214, 6215, 6219, 622, 6242, 814 and 91. A broad published domain such as health care/social assistance does not imply every establishment in that broad sector is represented. Repeated domain keys across years do not make the underlying establishment respondents a longitudinal business panel.

| Measure | Correct denominator interpretation |
|---|---|
| Overall actual use | In-scope employer-establishment population represented by the geography/industry domain. |
| Overall planned use | In-scope domain population; Yes indicates intention. |
| Non-planning reasons | Conditional population reporting no plans to use AI. |
| Intended organizational changes | Conditional population planning AI use. |
| Business Counts | Statistical business locations with employees in the source's administrative universe, not survey respondent n. |
| Selection retention | Number of candidate domains/pairs under the stated analytical scope, not business population. |

Multiple-response reason/change percentages need not sum to 100. Published quality bands do not supply exact survey covariance or business weights for a regression. An unweighted mean of domain percentages is not an official national estimate.

## 5. Units, Timing, and Reference Periods

Survey rates are expressed on a 0–100 percentage scale. A subtraction between rates is a percentage-point difference. Domain counts, administrative business counts, GDP and dollars per hour are different units.

| Cycle | Collection window verified from archived table notes | Relevant survey release |
|---|---|---|
| Q2 2024 | April 2–May 6, 2024 | May 27, 2024 |
| Q2 2025 | April 1–May 5, 2025 | May 27, 2025 |
| Q2 2026 | April 1–May 6, 2026 | May 27, 2026 |
| Q3 2024 | July 2–August 6, 2024 | August 27, 2024 |
| Q3 2025 | July 2–August 6, 2025 | August 27, 2025 |
| Q3 2026 | July 2–August 6, 2026 | August 31, 2026 |

A release date is not a retrieval timestamp or proof of an archived as-of vintage. Raw REF_DATE values do not replace the questionnaire's recall period. Exact original download timestamps were not established and are not invented.

## 6. Quality Indicators, Suppression, and Missingness

Archived survey metadata describes the quality letters as standard-error bands on the source percentage scale:

| Flag | Interpretation | Standard-error band | Week 1 treatment |
|---|---|---|---|
| A | Excellent | 0 to <2.5 | Primary if all other requirements satisfied |
| B | Very good | 2.5 to <5 | Primary |
| C | Good | 5 to <7.5 | Primary |
| D | Acceptable | 7.5 to <10 | Primary |
| E | Use with caution | 10 to <15 | Count separately; not primary A-D |
| F | Too unreliable to publish | >=15 | Numeric value unavailable; do not reconstruct |
| x | Confidentiality suppression | Not a precision category | Do not reconstruct |
| .. | Unavailable for reference period | Not applicable | Preserve reason |
| ... | Not applicable | Not applicable | Preserve separately |
| 0s | Rounded to zero | Source convention | Preserve distinction where present |

These are not coefficient-of-variation cutoffs or exact variances. The original STATUS and SYMBOL fields should remain traceable. A missing quality letter in a nonsurvey series is not equivalent to A quality.

The source agency may impute missing respondent-level answers before publishing weighted estimates. This does not authorize this project to impute suppressed published cells. No missing values are filled with zero in Carlos's diagnostic workflow. Published numeric zeros remain valid observations.

## 7. Comparability Across 2024–2026

Shared overall-use labels, broad industry codes, geography domains and archived collection notes support a scoped comparison. These checks do not establish identical responding establishments, exact uncertainty, full instrument invariance, or identical economic-account populations.

Check these items before final integration:
- Relevant overall constructs/routing checked; preserve the documented differences in application examples and follow-up modules.
- All selected source characteristics, avoiding national totals and marginal-size/age/urban-rural categories as extra independent domains.
- Consistent interpretation of Year, Q2 recall periods and Q3 intention periods.
- Source revision/retrieval version and final team-approved schema.
- Selection differences after A-D filtering; unknown suppressed outcomes cannot be recovered.

Missingness across published domain estimates differs from unit nonresponse in the survey. These diagnostics describe analytical coverage and composition. They do not estimate a survey response rate or eliminate selection bias.

## 8. Predictive Eligibility and Temporal Restrictions

Core retention requires both the previous Q2 overall-use estimate and the target-cycle overall-use estimate to be numeric and quality A-D, with unique compatible keys. There are 208 structural candidates per transition and 416 across both. Use those denominators for pair retention, not 624 segment-year keys.

The documented project cutoff is April 1 of the target year. Prior Q2 use precedes that cutoff. Prior Q3 intentions and June counts were exploratory candidates but are not retained Core features. The project excludes current-vintage GDP/productivity because recorded release/vintage checks fail historical availability; this note does not independently certify every economic release date. Conditional Q3 profiles do not enter prediction.

No model is trained, tuned or selected. The 2026 CSV is loaded with a strict allowlist of identifiers, quality and inherited eligibility. Neither target_actual nor numeric lag predictors are loaded for 2026. Numeric availability is inherited from the existing core_numeric flag; it is not recomputed from held-out values. A safe metadata projection is a procedural boundary, not proof that the underlying file was historically unseen.

## 9. Limitations and Unresolved Questions

1. All analytical results are local and provisional until reconciled with Fernando's published coverage and transition handoff.
2. The dictionary covers 17 source measures and the fields used by this scoped diagnostic workflow, not all unused legacy analytical fields.
3. Exact original retrieval times and version agreement remain pending.
4. Relevant overall AI definitions and routing were verified in all six instruments; this does not establish full questionnaire invariance or repeated respondents. Independent interpretation review remains pending.
5. Exact historical economic vintages, productivity base-year and formal population concordances remain unverified. Raw UOM/scale/measure-label projections loaded no values; see source verification note.
6. Only three annual cycles, one development transition and one temporal test are available. No long-term forecasting or causal claims follow.
7. Neither Carlos's measurement note nor the diagnostic results have independent reviewer approval.

## 10. References

Statistics Canada. Canadian Survey on Business Conditions, survey 5318, period-specific methodology records:
- [Q2 2024](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1538792).
- [Q2 2025](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1566926).
- [Q2 2026](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1584178).
- [Q3 2024](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1541992).
- [Q3 2025](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1574468).
- [Q3 2026](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1586194).

- [Q2 2024 questionnaire, Q22](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V17).

Individual source-table titles, URLs and metadata hashes are in `source_measurement_catalogue.csv`. The original metadata snapshots, rather than a re-downloaded current data vintage, supply the recorded source notes. See `outputs/validation/us03_us04/measurement_validation.json` for unresolved checks and scope.
