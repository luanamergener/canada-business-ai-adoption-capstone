"""Saved-development verification extracted from c18a417; no model execution."""
from __future__ import annotations
import argparse
import csv
from decimal import Decimal
import hashlib
import importlib.metadata
import io
import json
import math
from pathlib import Path
from .output_layout import output_path
import platform

ROOT=Path(__file__).resolve().parents[1]

CONTRACT=ROOT/"config/development_verification_sources.json"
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
                   'outputs/tables/o1_4_adjusted_associations.csv', 'outputs/tables/o1_4_diagnostic_summary.csv', 'outputs/tables/o1_4_incremental_r2.csv', 'outputs/tables/o1_4_nested_model_metrics.csv', 'outputs/validation/o1_4_nested_provenance.json', 'outputs/validation/o1_4_provenance.json', 'outputs/tables/o1_4_sensitivity.csv', 'outputs/tables/provisional_descriptive_geography_primary_AD.csv', 'outputs/tables/provisional_descriptive_geography_sensitivity_AE.csv', 'outputs/tables/provisional_descriptive_industry_primary_AD.csv', 'outputs/tables/provisional_descriptive_industry_sensitivity_AE.csv', 'outputs/tables/provisional_descriptive_year_primary_AD.csv', 'outputs/tables/provisional_descriptive_year_sensitivity_AE.csv', 'outputs/tables/provisional_statistical_value_accounting.csv', 'outputs/tables/provisional_validation_summary.csv', 'outputs/tables/statistical_findings.csv', 'outputs/validation/statistical_panel_checks.json', 'data/reference/output_layout/legacy_sources/o1_4_evidence.py', 'data/reference/output_layout/legacy_sources/o1_4_nested_models.py', "outputs/model_results/development/", "reports/statistical_findings.md",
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


def require_integrated_dependencies():
    required=('src/o1_4_evidence.py','src/provenance_reconciliation.py',
              'src/temporal_candidate_validation.py','src/temporal_handoff.py',
              'outputs/validation/technical_closure/temporal_candidate/temporal_bound_freeze.json')
    require(all((ROOT/name).is_file() for name in required),
            'Integrated profile requires PR27, provenance, PR28 and temporal hardening; no implicit skip')


def verify_development_profile(output_dir):
    from . import main as shared
    from . import statistical_findings as findings
    output=shared.destination(output_dir,[ROOT/'data',ROOT/'outputs',ROOT/'config'])
    before=preserved_files()
    def build(stage):
        review=shared.verify_development(inputs={r:ROOT/p for r,p in shared.INPUTS.items()},
            config_path=ROOT/'config/week4_model_configuration.json',
            result_dir=ROOT/'outputs/model_results/development',output_dir=stage/'development_review',
            expected_acceptance_sha256=shared.ACCEPTANCE_SHA256)
        table,report,excluded=findings.generate(findings.DEFAULT_MANIFEST,ROOT)
        require((ROOT/'outputs/tables/statistical_findings.csv').read_bytes()==table,'Stale findings table')
        require((ROOT/'reports/statistical_findings.md').read_bytes()==report,'Stale findings report')
        require(preserved_files()==before,'Saved inputs changed')
        return {'schema':'phase2-development-verification-v1','status':'VERIFIED_PENDING_INDEPENDENT_REVIEW',
                'mode':'DEVELOPMENT_SAVED_ONLY_NO_REFIT','profile':'development',
                'development_review':review,'preserved_files':len(before),'excluded_findings':len(excluded),
                'new_project_data_model_fitting':False,'protected_outcomes_accessed':False,
                'real_temporal_predictions_or_scores_generated':False,'execution_authorization_created':False,
                'workstream_closed':False,
                'deferred_to_integrated_profile':['PR27 O1.4','provenance reconciliation',
                                                'temporal candidate metadata','current-main visualization consumer']}
    return shared.publish(output,build)

def verify_closure(output_dir, profile="development"):
    require(profile in ("development","integrated"), "Unknown verification profile")
    if profile=="development":
        return verify_development_profile(output_dir)
    require_integrated_dependencies()
    from . import main as shared
    from . import statistical_findings as findings
    from . import o1_4_evidence as evidence
    from . import visualization
    from .provenance_reconciliation import reconcile_history, verify_nested
    from .temporal_candidate_validation import verify_temporal_candidate

    output = shared.destination(output_dir, [ROOT / "data", ROOT / "outputs", ROOT / "config"])
    before = preserved_files(contract_path=ROOT/"config/technical_closure_sources.json")
    def build(stage):
        development = shared.verify_development(
            inputs={role: ROOT / path for role, path in shared.INPUTS.items()},
            config_path=ROOT / "config/week4_model_configuration.json",
            result_dir=ROOT / "outputs/model_results/development", output_dir=stage / "development_review",
            expected_acceptance_sha256=shared.ACCEPTANCE_SHA256)
        table, report, excluded = findings.generate(findings.DEFAULT_MANIFEST, ROOT)
        for path, raw in (("outputs/tables/statistical_findings.csv", table), ("reports/statistical_findings.md", report)):
            require(output_path(ROOT, path).read_bytes() == raw, "Statistical findings require regeneration")
        products = evidence.products()
        for path, raw in products.items():
            require(output_path(ROOT, path).read_bytes() == raw, "O1.4 evidence requires regeneration")
        history = reconcile_history()
        nested = verify_nested()
        temporal_candidate = verify_temporal_candidate()
        _, release = visualization.read_panel_release()
        data = visualization.load_panel()
        require(len(data) == 416 and release["status"] == "ACCEPTED", "Visualization consumer release differs")
        require(preserved_files(contract_path=ROOT/"config/technical_closure_sources.json") == before, "Preserved files changed during verification")
        for name, value in (("historical_reconciliation.json", history), ("nested_verification.json", nested)):
            (stage / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        handoff = []
        for relative, keys, units in (
            ("data/processed/cleaned_analytical_dataset.csv", ["GEO", "NAICS", "Year"], "adoption percent, quality and value state"),
            ("outputs/model_results/development/model_comparison.csv", ["sample", "model"], "MAE/RMSE in adoption percentage points; R2 dimensionless"),
            ("outputs/model_results/development/oof_predictions.csv", ["sample", "model", "transition_id"], "adoption percent and signed errors in percentage points"),
            ("outputs/model_results/development/group_metrics.csv", ["sample", "model", "group_type", "group_code"], "metrics by geography/industry group; preserve n and undefined R2"),
            ("outputs/tables/o1_4_adjusted_associations.csv", ["sample", "evidence_id"], "coefficient/contrast units and reference identities declared in rows"),
            ("outputs/tables/o1_4_sensitivity.csv", ["evidence_id"], "primary/sensitivity comparison; overlapping populations"),
            ("outputs/tables/o1_4_nested_model_metrics.csv", ["sample", "model"], "in-sample R2 and adjusted R2; dimensionless"),
            ("outputs/tables/o1_4_incremental_r2.csv", ["sample", "comparison"], "delta R2 and percentage points of variance explained"),
            ("outputs/tables/statistical_findings.csv", ["finding_id", "evidence_id"], "claim/provenance evidence; do not join one-to-many to segment facts")):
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
