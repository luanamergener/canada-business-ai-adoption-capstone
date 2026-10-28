# W2-06: Findings-to-Decisions Matrix Memo

## Purpose

This memo documents how potential findings from the analysis of artificial intelligence (AI) adoption across Canadian business segments could inform stakeholder questions and future decisions. The accompanying `outputs/decision_matrix.csv` identifies ten candidate findings, possible actions if those findings are confirmed, important caveats, and external evidence needed before decisions are made.

The matrix is a decision-support planning artifact. It does not establish that the candidate findings are confirmed, that a particular business segment needs intervention, or that a proposed intervention would be effective.

## How to Interpret the Matrix

Each row links a research question or potential finding to relevant stakeholders and a possible next step. The `decision_status` field distinguishes exploratory questions from claims that require validation or additional evidence.

- **Exploratory:** Use the question to guide analysis and generate hypotheses, not to make definitive recommendations.
- **Needs validation:** Confirm the data, definitions, uncertainty, and supporting evidence before drawing conclusions.
- **Descriptive only:** Describe observed patterns without assuming they will continue or generalize to future periods.
- **Conditional evidence:** Interpret the result only for the population and denominator to which the survey question applies.
- **Not established:** Require an appropriate evaluation before concluding that a model improves predictive performance.
- **Out of scope until evidence is available:** Do not make a claim or recommendation without the necessary linked outcome data and a defensible evaluation design.

These labels are working classifications and should be updated as the analysis and validation progress.

## Decision Principles

### 1. Separate evidence from recommendations

Observed differences in AI adoption do not, by themselves, establish why the differences exist or whether a business segment needs additional support. Recommendations should remain conditional until relevant external evidence and stakeholder input are available.

### 2. Preserve definitions and data quality

Compare consistent reporting periods and segment definitions. Review denominators, suppression indicators, missing values, and data-quality flags. Suppressed or unavailable values must not be interpreted as zero adoption.

### 3. Distinguish actual use from planned use

Reported AI use and plans for future adoption represent different measures. They should be analyzed and reported separately. Planned adoption in a future period must not be used to predict an earlier outcome, because that would introduce temporal information that would not have been available at prediction time.

### 4. Respect survey question populations

Responses about reasons for not planning to use AI apply to the businesses eligible for that question, not necessarily to all businesses. Similarly, reported organizational changes apply to the businesses asked about planned AI-related changes. These responses do not prove that implementation occurred or that a particular intervention is needed.

### 5. Apply appropriate predictive-model evaluation

A predictive model should be compared against a simple persistence benchmark using a defensible temporal evaluation. Only predictors available at the time of prediction should be included. With only three annual Q2 observations, evidence of generalization across time will be limited; conclusions should reflect this constraint.

### 6. Treat clusters as exploratory

Clusters may help identify similar observed adoption patterns, but their interpretation depends on feature selection, scaling, and modeling choices. They should not be presented as definitive or naturally occurring business categories without external validation and stakeholder interpretation.

### 7. Avoid unsupported causal claims

Observed associations between AI adoption and productivity or business performance do not establish causation. Any such analysis requires appropriate linked outcome data and a defensible evaluation design. Contextual economic measures should not be used as predictive features unless their historical availability and relevance at prediction time are justified.

## Prioritization and Next Steps

1. Validate source tables, reporting periods, segment definitions, denominators, suppression indicators, and quality flags.
2. Produce traceable charts or tables for each reported exploratory finding, with a clear caveat and explanation of its decision relevance.
3. Separate descriptive analysis of adoption patterns from predictive modeling and exploratory clustering.
4. Establish a persistence benchmark and temporal evaluation approach before making claims about predictive performance.
5. Seek external evidence and stakeholder input to investigate possible adoption barriers, capability needs, and business outcomes.
6. Update the matrix as evidence is confirmed, revised, or found insufficient.
7. Make funding, training, or program recommendations only when the evidence supports the proposed action and the relevant stakeholders have validated the need.

## Limitations

This matrix organizes potential questions and decision pathways; it is not a substitute for empirical results or stakeholder consultation. Adoption differences are descriptive unless supported by further evidence. The limited number of annual observations constrains temporal model validation, and survey responses must be interpreted within their eligible populations. Productivity and business-performance claims remain outside the current scope until suitable linked evidence and an appropriate evaluation design are available.

## Intended Audience

The matrix is intended for the capstone analytics team, policy analysts, business support organizations, industry associations, workforce development organizations, economic development teams, and researchers. Its purpose is to support transparent, cautious, and evidence-based follow-up—not to prescribe interventions before the evidence is established.