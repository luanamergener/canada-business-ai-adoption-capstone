"""W1-02 tests. Actual held-out target magnitudes are never printed in assertions."""
import copy
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import core_model_data as model
from src import core_transitions as core


def record(year, value="0.0", flag="A", geo="10", industry="11"):
    return {"geography_code": geo, "industry_code": industry, "survey_year": year,
            "value": value, "status": flag, "source_table": core.coverage.SOURCES[year][1],
            "source_coordinate": "2.2.1", "source_dguid": "synthetic-geography"}


class TransitionTests(unittest.TestCase):
    def test_audit_metadata_mutations_and_duplicate_composite_keys_rejected(self):
        rows = [record(y) for y in (2024, 2025, 2026)]
        for field, value in (("geography_code", "62"), ("industry_code", "21"),
                             ("predictor_year", "2025"), ("target_year", "2026")):
            bundle = core.make_transitions(rows)
            bundle["audit"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                core.validate_transitions(bundle, rows, strict_snapshot=False)
        bundle = core.make_transitions(rows)
        for field in ("geography_code", "industry_code", "predictor_year", "target_year"):
            bundle["audit"][0][field] = bundle["audit"][1][field]
        with self.assertRaisesRegex(ValueError, "Duplicate audit composite key"):
            core.validate_transitions(bundle, rows, strict_snapshot=False)

    def test_audit_permutations_with_unique_composite_keys_still_reject_bad_ids(self):
        rows = [record(y) for y in (2024, 2025, 2026)]
        # Swap metadata between rows while leaving IDs/locators intact: counts and uniqueness still match.
        for field in ("geography_code", "industry_code", "predictor_year", "target_year"):
            bundle = core.make_transitions(rows)
            other = {"geography_code": 16, "industry_code": 1, "predictor_year": 208, "target_year": 208}[field]
            bundle["audit"][0][field], bundle["audit"][other][field] = bundle["audit"][other][field], bundle["audit"][0][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                core.validate_transitions(bundle, rows, strict_snapshot=False)

    def test_dependency_drift_requires_explicit_review(self):
        with patch.object(core.coverage, "sha256", return_value="0" * 64):
            with self.assertRaisesRegex(ValueError, "dependency changed"):
                core.dependency_record()

    def test_zero_endpoints_preserved_and_missing_not_zero(self):
        rows = [record(y) for y in (2024, 2025, 2026)]
        bundle = core.make_transitions(rows)
        core.validate_transitions(bundle, rows, strict_snapshot=False)
        self.assertEqual(bundle["development"][0]["prior_q2_adoption_percent"], "0.0")
        self.assertEqual(bundle["development"][0]["next_q2_adoption_percent"], "0.0")
        self.assertEqual(bundle["restricted_labels"][0]["target_q2_adoption_percent"], "0.0")
        self.assertEqual(len(bundle["audit"]), 416)
        self.assertEqual(sum(r["target_row_present"] for r in bundle["audit"]), 2)

    def test_duplicate_source_keys_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate source"):
            core.make_transitions([record(2024), record(2024)])

    def test_missing_fields_bad_flags_values_and_identifiers_rejected(self):
        for field, value in (("status", "x"), ("value", ""), ("value", "NaN"), ("value", "-1"),
                             ("source_table", "wrong"), ("source_dguid", ""), ("survey_year", 2023)):
            row = record(2024)
            row[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                core.make_transitions([row])
        row = record(2024)
        del row["value"]
        with self.assertRaisesRegex(ValueError, "missing source"):
            core.make_transitions([row])

    def test_invalid_transition_order_direction_and_lag_rejected(self):
        for pairs in (((2025, 2024), (2025, 2026)), ((2024, 2026),), ((2025, 2026), (2024, 2025))):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                core.make_transitions([], pairs=pairs)

    def test_E_is_sensitivity_only_F_and_unavailable_excluded(self):
        for flag, value, sensitivity in (("E", "3.0", True), ("F", "", False), ("..", "", False)):
            rows = [record(2024), record(2025, value, flag), record(2026)]
            bundle = core.make_transitions(rows)
            report = core.validate_transitions(bundle, rows, strict_snapshot=False)
            self.assertEqual(bundle["development"], [])
            self.assertEqual(bundle["temporal_test_features"], [])
            relevant = [r for r in bundle["audit"] if r["geography_code"] == "10" and r["industry_code"] == "11"]
            self.assertEqual([r["eligible_sensitivity"] for r in relevant], [sensitivity, sensitivity])
            self.assertEqual(report["counts"]["2024->2025"]["exclusion_reasons"]["target_only_ineligible"], 1)

    def test_heldout_magnitudes_cannot_change_development_or_features(self):
        original = [record(2024, "0.0"), record(2025, "2.0"), record(2026, "3.0")]
        changed = copy.deepcopy(original)
        changed[-1]["value"] = "99.9"
        a, b = core.make_transitions(original), core.make_transitions(changed)
        for name in ("development", "temporal_test_features", "audit"):
            self.assertEqual(a[name], b[name])
        self.assertNotEqual(a["restricted_labels"], b["restricted_labels"])
        self.assertEqual(model.feature_matrix(a["temporal_test_features"]), model.feature_matrix(b["temporal_test_features"]))

    def test_heldout_record_order_cannot_change_outputs(self):
        rows = [record(y, "2.0") for y in (2024, 2025, 2026)]
        self.assertEqual(core.make_transitions(rows), core.make_transitions(list(reversed(rows))))

    def test_tampered_eligibility_duplicate_transition_and_values_rejected(self):
        rows = [record(y) for y in (2024, 2025, 2026)]
        for edit in ("audit", "duplicate", "zero"):
            bundle = core.make_transitions(rows)
            if edit == "audit":
                bundle["audit"][0]["eligible_primary"] = False
            elif edit == "duplicate":
                bundle["development"].append(dict(bundle["development"][0]))
            else:
                bundle["development"][0]["prior_q2_adoption_percent"] = "1.0"
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                core.validate_transitions(bundle, rows, strict_snapshot=False)

    def test_feature_schema_rejects_2026_target_or_change(self):
        row = core.make_transitions([record(2025), record(2026)])["temporal_test_features"][0]
        for field in ("target_q2_adoption_percent", "next_q2_adoption_percent", "adoption_change"):
            changed = {**row, field: "3.0"}
            with self.subTest(field=field), self.assertRaises(ValueError):
                model.validate_rows([changed], model.TEST_FIELDS, (2025, 2026))
        self.assertEqual(set(model.feature_matrix([row])[0]), {"geography_code", "industry_code", "prior_q2_adoption_percent"})

    def test_model_selection_gate_blocks_before_any_file_read(self):
        with patch.object(Path, "open", side_effect=AssertionError("No file should be opened")):
            with self.assertRaisesRegex(PermissionError, "isolated runtime"):
                model.load_model_package("unused", for_model_selection=True)

    def test_restricted_outputs_cannot_be_under_git_raw_or_public_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw, output = root / "raw", root / "public"
            for restricted in (core.REPO_ROOT / "restricted", raw / "restricted", output / "labels"):
                with self.subTest(path=str(restricted)), self.assertRaises(ValueError):
                    core.validate_destinations(raw, output, restricted)

    def test_model_loader_rejects_extra_files_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "coverage_matrix.csv").write_text("forbidden", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "allowlisted"):
                model.load_model_package(root)
            with patch.object(Path, "is_symlink", return_value=True):
                with self.assertRaisesRegex(ValueError, "dedicated"):
                    model.load_model_package(root)


@unittest.skipUnless(os.environ.get("CAPSTONE_SOURCE_ROOT"), "Set CAPSTONE_SOURCE_ROOT for trusted source integration tests")
class CoreIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(os.environ["CAPSTONE_SOURCE_ROOT"])
        cls.rows, cls.provenance = core.source_records(cls.source)
        cls.bundle = core.make_transitions(cls.rows)

    def test_exact_counts_exclusions_and_independent_joins(self):
        report = core.validate_transitions(self.bundle, self.rows)
        for pair, count, excluded, reasons in (("2024->2025", 156, 52, {"predictor_only_ineligible": 11, "target_only_ineligible": 38, "both_ineligible": 3}),
                                               ("2025->2026", 146, 62, {"predictor_only_ineligible": 20, "target_only_ineligible": 21, "both_ineligible": 21})):
            self.assertEqual(report["counts"][pair]["retained_primary"], count)
            self.assertEqual(report["counts"][pair]["excluded_primary"], excluded)
            self.assertEqual(report["counts"][pair]["exclusion_reasons"], reasons)
            self.assertEqual(report["counts"][pair]["retained_missing_outcomes"], 0)
        self.assertFalse(report["model_selection_access_verified"])

    def test_delivered_model_package_audit_and_provenance(self):
        output = core.REPO_ROOT / "outputs/model_results/core_handoff"
        loaded = model.load_model_package(output / "model_package")
        for filename, bundle_name in (("development.csv", "development"), ("temporal_test_features.csv", "temporal_test_features")):
            self.assertTrue(loaded[filename] == self.bundle[bundle_name], "Delivered model rows differ from source reconstruction")
        with (output / "transition_eligibility.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(tuple(reader.fieldnames), core.AUDIT_FIELDS)
            actual = list(reader)
        self.assertTrue(actual == [{k: str(r[k]) for k in core.AUDIT_FIELDS} for r in self.bundle["audit"]], "Delivered audit differs")
        manifest = json.loads((output / "core_manifest.json").read_text())
        self.assertIn(manifest["implementation_sha256"], {core.coverage.sha256(Path(core.__file__)),
            core.coverage.sha256(core.REPO_ROOT / "data/reference/output_layout/legacy_sources/core_transitions.py")})
        self.assertEqual(manifest["model_loader_sha256"], core.coverage.sha256(Path(model.__file__)))
        for relative, digest in manifest["output_hashes"].items():
            self.assertEqual(core.coverage.sha256(output / relative), digest)
        self.assertFalse(any("core_test_labels" in p.name for p in output.rglob("*")))

    def test_loader_rejects_outcome_column_even_with_matching_updated_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            core.build(self.source, root / "public", root / "restricted")
            package = root / "public" / "model_package"
            path = package / "temporal_test_features.csv"
            with path.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            for row in rows:
                row["target_q2_adoption_percent"] = "synthetic-target"
            core.csv_write(path, model.TEST_FIELDS + ("target_q2_adoption_percent",), rows)
            manifest_path = package / "package_manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["files"][path.name] = core.coverage.sha256(path)
            core.json_write(manifest_path, manifest)
            with self.assertRaisesRegex(ValueError, "CSV schema"):
                model.load_model_package(package)

    def test_deterministic_exports_loader_boundaries_and_restricted_hashes(self):
        approved_hash = core.coverage.sha256(core.coverage.APPROVED_INPUT_MANIFEST)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = (root / "public1", root / "public2")
            labels = (root / "restricted1", root / "restricted2")
            for output, restricted in zip(outputs, labels):
                core.build(self.source, output, restricted)
            for first in outputs[0].rglob("*"):
                if first.is_file():
                    self.assertEqual(core.coverage.sha256(first), core.coverage.sha256(outputs[1] / first.relative_to(outputs[0])))
            for name in ("core_test_labels.csv", "core_restricted_manifest.json"):
                self.assertEqual(core.coverage.sha256(labels[0] / name), core.coverage.sha256(labels[1] / name))
            package = outputs[0] / "model_package"
            actual_open = Path.open
            opened = []
            def monitored_open(path, *args, **kwargs):
                opened.append(path.resolve())
                return actual_open(path, *args, **kwargs)
            with patch.object(Path, "open", monitored_open):
                loaded = model.load_model_package(package)
            self.assertEqual(len(loaded["development.csv"]), 156)
            self.assertEqual(len(loaded["temporal_test_features.csv"]), 146)
            self.assertEqual(set(opened), {p.resolve() for p in package.iterdir()})
            self.assertTrue(all(set(r) == set(model.TEST_FIELDS) for r in loaded["temporal_test_features.csv"]))
            # Import isolation smoke test only: this is NOT an OS/filesystem security assertion.
            standalone = root / "core_model_data.py"
            shutil.copyfile(Path(model.__file__), standalone)
            result = subprocess.run([sys.executable, "-B", "-I", "-c",
                                     "import runpy,sys; m=runpy.run_path(sys.argv[1]); p=m['load_model_package'](sys.argv[2]); print(len(p['development.csv']),len(p['temporal_test_features.csv']))",
                                     str(standalone), str(package)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, "Standalone model-package smoke test failed")
            self.assertEqual(result.stdout.strip(), "156 146")
            (package / "core_test_labels.csv").write_text("forbidden synthetic file", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "allowlisted"):
                model.load_model_package(package)
        self.assertEqual(core.coverage.sha256(core.coverage.APPROVED_INPUT_MANIFEST), approved_hash)


if __name__ == "__main__":
    unittest.main()
