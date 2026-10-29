"""Execute notebook cells in a fresh IPython process without a socket kernel.

The sandbox blocks Jupyter's local port binding. This alternative executes every
code cell sequentially and records real captured outputs. It does not claim a
successful Jupyter kernel launch, which remains a separate environment check.
"""

import json
import hashlib
import importlib.metadata
import platform
from datetime import datetime, timezone
import os
from pathlib import Path

import nbformat
from selection_workflow import SCOPED_SCRIPTS
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/selection_diagnostics.ipynb"


def execute() -> None:
    """Run all code cells and retain their actual stream and rich outputs.

    Parameters: none; the notebook path is fixed within the workspace.
    Returns: None; writes executed notebook and an execution record.
    Assumptions: invoked in a fresh process with the documented dependencies.
    Limitations: no socket-backed Jupyter frontend/kernel test is performed.
    """
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    shell = InteractiveShell.instance()
    os.chdir(ROOT)
    count = 0
    for cell in notebook.cells:
        if cell.cell_type != "code":
            continue
        count += 1
        with capture_output() as captured:
            result = shell.run_cell(cell.source, store_history=False)
        if result.error_before_exec or result.error_in_exec:
            raise RuntimeError(f"Notebook cell {count} failed: {result.error_before_exec or result.error_in_exec}")
        cell.execution_count = count
        cell.outputs = []
        if captured.stdout:
            cell.outputs.append(nbformat.v4.new_output("stream", name="stdout", text=captured.stdout))
        if captured.stderr:
            cell.outputs.append(nbformat.v4.new_output("stream", name="stderr", text=captured.stderr))
        for output in captured.outputs:
            cell.outputs.append(nbformat.v4.new_output("display_data", data=output.data, metadata=output.metadata))
    notebook.metadata["execution_method"] = "Fresh-process, sequential IPython execution; socket-backed kernel blocked by sandbox"
    nbformat.validate(notebook)
    nbformat.write(notebook, NOTEBOOK)
    record = {"code_cells_executed": count, "errors": 0,
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "package_versions": {name: importlib.metadata.version(name) for name in ["pandas", "numpy", "matplotlib", "IPython", "nbformat"]},
        "script_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in [ROOT / "src" / name for name in SCOPED_SCRIPTS]},
        "source_baseline_sha256": hashlib.sha256((ROOT / "outputs/validation/us03_us04/input_fingerprints.csv").read_bytes()).hexdigest(),
        "execution_method": notebook.metadata["execution_method"],
        "jupyter_kernel_launch": "Not verified: PermissionError binding local port",
        "notebook_format_validation": "Passed", "original_pipeline_executed": False}
    (ROOT / "outputs/validation/us03_us04/notebook_execution.json").write_text(json.dumps(record, indent=2))
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    execute()
