# US-03 and US-04 integration decisions and checklist

Carlos Villarreal | October 22, 2026, America/Toronto | Local only

## Evidence and responsibility

The local analytical baseline is the validated Revision 3 review payload. The approved 35-file mapping has been applied to the team's intended top-level directories: `notebooks/`, `src/`, `docs/`, and `outputs/`. Carlos's later-week private academic drafts remain outside this PR. No separate contributions directory is used. Historical review packages and the original analytical archive remain unchanged.

The GitHub reference is main commit `41e79c9b3cb93e398655982e5044161c192821f2`, verified during the preceding read-only review. Main was fetched again during PR preparation and still resolves to that commit. No existing teammate contribution is changed; Taiga was not accessed or modified.

Week 5 ownership is taken from page 9 of `DAMO699_FINAL_Excellence_Equal_Team_Plan (1).pdf`: Carlos prepares data/methods and representativeness (W5-03) and verifies numerical claims (W5-04); Fernando owns the results/contribution section; Angelyza owns introduction/literature and ethics/limitations; Luana owns conclusions/recommendations and dashboard/poster. The earlier audit's conflicting Week 5 attribution must not be used to reassign work. This note corrects the interpretation without changing historical evidence or shared files.

## Methodological decisions

| ID | Decision and rationale | Evidence | Revisit condition |
|---|---|---|---|
| D01 | Count domain-year keys separately from transition pairs. A 624-key panel is not a 624-pair retention denominator. | Notebook; selection_counts.csv | Team changes the declared universe or cycle scope |
| D02 | Use all candidate pairs within the same transition/subgroup for retention. Geographic and industry denominators are 16 and 13. | selection_geography.csv; selection_industry.csv | Verified universe changes; never silently shrink to observed rows |
| D03 | Primary retention requires numeric values in both cycles and A–D quality in both. Preserve valid zero and all original status categories. | selection_workflow.py; measurement note | Team explicitly reviews a different quality rule |
| D04 | Nonnumeric exclusion precedes numeric E exclusion; overlapping reason flags are not additive partitions. | selection_exclusive.csv; selection_reasons.csv | Rule changes or discrepancy in independent reconciliation |
| D05 | Read temporal data only through explicit keys, quality and Boolean eligibility projections. Numeric availability is inherited, not verified from held-out outcomes. | Config allowlists; notebook field-access log | No expansion in this contribution without separate authorization |
| D06 | Keep overall use, plans, No-planner reasons and Yes-planner changes separate. Quality bands are percentage-scale SE bands, not exact variances or precision weights. | Six existing questionnaire checks; 98-entry dictionary | Source wording/routing or measurement review changes |
| D07 | Treat retained-domain averages as unweighted summaries. Unknown excluded outcomes prevent complete bias quantification; no missingness mechanism, causal effect or policy need is established. | selection_observed.csv; academic draft | New legitimate evidence and independent methods review |
| D08 | Validate exact source versions and retain original retrieval dates as unknown when evidence is absent. Current economic releases do not prove historical predictive availability. | Immutable 145-file baseline; measurement_validation.json | Authoritative historical source/retrieval evidence arrives |
| D09 | Scope script safety and execution hashes to Carlos's explicit file list. Team modeling scripts elsewhere in src must not be blocked by this contribution's no-model constraint. | SCOPED_SCRIPTS; final_checks.json | Carlos adds an owned script or ownership changes |
| D10 | Do not adopt a new handoff merely because metadata reconcile. Compatible metadata still require provenance and independent review. | reconcile_handoff.py | Actual versioned handoff and reviewer decision |

## Integration checklist

### Refresh before the next integration session

- [ ] Read the latest team README, main SHA, relevant branches and pull requests. Compare changed paths and schemas before executing any new inputs; do not open held-out outcome values.
- [ ] Inspect relevant story updates read-only if authorized access is available. Record actual evidence dates; do not reuse a stale status as a current observation.
- [ ] Check proposed destination paths for collisions. Preserve the team's README, source register, colleagues' files and shared report.
- [ ] Record a new input version separately. Keep Revision 3 and the original fingerprint baseline immutable; do not overwrite the baseline to accept source drift.

### Fernando US-01 and US-02

- [ ] Obtain actual version/commit, source/retrieval provenance, construction/validation notes and the declared inclusion/exclusion rule.
- [ ] Obtain a full-candidate coverage metadata export and an all-candidate transition metadata export, including exclusions. Follow the exact safe schema in `US-03_US-04_reproducibility.md`; do not supply outcome or numeric predictor columns.
- [ ] Obtain relative manifest paths, SHA-256 hashes and explicit column mappings where needed. Unknown source dates stay unknown.
- [ ] Run `python src/reconcile_handoff.py --manifest /absolute/path/to/actual_manifest.json` with the documented external archive environment variable. Do not redirect config automatically.
- [ ] Investigate differences in keys, quality, lags, flags and denominators. The local 156/146 counts are references to compare, never targets to force onto Fernando's results.
- [ ] Reproduce affected diagnostics against an explicitly reviewed input version; preserve the old result set and independent review record. Metadata checks do not validate his entire construction or numerical outcomes.

### Angelyza and Luana

- [ ] Angelyza independently reviews measurement wording, conditional denominators, quality semantics, exclusion precedence and bounded interpretation. Carlos's dictionary complements her source register; reconcile field/source IDs without overwriting it.
- [ ] Angelyza confirms how Carlos's limitation evidence fits her ethics/limitations section. No institutional/TCPS completion is inferred.
- [ ] Luana confirms style, readability and final figure/table numbering. Use the existing PNG/SVG assets and backing tables; the current numbers are local labels.
- [ ] Luana/team editor aligns the shared report template and bibliography. Reconcile APA author-year suffixes before inserting text.

### Publication and acceptance

- [ ] Refresh GitHub again immediately before preparing an eventual change set.
- [ ] Obtain Carlos's explicit publication approval for the actual proposed files. Approval of local restructuring is not publication approval.
- [ ] Obtain team review according to the agreed workflow before merge/acceptance. Do not mark a story Closed or Approved based on local tests.

## Professor feedback and scope

| Feedback theme | Contribution now available | Remaining team gate |
|---|---|---|
| Limited temporal history | Explicit three-cycle/two-transition limits and no long-term claims | Accepted final report and evaluation narrative |
| Stakeholder decisions | Clear statement that coverage alone does not identify policy need | Fernando's supported results; stakeholder context and Luana's conditional recommendations |
| Representativeness | Geographic/industry counts, denominators, exclusions and unknown outcomes | Fernando reconciliation and Angelyza review |
| Analytical contribution | This contribution supplies data-quality prerequisites only | Benchmark/model evidence belongs to later authorized work |
| Exploratory clustering | No clustering conclusion is made | Responsible teammates' supported stability/coverage work |
| Nontechnical communication | Existing concise paragraph and accessible figure caveats | Final report/dashboard/poster integration |

The feedback evidence is the existing October 22 audit of the October 15 LMS feedback. This is a scoped response, not a claim of complete professor acceptance.

## Work that reduces later-week workload

Completed now: draft W5-03 methods text; a scoped W5-04 numeric audit for the two draft tables; repaired figure links; explicit decision log; reusable metadata rejection tests; input/hash traceability. These can be updated rather than recreated after the handoff.

Next useful local work, without duplicating colleagues: extend the numerical audit when new team-reviewed tables are supplied; review metadata/schema changes through the adapter; resolve reviewer comments against versioned evidence. Full shared-report numerical certification, final representativeness claims and accepted integration require the actual team artifacts. No predictive training, tuning or temporal scoring is part of this work.
