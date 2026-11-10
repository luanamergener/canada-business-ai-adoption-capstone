"""Nested OLS comparison with explicit execution records.

No fitting occurs on import or during --check-reference. The original readiness
route remains locked; explicit user-authorized development execution is a
separate recorded departure, not OS isolation, independent signoff or compliance.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
import getpass
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import tempfile

from src import o1_4_evidence as evidence

ROOT = evidence.ROOT
MODEL_SOURCE_COMMIT = evidence.COMMIT
SOURCE_DOCUMENTATION_COMMIT = "d9ea55c0994234b9397c82545ed38ec0260937e8"
TRANSITION_MANIFEST_SHA256 = "e650ce7bc7350db96f7a25064c6eb62e2043933d7c58d17728330c1191f55238"
# Deliberately unregistered. A JSON file, CLI switch or prior dataset approval
# cannot supply the missing independent operational authorization.
REVIEWED_EXECUTION_RECORD_SHA256 = None
USER_AUTHORIZED_RECORD_SHA256 = "67f3c414af5f10527657e43d33a06fb9e325cf9404049873341fc1ba11b3064f"
REL_TOL = ABS_TOL = 1e-8
MODELS = {
    "M0": ("prior",),
    "M1": ("prior", "geography"),
    "M2": ("prior", "industry"),
    "M3": ("prior", "geography", "industry"),
}
FORMULAS = {m: "AI_2025 ~ 1 + AI_2024" + (" + geography" if "geography" in blocks else "")
            + (" + industry" if "industry" in blocks else "") for m, blocks in MODELS.items()}
COMPARISONS = (
    ("joint_geography_industry", "joint", "M0", "M3"),
    ("geography_given_industry", "conditional", "M2", "M3"),
    ("industry_given_geography", "conditional", "M1", "M3"),
    ("geography_after_prior", "sequential", "M0", "M1"),
    ("industry_after_prior", "sequential", "M0", "M2"),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compatible(actual, expected, label):
    evidence.require(math.isfinite(float(actual)) and math.isfinite(float(expected))
                     and math.isclose(float(actual), float(expected), rel_tol=REL_TOL, abs_tol=ABS_TOL), label)


def load_reference():
    """Read only the existing nine pinned O1.4 exports; no model/input loader."""
    contract, tables, diagnostics, manifest, config = evidence.load_sources()
    evidence.validate(contract, tables, diagnostics, manifest, config)
    return contract, tables, diagnostics, manifest, config


def preparation_status():
    contract, tables, diagnostics, manifest, config = load_reference()
    return {"status": "REFERENCE_VERIFIED_READ_ONLY",
            "execution_enabled": REVIEWED_EXECUTION_RECORD_SHA256 is not None,
            "user_authorized_execution_record_available": (ROOT / "config/o1_4_development_execution.json").is_file(),
            "nested_result_files_available": (ROOT / "outputs/analysis/o1_4_nested_model_metrics.csv").is_file(),
            "source_commit": contract["source_commit"], "dataset_version": manifest["dataset_version"],
            "sample_counts": contract["expected_counts"], "formulas": FORMULAS,
            "planned_comparisons": [c[0] for c in COMPARISONS], "models_fitted": False,
            "operational_readiness_verified": False}


def require_execution_record(path):
    """Fail before input reads/imports until an independently reviewed pin exists."""
    if REVIEWED_EXECUTION_RECORD_SHA256 is None:
        raise PermissionError("Real-data nested OLS is locked: no adopted development-execution decision, "
                              "verified controls and independent execution-record digest are registered. "
                              "The historical PR25 deviation is not authorization for this run.")
    evidence.require(path is not None, "Supply the independently approved execution record")
    p = Path(path)
    evidence.require(p.is_file() and not p.is_symlink(), "Execution record must be a regular file")
    raw = p.read_bytes()
    evidence.require(digest(raw) == REVIEWED_EXECUTION_RECORD_SHA256, "Execution record fingerprint mismatch")
    record = json.loads(raw)
    evidence.require(record.get("decision") == "APPROVED_FOR_THIS_EXECUTION"
                     and record.get("purpose") == "O1.4_nested_OLS"
                     and record.get("dataset_version") == "development-panel-v1"
                     and record.get("years") == [2024, 2025]
                     and record.get("permitted_models") == list(MODELS)
                     and record.get("protected_temporal_evaluation_authorized") is False,
                     "Approval does not cover this exact development execution")
    for field in ("authorization_reference", "applicable_protocol_reference", "custodian_acceptance_reference",
                  "operator_acceptance_reference", "identity_access_mount_evidence_reference",
                  "denied_file_network_evidence_reference", "independent_signoff_reference"):
        evidence.require(isinstance(record.get(field), str) and bool(record[field].strip()),
                         f"Missing independently reviewed evidence reference: {field}")
    evidence.require(record.get("runtime_identity") == {"host": platform.node(), "user": getpass.getuser()},
                     "Execution identity differs from the approved identity")
    return record, digest(raw)


def scalar_fit_metrics(n, rank, parameters, sse, sst):
    """Arithmetic only; no observations, matrices or fitted estimators are read."""
    evidence.require(type(n) is int and type(rank) is int and type(parameters) is int
                     and 1 <= rank == parameters < n, "Singular/overparameterized design")
    evidence.require(math.isfinite(sse) and math.isfinite(sst) and sse >= 0 and sst > 0,
                     "Invalid SSE/SST")
    r2 = 1 - sse / sst
    adjusted = 1 - (sse / (n - rank)) / (sst / (n - 1))
    compatible(adjusted, 1 - (1 - r2) * (n - 1) / (n - rank), "Adjusted R-squared formula disagreement")
    return {"n": n, "parameters": parameters, "rank": rank, "residual_df": n - rank,
            "sse": sse, "sst": sst, "r2": r2, "adjusted_r2": adjusted}


def require_user_execution_record(path):
    """Record explicit user execution authority without claiming protocol compliance."""
    evidence.require(path is not None, "Supply the exact user execution record")
    p = Path(path)
    evidence.require(p.is_file() and not p.is_symlink(), "Invalid execution record")
    raw = p.read_bytes()
    evidence.require(digest(raw) == USER_AUTHORIZED_RECORD_SHA256, "User execution record fingerprint mismatch")
    record = json.loads(raw)
    evidence.require(record["decision"] == "USER_AUTHORIZED_DEVELOPMENT_RUN_WITH_DOCUMENTED_DEPARTURE"
                     and record["purpose"] == "O1.4_nested_OLS"
                     and record["dataset_version"] == "development-panel-v1"
                     and record["years"] == [2024, 2025] and record["permitted_models"] == list(MODELS)
                     and record["protected_temporal_evaluation_authorized"] is False
                     and record["w1_02_compliance_verified"] is False
                     and record["independent_signoff_obtained"] is False
                     and record["team_exception_adopted"] is False,
                     "Execution record misrepresents the authorized scope or controls")
    evidence.require(record["runtime_identity"] == {"host": platform.node(), "user": getpass.getuser()},
                     "Execution identity differs from recorded identity")
    return record, digest(raw)


def restriction_columns(feature_names):
    """Exact column subsets of Luana's fitted full design, excluding intercept."""
    blocks = {"prior": [], "geography": [], "industry": []}
    for i, name in enumerate(feature_names):
        if name == "prior__prior_q2_adoption_percent":
            block = "prior"
        elif name.startswith("category__geography_code_"):
            block = "geography"
        elif name.startswith("category__industry_code_"):
            block = "industry"
        else:
            raise ValueError(f"Unexpected full-design feature: {name}")
        blocks[block].append(i)
    evidence.require(len(feature_names) == len(set(feature_names)) and len(blocks["prior"]) == 1
                     and len(blocks["geography"]) == 12 and len(blocks["industry"]) == 15,
                     "Full Core feature inventory mismatch")
    return {model: [i for b in predictor_blocks for i in blocks[b]] for model, predictor_blocks in MODELS.items()}


