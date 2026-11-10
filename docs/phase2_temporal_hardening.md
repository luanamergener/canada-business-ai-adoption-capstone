# Phase 2 temporal hardening review

Tasks: P2-TEMPORAL, closure 5. Draft dependent on Task 1A and PR28.

The two temporal runtime modules and existing handoff tests are transferred
byte-for-byte from `c18a417fc50db690d8bca18fd6698b5824bdbcac`.
`src/temporal_candidate_validation.py` extracts its metadata-only validation
function into an independently runnable standard-library module. The new helper
is not imported by the prediction or scoring adapters.

The candidate packet is unchanged from that source: SHA-256
`12d13c1789c5c04f2bb81892d0c05d19610b0537820c31a74a673f0b11a5c040`.
It remains DRAFT_NOT_AUTHORIZED. The historical PR28 packet retains SHA-256
`0f61f6b17703924d2dc86075cfb7c3d2aa24c6ced734793df67376f17db688f5`.
No approved execution record, label file or outcome is added or changed.

Run `python -S -B -m unittest discover -s tests -p 'test_temporal*.py' -v`
and `python -S -B -m src.temporal_candidate_validation --check`.
The first two suites use invented fixtures; the metadata suite reads saved
2024-2025 artifacts and unapproved JSON metadata only. CI separates those jobs
and excludes raw sources, actual temporal features and labels from checkout.

Acceptance requires independent review of verified-byte reuse, runtime hashes,
pre-label validation, private destination checks and unchanged numerical/model
specifications. Required independent reviewers: Carlos Villarreal, Angelyza
Antonio and Luana Mergener for their respective data, implementation and model
interfaces. Naming reviewers does not record their approval or assign custody.

Custody acceptance, exact private-label mapping, actual OS readiness, all four
freeze decisions and separate PREDICT_ONLY/SCORE_ONCE authorization remain
mandatory. Draft code review and merge permission are separate from those gates.
This workstream is not CLOSED.
