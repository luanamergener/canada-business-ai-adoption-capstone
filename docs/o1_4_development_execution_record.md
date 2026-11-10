# Current execution outcome — 2026-11-09

The following draft is preserved as historical preparation, not adopted approval. Fernando subsequently explicitly instructed the development-only execution with actual operational departures disclosed. M0–M3 were executed on both real populations and M3 reconciled. See `config/o1_4_development_execution.json`, the nested provenance and `o1_4_nested_model_comparison.md`. W1-02 remains unchanged; compliance, independent readiness signoff and a team exception are not claimed. The old draft decision below was not adopted or used as authority. The separate exact user-instruction record was used.

## Historical draft retained

# Proposed O1.4 development execution record

## Decision and ownership

DRAFT — NOT APPROVED; execution disabled. Prepared 2026-11-09 after read-only inspection of PR25 head d9ea55c0994234b9397c82545ed38ec0260937e8 and PR27 head 9c7c99a16ac1051ec592876f5d85689a6cdc25dd.

Proposed operator: Fernando Vera (fervera). Actual model-running OS identity and environment: not approved or independently verified. Dataset custodian/environment operator: pending explicit acceptance; this record assigns neither role to Carlos nor any other teammate. Independent readiness reviewer: pending recorded acceptance/signoff under the applicable protocol. This is a preparation record, not a machine-readable approval file and not permission to execute.

## Applicable decision

