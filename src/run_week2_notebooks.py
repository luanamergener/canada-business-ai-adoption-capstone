"""Build and execute each notebook in its own fresh sequential IPython process.

Real captured outputs are saved. This is not a test of a Jupyter socket kernel.
Rebuilding is explicit so running a notebook does not erase a reviewer's edits.
"""

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone
import nbformat as nbf
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("industry_eda", "selection_sensitivity")
INTRO = """**Project:** DAMO 699 Group 3. **Status:** provisional local analysis; not independently accepted.

This contribution parses only the archived 2024→2025 development export and label metadata.
No 2026 outcome file is parsed, no model is trained, and no missing outcome is reconstructed.
PR #6 flags, masks and primary development values reconcile; independent review remains pending.
The observational unit is a GEO × NAICS aggregate domain, not a business or a longitudinal respondent.
"""
DEFINITIONS = """## Measurement and denominators

Q2 actual AI use is the published overall Yes estimate for production/service use during the preceding 12 months.
Each source rate represents the in-scope CSBC employer-establishment population of its domain; the original
survey weights are already reflected in that estimate. These analyses do not have business-level weights.
They report unweighted domain summaries, not official national rates or business-population shares.
Repeated keys across cycles do not imply the same responding establishments.

There are 208 candidate pairs = 13 provinces/territories × 16 industries. Each industry's retention denominator
is 13; each geography's denominator is 16. A rate difference is in percentage points (pp).
The 624 three-year domain-year keys are not this transition's retention denominator.
A–D is primary; A–C is a stricter descriptive restriction; A–E includes caution-quality estimates only as sensitivity.
Quality letters are standard-error bands, not exact variances or coefficients of variation.
F, x, .. and ... remain nonnumeric; published numeric zeros remain valid.
"""
INIT = """from pathlib import Path
import os, sys
from IPython.display import display, Image
# Locate the approved repository structure whether opened from its root or notebooks/.
ROOT = next(p for p in (Path.cwd(), Path.cwd().parent) if (p / 'src/week2_workflow.py').exists())
if not os.environ.get('DAMO699_SOURCE_ARCHIVE'):
    raise RuntimeError('Set DAMO699_SOURCE_ARCHIVE to the authorized local source archive first')
sys.path.insert(0, str(ROOT / 'src'))
import week2_workflow as w
# The shared workflow validates scope and source hashes before computing summaries.
tables = w.run(export_legacy=False)
import visualization_workflow as visualization
# Reconcile tables and generate the approved report/presentation figures.
visualization.run(ROOT)
print('Temporal scope: 2024 and 2025 only. Provisional; no model fitted.')"""
REFERENCES = """## Sources, reproducibility and review

Statistics Canada. (2024). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2024* (Table 33-10-0825-01). https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501

Statistics Canada. (2025). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2025* (Table 33-10-1004-01). https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401

Definitions and questionnaire checks reuse [the Week 1 measurement note](../docs/US-04_measurement_note.md)
from Draft PR #1; that note is supplied by the reviewed Week 1 base, not reauthored here.
See [the Week 2 reproduction and acceptance record](../docs/W2_reproducibility_and_acceptance.md)
and [sprint alignment](../docs/W2_sprint_alignment_and_integration.md).
Source retrieval timestamps, final shared schema and independent acceptance remain pending.
"""


