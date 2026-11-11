"""Synthetic cases test behavior; integration tests use unchanged local sources."""
import csv
import json
import os
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from src import coverage_matrix as c


def fixture(value="0.0", flag="A"):
    return {"VALUE": value, "STATUS": flag, "COORDINATE": "2.2.1", "DGUID": "2021A000210",
            "REF_DATE": "2024", "GEO": c.GEOGRAPHIES["10"],
            "Business characteristics": f'{c.INDUSTRIES["11"]} [11]',
            c.MEASURE: c.RESPONSE, "UOM": "Percent", "SCALAR_FACTOR": "units"}


# Independent plotting expectations: do not reuse implementation class/color mappings.
GEOGRAPHY_ORDER = ("10", "11", "12", "13", "24", "35", "46", "47", "48", "59", "60", "61", "62")
INDUSTRY_ORDER = ("11", "21", "23", "31-33", "41", "44-45", "48-49", "51", "52", "53", "54", "56", "62", "71", "72", "81")
SVG_CLASSES = {
    "quality_A_D": ("#b9dfce", "AD", "A-D: primary + sensitivity"),
    "quality_E": ("#f5d68a", "E", "E: sensitivity only"),
    "unreliable_F": ("#deb7c7", "F", "F: too unreliable to publish"),
    "unavailable": ("#d6dde4", "..", "..: unavailable"),
    "structurally_absent": ("#ffffff", "X", "X: source row absent"),
}


def assert_svg_matches_rows(test, svg, rows):
    """Check each key's geometry, source category, text, color and tooltip."""
    ns = "{http://www.w3.org/2000/svg}"
    root = ET.fromstring(svg)
    test.assertEqual(root.attrib["role"], "img")
    for identifier in root.attrib["aria-labelledby"].split():
        test.assertTrue(any(e.attrib.get("id") == identifier and e.text for e in root.iter()))
    rects = [r for r in root.iter(ns + "rect") if r.find(ns + "title") is not None]
    positions = {(int(r.attrib["x"]), int(r.attrib["y"])): r for r in rects}
    test.assertEqual(len(rects), 624)
    test.assertEqual(len(positions), 624)
    texts = {(int(t.attrib["x"]), int(t.attrib["y"])): t.text for t in root.iter(ns + "text")}
    for row in rows:
        year = int(row["survey_year"])
        geo, industry = row["geography_code"], row["industry_code"]
        yi, gi, ii = (2024, 2025, 2026).index(year), GEOGRAPHY_ORDER.index(geo), INDUSTRY_ORDER.index(industry)
        left = 232 + yi * 458
        x, y = left + ii * 27, 106 + gi * 28
        flag = row["source_quality_flag"]
        present = row["source_row_present"] in (True, "True")
        category = ("structurally_absent" if not present else "quality_A_D" if flag in ("A", "B", "C", "D")
                    else {"E": "quality_E", "F": "unreliable_F", "..": "unavailable"}[flag])
        test.assertEqual(row["coverage_class"], category)
        color, code, label = SVG_CLASSES[category]
        rect = positions[(x, y)]
        test.assertEqual(rect.attrib["fill"], color)
        test.assertEqual(texts[(x + 12, y + 17)], code)
        test.assertEqual(rect.find(ns + "title").text,
                         f"{row['geography']} / {row['industry']} / Q2 {year}: {label}")
        test.assertEqual(texts[(218, 123 + gi * 28)], row["geography"])
        test.assertEqual(texts[(x + 12, 99)], industry)
        test.assertEqual(texts[(left + 208, 78)], f"Q2 {year} (208 candidate keys)")
    test.assertEqual(len(rows), 624)


def mixed_matrix():
    observations = {}
    for key, value, flag in [(("10", "11", 2024), "0.0", "A"),
                             (("35", "54", 2025), "12.3", "D"),
                             (("62", "81", 2026), "8.1", "E"),
                             (("24", "31-33", 2025), "", "F"),
                             (("60", "21", 2024), "", ".."),
                             (("59", "44-45", 2026), "2.5", "B")]:
        row = fixture(value, flag)
        row.update({"GEO": c.GEOGRAPHIES[key[0]], "REF_DATE": str(key[2]),
                    "Business characteristics": f"{c.INDUSTRIES[key[1]]} [{key[1]}]"})
        observations[key] = row
    return c.construct_matrix(observations)


