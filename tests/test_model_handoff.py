"""Mathematical and boundary tests for the full-development Linear handoff."""

import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("week4_handoff", ROOT / "src/predictive_modeling.py")
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)

review_spec = importlib.util.spec_from_file_location("week4_artifact_review", ROOT / "scripts/verify_development_handoff.py")
review = importlib.util.module_from_spec(review_spec)
review_spec.loader.exec_module(review)


class ArtifactArithmeticTests(unittest.TestCase):
    def test_metric_direction_and_negative_r_squared(self):
        result = review.artifact_metrics([0., 2.], [1., 4.])
        self.assertEqual(result["mae_pp"], 1.5)
        self.assertAlmostEqual(result["rmse_pp"], (2.5) ** .5)
        self.assertEqual(result["r2"], -1.5)

    def test_undefined_metrics_remain_distinct_from_zero(self):
        for observed, predicted, expected in (([], [], "empty_group"), ([1.], [1.], "fewer_than_two_observations"),
                                              ([.1] * 3, [0.] * 3, "constant_target")):
            result = review.artifact_metrics(observed, predicted)
            self.assertIsNone(result["r2"])
            self.assertEqual(result["r2_status"], expected)

    def test_invalid_metric_inputs_cannot_pass_validation(self):
        for observed, predicted in (([1.], []), ([float("nan")], [0.]), ([0.], [float("inf")])):
            with self.assertRaises(ValueError): review.artifact_metrics(observed, predicted)

    def test_cached_residual_and_range_flags_are_independently_checked(self):
        row = dict(observed_percent="0", predicted_percent="-1e-12", residual_pp="1e-12",
                   absolute_error_pp="1e-12", squared_error_pp2="1e-24", range_tolerance_pp="1e-10",
                   prediction_below_zero="False", prediction_above_100="False",
                   prediction_near_zero="True", prediction_near_100="False")
        review.check_artifact_errors(row, "predicted_percent")
        with self.assertRaisesRegex(ValueError, "Residual"):
            review.check_artifact_errors(dict(row, residual_pp="1"), "predicted_percent")
        with self.assertRaisesRegex(ValueError, "prediction_below_zero"):
            review.check_artifact_errors(dict(row, prediction_below_zero="True"), "predicted_percent")
        self.assertEqual(row["predicted_percent"], "-1e-12")

    def test_range_convention_requires_exact_configuration_match(self):
        row = dict(observed_percent="1", predicted_percent="1", residual_pp="0",
                   absolute_error_pp="0", squared_error_pp2="0", range_tolerance_pp="0",
                   prediction_below_zero="False", prediction_above_100="False",
                   prediction_near_zero="False", prediction_near_100="False")
        with self.assertRaisesRegex(ValueError, "Range convention"):
            review.check_artifact_errors(row, "predicted_percent", expected_tolerance=1e-10)
        with self.assertRaisesRegex(ValueError, "Missing cached"):
            review.check_artifact_errors({k: v for k, v in row.items() if k != "absolute_error_pp"}, "predicted_percent")


def known_rows():
    rows = []
    for g, geo in enumerate(("10", "24", "35", "60")):
        for i, industry in enumerate(("11", "31-33", "52", "54")):
            prior = 2 + g * i + i * i + g * g
            target = 3 + .5 * prior + 2 * g + 3 * i
            rows.append(dict(zip(m.FIELDS, (f"core:{geo}:{industry}:2024:2025",
                geo, industry, "2024", "2025", str(prior), str(target)))))
    return rows


