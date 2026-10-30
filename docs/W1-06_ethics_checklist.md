# DAMO-699-2 Capstone — Ethics and Source-Use Checklist
**Owner:** Angelyza Antonio (Angel)  
**Deliverable:** W1-06 — ethics checklist  
**Status:** Working checklist; completion status must be verified by the team

## A. Training and institutional requirements

- [ ] Confirm each team member’s required TCPS certification status from the actual certificate or institutional record.
- [ ] Confirm with the supervisor/course instructions whether any additional institutional ethics or data-use requirements apply.
- [ ] Do not write “TCPS completed” for any person until evidence has been checked.
- [ ] Record who checked the requirement, date checked, and evidence location.

## B. Data provenance and permitted use

- [ ] Preserve original downloaded source files unchanged.
- [ ] Record source URLs, retrieval/release metadata available to the team, file hashes, and transformation scripts.
- [ ] Attribute Statistics Canada data and publications using APA 7 and follow applicable Statistics Canada licensing terms.
- [ ] Maintain a data dictionary that records source, timing, unit, quality flag, denominator, and eligibility for each variable.
- [ ] Verify that any table title, table number, URL, publication date, and reference are correct before final submission.

## C. Privacy, suppression, and population definitions

- [ ] Use aggregate data as described in the proposal; do not attempt to identify individual businesses.
- [ ] Do not reconstruct or infer suppressed cells.
- [ ] Preserve missing, unavailable, and suppressed values as missing; do not convert them to zero.
- [ ] Keep actual use, planned use, reasons for not planning, and intended changes in separate datasets or clearly distinguished measures.
- [ ] Display conditional populations and denominators for reasons and intended-change profiles.
- [ ] Do not treat Canadian totals or marginal size, age, and urban/rural categories as independent province/territory–industry observations.

## D. Statistical and predictive integrity

- [ ] Use A–D quality estimates as the primary analysis set and report E-quality sensitivity separately as planned.
- [ ] Do not interpret published quality letters as exact variances/covariances or invent precision weights.
- [ ] Do not claim significance without suitable uncertainty and dependence information.
- [ ] Keep post-cutoff/revised GDP and productivity information out of predictive features as specified in the proposal.
- [ ] Do not expose 2026 target relationships, errors, or performance during feature/model/hyperparameter/threshold selection.
- [ ] Document the frozen model and baseline, then run the temporal test once without retuning in response to its outcomes.
- [ ] Report model performance against persistence, including results that do not show improvement.
- [ ] Treat clustering as exploratory and conditional; omit it from central claims if stability/interpretability are inadequate.
- [ ] Avoid causal claims and strong long-term forecasting claims based on only three annual periods.

## E. Stakeholder communication and recommendations

- [ ] Pair findings with the relevant measure, period, denominator, coverage, quality, and caveat.
- [ ] Do not equate low adoption with an unmet need for funding, training, or other support.
- [ ] Frame policy implications as conditional decision guidance or questions for further assessment unless additional evidence supports stronger claims.
- [ ] Distinguish observed results, preliminary feasibility findings, proposed analyses, and future work.
- [ ] Ensure dashboard, figures, report, poster, and presentation use consistent verified numbers.
- [ ] Use accessible labels and plain language; explain uncertainty without implying unsupported precision.

## F. Evidence log

| Item | Status (Not checked / In progress / Verified / Not applicable) | Evidence or file location | Checked by | Date | Notes |
|---|---|---|---|---|---|
| TCPS certification — Angelyza Antonio (Angel) | Not checked | Completion evidence to be supplied, if applicable |  |  | Confirm individually; do not assume completion |
| TCPS certification — Carlos Villarreal | Not checked | Completion evidence to be supplied, if applicable |  |  | Confirm individually; do not assume completion |
| TCPS certification — Fernando Vera | Not checked | Completion evidence to be supplied, if applicable |  |  | Confirm individually; do not assume completion |
| TCPS certification — Luana Mergener | Not checked | Completion evidence to be supplied, if applicable |  |  | Confirm individually; do not assume completion |
| Supervisor/institutional requirements | Not checked | Course or supervisor guidance to be confirmed |  |  | Confirm applicable requirements |
| Statistics Canada licensing and attribution | In progress | Project proposal; `source_register.csv` |  |  | Confirm applicable terms |
| Table IDs, titles, and survey-table release dates | Verified | W1-04 catalogue (PR #1 review confirmation) |  |  | Verification is limited to metadata recorded in the catalogue |
| Source URLs and remaining bibliographic details | In progress | `source_register.csv`; supporting source evidence where recorded |  |  | Do not claim independent verification without supporting evidence |
| Suppression and quality handling | In progress | W1-01 validation evidence (PR #5) |  |  | Preserve missingness and quality flags |
| Temporal test protection | In progress | W1-02 protocol (PR #6) |  |  | Follow the documented temporal-test protocol |
| Final figures and dashboard consistency | Not checked | Final figures and dashboard outputs to be reviewed |  |  | Complete the final QA check |

## Completion note

This checklist records required checks and safeguards. It does not certify that any training, institutional approval, data review, or test-freeze procedure has already been completed.
