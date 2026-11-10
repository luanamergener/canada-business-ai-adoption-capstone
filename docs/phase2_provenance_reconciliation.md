# Phase 2 historical provenance reconciliation review

Tasks: P2-PROVENANCE, closure 3/10. Draft based on PR27's exact head.

`src/provenance_reconciliation.py` extracts the comparison, historical-summary
reconciliation and nested arithmetic functions from c18a417. It preserves the
comparison tolerance, decimal producer formatting, keys, populations and units.
No regression is refitted. Its 59-file preservation inventory contains only
saved development evidence available at the base; it copies no PR25 changes.

```text
python -B -m unittest discover -s tests -p 'test_o1_4*.py' -v
python -B -m unittest discover -s tests -p test_statistical_findings.py -v
python -B -m unittest discover -s tests -p test_provenance_reconciliation.py -v
python -B -m src.provenance_reconciliation --output-dir ../provenance-review
```

The checks reconcile annual summaries, value accounting and v3/v4 matched
changes to the unchanged accepted panel; they preserve historical provisional
labels and all original source hashes. The original `c31b5be` O1.4 pin remains.
Numeric compatibility does not authenticate historical retrieval vintage or
retrospectively establish W1-02 compliance.

Required independent reviewers: Angelyza Antonio and Carlos Villarreal, with
Luana Mergener reviewing downstream reporting compatibility. Fernando's own
contribution or approval cannot provide independent review.

The old US-03/US-04 full-year actual/planned metadata handoff remains pending.
Provide the reviewed metadata-only inputs or explicitly resolve its final
scope; do not substitute Q2 development evidence for missing planned/all-year
metadata. Custody, readiness, freeze and protected execution remain separate.
No workstream is CLOSED by this PR. The Phase 2 closure register and handoff
link exact PRs, code heads, executed evidence and pending decisions.
