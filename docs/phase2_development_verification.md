# Phase 2 development verification review

Tasks: P2-DEV, closure 1/2/4/10. Draft based on PR25's exact head; no PR27 or
PR28 changes are copied into this diff.

`src.main verify-closure --profile development` validates the seven accepted
2024-2025 inputs, their binding to saved development results, and the historical
statistical-findings bytes without refitting. It checks a 73-file preservation
inventory. Original estimates, source pins and accepted release flags remain
unchanged. `requirements_closure.lock.txt` is the existing pinned verification
environment from c18a417, not a new model specification.

`--profile integrated` is explicit and fails when PR27, the provenance module,
PR28 or temporal hardening metadata are absent. It additionally checks the full
93-file historical inventory, O1.4 evidence/arithmetic, provenance, current-main
visualization consumer and unapproved temporal metadata. It never predicts or
scores temporal data. Both profiles require fresh output destinations.

Commands from the repository root:

```text
python -B scripts/run_closure_tests.py --profile development --output-dir ../dev-tests
python -B -m src.main verify-closure --profile development --output-dir ../dev-review
```

After all dependencies are combined in an isolated candidate, use `integrated`
in both commands. The CI profile is development on this PR and integrated on
the separately published `codex/phase2-validation*` candidate branches.
No omnibus candidate PR against main is proposed.

The generic runner refuses missing suites and zero-test passes, clears inherited
source-archive environment variables, and logs actual commands/counts/skips and
file hashes. Fitting/scoring tests use invented fixtures; the accepted-data
integration test only validates saved inputs. Two legacy external-reference
checks and a Windows symlink-permission fixture may be explicit skips.

Required reviewers: Luana Mergener for the modeling interface, Carlos Villarreal
for accepted inputs/provenance, and Angelyza Antonio for reproducibility scope.
Acceptance requires passing head-specific CI, preserved data/results, review of
the explicit profiles, and final integrated verification on the target after
human-approved merges. This workstream is not CLOSED.
