"""Synthetic-only regression and leakage tests. No real-source integration."""

import copy
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
from unittest import mock

MODULE = Path(__file__).resolve().parents[1] / "src" / "predictive_modeling.py"
spec = importlib.util.spec_from_file_location("week4_candidate", MODULE)
modeling = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = modeling
spec.loader.exec_module(modeling)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.primary, self.sensitivity = modeling.synthetic_samples()

    def test_exact_schema_and_no_target_derived_features(self):
        row = dict(self.primary[0], adoption_change="2")
        with self.assertRaisesRegex(ValueError, "columns"):
            modeling.validate_development_rows([row])
        self.assertEqual(modeling.FEATURES, ("geography_code", "industry_code", "prior_q2_adoption_percent"))
        changed = copy.deepcopy(self.primary)
        changed[0]["next_q2_adoption_percent"] = "99"
        self.assertEqual(modeling.feature_array(changed).tolist(), modeling.feature_array(self.primary).tolist())

    def test_duplicate_wrong_id_and_future_year_rejected(self):
        cases = [self.primary + self.primary[:1]]
        for field, value in [("transition_id", "10:11:2024:2025"), ("target_year", "2026"),
                             ("geography_code", 10), ("industry_code", "unknown")]:
            rows = copy.deepcopy(self.primary)
            rows[0][field] = value
            cases.append(rows)
        for rows in cases:
            with self.subTest(rows=rows[0]):
                with self.assertRaises(ValueError): modeling.validate_development_rows(rows)

    def test_invalid_numeric_and_missing_never_become_zero(self):
        for invalid in ("", "..", "F", "NaN", "Infinity", "-1", "101", None, 0):
            with self.subTest(invalid=invalid):
                rows = copy.deepcopy(self.primary)
                rows[0]["next_q2_adoption_percent"] = invalid
                with self.assertRaises(ValueError): modeling.validate_development_rows(rows)
        validated = modeling.validate_development_rows(self.primary)
        self.assertTrue(any(row["next_q2_adoption_percent"] == "0" for row in validated))
        self.assertIn("31-33", {row["industry_code"] for row in validated})

    def test_subset_and_numeric_equivalence(self):
        primary = copy.deepcopy(self.primary)
        primary[0]["prior_q2_adoption_percent"] += ".0"
        modeling.validate_samples(primary, self.sensitivity)
        sensitivity = copy.deepcopy(self.sensitivity)
        sensitivity[0]["next_q2_adoption_percent"] = "99"
        with self.assertRaisesRegex(ValueError, "values disagree"):
            modeling.validate_samples(self.primary, sensitivity)
        with self.assertRaisesRegex(ValueError, "subset"):
            modeling.validate_samples(self.sensitivity, self.primary)

    def test_empty_and_insufficient_regions(self):
        with self.assertRaises(ValueError): modeling.validate_development_rows([])
        for n in (1, 2):
            allowed = {r["geography_code"] for r in self.primary[:3 * n]}
            rows = [r for r in self.primary if r["geography_code"] in allowed]
            with self.assertRaises(ValueError):
                modeling.evaluate_candidate(rows, sample="synthetic_test", config=modeling.CandidateConfig())

    def test_config_rejects_bad_parameters(self):
        for alphas in ((), (0,), (-1,), (float("nan"),), (True,), (1, 1), [1]):
            with self.subTest(alphas=alphas):
                with self.assertRaises(ValueError): modeling.CandidateConfig(ridge_alphas=alphas)
        for kwargs in ({"tie_tolerance": float("inf")}, {"tie_tolerance": -1},
                       {"small_group_n": True}, {"small_group_n": 1},
                       {"range_tolerance_pp": float("nan")}, {"range_tolerance_pp": -1},
                       {"range_tolerance_pp": True}, {"range_tolerance_pp": 1}):
            with self.assertRaises(ValueError): modeling.CandidateConfig(**kwargs)

    def test_real_runner_rejects_incomplete_specification_before_file_access(self):
        with mock.patch.object(Path, "open", side_effect=AssertionError("Unexpected file access")), \
             mock.patch.object(Path, "read_bytes", side_effect=AssertionError("Unexpected file access")):
            with self.assertRaises(ValueError):
                modeling.run_predictive_modeling(development_csv="do_not_read", sensitivity_csv="do_not_read",
                    transition_manifest="do_not_read", acceptance_manifest="do_not_read", config={}, output_dir="unused")

    def test_cli_does_not_accept_external_input_or_approval_switch(self):
        for flag in ("--development-csv", "--approved", "--allow-real-data"):
            with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
                modeling.main(["--output-dir", "unused", flag, "anything"])