def build():
    """Write two documented notebooks with deterministic cell identifiers."""
    for name in NAMES:
        cells = [
            nbf.v4.new_markdown_cell(
                "# "
                + (
                    "W2-03 — Industry-level descriptive analysis"
                    if name == "industry_eda"
                    else "W2-04 — Selection sensitivity"
                )
            ),
            nbf.v4.new_markdown_cell(INTRO),
            nbf.v4.new_markdown_cell(DEFINITIONS),
            nbf.v4.new_code_cell(INIT),
        ]
        if name == "industry_eda":
            cells += [
                nbf.v4.new_markdown_cell(
                    """## Annual coverage and descriptive statistics

The following table uses each cycle's available A–D domains. Its 2024 and 2025 samples can differ.
All nine quality/status categories are preserved in `industry_eda_summary.csv`; unknown outcomes are not zero.
Do not interpret a difference between these annual means as a matched-domain change."""
                ),
                nbf.v4.new_code_cell(
                    "display(tables['industry_eda_summary'][['NAICS','industry','year','candidate_domains','numeric_n','AD_n','E_n','unknown_n','mean_pct','median_pct','q25_pct','q75_pct']].round(3))"
                ),
                nbf.v4.new_markdown_cell(
                    """## Matched-domain comparison

Both years use exactly the same A–D domains within each industry. Means/medians of paired rate changes
are calculated directly; industries retain different geographical subsets. Small retained samples constrain
interpretation. No inferential ranking, confidence interval or causal effect is estimated."""
                ),
                nbf.v4.new_code_cell(
                    "display(tables['industry_eda_matched'].round(3))\ndisplay(Image(filename=str(ROOT / 'outputs/figures/industry_eda_report.png')))"
                ),
                nbf.v4.new_markdown_cell(
                    """## Interpretation for stakeholders

In this archive, professional/scientific/technical services has a 2025 matched-domain mean of 21.87%
(n = 6/13), finance/insurance 19.40% (n = 3/13), and information/cultural industries 16.80% (n = 4/13).
Those high observed means accompany sparse coverage and do not establish national sector rankings.
Agriculture and construction retain all 13 geographical domains; finance retains only 3.
The paired mean change is positive in 14 industries and negative in wholesale trade and other services.
These are changes in aggregate published estimates, not tracked business adoption events.

Use the chart to identify where discussion needs additional data-quality scrutiny. Avoid choosing industry
policy priorities from a ranking of these domain means. Fernando owns regional interpretation, Luana the
cross-project trend charts/narrative, and Angelyza the evidence-to-decision synthesis.
See [the scoped industry findings](../docs/W2-03_industry_findings.md)."""
                ),
            ]
        else:
            cells += [
                nbf.v4.new_markdown_cell(
                    """## Predeclared quality regimes

All three rules require numeric rates in both cycles and retain the complete 208-domain candidate grid as
the denominator. A–C/A–E are descriptive alternatives; they do not redefine the team's primary Core or
select a model. A larger sample does not imply more reliable source estimates."""
                ),
                nbf.v4.new_code_cell(
                    "display(tables['selection_sensitivity_regimes'].round(3))"
                ),
                nbf.v4.new_markdown_cell(
                    """## Observed retained versus excluded outcomes

The mean/median denominator is `observed_n`, while `group_n` counts all selected/excluded domains.
Excluded groups can contain E-quality estimates and unknown outcomes. Quality composition below is essential:
unknown domains cannot be compared numerically, and including caution-quality cells does not remove uncertainty."""
                ),
                nbf.v4.new_code_cell(
                    "display(tables['selection_sensitivity_observed'].round(3))\ndisplay(tables['selection_sensitivity_quality'].query('domains_n > 0'))"
                ),
                nbf.v4.new_markdown_cell(
                    """## Representation relative to the candidate grid

Selected share = retained domains in a category / all retained domains. Candidate share uses 208 candidates.
Their ratio measures composition relative to the grid, not representation of Canadian firms.
Total variation = 0.5 × sum of absolute selected-minus-candidate shares (0 = identical composition).
It measures geography/industry composition distance, not selection bias in adoption rates.
Geographical coverage is evaluated here for W2-04; substantive regional analysis remains Fernando's task."""
                ),
                nbf.v4.new_code_cell(
                    "display(tables['selection_sensitivity_composition'].round(4))\ndisplay(tables['selection_sensitivity_distances'].round(4))\ndisplay(Image(filename=str(ROOT / 'outputs/figures/selection_sensitivity_report.png')))"
                ),
                nbf.v4.new_markdown_cell(
                    """## Bounded interpretation

Primary A–D retains 156/208 domains (75.0%). Of the 52 excluded domains, 43 have an observed 2025 rate
(mean 21.44%, median 21.60%) and 9 have unknown outcomes. Retained mean/median are 6.37%/3.20%.
The 15.07 pp observed mean difference describes two differently selected groups; it is not an estimated bias,
causal effect or value for all excluded domains. Quality restrictions and high estimates can coincide because
standard-error quality bands depend on survey precision. Neither mechanism nor missing outcomes is identified here.

Primary composition distance is 0.0769 by geography and 0.1250 by industry. A–C yields 0.0408/0.1667;
A–E yields 0.0538/0.0291. Wider quality inclusion therefore does not uniformly reduce every composition distance.
No hypothesis test, imputation, population weight, model or held-out evaluation is used.
See [the accompanying findings memo](../docs/W2-04_selection_sensitivity_findings.md)."""
                ),
            ]
        cells.append(nbf.v4.new_markdown_cell(REFERENCES))
        for i, cell in enumerate(cells):
            cell.id = hashlib.sha256(f"{name}:{i}".encode()).hexdigest()[:12]
        nb = nbf.v4.new_notebook(
            cells=cells,
            metadata={
                "kernelspec": {
                    "display_name": "Python 3",
                    "language": "python",
                    "name": "python3",
                },
                "language_info": {
                    "name": "python",
                    "version": platform.python_version(),
                },
                "status": "Provisional; independent review pending",
            },
        )
        nbf.write(nb, ROOT / f"notebooks/{name}.ipynb")