Protocol: [W1-02 reviewer evaluation protocol](W1-02_reviewer_evaluation_protocol.md), readiness requirements and practical setup. [Luana's team proposal](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/25#issuecomment-6733970301) explicitly says “Proposed for agreement; not yet adopted”. Neither limited collective use of historical results nor a revised procedure for future development fits is established by that proposal. The current PR25 execution_review.json records NOT_VERIFIED and PARTIALLY_OPEN_OPERATIONAL_EVIDENCE_NOT_VERIFIED. Historical deviation remains disclosed; no retrospective authorization is asserted.

## Exact proposed analytical scope

Accepted release: development-panel-v1, accepted/frozen canonical Git objects at 3c503f16c3bc0c41ac2abcf69a689667f7dc8818. Historical authoritative Core: PR25 c31b5be1dce53448431a602132520f420c551b38. Separate primary_AD (156) and sensitivity_AE (193) matched segments; exact membership and endpoints must be checked before fitting.

- M0: AI_2025 ~ 1 + AI_2024.
- M1: AI_2025 ~ 1 + AI_2024 + geography.
- M2: AI_2025 ~ 1 + AI_2024 + industry.
- M3: AI_2025 ~ 1 + AI_2024 + geography + industry; temporary validation reproduction only.

Additive unweighted OLS, same observations within each population, geography reference 10, industry reference 11, original Core coding and scaling. M0–M2 remove columns from the same full design. No change to historical artifacts, no model selection, no Ridge, no synthetic inputs, no Q3 substitution and no protected Q2 2026 inputs/evaluation.

## Required exact input bytes

The following fingerprints are from the immutable historical modeling manifest. Canonical panel, lineage and acceptance hashes were independently verified against accepted Git objects during preparation. Transition hashes below remain pinned requirements for the future execution bundle; the complete seven-file bundle has not been materialized or independently validated for a new run here.

| Role | Filename | Required SHA-256 |
| --- | --- | --- |
| acceptance | `cleaned_analytical_dataset_manifest.json` | `16ba7fc39cbd475184eb98e5d5010003b8920d3c92972ea2638e94978393e9e0` |
| lineage | `cleaned_analytical_dataset_lineage.csv` | `77ed76aa191aee730ffed35aa6f87a878fc3d143b3065fddb1bc4df645fd958b` |
| pairs | `transition_pairs.csv` | `9f2be049ba311fe1444988b421fb838ad5055a32b07ddbd9eab3d6e6063cdbb1` |
| panel | `cleaned_analytical_dataset.csv` | `4f5201151cbb2277fbc789d36e153b30e8e462823dc4187dc6dd2a33d0daa48a` |
| primary | `development.csv` | `ababa3b953bb501770e73debc0f923cddba0f91a1c567f67e32640347cf98b3e` |
| sensitivity | `sensitivity_development.csv` | `0611592a4186922d052ae8a56a81055bcd23fa233375fdfa2c06b871d4178ae2` |
| transitions | `transition_manifest.json` | `e650ce7bc7350db96f7a25064c6eb62e2043933d7c58d17728330c1191f55238` |

Canonical paths: data/processed/. Primary, sensitivity and pair exports: data/interim/week3_transitions_provisional_v4/. Exact accepted-run transition manifest: data/reference/week4_modeling/transition_manifest.json in reviewed PR25. Preserve Git-object bytes: this checkout's canonical working files can have CRLF and therefore must not be assumed byte-identical. Do not rewrite frozen files. Source/result configuration and code fingerprints remain in the original modeling manifest.

## Control checklist

| Requirement | Current evidence / status | Before execution |
| --- | --- | --- |
| Dataset acceptance/freeze | Recorded release and canonical Git-object hashes verified | Verify complete exact-byte input bundle and runtime allowlist independently |
| Scope and membership | Pinned historical exports validate 156/193 unique segments | Reconcile actual supplied inputs and exact endpoints before fitting |
| Future development procedure | No adopted amendment found in current PR25 discussion | Record applicable adopted procedure; absent amendment, retain W1-02 requirements |
| Operator and custody | Fernando proposed; independent custody/operator acceptance absent | Obtain explicit role acceptance and evidence location |
| Actual OS identity/environment | Not verified for a model-running session | Reviewer records actual principal, runtime/dependencies, mounts/ACL and shared-folder boundary |
| Denied-file and offline-network checks | No execution-specific evidence established | Complete protocol checks under actual identity, with custodian-confirmed locations; private evidence outside Git |
| Independent readiness approval | No execution-specific signoff found | Reviewer signs evidence and explicit M0–M3 scope before any fit |
| Runtime authorization registration | Code pin remains None | After review only, register exact approved record digest; JSON/hash alone does not establish isolation |
| Protected temporal evaluation | Excluded | Remains excluded; separate protocol/approvals required |

Do not add private protected paths, labels or credentials to this document. References to independently held evidence are sufficient for the public record; the evidence itself must exist and be reviewed. No access/network probes were performed during this preparation.

## Minimum approval needed

The team must record whether W1-02 remains applicable or adopt a development-specific amendment before execution. Under the unchanged protocol, obtain accepted custody/operator roles, independently approved bundle/source digests, actual OS identity/mount/ACL evidence, denied-file/network evidence and independent readiness signoff. The historical protocol names Carlos as the proposed reviewer/operator arrangement conditionally, not as an accepted custodian. Confirm the accepted arrangement rather than assigning it unilaterally. No four-member temporal-test approval is inferred or requested for these development fits; any applicable team agreement on the development procedure must be recorded explicitly.

The execution-specific approval must reference this scope, exact input fingerprints, actual principal/runtime, applicable protocol and independent evidence. This draft cannot satisfy that requirement. Once reviewed, the existing runner must still reconcile M3 coefficients, fitted values, rank, SSE and R2 within reviewed tolerances before accepting any reduced-model comparison.

## Proposed decision for explicit adoption — not adopted

The following text is a proposal for team/reviewer consideration, not a recorded agreement or authorization:

> We accept use of the preserved PR25 2024–2025 development results for descriptive development comparison and O1.4 interpretation, with the documented historical operational limitation retained. This does not retrospectively establish isolation or authorize another execution. For Fernando's new O1.4 M0–M3 comparison, W1-02 remains applicable unless a separate development-specific amendment is explicitly adopted. Fernando is the proposed model-running operator. Before fitting, the accepted custodian/environment operator and independent readiness reviewer must be identified, the exact development-only bundle and reviewed code/dependencies approved, and actual identity, mount/ACL, denied-file/network and independent signoff evidence recorded. Execution is authorized only after the reviewer records that these requirements are satisfied for this specific runtime and scope. Protected 2026 outcomes and temporal evaluation remain excluded; no historical model or frozen data may be changed.

To adopt and complete this record, record the actual decision reference/date and participants, accepted role holders, evidence references and independent readiness signoff. None is filled in or presumed here. If the team chooses a lighter development-specific procedure instead, its exact amendment, approval authority and required evidence must be recorded separately before this gate can be reassessed. Approval of historical-result use alone cannot enable new fits.

## Planned reproducibility and dashboard handoff

See [nested comparison methodology](o1_4_nested_model_comparison.md) for commands and dependencies. Safe now: python -B -m src.o1_4_nested_models --check-reference. The --execute route remains locked. Future output tables have eight model rows and ten comparison rows, separate populations, n, predictor blocks, R2/adjusted R2, comparison type, decimal delta R2 and percentage points of variance explained. Actual results/provenance require authorized execution and reconciliation; none is produced by this record.

Recommended displays after validation: side-by-side M0–M3 R2 by population; separate joint/conditional/sequential incremental-variation bars; primary/sensitivity paired comparisons. Label variance-explained units explicitly, not AI-adoption percentage points. Conditional gains are not additive; sequential gains depend on order. No causal, significance, population-weighted or future-prediction claim is supported by R2 alone.


## Recorded reporting acceptance

[Angelyza's review and acceptance](https://github.com/luanamergener/canada-business-ai-adoption-capstone/pull/27#pullrequestreview-5830557362) records her agreement to use the existing O1.4 development results for reporting with the documented execution limitation retained.

The historical source pin remains c31b5be1dce53448431a602132520f420c551b38. This reporting acceptance does not retrospectively establish W1-02 compliance, represent additional members' approval, or authorize further model fitting or protected 2026 evaluation. Historical execution records and analytical outputs remain unchanged.
