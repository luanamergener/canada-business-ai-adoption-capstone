"""Shared project entry point: offline analytical pipeline and saved-run review.

The run command orchestrates local reproduction in a fresh external run folder.
Existing synthetic and saved-development verification commands remain available.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile

from . import predictive_modeling as modeling


ROOT = Path(__file__).resolve().parents[1]
ACCEPTANCE_SHA256 = "16ba7fc39cbd475184eb98e5d5010003b8920d3c92972ea2638e94978393e9e0"
INPUTS = {
    "panel_path": "data/processed/cleaned_analytical_dataset.csv",
    "lineage_path": "data/processed/cleaned_analytical_dataset_lineage.csv",
    "acceptance_manifest": "data/processed/cleaned_analytical_dataset_manifest.json",
    "development_csv": "data/interim/week3_transitions_provisional_v4/development.csv",
    "sensitivity_csv": "data/interim/week3_transitions_provisional_v4/sensitivity_development.csv",
    "transition_pairs_csv": "data/interim/week3_transitions_provisional_v4/transition_pairs.csv",
    "transition_manifest": "data/reference/week4_modeling/transition_manifest.json",
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def result_verifier():
    path = ROOT / "scripts/verify_development_handoff.py"
    spec = importlib.util.spec_from_file_location("shared_artifact_verifier", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def destination(path, protected=()):
    output = Path(path).absolute()
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a fresh output directory; overwriting is forbidden")
    resolved = output.resolve()
    if {p.lower() for p in resolved.parts} & {"raw", "processed", "restricted", "model_package"}:
        raise ValueError("Do not write review outputs into a protected data location")
    for source in protected:
        source = Path(source).resolve()
        if source.is_relative_to(resolved) or resolved.is_relative_to(source):
            raise ValueError("Review output overlaps a protected input/result path")
    return output


def publish(output, build):
    """Publish a complete new directory; failed stages leave no partial release."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".capstone-integration-", dir=output.parent) as temp:
        stage = Path(temp) / "bundle"
        stage.mkdir()
        report = build(stage)
        report["output_sha256"] = {p.name: sha256(p) for p in stage.iterdir() if p.is_file()}
        (stage / "integration_manifest.json").write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise ValueError("Output appeared during verification; refusing overwrite")
        os.rename(stage, output)
    return report


def bind_result_rows(loaded, result_dir):
    """Bind saved observations to accepted exports by exact decimal equality."""
    reference = {(sample, row["transition_id"]): row
                 for sample, role in (("primary_AD", "primary_rows"), ("sensitivity_AE", "sensitivity_rows"))
                 for row in loaded[role]}
    counts = {}
    fields = ("sample", "transition_id", "geography_code", "industry_code",
              "prior_q2_adoption_percent", "observed_percent")
    for filename, predictions in (("linear_residuals.csv", False), ("oof_predictions.csv", True)):
        rows = modeling._checked_csv((Path(result_dir) / filename).read_bytes(),
                                     required=fields + (("model",) if predictions else ()))
        seen = set()
        for row in rows:
            key = row["sample"], row["transition_id"]
            source = reference.get(key)
            if source is None:
                raise ValueError("Saved result contains a pair outside the accepted exports")
            if any(row[field] != source[field] for field in ("geography_code", "industry_code")):
                raise ValueError("Saved result geography/industry differs from accepted export")
            if (modeling.percentage(row["observed_percent"]) != modeling.percentage(source["next_q2_adoption_percent"])
                    or modeling.percentage(row["prior_q2_adoption_percent"]) != modeling.percentage(source["prior_q2_adoption_percent"])):
                raise ValueError("Saved result endpoint differs from accepted export")
            full_key = (*key, row["model"]) if predictions else key
            if full_key in seen:
                raise ValueError("Duplicate saved result key")
            seen.add(full_key)
        expected = {(*key, model) for key in reference for model in modeling.MODELS} if predictions else set(reference)
        if seen != expected:
            raise ValueError("Saved result pair/model coverage differs from accepted exports")
        counts[filename] = len(rows)
    return {"rows_checked": counts, "endpoint_comparison": "Exact decimal equality; source formatting may differ"}