def incremental_variation(metrics):
    index = evidence.unique(metrics, ("sample", "model"), "nested metrics")
    evidence.require(set(index) == {(s, m) for s in evidence.SAMPLES for m in MODELS}, "Incomplete nested metrics")
    output = []
    for sample in evidence.SAMPLES:
        base = index[sample, "M0"]
        for model in MODELS:
            row = index[sample, model]
            evidence.require(row["n"] == base["n"] and row["sample_ids_sha256"] == base["sample_ids_sha256"]
                             and row["response_sha256"] == base["response_sha256"], "Nested samples/responses differ")
            compatible(row["sst"], base["sst"], "Nested SST differs")
        for label, kind, reduced, full in COMPARISONS:
            a, b = index[sample, reduced], index[sample, full]
            delta = b["r2"] - a["r2"]
            evidence.require(delta >= -ABS_TOL, "Nested R-squared monotonicity failed")
            output.append({"sample": sample, "comparison": label, "comparison_type": kind,
                "reduced_model": reduced, "expanded_model": full, "n": base["n"],
                "reduced_r2": a["r2"], "expanded_r2": b["r2"], "delta_r2": delta,
                "variance_explained_percentage_points": 100 * delta,
                "interpretation_limit": "In-sample explanatory variation; not adoption pp, causal attribution or predictive improvement"})
    return output


