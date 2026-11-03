"""Focused summary-contract and extraction tests; no raw data or fitting."""
import copy
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src import statistical_findings as s


GEOS = ("35", "47")
INDUSTRIES = ("31-33", "62")


def annual_rows(kind="year", regime="primary_AD"):
    categories = INDUSTRIES if kind == "industry" else GEOS if kind == "geography" else (None,)
    result = []
    for year in ("2024", "2025"):
        for code in categories:
            candidates = 4 if kind == "year" else 2
            n = candidates
            row = dict(Year=year, sample=regime, candidate_n=str(candidates), eligible_n=str(n),
                       excluded_n="0", eligible_pct="100", published_zero_n=str(n), dataset_status=s.PROVISIONAL)
            row.update({metric: "0" for metric in s.ANNUAL_METRICS})
            if kind == "industry":
                row.update(NAICS=code, original_industry=f"Fictional industry [{code}]")
            if kind == "geography":
                row.update(GEO=code, original_geography=f"Fictional geography {code}")
            result.append(row)
    return result


def matched_rows():
    result = []
    for sample in ("primary", "sensitivity"):
        groups = [("overall", "all", 4)] + [("geography", c, 2) for c in GEOS] + [("industry", c, 2) for c in INDUSTRIES]
        for dim, code, n in groups:
            row = dict(sample=sample, dimension=dim, code=code, category=f"Fictional {code}",
                       candidate_pairs=str(n), n_pairs=str(n), transition="2024_2025",
                       quality_rule="A-D at both endpoints" if sample == "primary" else "A-E at both endpoints",
                       denominator_basis="Same paired segments with eligible published estimates at both endpoints",
                       small_group=str(n < 5), small_group_threshold="5")
            row.update({metric: "0" for metric in s.MATCHED_METRICS})
            row.update(no_change_pairs=str(n), zero_to_zero_pairs=str(n))
            result.append(row)
    return result


def fixture():
    config = json.loads(s.DEFAULT_MANIFEST.read_text(encoding="utf-8"))
    specs = {x["id"]: x for x in config["sources"]}
    loaded = {"matched": (specs["matched"], s.validate_matched(matched_rows(), GEOS, INDUSTRIES))}
    for kind in ("year", "industry", "geography"):
        for regime in ("primary_AD", "sensitivity_AE"):
            key = f"{kind}_{regime}"
            loaded[key] = (specs[key], s.validate_annual(annual_rows(kind, regime), kind, regime, GEOS, INDUSTRIES))
    return config, loaded


class ParsingTests(unittest.TestCase):
    def test_schema_and_bom(self):
        raw = b"\xef\xbb\xbfYear,value\r\n2024,0\r\n"
        self.assertEqual(s.csv_rows(raw, ("Year", "value"), "fixture")[0]["value"], "0")

    def test_missing_column(self):
        with self.assertRaisesRegex(ValueError, "missing required"):
            s.csv_rows(b"Year\n2024\n", ("value",), "fixture")

    def test_duplicate_header(self):
        with self.assertRaisesRegex(ValueError, "duplicate columns"):
            s.csv_rows(b"Year,Year\n2024,2024\n", ("Year",), "fixture")

    def test_malformed_row(self):
        with self.assertRaisesRegex(ValueError, "malformed"):
            s.csv_rows(b"Year,value\n2024\n", ("Year", "value"), "fixture")

    def test_zero_missing_and_nonfinite_are_distinct(self):
        self.assertEqual(s.number("0", "fixture"), 0)
        self.assertIsNone(s.number("", "fixture", nullable=True))
        for token in ("", "NaN", "Infinity", "not a number"):
            with self.assertRaises(ValueError):
                s.number(token, "fixture")


