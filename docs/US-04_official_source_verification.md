# Official Source Verification — W1-04

Verified October 22, 2026. Relevant AI modules were checked in all six official questionnaires. This verifies constructs and conditional populations, not complete questionnaire or respondent invariance. No outcome values were inspected.

| Cycle | Official instrument | Verified AI item and routing |
|---|---|---|
| Q2 2024 | [V17](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V17) | Q22 overall prior-12-month use; application types under Yes |
| Q2 2025 | [V21](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V21?wbdisable=true) | Q28 overall use; Yes continues through user-only follow-ups; other responses skip those questions |
| Q2 2026 | [V25](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V25) | Q33 overall use; Q34 changes among users; Q35 barriers is a different follow-up construct |
| Q3 2024 | [V18](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V18) | Q27 planning; reasons nested under No; Yes routes to Q28/Q29 intended changes; others skip to Q30 |
| Q3 2025 | [V22](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V22) | Q32 planning; reasons under No; Yes routes to Q33/Q34 intended changes; others skip to Q35 |
| Q3 2026 | [V26](https://www.statcan.gc.ca/en/statistical-programs/instrument/5318_Q1_V26) | Q34 planning; reasons under No; Yes routes to Q35/Q36 intended changes; others skip to Q37 |

The Q3 2024/2025 pages were successfully read in the in-app browser after the web-fetch tool failed. Q2 2025 loaded with the accessibility parameter. Earlier fetch failures are resolved for the relevant module checks, not evidence that a questionnaire is unavailable. `outputs/validation/us03_us04/official_definition_checks.json` records the access mechanism and item references.

## What is comparable and what is not

Q2 asks prior-twelve-month AI use in production/service delivery, with an overall Yes/No/unknown structure and conditional application types. Q3 asks forward intentions; reasons describe No respondents, and intended changes describe Yes respondents. Unknown planning status is not part of the No population. Do not renormalize overall rates to Yes plus No or treat unknown as No.

The overall constructs and routing support scoped comparisons across the checked cycles. Numbering and surrounding modules change; 2026 Q3 adds examples beneath the large-language-model application. Detailed application-category/example invariance is not required for the overall-use diagnostic and is not claimed. Neither Q2 realized changes nor general AI barriers can replace Q3 intended changes/non-planning reasons.

## Denominators and quality

Period-specific methodology links are in the catalogue and measurement note. They identify active employer establishments on the Business Register, sector exclusions, cross-sectional strata, nonresponse reweighting and calibrated domain proportions. Statistical locations in Business Counts are a distinct administrative unit. Repeated aggregate keys do not identify repeated business respondents.

The [CSBC methodology](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1586194) defines A-F as standard-error bands on the percentage scale: A below 2.5, B 2.5–below 5, C 5–below 7.5, D 7.5–below 10, E 10–below 15 and F at least 15. These are not coefficient-of-variation grades, exact variances or inverse-variance weights. Source suppression symbols retain their separate meanings; zero is not missing.

Retention uses candidate-domain counts, not survey population denominators: 208 per full transition, 16 industry pairs per geography, 13 geographic pairs per industry. Development means use observable domains only; medians summarize that same observed subset. No official national mean follows from averaging domains.

## Nonsurvey metadata and remaining limits

All 17 archived table metadata records were inspected and fingerprinted. GDP notes warn that chained components are nonadditive and unsuitable for nominal shares; the archive records a NAICS 2022 adoption in the November 2025 release. Productivity notes define real value added divided by hours and record a July 2026 correction/reload with some lower-level series temporarily suppressed. These are vintage cautions, not a reconstruction of historical availability.

Metadata-only raw projections additionally checked `Prices`, measure label, `UOM` and `SCALAR_FACTOR` for the two economic tables. GDP chained-2017 dollars uses millions; selected labour productivity uses Dollars/units and a per-hour ratio definition. Its base-year is not independently inferred from the UOM column. No VALUE column was loaded.

Open items: original download/retrieval timestamps, exact historical economic vintages, productivity base-year confirmation, Fernando's published schema/version and independent review. The catalogue and 98-row dictionary document these limitations rather than inventing evidence.