def _load_model_module(source_root, expected_hash):
    path = Path(source_root) / "src/predictive_modeling.py"
    evidence.require(path.is_file() and not path.is_symlink() and digest(path.read_bytes()) == expected_hash,
                     "Model implementation is not the reviewed Core implementation")
    import sys
    spec = importlib.util.spec_from_file_location("o14_reviewed_core", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _reconcile_m3(pipeline, rows, predictions, reference, residuals, coefficients):
    """Compare the temporary validation fit with immutable historical M3 exports."""
    import numpy as np
    evidence.require(len(rows) == reference["n"], "M3 population size mismatch")
    ids = [r["transition_id"] for r in rows]
    evidence.require(len(set(ids)) == len(ids) and set(ids) == set(reference["training_transition_ids"]), "M3 IDs differ")
    scaler = pipeline.named_steps["transform"].named_transformers_["prior"]
    encoder = pipeline.named_steps["transform"].named_transformers_["category"]
    refs = {"geography_code": str(encoder.categories_[0][0]), "industry_code": str(encoder.categories_[1][0])}
    evidence.require(refs == reference["reference_categories"], "M3 reference categories differ")
    beta = np.r_[pipeline.named_steps["regression"].intercept_, pipeline.named_steps["regression"].coef_].astype(float)
    beta[1] /= float(scaler.scale_[0])
    beta[0] -= beta[1] * float(scaler.mean_[0])
    terms = [("intercept", ""), (evidence.PRIOR, "")]
    for field, categories in zip(("geography_code", "industry_code"), encoder.categories_):
        terms.extend((field, str(c)) for c in categories[1:])
    evidence.require([list(x) for x in terms] == reference["original_unit_terms"], "M3 design term order differs")
    max_coefficient_error = 0.
    for term, value in zip(terms, beta):
        compatible(value, coefficients[term], "M3 coefficient mismatch")
        max_coefficient_error = max(max_coefficient_error, abs(float(value) - coefficients[term]))
    max_error = 0.
    for row, predicted in zip(rows, predictions):
        old = residuals[row["transition_id"]]
        evidence.require(Decimal(row[evidence.PRIOR]) == Decimal(old[evidence.PRIOR])
                         and Decimal(row["next_q2_adoption_percent"]) == Decimal(old["observed_percent"]), "M3 endpoints differ")
        compatible(predicted, old["fitted_percent"], "M3 fitted value mismatch")
        max_error = max(max_error, abs(float(predicted) - float(old["fitted_percent"])))
    return {"status": "RECONCILED", "max_fitted_absolute_error_pp": max_error,
            "max_coefficient_absolute_error": max_coefficient_error,
            "reference_categories": refs,
            "coefficient_comparisons": len(beta), "sample_ids_checked": len(ids)}


def run_authorized(*, approval_file, model_source_root, input_root, output_dir, user_authorized_development=False):
    # Mandatory boundary comes before reading project inputs or importing sklearn.
    approval, approval_hash = (require_user_execution_record(approval_file) if user_authorized_development
                               else require_execution_record(approval_file))
    contract, tables, diagnostics, source_manifest, config = load_reference()
    destination = Path(output_dir).resolve()
    evidence.require(not destination.exists(), "Choose a fresh output directory")
    module = _load_model_module(model_source_root, source_manifest["module_sha256"])
    root = Path(input_root)
    kwargs = {"panel_path": root / "data/processed/cleaned_analytical_dataset.csv",
        "lineage_path": root / "data/processed/cleaned_analytical_dataset_lineage.csv",
        "acceptance_manifest": root / "data/processed/cleaned_analytical_dataset_manifest.json",
        "development_csv": root / "data/interim/week3_transitions_provisional_v4/development.csv",
        "sensitivity_csv": root / "data/interim/week3_transitions_provisional_v4/sensitivity_development.csv",
        "transition_pairs_csv": root / "data/interim/week3_transitions_provisional_v4/transition_pairs.csv",
        "transition_manifest": root / "data/reference/week4_modeling/transition_manifest.json",
        "expected_acceptance_sha256": source_manifest["input_sha256"]["acceptance"]["sha256"]}
    loaded = module.load_accepted_development_inputs(**kwargs)
    evidence.require(loaded["evidence"]["input_sha256"] == source_manifest["input_sha256"], "Seven-input identity differs from M3")
    # No fitting occurs until authorization, pinned code, accepted inputs and
    # all sample memberships/endpoints have passed their read-only checks.
    by_sample = {}
    for sample, key in zip(evidence.SAMPLES, ("primary_rows", "sensitivity_rows")):
        rows = loaded[key]
        old = {r["transition_id"]: r for r in tables["linear_residuals.csv"] if r["sample"] == sample}
        evidence.require(len(rows) == contract["expected_counts"][sample] and {r["transition_id"] for r in rows} == set(old), "Sample differs from historical M3")
        for r in rows:
            evidence.require(Decimal(r[evidence.PRIOR]) == Decimal(old[r["transition_id"]][evidence.PRIOR])
                             and Decimal(r["next_q2_adoption_percent"]) == Decimal(old[r["transition_id"]]["observed_percent"]), "Sample endpoints differ")
        by_sample[sample] = rows, old
    import numpy as np
    import scipy
    import sklearn
    from sklearn.linear_model import LinearRegression
    from sklearn.metrics import r2_score
    records, reconciliations = [], {}
    for sample, (rows, old) in by_sample.items():
        target = np.asarray(module.numeric_targets(rows))
        pipeline = module.build_candidate_pipeline("linear")
        pipeline.fit(module.feature_array(rows), target)  # Temporary M3 validation fit only.
        transform = pipeline.named_steps["transform"]
        full = transform.transform(module.feature_array(rows))
        names = list(transform.get_feature_names_out([evidence.PRIOR, "geography_code", "industry_code"]))
        columns = restriction_columns(names)
        ref = next(d for d in diagnostics["fits"] if d["sample"] == sample)
        coefs = {(r["term"], r["code"]): float(r["estimate"]) for r in tables["linear_coefficients.csv"] if r["sample"] == sample}
        fitted_m3 = module.regression_predictions(pipeline, rows)
        reconciliations[sample] = _reconcile_m3(pipeline, rows, fitted_m3, ref, old, coefs)
        ids_hash = digest(json.dumps([r["transition_id"] for r in rows]).encode())
        response_hash = digest(json.dumps([r["next_q2_adoption_percent"] for r in rows]).encode())
        for model, cols in columns.items():
            x = full[:, cols]
            design = np.column_stack((np.ones(len(rows)), x))
            rank = int(np.linalg.matrix_rank(design))
            if model == "M3":
                predicted = np.asarray(fitted_m3)
            else:
                estimator = LinearRegression(fit_intercept=True)
                estimator.fit(x, target)
                predicted = estimator.predict(x)
            sse = math.fsum(float(y - p) ** 2 for y, p in zip(target, predicted))
            mean = math.fsum(map(float, target)) / len(target)
            sst = math.fsum((float(y) - mean) ** 2 for y in target)
            metrics = scalar_fit_metrics(len(rows), rank, design.shape[1], sse, sst)
            compatible(metrics["r2"], r2_score(target, predicted), "Independent sklearn R-squared differs")
            compatible(metrics["r2"], module.metrics(target, predicted)["r2"], "Core metric R-squared differs")
            if model == "M3":
                compatible(sse, ref["residual_sse_pp2"], "M3 SSE differs")
                compatible(metrics["r2"], ref["in_sample_metrics_not_validation"]["r2"], "M3 R-squared differs")
                evidence.require(rank == ref["rank"], "M3 rank differs")
                reconciliations[sample].update({"historical_sse": ref["residual_sse_pp2"], "reproduced_sse": sse,
                    "historical_r2": ref["in_sample_metrics_not_validation"]["r2"], "reproduced_r2": metrics["r2"],
                    "historical_rank": ref["rank"], "reproduced_rank": rank})
            records.append({"sample": sample, "model": model, "formula": FORMULAS[model],
                "predictor_blocks": ";".join(MODELS[model]), **metrics,
                "sample_ids_sha256": ids_hash, "response_sha256": response_hash,
                "fit_role": "temporary_reference_validation" if model == "M3" else "reduced_descriptive_OLS",
                "warnings": "Unweighted aggregate in-sample association; no causal or inferential claim"})
    increments = incremental_variation(records)
    output = {"o1_4_nested_model_metrics.csv": evidence.csv_bytes(records),
              "o1_4_incremental_r2.csv": evidence.csv_bytes(increments)}
    provenance = {"schema": "o1-4-nested-models-v1", "source_commit": MODEL_SOURCE_COMMIT,
        "dataset_version": source_manifest["dataset_version"], "input_sha256": loaded["evidence"]["input_sha256"],
        "historical_M3_sources": contract["files"], "model_specification": config, "formulas": FORMULAS,
        "sample_ids": {s: [r["transition_id"] for r in rows] for s, (rows, _) in by_sample.items()},
        "m3_reconciliation": reconciliations, "execution_record_sha256": approval_hash,
        "authorization_reference": approval["authorization_reference"], "protocol_reference": approval["applicable_protocol_reference"],
        "execution_record": approval,
        "implementation_sha256": digest(Path(__file__).read_bytes()),
        "relative_tolerance": REL_TOL, "absolute_tolerance": ABS_TOL,
        "dependencies": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "sklearn": sklearn.__version__},
        "protected_outcomes_accessed": False, "independent_end_to_end_reproduction": False,
        "validation": "Same accepted observations; full-rank exact restrictions; SSE/SST and adjusted-R2 arithmetic; M3 reconciliation; nested monotonicity",
        "output_sha256": {p: digest(b) for p, b in output.items()}}
    import sys
    provenance["execution_command"] = [sys.executable, "-B", "-m", "src.o1_4_nested_models", *sys.argv[1:]]
    output["o1_4_nested_provenance.json"] = (json.dumps(provenance, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".o1-4-nested-", dir=destination.parent) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir()
        for name, data in output.items():
            (stage / name).write_bytes(data)
        evidence.require(not destination.exists(), "Destination appeared; refusing overwrite")
        stage.rename(destination)
    return provenance


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-reference", action="store_true", help="Read-only validation and preparation status; no fits")
    mode.add_argument("--execute", action="store_true", help="Locked until independently approved operational evidence is registered")
    parser.add_argument("--approval-file", type=Path)
    parser.add_argument("--model-source-root", type=Path)
    parser.add_argument("--input-root", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--user-authorized-development-run", action="store_true",
                        help="Use the exact explicit user execution record; does not assert W1-02 compliance")
    args = parser.parse_args(argv)
    if args.check_reference:
        print(json.dumps(preparation_status(), indent=2))
    else:
        run_authorized(approval_file=args.approval_file, model_source_root=args.model_source_root,
                       input_root=args.input_root, output_dir=args.output_dir,
                       user_authorized_development=args.user_authorized_development_run)


if __name__ == "__main__":
    main()
