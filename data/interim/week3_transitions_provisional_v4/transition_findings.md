# Week 3 development transitions: preliminary findings

Input status: `PROVISIONAL_NOT_ACCEPTED`; `dataset_frozen=false`. Outputs await review; input freeze status is not transition acceptance or training permission.

The 208 candidate 2024→2025 Q2 actual-use pairs contain 156 primary A–D pairs and 193 A–E sensitivity pairs. 193 pairs have both estimates numeric; numeric availability coincides with sensitivity eligibility in this input. They remain distinct definitions. Both earlier references pass pairwise pipeline consistency checks; shared extraction logic means these checks are not independent validation.

Among the 156 primary pairs, 25 have no change in the published estimate, including 24 zero-to-zero pairs. 49 have absolute change below 1 p.p., including those 25 unchanged pairs. Differences describe published percentages, not statistical significance or population stability; rounded estimates may hide change.

Including E-quality pairs changes the mean change from +2.7 to +4.4 p.p. The 37 additional pairs have mean published adoption of 13.1% in 2024 and 24.6% in 2025, compared with 3.6% and 6.4% in the primary sample. Finance and insurance changes from n=3 (+12.6 p.p.) to n=12 (+19.0 p.p.). These descriptive differences reflect sample composition, not evidence of bias or improved prediction; primary industry summaries with n < 5 require particular caution.

Summary tables use the same paired sample for both years, with n, candidate denominators, mean and median changes. Only exported summary means are rounded to three decimal places (ROUND_HALF_UP); internal calculations, paired changes and model estimates are not rounded. `n < 5` is a descriptive review flag, not an inferential cutoff. Segment averages are unweighted, are not national business-adoption estimates, and support no causal or long-term trend claims. EDA and graphics remain with their assigned owners.

No 2026 observation file is opened and no 2025→2026 pair is constructed. Q3 and contextual sources are excluded. No model is fitted or scored. The development exports retain the existing seven-column model schema; eligibility flags and changes remain in the master table and are not predictors. Re-run from the reviewed frozen bundle before agreeing on an official model input.
