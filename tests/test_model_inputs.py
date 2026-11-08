"""Accepted-input validation without fitting any real-data model."""

import copy
import csv
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

MODULE = Path(__file__).resolve().parents[1] / "src/predictive_modeling.py"
spec = importlib.util.spec_from_file_location("week4_input_candidate", MODULE)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


class AcceptedFixture:
    def __init__(self, root):
        self.paths = {role: root / name for role, name in {
            "panel_path": "cleaned_analytical_dataset.csv", "lineage_path": "cleaned_analytical_dataset_lineage.csv",
            "acceptance_manifest": "cleaned_analytical_dataset_manifest.json", "development_csv": "development.csv",
            "sensitivity_csv": "sensitivity_development.csv", "transition_pairs_csv": "transition_pairs.csv",
            "transition_manifest": "transition_manifest.json"}.items()}
        panel, lineage, pairs, primary, sensitivity = [], [], [], [], []
        for g, geo in enumerate(m.GEOGRAPHIES):
            for i, industry in enumerate(m.INDUSTRIES):
                endpoints = []
                for year in (2024, 2025):
                    flag = "E" if (geo, industry, year) == ("10", "11", 2025) else "F" if (geo, industry, year) == ("24", "21", 2025) else "A"
                    value = str((g + i + year) % 20) if flag != "F" else ""
                    panel.append(dict(GEO=geo, NAICS=industry, Year=str(year), actual_use_pct=value,
                                      actual_quality=flag, actual_value_state="quality_unpublished" if flag == "F" else "numeric",
                                      source_row_present="True"))
                    lineage.append(dict(GEO=geo, NAICS=industry, Year=str(year), original_status=flag))
                    endpoints.append((value, flag))
                a, b = endpoints
                numeric = all(value != "" for value, _ in endpoints)
                keep_primary = numeric and all(flag in "ABCD" for _, flag in endpoints)
                keep_sensitivity = numeric
                values = dict(zip(m.FIELDS, (f"core:{geo}:{industry}:2024:2025", geo, industry, "2024", "2025", a[0], b[0])))
                pairs.append({**values, "eligible_primary": str(keep_primary), "eligible_sensitivity": str(keep_sensitivity),
                              "predictor_flag": a[1], "target_flag": b[1]})
                if keep_primary: primary.append(values)
                if keep_sensitivity: sensitivity.append(values)
        for role, rows in (("panel_path", panel), ("lineage_path", lineage), ("transition_pairs_csv", pairs),
                           ("development_csv", primary), ("sensitivity_csv", sensitivity)):
            self.write_rows(role, rows)
        self.accepted = {"status": "ACCEPTED", "dataset_frozen": True, "dataset_version": "synthetic-release-v1",
                         "acceptance_record": {"decision": "ACCEPTED_AND_FROZEN", "dataset_frozen": True,
                                               "dataset_version": "synthetic-release-v1"},
                         "configuration": {"years": [2024, 2025], "geography_keys": list(m.GEOGRAPHIES), "industry_keys": list(m.INDUSTRIES)},
                         "provenance": {"scope": "ACTUAL_DEVELOPMENT_ONLY_2024_2025"}}
        self.transitions = {"schema_version": "week3-development-transitions-v1", "status": "ACCEPTED", "dataset_frozen": True,
                            "years": [2024, 2025], "model_schema": list(m.FIELDS), "predictor_allowlist": list(m.FEATURES),
                            "models_fitted": False, "models_scored": False, "protected_outcomes_accessed": False,
                            "future_transition_constructed": False, "official_model_input": False,
                            "counts": {"candidates": 208, "primary": 206, "sensitivity": 207}}
        self.refresh()

    def write_rows(self, role, rows):
        with self.paths[role].open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(rows)

    def rows(self, role):
        with self.paths[role].open(newline="") as stream: return list(csv.DictReader(stream))

    def digest(self, role): return hashlib.sha256(self.paths[role].read_bytes()).hexdigest()

    def refresh(self):
        self.accepted["output_sha256"] = {self.paths[r].name: self.digest(r) for r in ("panel_path", "lineage_path")}
        self.paths["acceptance_manifest"].write_text(json.dumps(self.accepted))
        self.transitions["inputs"] = {role: {"filename": self.paths[r].name, "sha256": self.digest(r)}
                                      for role, r in (("panel", "panel_path"), ("lineage", "lineage_path"), ("manifest", "acceptance_manifest"))}
        self.transitions["output_sha256"] = {self.paths[r].name: self.digest(r) for r in ("development_csv", "sensitivity_csv", "transition_pairs_csv")}
        self.paths["transition_manifest"].write_text(json.dumps(self.transitions))

    def load(self, **override):
        return m.load_accepted_development_inputs(**{**self.paths,
            "expected_acceptance_sha256": self.digest("acceptance_manifest"), **override})


class InputValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.fixture = AcceptedFixture(Path(self.temp.name))

    def test_valid_frozen_inputs_are_validated_without_training_or_official_selection(self):
        result = self.fixture.load()
        self.assertEqual(result["evidence"]["counts"], {"candidates": 208, "primary": 206, "sensitivity": 207})
        self.assertEqual(len(result["evidence"]["input_sha256"]), 7)
        self.assertFalse(result["evidence"]["official_model_input"])
        self.assertFalse(result["evidence"]["models_fitted"])
        self.assertFalse(result["evidence"]["execution_authorized_by_validation"])
        self.assertTrue(any(r["prior_q2_adoption_percent"] == "0" for r in result["primary_rows"]))

    def test_validation_reads_only_seven_explicit_files_and_never_fits(self):
        original = Path.read_bytes
        opened = []
        def tracked(path):
            opened.append(path.resolve())
            return original(path)
        digest = self.fixture.digest("acceptance_manifest")
        with mock.patch.object(Path, "read_bytes", tracked), \
             mock.patch.object(m, "evaluate_candidate", side_effect=AssertionError("Fitting forbidden")), \
             mock.patch.object(m, "build_candidate_pipeline", side_effect=AssertionError("Fitting forbidden")):
            result = m.load_accepted_development_inputs(**self.fixture.paths, expected_acceptance_sha256=digest)
        self.assertEqual(len(opened), 7)
        self.assertEqual(set(opened), {p.resolve() for p in self.fixture.paths.values()})
        self.assertFalse(result["evidence"]["models_fitted"])

    def test_unaccepted_release_rejected_before_csv_reads(self):
        self.fixture.accepted["status"] = "PROVISIONAL_NOT_ACCEPTED"
        self.fixture.refresh()
        original = Path.read_bytes
        opened = []
        def tracked(path):
            opened.append(path.name)
            return original(path)
        digest = self.fixture.digest("acceptance_manifest")
        with mock.patch.object(Path, "read_bytes", tracked):
            with self.assertRaisesRegex(ValueError, "accepted and frozen"):
                self.fixture.load(expected_acceptance_sha256=digest)
        self.assertFalse(any(name.endswith('.csv') for name in opened))

    def test_manifest_anchor_and_artifact_hash_tampering_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.fixture.load(expected_acceptance_sha256="0" * 64)
        with self.fixture.paths["development_csv"].open("a") as stream: stream.write("\n")
        with self.assertRaisesRegex(ValueError, "file hash mismatch"): self.fixture.load()

    def test_version_scope_and_predictor_contracts(self):
        for parent, key, value in ((self.fixture.accepted, "dataset_version", "other"),
                                   (self.fixture.accepted["provenance"], "scope", "OTHER"),
                                   (self.fixture.transitions, "predictor_allowlist", ["target_quality"]),
                                   (self.fixture.transitions, "models_fitted", True)):
            before = copy.deepcopy(parent[key]); parent[key] = value; self.fixture.refresh()
            with self.subTest(key=key):
                with self.assertRaises(ValueError): self.fixture.load()
            parent[key] = before; self.fixture.refresh()

    def test_incomplete_and_duplicate_panel_grid_even_with_matching_hashes(self):
        before = self.fixture.rows("panel_path")
        for rows in (before[:-1], before[:-1] + before[:1]):
            self.fixture.write_rows("panel_path", rows); self.fixture.refresh()
            with self.assertRaises(ValueError): self.fixture.load()

    def test_member_list_order_is_not_an_extra_scope_requirement(self):
        expected = self.fixture.load()
        for field in ("geography_keys", "industry_keys"):
            self.fixture.accepted["configuration"][field].reverse()
        self.fixture.refresh()
        actual = self.fixture.load()
        self.assertEqual(actual["primary_rows"], expected["primary_rows"])
        self.assertEqual(actual["sensitivity_rows"], expected["sensitivity_rows"])

    def test_member_lists_reject_duplicates_unknown_members_and_wrong_types(self):
        for field, expected in (("geography_keys", m.GEOGRAPHIES), ("industry_keys", m.INDUSTRIES)):
            wrong = list(expected); wrong[-1] = "unexpected"
            duplicate = list(expected); duplicate[-1] = duplicate[0]
            typed = list(expected); typed[0] = [typed[0]]
            for values in (wrong, duplicate, typed, None, list(expected[:-1])):
                self.fixture.accepted["configuration"][field] = values; self.fixture.refresh()
                with self.subTest(field=field, values=values):
                    with self.assertRaisesRegex(ValueError, "members mismatch"): self.fixture.load()
            self.fixture.accepted["configuration"][field] = list(expected); self.fixture.refresh()

    def test_future_years_fail_in_manifest_and_csv_contracts(self):
        self.fixture.accepted["configuration"]["years"] = [2025, 2026]; self.fixture.refresh()
        with self.assertRaisesRegex(ValueError, "years mismatch"): self.fixture.load()
        self.fixture.accepted["configuration"]["years"] = [2024, 2025]
        panel = self.fixture.rows("panel_path"); panel[0]["Year"] = "2026"
        self.fixture.write_rows("panel_path", panel); self.fixture.refresh()
        with self.assertRaisesRegex(ValueError, "panel key"): self.fixture.load()
        panel[0]["Year"] = "2024"; self.fixture.write_rows("panel_path", panel)
        model_rows = self.fixture.rows("development_csv"); model_rows[0]["target_year"] = "2026"
        self.fixture.write_rows("development_csv", model_rows); self.fixture.refresh()
        with self.assertRaisesRegex(ValueError, "years must be 2024 to 2025"): self.fixture.load()

    def test_state_quality_and_lineage_mismatch(self):
        rows = self.fixture.rows("panel_path"); rows[0]["actual_quality"] = "F"
        self.fixture.write_rows("panel_path", rows); self.fixture.refresh()
        with self.assertRaisesRegex(ValueError, "state/quality"): self.fixture.load()
        rows[0]["actual_quality"] = "A"; self.fixture.write_rows("panel_path", rows)
        lineage = self.fixture.rows("lineage_path"); lineage[0]["original_status"] = "E"
        self.fixture.write_rows("lineage_path", lineage); self.fixture.refresh()
        with self.assertRaisesRegex(ValueError, "lineage flags"): self.fixture.load()

    def test_wrong_pair_membership_or_value_cannot_be_hidden_by_new_hashes(self):
        before = self.fixture.rows("transition_pairs_csv")
        for field, value in (("eligible_primary", "True"), ("prior_q2_adoption_percent", "99")):
            rows = copy.deepcopy(before); rows[0][field] = value
            self.fixture.write_rows("transition_pairs_csv", rows); self.fixture.refresh()
            with self.subTest(field=field):
                with self.assertRaises(ValueError): self.fixture.load()

    def test_changed_numeric_export_endpoints_are_rejected(self):
        rows = self.fixture.rows("development_csv"); rows[0]["next_q2_adoption_percent"] = "99"
        self.fixture.write_rows("development_csv", rows); self.fixture.refresh()
        with self.assertRaises(ValueError): self.fixture.load()

    def test_quality_ineligible_pair_cannot_enter_primary_export(self):
        rows = self.fixture.rows("development_csv")
        additional = next(r for r in self.fixture.rows("sensitivity_csv") if r["transition_id"] == "core:10:11:2024:2025")
        rows.append(additional); self.fixture.write_rows("development_csv", rows); self.fixture.refresh()
        with self.assertRaisesRegex(ValueError, "membership"): self.fixture.load()

    def test_fingerprint_chain_is_checked_separately_from_current_file_hashes(self):
        self.fixture.refresh()
        self.fixture.transitions["inputs"]["manifest"]["sha256"] = "0" * 64
        self.fixture.paths["transition_manifest"].write_text(json.dumps(self.fixture.transitions))
        with self.assertRaisesRegex(ValueError, "fingerprint chain"): self.fixture.load()

    def test_wrong_filenames_and_csv_extra_predictors_are_rejected(self):
        with self.assertRaises(ValueError): self.fixture.load(development_csv=self.fixture.paths["sensitivity_csv"])
        rows = self.fixture.rows("development_csv")
        for row in rows: row["target_quality"] = "A"
        self.fixture.write_rows("development_csv", rows); self.fixture.refresh()
        with self.assertRaisesRegex(ValueError, "schema/order"): self.fixture.load()

    def test_duplicate_headers_and_malformed_manifest_are_rejected(self):
        path = self.fixture.paths["development_csv"]
        text = path.read_text().replace("transition_id,", "industry_code,", 1)
        path.write_text(text); self.fixture.refresh()
        with self.assertRaisesRegex(ValueError, "duplicate CSV headers"): self.fixture.load()
        self.fixture.paths["transition_manifest"].write_text('[]')
        with self.assertRaisesRegex(ValueError, "must be an object"): self.fixture.load()


class AcceptedIntegrationTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("DAMO_WEEK4_ACCEPTED_ROOT"), "Explicit accepted handoff integration inputs not supplied")
    def test_reviewed_canonical_handoff_and_transitions(self):
        root = Path(os.environ["DAMO_WEEK4_ACCEPTED_ROOT"])
        canonical = root / "data/processed"
        transitions = root / "development_transitions"
        result = m.load_accepted_development_inputs(
            panel_path=canonical / "cleaned_analytical_dataset.csv", lineage_path=canonical / "cleaned_analytical_dataset_lineage.csv",
            acceptance_manifest=canonical / "cleaned_analytical_dataset_manifest.json",
            development_csv=transitions / "development.csv", sensitivity_csv=transitions / "sensitivity_development.csv",
            transition_pairs_csv=transitions / "transition_pairs.csv", transition_manifest=transitions / "transition_manifest.json",
            expected_acceptance_sha256=os.environ["DAMO_WEEK4_ACCEPTED_MANIFEST_SHA256"])
        self.assertEqual(result["evidence"]["counts"], {"candidates": 208, "primary": 156, "sensitivity": 193})
        self.assertFalse(result["evidence"]["models_fitted"])


if __name__ == "__main__": unittest.main()
