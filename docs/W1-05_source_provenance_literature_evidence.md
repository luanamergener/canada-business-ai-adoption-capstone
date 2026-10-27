# DAMO-699-2 Capstone — Source Provenance and Literature Evidence
**Owner:** Angelyza Antonio (Angel)  
**Project:** *Predictive Analytics of Artificial Intelligence Adoption Across Canadian Business Segments*  
**Deliverable:** W1-05 — source provenance and literature evidence  
**Status:** Revised working document; dedicated literature synthesis scheduled for W2-05

## 1. Research context and evidence boundary

The project examines aggregate AI adoption across Canadian province/territory–industry segments. The proposal reports that the proportion of Canadian businesses using AI to produce goods or deliver services rose from 6.1% in Q2 2024 to 12.2% in Q2 2025 and 19.2% in Q2 2026 (Do et al., 2026). These national figures motivate the study, but they do not describe every province/territory–industry segment. The project therefore focuses on comparable segment-level adoption patterns rather than relying on national averages alone.

The primary research question is: **To what extent do prior AI use, industry, and province or territory account for variation in subsequent aggregate adoption rates, and how accurately can they predict a later comparable cycle?** The intended contribution is reproducible evidence about adoption gaps and whether prior aggregate information adds predictive value beyond a persistence benchmark. The project does not assume that predictive improvement will be achieved, that adoption differences are causal, or that lower adoption automatically demonstrates unmet need.

The unit of analysis is Province/Territory × Industry × Year. The proposal identifies 13 provinces/territories, 16 CSBC industries, and three annual periods, yielding 624 candidate segment-year keys. Structural alignment across source-table families is not evidence that all cells are observable or suitable for modeling. Quality flags, suppression, denominators, timing, and revisions constrain which observations can be compared.

## 2. Source provenance and roles

The source register (`source_register.csv`) records the official Statistics Canada tables and publications cited in the proposal, their analytical role, the population or measure they describe, and relevant limitations. The main source families are:

- **Actual AI use:** Q2 tables for 2024, 2025, and 2026 provide past-12-month adoption measures. These support comparable adoption summaries and the development/temporal-test design.
- **Planned AI use:** Q3 tables describe intentions for the following 12 months. Planned use is not equivalent to completed adoption, and Q3 2026 information cannot be used to predict Q2 2026.
- **Reasons for not planning AI use:** These measures apply only to businesses not planning to use AI. They are conditional profiles, not rates for all businesses.
- **Intended organizational changes:** These measures apply to businesses planning AI use and describe intentions, not completed changes.
- **Canadian Business Counts:** These provide business-count context. The proposal explicitly cautions that they are not CSBC respondent counts or survey weights and that NAICS/population differences and official warnings limit time-series interpretation.
- **GDP and productivity:** The proposal treats these as descriptive context because publication timing and revised vintages fail the historical availability checks for prediction.

The source register records the 17 Statistics Canada table references identified in the project proposal. According to the review confirmation for PR #1, the 17 table IDs and titles have been verified against the W1-04 catalogue; the catalogue also records the release dates for the survey tables. This verification is limited to the metadata documented in that catalogue. URLs and any remaining bibliographic details should be treated as verified only where supporting evidence has been recorded.

## 3. Preliminary analytical evidence supplied in the proposal

The proposal describes the audit and development comparisons as preliminary feasibility work. For the primary Core architecture—prior Q2 actual use, geography, and industry—the A–D design contains 156 development observations for 2024→2025 and 146 observations reserved for the 2025→2026 temporal test. The 2026 segment-level outcomes are not to be used for feature, model, hyperparameter, or threshold selection; the test is planned as a one-time evaluation after model freeze.

The proposal-reported preliminary results indicate that the Core Linear model's MAE is 4.568 percentage points compared with 4.469 for persistence. Linear therefore does not currently outperform persistence on MAE, although its reported RMSE is lower (6.334 compared with 7.169). These results do not establish practical predictive value; the proposal says meaningful improvement must be judged against a stakeholder-reviewed tolerance. Incremental feature comparisons using planned use and business counts did not meet the stated feasibility rule, and Ridge B produced negative predictions. The frozen Core architecture and Linear challenger should therefore be described accurately, with persistence retained as the primary benchmark.

The proposal also reports an exploratory 2025 non-planning barrier profile with a two-cluster solution under the stated checks. The proposal itself limits interpretation: these are conditional aggregate profiles, not confirmed business types. Other years and organizational-change profiles did not support robust segmentation. These exploratory results should not be promoted into definitive business categories.

## 4. Literature evidence: current status and next work

The project proposal cites official statistical sources and an analytical publication by Do, Sood, and Johnston (2026). The current evidence base does not yet document a dedicated synthesis of peer-reviewed research on business AI adoption, adoption drivers, diffusion, barriers, or policy interventions. Accordingly, this deliverable does not claim that a systematic literature review or dedicated academic literature synthesis has been completed.

The dedicated literature review and synthesis are scheduled for W2-05. The planned review will examine:

