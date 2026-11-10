"""Shared entry-point regression tests; model-fitting fixtures are invented."""

import copy
import csv
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from src import main as shared
from src import predictive_modeling as modeling
from test_model_inputs import AcceptedFixture


class SharedDevelopmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.fixture = AcceptedFixture(cls.root)
        cls.config = json.loads((shared.ROOT / "config/week4_model_configuration.json").read_text())
        cls.config["settings"]["ridge_alphas"] = [1.0]
        cls.config_path = cls.root / "configuration.json"
        cls.config_path.write_text(json.dumps(cls.config))
        cls.results = cls.root / "recorded"
        modeling.run_predictive_modeling(**cls.fixture.paths, config=cls.config, output_dir=cls.results,
                                        expected_acceptance_sha256=cls.fixture.digest("acceptance_manifest"), render_figures=False)

    def setUp(self):
        self.target = self.root / self._testMethodName

    def run_review(self, **override):
        args = dict(inputs=self.fixture.paths, config_path=self.config_path, result_dir=self.results,
                    output_dir=self.target, expected_acceptance_sha256=self.fixture.digest("acceptance_manifest"))
        return shared.verify_development(**{**args, **override})

    def test_actual_chain_preserves_inputs_and_never_fits_models(self):
        before = {p: p.read_bytes() for p in [*self.fixture.paths.values(), self.results / "manifest.json"]}
        with mock.patch.object(modeling, "run_predictive_modeling", side_effect=AssertionError("Refit forbidden")), \
             mock.patch.object(modeling, "build_candidate_pipeline", side_effect=AssertionError("Refit forbidden")), \
             mock.patch.object(modeling, "fit_linear_handoff", side_effect=AssertionError("Refit forbidden")):
            report = self.run_review()
        self.assertEqual(report["status"], "COMPLETED_VERIFICATION_NOT_A_NEW_MODEL_RUN")
        self.assertEqual(report["sample_counts"], {"candidates": 208, "primary": 206, "sensitivity": 207})
        self.assertFalse(report["new_project_data_model_fitting"])
        self.assertFalse(report["operational_approval_generated"])
        for name, digest in report["output_sha256"].items():
            self.assertEqual(hashlib.sha256((self.target / name).read_bytes()).hexdigest(), digest)
        for path, raw in before.items(): self.assertEqual(path.read_bytes(), raw)

    def test_bad_acceptance_stops_before_result_verifier_and_output(self):
        with mock.patch.object(shared, "result_verifier", side_effect=AssertionError("Too late")):
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                self.run_review(expected_acceptance_sha256="0" * 64)
        self.assertFalse(self.target.exists())

    def test_recorded_configuration_mismatch_is_rejected(self):
        changed = copy.deepcopy(self.config)
        changed["settings"]["ridge_alphas"] = [10.0]
        path = self.root / "changed.json"; path.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "configuration differs"):
            self.run_review(config_path=path)
        self.assertFalse(self.target.exists())

    def test_valid_inputs_cannot_be_bound_to_a_different_recorded_run(self):
        directory = self.root / "different_recorded_run"
        directory.mkdir()
        manifest = json.loads((self.results / "manifest.json").read_text())
        manifest["input_sha256"]["primary"]["sha256"] = "0" * 64
        (directory / "manifest.json").write_text(json.dumps(manifest))
        with mock.patch.object(shared, "result_verifier", side_effect=AssertionError("Must not proceed")):
            with self.assertRaisesRegex(ValueError, "does not use the supplied"):
                self.run_review(result_dir=directory)
        self.assertFalse(self.target.exists())

    def test_existing_or_protected_output_is_rejected(self):
        self.target.mkdir()
        with self.assertRaisesRegex(ValueError, "fresh output"): self.run_review()
        with self.assertRaisesRegex(ValueError, "protected data"):
            self.run_review(output_dir=self.root / "processed/review")
        self.assertFalse((self.root / "processed").exists())

    def test_saved_endpoints_are_checked_before_the_artifact_verifier(self):
        for filename in ("linear_residuals.csv", "oof_predictions.csv"):
            directory = self.root / ("altered_" + filename.replace(".csv", ""))
            shutil.copytree(self.results, directory)
            with (directory / filename).open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            rows[0]["observed_percent"] = str(float(rows[0]["observed_percent"]) + .1)
            with (directory / filename).open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader(); writer.writerows(rows)
            manifest = json.loads((directory / "manifest.json").read_text())
            manifest["output_sha256"][filename] = hashlib.sha256((directory / filename).read_bytes()).hexdigest()
            (directory / "manifest.json").write_text(json.dumps(manifest))
            with self.subTest(filename=filename), \
                 mock.patch.object(shared, "result_verifier", side_effect=AssertionError("Must not proceed")):
                with self.assertRaisesRegex(ValueError, "endpoint differs"):
                    self.run_review(result_dir=directory)
            self.assertFalse(self.target.exists())

    def test_missing_saved_pair_cannot_pass_binding(self):
        directory = self.root / "incomplete_saved_results"
        shutil.copytree(self.results, directory)
        path = directory / "oof_predictions.csv"
        with path.open(newline="") as stream: rows = list(csv.DictReader(stream))
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(rows[1:])
        with mock.patch.object(shared, "result_verifier", side_effect=AssertionError("Must not proceed")):
            with self.assertRaisesRegex(ValueError, "coverage differs"):
                self.run_review(result_dir=directory)
        self.assertFalse(self.target.exists())

    def test_failed_artifact_validation_never_publishes_a_report(self):
        verifier = mock.Mock()
        verifier.verify_recorded_artifacts.side_effect = ValueError("Artifact failed")
        with mock.patch.object(shared, "result_verifier", return_value=verifier):
            with self.assertRaisesRegex(ValueError, "Artifact failed"): self.run_review()
        self.assertFalse(self.target.exists())

    def test_failed_or_wrong_mode_review_cannot_be_marked_complete(self):
        verifier = shared.result_verifier()
        original = verifier.verify_recorded_artifacts(self.results)
        for field, value, message in (("status", "FAILED", "Invalid or failed"),
                                      ("mode", "HISTORICAL_REFIT", "Invalid or failed"),
                                      ("new_model_fitting_performed", True, "Invalid or failed"),
                                      ("validator_sha256", "0" * 64, "fingerprint mismatch")):
            altered = dict(original, **{field: value})
            with self.subTest(field=field), \
                 mock.patch.object(verifier, "verify_recorded_artifacts", return_value=altered), \
                 mock.patch.object(shared, "result_verifier", return_value=verifier):
                with self.assertRaisesRegex(ValueError, message): self.run_review()
            self.assertFalse(self.target.exists())


