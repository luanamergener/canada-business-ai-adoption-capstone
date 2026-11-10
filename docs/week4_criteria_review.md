# Week 4 contribution and rubric coverage

This is a contribution-level checklist, not a claimed grade or completion of the whole capstone.

| Rubric component | Delivered here | Remaining team work |
| --- | --- | --- |
| Real-world problem and decision context (15) | Core next-cycle adoption target; explicit aggregate population; persistence benchmark and bounded interpretation. | Combine results with the report's stakeholder/decision framing. |
| Data collection/preparation (15) | Frozen accepted panel, seven-file hash chain, 416 candidate rows, 208 pairs, 156 primary and 193 sensitivity; explicit exclusions and valid zeros. | Peer review and shared input-path integration. |
| Analytical methods (25) | Training mean, persistence, OLS and nested-tuned Ridge; explicit adopted settings; two full OLS fits and all estimable industry/region contrasts. | Review adopted specification and handoff; do not claim historical exact reproduction. |
| Diagnostics/evaluation/rigor (15) | Matched regional holdouts, leakage tests, train/test gaps, sensitivity, rank/estimability, VIFs, residuals, leverage, influence and independent arithmetic checks. | Include later temporal evaluation only under its separate plan; no claim here. |
| Analytics lifecycle/integration (10) | Parameterized executable runner, documented request, staged outputs, hashes, reproducibility and tests. | Shared main.py and team integration. |
| Visualization/interpretation/recommendations (15) | Five PNG/SVG figures, a visually reviewed six-page landscape PDF, pinned plot backing data, summary tables and English findings with limitations. | Fernando's O1.4 interpretation and Angelyza's dashboard/report integration. |
| Professional communication/format/references (5) | English handoff guide, original units, references, fixed directions, explicit support and complete contrast tables. | Final team editing and presentation. |

## Interpretation limits retained

- The documented current implementation is reproducible; unrecovered proposal code is not claimed to have been reproduced and is not a delivery blocker.
- In-sample OLS diagnostics are separate from held-out predictive scores. Fold coefficients are not averaged into an association estimate.
- No causal interpretation, significance claims, survey-error estimates, national weighting, quality-letter precision weighting or automatic diagnostic exclusions.
- All within-dimension comparisons are exported. Any selected discussion must retain support/estimability caveats and access to the full table.
- Published zeros remain numeric. Primary/sensitivity fits and exclusions remain separately identified.
- No 2026 input is opened and no temporal-test metric is generated.
- Current completion means locally generated and checked; it does not mean the updated PR was uploaded or merged.
