# Final authorized technical integration handoff

This snapshot is committed through existing PR30 before its final merge. It does
not invent its own future merge SHA or claim that an unmerged PR is closed.
The authoritative completion receipt is the later PR30 Conversation comment
tagged `FINAL_AUTHORIZED_TECHNICAL_CLOSURE_RECEIPT`, linked to actual final-main CI.
The versioned register records this boundary explicitly.

## Applicable integration authority

Fernando explicitly authorized technical reviews, normal merges and closures.
Voluntary independent GitHub reviews are not a merge requirement unless GitHub
enforces them. The branch API reported main unprotected and required-check
enforcement off; classic protection returned 404 and ruleset enumeration returned
a repository-plan 403. Normal merge operations enforce server-side rules. No
admin bypass, self-approval or impersonated independent review was used.
Earlier handoff recommendations and legacy verifier status labels do not create
an additional technical approval gate. Custody, independent operational readiness,
four-member freeze and separate prediction/scoring authorization remain mandatory.

## Completed merges before this final PR

| PR | Merge commit | Verification |
| --- | --- | --- |
|32|43f6d0f905947ed5204d4a8da53bf3d97e3a599a|77 scoped tests and no-refit provenance on actual main; provenance/audit CI passed|
|31|610d0155b220d20c804dca0e828044decd31d716|200 development tests with 3 explicit skips; actual-main profile tests/no-refit check and CI passed|
|28|4849fa95a00d0cd63f093492cea89b09e39fcf26|28 synthetic tests on actual main; dedicated temporal and saved-development CI passed|

All used normal merge commits. Additive attribute conflicts preserved both sides.
Angelyza's concurrent 8fbbb0c LF-export rules were preserved after Git rejected a
stale push; no force-push or shared-history rewrite occurred. PR29's earlier
feature-base merge is now an ancestor of main through PR28. The original seven
technical PRs are #25, #27, #28, #29, #30, #31 and #32; no replacement or additional PR was created.

## Final PR30 review and correction

The original temporal hardening runtime, tests and draft candidate retain their
reviewed 6aa9f9e bytes. Prediction parses the exact verified coefficient/residual
bytes; all imported runtime modules are pinned; invalid predictions fail before
label access; private labels/results stay outside checkout; and one fixed
custodian receipt consumes a scoring attempt. These are code safeguards, not
authentication of a human approval or operating-system isolation.

The remaining CI defect was selection of the development profile on main. The
existing test runner now has an explicit `complete` profile containing all 26
existing safe suites, with a fail-closed allowlist check. Main and validation
branches select complete tests and integrated no-refit artifact verification.
Incremental feature branches retain the development profile. Only the safe
dependency manifest and 2024–2025 reference JSON were added to sparse checkout.
Inherited DAMO/CAPSTONE source variables are cleared. No raw source archive,
protected outcomes or real temporal execution is introduced.

## Executed final-tree verification before merge

All 501 tests ran: 482 passed and 19 explicit skips. The skips are unavailable
external-source integrations and Windows fixture restrictions; they are not
source authentication or operational-isolation evidence. The integrated saved
artifact verifier passed without refitting. All 93 development/source/model/result
hashes match. Historical snapshots, c31b5be pin, accepted model configuration and
both temporal draft packet versions are preserved. The source/test hashes in the
test report identify the exact implementation exercised; later evidence-only
commits do not change those bytes. Final-main checks are recorded separately.

Reproduce in the pinned environment, using fresh external output directories:

```text
python -B scripts/run_closure_tests.py --profile complete --output-dir <fresh-external-tests>
python -B -m src.main verify-closure --profile integrated --output-dir <fresh-external-artifacts>
```

## Remaining scientific and human gates

No protected 2026 outcome, private label or readiness attachment was opened during
this integration. No real temporal prediction/scoring, refit, tuning, selection,
threshold, weighting, clipping or denominator change occurred. Archived metadata
reconciles 146 retained IDs and 21 exclusions;438 predictions remain an expectation.
Carlos must accept custody and attest the actual private source/label mapping.
Fernando must independently verify the real runtime boundary. Carlos, Fernando,
Angelyza and Luana each must decide on the same final packet/runtime. Separate
PREDICT_ONLY and SCORE_ONCE records are still required. Prior preparer exposure
cannot be undone and must be reported accurately as an unscored test, not unseen.

The legacy all-year actual/planned metadata acceptance item still needs reviewed
safe inputs or an explicit team scope decision. Research-objective and readiness
matrices remain in this evidence directory. Development evidence is available
for final analytical review; real temporal validation is not complete. The final
academic report and Ángel's dashboard remain group deliverables. Dashboard code,
tables and figures were not modified by this assignment.

Executed logs, source/test hashes, merge/check evidence, policy distinctions and
preservation proof are under outputs/validation/integration_closure/authorized_integration/.