class PopulationTests(unittest.TestCase):
    def test_annual_and_matched_grains(self):
        self.assertEqual(len(s.validate_annual(annual_rows(), "year", "primary_AD", GEOS, INDUSTRIES)), 2)
        self.assertEqual(len(s.validate_matched(matched_rows(), GEOS, INDUSTRIES)), 10)
        wrong = annual_rows()
        wrong[0]["Year"] = "2026"
        with self.assertRaisesRegex(ValueError, "comparison grid"):
            s.validate_annual(wrong, "year", "primary_AD", GEOS, INDUSTRIES)
        wrong = matched_rows()
        wrong[0]["dimension"] = "year"
        with self.assertRaisesRegex(ValueError, "comparison grid"):
            s.validate_matched(wrong, GEOS, INDUSTRIES)

    def test_duplicate_keys(self):
        rows = annual_rows()
        rows.append(copy.deepcopy(rows[0]))
        with self.assertRaisesRegex(ValueError, "duplicate analytical key"):
            s.validate_annual(rows, "year", "primary_AD", GEOS, INDUSTRIES)

    def test_unexpected_sample(self):
        rows = annual_rows()
        rows[0]["sample"] = "unreviewed"
        with self.assertRaises(ValueError):
            s.validate_annual(rows, "year", "primary_AD", GEOS, INDUSTRIES)
        rows = matched_rows()
        rows[0]["quality_rule"] = "E only"
        with self.assertRaisesRegex(ValueError, "quality rule"):
            s.validate_matched(rows, GEOS, INDUSTRIES)

    def test_denominator_and_directions(self):
        rows = annual_rows()
        rows[0]["candidate_n"] = "624"
        with self.assertRaisesRegex(ValueError, "denominator"):
            s.validate_annual(rows, "year", "primary_AD", GEOS, INDUSTRIES)
        rows = matched_rows()
        rows[0]["increase_pairs"] = "1"
        with self.assertRaisesRegex(ValueError, "direction counts"):
            s.validate_matched(rows, GEOS, INDUSTRIES)

    def test_missing_mean_is_not_zero(self):
        rows = annual_rows()
        rows[0]["unweighted_mean_pct"] = ""
        with self.assertRaisesRegex(ValueError, "descriptive value"):
            s.validate_annual(rows, "year", "primary_AD", GEOS, INDUSTRIES)

    def test_valid_empty_population_and_singleton_dispersion(self):
        rows = annual_rows()
        row = rows[0]
        row.update(eligible_n="0", excluded_n="4", eligible_pct="0", published_zero_n="0")
        row.update({metric: "" for metric in s.ANNUAL_METRICS})
        self.assertEqual(len(s.validate_annual(rows, "year", "primary_AD", GEOS, INDUSTRIES)), 2)
        row.update(eligible_n="1", excluded_n="3", eligible_pct="25", published_zero_n="1")
        row.update({metric: "0" for metric in s.ANNUAL_METRICS})
        row["segment_sd_pp"] = ""
        s.validate_annual(rows, "year", "primary_AD", GEOS, INDUSTRIES)


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=s.ROOT)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.spec = copy.deepcopy(fixture()[1]["year_primary_AD"][0])
        self.spec["local_file"] = "data/reference/statistical_findings/fictional.csv"
        self.path = self.root / self.spec["local_file"]
        self.path.parent.mkdir(parents=True)
        self.raw = b"Year,sample\n2024,primary_AD\n"
        self.path.write_bytes(self.raw)
        self.spec["sha256"] = hashlib.sha256(self.raw).hexdigest()
        self.spec["git_blob_sha"] = hashlib.sha1(b"blob " + str(len(self.raw)).encode() + b"\0" + self.raw).hexdigest()

    def test_exact_bytes_and_source_not_rewritten(self):
        self.assertEqual(s.load_snapshot(self.spec, self.root), self.raw)
        self.assertEqual(self.path.read_bytes(), self.raw)

    def test_checksum_change_rejected(self):
        self.path.write_bytes(self.raw.replace(b"2024", b"2025"))
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            s.load_snapshot(self.spec, self.root)

    def test_commit_and_blob_provenance(self):
        for field, value, message in [("commit", "0" * 40, "source commit"), ("git_blob_sha", "0" * 40, "Git blob")]:
            wrong = dict(self.spec, **{field: value})
            with self.assertRaisesRegex(ValueError, message):
                s.load_snapshot(wrong, self.root)

    def test_wrong_file_regime_and_path_escape(self):
        for field, value in [("source_file", "outputs/core/test.csv"), ("regime", "E"), ("local_file", "../outside.csv")]:
            with self.assertRaises(ValueError):
                s.load_snapshot(dict(self.spec, **{field: value}), self.root)


