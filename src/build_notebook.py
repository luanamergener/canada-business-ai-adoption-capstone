"""Create the documented notebook from the scoped diagnostic workflow.

This builder writes only a notebook. It neither reads source outcomes nor runs
the original analytical package. Execute the resulting notebook separately.
"""

import json
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
cells = []


def markdown(text):
    """Append a Markdown explanation. Returns None; no analytical side effects."""
    cells.append({"cell_type": "markdown", "metadata": {}, "source": dedent(text).strip()})


def code(text):
    """Append commented Python. Returns None; execution occurs in the notebook."""
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None,
                  "outputs": [], "source": dedent(text).strip()})


markdown("""
# Sample Selection Diagnostics

Carlos Villarreal | W1-03 / US-03 | DAMO 699 | October 22, 2026

## 1. Purpose and Scope

**Question:** How do geography and industry representation change under Core A-D
selection? **Inputs:** recorded local proposal-stage package, not a published
Fernando handoff. **Method:** descriptive counts and development-only outcome
comparisons. **Outputs:** two figures, diagnostic tables and validation evidence.

All results are provisional pending reconciliation and Angelyza's independent
review. No model fitting, clustering or 2026 target-value loading is authorized.
The fully commented implementation and function docstrings are in
`src/selection_workflow.py`; keep that file with this notebook.
""")
markdown("""
## 2. Inputs and Provenance

**Question:** Which versions and fields are used? **Inputs:** config.json and
explicit source projections. **Method:** allowlisted CSV reads and key validation.
**Output:** source status and a field-access log. Development values come only
from the development-only file; mixed-year panel values are never loaded.
""")
code("""
from pathlib import Path
import sys
import json

# Locate the isolated workspace from either its root or notebooks directory.
workspace = Path.cwd().resolve()
if workspace.name == 'notebooks':
    workspace = workspace.parent
if not (workspace / 'src/config/us03_us04.json').exists():
    raise FileNotFoundError('Run from the workspace root or notebooks directory.')
sys.path.insert(0, str(workspace / 'src'))
from selection_workflow import load_inputs, build_diagnostics, plot_composition, READ_LOG
from IPython.display import display, Markdown, Image

# Read only permitted fields. No 2026 target_actual column is materialized.
inputs = load_inputs()
configuration = json.loads((workspace / 'src/config/us03_us04.json').read_text())
print(configuration['source_status'])
print('GitHub reference:', configuration['github_commit'])
display(READ_LOG)
""")
markdown("""
The log identifies the columns actually requested. Test numeric availability is
an inherited flag, not an independent value-based check. Local availability is
not publication or approval. Changes in source hashes require revalidation.

## 3. Candidate Universe and Key Validation

**Question:** Are candidate units and temporal lags valid? **Inputs:** safe keys,
development values and flags. **Method:** unique-key, lag, universe and
development-quality checks. **Output:** 624 panel keys and 208 candidate pairs
per transition are reconciliation references; discrepancies must remain visible.
""")
code("""
# Compute descriptive diagnostics. This call contains no model-training API.
diagnostics = build_diagnostics(inputs)
display(diagnostics['counts'])
display(diagnostics['checks'])
""")
code("""
# Interpretation is generated from computed values rather than prewritten counts.
for row in diagnostics['counts'].itertuples():
    label = 'development' if row.target_year == 2025 else 'test eligibility metadata'
    display(Markdown(f'**{label}:** {row.retained_pairs}/{row.candidate_pairs} '
                     f'candidate pairs retained ({row.retained_percent:.1f}%). '
                     'These are aggregate domains, not numbers of businesses.'))
""")
markdown("""
## 4. Retention and Exclusion Rules

**Question:** Why is a pair retained or excluded? **Input:** quality and
numeric-availability flags. **Method:** exclusive precedence: retained A-D;
otherwise nonnumeric; otherwise numeric E; otherwise other quality.
**Output:** exclusive counts. Separate F/x/unavailable/E reason flags can overlap
and must not be summed as if they were mutually exclusive categories.
""")
code("""
display(diagnostics['exclusive'])
display(diagnostics['reasons'])
# An independent partition check prevents omitted or double-counted pairs.
category_totals = diagnostics['exclusive'].groupby('target_year')['pairs'].sum()
candidate_totals = diagnostics['counts'].set_index('target_year')['candidate_pairs']
assert category_totals.equals(candidate_totals), 'Exclusive categories do not reconcile.'
""")
markdown("""
The table separates a lack of numeric availability from numeric rates excluded
by quality. An E flag can coexist with an unavailable rate in the other cycle.
Consequently, nonexclusive flags and exclusive exclusion totals answer different
questions. Published numeric zeros are not missing values.

## 5. Missingness and Quality Diagnostics

**Question:** Which observations are unavailable or outside the primary quality
rule? **Inputs:** panel status metadata and permitted 2025 development outcomes.
**Method:** count flags; summarize observed development outcomes separately from
unknown outcomes. **Outputs:** quality counts and descriptive observed-only means.
No statistical significance tests, survey weights or suppressed-value estimates.
""")
code("""
display(diagnostics['quality'])
display(diagnostics['observed'])
# Unknown excluded outcomes remain unknown; the observed-only mean cannot
# identify the mean adoption rate of the entire excluded population.
for row in diagnostics['observed'].itertuples():
    print(f'{row.selection_group}: {row.observable_2025_outcomes} observed / '
          f'{row.candidate_pairs} candidates; '
          f'{row.unobservable_2025_outcomes} outcomes unknown.')
""")
markdown("""
Observed-only development averages characterize available domain estimates.
They are not official national rates and do not resolve the unknown outcomes
of suppressed domains. Missing published cells are not survey nonresponse rates.

## 6. Geographic Composition

**Question:** Does eligibility vary by geography? **Input:** pair flags and GEO.
**Method:** retained/candidate counts within each transition/geography.
**Output:** table with counts and explicit percentages. The denominator is
candidate industries in that geography, not its business population.
""")
code("""
display(diagnostics['geography'])
""")
markdown("""
## 7. Industry Composition

**Question:** Does eligibility vary by industry? **Input:** pair flags and NAICS.
**Method:** retained/candidate counts within each transition/industry.
**Output:** table with counts and explicit percentages. Each industry has a
candidate geography denominator; the table does not weight domains by firm count.
""")
code("""
display(diagnostics['industry'])
""")
markdown("""
## 8. Analytical Figures

**Question:** How can selection differences be communicated clearly?
**Inputs:** the two grouped tables. **Method:** two comparable 0–100% stacked
bar figures with retained/candidate annotations. **Outputs:** PNG and SVG files.
The 2026 panels show eligibility metadata only. Figure style is provisional
until reconciled with Luana's published standards.
""")
code("""
figures = workspace / 'outputs/figures'
plot_composition(diagnostics['geography'], 'GEO', {}, figures / 'geographic_selection.png')
plot_composition(diagnostics['industry'], 'NAICS', diagnostics['industry_labels'],
                 figures / 'industry_selection.png')
display(Image(filename=str(figures / 'geographic_selection.png')))
display(Image(filename=str(figures / 'industry_selection.png')))
""")
markdown("""
## 9. Interpretation and Selection Limitations

Differences in retained-domain proportions indicate unequal analytical coverage,
not differences in population adoption or a demonstrated need for intervention.
E exclusion changes the represented sample. Unknown suppressed outcomes prevent
complete retained/excluded adoption comparisons. Three cycles cannot establish
long-term stability. Geography/industry dependence and survey uncertainty remain.

This addresses professor feedback on representativeness and nontechnical
communication. It does not correct selection bias, infer causality, or alter the
frozen predictive protocol. Fernando's published handoff and Angelyza's review
are pending; no complete project report section is claimed from these inputs.

## 10. Reproducibility Checks

**Question:** Can this authorized workflow be rerun and audited?
**Inputs:** diagnostic objects and field-access log. **Method:** save tables,
environment and explicit holdout checks. **Outputs:** validation JSON and CSVs.
Full execution here means this scoped diagnostic workflow, not the original
modeling package or independent academic approval.
""")
code("""
import importlib.metadata

# Save only safe diagnostic metadata and development summaries, never test values.
for name in ['pairs', 'counts', 'exclusive', 'reasons', 'quality', 'observed',
             'geography', 'industry']:
    diagnostics[name].to_csv(workspace / 'outputs/tables' / f'selection_{name}.csv', index=False)
record = {'checks': diagnostics['checks'], 'read_operations': READ_LOG,
          'environment': {p: importlib.metadata.version(p)
                          for p in ['pandas', 'numpy', 'matplotlib']},
          'notebook_execution': 'All code cells executed in order'}
assert 'target_actual' not in configuration['test_metadata_allowlist']
assert 'actual' not in configuration['panel_metadata_allowlist']
(workspace / 'outputs/validation/us03_us04/selection_validation.json').write_text(json.dumps(record, indent=2, default=str))
print('Scoped workflow complete. Local provisional outputs; independent review pending.')
""")

notebook = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.12"}}, "nbformat": 4, "nbformat_minor": 5}
for index, cell in enumerate(cells):
    cell["id"] = f"carlos-w1-{index:02d}"
(ROOT / "notebooks/selection_diagnostics.ipynb").write_text(json.dumps(notebook, indent=2))
print(f"Created notebook with {len(cells)} cells")
