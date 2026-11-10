"""Verify the workflow writes a fresh Tableau export."""

import os
import hashlib
import json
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

                for geo in sorted(v.WEEK4_GEOGRAPHIES):
                    for industry in [v.ALL_INDUSTRIES] + [
                        f"Industry [{code}]" for code in sorted(v.WEEK4_INDUSTRY_CODES)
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
            self.assertTrue(actual["dataset_status"].eq("PROVISIONAL_NOT_ACCEPTED").all())
            self.assertFalse(actual["dataset_frozen"].any())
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

            source = raw / "33100878.csv"
            original = source.read_bytes()
            for column, old, new in [
                ("GEO", "Canada", "Unexpected geography"),
                ("Business characteristics", "Industry [11]", "Industry [99]"),
            ]:
                invalid = pd.read_csv(source)
                invalid[column] = invalid[column].replace({old: new})
                invalid.to_csv(source, index=False)
                with self.assertRaisesRegex(ValueError, "members"):
                    v.load_week4_data(raw, "planned")
                source.write_bytes(original)

            # Reject an unexpected year in an allowed source file.
            source = raw / "33100878.csv"
            invalid = pd.read_csv(source)
            invalid.loc[0, "REF_DATE"] = 2026
            invalid.to_csv(source, index=False)

            with self.assertRaises(ValueError):
                v.load_week4_data(raw, "planned")

class Q2ReleaseOutputTests(unittest.TestCase):
    def test_verified_release_drives_all_q2_captions_and_summaries(self):
        records = []
        lineage = []
        for year in (2024, 2025):
            for geo in range(13):
                for industry in range(16):
                    key = {"GEO": f"{geo:02d}", "NAICS": str(industry), "Year": year}
                    quality = "E" if industry == 15 else "A"
                    records.append(dict(key, actual_use_pct=(geo * 16 + industry) / 3,
                        actual_quality=quality, actual_value_state="numeric", source_row_present=True))
                    lineage.append(dict(key, original_geography=f"Region {geo}",
                        original_industry=f"Industry {industry}", original_status=quality,
                        source_table_id="33100825" if year == 2024 else "33101004", source_unit="Percent"))
        original_directory = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                root = Path("inputs")
                root.mkdir()
                panel = root / "cleaned.csv"
                source = root / "lineage.csv"
                pd.DataFrame(records).to_csv(panel, index=False)
                pd.DataFrame(lineage).to_csv(source, index=False)
                manifest = root / "release.json"
                for status, frozen, label in [("ACCEPTED", True, "Accepted"),
                                              ("PROVISIONAL_NOT_ACCEPTED", False, "Provisional")]:
                    with self.subTest(status=status):
                        manifest.write_text(json.dumps({"status": status, "dataset_frozen": frozen,
                            "dataset_version": "test-panel-v1",
                            "output_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                              for p in (panel, source)}}))
                        figures = []
                        def capture(figure, *args, **kwargs):
                            figures.append(([ax.get_title() for ax in figure.axes],
                                            [text.get_text() for text in figure.texts], kwargs.get("metadata")))
                        with patch.object(v.plt.Figure, "savefig", autospec=True, side_effect=capture):
                            v.create_visualizations(root, Path("outputs/figures"), panel_path=panel,
                                                    lineage_path=source, manifest_path=manifest)
                        self.assertEqual(len(figures), 16)  # Eight charts, PNG and SVG.
                        for titles, captions, metadata in figures:
                            self.assertTrue(any(label in title for title in titles), titles)
                            joined = " ".join(captions)
                            self.assertIn("ACCEPTED" if frozen else "PROVISIONAL", joined)
                            if frozen:
                                self.assertNotIn("input not accepted or frozen", joined)
                                self.assertIn("test-panel-v1", joined)
                            if metadata:
                                self.assertIn(label, metadata["Title"])
                                self.assertIn("ACCEPTED" if frozen else "PROVISIONAL", metadata["Description"])
                        summaries = [
                            Path("outputs/tables/provisional_adoption_distribution_summary.csv"),
                            Path("outputs/tables/provisional_industry_comparison.csv"),
                            Path("outputs/tables/provisional_geography_comparison.csv"),
                            Path("outputs/tables/provisional_quality_composition.csv"),
                            *[Path(f"outputs/tables/provisional_highest_segments_{year}.csv") for year in (2024, 2025)],
                        ]
                        for path in summaries:
                            frame = pd.read_csv(path)
                            self.assertTrue(frame["dataset_status"].eq(status).all(), str(path))
                            self.assertTrue(frame["dataset_frozen"].eq(frozen).all(), str(path))
                            self.assertTrue(frame["dataset_version"].eq("test-panel-v1").all(), str(path))
                        export = pd.read_csv("outputs/tables/tableau_actual_use_provisional.csv")
                        self.assertTrue(export["dataset_status"].eq(status).all())
                        self.assertTrue(export["dataset_frozen"].eq(frozen).all())
            finally:
                os.chdir(original_directory)


class CanonicalWorkflowTests(unittest.TestCase):
    def make_canonical(self):
        root = Path("data/processed")
        root.mkdir(parents=True)
        panel, lineage = [], []
        for year in (2024, 2025):
            for geo in range(13):
                for industry in range(16):
                    key = dict(GEO=f"{geo:02d}", NAICS=str(industry), Year=year)
                    panel.append(dict(key, actual_use_pct=(geo * 16 + industry) / 3,
                        actual_quality="A", actual_value_state="numeric", source_row_present=True))
                    lineage.append(dict(key, original_geography=f"Region {geo}",
                        original_industry=f"Industry {industry}", original_status="A", source_unit="Percent",
                        source_table_id="33100825" if year == 2024 else "33101004"))
        paths = [root / "cleaned_analytical_dataset.csv", root / "cleaned_analytical_dataset_lineage.csv"]
        for frame, path in zip((panel, lineage), paths):
            pd.DataFrame(frame).to_csv(path, index=False)
        (root / "cleaned_analytical_dataset_manifest.json").write_text(json.dumps({
            "status": "ACCEPTED", "dataset_frozen": True, "dataset_version": "test-panel-v1",
            "output_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}))

    def test_default_loader_uses_canonical_without_interim_fallback(self):
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                self.make_canonical()
                data = v.load_panel()
                self.assertEqual(len(data), 416)
                self.assertEqual(data.attrs["release"]["status"], "ACCEPTED")
                Path("data/processed/cleaned_analytical_dataset_manifest.json").unlink()
                with self.assertRaises(FileNotFoundError):
                    v.load_panel()
            finally:
                os.chdir(previous)

    def test_custom_output_contains_all_q2_tables_and_no_default_writes(self):
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                self.make_canonical()
                with patch.object(v.plt.Figure, "savefig"):
                    v.create_visualizations(output=Path("review/charts"))
                expected = ["provisional_adoption_distribution_summary.csv",
                            "provisional_industry_comparison.csv", "provisional_geography_comparison.csv",
                            "provisional_quality_composition.csv", "provisional_highest_segments_2024.csv",
                            "provisional_highest_segments_2025.csv", "tableau_actual_use_provisional.csv"]
                for name in expected:
                    self.assertTrue((Path("review/charts") / name).is_file(), name)
                self.assertFalse(Path("outputs").exists())
                with patch.object(v.plt.Figure, "savefig"):
                    v.create_visualizations(output=Path("review/figures"), table_directory=Path("review/tables"))
                for name in expected:
                    self.assertTrue((Path("review/tables") / name).is_file(), name)
                self.assertFalse(Path("outputs").exists())
            finally:
                os.chdir(previous)

    def test_combined_preserves_panel_national_and_q3_release_scopes(self):
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                self.make_canonical()
                raw = Path("data/raw")
                raw.mkdir()
                for year, table in [(2024, "33100825"), (2025, "33101004")]:
                    pd.DataFrame([dict(REF_DATE=year, GEO="Canada", **{
                        "Business characteristics": v.ALL_INDUSTRIES,
                        "Use of artificial intelligence": "Yes, business used AI for producing goods or delivering services over the last 12 months",
                        "VALUE": 6.1 if year == 2024 else 12.2, "STATUS": "A", "UOM": "Percent", "SCALAR_FACTOR": "units"
                    })]).to_csv(raw / f"{table}.csv", index=False)
                def q3_loader(raw_directory, family):
                    return pd.DataFrame([dict(family=family, population=f"{family} population", GEO="Canada",
                        Year=2025, survey_cycle="Q3", response="test", original_response="test",
                        published_estimate_pct=10., primary_estimate_pct=10., quality="A",
                        primary_eligible=True, sensitivity_eligible=True, geography_scope="National context",
                        industry_scope="All industries", source_table_id="test", source_url="test",
                        dataset_status="PROVISIONAL_NOT_ACCEPTED", dataset_frozen=False,
                        **{"Business characteristics": v.ALL_INDUSTRIES, "UOM": "Percent"})])
                with patch.object(v, "load_week4_data", side_effect=q3_loader):
                    actual = v.export_combined_dashboard(output=Path("review/combined.csv"))
                panel = actual[actual["family"].eq("actual") & actual["geography_scope"].eq("Province/Territory")]
                national = actual[actual["family"].eq("actual") & actual["geography_scope"].eq("National context")]
                q3 = actual[actual["survey_cycle"].eq("Q3")]
                self.assertEqual(len(panel), 416)
                self.assertTrue(panel["dataset_status"].eq("ACCEPTED").all())
                self.assertTrue(panel["dataset_frozen"].all())
                self.assertEqual(len(national), 2)
                self.assertTrue(national["dataset_status"].eq("PUBLISHED_CONTEXT_NOT_FROZEN").all())
                self.assertFalse(national["dataset_frozen"].any())
                self.assertEqual(len(q3), 3)
                self.assertTrue(q3["dataset_status"].eq("PROVISIONAL_NOT_ACCEPTED").all())
                self.assertFalse(q3["dataset_frozen"].any())
                self.assertFalse(Path("outputs").exists())
            finally:
                os.chdir(previous)


class ReleaseManifestTests(unittest.TestCase):
    def test_explicit_canonical_paths_and_recorded_status(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            panel, lineage = root / "cleaned.csv", root / "lineage.csv"
            panel.write_bytes(b"panel\n")
            lineage.write_bytes(b"lineage\n")
            manifest = root / "release.json"
            manifest.write_text(json.dumps({"status": "ACCEPTED", "dataset_frozen": True,
                "output_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in (panel, lineage)}}))
            contents, release = v.read_panel_release(root, panel, lineage, manifest)
            self.assertEqual(contents, [b"panel\n", b"lineage\n"])
            self.assertTrue(release["dataset_frozen"])
            self.assertEqual(release["status"], "ACCEPTED")
            original_manifest = manifest.read_text()
            for status, frozen in [("REJECTED", True), ("REJECTED", False),
                                   ("UNKNOWN", True), ("ACCEPTED", False)]:
                invalid = json.loads(original_manifest)
                invalid.update(status=status, dataset_frozen=frozen)
                manifest.write_text(json.dumps(invalid))
                with self.assertRaisesRegex(ValueError, "release state"):
                    v.read_panel_release(root, panel, lineage, manifest)
            manifest.write_text(original_manifest)
            panel.write_bytes(b"changed\n")
            with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                v.read_panel_release(root, panel, lineage, manifest)

    def test_provisional_crlf_and_frozen_exact_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [root / "development_panel.csv", root / "source_lineage.csv"]
            for path in paths:
                path.write_bytes(b"example\r\n")
            manifest = {"status": "PROVISIONAL_NOT_ACCEPTED", "dataset_frozen": False,
                "output_sha256": {p.name: hashlib.sha256(b"example\n").hexdigest() for p in paths}}
            target = root / "manifest.json"
            target.write_text(json.dumps(manifest))
            _, release = v.read_panel_release(root)
            self.assertFalse(release["dataset_frozen"])
            manifest.update(status="ACCEPTED", dataset_frozen=True)
            target.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                v.read_panel_release(root)

    def test_missing_or_contradictory_manifest_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(FileNotFoundError):
                v.read_panel_release(root)
            (root / "manifest.json").write_text(json.dumps({
                "status": "PROVISIONAL_NOT_ACCEPTED", "dataset_frozen": True}))
            with self.assertRaisesRegex(ValueError, "contradicts"):
                v.read_panel_release(root)

if __name__ == "__main__":
    unittest.main()