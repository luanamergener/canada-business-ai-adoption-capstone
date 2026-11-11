"""Preparation checks using existing exports; no new models or synthetic data."""
import contextlib
import io
import json
import math
from pathlib import Path
import unittest
from unittest import mock

from src import o1_4_nested_models as nested


class PreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = nested.load_reference()

    def test_existing_real_reference_counts_and_ids(self):
        contract, tables, diagnostics, manifest, _ = self.reference
        for sample in nested.evidence.SAMPLES:
            rows = [r for r in tables["linear_residuals.csv"] if r["sample"] == sample]
            ids = {r["transition_id"] for r in rows}
            d = next(d for d in diagnostics["fits"] if d["sample"] == sample)
            self.assertEqual(len(rows), contract["expected_counts"][sample])
            self.assertEqual(len(ids), len(rows))
            self.assertEqual(ids, set(d["training_transition_ids"]))
        self.assertEqual(manifest["dataset_version"], "development-panel-v1")

    def test_full_fit_metric_arithmetic_against_published_reference_only(self):
        # Reconcile historical M3 arithmetic; no reduced-model estimates are made.
        _, tables, diagnostics, _, _ = self.reference
        for d in diagnostics["fits"]:
            rows = [r for r in tables["linear_residuals.csv"] if r["sample"] == d["sample"]]
            y = [float(r["observed_percent"]) for r in rows]
            mean = math.fsum(y) / len(y)
            sst = math.fsum((v - mean) ** 2 for v in y)
            metrics = nested.scalar_fit_metrics(d["n"], d["rank"], d["design_columns_with_intercept"], d["residual_sse_pp2"], sst)
            self.assertAlmostEqual(metrics["r2"], d["in_sample_metrics_not_validation"]["r2"])
            self.assertEqual(metrics["residual_df"], d["residual_degrees_of_freedom"])
            expected = 1 - (1 - metrics["r2"]) * (d["n"] - 1) / d["residual_degrees_of_freedom"]
            self.assertAlmostEqual(metrics["adjusted_r2"], expected)

    def test_restrictions_from_actual_historical_design_terms(self):
        for d in self.reference[2]["fits"]:
            names = ["prior__prior_q2_adoption_percent"]
            names += [f"category__{field}_{code}" for field, code in d["original_unit_terms"][2:]]
            indices = nested.restriction_columns(names)
            self.assertEqual({m: len(cols) + 1 for m, cols in indices.items()}, {"M0": 2, "M1": 14, "M2": 17, "M3": 29})
            self.assertTrue(set(indices["M0"]) <= set(indices["M1"]) <= set(indices["M3"]))
            self.assertTrue(set(indices["M0"]) <= set(indices["M2"]) <= set(indices["M3"]))

    def test_unknown_or_duplicate_design_features_fail(self):
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            nested.restriction_columns(["target_derived_feature"])
        with self.assertRaisesRegex(ValueError, "inventory"):
            nested.restriction_columns(["prior__prior_q2_adoption_percent"] * 2)

    def test_singular_and_undefined_metric_inputs_fail(self):
        d = self.reference[2]["fits"][0]
        with self.assertRaisesRegex(ValueError, "design"):
            nested.scalar_fit_metrics(d["n"], d["rank"] - 1, d["rank"], d["residual_sse_pp2"], 1.)
        with self.assertRaisesRegex(ValueError, "SSE/SST"):
            nested.scalar_fit_metrics(d["n"], d["rank"], d["rank"], d["residual_sse_pp2"], 0.)

    def test_no_incremental_results_from_missing_model_fits(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            nested.incremental_variation([])

    def test_formulas_and_comparison_directions(self):
        self.assertEqual(nested.FORMULAS["M0"], "AI_2025 ~ 1 + AI_2024")
        self.assertEqual(nested.FORMULAS["M3"], "AI_2025 ~ 1 + AI_2024 + geography + industry")
        self.assertIn(("geography_given_industry", "conditional", "M2", "M3"), nested.COMPARISONS)
        self.assertIn(("industry_given_geography", "conditional", "M1", "M3"), nested.COMPARISONS)
        self.assertEqual(len(nested.COMPARISONS), 5)

    def test_execution_denied_before_reads_import_or_output(self):
        with mock.patch.object(Path, "read_bytes", side_effect=AssertionError("Unexpected input read")), \
             mock.patch.object(nested, "_load_model_module", side_effect=AssertionError("Unexpected model import")), \
             mock.patch.object(Path, "write_bytes", side_effect=AssertionError("Unexpected output")):
            with self.assertRaisesRegex(PermissionError, "locked"):
                nested.run_authorized(approval_file="not-read", model_source_root="not-read",
                                      input_root="not-read", output_dir="not-created")

    def test_cli_cannot_override_missing_operational_approval(self):
        with self.assertRaises(PermissionError):
            nested.main(["--execute"])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            nested.main(["--execute", "--approved"])

    def test_reference_command_is_read_only_and_reports_no_execution(self):
        stream = io.StringIO()
        with mock.patch.object(Path, "write_bytes", side_effect=AssertionError("Unexpected write")), \
             contextlib.redirect_stdout(stream):
            nested.main(["--check-reference"])
        status = json.loads(stream.getvalue())
        self.assertFalse(status["execution_enabled"])
        self.assertFalse(status["models_fitted"])
        self.assertFalse(status["operational_readiness_verified"])
        self.assertEqual(status["sample_counts"], {"primary_AD": 156, "sensitivity_AE": 193})


class RealOutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = nested.ROOT / "outputs/tables"
        import csv
        cls.metrics = list(csv.DictReader(io.StringIO((cls.root / "o1_4_nested_model_metrics.csv").read_text(encoding="utf-8"))))
        cls.increments = list(csv.DictReader(io.StringIO((cls.root / "o1_4_incremental_r2.csv").read_text(encoding="utf-8"))))
        cls.provenance = json.loads((nested.ROOT / "outputs/validation/o1_4_nested_provenance.json").read_text(encoding="utf-8"))

    def test_actual_metric_arithmetic_rank_and_membership(self):
        self.assertEqual(len(self.metrics), 8)
        self.assertEqual({(r["sample"], r["model"]) for r in self.metrics},
                         {(s, m) for s in nested.evidence.SAMPLES for m in nested.MODELS})
        for r in self.metrics:
            n, p = int(r["n"]), int(r["parameters"])
            self.assertEqual(n, {"primary_AD":156,"sensitivity_AE":193}[r["sample"]])
            self.assertEqual(p, {"M0":2,"M1":14,"M2":17,"M3":29}[r["model"]])
            self.assertEqual(int(r["rank"]), p)
            self.assertEqual(int(r["residual_df"]), n-p)
            r2 = 1-float(r["sse"])/float(r["sst"])
            self.assertAlmostEqual(float(r["r2"]), r2, places=13)
            self.assertAlmostEqual(float(r["adjusted_r2"]), 1-(1-r2)*(n-1)/(n-p), places=13)
        for s in nested.evidence.SAMPLES:
            rows=[r for r in self.metrics if r["sample"]==s]
            self.assertEqual(len({r["sample_ids_sha256"] for r in rows}),1)
            self.assertEqual(len({r["response_sha256"] for r in rows}),1)

    def test_actual_ten_incremental_comparisons(self):
        self.assertEqual(len(self.increments),10)
        self.assertEqual({(r["sample"],r["comparison"]) for r in self.increments},
                         {(s,c[0]) for s in nested.evidence.SAMPLES for c in nested.COMPARISONS})
        metrics={(r["sample"],r["model"]):float(r["r2"]) for r in self.metrics}
        for r in self.increments:
            delta=metrics[r["sample"],r["expanded_model"]]-metrics[r["sample"],r["reduced_model"]]
            self.assertGreaterEqual(delta,0)
            self.assertAlmostEqual(float(r["delta_r2"]),delta,places=14)
            self.assertAlmostEqual(float(r["variance_explained_percentage_points"]),100*delta,places=12)

    def test_actual_m3_matches_immutable_reference(self):
        _, tables, diagnostics, _, _=nested.load_reference()
        for d in diagnostics["fits"]:
            r=next(r for r in self.metrics if r["sample"]==d["sample"] and r["model"]=="M3")
            nested.compatible(r["r2"],d["in_sample_metrics_not_validation"]["r2"],"R2")
            nested.compatible(r["sse"],d["residual_sse_pp2"],"SSE")
            record=self.provenance["m3_reconciliation"][d["sample"]]
            self.assertEqual(record["status"],"RECONCILED")
            self.assertLess(record["max_coefficient_absolute_error"],nested.ABS_TOL)
            self.assertLess(record["max_fitted_absolute_error_pp"],nested.ABS_TOL)

    def test_actual_output_and_input_hashes(self):
        for name,h in self.provenance["output_sha256"].items():
            self.assertEqual(nested.digest((self.root/name).read_bytes()),h)
        manifest=nested.load_reference()[3]
        self.assertEqual(self.provenance["input_sha256"],manifest["input_sha256"])
        self.assertEqual(self.provenance["dataset_version"],"development-panel-v1")

    def test_explicit_departure_record_not_false_compliance(self):
        path=nested.ROOT/"config/o1_4_development_execution.json"
        identity=json.loads(path.read_text(encoding="utf-8"))["runtime_identity"]
        # Validate the historical record portably; this does not authorize a fit
        # on the reviewer's host. Separate tests retain runtime-mismatch rejection.
        with mock.patch.object(nested.platform,"node",return_value=identity["host"]), \
             mock.patch.object(nested.getpass,"getuser",return_value=identity["user"]):
            record,h=nested.require_user_execution_record(path)
        self.assertEqual(h,nested.USER_AUTHORIZED_RECORD_SHA256)
        self.assertFalse(record["w1_02_compliance_verified"])
        self.assertFalse(record["independent_signoff_obtained"])
        self.assertFalse(record["protected_temporal_evaluation_authorized"])
        self.assertEqual(self.provenance["execution_record"],record)

    def test_actual_ids_match_historical_samples(self):
        tables=nested.load_reference()[1]
        for s,ids in self.provenance["sample_ids"].items():
            expected={r["transition_id"] for r in tables["linear_residuals.csv"] if r["sample"]==s}
            self.assertEqual(len(ids),len(set(ids)))
            self.assertEqual(set(ids),expected)

    def test_user_execution_record_rejects_tampering_and_wrong_identity(self):
        path=nested.ROOT/"config/o1_4_development_execution.json"
        with mock.patch.object(Path,"read_bytes",return_value=b"{}"):
            with self.assertRaisesRegex(ValueError,"fingerprint"):
                nested.require_user_execution_record(path)
        with mock.patch.object(nested.getpass,"getuser",return_value="different-runtime-user"):
            with self.assertRaisesRegex(ValueError,"identity"):
                nested.require_user_execution_record(path)


if __name__ == "__main__":
    unittest.main()