def execute(name):
    """Capture actual outputs; fail immediately on any cell exception."""
    path = ROOT / f"notebooks/{name}.ipynb"
    nb = nbf.read(path, as_version=4)
    os.chdir(ROOT)
    shell = InteractiveShell.instance()
    count = 0
    for cell in nb.cells:
        if cell.cell_type != "code":
            continue
        count += 1
        with capture_output() as captured:
            result = shell.run_cell(cell.source, store_history=False)
        if result.error_before_exec or result.error_in_exec:
            raise RuntimeError(f"{name} cell {count} failed")
        cell.execution_count = count
        cell.outputs = []
        for stream in ("stdout", "stderr"):
            value = getattr(captured, stream)
            if value:
                cell.outputs.append(
                    nbf.v4.new_output("stream", name=stream, text=value)
                )
        for output in captured.outputs:
            cell.outputs.append(
                nbf.v4.new_output(
                    "display_data", data=output.data, metadata=output.metadata
                )
            )
    method = "Fresh-process sequential IPython; socket-backed Jupyter kernel not tested in this run"
    nb.metadata["execution_method"] = method
    nbf.validate(nb)
    nbf.write(nb, path)
    record = {
        "notebook": path.relative_to(ROOT).as_posix(),
        "code_cells_executed": count,
        "errors": 0,
        "execution_method": method,
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "packages": {
            p: importlib.metadata.version(p)
            for p in ("pandas", "numpy", "matplotlib", "IPython", "nbformat")
        },
        "code_sha256": hashlib.sha256(
            "\n".join(c.source for c in nb.cells if c.cell_type == "code").encode()
        ).hexdigest(),
        "workflow_sha256": hashlib.sha256(
            (ROOT / "src/week2_workflow.py").read_bytes()
        ).hexdigest(),
    }
    (ROOT / f"outputs/validation/week2/{name}_execution.json").write_text(
        json.dumps(record, indent=2) + "\n"
    )
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--execute", choices=NAMES)
    args = parser.parse_args()
    if args.build:
        build()
    if args.execute:
        execute(args.execute)
    if not args.execute:
        for name in NAMES:
            subprocess.run([sys.executable, __file__, "--execute", name], check=True)
