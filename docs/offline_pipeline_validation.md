# Offline integration validation

The full unittest discovery ran 553 tests on the assistant's Linux host:
536 passed and 17 were skipped. The new pipeline suite has 16 tests; it was
rerun after the final input-size/export adjustments. All 16 passed.

A separate complete run with figure rendering enabled also completed and
produced 27 figure files. The model's 438 temporal predictions reproduced the
saved numerical predictions within absolute tolerance 1e-9 (relative 1e-10).
The primary/sensitivity fit memberships remained 156/193; the temporal cohort
remained 146; annual eligible counts remained 194/167. All original output and
accepted dataset files remained unchanged in the integration tests.

End-to-end scoring tests used INVENTED 2026 outcomes with actual accepted
2024/2025 development inputs. They test pipeline execution and metric wiring,
not the truth of the real 2026 outcomes. Real 2026 scoring requires the user's
private label CSV/ZIP selected locally. No actual 2026 row-level outcomes were
included in the patch, generated test artifacts, CI checkout or source package.

Raw-source mode was exercised with an injected source-adapter fixture and exact
accepted-release reconciliation. An original raw-source run was not performed:
the uploaded repository does not contain the necessary original raw CSVs.

Existing synthetic-demo and saved-result verification entry commands remain
available. Source model/statistical implementations and historical artifacts
are unmodified. The new entrypoint calls existing public modeling APIs and
statistical helpers, with its own explicitly recorded local reproduction flow.
Windows installation and execution remain for the project owner to verify.