class ClassificationTests(unittest.TestCase):
    def test_valid_zero_retained_and_not_missing(self):
        for flag in "ABCD":
            self.assertEqual(c.classify("0.0", flag), ("quality_A_D", True, True, True, ""))

    def test_E_available_only_for_sensitivity(self):
        self.assertEqual(c.classify("0", "E")[:4], ("quality_E", True, False, True))

    def test_F_is_unreliability_not_confidentiality(self):
        self.assertEqual(c.classify("", "F"), ("unreliable_F", False, False, False, "too_unreliable_to_publish"))

    def test_unavailable_is_distinct_from_absent(self):
        self.assertEqual(c.classify("", "..")[0], "unavailable")
        self.assertEqual(c.classify("", "", False)[0], "structurally_absent")

    def test_absent_row_cannot_contain_evidence(self):
        with self.assertRaises(ValueError):
            c.classify("1", "A", False)

    def test_invalid_or_unexpected_source_evidence_fails(self):
        for value, flag in [("", "A"), ("1", "F"), ("1", ".."), ("1", "x"), ("1", ""),
                            ("NaN", "A"), ("Infinity", "A"), ("-0.1", "A"), ("100.1", "A"), ("bad", "A")]:
            with self.subTest(value=value, flag=flag), self.assertRaises(ValueError):
                c.classify(value, flag)