class LinearHandoffTests(unittest.TestCase):
    def setUp(self):
        self.rows = known_rows()
        self.config = m.CandidateConfig()

    def fit(self, rows=None):
        return m.fit_linear_handoff(self.rows if rows is None else rows,
                    sample="primary_AD", labels={}, config=self.config)

    def test_svg_normalization_preserves_path_tokens_and_never_touches_pdf(self):
        import xml.etree.ElementTree as ET
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "figure.svg"
            original = b'<svg xmlns="http://www.w3.org/2000/svg"> \n<path d="M 0 1 \nL 2 3 " /> \n</svg>\n'
            path.write_bytes(original)
            m.normalize_svg_whitespace(path)
            cleaned = path.read_bytes()
            self.assertFalse(any(line.endswith((b" ", b"\t")) for line in cleaned.splitlines()))
            self.assertEqual(next(iter(ET.fromstring(original))).attrib["d"].split(),
                             next(iter(ET.fromstring(cleaned))).attrib["d"].split())
            pdf = Path(tmp) / "figure.pdf"
            pdf.write_bytes(b"%PDF-1.3\\nunchanged binary payload ")
            with self.assertRaises(ValueError):
                m.normalize_svg_whitespace(pdf)
            self.assertEqual(pdf.read_bytes(), b"%PDF-1.3\\nunchanged binary payload ")

    def test_original_unit_coefficients_recover_known_additive_model(self):
        result = self.fit()
        coef = {(r["term"], r["code"]): r for r in result["coefficients"]}
        self.assertAlmostEqual(coef[("intercept", "")]["estimate"], 3.)
        self.assertAlmostEqual(coef[("prior_q2_adoption_percent", "")]["estimate"], .5)
        self.assertAlmostEqual(coef[("geography_code", "35")]["estimate"], 4.)
        self.assertAlmostEqual(coef[("industry_code", "54")]["estimate"], 9.)
        self.assertEqual(coef[("geography_code", "10")]["status"], "reference_coding")
        self.assertEqual(coef[("geography_code", "62")]["status"], "not_in_sample")
        self.assertIsNone(coef[("geography_code", "62")]["estimate"])
        self.assertFalse(result["diagnostics"]["rank_deficient"])

    def test_contrasts_are_first_minus_second_and_absent_groups_are_not_zero(self):
        rows = self.fit()["contrasts"]
        expected = next(r for r in rows if r["dimension"] == "geography_code"
                        and r["first_code"] == "24" and r["second_code"] == "35")
        self.assertTrue(expected["estimable"])
        self.assertAlmostEqual(expected["difference_pp"], -2.)
        self.assertEqual(expected["shared_other_dimension_categories"], 4)
        absent = next(r for r in rows if r["second_code"] == "62")
        self.assertFalse(absent["estimable"])
        self.assertIsNone(absent["difference_pp"])
        self.assertEqual(len(rows), 13 * 12 // 2 + 16 * 15 // 2)

    def test_leverage_trace_and_normal_equations(self):
        result = self.fit()
        d = result["diagnostics"]
        self.assertAlmostEqual(d["sum_leverage"], d["rank"])
        self.assertAlmostEqual(sum(r["residual_pp"] for r in result["residuals"]), 0., places=10)
        self.assertEqual(d["residual_degrees_of_freedom"], len(self.rows) - d["rank"])
        self.assertEqual(len(d["vif"]), d["design_columns_with_intercept"] - 1)

    def test_influence_matches_independent_hat_matrix_formula(self):
        rows = copy.deepcopy(self.rows)
        rows[0]["next_q2_adoption_percent"] = "20"
        result = self.fit(rows)
        x = np.array([[1., float(r["prior_q2_adoption_percent"]),
                       *[float(r["geography_code"] == c) for c in ("24", "35", "60")],
                       *[float(r["industry_code"] == c) for c in ("31-33", "52", "54")]]
                      for r in sorted(rows, key=lambda r: r["transition_id"])])
        y = np.array([float(r["next_q2_adoption_percent"]) for r in sorted(rows, key=lambda r: r["transition_id"])])
        b = np.linalg.lstsq(x, y, rcond=None)[0]
        residual = y - x @ b
        hat = np.diag(x @ np.linalg.pinv(x))
        rank = np.linalg.matrix_rank(x)
        mse = sum(residual ** 2) / (len(rows) - rank)
        for i, item in enumerate(result["residuals"]):
            self.assertAlmostEqual(item["fitted_percent"], float(x[i] @ b), places=10)
            self.assertAlmostEqual(item["leverage"], hat[i], places=10)
            self.assertAlmostEqual(item["internally_studentized_residual"], residual[i] / np.sqrt(mse * (1 - hat[i])), places=9)
            self.assertAlmostEqual(item["cooks_distance"], residual[i] ** 2 / (rank * mse) * hat[i] / (1 - hat[i]) ** 2, places=9)

    def test_perfect_confounding_does_not_export_identifiable_dummy_claim(self):
        rows = [r for r in self.rows if (r["geography_code"], r["industry_code"])
                in (("10", "11"), ("24", "31-33"), ("35", "52"), ("60", "54"))]
        result = self.fit(rows)
        self.assertTrue(result["diagnostics"]["rank_deficient"])
        claimed = [r for r in result["coefficients"] if r["term"] == "geography_code" and r["code"] == "24"][0]
        self.assertEqual(claimed["status"], "not_estimable")
        self.assertIsNone(claimed["estimate"])
        self.assertTrue(all(r["cooks_distance"] is None for r in result["residuals"]))

    def test_full_fit_residuals_keep_predictions_outside_percentage_range(self):
        rows = copy.deepcopy(self.rows)
        for i, row in enumerate(rows):
            row["next_q2_adoption_percent"] = "100" if i == 0 else "0"
        result = self.fit(rows)
        self.assertTrue(any(r["fitted_percent"] > 100 or r["fitted_percent"] < 0 for r in result["residuals"]))
        for r in result["residuals"]:
            self.assertAlmostEqual(r["residual_pp"], r["observed_percent"] - r["fitted_percent"])

    def test_labels_and_sample_support_remain_explicit(self):
        result = m.fit_linear_handoff(self.rows, sample="sensitivity_AE",
            labels={"geography_code": {"10": "Newfoundland and Labrador"}}, config=self.config)
        coefficient = next(r for r in result["coefficients"] if r["term"] == "geography_code" and r["code"] == "24")
        self.assertEqual(coefficient["reference_label"], "Newfoundland and Labrador")
        groups = [r for r in result["groups"] if r["dimension"] == "industry_code"]
        self.assertEqual(sum(r["included_segments"] for r in groups), len(self.rows))
        self.assertTrue(all(r["small_group"] for r in groups))


class DevelopmentSpecificationTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "config/week4_model_configuration.json").read_text())

    def test_current_specification_is_explicit_without_original_code_dependency(self):
        result = m.adopted_configuration(self.config)
        self.assertIsInstance(result, m.CandidateConfig)
        self.assertFalse(self.config["proposal_implementation_reproduced"])
        self.assertEqual(result.ridge_alphas, (.1, 1., 10.))

    def test_malformed_settings_fail_clearly_before_any_input_read(self):
        for value in (None, [], [["ridge_alphas", [1.]]], True, "settings"):
            config = copy.deepcopy(self.config)
            config["settings"] = value
            with self.subTest(value=value), mock.patch.object(Path, "read_bytes", side_effect=AssertionError("Unexpected read")):
                with self.assertRaisesRegex(ValueError, "JSON object"):
                    m.run_predictive_modeling(development_csv="unused", sensitivity_csv="unused",
                        transition_manifest="unused", acceptance_manifest="unused",
                        config=config, output_dir="unused")

    def test_future_predictors_and_unsupported_changes_fail_before_any_read_or_fit(self):
        for field, value in (("scope", "2025_2026"), ("predictors", ["future_actual_use"]),
                             ("sample_weights", "quality_flag_weights"), ("prediction_clipping", True),
                             ("proposal_implementation_reproduced", True)):
            config = copy.deepcopy(self.config)
            config[field] = value
            with self.subTest(field=field), mock.patch.object(Path, "read_bytes", side_effect=AssertionError("Unexpected read")), \
                 mock.patch.object(m, "build_candidate_pipeline", side_effect=AssertionError("Unexpected fit")):
                with self.assertRaises(ValueError):
                    m.run_predictive_modeling(development_csv="unused", sensitivity_csv="unused",
                        transition_manifest="unused", acceptance_manifest="unused", config=config, output_dir="unused")

    def test_failed_input_validation_precedes_model_factories(self):
        with mock.patch.object(m, "load_accepted_development_inputs", side_effect=ValueError("Bad manifest")), \
             mock.patch.object(m, "build_candidate_pipeline", side_effect=AssertionError("Unexpected fitting")):
            with self.assertRaisesRegex(ValueError, "Bad manifest"):
                m.run_predictive_modeling(development_csv="unused", sensitivity_csv="unused",
                    transition_manifest="unused", acceptance_manifest="unused", config=self.config,
                    output_dir="/tmp/week4-nonexistent-output-test", panel_path="unused",
                    lineage_path="unused", transition_pairs_csv="unused", expected_acceptance_sha256="0" * 64)

    def test_accepted_evaluation_is_not_mislabeled_synthetic(self):
        result = m.evaluate_candidate(known_rows(), sample="primary_AD", config=m.CandidateConfig(ridge_alphas=(1.,)),
                                       data_kind=m.DEVELOPMENT_KIND)
        self.assertTrue(all(r["data_kind"] == m.DEVELOPMENT_KIND for r in result["predictions"]))
        summary = m.summarize_predictions(result["predictions"], m.CandidateConfig(ridge_alphas=(1.,)))
        self.assertTrue(all(r["data_kind"] == m.DEVELOPMENT_KIND for r in summary))
        with self.assertRaises(ValueError):
            m.evaluate_candidate(known_rows(), sample="primary_AD", config=m.CandidateConfig())


