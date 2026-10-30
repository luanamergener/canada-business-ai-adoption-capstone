# DAMO-699-2 Capstone — Stakeholder Decision Framework
**Owner:** Angelyza Antonio (Angel)  
**Deliverable:** W1-06 — define stakeholder decisions and ethics checks  
**Status:** Version 1 working draft based on the supplied proposal and execution plan

## 1. Purpose

This framework connects the project’s aggregate AI-adoption evidence to possible stakeholder decisions without assuming that lower adoption proves an unmet need. The project evaluates comparable adoption gaps and whether prior adoption, geography, and industry predict a later comparable cycle. The evidence can support prioritization of questions and further investigation; it does not by itself establish causes, firm-level needs, or intervention effectiveness.

## 2. Stakeholders, decisions, evidence, and safeguards

| Stakeholder | Decision question / possible use | Evidence required from the project | Additional evidence needed before action | Interpretation safeguard |
|---|---|---|---|---|
| Provincial policymakers | Which province/territory–industry segments warrant closer readiness assessment? | Comparable Q2 actual-use rates; percentage-point gaps and within-domain changes; coverage and quality indicators; regional error summaries | Local readiness assessments, program participation, business needs, workforce and infrastructure evidence, and stakeholder consultation | A low rate alone is not evidence of unmet support need; avoid causal interpretation |
| Economic-development organizations | Where should analysts investigate possible barriers or differences in adoption? | Adoption gaps, quality/suppression visibility, observed-versus-predicted comparisons, and uncertainty | Local business engagement and independent evidence about barriers and enabling conditions | Do not infer an intervention priority from rank alone; assess comparability and missingness |
| Industry associations | Which industry-specific questions should be explored with member businesses? | Industry patterns, change over time, and documented limits in segment coverage | Member surveys or consultation, business-size composition, and context about sector-specific use cases | Aggregate segment estimates do not describe every firm or member |
| Workforce organizations | Is there evidence to investigate skills-development needs? | Conditional skills-related reason profiles among businesses not planning AI use; relevant adoption patterns | Direct workforce skills assessment, employer consultation, role/task analysis, and evaluation of existing training access | Conditional profiles do not represent all businesses; do not prescribe training from low adoption alone |
| Research/project team | Does prior aggregate information add predictive value beyond persistence? | Matched-sample MAE/RMSE, grouped validation, frozen one-time temporal test, regional diagnostics, and sensitivity checks | Stakeholder-reviewed error tolerance and further cycles/data for stability | Report negative or inconclusive results honestly; no long-term forecast claims from three periods |

## 3. Candidate findings-to-decisions logic

| Candidate finding (to be confirmed in final analysis) | Potential stakeholder implication | Uncertainty / evidence gap | Responsible next step |
|---|---|---|---|
| A segment has a comparatively low observed adoption rate | Consider whether a readiness assessment or further investigation is warranted | Quality band, suppression, denominator, population composition, and whether the gap is persistent | Verify comparability and seek local evidence before selecting an intervention |
| A segment shows a change between Q2 years | Ask what may explain the change and whether it is stable | Only three periods; sample error and changes in data availability | Describe the observed change without causal claims; seek corroborating evidence |
| Prior adoption plus region/industry does not beat persistence on a stakeholder-relevant metric | Use the simple benchmark and focus on descriptive evidence rather than claiming predictive benefit | One development transition and one temporal test; only 146 Core A–D test observations | Complete the frozen test once; report all metrics and limits without retuning to test results |
| Conditional non-planning profiles show skills, cost, knowledge, or privacy/security responses | Identify targeted questions for consultation or readiness assessment | Responses apply only to businesses not planning AI use; profiles are aggregate and conditional | Validate through stakeholder engagement; do not label clusters as definitive business types |
| Planned use differs from actual use | Treat intentions as a separate contextual signal | Intentions are not completed adoption; Q3 timing differs from Q2 | Keep the measure and denominator separate; respect temporal availability |
| Coverage or quality differs across regions/industries | Flag where evidence is weaker or unavailable | Suppressed and excluded outcomes may be systematically different | Publish coverage alongside findings; do not impute missing values as zero |

These are decision scenarios, not claims that the findings have already been confirmed.

## 4. Proposed communication format

For each finding used in the report, dashboard, poster, or presentation, communicate:

1. **What was observed:** state the metric, period, segment, denominator, and quality caveat.
2. **What it may mean:** explain the bounded interpretation without claiming causality.
3. **What remains uncertain:** identify missingness, sample/quality limits, timing, and model limitations.
4. **What decision it could inform:** frame an assessment or investigation question, not an automatic funding/training decision.
5. **What additional evidence is required:** specify consultation, local data, or validation needed before action.

## 5. Project-specific guardrails

- Core predictive architecture: prior Q2 actual AI use + province/territory + industry.
- Persistence is the primary benchmark; the proposal’s preliminary Core Linear MAE (4.568 percentage points) is higher than persistence MAE (4.469).
- The 2026 temporal test remains sealed from feature/model selection and is evaluated once after the model is frozen.
- Q3 reasons are conditional on businesses not planning AI use; Q3 changes are conditional on businesses planning AI use.
- Q3 2026 information cannot predict Q2 2026.
- GDP/productivity are descriptive context only under the proposal’s historical-availability assessment.
- Three annual periods constrain stability and generalizability; no strong long-term forecasting claims.
- No causal claims, unsupported significance tests, invented precision weights, reconstructed suppressed cells, or imputation of missing cells as zero.
- A clustering solution may be omitted if stability and interpretability do not support retaining it.

## 6. Questions for stakeholder review

Before recommendations are finalized, ask stakeholders:
- Which decision would a segment-level adoption comparison realistically inform?
- What error size or improvement over persistence would be meaningful for that decision?
- What local evidence would be required before considering an intervention?
- How should uncertainty, suppression, and low coverage be shown so users do not overinterpret the dashboard?
- Which outcomes would demonstrate that a follow-up assessment or intervention was useful?

Stakeholder answers should be documented as feedback; they should not be represented as already obtained.
