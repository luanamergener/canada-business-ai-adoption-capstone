"""Verify saved development integration without fitting or temporal execution."""
from __future__ import annotations

import csv
from decimal import Decimal
import hashlib
import importlib.metadata
import io
import json
import math
from pathlib import Path
import platform

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "config/technical_closure_sources.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def preserved_files(root=ROOT, contract_path=CONTRACT):
    """Verify a fixed reviewed inventory, never discover data directories."""
    contract = json.loads(Path(contract_path).read_bytes())
    require(contract["schema"] == "technical-closure-preservation-v1", "Unknown preservation contract")
    checked = {}
    for relative, expected in contract["preserved_sha256"].items():
        path = Path(relative)
        require(not path.is_absolute() and ".." not in path.parts, "Unsafe preservation path")
        # This inventory may contain development evidence only.
        allowed = ("data/processed/", "data/reference/statistical_findings/", "data/reference/o1_4/",
                   "data/reference/week4_modeling/", "data/interim/development_panel_provisional_v1/",
                   "data/interim/week3_transitions_provisional_v3/", "data/interim/week3_transitions_provisional_v4/",
                   "outputs/analysis/", "outputs/model_results/development/", "reports/statistical_findings.md",
                   "config/statistical_findings_sources.json", "config/o1_4_sources.json",
                   "config/o1_4_development_execution.json", "config/week4_model_configuration.json",
                   "src/predictive_modeling.py", "src/o1_4_evidence.py", "src/o1_4_nested_models.py")
        require(relative.startswith(allowed), "Non-development preservation path")
        target = Path(root) / path
        require(not any(p.is_symlink() for p in (target, *target.parents)), "Symlink preservation path")
        raw = target.read_bytes()
        require(sha(raw) == expected, f"Preserved bytes changed: {relative}")
        checked[relative] = expected
    require(bool(checked), "Empty preservation inventory")
    return checked


def csv_rows(path):
    return list(csv.DictReader(io.StringIO(Path(path).read_bytes().decode("utf-8-sig"))))


def compare_rows(actual, expected, keys, numeric=(), tolerance=1e-12):
    """Compare exact keys/text and finite numbers; never silently drop rows."""
    def index(rows):
        result = {}
        for row in rows:
            key = tuple(str(row[k]) for k in keys)
            require(key not in result, "Duplicate comparison key")
            result[key] = row
        return result
    left, right = index(actual), index(expected)
    require(left.keys() == right.keys(), "Historical/current membership differs")
    comparisons = 0
    for key, row in left.items():
        other = right[key]
        require(row.keys() == other.keys(), "Historical/current fields differ")
        for field, value in row.items():
            if field in numeric:
                a, b = float(value or "nan"), float(other[field] or "nan")
                both_missing = math.isnan(a) and math.isnan(b)
                require(both_missing or (math.isfinite(a) and math.isfinite(b) and
                        math.isclose(a, b, rel_tol=tolerance, abs_tol=tolerance)),
                        f"Historical/current numeric mismatch: {field}")
            else:
                require(str(value) == str(other[field]), f"Historical/current text mismatch: {field}")
            comparisons += 1
    return {"rows": len(left), "fields_compared": comparisons, "differences": 0}