class ArithmeticTests(unittest.TestCase):
    def test_numerical_boundary_diagnostics_do_not_clip_predictions(self):
        tolerance = 1e-10
        for prediction in (-1e-12, 0., 1e-12):
            flags = modeling.range_diagnostics(prediction, tolerance)
            self.assertFalse(flags["prediction_below_zero"])
            self.assertTrue(flags["prediction_near_zero"])
        for prediction in (100 - 1e-12, 100., 100 + 1e-12):
            flags = modeling.range_diagnostics(prediction, tolerance)
            self.assertFalse(flags["prediction_above_100"])
            self.assertTrue(flags["prediction_near_100"])
        self.assertTrue(modeling.range_diagnostics(-1e-4, tolerance)["prediction_below_zero"])
        self.assertTrue(modeling.range_diagnostics(100 + 1e-4, tolerance)["prediction_above_100"])
        self.assertTrue(modeling.range_diagnostics(-1e-12, 0.)["prediction_below_zero"])

    def test_known_errors_and_negative_r2(self):
        result = modeling.metrics([0., 2.], [1., 4.])
        self.assertEqual(result["n"], 2)
        self.assertEqual(result["mae_pp"], 1.5)
        self.assertAlmostEqual(result["rmse_pp"], math.sqrt(2.5))
        self.assertEqual(result["r2"], -1.5)

    def test_undefined_r2_is_not_replaced_by_zero_or_one(self):
        for actual, predicted, reason in [([0.], [0.], "fewer_than_two_observations"),
                                         ([0., 0.], [0., 1.], "constant_target")]:
            result = modeling.metrics(actual, predicted)
            self.assertIsNone(result["r2"])
            self.assertEqual(result["r2_status"], reason)
        for actual, predicted in [([], []), ([1], []), ([float("nan")], [1])]:
            with self.assertRaises(ValueError): modeling.metrics(actual, predicted)

    def test_ridge_tie_chooses_smallest_alpha(self):
        primary, _ = modeling.synthetic_samples()
        for row in primary: row["next_q2_adoption_percent"] = "5"
        chosen, scores = modeling.select_ridge_alpha(primary, modeling.CandidateConfig(ridge_alphas=(10., 1., .1)))
        self.assertEqual(chosen, .1)
        self.assertEqual(len(scores), 3)

    def test_decimal_constant_target_does_not_acquire_fake_variance(self):
        for observed in ([.1, .1, .1], [.2] * 7, [99.9] * 11):
            for predicted in (observed, [0.] * len(observed)):
                result = modeling.metrics(observed, predicted)
                self.assertIsNone(result["r2"])
                self.assertEqual(result["r2_status"], "constant_target")
        nonconstant = modeling.metrics([.1, .10000000000000002], [.1, .10000000000000002])
        self.assertEqual(nonconstant["r2_status"], "defined")

    def test_metrics_accept_numeric_arrays_and_reject_overflow(self):
        import numpy as np
        result = modeling.metrics(np.asarray([0., 2.]), np.asarray([1., 4.]))
        self.assertEqual(result["mae_pp"], 1.5)
        with self.assertRaisesRegex(ValueError, "Nonfinite derived metric"):
            modeling.metrics([0., 2.], [1e200, 1e200])
        with self.assertRaisesRegex(ValueError, "Nonfinite derived metric"):
            modeling.metrics([0., 2.], [1e154, 1e154])
        with self.assertRaisesRegex(ValueError, "Nonfinite derived R²"):
            modeling.metrics([.1, .10000000000000002], [1e150, 1e150])


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.primary, cls.sensitivity = modeling.synthetic_samples()
        cls.config = modeling.CandidateConfig(ridge_alphas=(.1, 1.))
        cls.result = modeling.evaluate_candidate(cls.primary, sample="synthetic_primary", config=cls.config)
        cls.secondary = modeling.evaluate_candidate(cls.sensitivity, sample="synthetic_sensitivity", config=cls.config)

    def test_all_models_have_exactly_one_held_out_prediction_per_pair(self):
        predictions = self.result["predictions"]
        self.assertEqual(len(predictions), len(self.primary) * 4)
        for model in modeling.MODELS:
            ids = [r["transition_id"] for r in predictions if r["model"] == model]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual(set(ids), {r["transition_id"] for r in self.primary})
        self.assertIn("62", self.result["absent_geographies"])

    def test_fold_membership_mean_and_persistence(self):
        for record in self.result["fit_evidence"]:
            self.assertFalse(set(record["training_transition_ids"]) & set(record["held_out_transition_ids"]))
            geo = record["held_out_geography"]
            self.assertTrue(all(i.split(":")[1] != geo for i in record["training_transition_ids"]))
        for row in self.result["predictions"]:
            if row["model"] == "persistence":
                self.assertEqual(row["predicted_percent"], row["prior_q2_adoption_percent"])
            if row["model"] == "training_mean":
                train = [r for r in self.primary if r["geography_code"] != row["geography_code"]]
                expected = sum(float(r["next_q2_adoption_percent"]) for r in train) / len(train)
                self.assertAlmostEqual(row["predicted_percent"], expected)

    def test_scaler_and_encoder_fit_training_only(self):
        for evidence in self.result["fit_evidence"]:
            if evidence["model"] not in ("linear", "ridge"): continue
            geo = evidence["held_out_geography"]
            train = [r for r in self.primary if r["geography_code"] != geo]
            expected = sum(float(r["prior_q2_adoption_percent"]) for r in train) / len(train)
            self.assertAlmostEqual(evidence["prior_training_mean"], expected)
            self.assertNotIn(geo, evidence["training_geographies"])
            self.assertEqual(evidence["unknown_geography_rows"], 3)

    def test_held_out_targets_do_not_change_own_predictions_or_tuning(self):
        changed = copy.deepcopy(self.primary)
        for row in changed:
            if row["geography_code"] == "60": row["next_q2_adoption_percent"] = "99"
        result = modeling.evaluate_candidate(changed, sample="synthetic_primary", config=self.config)
        for field in ("fit_evidence", "tuning"):
            before = [r for r in self.result[field] if r["held_out_geography"] == "60"]
            after = [r for r in result[field] if r["held_out_geography"] == "60"]
            self.assertEqual(before, after)
        before = [r["predicted_percent"] for r in self.result["predictions"] if r["geography_code"] == "60"]
        after = [r["predicted_percent"] for r in result["predictions"] if r["geography_code"] == "60"]
        self.assertEqual(before, after)

    def test_inner_preprocessing_is_fitted_inside_each_inner_split(self):
        recorded = []
        original = modeling.build_candidate_pipeline
        def factory(*args, **kwargs):
            pipeline = original(*args, **kwargs)
            fit = pipeline.fit
            def tracked(x, y):
                result = fit(x, y)
                recorded.append((set(x[:, 1]), pipeline.named_steps["transform"].named_transformers_["prior"].mean_[0],
                                 sum(float(v) for v in x[:, 0]) / len(x)))
                return result
            pipeline.fit = tracked
            return pipeline
        outer_train = [r for r in self.primary if r["geography_code"] != "60"]
        with mock.patch.object(modeling, "build_candidate_pipeline", side_effect=factory):
            modeling.select_ridge_alpha(outer_train, self.config)
        self.assertEqual(len(recorded), 6)
        for geographies, fitted_mean, expected_mean in recorded:
            self.assertEqual(len(geographies), 2)
            self.assertNotIn("60", geographies)
            self.assertAlmostEqual(fitted_mean, expected_mean)

    def test_input_row_order_does_not_change_keyed_results(self):
        reverse = modeling.evaluate_candidate(list(reversed(self.primary)), sample="synthetic_primary", config=self.config)
        self.assertEqual(reverse, self.result)

    def test_unseen_industry_has_explicit_evidence(self):
        rows = copy.deepcopy(self.primary)
        for row in rows:
            if row["geography_code"] == "60" and row["industry_code"] == "54":
                row["industry_code"] = "52"
                row["transition_id"] = "core:60:52:2024:2025"
        result = modeling.evaluate_candidate(rows, sample="synthetic_test", config=self.config)
        fits = [r for r in result["fit_evidence"] if r["held_out_geography"] == "60" and r["model"] == "linear"]
        self.assertEqual(fits[0]["unknown_industry_rows"], 1)

    def test_prediction_range_and_residual_sign_are_preserved(self):
        for row in self.result["predictions"]:
            self.assertAlmostEqual(row["residual_pp"], row["observed_percent"] - row["predicted_percent"])
        rows = copy.deepcopy(self.primary)
        for row in rows:
            x = float(row["prior_q2_adoption_percent"])
            row["next_q2_adoption_percent"] = str(2 * x)
            if row["geography_code"] == "60":
                row["prior_q2_adoption_percent"] = "100"
                row["next_q2_adoption_percent"] = "90"
        result = modeling.evaluate_candidate(rows, sample="synthetic_test", config=self.config)
        high = [r for r in result["predictions"] if r["model"] == "linear" and r["geography_code"] == "60"]
        self.assertTrue(any(r["predicted_percent"] > 100 and r["prediction_above_100"] for r in high))

    def test_comparison_denominators_pooled_metrics_and_persistence_gains(self):
        summary = modeling.summarize_predictions(self.result["predictions"], self.config)
        for row in summary:
            if row["model"] == "persistence" and row["n"]:
                self.assertEqual(row["mae_reduction_vs_persistence_pp"], 0)
                self.assertEqual(row["regions_tied"], row["region_denominator"])
            if row["group_type"] == "geography": self.assertTrue(row["small_group"])
        overall = [r for r in summary if r["group_type"] == "overall"]
        self.assertEqual(len(overall), 4)
        self.assertTrue(all(r["n"] == 12 and r["region_denominator"] == 4 for r in overall))
        territory = [r for r in summary if r["group_type"] == "domain" and r["group_code"] == "territories"]
        self.assertTrue(all(r["n"] == 3 for r in territory))
        predictions = [r for r in self.result["predictions"] if r["model"] == "linear"]
        independently = math.sqrt(sum(r["residual_pp"] ** 2 for r in predictions) / 12)
        self.assertAlmostEqual(next(r["rmse_pp"] for r in overall if r["model"] == "linear"), independently)

    def test_empty_reporting_groups_are_not_silently_dropped(self):
        predictions = [r for r in self.result["predictions"] if r["geography_code"] != "60"]
        summary = modeling.summarize_predictions(predictions, self.config)
        territories = [r for r in summary if r["group_type"] == "domain" and r["group_code"] == "territories"]
        self.assertEqual(len(territories), 4)
        self.assertTrue(all(r["n"] == 0 and r["r2_status"] == "empty_group" for r in territories))

    def test_unequal_region_sizes_use_pooled_observation_weighting(self):
        omitted = {("10", "54"), ("24", "31-33"), ("24", "54")}
        rows = [r for r in self.primary if (r["geography_code"], r["industry_code"]) not in omitted]
        result = modeling.evaluate_candidate(rows, sample="synthetic_ragged", config=self.config)
        table = modeling.summarize_predictions(result["predictions"], self.config)
        summary = next(r for r in table if r["model"] == "training_mean" and r["group_type"] == "overall")
        errors = []
        for row in rows:
            training_targets = [float(r["next_q2_adoption_percent"]) for r in rows if r["geography_code"] != row["geography_code"]]
            prediction = sum(training_targets) / len(training_targets)
            errors.append(abs(float(row["next_q2_adoption_percent"]) - prediction))
        self.assertEqual(summary["n"], 9)
        self.assertAlmostEqual(summary["mae_pp"], sum(errors) / 9)
        region_errors = [r["mae_pp"] for r in table if r["model"] == "training_mean" and r["group_type"] == "geography"]
        self.assertNotAlmostEqual(summary["mae_pp"], sum(region_errors) / len(region_errors))

    def test_sample_comparison_separates_common_and_additional_pairs(self):
        rows = modeling.sensitivity_comparison(self.result["predictions"], self.secondary["predictions"])
        self.assertEqual(len(rows), 16)
        for row in rows:
            expected = 4 if row["comparison"] == "sensitivity_fit_additional_pairs" else 16 if row["comparison"] == "sensitivity_fit_all_pairs" else 12
            self.assertEqual(row["n"], expected)
        self.assertTrue(all(r["data_kind"] == "SYNTHETIC" for r in rows))

    def test_comparisons_reject_duplicate_or_disagreeing_targets(self):
        predictions = copy.deepcopy(self.result["predictions"])
        predictions[0]["observed_percent"] += 1
        residual = predictions[0]["observed_percent"] - predictions[0]["predicted_percent"]
        predictions[0].update(residual_pp=residual, absolute_error_pp=abs(residual), squared_error_pp2=residual * residual)
        with self.assertRaisesRegex(ValueError, "targets disagree"):
            modeling.summarize_predictions(predictions, self.config)
        with self.assertRaisesRegex(ValueError, "(?i)duplicate"):
            modeling.sensitivity_comparison(self.result["predictions"] + self.result["predictions"][:1],
                                           self.secondary["predictions"])

    def test_summary_rejects_stale_cached_errors(self):
        for field in ("residual_pp", "absolute_error_pp", "squared_error_pp2"):
            predictions = copy.deepcopy(self.result["predictions"])
            predictions[0][field] += 1000
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, "cached prediction errors"):
                    modeling.summarize_predictions(predictions, self.config)

    def test_prediction_schema_and_unknown_model_cannot_be_silently_ignored(self):
        for field, value in (("model", "unexpected_model"), ("data_kind", "REAL"),
                             ("fold_id", "leave_out:62"), ("prediction_below_zero", "False"),
                             ("predicted_percent", float("inf"))):
            predictions = copy.deepcopy(self.result["predictions"])
            predictions[0][field] = value
            with self.subTest(field=field):
                with self.assertRaises(ValueError): modeling.summarize_predictions(predictions, self.config)
        predictions = copy.deepcopy(self.result["predictions"])
        predictions[0]["unexpected_field"] = "extra"
        with self.assertRaises(ValueError): modeling.summarize_predictions(predictions, self.config)
        with self.assertRaises(ValueError): modeling.summarize_predictions([], self.config)

    def test_near_boundary_sign_variation_keeps_diagnostic_counts_stable(self):
        versions = []
        for prediction in (-1e-12, 1e-12):
            rows = copy.deepcopy(self.result["predictions"])
            row = next(r for r in rows if r["model"] == "linear")
            row["predicted_percent"] = prediction
            residual = row["observed_percent"] - prediction
            row.update(residual_pp=residual, absolute_error_pp=abs(residual), squared_error_pp2=residual * residual,
                       **modeling.range_diagnostics(prediction, self.config.range_tolerance_pp))
            table = modeling.summarize_predictions(rows, self.config)
            versions.append(next(r for r in table if r["model"] == "linear" and r["group_type"] == "overall"))
            self.assertEqual(row["predicted_percent"], prediction)
        for field in ("predictions_below_zero", "predictions_above_100", "predictions_near_zero", "predictions_near_100"):
            self.assertEqual(versions[0][field], versions[1][field])
        self.assertNotEqual(-1e-12, 1e-12)

    def test_range_convention_must_match_predictions_and_config(self):
        changed_config = modeling.CandidateConfig(range_tolerance_pp=0.)
        with self.assertRaisesRegex(ValueError, "configuration range tolerance"):
            modeling.summarize_predictions(self.result["predictions"], changed_config)
        rows = copy.deepcopy(self.result["predictions"])
        rows[0]["range_tolerance_pp"] = 1e-9
        with self.assertRaisesRegex(ValueError, "Inconsistent range tolerances"):
            modeling.summarize_predictions(rows, self.config)

    def test_missing_model_and_mismatched_predictor_are_rejected(self):
        predictions = [r for r in self.result["predictions"] if r["model"] != "linear"]
        with self.assertRaisesRegex(ValueError, "model is missing"):
            modeling.summarize_predictions(predictions, self.config)
        predictions = copy.deepcopy(self.result["predictions"])
        predictions[0]["prior_q2_adoption_percent"] += 1
        with self.assertRaisesRegex(ValueError, "endpoint metadata"):
            modeling.summarize_predictions(predictions, self.config)

    def test_wrong_persistence_formula_rejected_even_with_consistent_cached_errors(self):
        predictions = copy.deepcopy(self.result["predictions"])
        for row in predictions:
            if row["model"] == "persistence":
                row["predicted_percent"] += 1
                residual = row["observed_percent"] - row["predicted_percent"]
                row.update(residual_pp=residual, absolute_error_pp=abs(residual), squared_error_pp2=residual * residual,
                           prediction_below_zero=row["predicted_percent"] < 0,
                           prediction_above_100=row["predicted_percent"] > 100)
        with self.assertRaisesRegex(ValueError, "Persistence prediction"):
            modeling.summarize_predictions(predictions, self.config)

    def test_inner_tuning_evidence_excludes_outer_and_inner_held_out_ids(self):
        for outer in self.result["tuning"]:
            self.assertEqual(len(outer["inner_fits"]), 6)
            for fit in outer["inner_fits"]:
                train, held = set(fit["training_transition_ids"]), set(fit["held_out_transition_ids"])
                self.assertFalse(train & held)
                self.assertEqual(train | held, set(outer["training_transition_ids"]))
                self.assertTrue(all(i.split(":")[1] != outer["held_out_geography"] for i in train | held))
                self.assertTrue(all(i.split(":")[1] != fit["inner_held_out_geography"] for i in train))

    def test_named_coefficients_reproduce_stored_held_out_predictions(self):
        import numpy as np
        for evidence in self.result["fit_evidence"]:
            if evidence["model"] not in ("linear", "ridge"): continue
            geo = evidence["held_out_geography"]
            train = [r for r in self.primary if r["geography_code"] != geo]
            held = [r for r in self.primary if r["geography_code"] == geo]
            pipeline = modeling.build_candidate_pipeline(evidence["model"], evidence["selected_alpha"])
            pipeline.fit(modeling.feature_array(train), modeling.numeric_targets(train))
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                design = pipeline.named_steps["transform"].transform(modeling.feature_array(held))
            names = pipeline.named_steps["transform"].get_feature_names_out(
                ["prior_q2_adoption_percent", "geography_code", "industry_code"])
            self.assertIn("per training-standard-deviation", evidence["coefficient_scale"])
            self.assertEqual(evidence["reference_categories"]["geography_code"], evidence["training_geographies"][0])
            reconstructed = design @ np.asarray([evidence["coefficients"][name] for name in names]) + evidence["intercept"]
            known = {r["transition_id"]: r for r in self.result["predictions"] if r["model"] == evidence["model"]}
            for row, predicted in zip(held, reconstructed):
                self.assertAlmostEqual(float(predicted), known[row["transition_id"]]["predicted_percent"])