class SharedSyntheticTests(unittest.TestCase):
    def test_synthetic_shared_run_is_repeatable_and_never_opens_real_inputs(self):
        with tempfile.TemporaryDirectory() as temporary, \
             mock.patch.object(modeling, "load_accepted_development_inputs", side_effect=AssertionError("Real input forbidden")):
            root = Path(temporary)
            shared.synthetic_demo(root / "first")
            shared.synthetic_demo(root / "second")
            for name in ("model_comparison.csv", "oof_predictions.csv", "group_metrics.csv", "fold_metrics.csv", "sample_sensitivity.csv"):
                self.assertEqual((root / "first/model_results" / name).read_bytes(), (root / "second/model_results" / name).read_bytes())
            with self.assertRaises(ValueError): shared.synthetic_demo(root / "first")

    def test_failed_generation_leaves_no_partial_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "result"
            with mock.patch.object(modeling, "write_synthetic_demo", side_effect=RuntimeError("Invented failure")):
                with self.assertRaisesRegex(RuntimeError, "Invented failure"): shared.synthetic_demo(target)
            self.assertFalse(target.exists())
            self.assertFalse(list(Path(temporary).glob(".capstone-integration-*")))

    def test_cli_requires_a_mode_and_does_not_accept_training_switch(self):
        with mock.patch("sys.stderr"):
            for args in ([], ["verify-development", "--output-dir", "unused", "--allow-real-training"]):
                with self.assertRaises(SystemExit): shared.main(args)

    def test_module_help_has_no_generation_side_effect(self):
        with tempfile.TemporaryDirectory() as temporary:
            environment = dict(os.environ, PYTHONPATH=str(shared.ROOT))
            result = subprocess.run([sys.executable, "-B", "-m", "src.main", "--help"], cwd=temporary, env=environment,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("verify-development", result.stdout)
            self.assertFalse(list(Path(temporary).iterdir()))


if __name__ == "__main__":
    unittest.main()