class DevelopmentExportTests(unittest.TestCase):
    def setUp(self):
        from test_model_inputs import AcceptedFixture
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = AcceptedFixture(self.root)
        self.config = json.loads((ROOT / "config/week4_model_configuration.json").read_text())
        self.config["settings"]["ridge_alphas"] = [1.]

    def run_bundle(self, output, **kwargs):
        return m.run_predictive_modeling(**self.fixture.paths,
            expected_acceptance_sha256=self.fixture.digest("acceptance_manifest"),
            config=self.config, output_dir=output, **kwargs)

    def test_full_export_hashes_and_labels_and_upstream_records_preserved(self):
        output = self.root / "result"
        before = {role: p.read_bytes() for role, p in self.fixture.paths.items()}
        manifest = self.run_bundle(output, render_figures=False)
        import hashlib
        import csv
        for filename, digest in manifest["output_sha256"].items():
            self.assertEqual(hashlib.sha256((output / filename).read_bytes()).hexdigest(), digest)
        self.assertTrue(manifest["real_data_fitted"])
        self.assertFalse(manifest["upstream_records_changed"])
        self.assertFalse(manifest["upstream_official_model_input"])
        self.assertTrue(manifest["transition_exports_selected_for_this_run"])
        self.assertFalse(manifest["protected_outcomes_accessed"])
        for role, p in self.fixture.paths.items():
            self.assertEqual(before[role], p.read_bytes())
        with (output / "linear_contrasts.csv").open(newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 396)
        with (output / "sample_membership.csv").open(newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 416)
        with self.assertRaises(ValueError):
            self.run_bundle(output, render_figures=False)
        with mock.patch.object(review, "manual_predictions", side_effect=AssertionError("Refitting forbidden")), \
             mock.patch.object(np.linalg, "lstsq", side_effect=AssertionError("Refitting forbidden")), \
             mock.patch.object(np.linalg, "solve", side_effect=AssertionError("Refitting forbidden")):
            report = review.verify_recorded_artifacts(output)
        self.assertEqual(report["mode"], "ARTIFACTS_ONLY_NO_REFIT")
        self.assertFalse(report["new_model_fitting_performed"])
        self.assertEqual(report["prediction_rows_checked"], 4 * (206 + 207))
        # Updating a co-located hash must not conceal inconsistent arithmetic.
        for filename, field, message in (("oof_predictions.csv", "residual_pp", "Residual"),
                                          ("model_comparison.csv", "mae_reduction_vs_persistence_pp", "Baseline improvement"),
                                          ("group_metrics.csv", "drop_row", "Metric coverage"),
                                          ("group_metrics.csv", "duplicate_row", "Duplicate metric"),
                                          ("linear_contrasts.csv", "drop_row", "Contrast coverage"),
                                          ("linear_coefficients.csv", "drop_row", "Coefficient coverage"),
                                          ("oof_predictions.csv", "range_tolerance_pp", "Range convention")):
            original_file = (output / filename).read_bytes()
            original_manifest = (output / "manifest.json").read_bytes()
            rows = review.read_csv(output / filename)
            if field == "drop_row":
                rows = rows[1:]
            elif field == "duplicate_row":
                rows += rows[:1]
            elif field == "range_tolerance_pp":
                rows[0][field] = "0"
            else:
                rows[0][field] = str(float(rows[0][field]) + 1)
            with (output / filename).open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader(); writer.writerows(rows)
            changed_manifest = json.loads(original_manifest)
            changed_manifest["output_sha256"][filename] = hashlib.sha256((output / filename).read_bytes()).hexdigest()
            (output / "manifest.json").write_text(json.dumps(changed_manifest))
            with self.assertRaisesRegex(ValueError, message): review.verify_recorded_artifacts(output)
            (output / filename).write_bytes(original_file)
            (output / "manifest.json").write_bytes(original_manifest)

    def test_render_failure_never_publishes_partial_result(self):
        output = self.root / "failed"
        with mock.patch.object(m, "render_linear_diagnostics", side_effect=RuntimeError("Render failed")):
            with self.assertRaisesRegex(RuntimeError, "Render failed"):
                self.run_bundle(output)
        self.assertFalse(output.exists())
        self.assertFalse(list(self.root.glob(".week4-development-*")))


if __name__ == "__main__":
    unittest.main()
