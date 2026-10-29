# Selection Diagnostics: Findings and Integration Notes

Carlos Villarreal | W1-03 | Local provisional results | October 22, 2026

## Scope and execution

The independent diagnostic workflow ran against the existing local proposal-stage package. No model was trained and no original script was executed. Main remained at `41e79c9b3cb93e398655982e5044161c192821f2` during the session. Fernando's US-01/US-02 inputs were not published in the inspected tree. These results are not his accepted deliverables and must be reconciled when his handoff becomes available.

The notebook's nine code cells executed sequentially in a fresh IPython process with zero cell errors. A socket-backed Jupyter kernel could not start because local port binding is restricted. This is a disclosed environment limitation, not a successful Jupyter launch. Format validation passed and actual cell outputs were saved.

## Cohort counts

| Transition | Candidate pairs | Numeric pairs | Retained A-D | Excluded | Retained share |
|---|---:|---:|---:|---:|---:|
| Development 2024→2025 | 208 | 193 | 156 | 52 | 75.0% |
| Temporal eligibility 2025→2026 | 208 | 188 | 146 | 62 | 70.2% |

The 2026 row describes inherited eligibility metadata. It contains no adoption-value summary or performance result. Development numeric and quality rules were independently recomputed from permitted 2024/2025 values. Test numeric availability was inherited from the existing `core_numeric` flag; quality compatibility and key/lag integrity were checked without loading target values.

## Reasons and missingness

Development exclusions partition into 15 nonnumeric pairs and 37 numeric pairs outside A-D with E quality. Test eligibility metadata partitions into 20 nonnumeric pairs and 42 numeric E exclusions. The exclusive categories sum to the 208 candidates in each transition.

Nonexclusive reason flags are a different diagnostic: the development transition has 11 pairs with F and four with unavailable status; the test transition has 19 with F and two with unavailable status. Test E appears in 46 pairs because it can overlap a nonnumeric rate in the other cycle. Do not add these flags as if they were an exclusive partition.

All 624 panel keys were unique. The panel status projection contains 527 A-D actual-use cells, 65 E cells and 32 F/unavailable cells. This is a metadata count, not an analysis of 2026 target values. The primary transition sample is not defined by complete availability of all 17 sources.

## Geography and industry

In development, Alberta and Ontario each retain 15/16 industry domains. Nova Scotia and Prince Edward Island each retain 9/16. Such variation indicates unequal analytical coverage, not a difference in the number of businesses or evidence of policy need.

Industry differences are substantial: Agriculture and Construction each retain 13/13 geography domains; Finance and insurance retains 3/13, Information and cultural industries 4/13, and Professional/scientific/technical services 6/13. The two figures communicate this selection pattern using common scales, counts and denominators.

## Observable development outcomes

Of 52 excluded development pairs, 43 have an observable 2025 outcome and nine do not. The observed-only mean is 21.44% for those 43 excluded domains versus 6.37% across the 156 retained domains. These are unweighted domain averages, not national estimates. They indicate that the observable excluded subset differs; they cannot identify the mean for all excluded domains or prove the direction/magnitude of population selection bias. No suppressed outcomes are inferred, and no significance or causal claim is made.

## Integration and acceptance

- Fernando: reconcile file versions, coverage universe and retention flags. His source changes may invalidate these provisional outputs.
- Angelyza: independently review denominators, exclusion hierarchy, source wording and cautious interpretation. No approval has been recorded.
- Luana: use the PNG/SVG figures, CSV backing tables and captions; reconcile style with her eventual US-07 standard. These figures complement a coverage heatmap.
- Final report: inputs for Data Description/Preparation and Limitations; the note does not complete an entire final-report section.

Technical status: scoped script executed; notebook cells executed in-process; Jupyter kernel launch unverified. Publication: local only. Shared-input reconciliation and independent acceptance: pending.


## Nontechnical paragraph for the final report — provisional until source reconciliation

The planned dataset covers 208 province/territory–industry combinations for each annual comparison. Under the primary availability and quality rules, 156 combinations (75.0%) remain for the 2024–2025 comparison. Coverage differs across regions and industries, so the retained dataset represents some parts of the planned study more fully than others. An excluded combination may lack a publishable estimate or fail the chosen quality rule; exclusion does not mean that businesses in that segment do not use AI. Among excluded combinations, nine 2025 outcomes remain unknown. The metadata for the next comparison indicates 146 eligible combinations (70.2%), but no 2026 adoption values or predictive performance were examined. These findings describe the limits of the analytical coverage and do not establish causes or justify a particular intervention.

## Figure and interpretation review

Both figures were visually inspected for readable labels, common scales, retained/candidate annotations, clear metadata-only temporal panels and source caveats. Titles now explicitly say coverage. CSV-to-figure inputs use 16 candidates per geography and 13 per industry; percentages, complements, partitions and totals are checked. Original table values remain unchanged after the validation improvements. Figures count domain pairs, not responding businesses, survey weights, adoption rates or representativeness scores. A-D is the study's primary quality rule; E remains a separate descriptive/sensitivity category, not a deleted source record. No inferential or causal conclusion follows from exclusion.