def reconcile_history():
    from . import statistical_analysis as descriptive
    from . import transition_dataset as transitions

    canonical = ROOT / "data/processed"
    manifest = json.loads((canonical / "cleaned_analytical_dataset_manifest.json").read_bytes())
    require(manifest["status"] == "ACCEPTED" and manifest["dataset_frozen"] is True,
            "Canonical development release is not accepted/frozen")
    historical = ROOT / "data/interim/development_panel_provisional_v1"
    for current, old in (("cleaned_analytical_dataset.csv", "development_panel.csv"),
                         ("cleaned_analytical_dataset_lineage.csv", "source_lineage.csv")):
        raw = (canonical / current).read_bytes()
        require(sha(raw) == manifest["output_sha256"][current], "Canonical CSV hash differs")
        require(raw == (historical / old).read_bytes(), "Historical/canonical CSV bytes differ")
    data, _ = descriptive.load_and_validate(historical)
    contract = json.loads((ROOT / "config/statistical_findings_sources.json").read_bytes())
    source = {item["id"]: item for item in contract["sources"]}
    numeric = ("eligible_pct", "unweighted_mean_pct", "median_pct", "segment_sd_pp", "min_pct", "q1_pct", "q3_pct", "max_pct")
    reconciled = {}
    annual_counts = {}
    for allowed, sample in (("ABCD", "primary_AD"), ("ABCDE", "sensitivity_AE")):
        for dimension, grouping in (("year", ["Year"]),
                ("industry", ["Year", "NAICS", "original_industry"]),
                ("geography", ["Year", "GEO", "original_geography"])):
            identifier = f"{dimension}_{sample}"
            computed = descriptive.summarize(data, grouping, allowed, sample)
            # Preserve the historical producer's serialization and status vocabulary.
            expected = list(csv.DictReader(io.StringIO(computed.to_csv(index=False))))
            actual = csv_rows(ROOT / source[identifier]["local_file"])
            reconciled[identifier] = compare_rows(actual, expected, grouping, numeric)
            if dimension == "year":
                annual_counts[sample] = {r["Year"]: int(r["eligible_n"]) for r in actual}
    accounting = data.groupby(["Year", "actual_value_state", "actual_quality"], dropna=False).size().rename("segment_year_n").reset_index()
    expected = list(csv.DictReader(io.StringIO(accounting.to_csv(index=False))))
    reconciled["accounting"] = compare_rows(csv_rows(ROOT / source["accounting"]["local_file"]), expected,
                                          ["Year", "actual_value_state", "actual_quality"])
    # Recompute changes from the accepted 2024-2025 panel, using existing rules.
    endpoints, _, _ = transitions.read_development_panel(
        panel_path=canonical / "cleaned_analytical_dataset.csv",
        lineage_path=canonical / "cleaned_analytical_dataset_lineage.csv",
        manifest_path=canonical / "cleaned_analytical_dataset_manifest.json")
    pairs = transitions.development_transition_rows(endpoints)
    computed = transitions.summarize_development_changes(pairs)
    rounded = set(transitions.SUMMARY_MEAN_FIELDS)
    expected = [{k: (transitions._summary_mean_text(v) if k in rounded else transitions._decimal_text(v))
                 if isinstance(v, Decimal) else "" if v is None else str(v) for k, v in r.items()} for r in computed]
    matched = csv_rows(ROOT / source["matched"]["local_file"])
    reconciled["matched_accepted_panel"] = compare_rows(matched, expected, ["sample", "dimension", "code"])
    for version in ("v3", "v4"):
        rows = csv_rows(ROOT / f"data/interim/week3_transitions_provisional_{version}/change_summary.csv")
        reconciled[f"matched_{version}"] = compare_rows(matched, rows, ["sample", "dimension", "code"])
    validation = json.loads((ROOT / source["validation"]["local_file"]).read_bytes())
    for role, filename in (("panel", "cleaned_analytical_dataset.csv"),
                           ("lineage", "cleaned_analytical_dataset_lineage.csv")):
        raw = (canonical / filename).read_bytes()
        require(validation[role + "_sha256"] == sha(raw.replace(b"\n", b"\r\n")),
                "Historical CRLF provenance differs from canonical bytes")
    require(validation["panel_rows"] == validation["lineage_rows"] == len(data) == 416,
            "Historical validation counts differ")
    for sample, counts in annual_counts.items():
        require({str(r["Year"]): r["eligible_n"] for r in validation["annual_samples"][sample]} == counts,
                "Historical annual sample counts differ")
    return {"status": "RECONCILED_SAVED_DEVELOPMENT_ONLY", "comparisons": reconciled,
            "annual_eligible_counts": annual_counts, "candidate_pairs": len(pairs),
            "matched_primary": sum(r["eligible_primary"] for r in pairs),
            "matched_sensitivity": sum(r["eligible_sensitivity"] for r in pairs),
            "historical_status_and_pins_preserved": True, "independent_acceptance_created": False,
            "legacy_all_year_metadata_handoff": "Separate archived record remains pending; no source archive opened",
            "numeric_comparison_tolerance": 1e-12}