def verify_development(*, inputs, config_path, result_dir, output_dir, expected_acceptance_sha256):
    """Accepted inputs -> recorded-run binding -> arithmetic review; no refit."""
    if set(inputs) != set(INPUTS):
        raise ValueError("Supply exactly the seven explicit input roles")
    output = destination(output_dir, [*inputs.values(), config_path, result_dir])
    config_raw = Path(config_path).read_bytes()
    config = json.loads(config_raw)
    modeling.adopted_configuration(config)
    loaded = modeling.load_accepted_development_inputs(**inputs, expected_acceptance_sha256=expected_acceptance_sha256)
    result_dir = Path(result_dir)
    manifest_path = result_dir / "manifest.json"
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw)
    if manifest["input_sha256"] != loaded["evidence"]["input_sha256"]:
        raise ValueError("Recorded model run does not use the supplied seven inputs")
    if manifest["sample_counts"] != loaded["evidence"]["counts"]:
        raise ValueError("Recorded sample counts differ from accepted inputs")
    if manifest["years"] != [2024, 2025] or manifest["data_kind"] != modeling.DEVELOPMENT_KIND:
        raise ValueError("Only the 2024-to-2025 development result is supported")
    if json.loads((result_dir / "model_configuration.json").read_text()) != config:
        raise ValueError("Supplied configuration differs from the recorded model run")
    if manifest["module_sha256"] != sha256(modeling.__file__):
        raise ValueError("Model implementation differs from the recorded run")
    result_binding = bind_result_rows(loaded, result_dir)
    verifier = result_verifier()
    review = verifier.verify_recorded_artifacts(result_dir)
    if (not isinstance(review, dict) or review.get("status") != "PASSED"
            or review.get("mode") != "ARTIFACTS_ONLY_NO_REFIT"
            or review.get("new_model_fitting_performed") is not False):
        raise ValueError("Invalid or failed artifact review; refusing publication")
    recorded_manifest_sha256 = hashlib.sha256(manifest_raw).hexdigest()
    if review.get("model_result_manifest_sha256") != recorded_manifest_sha256:
        raise ValueError("Result manifest changed during the integrated review")
    validator_sha256 = sha256(verifier.__file__)
    if review.get("validator_sha256") != validator_sha256:
        raise ValueError("Artifact verifier fingerprint mismatch")
    def build(stage):
        for name, value in (("accepted_input_verification.json", loaded["evidence"]), ("artifact_validation.json", review)):
            (stage / name).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
        return {
            "schema": "shared-development-integration-v1",
            "mode": "VERIFY_RECORDED_DEVELOPMENT_NO_REFIT",
            "status": "COMPLETED_VERIFICATION_NOT_A_NEW_MODEL_RUN",
            "stages": ["accepted_input_validation", "recorded_run_binding", "artifact_validation"],
            "sample_counts": loaded["evidence"]["counts"],
            "accepted_export_to_result_binding": result_binding,
            "source_result_manifest_sha256": recorded_manifest_sha256,
            "source_config_sha256": hashlib.sha256(config_raw).hexdigest(),
            "shared_entrypoint_sha256": sha256(__file__),
            "model_module_sha256": sha256(modeling.__file__),
            "validator_sha256": validator_sha256,
            "new_project_data_model_fitting": False, "temporal_evaluation_performed": False,
            "operational_approval_generated": False, "OS_isolation_established": False,
            "scope_limit": "Existing accepted-input/result review only; not an all-project rebuild, new project-data model execution or temporal test. Original operational limitations remain documented.",
        }
    return publish(output, build)


def synthetic_demo(output_dir):
    """Run invented-data modeling and export checks through the shared entry."""
    output = destination(output_dir)
    def build(stage):
        models = stage / "model_results"
        result = modeling.write_synthetic_demo(models)
        if result["data_kind"] != "SYNTHETIC" or result["real_data_fitted"] is not False:
            raise ValueError("Synthetic execution mislabeled")
        for name, digest in result["output_sha256"].items():
            if Path(name).name != name or sha256(models / name) != digest:
                raise ValueError("Synthetic result integrity failure")
        return {
            "schema": "shared-development-integration-v1", "mode": "SYNTHETIC_END_TO_END",
            "status": "COMPLETED_SYNTHETIC_ONLY", "stages": ["synthetic_modeling", "export_hash_validation"],
            "model_result_manifest_sha256": sha256(models / "manifest.json"),
            "sample_counts": result["sample_counts"], "shared_entrypoint_sha256": sha256(__file__),
            "new_project_data_model_fitting": False, "synthetic_model_fitting": True,
            "temporal_evaluation_performed": False, "operational_approval_generated": False,
        }
    return publish(output, build)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("synthetic-demo", help="Invented-data execution only")
    demo.add_argument("--output-dir", type=Path, required=True)
    verify = commands.add_parser("verify-development", help="Validate accepted inputs and saved results without fitting")
    verify.add_argument("--output-dir", type=Path, required=True)
    verify.add_argument("--config", type=Path, default=ROOT / "config/week4_model_configuration.json")
    verify.add_argument("--result-dir", type=Path, default=ROOT / "outputs/model_results/development")
    verify.add_argument("--expected-acceptance-sha256", default=ACCEPTANCE_SHA256)
    for role, path in INPUTS.items():
        verify.add_argument("--" + role.replace("_", "-"), type=Path, default=ROOT / path)
    closure=commands.add_parser("verify-closure",help="Explicit saved-development or integrated verification; no refitting")
    closure.add_argument("--output-dir",type=Path,required=True)
    closure.add_argument("--profile",choices=("development","integrated"),default="development")
    pipeline = commands.add_parser("run", help="Run the complete offline analytical model in a fresh directory")
    pipeline.add_argument("--config", type=Path, default=ROOT / "config/offline_pipeline.json")
    pipeline.add_argument("--choose-labels", action="store_true", help="Choose private labels using a file dialog")
    pipeline.add_argument("--check", action="store_true", help="Check local inputs without fitting or opening outcomes")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            from . import pipeline as workflow
            cfg = workflow.configuration(args.config)
            if args.choose_labels and cfg["mode"] == "full":
                cfg["private_labels"] = workflow.choose_labels()
            report = workflow.run(cfg, root=ROOT, check_only=args.check)
        elif args.command == "synthetic-demo":
            report = synthetic_demo(args.output_dir)
        elif args.command == "verify-closure":
            from .closure_verification import verify_closure
            report=verify_closure(args.output_dir,args.profile)
        else:
            report = verify_development(inputs={role: getattr(args, role) for role in INPUTS},
                                        config_path=args.config, result_dir=args.result_dir, output_dir=args.output_dir,
                                        expected_acceptance_sha256=args.expected_acceptance_sha256)
    except (ValueError, AssertionError, OSError, KeyError, TypeError, RuntimeError, ImportError) as error:
        print(json.dumps({"status": "FAILED", "error": str(error)}))
        return 1
    print(json.dumps({"status": report["status"], "mode": report["mode"], "output_dir": report.get("output_dir", str(getattr(args, "output_dir", "")))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
