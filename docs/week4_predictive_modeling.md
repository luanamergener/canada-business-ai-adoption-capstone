# Week 4 predictive modeling — synthetic candidate

Status: draft implementation, validated only with invented data. This is not the
completed real-data Week 4 analysis and does not authorize temporal evaluation.

## Scope

`src/predictive_modeling.py` contains candidate computational components for the
training-mean baseline, persistence, Linear Regression and Ridge Regression.
The source-facing production entry point `run_predictive_modeling(...)` raises
`PermissionError` before reading supplied paths. No override is implemented.

The demo uses 12 primary and 16 sensitivity records generated in memory. These
are synthetic examples, not the expected project counts or real-data findings.
Every output table carries the synthetic label. The candidate coding and Ridge
grid are test conventions, not approved replacements for the frozen Linear model.

| Candidate | Analytical purpose |
| --- | --- |
| Training mean | Checks performance against a training-fold-only constant prediction without using segment predictors. |
| Persistence | Tests whether a model adds value beyond repeating the prior published Q2 rate. |
| Linear Regression | Tests incremental predictive structure in prior adoption, geography and industry using the reviewed Core specification. Exact proposal reproduction remains pending. |
| Ridge Regression | Compares coefficient shrinkage in the same predictor set, with training-only tuning; improvement over Linear or persistence is not assumed. |

## Implemented components

- Seven-column development-record validation, canonical string identifiers,
  published-zero preservation and matched sample consistency.
- Leave-one-region-out predictions with training-only preprocessing. Ridge
  selection uses nested region folds, pooled inner MAE and a deterministic tie
  rule. Inner memberships and warnings are retained.
- Matched overall and group MAE/RMSE, meaningful R², persistence gains, regional
  improvement counts, small-group flags and province/territory reporting.
- Residuals, training/validation gaps, out-of-range predictions without clipping,
  rank/conditioning diagnostics and named coefficients/intercepts.
- Common/additional-pair sensitivity summaries, prediction-integrity checks and
  staged synthetic output publication with hashes.

Fit coefficients describe the transformed design. The prior-rate coefficient is
per training standard deviation; the training mean/scale and categorical
references are recorded. They must not be interpreted as unstandardized causal
or association effects. Persistence is independently checked to equal the prior
published rate before any summary is accepted.

The separate `.github/workflows/week4-synthetic-tests.yml` installs the scoped
dependencies and runs the synthetic tests/CLI. It does not fit project data or
certify the accepted dataset/execution environment. The existing audit workflow
is unchanged. See `docs/week4_criteria_review.md` for the draft/final scope map.

## Reproduce from the repository root

Use the reviewed environment recorded in
`outputs/validation/week4_modeling/verification.json` and the separate
`requirements_week4_synthetic.txt`. No root requirements file is replaced.

```bash
python -B -m unittest discover -s tests -p 'test_predictive_modeling.py' -v
python -B -m src.predictive_modeling --synthetic-demo --output-dir outputs/model_results/week4_synthetic_demo_reproduced
```

The output destination must not exist. Choose another fresh directory on repeated
runs. The committed synthetic example is
`outputs/model_results/week4_synthetic_demo/`; validation evidence is in
`outputs/validation/week4_modeling/`. No source dataset path is accepted by the
synthetic CLI. The library computations are not an OS isolation mechanism.

## Remaining work

1. Obtain the accepted/frozen dataset and official development-transition export.
2. Recover the exact proposal Linear configuration or record a reviewed
   methodological resolution. Review the candidate preprocessing/Ridge choices.
3. Implement and review the accepted manifest/hash/eligibility input adapter.
4. Satisfy the existing execution arrangements before any real-data fitting.
5. Validate real-data results and integrate the central script through review.

These pending decisions are documented in `config/week4_pending_decisions.json`;
that file is a checklist, not execution approval. No source files, original
preprocessing code, existing loader gate, central script or 2026 observations are
modified or accessed by this candidate.

Assigned branch: `feature/predictive-modeling`. Scheduled reviewer: Carlos.
Keep this contribution Draft while the listed real-data work is incomplete.
