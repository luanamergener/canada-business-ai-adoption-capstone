"""Validate the real scoped outputs and useful exclusion-rule edge cases.

No model or held-out outcome is loaded here. Permitted development values are
read through the allowlisted helper for local consistency checks. Source hashes
are checked byte-for-byte without interpreting held-out values.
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
from selection_workflow import classify_pairs, validate_keys, load_inputs, SOURCE, SCOPED_SCRIPTS
from reconcile_handoff import self_test


def validate() -> None:
    """Check source immutability, output reconciliation and exclusion boundaries.

    Parameters: none. Returns: None; writes outputs/validation/us03_us04/final_checks.json.
    Assumptions: prior fingerprints were captured before the final check.
    Limitations: checks do not establish publication or independent acceptance.
    """
    fingerprints = list(csv.DictReader((ROOT / "outputs/validation/us03_us04/input_fingerprints.csv").open()))
    changed = [x["source_path"] for x in fingerprints
               if hashlib.sha256((SOURCE / Path(x["source_path"]).relative_to("SOURCE_ARCHIVE_NOT_INCLUDED")).read_bytes()).hexdigest() != x["sha256"]]
    if changed:
        raise ValueError(f"Original source files changed: {changed}")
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
    # Reconcile transition metadata against the local panel by explicit keys.
    # This checks internal coherence only; it does not certify Fernando's
    # unpublished handoff or load any 2026 numerical outcome/predictor values.
    inputs = load_inputs()
    panel = inputs["panel_metadata"]
    reconciled = []
    for name in ["development", "test_metadata"]:
        pairs = inputs[name]
        assert pairs.segment_id.eq(pairs.GEO + "|" + pairs.NAICS).all()
        for year_column, quality_column in [("target_year", "target_quality"), ("predictor_year", "lag_actual_quality")]:
            # Restrict panel to the compared cycle before the full key join;
            # otherwise unrelated panel years would appear as false unmatched rows.
            year = int(pairs[year_column].iloc[0])
            cycle = panel[panel.Year.eq(year)][["Year", "GEO", "NAICS", "actual_quality"]]
            joined = pairs.merge(cycle, left_on=[year_column, "GEO", "NAICS"],
                right_on=["Year", "GEO", "NAICS"], how="outer", validate="one_to_one", indicator=True)
            assert joined._merge.eq("both").all()
            assert joined[quality_column].eq(joined.actual_quality).all()
            reconciled.append({"cohort": name, "cycle": year, "quality_field": quality_column, "matched_domains": len(joined)})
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
    execution = json.loads((ROOT / "outputs/validation/us03_us04/notebook_execution.json").read_text())
    assert execution["errors"] == 0 and execution["code_cells_executed"] == 9
    # Bind the recorded execution to the exact current scripts, not just a
    # successful run count from an older code version.
    assert set(execution["script_sha256"]) == set(SCOPED_SCRIPTS)
    for name, digest in execution["script_sha256"].items():
        assert hashlib.sha256((ROOT / "src" / name).read_bytes()).hexdigest() == digest
    reconciliation_tests = self_test()
    result = {"source_fingerprints_unchanged": len(fingerprints), "changed_sources": changed,
        "synthetic_zero_preserved": True, "synthetic_F_missing_preserved": True,
        "synthetic_E_excluded_from_primary": True, "duplicate_keys_rejected": True,
        "group_totals_reconcile": True, "local_panel_transition_reconciliation": reconciled, "false_negative_AD_flag_rejected": True, "output_dictionary_coverage": "All selection CSV columns documented",
        "source_measures_documented": 17, "dictionary_source_and_denominator_checks": "Passed", "percentage_and_partition_checks": "Passed", "reconciliation_synthetic_tests": reconciliation_tests, "real_Fernando_reconciliation": "Pending; no real handoff processed", "script_static_safety": script_safety,
        "notebook_execution": execution, "independent_approval": False, "publication": "Local only"}
    (ROOT / "outputs/validation/us03_us04/final_checks.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    validate()
