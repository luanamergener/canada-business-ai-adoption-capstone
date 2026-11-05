"""Boundary, numerical and denominator tests for the Week 2 descriptive scope."""

import json
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
import week2_workflow as w


class Week2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = w.read_development()
        cls.names = w.labels()
        cls.annual, cls.matched = w.industry_tables(cls.frame, cls.names)
        cls.regimes, cls.observed, cls.quality, cls.composition, cls.distances = (
            w.sensitivity_tables(cls.frame, cls.names)
        )

    def test_01_forbidden_file_blocked_before_parser(self):
        # A parser spy proves that a temporal filename never reaches pandas.
        with patch.object(w.pd, "read_csv") as parser:
            with self.assertRaises(ValueError):
                w.read_development(
                    "data_cleaned/predictive_temporal_test_2025_2026.csv"
                )
            parser.assert_not_called()

    def test_02_widened_projection_blocked_before_parser(self):
        with patch.object(w.pd, "read_csv") as parser:
            with self.assertRaises(ValueError):
                w.read_development(columns=w.COLUMNS + ("extra_value",))
            parser.assert_not_called()

    def test_03_wrong_year_rejected(self):
        f = self.frame.copy()
        f.loc[f.index[0], "target_year"] = 2026
        with self.assertRaises(ValueError):
            w.validate_development(f)

    def test_04_duplicate_rejected(self):
        f = pd.concat([self.frame, self.frame.iloc[[0]]], ignore_index=True)
        with self.assertRaises(ValueError):
            w.validate_development(f)

    def test_05_unknown_quality_rejected(self):
        f = self.frame.copy()
        f.loc[f.index[0], "target_quality"] = "Z"
        with self.assertRaises(ValueError):
            w.validate_development(f)

    def test_06_nonpublishable_numeric_rejected(self):
        f = self.frame.copy()
        f.loc[f.index[0], "target_quality"] = "F"
        f.loc[f.index[0], "target_actual"] = 12.0
        with self.assertRaises(ValueError):
            w.validate_development(f)

    def test_07_grid_denominators(self):
        self.assertEqual(len(self.frame), 208)
        self.assertTrue(self.annual.candidate_domains.eq(13).all())
        self.assertTrue(
            self.composition.loc[self.composition.dimension.eq("GEO"), "candidate_n"]
            .eq(16)
            .all()
        )
        self.assertTrue(
            self.composition.loc[self.composition.dimension.eq("NAICS"), "candidate_n"]
            .eq(13)
            .all()
        )

    def test_08_nested_quality_regimes(self):
        ac, ad, ae = [w.regime_mask(self.frame, r) for r in w.REGIMES]
        self.assertTrue((~ac | ad).all())
        self.assertTrue((~ad | ae).all())
        self.assertEqual([int(x.sum()) for x in (ac, ad, ae)], [132, 156, 193])
        self.assertTrue(ad.equals(self.frame.core_AD))

    def test_09_week1_primary_reconciliation(self):
        retained = self.observed.query("regime == 'A-D' and group == 'Retained'").iloc[
            0
        ]
        excluded = self.observed.query("regime == 'A-D' and group == 'Excluded'").iloc[
            0
        ]
        self.assertEqual(
            (
                retained.group_n,
                excluded.group_n,
                excluded.observed_n,
                excluded.unknown_2025_n,
            ),
            (156, 52, 43, 9),
        )
        self.assertAlmostEqual(retained.mean_pct, 6.371153846153846)
        self.assertAlmostEqual(excluded.mean_pct, 21.43720930232558)

    def test_10_unknown_not_zero_and_zero_preserved(self):
        self.assertEqual(int(self.frame.target_actual.isna().sum()), 9)
        zero = self.frame.target_actual.eq(0) & self.frame.target_quality.isin(
            set("ABCD")
        )
        self.assertGreater(int(zero.sum()), 0)
        self.assertTrue(w.regime_mask(self.frame, "A-D").loc[zero].any())
        self.assertTrue(
            self.annual[["AD_n", "E_n", "unknown_n"]].sum(axis=1).eq(13).all()
        )

    def test_11_quality_counts_partition(self):
        cols = [f"quality_{q}_n" for q in w.QUALITY]
        self.assertTrue(self.annual[cols].sum(axis=1).eq(13).all())
        self.assertTrue(
            self.observed.observed_n.add(self.observed.unknown_2025_n)
            .eq(self.observed.group_n)
            .all()
        )
        for _, group in self.quality.groupby(["regime", "group"]):
            self.assertEqual(
                group.domains_n.sum(),
                self.observed.set_index(["regime", "group"]).loc[
                    tuple(group.iloc[0][["regime", "group"]]), "group_n"
                ],
            )

    def test_12_matched_change_identity(self):
        np.testing.assert_allclose(
            self.matched.mean_change_pp,
            self.matched.mean_2025_pct - self.matched.mean_2024_pct,
            atol=1e-12,
        )
        self.assertEqual(self.matched.matched_AD_n.sum(), 156)
        mean = np.average(self.matched.mean_2025_pct, weights=self.matched.matched_AD_n)
        self.assertAlmostEqual(mean, 6.371153846153846)

    def test_13_composition_and_distance(self):
        self.assertAlmostEqual(w.total_variation([0.5, 0.5], [0.5, 0.5]), 0)
        self.assertAlmostEqual(w.total_variation([1, 0], [0, 1]), 1)
        for _, group in self.composition.groupby(["regime", "dimension"]):
            self.assertAlmostEqual(group.candidate_share.sum(), 1)
            self.assertAlmostEqual(group.selected_share.sum(), 1)
        self.assertTrue(self.distances.total_variation.between(0, 1).all())

    def test_14_codes_harmonized_and_figures_match(self):
        self.assertTrue(set(self.frame.NAICS) <= set(self.names))
        for name in ("industry_eda", "selection_sensitivity"):
            for suffix in ("png", "svg"):
                self.assertGreater(
                    (w.ROOT / f"outputs/figures/{name}.{suffix}").stat().st_size, 1000
                )
        import ast
        tree = ast.parse((w.ROOT / "src/week2_workflow.py").read_text())
        run_function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run")
        self.assertIn("export_legacy", [arg.arg for arg in run_function.args.args])
        for name in ("industry_eda_report", "selection_sensitivity_report"):
            self.assertTrue((w.ROOT / f"outputs/figures/{name}.png").exists())
        saved = pd.read_csv(
            w.ROOT / "outputs/tables/industry_eda_matched.csv",
            dtype={"NAICS": "string"},
        )
        pd.testing.assert_frame_equal(
            saved, self.matched, check_dtype=False, atol=1e-9, rtol=1e-9
        )

    def test_15_all_source_fingerprints_unchanged(self):
        baseline = pd.read_csv(
            w.ROOT / "outputs/validation/us03_us04/input_fingerprints.csv"
        )
        # Hashing sealed files checks preservation without decoding their values.
        permitted = {w.DEVELOPMENT, "data_raw/33100825_MetaData.csv", "data_raw/33101004_MetaData.csv"}
        for row in baseline.itertuples():
            rel = row.source_path.removeprefix("SOURCE_ARCHIVE_NOT_INCLUDED/")
            if rel in permitted:
                self.assertEqual(w.sha(w.SOURCE / rel), row.sha256, rel)

    def test_16_empty_subset_summary_does_not_impute(self):
        result = w.describe(pd.Series([], dtype=float))
        self.assertEqual(result["observed_n"], 0)
        self.assertTrue(np.isnan(result["mean_pct"]))

    def test_17_invalid_percentage_rejected(self):
        f = self.frame.copy()
        f.loc[f.index[0], "target_actual"] = 101
        with self.assertRaises(ValueError):
            w.validate_development(f)

    def test_18_calculation_only_mode_preserves_legacy_exports(self):
        """Notebook integration must not call either legacy plotting function."""
        with patch.object(w, "read_development", return_value=self.frame), \
             patch.object(w, "labels", return_value=self.names), \
             patch.object(w.pd.DataFrame, "to_csv"), \
             patch.object(Path, "write_text"), \
             patch.object(w, "industry_figure") as industry, \
             patch.object(w, "sensitivity_figure") as sensitivity:
            tables = w.run(export_legacy=False)
        industry.assert_not_called()
        sensitivity.assert_not_called()
        pd.testing.assert_frame_equal(tables["industry_eda_matched"], self.matched)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Week2Tests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    record = {
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "passed": result.wasSuccessful(),
        "source_files_fingerprinted": 3,
        "scope": "Permitted development input and two label metadata files only",
        "test_script_sha256": w.sha(Path(__file__)),
        "workflow_sha256": w.sha(w.ROOT / "src/week2_workflow.py"),
        "held_out_values_parsed": False,
        "independent_peer_review": False,
    }
    (w.ROOT / "outputs/validation/week2/test_results.json").write_text(
        json.dumps(record, indent=2) + "\n"
    )
    raise SystemExit(not result.wasSuccessful())
