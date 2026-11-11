"""Run explicitly reviewed synthetic/saved-2024-2025 suites, never source archives.

All fitting/scoring in the selected suites uses invented fixtures. The optional
accepted-input test validates seven saved development files without fitting.
This runner does not establish independent approval or temporal authorization.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
DEVELOPMENT_SUITES=(
    'test_predictive_modeling.py','test_model_inputs.py','test_model_handoff.py','test_model_integration.py',
    'test_statistical_findings.py','test_week3_transitions.py','test_state_panel.py',
    'test_panel_handoff.py','test_development_panel_build.py','test_visualization_export.py',
    'test_development_closure.py','test_output_layout.py')
INTEGRATED_SUITES=DEVELOPMENT_SUITES+('test_o1_4_evidence.py','test_o1_4_nested_models.py',
    'test_temporal_evaluation.py','test_temporal_handoff.py','test_temporal_candidate_validation.py',
    'test_temporal_preparation.py',
    'test_o1_4_inference.py',
    'test_provenance_reconciliation.py')
COMPLETE_SUITES=INTEGRATED_SUITES+(
    'test_data_audit.py','test_audit_diagnostics.py','test_data_quality.py',
    'test_coverage_matrix.py','test_coverage_visualization.py',
    'test_core_transitions.py','test_core_isolation.py','test_core_output_layout.py',
    'test_transition_dataset.py','test_panel_contract.py')
# This verifier's scope is saved-development review plus the existing safe suites.
# The separate offline workflow tests deliberately REFIT accepted development data
# and reproduce predictions with invented target labels; do not mislabel those as
# saved-only/no-refit verification. They run in their own workflow.
SEPARATE_EXECUTION_SUITES = {'test_offline_pipeline.py'}
SUITES=COMPLETE_SUITES


def run(output_dir, suites=DEVELOPMENT_SUITES):
    packages = {name: importlib.metadata.version(name) for name in
                ("numpy", "scipy", "scikit-learn", "pandas", "matplotlib", "Pillow")}
    for module in ("numpy", "scipy", "sklearn", "pandas", "matplotlib", "PIL"):
        importlib.import_module(module)
    output = Path(output_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve().is_relative_to(ROOT):
        raise ValueError("Use a fresh test-evidence destination outside this checkout")
    if not suites or set(suites) - set(SUITES):
        raise ValueError("Only explicitly reviewed closure suites are permitted")
    if any(not (ROOT / "tests" / name).is_file() for name in suites):
        raise ValueError("A requested suite is missing; refusing a zero-test pass")
    output.mkdir(parents=True)
    temporary = output / "temporary"
    temporary.mkdir()
    accepted = output / "accepted_inputs"
    # Copy exactly seven 2024-2025 files, retaining their bytes and names.
    from_paths = {
        **{f"data/processed/{name}": f"data/processed/{name}" for name in (
            "cleaned_analytical_dataset.csv", "cleaned_analytical_dataset_lineage.csv",
            "cleaned_analytical_dataset_manifest.json")},
        **{f"development_transitions/{name}":
           f"data/interim/week3_transitions_provisional_v4/{name}" for name in (
               "development.csv", "sensitivity_development.csv", "transition_pairs.csv")},
        "development_transitions/transition_manifest.json":
            "data/reference/week4_modeling/transition_manifest.json",
    }
    inputs = {}
    for destination, source in from_paths.items():
        target = accepted / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = (ROOT / source).read_bytes()
        target.write_bytes(raw)
        inputs[source] = hashlib.sha256(raw).hexdigest()
    environment = {k: v for k, v in os.environ.items()
                   if not k.startswith(("DAMO", "CAPSTONE"))}
    environment.update(TEMP=str(temporary), TMP=str(temporary),
                       MPLCONFIGDIR=str(temporary / "matplotlib"),
                       PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
                       OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                       DAMO_WEEK4_ACCEPTED_ROOT=str(accepted),
                       DAMO_PANEL_SHARED_SRC=str(ROOT / "data/reference/technical_closure/shared-62ae3f"),
                       DAMO_WEEK4_ACCEPTED_MANIFEST_SHA256=inputs[
                           "data/processed/cleaned_analytical_dataset_manifest.json"])
    results = []
    for name in suites:
        command = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", name, "-v"]
        started = time.monotonic()
        completed = subprocess.run(command, cwd=ROOT, env=environment,
                                   capture_output=True, text=True, encoding="utf-8", errors="replace")
        log = completed.stdout + completed.stderr
        (output / (name + ".log")).write_bytes(log.encode("utf-8"))
        count = re.search(r"Ran (\d+) tests? in", log)
        skips = re.search(r"skipped=(\d+)", log)
        result = {"suite": name, "command": command[1:], "returncode": completed.returncode,
                  "tests_run": int(count[1]) if count else 0,
                  "skipped": int(skips[1]) if skips else 0,
                  "seconds": round(time.monotonic() - started, 3),
                  "log_sha256": hashlib.sha256(log.encode()).hexdigest()}
        result["passed"] = result["returncode"] == 0 and result["tests_run"] > 0
        results.append(result)
        print(json.dumps(result), flush=True)
    for source, expected in inputs.items():
        if hashlib.sha256((ROOT / source).read_bytes()).hexdigest() != expected:
            raise ValueError("Development input changed during tests")
    report = {"schema": "safe-closure-tests-v1", "passed": all(r["passed"] for r in results),
              "tests_run": sum(r["tests_run"] for r in results),
              "skipped": sum(r["skipped"] for r in results), "suites": results,
              "python": platform.python_version(), "platform": platform.platform(),
              "packages": packages,
              "accepted_input_sha256": inputs, "protected_outcomes_accessed": False,
              "real_temporal_predictions_or_scores_generated": False,
              "independent_human_review": False, "execution_authorization_created": False}
    tested_paths = ["scripts/run_closure_tests.py", "src/main.py", "src/closure_verification.py",
                    "src/predictive_modeling.py",
                    "src/core_model_data.py", "src/transition_dataset.py", "src/statistical_analysis.py",
                    "src/statistical_findings.py", "src/output_layout.py",
                    "src/panel_handoff.py", "src/build_development_panel.py", "src/visualization.py"]
    if "test_o1_4_evidence.py" in suites:
        tested_paths += ["src/o1_4_evidence.py","src/o1_4_nested_models.py","src/provenance_reconciliation.py",
                         "src/temporal_evaluation.py","src/temporal_handoff.py","src/temporal_candidate_validation.py"]
    if "test_core_output_layout.py" in suites:
        tested_paths += ["src/core_transitions.py", "src/core_runtime.py"]
    tested_paths += ["tests/" + name for name in suites]
    report["tested_file_sha256"] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                   for name in tested_paths}
    (output / "test_results.json").write_bytes((json.dumps(report, indent=2) + "\n").encode("utf-8"))
    # Fixture files are disposable; the logs and input hashes are the evidence.
    for fixture_root in (temporary, accepted):
        if fixture_root.is_symlink() or not fixture_root.resolve().is_relative_to(output.resolve()):
            raise ValueError("Fixture cleanup escaped its dedicated evidence directory")
        shutil.rmtree(fixture_root)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--profile",choices=("development","integrated","complete"),default="development")
    parser.add_argument("--suite", action="append", choices=SUITES)
    args = parser.parse_args()
    profiles={"development":DEVELOPMENT_SUITES,"integrated":INTEGRATED_SUITES,"complete":COMPLETE_SUITES}
    if args.profile=="complete" and not args.suite:
        actual={p.name for p in (ROOT/'tests').glob('test_*.py')}
        if actual - SEPARATE_EXECUTION_SUITES != set(COMPLETE_SUITES):
            parser.error("Review the complete safe-suite allowlist before adding or removing tests")
    report = run(args.output_dir, args.suite or profiles[args.profile])
    raise SystemExit(0 if report["passed"] else 1)
