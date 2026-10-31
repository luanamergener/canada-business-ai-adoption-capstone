"""Synthetic regressions; no original datasets or protected outcomes are loaded."""

import copy
import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import data_audit as a


def create_symlink_or_skip(test, link, target, *, directory=False):
    try:
        link.symlink_to(target, target_is_directory=directory)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            test.skipTest(
                "Windows symlink privilege unavailable; "
                "symlink rejection was not tested"
            )
        raise


def fixture():
    return dict(
        zip(
            a.COLUMNS,
            (
                "2025", "Ontario", "11", "Ontario|11", "2024",
                "0", "5", "A", "B", "True", "True",
            ),
        )
    )


class AuditTests(unittest.TestCase):
    def test_valid_zero_and_no_mutation(self):
        rows = [fixture()]
        original = copy.deepcopy(rows)
        result = a.audit_records(rows, list(a.COLUMNS), development=True)
        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(rows, original)
        column = next(
            c for c in result["columns"] if c["column"] == "target_actual"
        )
        self.assertEqual(column["numeric_zero_n"], 1)

    def test_missing_required(self):
        self.assertEqual(a.audit_records([], ["GEO"])["status"], "FAILED")

    def test_empty_correct_schema(self):
        self.assertEqual(
            a.audit_records([], list(a.COLUMNS))["status"], "FAILED"
        )

    def test_duplicate_keys(self):
        result = a.audit_records([fixture(), fixture()], list(a.COLUMNS))
        self.assertEqual(result["duplicate_key_excess_rows"], 1)

    def test_response_grain_permits_repeated_segment(self):
        rows = [
            {"GEO": "Ontario", "response": "Yes"},
            {"GEO": "Ontario", "response": "No"},
        ]
        result = a.audit_records(
            rows,
            ["GEO", "response"],
            keys=("GEO", "response"),
            required=("GEO", "response"),
        )
        self.assertEqual(result["status"], "PASSED")

    def test_blank_key(self):
        row = fixture()
        row["GEO"] = " "
        self.assertEqual(
            a.audit_records([row], list(a.COLUMNS))["status"], "FAILED"
        )

    def test_unknown_codes(self):
        row = fixture()
        row["NAICS"] = "000"
        result = a.audit_records([row], list(a.COLUMNS), development=True)
        self.assertEqual(result["status"], "FAILED")

    def test_codes_stay_strings(self):
        row = {"code": "001"}
        result = a.audit_records(
            [row], ["code"], keys=("code",), required=("code",)
        )
        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(row["code"], "001")

    def test_source_symbols_and_null_distinct(self):
        rows = [
            {"key": str(i), "value": value}
            for i, value in enumerate(["", "..", "...", "x", "F", "0", None])
        ]
        result = a.audit_records(
            rows,
            ["key", "value"],
            keys=("key",),
            required=("key", "value"),
        )
        column = result["columns"][1]
        self.assertEqual(
            (column["null_n"], column["blank_n"], column["numeric_zero_n"]),
            (1, 1, 1),
        )
        self.assertEqual(
            column["symbols"], {"..": 1, "...": 1, "x": 1, "F": 1}
        )

    def test_wrong_year(self):
        row = fixture()
        row["target_year"] = "2026"
        result = a.audit_records([row], list(a.COLUMNS), development=True)
        self.assertEqual(result["status"], "FAILED")

    def test_f_numeric_rejected(self):
        row = fixture()
        row["target_quality"] = "F"
        result = a.audit_records([row], list(a.COLUMNS), development=True)
        self.assertEqual(result["status"], "FAILED")

    def test_missing_not_imputed(self):
        row = fixture()
        row.update(
            target_actual="",
            target_quality="F",
            core_numeric="False",
            core_AD="False",
        )
        result = a.audit_records([row], list(a.COLUMNS), development=True)
        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(row["target_actual"], "")

    def test_out_of_range(self):
        row = fixture()
        row["target_actual"] = "101"
        result = a.audit_records([row], list(a.COLUMNS), development=True)
        self.assertEqual(result["status"], "FAILED")

    def test_fraction_units_cannot_be_inferred(self):
        row = fixture()
        row["target_actual"] = "0.2"
        result = a.audit_records([row], list(a.COLUMNS), development=True)
        self.assertIn("not inferable", result["unit"])

    def test_duplicate_headers(self):
        self.assertEqual(
            a.audit_records([], ["GEO", "GEO"])["status"], "FAILED"
        )

    def test_disallowed_path_rejected_before_io(self):
        with patch.object(
            Path, "read_bytes", side_effect=AssertionError("must not read")
        ):
            with self.assertRaises(ValueError):
                a.read_development("/unused", relative="../2026.csv")

    def test_symlink_input_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data_cleaned").mkdir()
            create_symlink_or_skip(
                self, root / a.DEVELOPMENT, root / "missing"
            )
            with self.assertRaises(ValueError):
                a.read_development(root)

    def test_wrong_hash_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data_cleaned").mkdir()
            (root / a.DEVELOPMENT).write_bytes(b"artificial file")
            with self.assertRaises(ValueError):
                a.read_development(root)

    def test_complete_synthetic_reader(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data_cleaned").mkdir()
            path = root / a.DEVELOPMENT
            with path.open("w", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=a.CSV_COLUMNS)
                writer.writeheader()
                writer.writerow(
                    {**dict.fromkeys(a.CSV_COLUMNS, ""), **fixture()}
                )
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            with patch.object(a, "DEVELOPMENT_SHA256", digest):
                rows, columns = a.read_development(root)
            self.assertEqual(rows[0]["NAICS"], "11")
            self.assertEqual(len(columns), 28)

    def catalogue(self, root):
        path = root / "catalogue.csv"
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "table_id", "family", "year", "quarter",
                    "source_url", "denominator",
                ],
            )
            writer.writeheader()
            writer.writerow(
                dict(
                    table_id="Example",
                    family="actual",
                    year="2024",
                    quarter="Q2",
                    source_url="https://example.invalid",
                    denominator="fixture only",
                )
            )
        return path

    def test_missing_inputs_return_incomplete_not_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = a.run_data_audit(
                catalogue=self.catalogue(root), output_root=root / "out"
            )
            self.assertEqual(
                (
                    result["status"],
                    result["exit_code"],
                    result["development"]["status"],
                ),
                ("INCOMPLETE", 2, "BLOCKED"),
            )

    def test_bad_input_hash_returns_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data_cleaned").mkdir()
            (root / a.DEVELOPMENT).write_text("artificial")
            result = a.run_data_audit(
                source_root=root,
                catalogue=self.catalogue(root),
                output_root=root / "out",
            )
            self.assertEqual(
                (result["status"], result["exit_code"]), ("FAILED", 1)
            )

    def test_repeat_outputs_are_deterministic(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalogue = self.catalogue(root)
            output = root / "out"
            a.run_data_audit(catalogue=catalogue, output_root=output)
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            a.run_data_audit(catalogue=catalogue, output_root=output)
            self.assertEqual(
                before, {p.name: p.read_bytes() for p in output.iterdir()}
            )


class MetadataTests(unittest.TestCase):
    def metadata(self, root):
        # Definitions only, with no observed outcomes.
        folder = root / "data_raw"
        folder.mkdir()
        path = folder / "33100825_MetaData.csv"
        path.write_text(
            "Cube Title,Other\n"
            "Synthetic title,fixture\n"
            "Dimension ID,Dimension name\n"
            "1,Geography\n"
            "2,Response\n"
        )
        return {
            "table_id": "33100825",
            "metadata_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "title": "Synthetic title",
            "dimensions": "Geography; Response",
        }

    def test_metadata_definitions_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entry = self.metadata(root)
            result = a.audit_metadata(root, entry)
            self.assertEqual(result["status"], "PASSED")
            self.assertFalse(result["raw_outcomes_read"])
            self.assertTrue(result["raw_data_key_status"].startswith("BLOCKED"))

    def test_unknown_metadata_rejected_before_io(self):
        with patch.object(
            Path, "read_bytes", side_effect=AssertionError("must not read")
        ):
            with self.assertRaises(ValueError):
                a.audit_metadata("/unused", {"table_id": "../outcomes"})

    def test_metadata_hash_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entry = self.metadata(root)
            entry["metadata_sha256"] = "incorrect"
            with self.assertRaises(ValueError):
                a.audit_metadata(root, entry)

    def test_metadata_title_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entry = self.metadata(root)
            entry["title"] = "different"
            with self.assertRaises(ValueError):
                a.audit_metadata(root, entry)

    def test_metadata_dimensions_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entry = self.metadata(root)
            entry["dimensions"] = "Geography"
            with self.assertRaises(ValueError):
                a.audit_metadata(root, entry)

    def test_metadata_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entry = self.metadata(root)
            path = root / "data_raw" / "33100825_MetaData.csv"
            path.unlink()
            create_symlink_or_skip(self, path, root / "missing")
            with self.assertRaises(ValueError):
                a.audit_metadata(root, entry)

    def test_null_eligibility_fails_cleanly(self):
        row = fixture()
        row["core_AD"] = None
        result = a.audit_records([row], list(a.COLUMNS), development=True)
        self.assertEqual(result["status"], "FAILED")


class SourceTests(unittest.TestCase):
    def contract(self):
        return {
            "table_id": "33100825",
            "family": "actual",
            "access": "pre2026_observations",
            "reference_years": ["2024"],
            "columns": [
                "REF_DATE", "GEO", "Response", "UOM",
                "SCALAR_FACTOR", "VALUE", "STATUS",
            ],
            "keys": ["REF_DATE", "GEO", "Response", "UOM", "SCALAR_FACTOR"],
        }

    def row(self, **changes):
        row = dict(
            REF_DATE="2024",
            GEO="Ontario",
            Response="Yes",
            UOM="Percent",
            SCALAR_FACTOR="units",
            VALUE="0",
            STATUS="A",
        )
        row.update(changes)
        return row

    def audit(self, rows):
        contract = self.contract()
        return a.audit_source_rows(iter(rows), contract["columns"], contract)

    def test_source_response_grain(self):
        result = self.audit([self.row(), self.row(Response="No")])
        self.assertEqual(result["status"], "PASSED_STRUCTURAL")

    def test_source_duplicate_key(self):
        result = self.audit([self.row(), self.row(VALUE="1")])
        self.assertEqual(result["duplicate_key_excess_rows"], 1)

    def test_source_missing_distinct_from_zero(self):
        result = self.audit(
            [self.row(), self.row(Response="No", VALUE="", STATUS="F")]
        )
        column = next(c for c in result["columns"] if c["column"] == "VALUE")
        self.assertEqual((column["numeric_zero_n"], column["blank_n"]), (1, 1))
        self.assertEqual(result["status"], "PASSED_STRUCTURAL")

    def test_source_suppressed_numeric_rejected(self):
        self.assertEqual(
            self.audit([self.row(STATUS="F")])["status"], "FAILED"
        )

    def test_source_unexpected_year_rejected(self):
        self.assertEqual(
            self.audit([self.row(REF_DATE="2026")])["status"], "FAILED"
        )

    def test_source_nonfinite_rejected(self):
        self.assertEqual(
            self.audit([self.row(VALUE="NaN")])["status"], "FAILED"
        )

    def test_source_wrong_unit_rejected(self):
        self.assertEqual(
            self.audit([self.row(UOM="Number")])["status"], "FAILED"
        )

    def test_source_malformed_row(self):
        row = self.row()
        row["VALUE"] = None
        self.assertEqual(self.audit([row])["malformed_rows"], 1)

    def test_source_2026_rejected_before_io(self):
        contract = self.contract()
        contract["table_id"] = "33101167"
        with patch.object(
            Path, "read_bytes", side_effect=AssertionError("no I/O")
        ):
            with self.assertRaises(ValueError):
                a.audit_source("/unused", contract)

    def test_source_contract_cannot_expand_year_access(self):
        contract = self.contract()
        contract["reference_years"] = ["2026"]
        with patch.object(
            Path, "read_bytes", side_effect=AssertionError("no I/O")
        ):
            with self.assertRaises(ValueError):
                a.audit_source("/unused", contract)

    def test_source_manifest_requires_unique_complete_scope(self):
        with self.assertRaises(ValueError):
            a.audit_source_contracts(None, [self.contract()])

    def test_source_hash_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data_raw").mkdir()
            (root / "data_raw/33100825.csv").write_text("fixture")
            (root / "data_raw/33100825.zip").write_text("fixture")
            contract = self.contract()
            contract.update(csv_sha256="wrong", zip_sha256="wrong")
            with self.assertRaises(ValueError):
                a.audit_source(root, contract)


class SharedInterfaceTests(unittest.TestCase):
    def make_source(self, root, layout="data/raw"):
        contract = SourceTests().contract()
        folder = root / layout
        folder.mkdir(parents=True)
        path = folder / "33100825.csv"
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=contract["columns"])
            writer.writeheader()
            writer.writerow(SourceTests().row())
        contract["csv_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        contract["zip_sha256"] = "ZIP not included in fixture"
        return contract

    def test_registry_fixed_seventeen_sources(self):
        registry = a.source_registry()
        self.assertEqual(set(registry), a.SOURCE_IDS)

    def test_public_loader_team_layout_without_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = self.make_source(root)
            with a.load_table(
                contract["table_id"],
                source_root=root,
                registry={contract["table_id"]: contract},
            ) as reader:
                rows = list(reader)
            self.assertEqual(rows[0]["VALUE"], "0")
            self.assertEqual(rows[0]["GEO"], "Ontario")

    def test_public_loader_archive_layout_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = self.make_source(root, "data_raw")
            with a.load_table(
                contract["table_id"],
                source_root=root,
                registry={contract["table_id"]: contract},
                raw_subdir="data_raw",
            ) as reader:
                self.assertEqual(len(list(reader)), 1)

    def test_no_silent_layout_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = self.make_source(root, "data_raw")
            with self.assertRaises(FileNotFoundError):
                with a.load_table(
                    contract["table_id"],
                    source_root=root,
                    registry={contract["table_id"]: contract},
                ):
                    pass

    def test_layout_traversal_rejected_before_io(self):
        with patch.object(
            Path, "read_bytes", side_effect=AssertionError("must not read")
        ):
            with self.assertRaises(ValueError):
                a._source_path(
                    "/unused", "33100825.csv", raw_subdir="../raw"
                )

    def test_all_protected_ids_rejected_before_registry_or_io(self):
        with patch.object(
            a,
            "source_registry",
            side_effect=AssertionError("must not load registry"),
        ):
            for table in a.SOURCE_IDS - a.PRE2026_IDS:
                with self.assertRaises(ValueError):
                    with a.load_table(table, source_root="/unused"):
                        pass

    def test_csv_integrity_still_mandatory_without_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = self.make_source(root)
            contract["csv_sha256"] = "wrong"
            with self.assertRaises(ValueError):
                with a.load_table(
                    contract["table_id"],
                    source_root=root,
                    registry={contract["table_id"]: contract},
                ):
                    pass

    def test_schema_integrity_still_mandatory_without_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = self.make_source(root)
            contract["columns"] = ["wrong"]
            with self.assertRaises(ValueError):
                with a.load_table(
                    contract["table_id"],
                    source_root=root,
                    registry={contract["table_id"]: contract},
                ):
                    pass

    def test_csv_only_audit_reports_archive_not_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = self.make_source(root)
            result = a.audit_source(root, contract, raw_subdir="data/raw")
            self.assertEqual(result["status"], "PASSED_STRUCTURAL")
            self.assertFalse(result["archive_checked_this_run"])

    def test_explicit_archive_verification_needs_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = self.make_source(root)
            with self.assertRaises(FileNotFoundError):
                a.audit_source(
                    root, contract, raw_subdir="data/raw", verify_archive=True
                )

    def test_registry_cannot_enable_protected_source(self):
        with tempfile.TemporaryDirectory() as directory:
            registry = a.source_registry()
            registry["33101167"]["access"] = "pre2026_observations"
            path = Path(directory) / "contract.json"
            path.write_text(json.dumps({"sources": list(registry.values())}))
            with self.assertRaises(ValueError):
                a.source_registry(path)

    def test_main_caller_writes_agreed_inventory_and_retains_blocked_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = self.make_source(root)
            registry = a.source_registry()
            registry[contract["table_id"]] = contract
            catalogue = root / "catalogue.csv"
            with catalogue.open("w", newline="") as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=[
                        "table_id", "family", "year", "quarter",
                        "source_url", "denominator",
                    ],
                )
                writer.writeheader()
                for table, source_contract in registry.items():
                    writer.writerow(
                        dict(
                            table_id=table,
                            family=source_contract["family"],
                            year="2024",
                            quarter="Q2",
                            source_url="https://example.invalid",
                            denominator="synthetic",
                        )
                    )
            output = root / a.DEFAULT_AUDIT_OUTPUT
            report = a.run_data_audit(
                source_root=root,
                catalogue=catalogue,
                source_contracts=list(registry.values()),
                output_root=output,
            )
            self.assertTrue((output / "dataset_inventory.csv").exists())
            self.assertEqual(report["status"], "INCOMPLETE")
            self.assertEqual(report["raw_sources_audited"], 1)
            self.assertTrue(
                all(
                    item["status"] == "BLOCKED"
                    for item in report["source_audits"]
                    if item["table_id"] not in a.PRE2026_IDS
                )
            )

    def test_symlink_parent_in_team_layout_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            create_symlink_or_skip(
                self, root / "data", root / "other", directory=True
            )
            with self.assertRaises(ValueError):
                a._source_path(root, "33100825.csv", raw_subdir="data/raw")


if __name__ == "__main__":
    unittest.main(verbosity=2)