def verify_nested():
    from . import o1_4_nested_models as nested
    provenance = json.loads((ROOT / "outputs/analysis/o1_4_nested_provenance.json").read_bytes())
    for name, digest in provenance["output_sha256"].items():
        require(Path(name).name == name, "Unsafe nested output name")
        require(sha((ROOT / "outputs/analysis" / name).read_bytes()) == digest, "Nested output changed")
    metrics = csv_rows(ROOT / "outputs/analysis/o1_4_nested_model_metrics.csv")
    increments = csv_rows(ROOT / "outputs/analysis/o1_4_incremental_r2.csv")
    require(len(metrics) == 8 and len(increments) == 10, "Nested result inventory differs")
    index = {(r["sample"], r["model"]): r for r in metrics}
    require(set(index) == {(s, m) for s in nested.evidence.SAMPLES for m in nested.MODELS}, "Nested model keys differ")
    for row in metrics:
        result = nested.scalar_fit_metrics(int(row["n"]), int(row["rank"]), int(row["parameters"]), float(row["sse"]), float(row["sst"]))
        for field in ("r2", "adjusted_r2"):
            nested.compatible(row[field], result[field], "Nested metric arithmetic differs")
    for row in increments:
        change = float(index[row["sample"], row["expanded_model"]]["r2"]) - float(index[row["sample"], row["reduced_model"]]["r2"])
        nested.compatible(row["delta_r2"], change, "Nested increment differs")
        nested.compatible(row["variance_explained_percentage_points"], 100 * change, "Nested increment units differ")
    return {"metrics_checked": len(metrics), "increments_checked": len(increments),
            "reference": nested.preparation_status(), "models_fitted": False}


def verify_temporal_candidate():
    """Inspect draft metadata/code hashes only; no features, labels or execution."""
    directory = ROOT / "outputs/validation/technical_closure/temporal_candidate"
    raw = (directory / "temporal_bound_freeze.json").read_bytes()
    packet = json.loads(raw)
    require(packet["status"] == "DRAFT_NOT_AUTHORIZED" and
            all(v is None for v in packet["member_approval_links"].values()), "Candidate must remain unapproved")
    require(not packet["operational_readiness_verified"] and not packet["custodian_test_eligibility_confirmed"],
            "Candidate must not imply readiness or custodian acceptance")
    expected = {name: sha((ROOT / "src" / name).read_bytes()) for name in
                ("__init__.py", "core_model_data.py", "temporal_evaluation.py", "temporal_handoff.py")}
    require(packet["implementation_sha256"] == expected, "Candidate implementation pins are stale")
    require(packet["models"] == ["linear", "persistence", "training_mean"] and
            packet["expected_test_count"] == len(packet["expected_ids"]) == len(set(packet["expected_ids"])) == 146 and
            packet["sample"] == "primary_AD" and packet["years"] == [2025, 2026] and
            packet["range_tolerance_pp"] == 1e-10 and packet["prediction_clipping"] is False,
            "Candidate frozen specification differs")
    require(packet["feature_sha256"] == "60768a051d082b26ba3046908dbfc5d17aa708e8950a71e3485e27a4285c615a",
            "Candidate feature pin differs")
    sources = {name: sha((ROOT / "outputs/model_results/development" / name).read_bytes()) for name in
               ("manifest.json", "model_configuration.json", "linear_coefficients.csv", "linear_residuals.csv")}
    require(packet["source_sha256"] == sources, "Candidate development pins differ")
    residuals = [r for r in csv_rows(ROOT / "outputs/model_results/development/linear_residuals.csv")
                 if r['sample'] == 'primary_AD']
    require(len(residuals) == 156 and packet['development_training_mean_percent'] ==
            math.fsum(float(r['observed_percent']) for r in residuals) / len(residuals), "Candidate training mean differs")
    template = json.loads((directory / "execution_record_TEMPLATE.json").read_bytes())
    require(template['status'] == 'DRAFT_NOT_AUTHORIZED' and template['freeze_sha256'] == sha(raw) and
            all(v is None for v in template['member_approval_links'].values()) and
            template['runtime_identity'] == {'host': None, 'user': None}, "Execution template must remain draft")
    original = (ROOT / "outputs/validation/temporal_bound_freeze_draft/temporal_bound_freeze.json").read_bytes()
    require(sha(original) == "0f61f6b17703924d2dc86075cfb7c3d2aa24c6ced734793df67376f17db688f5",
            "Original temporal draft changed")
    return {"candidate_sha256": sha(raw), "original_draft_preserved": True,
            "status": "DRAFT_NOT_AUTHORIZED", "features_or_outcomes_read": False,
            "implementation_sha256": expected}