class GridTests(unittest.TestCase):
    def test_complete_grid_and_structural_absence_without_fabrication(self):
        rows = c.construct_matrix({("10", "11", 2024): fixture()})
        self.assertEqual(len(rows), 624)
        self.assertEqual(sum(r["source_row_present"] for r in rows), 1)
        self.assertEqual(sum(r["coverage_class"] == "structurally_absent" for r in rows), 623)
        absent = next(r for r in rows if not r["source_row_present"])
        self.assertEqual(absent["published_value_percent"], "")
        self.assertEqual(absent["source_quality_flag"], "")

    def test_duplicate_source_key_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            c.select_observations([fixture(), fixture()], 2024)

    def test_wrong_year_and_units_rejected(self):
        for field, value in [("REF_DATE", "2025"), ("UOM", "Number"), ("SCALAR_FACTOR", "millions")]:
            row = fixture()
            row[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                c.select_observations([row], 2024)

    def test_national_totals_marginal_categories_and_other_responses_excluded(self):
        rows = [fixture() for _ in range(4)]
        rows[1]["GEO"] = "Canada"
        rows[2]["Business characteristics"] = "1 to 4 employees"
        rows[3][c.MEASURE] = "Type of AI application used, machine learning"
        self.assertEqual(len(c.select_observations(rows, 2024)), 1)

    def test_observation_outside_universe_rejected(self):
        with self.assertRaises(ValueError):
            c.construct_matrix({("99", "11", 2024): fixture()})

    def test_modified_value_or_classification_detected(self):
        observations = {("10", "11", 2024): fixture()}
        for field, value in [("published_value_percent", "5"), ("numeric_available", False)]:
            rows = c.construct_matrix(observations)
            rows[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                c.reconcile(rows, observations, strict_snapshot=False)

    def test_missing_source_row_explicit_but_snapshot_must_fail(self):
        rows = c.construct_matrix({})
        self.assertTrue(c.reconcile(rows, {}, strict_snapshot=False)["validation_passed"])
        with self.assertRaisesRegex(ValueError, "snapshot"):
            c.reconcile(rows, {})

    def test_heatmap_has_624_cells_and_denominator_notes(self):
        svg = c.heatmap_svg(c.construct_matrix({}))
        root = ET.fromstring(svg)
        self.assertEqual(len(root.findall('.//{http://www.w3.org/2000/svg}rect')), 630)
        for text in ["624", "208", "not calendar-year", "predictive temporal-transition", "X: source row absent"]:
            self.assertIn(text, svg)

    def test_mixed_heatmap_semantics_at_geography_industry_year_positions(self):
        rows = mixed_matrix()
        self.assertEqual({r["coverage_class"] for r in rows}, set(SVG_CLASSES))
        assert_svg_matches_rows(self, c.heatmap_svg(rows), rows)

    def test_semantic_checks_detect_wrong_position_color_label_and_tooltip(self):
        rows = mixed_matrix()
        original = c.heatmap_svg(rows)
        for attribute, value in [("x", "233"), ("fill", "#ffffff")]:
            root = ET.fromstring(original)
            first = next(r for r in root.iter("{http://www.w3.org/2000/svg}rect")
                         if r.find("{http://www.w3.org/2000/svg}title") is not None)
            first.set(attribute, value)
            with self.subTest(attribute=attribute), self.assertRaises((AssertionError, KeyError)):
                assert_svg_matches_rows(self, ET.tostring(root, encoding="unicode"), rows)
        for altered in [original.replace(">AD</text>", ">E</text>", 1),
                        original.replace("Q2 2024: A-D: primary + sensitivity", "Q2 2025: A-D: primary + sensitivity", 1)]:
            with self.assertRaises(AssertionError):
                assert_svg_matches_rows(self, altered, rows)

    def test_metadata_membership_drift_rejected(self):
        with self.assertRaisesRegex(ValueError, "geography"):
            c.metadata_dimensions('header\n"second quarter of 2024"\n', 2024)

    def test_raw_directory_cannot_be_output_target(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "outside raw"):
                c.build(directory, Path(directory) / "generated")


@unittest.skipUnless(os.environ.get("CAPSTONE_SOURCE_ROOT"), "Set CAPSTONE_SOURCE_ROOT for source integration checks")
class SourceIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source_root = Path(os.environ["CAPSTONE_SOURCE_ROOT"])
        cls.observations, cls.manifest = c.load_sources(cls.source_root)
        cls.matrix = c.construct_matrix(cls.observations)

    def test_original_snapshot_totals_and_zeros(self):
        report = c.reconcile(self.matrix, self.observations)
        self.assertEqual((report["candidate_keys"], report["primary_retained"], report["numeric_available"],
                          report["published_zeros"]), (624, 527, 592, 113))
        self.assertEqual(sum(r["retained_sensitivity_single_year"] for r in self.matrix), 592)
        self.assertEqual(sum(not r["retained_primary_single_year"] for r in self.matrix), 97)

    def test_delivered_csv_and_svg_semantically_match_original_sources(self):
        output = Path(c.__file__).resolve().parent.parent / "outputs" / "tables"
        with (output / "coverage_matrix.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(rows, [{k: str(v) for k, v in r.items()} for r in self.matrix])
        assert_svg_matches_rows(self, (output.parent / "figures" / "coverage_heatmap.svg").read_text(encoding="utf-8"), rows)

    def test_export_round_trip_and_deterministic_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            outputs = [Path(temporary) / "first", Path(temporary) / "second"]
            for output in outputs:
                c.build(self.source_root, output)
            for name in ["coverage_matrix.csv", "coverage_heatmap.svg", "coverage_reconciliation.json", "coverage_manifest.json"]:
                self.assertEqual((outputs[0] / name).read_bytes(), (outputs[1] / name).read_bytes())
            with (outputs[0] / "coverage_matrix.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(sum(r["published_value_percent"] == "" for r in rows), 32)
            self.assertEqual(sum(r["numeric_available"] == "True" and float(r["published_value_percent"]) == 0 for r in rows), 113)
            assert_svg_matches_rows(self, (outputs[0] / "coverage_heatmap.svg").read_text(encoding="utf-8"), rows)
            for source in self.manifest["inputs"]:
                self.assertEqual(c.sha256(self.source_root / source["relative_path"]), source["sha256"])

    def test_changed_input_hash_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            folder, table = c.SOURCES[2024]
            (destination / folder).mkdir()
            changed = destination / folder / f"{table}.csv"
            changed.write_text("altered source fixture", encoding="utf-8")
            with (destination / "Inventario.csv").open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=["Dataset", "Archivo", "Bytes", "SHA256", "Fuente"])
                writer.writeheader()
                writer.writerow({"Dataset": folder, "Archivo": changed.name,
                                 "Bytes": changed.stat().st_size, "SHA256": "0" * 64, "Fuente": "fixture"})
            with self.assertRaisesRegex(ValueError, "Approved input SHA-256 mismatch"):
                c.load_sources(destination)

    def test_changed_estimate_with_updated_inventory_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            approved = json.loads(c.APPROVED_INPUT_MANIFEST.read_text(encoding="utf-8"))
            for entry in approved["inputs"]:
                target = destination / entry["relative_path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.source_root / entry["relative_path"], target)
            folder, table = c.SOURCES[2024]
            changed = destination / folder / f"{table}.csv"
            with changed.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                fields, rows = reader.fieldnames, list(reader)
            selected = c.select_observations(rows, 2024)
            row = next(r for r in selected.values() if r["VALUE"] and 1 < Decimal(r["VALUE"]) < 99)
            old = row["VALUE"]
            row["VALUE"] = str(Decimal(old) + Decimal("0.1"))
            with changed.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            inventory_path = destination / "Inventario.csv"
            with inventory_path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                inventory_fields, inventory = reader.fieldnames, list(reader)
            entry = next(r for r in inventory if r["Dataset"] == folder and r["Archivo"] == changed.name)
            entry.update({"SHA256": c.sha256(changed), "Bytes": str(changed.stat().st_size)})
            with inventory_path.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=inventory_fields)
                writer.writeheader()
                writer.writerows(inventory)
            self.assertEqual(entry["SHA256"], c.sha256(changed))
            # The revised estimate passes the former count-based controls: only the pinned hash catches it.
            revised = dict(self.observations)
            revised.update(c.select_observations(rows, 2024))
            self.assertEqual(c.reconcile(c.construct_matrix(revised), revised)["published_zeros"], 113)
            with patch.object(c, "metadata_dimensions", side_effect=AssertionError("Parsing must not begin")):
                with self.assertRaisesRegex(ValueError, "Approved input SHA-256 mismatch: .*33100825.csv"):
                    c.load_sources(destination)

    def test_modified_inventory_alone_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            approved = json.loads(c.APPROVED_INPUT_MANIFEST.read_text(encoding="utf-8"))
            for entry in approved["inputs"]:
                target = destination / entry["relative_path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.source_root / entry["relative_path"], target)
            with (destination / "Inventario.csv").open("ab") as stream:
                stream.write(b"\n")
            with self.assertRaisesRegex(ValueError, "Approved input SHA-256 mismatch: Inventario.csv"):
                c.load_sources(destination)


class OrganizedOutputTests(unittest.TestCase):
    def test_default_layout_and_manifest_resolve_to_written_files(self):
        rows = c.construct_matrix({("10", "11", 2024): fixture()})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(c, "__file__", str(root / "src/coverage_matrix.py")):
                c.write_outputs(rows, {}, {})
            manifest_path = root / "outputs/validation/q2_coverage_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["outputs_sha256"]), 2)
            for name, digest in manifest["outputs_sha256"].items():
                self.assertEqual(c.sha256(manifest_path.parent / name), digest)
            self.assertTrue((root / "outputs/tables/coverage_matrix.csv").is_file())
            self.assertTrue((root / "outputs/figures/coverage_heatmap.svg").is_file())
            self.assertTrue((root / "outputs/validation/q2_coverage_reconciliation.json").is_file())
            self.assertFalse((root / "outputs/coverage").exists())

    def test_explicit_output_dir_keeps_a_resolvable_bundle(self):
        rows = c.construct_matrix({("10", "11", 2024): fixture()})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            c.write_outputs(rows, {}, {}, root)
            manifest = json.loads((root / "coverage_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(set(manifest["outputs_sha256"]), {"coverage_matrix.csv", "coverage_heatmap.svg"})
            for name, digest in manifest["outputs_sha256"].items():
                self.assertEqual(c.sha256(root / name), digest)


if __name__ == "__main__":
    unittest.main()
