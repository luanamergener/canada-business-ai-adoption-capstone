"""Evidence-consumer regression tests; no fitting or protected outcomes."""
import copy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from src import o1_4_evidence as o


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = o.load_sources()

    def setUp(self):
        self.c, self.t, self.d, self.m, self.spec = copy.deepcopy(self.source)

    def validate(self):
        return o.validate(self.c, self.t, self.d, self.m, self.spec)

    def row(self, table, **selector):
        return next(r for r in self.t[table] if all(r[k] == v for k, v in selector.items()))

    def test_reviewed_sources_and_complete_evidence(self):
        a, s, d = o.evidence(*self.source)
        self.assertEqual(len(a), 458)
        self.assertEqual(len(s), 229)
        self.assertEqual(sum(r["priority"] for r in a), 6)
        self.assertEqual(sum(r["kind"] == "contrast" for r in a), 396)
        self.assertEqual({r["sample"] for r in d}, set(o.SAMPLES))

    def test_priority_estimates_are_extracted_not_rounded(self):
        a, _, _ = o.evidence(*self.source)
        r = next(r for r in a if r["sample"] == "primary_AD" and r["evidence_id"] == "coefficient:prior_q2_adoption_percent:")
        self.assertEqual(r["estimate"], "0.34579590922593056")
        r = next(r for r in a if r["sample"] == "sensitivity_AE" and r["evidence_id"] == "contrast:geography_code:35:47")
        self.assertEqual(r["estimate"], "2.630788422748095")

    def test_reference_status_survives_both_exports(self):
        associations, sensitivity, _ = o.evidence(*self.source)
        reference_ids = {"coefficient:geography_code:10", "coefficient:industry_code:11"}
        refs = [r for r in associations if r["status"] == "reference_coding"]
        self.assertEqual({(r["sample"], r["evidence_id"]) for r in refs},
                         {(s, identifier) for s in o.SAMPLES for identifier in reference_ids})
        self.assertEqual(len(refs), 4)
        self.assertTrue(all(Decimal(r["estimate"]) == 0 for r in refs))
        for r in associations:
            if r["kind"] == "contrast":
                self.assertEqual(r["status"], "adjusted_contrast")
            elif r["evidence_id"] not in reference_ids:
                self.assertEqual(r["status"], "estimated")
        refs = [r for r in sensitivity if r["primary_status"] == "reference_coding"]
        self.assertEqual({r["evidence_id"] for r in refs}, reference_ids)
        self.assertEqual(len(refs), 2)
        self.assertTrue(all(r["sensitivity_status"] == "reference_coding" for r in refs))

    def test_estimated_zero_is_not_inferred_to_be_a_reference(self):
        # An export-only fixture: the reviewed data contain no estimated zero.
        # Preserve an explicit estimated status without fitting a synthetic model.
        coefs, contrasts, fits = self.validate()
        for sample in o.SAMPLES:
            coefs[sample, o.PRIOR, ""]["estimate"] = "0"
        with mock.patch.object(o, "validate", return_value=(coefs, contrasts, fits)):
            associations, sensitivity, _ = o.evidence(self.c, self.t, self.d, self.m, self.spec)
        selected = [r for r in associations if r["evidence_id"] == "coefficient:prior_q2_adoption_percent:"]
        self.assertEqual(len(selected), 2)
        self.assertTrue(all(r["estimate"] == "0" and r["status"] == "estimated" for r in selected))
        row = next(r for r in sensitivity if r["evidence_id"] == "coefficient:prior_q2_adoption_percent:")
        self.assertEqual((row["primary_status"], row["sensitivity_status"]), ("estimated", "estimated"))

    def test_export_status_addition_preserves_every_source_estimate(self):
        associations, sensitivity, _ = o.evidence(*self.source)
        index = {(r["sample"], r["evidence_id"]): r for r in associations}
        for r in self.t["linear_coefficients.csv"]:
            actual = index[r["sample"], f"coefficient:{r['term']}:{r['code']}"]
            self.assertEqual((actual["estimate"], actual["status"]), (r["estimate"], r["status"]))
        for r in self.t["linear_contrasts.csv"]:
            actual = index[r["sample"], f"contrast:{r['dimension']}:{r['first_code']}:{r['second_code']}"]
            self.assertEqual(actual["estimate"], r["difference_pp"])
        for r in sensitivity:
            self.assertEqual(r["primary_estimate"], index[o.SAMPLES[0], r["evidence_id"]]["estimate"])
            self.assertEqual(r["sensitivity_estimate"], index[o.SAMPLES[1], r["evidence_id"]]["estimate"])

    def test_sensitivity_is_exact_descriptive_difference(self):
        _, s, _ = o.evidence(*self.source)
        for r in s:
            self.assertEqual(Decimal(r["sensitivity_minus_primary"]), Decimal(r["sensitivity_estimate"]) - Decimal(r["primary_estimate"]))
        changed = next(r for r in s if r["evidence_id"] == "coefficient:geography_code:62")
        self.assertTrue(changed["direction_changed"])

    def test_source_row_order_does_not_change_results(self):
        baseline = o.evidence(*self.source)
        for rows in self.t.values():
            rows.reverse()
        # Sums/quantiles are compared numerically because float summation order may vary.
        actual = o.evidence(self.c, self.t, self.d, self.m, self.spec)
        self.assertEqual(actual[:2], baseline[:2])
        for a, b in zip(actual[2], baseline[2]):
            self.assertAlmostEqual(float(a["value"]), float(b["value"]))

    def test_population_count_mismatch_rejected(self):
        self.m["sample_counts"]["primary"] -= 1
        with self.assertRaisesRegex(ValueError, "count"):
            self.validate()

    def test_unknown_sample_rejected(self):
        self.t["linear_coefficients.csv"][0]["sample"] = "pooled"
        with self.assertRaisesRegex(ValueError, "sample"):
            self.validate()

    def test_duplicate_keys_rejected(self):
        for table in self.t:
            with self.subTest(table=table):
                t = copy.deepcopy(self.t)
                t[table].append(copy.deepcopy(t[table][0]))
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    o.validate(self.c, t, self.d, self.m, self.spec)

    def test_quality_ineligible_membership_rejected(self):
        r = self.row("sample_membership.csv", sample="primary_AD", included="False")
        r["included"] = "True"
        with self.assertRaisesRegex(ValueError, "eligibility"):
            self.validate()

    def test_missing_candidate_rejected(self):
        self.t["sample_membership.csv"].pop()
        with self.assertRaisesRegex(ValueError, "grid"):
            self.validate()

    def test_reference_category_mismatch_rejected(self):
        self.d["fits"][0]["reference_categories"]["geography_code"] = "35"
        with self.assertRaisesRegex(ValueError, "Reference"):
            self.validate()

    def test_transformed_units_rejected(self):
        self.row("linear_coefficients.csv", sample="primary_AD", term=o.PRIOR)["units"] = "standard deviations"
        with self.assertRaisesRegex(ValueError, "units"):
            self.validate()

    def test_nonfinite_coefficient_rejected(self):
        self.t["linear_coefficients.csv"][0]["estimate"] = "NaN"
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            self.validate()

    def test_wrong_contrast_value_and_direction_rejected(self):
        for field, value in (("difference_pp", "999"), ("direction", "second minus first")):
            with self.subTest(field=field):
                t = copy.deepcopy(self.t)
                t["linear_contrasts.csv"][0][field] = value
                with self.assertRaises(ValueError):
                    o.validate(self.c, t, self.d, self.m, self.spec)

    def test_incomplete_contrasts_rejected(self):
        self.t["linear_contrasts.csv"].pop()
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.validate()

    def test_contrast_support_and_overlap_rejected(self):
        for field, value in (("n_first", "999"), ("shared_other_dimension_categories", "999"), ("prior_range_overlap", "False")):
            with self.subTest(field=field):
                t = copy.deepcopy(self.t)
                r = next(r for r in t["linear_contrasts.csv"] if r["sample"] == "primary_AD" and r["first_code"] == "35" and r["second_code"] == "47")
                r[field] = value
                with self.assertRaises(ValueError):
                    o.validate(self.c, t, self.d, self.m, self.spec)

    def test_group_count_and_small_group_rejected(self):
        self.t["linear_group_support.csv"][0]["included_segments"] = "999"
        with self.assertRaisesRegex(ValueError, "support"):
            self.validate()

    def test_rank_deficiency_rejected_not_hidden(self):
        self.d["fits"][0]["rank_deficient"] = True
        with self.assertRaisesRegex(ValueError, "rank"):
            self.validate()

    def test_changed_residual_rejected(self):
        self.t["linear_residuals.csv"][0]["residual_pp"] = "999"
        with self.assertRaisesRegex(ValueError, "Residual"):
            self.validate()

    def test_stale_cook_statistic_rejected(self):
        self.t["linear_residuals.csv"][0]["cooks_distance"] = "0.001"
        with self.assertRaisesRegex(ValueError, "Cook"):
            self.validate()

    def test_stale_range_flag_rejected(self):
        r = self.t["linear_residuals.csv"][0]
        r["prediction_below_zero"] = str(not o.flag(r["prediction_below_zero"]))
        with self.assertRaisesRegex(ValueError, "Range"):
            self.validate()

    def test_predictive_fit_cannot_replace_full_fit_diagnostics(self):
        self.d["fits"][0]["in_sample_metrics_not_validation"]["r2"] = 0.1737584845
        with self.assertRaisesRegex(ValueError, "R-squared"):
            self.validate()

    def test_future_scope_or_interactions_rejected(self):
        self.spec["interactions"] = True
        with self.assertRaisesRegex(ValueError, "specification"):
            self.validate()

    def test_future_or_unaccepted_manifest_rejected(self):
        for field, value in (("years", [2025, 2026]), ("dataset_frozen", False),
                             ("protected_outcomes_accessed", True), ("data_kind", "SYNTHETIC")):
            with self.subTest(field=field):
                m = copy.deepcopy(self.m)
                m[field] = value
                with self.assertRaisesRegex(ValueError, "manifest"):
                    o.validate(self.c, self.t, self.d, m, self.spec)

    def test_empty_or_duplicate_csv_headers_rejected(self):
        for raw in (b"", b"sample,sample\na,b\n"):
            with self.assertRaises(ValueError):
                o.csv_rows(raw, ("sample",), "input")

    def test_provenance_outputs_and_no_execution_claim(self):
        out = o.products()
        p = json.loads(out["outputs/analysis/o1_4_provenance.json"])
        self.assertEqual(p["source_commit"], o.COMMIT)
        self.assertFalse(p["models_fitted_or_scored"])
        self.assertFalse(p["operational_authorization_verified"])
        self.assertFalse(p["independent_model_reproduction"])
        for name, digest in p["output_sha256"].items():
            self.assertEqual(hashlib.sha256(out[name]).hexdigest(), digest)
        self.assertEqual(out, o.products())

    def test_missing_and_tampered_sources_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "Missing source"):
                o.load_sources(source_root=Path(temp))
            p = Path(temp) / self.c["files"][0]["path"]
            p.parent.mkdir(parents=True)
            p.write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                o.load_sources(source_root=Path(temp))

    def test_missing_columns_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing required columns"):
            o.csv_rows(b"sample,term\na,b\n", o.SCHEMAS["linear_coefficients.csv"], "coefficients")

    def test_read_only_check_detects_stale_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            o.main(["--output-root", temp])
            o.main(["--output-root", temp, "--check"])
            p = Path(temp) / "outputs/analysis/o1_4_sensitivity.csv"
            p.write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "stale"):
                o.main(["--output-root", temp, "--check"])
            self.assertEqual(p.read_bytes(), b"stale")


if __name__ == "__main__":
    unittest.main()