def verify_closure(output_dir):
    from . import main as shared
    from . import statistical_findings as findings
    from . import o1_4_evidence as evidence
    from . import visualization

    output = shared.destination(output_dir, [ROOT / "data", ROOT / "outputs", ROOT / "config"])
    before = preserved_files()
    def build(stage):
        development = shared.verify_development(
            inputs={role: ROOT / path for role, path in shared.INPUTS.items()},
            config_path=ROOT / "config/week4_model_configuration.json",
            result_dir=ROOT / "outputs/model_results/development", output_dir=stage / "development_review",
            expected_acceptance_sha256=shared.ACCEPTANCE_SHA256)
        table, report, excluded = findings.generate(findings.DEFAULT_MANIFEST, ROOT)
        for path, raw in (("outputs/analysis/statistical_findings.csv", table), ("reports/statistical_findings.md", report)):
            require((ROOT / path).read_bytes() == raw, "Statistical findings require regeneration")
        products = evidence.products()
        for path, raw in products.items():
            require((ROOT / path).read_bytes() == raw, "O1.4 evidence requires regeneration")
        history = reconcile_history()
        nested = verify_nested()
        temporal_candidate = verify_temporal_candidate()
        _, release = visualization.read_panel_release()
        data = visualization.load_panel()
        require(len(data) == 416 and release["status"] == "ACCEPTED", "Visualization consumer release differs")
        require(preserved_files() == before, "Preserved files changed during verification")
        for name, value in (("historical_reconciliation.json", history), ("nested_verification.json", nested)):
            (stage / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        handoff = []
        for relative, keys, units in (
            ("data/processed/cleaned_analytical_dataset.csv", ["GEO", "NAICS", "Year"], "adoption percent, quality and value state"),
            ("outputs/model_results/development/model_comparison.csv", ["sample", "model"], "MAE/RMSE in adoption percentage points; R2 dimensionless"),
            ("outputs/model_results/development/oof_predictions.csv", ["sample", "model", "transition_id"], "adoption percent and signed errors in percentage points"),
            ("outputs/model_results/development/group_metrics.csv", ["sample", "model", "group_type", "group_code"], "metrics by geography/industry group; preserve n and undefined R2"),
            ("outputs/analysis/o1_4_adjusted_associations.csv", ["sample", "evidence_id"], "coefficient/contrast units and reference identities declared in rows"),
            ("outputs/analysis/o1_4_sensitivity.csv", ["evidence_id"], "primary/sensitivity comparison; overlapping populations"),
            ("outputs/analysis/o1_4_nested_model_metrics.csv", ["sample", "model"], "in-sample R2 and adjusted R2; dimensionless"),
            ("outputs/analysis/o1_4_incremental_r2.csv", ["sample", "comparison"], "delta R2 and percentage points of variance explained"),
            ("outputs/analysis/statistical_findings.csv", ["finding_id", "evidence_id"], "claim/provenance evidence; do not join one-to-many to segment facts")):
            raw = (ROOT / relative).read_bytes()
            rows = csv_rows(ROOT / relative)
            if keys:
                require(len({tuple(r[k] for k in keys) for r in rows}) == len(rows), "Handoff grain is not unique")
            handoff.append({"path": relative, "sha256": sha(raw), "rows": len(rows),
                            "fields": list(rows[0]) if rows else [], "verified_unique_keys": keys,
                            "units_and_use": units, "scope": "2024-2025 development evidence"})
        (stage / "technical_handoff_inventory.json").write_text(json.dumps(
            {"files": handoff, "temporal_performance_included": False,
             "limitations": "Aggregate unweighted segment evidence; no causal or survey-significance claim"},
            indent=2) + "\n", encoding="utf-8")
        return {"schema": "technical-closure-verification-v1", "status": "PASSED_SAFE_TECHNICAL_VERIFICATION",
                "mode": "SAVED_DEVELOPMENT_ONLY_NO_REFIT", "development_review": development,
                "historical_reconciliation": history, "nested_arithmetic": nested,
                "temporal_candidate_metadata": temporal_candidate,
                "statistical_findings": {"excluded": len(excluded), "artifacts_checked": 2},
                "o1_4_artifacts_checked": len(products), "visualization_panel_rows": len(data),
                "preserved_sha256": before, "python": platform.python_version(),
                "packages": {p: importlib.metadata.version(p) for p in ("numpy", "pandas", "scipy", "scikit-learn", "matplotlib")},
                "new_project_data_model_fitting": False, "protected_outcomes_accessed": False,
                "real_temporal_predictions_or_scores_generated": False,
                "independent_human_review": False, "execution_authorization_created": False,
                "remaining_human_gates": ["independent review and merge decisions", "custody and exact label mapping attestation",
                                         "runtime readiness signoff", "four-member temporal freeze", "phase-specific execution authorization"]}
    return shared.publish(output, build)
