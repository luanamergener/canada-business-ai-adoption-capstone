"""Validate the real scoped outputs and useful exclusion-rule edge cases.

Independent checks use published derived tables and synthetic fixtures only.
Archive fingerprints and source joins are explicitly blocked in this safe mode.
No original archive bytes, model inputs or held-out values are read.
"""

import ast
import csv
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from selection_workflow import classify_pairs, validate_keys, SOURCE, SCOPED_SCRIPTS
from reconcile_handoff import self_test


def check_file_fingerprint(path, expected_sha256):
    """Check an explicitly permitted file; absence blocks, changed bytes fail.

    This primitive does not grant permission to open a source. The default
    validation path never calls it for original archive members.
    """
    path = Path(path)
    if not path.is_file():
        return {"status": "BLOCKED", "reason": "Required file unavailable"}
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"status": "PASSED" if actual == expected_sha256 else "FAILED",
            "expected_sha256": expected_sha256, "actual_sha256": actual}


def source_preflight(source=SOURCE):
    """Report required archive checks without opening any archive member.

    Full-manifest hashing would read protected/mixed-year files. It is not
    authorized in this safe reviewer mode, even when the directory exists.
    Missing files are never certified and existing hash requirements remain.
    """
    manifest = ROOT / "outputs/validation/us03_us04/input_fingerprints.csv"
    with manifest.open() as handle:
        rows = list(csv.DictReader(handle))
    prefix = Path("SOURCE_ARCHIVE_NOT_INCLUDED")
    for row in rows:
        relative = Path(row["source_path"]).relative_to(prefix)
        if ".." in relative.parts or relative.is_absolute():
            raise ValueError("Unsafe fingerprint manifest path")
        if len(row["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in row["sha256"]):
            raise ValueError("Invalid fingerprint digest")
    return {"status": "BLOCKED", "required_fingerprints": len(rows),
            "verified_fingerprints": 0, "archive_directory_available": Path(source).is_dir(),
            "source_bytes_read": False,
            "reason": "Archive unavailable or full-source access not authorized in safe reviewer mode; a directory alone does not establish integrity"}


def independent_checks():
    """Run unchanged synthetic, aggregate-table, dictionary and static checks."""
    # Synthetic boundary cases are unrelated to actual held-out business data.
    synthetic = pd.DataFrame({"GEO": ["Example"] * 3, "NAICS": ["11", "21", "23"],
        "target_actual": [0.0, float("nan"), 5.0], "lag_actual": [0.0, 1.0, 3.0],
        "target_quality": ["A", "F", "E"], "lag_actual_quality": ["D", "A", "B"],
        "core_numeric": [True, False, True], "core_AD": [True, False, False]})
    checked = classify_pairs(synthetic, recompute=True)
    assert checked.selection_category.tolist() == ["Retained A-D", "Excluded: nonnumeric", "Excluded: numeric E"]
    assert checked.loc[0, "target_actual"] == 0
    rejected_duplicates = False
    try:
        validate_keys(pd.concat([synthetic, synthetic.iloc[[0]]]), ["GEO", "NAICS"], "synthetic duplicate")
    except ValueError:
        rejected_duplicates = True
    assert rejected_duplicates
    invalid_flags = synthetic.iloc[[0]].copy()
    invalid_flags["core_AD"] = False
    rejected_false_negative = False
    try:
        classify_pairs(invalid_flags, recompute=False)
    except ValueError:
        rejected_false_negative = True
    assert rejected_false_negative
    counts = pd.read_csv(ROOT / "outputs/tables/selection_counts.csv")
    for dimension in ["geography", "industry"]:
        grouped = pd.read_csv(ROOT / f"outputs/tables/selection_{dimension}.csv")
        expected_denominator = 16 if dimension == "geography" else 13
        expected_groups = 13 if dimension == "geography" else 16
        assert grouped.groupby("target_year").size().eq(expected_groups).all()
        assert grouped.candidate_pairs.eq(expected_denominator).all()
        assert (grouped.retained_pairs + grouped.excluded_pairs).eq(grouped.candidate_pairs).all()
        np.testing.assert_allclose(grouped.retained_percent, 100 * grouped.retained_pairs / grouped.candidate_pairs)
        np.testing.assert_allclose(grouped.retained_percent + grouped.excluded_percent, 100)
        assert grouped[["retained_percent","excluded_percent"]].ge(0).all().all()
        assert grouped[["retained_percent","excluded_percent"]].le(100).all().all()
        totals = grouped.groupby("target_year")[["candidate_pairs", "retained_pairs", "excluded_pairs"]].sum()
        reference = counts.set_index("target_year")[totals.columns]
        pd.testing.assert_frame_equal(totals, reference, check_dtype=False)
    exclusive = pd.read_csv(ROOT / "outputs/tables/selection_exclusive.csv")
    assert exclusive.groupby("target_year").pairs.sum().eq(208).all()
    quality = pd.read_csv(ROOT / "outputs/tables/selection_quality.csv", keep_default_na=False)
    assert quality.groupby("Year").candidate_cells.sum().eq(208).all()
    observed = pd.read_csv(ROOT / "outputs/tables/selection_observed.csv")
    assert (observed.observable_2025_outcomes + observed.unobservable_2025_outcomes).eq(observed.candidate_pairs).all()
    assert observed.candidate_pairs.sum() == 208
    pairs = pd.read_csv(ROOT / "outputs/tables/selection_pairs.csv", keep_default_na=False)
    assert not {"target_actual","lag_actual","VALUE"} & set(pairs.columns)
    reason_fields = ["has_F","has_x","has_unavailable","has_not_applicable","has_E"]
    reasons = pd.read_csv(ROOT / "outputs/tables/selection_reasons.csv").set_index("target_year")
    pd.testing.assert_frame_equal(pairs.groupby("target_year")[reason_fields].sum(), reasons[reason_fields], check_dtype=False)
    dictionary = pd.read_csv(ROOT / "docs/US-04_data_dictionary.csv", keep_default_na=False)
    assert len(dictionary) == 98
    assert len(dictionary) == len(dictionary.drop_duplicates(["dataset", "variable", "table_id"]))
    assert len(dictionary[dictionary.dataset.eq("source_measure")]) == 17
    # Test semantic mappings, not just the presence of dictionary rows. A
    # complete dictionary can still cite the wrong source or denominator.
    def field(dataset: str, variable: str):
        """Return one uniquely documented field for focused semantic checks."""
        selected = dictionary[(dictionary.dataset == dataset) & (dictionary.variable == variable)]
        assert len(selected) == 1
        return selected.iloc[0]
    assert field("development_input", "lag_actual").table_id == "33100825"
    assert field("development_input", "target_actual").table_id == "33101004"
    assert field("test_metadata_input", "target_quality").table_id == "33101167"
    assert field("test_metadata_input", "lag_actual_quality").table_id == "33101004"
    planned = field("panel_metadata_input", "planned_quality")
    assert planned.table_id == "33100878;33101045;33101207"
    assert "3310100401" not in planned.source_url
    assert "employer-establishment" in field("development_input", "target_actual").denominator
    for row in dictionary[dictionary.variable.eq("retained_percent")].itertuples():
        assert "same transition" in row.denominator
        assert "candidate domain pairs" in row.unit
    assert not dictionary.eq("See source_measure rows and workflow definition").any().any()
    assert not dictionary[["definition","unit","denominator","source_url","predictive_eligibility","instrument_item"]].eq("").any().any()
    measures = dictionary[dictionary.dataset.eq("source_measure")]
    survey = measures[measures.family.isin(["actual","planned","reasons","changes"])]
    assert len(survey) == 12 and survey.instrument_url.str.startswith("https://www.statcan.gc.ca/").all()
    assert survey.quality.str.contains("SE bands",regex=False).all()
    assert not measures.predictive_eligibility.eq("Not applicable").any()
    for row in measures[measures.family.eq("reasons")].itertuples():
        assert "no plans" in row.denominator
    for row in measures[measures.family.eq("changes")].itertuples():
        assert "planning AI" in row.denominator
    missing_definitions = []
    for path in (ROOT / "outputs/tables").glob("selection_*.csv"):
        columns = next(csv.reader(path.open()))
        documented = set(dictionary.loc[dictionary.dataset.eq(path.name), "variable"])
        missing_definitions.extend(f"{path.name}/{column}" for column in set(columns) - documented)
    assert not missing_definitions
    script_safety = []
    forbidden_imports = {"sklearn", "requests", "urllib", "httpx", "socket"}
    for path in [ROOT / "src" / name for name in SCOPED_SCRIPTS]:
        tree = ast.parse(path.read_text())
        imports = {node.module.split('.')[0] for node in ast.walk(tree)
                   if isinstance(node, ast.ImportFrom) and node.module}
        imports |= {alias.name.split('.')[0] for node in ast.walk(tree)
                    if isinstance(node, ast.Import) for alias in node.names}
        assert not imports & forbidden_imports, (path.name, imports & forbidden_imports)
        script_safety.append({"script": path.name, "syntax": "Passed", "forbidden_imports": []})
    return {"status": "PASSED", "synthetic_zero_F_E_and_key_checks": True,
            "aggregate_partitions_and_dictionary_checks": True,
            "script_static_safety": script_safety, "reconciliation_synthetic_tests": self_test(),
            "source_data_read": False, "independent_acceptance": False}


def notebook_binding():
    """Keep old execution evidence historical when any bound script changes."""
    execution = json.loads((ROOT / "outputs/validation/us03_us04/notebook_execution.json").read_text())
    if execution["errors"] != 0 or execution["code_cells_executed"] != 9:
        return {"status": "FAILED", "reason": "Historical execution reported errors or wrong cell count"}
    if set(execution["script_sha256"]) != set(SCOPED_SCRIPTS):
        return {"status": "FAILED", "reason": "Execution binding has missing or extra scripts"}
    changed = [name for name, digest in execution["script_sha256"].items()
               if hashlib.sha256((ROOT / "src" / name).read_bytes()).hexdigest() != digest]
    return {"status": "BLOCKED" if changed else "PASSED", "changed_scripts": changed,
            "reason": "Historical notebook is not evidence of execution with changed scripts" if changed else "Historical script bindings match"}


def overall_status(checks):
    """Failed checks dominate blocked checks; incomplete runs never pass."""
    states = [x["status"] for x in checks.values()]
    if "FAILED" in states:
        return "FAILED", 1
    if "BLOCKED" in states:
        return "INCOMPLETE", 2
    return "PASSED", 0


def validate():
    """Write a separate scoped report; preserve historical full-validation JSON."""
    checks = {}
    for name, function in [("source_fingerprints", source_preflight),
                           ("independent_deliverables", independent_checks),
                           ("notebook_execution_binding", notebook_binding)]:
        try:
            checks[name] = function()
        except (AssertionError, ValueError, FileNotFoundError, KeyError, OSError) as error:
            # A missing published artifact or invalid input is a failure. Only
            # deliberately identified unavailable source evidence is BLOCKED.
            checks[name] = {"status": "FAILED", "error_type": type(error).__name__,
                            "reason": str(error)}
    checks["source_metadata_joins"] = {"status": "BLOCKED", "reason": "Legacy loader opens mixed-year outcome-bearing files; not executed"}
    status, code = overall_status(checks)
    result = {"status": status, "exit_code": code, "checks": checks,
              "original_archive_bytes_read": False, "project_models_fitted": False,
              "source_integrity_passed": False, "independent_acceptance": False,
              "historical_records_preserved": True,
              "validator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    output = ROOT / "outputs/validation/us03_us04/reviewer_scoped_checks.json"
    output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(validate())