1. Business-level AI adoption and diffusion.
2. Organizational, workforce, cost, knowledge, privacy and security, and infrastructure factors associated with adoption.
3. Responsible interpretation of aggregate adoption indicators for regional and industry policy.
4. Prediction benchmarks, temporal validation, and the limitations of short time series.

For each source included in the W2-05 synthesis, the team will record its bibliographic details, research setting and population, method, findings reported by the authors, limitations, and relevance to the research question. Claims will be attributed to sources only where the cited evidence supports them. Published Statistics Canada estimates, findings from external research, and results from the team's own analyses will remain clearly distinguished.

## 5. Interpretation safeguards

The source and literature review should preserve these project-specific safeguards:

- Do not treat missing or suppressed values as zero, or reconstruct suppressed cells.
- Preserve quality flags and the source denominator; do not treat survey quality letters as exact variances or covariance.
- Do not treat national totals or marginal size, age, and urban/rural categories as independent province/territory–industry observations.
- Keep conditional Q3 reasons and intended changes separate from overall actual-use rates.
- Do not use post-cutoff or revised GDP/productivity information as predictors.
- Avoid causal claims, unsupported significance tests, and long-term forecasting claims from only three annual periods.
- Treat lower adoption as a reason to ask further questions, not as proof of unmet support need.

## References

Do, V., Sood, S., & Johnston, C. (2026, June 11). *Analysis on artificial intelligence use by businesses in Canada, second quarter of 2026*. Statistics Canada. https://www150.statcan.gc.ca/n1/pub/11-621-m/11-621-m2026010-eng.htm

Statistics Canada. (2024a). *Canadian Business Counts, with employees, June 2024* (Table 33-10-0761-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310076101

Statistics Canada. (2024b). *Changes business or organization will make when using artificial intelligence (AI) to produce goods or deliver services, third quarter of 2024* (Table 33-10-0881-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310088101

Statistics Canada. (2024c). *Reasons business or organization does not plan to use artificial intelligence (AI) in producing goods or delivering services over the next 12 months, third quarter of 2024* (Table 33-10-0879-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310087901

Statistics Canada. (2024d). *Use of artificial intelligence (AI) by businesses or organizations in producing goods or delivering services over the next 12 months, third quarter of 2024* (Table 33-10-0878-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310087801

Statistics Canada. (2024e). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2024* (Table 33-10-0825-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501

Statistics Canada. (2025a). *Canadian Business Counts, with employees, June 2025* (Table 33-10-1014-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310101401

Statistics Canada. (2025b). *Changes businesses or organizations will make when using artificial intelligence (AI) to produce goods or deliver services, third quarter of 2025* (Table 33-10-1048-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310104801

Statistics Canada. (2025c, May 1). *Gross domestic product by industry: Provinces and territories, 2024*. The Daily. https://www150.statcan.gc.ca/n1/daily-quotidien/250501/dq250501a-eng.pdf

Statistics Canada. (2025d, May 20). *Hours worked and labour productivity in the provinces and the territories, 2024 (preliminary)*. The Daily. https://www150.statcan.gc.ca/n1/daily-quotidien/250520/dq250520b-eng.htm

Statistics Canada. (2025e). *Reasons business or organization does not plan to use artificial intelligence (AI) in producing goods or delivering services over the next 12 months, third quarter of 2025* (Table 33-10-1046-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310104601

Statistics Canada. (2025f). *Use of artificial intelligence (AI) by businesses or organizations in producing goods or delivering services over the next 12 months, third quarter of 2025* (Table 33-10-1045-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310104501

Statistics Canada. (2025g). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2025* (Table 33-10-1004-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401

Statistics Canada. (2026a). *Canadian Business Counts, with employees, June 2026* (Table 33-10-1174-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117401

Statistics Canada. (2026b). *Changes businesses or organizations will make when using artificial intelligence to produce goods or deliver services, third quarter of 2026* (Table 33-10-1210-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310121001

Statistics Canada. (2026c). *Gross domestic product (GDP) at basic prices, by industry, provinces and territories* (Table 36-10-0711-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610071101

Statistics Canada. (2026d, June 26). *Hours worked and labour productivity in the provinces and the territories, 2011 to 2024 (updated data) and 2025 (preliminary)*. The Daily. https://www150.statcan.gc.ca/n1/daily-quotidien/260626/dq260626f-eng.htm

Statistics Canada. (2026e). *Labour productivity and related measures, by province, territory, and industry* (Table 36-10-0713-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610071301

Statistics Canada. (2026f). *Reasons business or organization does not plan to use artificial intelligence in producing goods or delivering services over the next 12 months, third quarter of 2026* (Table 33-10-1208-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310120801

Statistics Canada. (2026g). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2026* (Table 33-10-1167-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310116701

Statistics Canada. (2026h). *Use of artificial intelligence by businesses or organizations in producing goods or delivering services over the next 12 months, third quarter of 2026* (Table 33-10-1207-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310120701
