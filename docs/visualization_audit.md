# Visualization integration and design record

Status: provisional, approved for local implementation; independent acceptance pending.

The six views retain the audited chart types: matched-mean dumbbell, coverage-versus-mean scatter, sample/composition dot panels, nested selection bars, and two paired eligibility dot plots. These answer different questions; no new statistical analysis or quality rule is introduced. Coverage uses 13 domains per industry, 16 per geography and 208 per transition. The later transition is eligibility metadata only.

## Design and presentation

Use DejaVu Sans, navy text, blue primary observations, slate secondary metadata, amber caution-quality observations and labeled grey exclusions. Shapes/fills/hatches supplement color. SVG retains text and accessible descriptions. PNG exports are 300 dpi. Reports target 6.5 inches wide; slides use 16:9 geometry. Check the final team template before academic acceptance. No formal accessibility certification or audience test is claimed.

Use industry_eda_report and selection_sensitivity_report in the main report, their presentation variants in slides, and geographic_selection_report / industry_selection_report in the quality appendix. Means are unweighted domain summaries, not national industry rates. The scatter highlights the three highest observed means, not significance-tested outliers. Full industry coverage remains available.

## Definitions and limitations

Total variation is half the sum of absolute retained-minus-candidate category shares, computed separately for geography and industry with equal-domain weighting. Larger values indicate greater departure from candidate-grid shares. Its theoretical range is 0–1; the plot shows 0–0.205. This is not population bias or uncertainty. Nine excluded 2025 outcomes remain unknown. A–E adds 37 caution-quality pairs; coverage is not precision.

## Reproduce and validate

From repository root, set DAMO699_SOURCE_ARCHIVE to the authorized external archive, then run `python src/run_week2_notebooks.py`, `python src/test_week2.py`, `python src/validate_visualization.py` and `python src/validate_week2_release.py`. Fresh-process IPython execution uses installed dependencies; a fresh dependency installation is not claimed. The renderer checks immutable inputs before reading the fixed development projection. No original temporal numerical outcome source is parsed.

Old W1/W2 figures and the pre-integration redesign package are preserved. A new immutable visualization input baseline is separate from mutable execution evidence. Follow-up review must verify actual report-size readability and independent team acceptance.
