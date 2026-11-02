"""Verify the workflow writes a fresh Tableau export."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

from src import visualization as v


class TableauExportTests(unittest.TestCase):
    def test_workflow_creates_fresh_export(self):
        # Synthetic complete grid; no external panel dependency.
        records = []
        for year in [2024, 2025]:
            for geo in range(13):
                for industry in range(16):
                    quality = "E" if industry == 15 else "A"
                    records.append({
                        "GEO": f"{geo:02d}",
                        "NAICS": str(industry),
                        "Year": year,
                        "actual_use_pct": 0.0 if industry == 0 else 12.5,
                        "actual_quality": quality,
                        "actual_value_state": "numeric",
                        "source_row_present": True,
                        "original_geography": f"Region {geo}",
                        "original_industry": f"Industry {industry}",
                        "source_table_id": (
                            "33100825" if year == 2024 else "33101004"
                        ),
                    })
        data = pd.DataFrame(records)
        expected_columns = [
            "GEO", "NAICS", "Year",
            "original_geography", "original_industry",
            "actual_use_pct", "actual_quality", "actual_value_state",
            "source_row_present", "primary_eligible",
            "sensitivity_eligible", "primary_actual_use_pct",
            "source_table_id", "survey_cycle", "unit",
            "dataset_status", "dataset_frozen",
        ]

        original_directory = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                export = Path("outputs/tables/tableau_actual_use_provisional.csv")
                self.assertFalse(export.exists())

                # Test the workflow's export without rendering figures.
                with (
                    patch.object(v, "load_panel", return_value=data),
                    patch.object(v, "create_distribution_chart"),
                    patch.object(v, "create_group_comparisons"),
                    patch.object(v, "create_quality_composition"),
                    patch.object(v, "create_highest_segment_charts"),
                    patch.object(v.plt.Figure, "savefig"),
                ):
                    v.create_visualizations(
                        Path("unused"), Path("outputs/figures")
                    )

                self.assertTrue(export.is_file())
                actual = pd.read_csv(
                    export, dtype={"GEO": str, "NAICS": str}
                )
                self.assertEqual(list(actual.columns), expected_columns)
                self.assertEqual(len(actual), 416)
                self.assertFalse(actual.duplicated(v.KEY).any())
                self.assertEqual(set(actual["Year"]), {2024, 2025})
                self.assertIn("00", set(actual["GEO"]))

                pd.testing.assert_series_equal(
                    actual["primary_eligible"],
                    actual["actual_quality"].isin(list("ABCD")),
                    check_names=False,
                )
                self.assertTrue(actual["sensitivity_eligible"].all())
                self.assertTrue(
                    actual.loc[
                        ~actual["primary_eligible"],
                        "primary_actual_use_pct",
                    ].isna().all()
                )
                primary = actual["primary_eligible"]
                pd.testing.assert_series_equal(
                    actual.loc[primary, "primary_actual_use_pct"],
                    actual.loc[primary, "actual_use_pct"],
                    check_names=False,
                )
                self.assertTrue(
                    actual.loc[
                        actual["NAICS"].eq("0"), "primary_actual_use_pct"
                    ].eq(0).all()
                )
                self.assertTrue(
                    actual["dataset_status"].eq(
                        "PROVISIONAL_NOT_ACCEPTED"
                    ).all()
                )
                self.assertTrue(actual["dataset_frozen"].eq(False).all())
            finally:
                os.chdir(original_directory)


if __name__ == "__main__":
    unittest.main()