class PublicationTests(unittest.TestCase):
    def test_invalid_demo_config_is_not_silently_replaced_by_defaults(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "invalid"
            with self.assertRaises(ValueError): modeling.write_synthetic_demo(output, {})
            self.assertFalse(output.exists())

    def test_complete_bundle_hashes_repeatability_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            first, second = Path(temp) / "first", Path(temp) / "second"
            config = modeling.CandidateConfig(ridge_alphas=(1.,))
            a = modeling.write_synthetic_demo(first, config)
            b = modeling.write_synthetic_demo(second, config)
            self.assertEqual(a, b)
            self.assertEqual(len(a["output_sha256"]), 8)
            for filename, digest in a["output_sha256"].items():
                self.assertEqual(modeling.sha256(first / filename), digest)
                self.assertEqual((first / filename).read_bytes(), (second / filename).read_bytes())
            self.assertFalse(a["real_data_fitted"])
            self.assertFalse(a["frozen_linear_reproduced"])
            with self.assertRaisesRegex(ValueError, "already exists"):
                modeling.write_synthetic_demo(first, config)
            self.assertEqual(json.loads((first / "manifest.json").read_text()), a)

    def test_write_failure_never_publishes_partial_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "failed"
            with mock.patch.object(modeling, "write_json", side_effect=OSError("Simulated publication error")):
                with self.assertRaises(OSError):
                    modeling.write_synthetic_demo(output, modeling.CandidateConfig(ridge_alphas=(1.,)))
            self.assertFalse(output.exists())
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_import_has_no_file_or_training_side_effects(self):
        code = '''import builtins, importlib.util, sys
path = sys.argv[1]
spec = importlib.util.spec_from_file_location("candidate_import", path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
def forbidden(*args, **kwargs): raise AssertionError("Unexpected data-file access")
builtins.open = forbidden
spec.loader.exec_module(module)
assert "sklearn" not in sys.modules
'''
        result = subprocess.run([sys.executable, "-B", "-c", code, str(MODULE)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
