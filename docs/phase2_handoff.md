# Phase 2 technical integration handoff — historical snapshot

This English presentation preserves the Phase 2 facts and points to the unchanged machine-readable evidence. The original document is retained in Git at fb3102794ec1c1561a12a3a6732b74de1b533e9f. For subsequent authorized merges and current gates, see [the integration closure handoff](integration_closure_handoff.md). Historical observations below are not claims about current main.

At the end of Phase 2, main was 9efcff3374b11d88f21929f44495488a99d7c4ca. No PR was merged or retargeted during that phase. The original combined candidate remains c18a417fc50db690d8bca18fd6698b5824bdbcac; no omnibus PR against main was created.

| PR | Original base | Tested code head | Ownership |
| --- | --- | --- | --- |
| #25 | main | d9ea55c0994234b9397c82545ed38ec0260937e8 | Existing development modeling contribution |
| #27 | main | 5bc89225dee82686b2623a54bd22cf4e77823423 | Existing adjusted associations and nested comparisons |
| #28 | feature/predictive-modeling at d9ea55c | 885221c66fa4d512af0228f54914f53f696ad0fd | Existing temporal preparation |
| #29 | PR28 at 885221c | bc0dbc5cd550fbec6657a932c207dfccbebe3bb0 | Task 1A synthetic-only CI |
| #30 | PR29 at bc0dbc5 | 6aa9f9e96334d61b290a42e742289ccc48f46828 | Temporal hardening and unapproved metadata validation |
| #31 | PR25 at d9ea55c | fe9021fcefb0cb08c9ffa4a6968f12d97da1b5b1 | No-refit development verification, explicit profiles and pinned environment |
| #32 | PR27 at 5bc8922 | 6822cdb09c2af856a8306f784ad0768645b8e6f8 implementation; fb3102794ec1c1561a12a3a6732b74de1b533e9f complete historical head | Provenance, ownership map and Phase 2 evidence |

The exhaustive commit/file map is docs/phase2_commit_ownership.json. Mixed original commits were not cherry-picked wholesale. The extracted compare_rows, reconcile_history and verify_nested functions preserve their computational AST. Transferred temporal runtime modules and handoff tests retain the c18a417 bytes. The development profile verifies 73 saved files independently of temporal modules; the integrated profile fails if companion contributions are absent.

| Isolated historical head | Windows executed results | Linux CI evidence |
| --- | --- | --- |
| #29 | 28 passed, zero skips | 28 passed and audit-tests successful |
| #30 | 37 passed, zero skips | 33 synthetic tests plus four metadata tests; audit-tests successful |
| #31 | 191 run: 188 passed, three explicit skips | Development profile and audit/modeling checks successful |
| #32 | 77 passed, zero skips | 77 scoped tests and audit-tests successful |
| Combined code af95225bafea3bbaffd35c522104e8319c067252 | 291 run: 288 passed, three skips | 291 run: 289 passed, two skips |

Exact commands, test counts, source/log hashes and job references remain under outputs/validation/phase2/, including ci_verified_counts.json, closure_register.json, integration_sequence.json and retarget_ancestry_proof.json. Local pinned dependencies were reused; no new local installation was claimed. The accepted-input integration ran; Windows symlink and two external legacy-reference cases were explicitly skipped. Final Phase 2 metadata composition a9d43af6b545b73ca350825e4e0d056db29f44a8 passed Actions run 42839049960. This validation-only branch was not main.

The simulated sequence was #25 → #27 → #32 → #31 → #28 → #29 → #30. Simulated conflicts were additive .gitattributes rules; both sides were retained without changing frozen files. Future retargeting required fresh refs, exact heads/bases, dependency ancestry and diff verification. Squash/rebase ancestry changes would require a separately reviewed clean change set; no force-push or shared-history rewrite was proposed.

The historical Phase 2 pending gates were independent review/merge/target verification; the legacy all-year actual/planned metadata handoff or an explicit scope decision; reconciliation of PR28's ready state with its Draft wording; actual custody and private-label mapping acceptance; actual-runtime W1-02 readiness; four freeze decisions for the same candidate and execution arrangement; and separate PREDICT_ONLY and SCORE_ONCE authorization. All 93 preservation hashes and both unapproved temporal packet versions were retained. No protected outcomes were read or real temporal predictions/scores generated during Phase 2. Numerical compatibility did not authenticate historical retrieval vintage, raw-Q3 reproduction or OS isolation.

No stream was CLOSED in the historical Phase 2 register. Final analytical review must distinguish annual and paired samples, A–D and A–E, explanatory R² and out-of-sample performance, and regional holdout and temporal generalization. It must retain aggregate-data, quality-selection, noncausal and survey-uncertainty limitations. Academic reporting and Tableau remained group deliverables.
