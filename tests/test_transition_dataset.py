"""Week 2 integrity checks. Real sources are optional and supplied explicitly."""
import copy
import csv
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "src/transition_dataset.py"
spec = importlib.util.spec_from_file_location("transition_dataset_under_test", MODULE_PATH)
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)


def source_fixture(year="2024"):
    return [{"REF_DATE": year, "GEO": name, "DGUID": "2021A0002" + g,
             "Business characteristics": f"Industry {i} [{i}]", t.MEASURE: t.YES_RESPONSE,
             "UOM": "Percent", "SCALAR_FACTOR": "units", "SCALAR_ID": "0",
             "VALUE": "0.0", "STATUS": "A", "COORDINATE": f"{g}.{i}.1"}
            for g, name in t.GEOGRAPHIES.items() for i in t.INDUSTRIES]


class IntegrityTests(unittest.TestCase):
    def test_zero_remains_observed_and_eligible(self):
        source = source_fixture()
        before = copy.deepcopy(source)
        p = t.extract_actual_records(source, "2024", "33100825")
        q = t.extract_actual_records(source_fixture("2025"), "2025", "33101004")
        rows = t.build_eligibility(p, q)
        self.assertEqual(len(rows), 208)
        self.assertTrue(all(r["eligible_primary"] for r in rows))
        self.assertTrue(all(r["predictor_numeric_available"] for r in rows))
        self.assertEqual(source, before)

    def test_missing_is_not_zero_and_e_is_sensitivity_only(self):
        p = t.extract_actual_records(source_fixture(), "2024", "33100825")
        source = source_fixture("2025")
        source[0].update(VALUE="", STATUS="F")
        source[1].update(VALUE="20", STATUS="E")
        q = t.extract_actual_records(source, "2025", "33101004")
        rows = t.build_eligibility(p, q)
        self.assertFalse(rows[0]["eligible_primary"])
        self.assertFalse(rows[0]["eligible_sensitivity"])
        self.assertFalse(rows[0]["target_numeric_available"])
        self.assertEqual(rows[0]["exclusion_reason"], "target_only_ineligible")
        self.assertFalse(rows[1]["eligible_primary"])
        self.assertTrue(rows[1]["eligible_sensitivity"])

    def test_duplicate_source_key_rejected(self):
        source = source_fixture()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            t.extract_actual_records(source + [source[0]], "2024", "33100825")

    def test_absent_source_key_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing=1"):
            t.extract_actual_records(source_fixture()[1:], "2024", "33100825")

    def test_quality_without_numeric_rate_rejected(self):
        for value, flag in (("", "A"), ("3", "F"), ("nan", "A"), ("101", "A")):
            with self.subTest(value=value, flag=flag), self.assertRaises(ValueError):
                t._classify(value, flag)

    def test_wrong_year_rejected(self):
        source = source_fixture()
        source[0]["REF_DATE"] = "2026"
        with self.assertRaisesRegex(ValueError, "reference year"):
            t.extract_actual_records(source, "2024", "33100825")

    def test_2026_request_rejected_before_loader_call(self):
        audit = Mock()
        with self.assertRaises(ValueError):
            t.load_actual_year("2026", source_root="unused", audit=audit, registry={})
        audit.load_table.assert_not_called()

    def test_changed_industry_label_requires_review(self):
        p = t.extract_actual_records(source_fixture(), "2024", "33100825")
        q = t.extract_actual_records(source_fixture("2025"), "2025", "33101004")
        q["10", "11"]["industry"] = "Changed classification label"
        with self.assertRaisesRegex(ValueError, "changed industry labels"):
            t.build_eligibility(p, q)


@unittest.skipUnless(os.environ.get("DAMO_SOURCE_ROOT") and os.environ.get("DAMO_AUDIT_SRC"),
                     "Set explicit pre-2026 source and shared-loader paths for the real-data check")
class SourceIntegrationTests(unittest.TestCase):
    def test_real_sources_counts_file_boundary_and_repeatability(self):
        source_root = Path(os.environ["DAMO_SOURCE_ROOT"]).resolve()
        audit = t._load_audit_module(os.environ["DAMO_AUDIT_SRC"])
        original_read = Path.read_bytes
        source_reads = []

        def checked_read(path):
            if path.resolve().is_relative_to(source_root) and path.suffix == ".csv":
                self.assertIn(path.name, ("33100825.csv", "33101004.csv"))
                source_reads.append(path.name)
            return original_read(path)

        with tempfile.TemporaryDirectory() as d:
            output = Path(d)
            with patch.object(t, "_load_audit_module", return_value=audit), \
                    patch.object(audit, "load_table", wraps=audit.load_table) as loader, \
                    patch.object(Path, "read_bytes", checked_read):
                t.build_transition_eligibility(source_root=source_root, tables_dir=output)
            self.assertEqual([c.args[0] for c in loader.call_args_list], ["33100825", "33101004"])
            self.assertEqual(source_reads, ["33100825.csv", "33101004.csv"])
            with (output / "transition_eligibility_preliminary.csv").open(newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual((len(rows), len({r["transition_id"] for r in rows})), (208, 208))
            self.assertEqual(sum(r["eligible_primary"] == "True" for r in rows), 156)
            self.assertEqual(sum(r["eligible_sensitivity"] == "True" for r in rows), 193)
            self.assertEqual({r["target_year"] for r in rows}, {"2025"})
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            t.build_transition_eligibility(source_root=source_root, tables_dir=output,
                                           audit_src_dir=os.environ["DAMO_AUDIT_SRC"])
            self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})
            manifest = json.loads((output / "transition_eligibility_manifest.json").read_text())
            self.assertEqual(manifest["counts"], {"candidates": 208, "primary": 156, "sensitivity": 193})


if __name__ == "__main__":
    unittest.main()
