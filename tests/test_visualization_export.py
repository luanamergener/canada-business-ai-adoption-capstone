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

class Week4ExportTests(unittest.TestCase):
    def test_week4_sources_and_response_labels(self):
        for sources in v.WEEK4_SOURCES.values():
            self.assertEqual(set(sources), {2024, 2025})

        self.assertEqual(
            len(set(v.WEEK4_POPULATIONS.values())), 3
        )

        self.assertEqual(
            v.normalize_week4_response("Too expensive", "reasons"),
            v.normalize_week4_response(
                "Artificial intelligence (AI) is too expensive",
                "reasons",
            ),
        )

        # Planned application types have a conditional population.
        self.assertIsNone(
            v.normalize_week4_response(
                "Type of AI application planned to use, machine learning",
                "planned",
            )
        )

        with self.assertRaises(ValueError):
            v.normalize_week4_response(
                "Unexpected response", "reasons"
            )

    def test_week4_loader_preserves_quality_and_zeros(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)

            for year, table_id in v.WEEK4_SOURCES["planned"].items():
                records = []

                for geo in ["Canada"] + [
                    f"Region {i}" for i in range(13)
                ]:
                    for industry in [v.ALL_INDUSTRIES] + [
                        f"Industry [{i}]" for i in range(16)
                    ]:
                        responses = [
                            (
                                "Yes, business plans to use AI for "
                                "producing goods or delivering services "
                                "over the next 12 months",
                                "A",
                                0.0,
                            ),
                            (
                                "No, business or organization does not "
                                "plan to use AI for producing goods or "
                                "delivering services over the next 12 months",
                                "E",
                                20.0,
                            ),
                            (
                                "Use of AI by businesses or organizations "
                                "over the next 12 months, unknown",
                                "F",
                                None,
                            ),
                        ]

                        for response, quality, value in responses:
                            records.append({
                                "REF_DATE": year,
                                "GEO": geo,
                                "Business characteristics": industry,
                                "Use of artificial intelligence test": response,
                                "UOM": "Percent",
                                "SCALAR_FACTOR": "units",
                                "VALUE": value,
                                "STATUS": quality,
                                "VECTOR": f"v{len(records)}",
                                "COORDINATE": str(len(records)),
                            })

                pd.DataFrame(records).to_csv(
                    raw / f"{table_id}.csv", index=False
                )

            actual = v.load_week4_data(raw, "planned")

            self.assertEqual(len(actual), 1428)
            self.assertEqual(set(actual["Year"]), {2024, 2025})
            self.assertFalse(
                actual.duplicated([
                    "GEO", "Business characteristics",
                    "Year", "response",
                ]).any()
            )

            primary = actual["quality"].eq("A")
            caution = actual["quality"].eq("E")
            suppressed = actual["quality"].eq("F")

            self.assertTrue(
                actual["primary_eligible"].eq(primary).all()
            )
            self.assertTrue(
                actual["sensitivity_eligible"].eq(
                    primary | caution
                ).all()
            )
            self.assertTrue(
                actual.loc[
                    primary, "primary_estimate_pct"
                ].eq(0).all()
            )
            self.assertTrue(
                actual.loc[
                    ~primary, "primary_estimate_pct"
                ].isna().all()
            )
            self.assertTrue(
                actual.loc[
                    caution, "published_estimate_pct"
                ].eq(20).all()
            )
            self.assertTrue(
                actual.loc[
                    suppressed, "published_estimate_pct"
                ].isna().all()
            )

            # Reject an unexpected year in an allowed source file.
            source = raw / "33100878.csv"
            invalid = pd.read_csv(source)
            invalid.loc[0, "REF_DATE"] = 2026
            invalid.to_csv(source, index=False)

            with self.assertRaises(ValueError):
                v.load_week4_data(raw, "planned")

if __name__ == "__main__":
    unittest.main()