class EvidenceTests(unittest.TestCase):
    def test_multiple_rows_and_valid_zero(self):
        config, loaded = fixture()
        rows, excluded = s.build_evidence(config, loaded)
        self.assertFalse(excluded)
        self.assertEqual(len(rows), 86)
        self.assertEqual(len([r for r in rows if r["finding_id"] == "F01"]), 16)
        self.assertTrue(all(r["value"] == "0" for r in rows if r["metric"] == "mean_change_pp"))
        self.assertEqual(len({r["evidence_id"] for r in rows}), len(rows))

    def test_exact_metric_extraction(self):
        config, loaded = fixture()
        row = loaded["matched"][1]["primary", "overall", "all"]
        row.update(mean_prior_adoption_percent="2", mean_next_adoption_percent="5.25", mean_change_pp="3.25", median_change_pp="3.25", increase_pairs="4", no_change_pairs="0", zero_to_zero_pairs="0")
        rows, _ = s.build_evidence(config, loaded)
        r = next(r for r in rows if r["finding_id"] == "F03" and r["metric"] == "mean_change_pp")
        self.assertEqual((r["value"], r["unit"], r["n_eligible"]), ("3.25", "percentage_points", "4"))

    def test_missing_population_excludes_entire_finding(self):
        config, loaded = fixture()
        loaded["matched"][1]["primary", "industry", "31-33"]["mean_change_pp"] = ""
        rows, excluded = s.build_evidence(config, loaded)
        self.assertEqual(excluded[0][0], "F01")
        self.assertFalse(any(r["finding_id"] == "F01" for r in rows))
        self.assertIn("F01:", s.render_report(rows, excluded, config))

    def test_order_independence_and_no_source_mutation(self):
        config, loaded = fixture()
        before = copy.deepcopy(loaded)
        first = s.build_evidence(config, loaded)
        for key, (spec, value) in list(loaded.items()):
            loaded[key] = (spec, dict(reversed(list(value.items()))))
        self.assertEqual(first, s.build_evidence(config, loaded))
        self.assertEqual(loaded, before)

    def test_mixed_population_evidence_and_units(self):
        config, loaded = fixture()
        rows, _ = s.build_evidence(config, loaded)
        f05 = [r for r in rows if r["finding_id"] == "F05"]
        self.assertEqual({r["comparison_type"] for r in f05}, {"annual_cross_section", "matched_transition"})
        self.assertTrue(all(r["unit"] == "percentage_points" for r in rows if r["metric"] == "mean_change_pp"))
        self.assertTrue(all(r["unit"] == "percent" for r in rows if r["metric"] == "unweighted_mean_pct"))

    def test_report_preserves_nonzero_sign_and_finding_references(self):
        self.assertEqual(s.display("-0.014", preserve_nonzero=True), "-0.014")
        self.assertEqual(s.display("0.014", preserve_nonzero=True), "0.014")
        self.assertEqual(s.display("-0.000", preserve_nonzero=True), "0.0")
        config, loaded = fixture()
        row = loaded["matched"][1]["primary", "geography", "47"]
        row["mean_change_pp"] = "-0.014"
        rows, excluded = s.build_evidence(config, loaded)
        report = s.render_report(rows, excluded, config)
        self.assertIn("near-zero mean change (-0.014 percentage points)", report)
        self.assertIn("### Illustrative case selection", report)
        self.assertIn("not a comprehensive ranking", report)
        self.assertIn("not proof of no change or statistical significance", report)
        for finding in ("F01", "F02", "F03", "F04", "F05"):
            self.assertIn(finding + "-E", report)


class ReviewedSnapshotIntegrationTests(unittest.TestCase):
    """Read the small tracked summaries only; no observation/source loaders."""
    def test_actual_selected_evidence_and_determinism(self):
        first = s.generate()
        self.assertEqual(first, s.generate())
        rows = list(csv.DictReader(io.StringIO(first[0].decode())))
        expected = {("F01", "31-33", "A-D", "mean_change_pp"): "5.673",
                    ("F01", "62", "A-D", "mean_change_pp"): "6.633",
                    ("F02", "35", "A-D", "mean_change_pp"): "6.540",
                    ("F02", "47", "A-D", "mean_change_pp"): "-0.014",
                    ("F03", "all", "A-D", "increase_pairs"): "96",
                    ("F04", "all", "A-E", "mean_change_pp"): "4.405"}
        lookup = {(r["finding_id"], r["category_code"], r["quality_regime"], r["metric"]): r["value"] for r in rows}
        self.assertEqual({k: lookup[k] for k in expected}, expected)
        self.assertEqual(len(rows), 86)
        self.assertFalse(first[2])

    def test_cli_round_trip_preserves_inputs_and_check_mode(self):
        config = json.loads(s.DEFAULT_MANIFEST.read_text())
        before = {x["local_file"]: (s.ROOT / x["local_file"]).read_bytes() for x in config["sources"]}
        with tempfile.TemporaryDirectory(dir=s.ROOT) as directory:
            command = [sys.executable, "-B", "-m", "src.statistical_findings", "--output-root", directory]
            run = subprocess.run(command, cwd=s.ROOT, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual((Path(directory) / "outputs/analysis/statistical_findings.csv").read_bytes(), s.generate()[0])
            run = subprocess.run(command + ["--check"], cwd=s.ROOT, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            (Path(directory) / "reports/statistical_findings.md").write_text("stale")
            run = subprocess.run(command + ["--check"], cwd=s.ROOT, capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertIn("missing or stale", run.stderr)
        self.assertEqual(before, {x: (s.ROOT / x).read_bytes() for x in before})


if __name__ == "__main__":
    unittest.main()
