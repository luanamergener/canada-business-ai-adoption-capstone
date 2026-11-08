"""Week 3 contract, reconciliation and publication checks; no model fitting."""
import ast
import copy
import csv
from decimal import Decimal
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from unittest.mock import patch

PACKAGE = Path(__file__).resolve().parents[1]
MODULE = PACKAGE / "src/transition_dataset.py"
spec = importlib.util.spec_from_file_location("week3_transition_under_test", MODULE)
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)


def csv_bytes(rows, fields):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


class PanelFixture:
    """Full canonical grid with hand-chosen quality masks, never real observations."""
    def __init__(self, root):
        self.root = Path(root)
        self.panel_path = self.root / "development_panel.csv"
        self.lineage_path = self.root / "source_lineage.csv"
        self.manifest_path = self.root / "manifest.json"
        self.eligibility_path = self.root / "eligibility.csv"
        self.model_path = self.root / "development.csv"
        self.panel, self.lineage = [], []
        self.endpoint = {y: {} for y in t.SOURCE_TABLES}
        for year, table in t.SOURCE_TABLES.items():
            index = 0
            for geo, name in t.GEOGRAPHIES.items():
                for industry in t.INDUSTRIES:
                    flag = "A" if year == "2024" or index >= 52 else "E" if index < 37 else "F"
                    value = "0" if flag != "F" else ""
                    state = "numeric" if flag != "F" else "quality_unpublished"
                    label = f"Industry {industry}"
                    coordinate = f"{list(t.GEOGRAPHIES).index(geo)+1}.{t.INDUSTRIES.index(industry)+1}.1"
                    key = dict(GEO=geo, NAICS=industry, Year=year)
                    self.panel.append(dict(**key, actual_use_pct=value, actual_quality=flag,
                                           actual_value_state=state, source_row_present="True"))
                    self.lineage.append(dict(**key, source_table_id=table, source_coordinate=coordinate,
                        source_dguid="2021A0002"+geo, original_geography=name,
                        original_industry=f"{label} [{industry}]", original_status=flag,
                        original_nonnumeric_symbol="", source_sha256=("a" if year == "2024" else "b")*64,
                        source_population_id="Synthetic Q2 population", source_unit="Percent", source_scalar="0"))
                    cls = "quality_A_D" if flag == "A" else "quality_E" if flag == "E" else "unreliable_F"
                    self.endpoint[year][geo, industry] = dict(geography=name, industry=label, flag=flag,
                        **{"class": cls}, value=0.0 if value else None, source_table=table,
                        source_coordinate=coordinate, source_dguid="2021A0002"+geo)
                    index += 1
        self.manifest = dict(status="PROVISIONAL_NOT_ACCEPTED", dataset_frozen=False,
            configuration=dict(years=[2024,2025], geography_keys=list(t.GEOGRAPHIES), industry_keys=list(t.INDUSTRIES)),
            provenance=dict(scope="ACTUAL_DEVELOPMENT_ONLY_2024_2025", protected_outcomes_accessed=False,
                sources=[dict(year=int(y), source_table_id=table,
                    source_csv_sha256=("a" if y == "2024" else "b")*64) for y, table in t.SOURCE_TABLES.items()]))
        self.save()
        reference = t.build_eligibility(self.endpoint["2024"], self.endpoint["2025"])
        self.eligibility_path.write_bytes(csv_bytes(reference, reference[0]))
        model = [{field: ("0.0" if field in t.MODEL_FIELDS[-2:] else row[field]) for field in t.MODEL_FIELDS}
                 for row in reference if row["eligible_primary"]]
        self.model_path.write_bytes(csv_bytes(model, t.MODEL_FIELDS))

    def save(self):
        self.panel_path.write_bytes(csv_bytes(self.panel, t.PANEL_FIELDS))
        self.lineage_path.write_bytes(csv_bytes(self.lineage, t.LINEAGE_FIELDS))
        self.manifest["output_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                          for p in (self.panel_path, self.lineage_path)}
        self.manifest_path.write_text(json.dumps(self.manifest))

    def read(self):
        return t.read_development_panel(panel_path=self.panel_path, lineage_path=self.lineage_path,
                                        manifest_path=self.manifest_path)

    def build(self, destination):
        return t.build_development_transitions(panel_path=self.panel_path, lineage_path=self.lineage_path,
            manifest_path=self.manifest_path, eligibility_reference_path=self.eligibility_path,
            model_reference_path=self.model_path, output_dir=destination)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = PanelFixture(self.root)

    def test_full_grid_values_masks_and_exact_ids(self):
        endpoints, _, _ = self.fixture.read()
        rows = t.development_transition_rows(endpoints)
        self.assertEqual(t.check_controls(rows), dict(candidates=208, primary=156, sensitivity=193))
        self.assertEqual(rows[0]["transition_id"], "core:10:11:2024:2025")
        self.assertTrue(all(not r["eligible_primary"] or r["eligible_sensitivity"] for r in rows))
        self.assertEqual(rows[37]["exclusion_reason"], "target_only_ineligible")
        self.assertIsNone(rows[37]["next_q2_adoption_percent"])
        self.assertEqual(rows[37]["change_direction"], "not_comparable")
        self.assertEqual(rows[52]["adoption_change_pp"], Decimal(0))
        self.assertTrue(rows[52]["zero_to_zero"])

    def test_decimal_change_exact_sign_and_no_threshold(self):
        endpoints, _, _ = self.fixture.read()
        key = ("10", "11")
        for a, b, expected in (("0.3","0.3","no_change"), ("0.2","0.3","increase"),
                               ("0.3","0.2","decrease"), ("0","0.0001","increase")):
            endpoints["2024"][key]["decimal_value"] = Decimal(a)
            endpoints["2025"][key]["decimal_value"] = Decimal(b)
            row = t.development_transition_rows(endpoints)[0]
            self.assertEqual(row["adoption_change_pp"], Decimal(b)-Decimal(a))
            self.assertEqual(row["change_direction"], expected)

    def test_shuffled_rows_and_references_compare_by_id(self):
        expected = t.development_transition_rows(self.fixture.read()[0])
        random.Random(42).shuffle(self.fixture.panel)
        random.Random(43).shuffle(self.fixture.lineage)
        self.fixture.save()
        actual = t.development_transition_rows(self.fixture.read()[0])
        self.assertEqual(expected, actual)
        for path in (self.fixture.eligibility_path, self.fixture.model_path):
            records = t._csv_records(path.read_bytes())
            path.write_bytes(csv_bytes(list(reversed(records)), records[0]))
        result = self.fixture.build(self.root / "shuffled")
        self.assertEqual(result["reconciliations"]["historical_development"]["differences"], 0)

    def test_lineage_columns_can_be_reordered_without_changing_transitions(self):
        before=t.development_transition_rows(self.fixture.read()[0])
        baseline=self.fixture.build(self.root/"baseline-order")
        self.fixture.lineage_path.write_bytes(csv_bytes(self.fixture.lineage,tuple(reversed(t.LINEAGE_FIELDS))))
        self.fixture.manifest["output_sha256"][self.fixture.lineage_path.name]=hashlib.sha256(self.fixture.lineage_path.read_bytes()).hexdigest()
        self.fixture.manifest_path.write_text(json.dumps(self.fixture.manifest))
        after=t.development_transition_rows(self.fixture.read()[0])
        self.assertEqual(before,after)
        result=self.fixture.build(self.root/"changed-order")
        self.assertEqual(baseline["output_sha256"],result["output_sha256"])
        self.assertEqual(result["reconciliations"]["week2_eligibility"]["differences"],0)

    def test_lineage_column_order_flexibility_does_not_allow_schema_changes(self):
        original=list(t.LINEAGE_FIELDS)
        for fields in (original[:-1],original+["unexpected"],original+["GEO"]):
            rows=[{field:row.get(field,"") for field in fields} for row in self.fixture.lineage]
            self.fixture.lineage_path.write_bytes(csv_bytes(rows,fields))
            self.fixture.manifest["output_sha256"][self.fixture.lineage_path.name]=hashlib.sha256(self.fixture.lineage_path.read_bytes()).hexdigest()
            self.fixture.manifest_path.write_text(json.dumps(self.fixture.manifest))
            with self.subTest(fields=fields),self.assertRaises(ValueError):
                self.fixture.read()
        with self.assertRaises(ValueError):
            t._csv_records(csv_bytes([],tuple(reversed(t.MODEL_FIELDS))),fields=t.MODEL_FIELDS)

    def test_hash_mismatch_rejected(self):
        self.fixture.panel_path.write_bytes(self.fixture.panel_path.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.fixture.read()

    def test_bad_state_values_rejected(self):
        original = copy.deepcopy(self.fixture.panel)
        for mutation in (dict(actual_use_pct=""), dict(actual_use_pct="NaN"),
                         dict(actual_use_pct="Infinity"), dict(actual_use_pct="101"),
                         dict(actual_use_pct="-1"), dict(actual_quality=""),
                         dict(actual_value_state="unavailable"), dict(source_row_present="false")):
            with self.subTest(mutation=mutation):
                self.fixture.panel = copy.deepcopy(original)
                self.fixture.panel[0].update(mutation)
                self.fixture.save()
                with self.assertRaises(ValueError):
                    self.fixture.read()

    def test_f_cannot_carry_numeric_value(self):
        row = next(r for r in self.fixture.panel if r["actual_quality"] == "F")
        row["actual_use_pct"] = "0"
        self.fixture.save()
        with self.assertRaisesRegex(ValueError, "empty"):
            self.fixture.read()

    def test_f_quality_accepts_reviewed_original_value_symbols_without_imputation(self):
        index=next(i for i,row in enumerate(self.fixture.panel) if row["actual_quality"]=="F")
        for symbol in ("", ".."):
            self.fixture.lineage[index]["original_nonnumeric_symbol"]=symbol
            self.fixture.save()
            endpoints,_,_=self.fixture.read()
            row=t.development_transition_rows(endpoints)[index % 208]
            self.assertEqual(row["target_flag"],"F")
            self.assertEqual(row["target_value_state"],"quality_unpublished")
            self.assertFalse(row["target_numeric_available"])
            self.assertFalse(row["eligible_sensitivity"])
            self.assertIsNone(row["next_q2_adoption_percent"])
            self.assertIsNone(row["adoption_change_pp"])
            result=self.fixture.build(self.root/("empty-symbol" if symbol=="" else "dot-symbol"))
            self.assertEqual(result["counts"]["sensitivity"],193)

    def test_status_letter_is_not_accepted_as_original_f_value_symbol(self):
        index=next(i for i,row in enumerate(self.fixture.panel) if row["actual_quality"]=="F")
        for symbol in ("F","x","...","invented"):
            self.fixture.lineage[index]["original_nonnumeric_symbol"]=symbol
            self.fixture.save()
            with self.subTest(symbol=symbol),self.assertRaisesRegex(ValueError,"symbol"):
                self.fixture.read()

    def test_other_unpublished_states_remain_distinct(self):
        original_panel = copy.deepcopy(self.fixture.panel)
        original_lineage = copy.deepcopy(self.fixture.lineage)
        for flag, state in (("..","unavailable"),("x","confidentiality_suppressed"),("...","not_applicable")):
            self.fixture.panel = copy.deepcopy(original_panel)
            self.fixture.lineage = copy.deepcopy(original_lineage)
            self.fixture.panel[0].update(actual_use_pct="",actual_quality=flag,actual_value_state=state)
            self.fixture.lineage[0].update(original_status=flag,original_nonnumeric_symbol=flag)
            self.fixture.save()
            row = t.development_transition_rows(self.fixture.read()[0])[0]
            self.assertEqual(row["predictor_value_state"],state)
            self.assertEqual(row["exclusion_reason"],"both_ineligible")
            self.assertIsNone(row["adoption_change_pp"])

    def test_exclusion_reasons_and_sensitivity_are_separate(self):
        endpoints,_,_=self.fixture.read()
        key=("10","11")
        endpoints["2024"][key].update(flag="F", **{"class":"unreliable_F"}, value=None,decimal_value=None)
        endpoints["2025"][key].update(flag="F", **{"class":"unreliable_F"}, value=None,decimal_value=None)
        self.assertEqual(t.development_transition_rows(endpoints)[0]["exclusion_reason"],"both_ineligible")
        endpoints["2024"][key].update(flag="A", **{"class":"quality_A_D"}, value=0.0,decimal_value=Decimal(0))
        endpoints["2025"][key].update(flag="E", **{"class":"quality_E"}, value=0.0,decimal_value=Decimal(0))
        row=t.development_transition_rows(endpoints)[0]
        self.assertTrue(row["both_numeric"])
        self.assertTrue(row["eligible_sensitivity"])
        self.assertFalse(row["eligible_primary"])

    def test_malformed_manifest_containers_rejected(self):
        original=copy.deepcopy(self.fixture.manifest)
        for field in ("configuration","provenance","output_sha256"):
            self.fixture.manifest=copy.deepcopy(original)
            self.fixture.manifest[field]=None
            self.fixture.manifest_path.write_text(json.dumps(self.fixture.manifest))
            with self.subTest(field=field),self.assertRaises(ValueError):
                self.fixture.read()

    def test_header_duplicates_or_extra_columns_rejected(self):
        self.fixture.panel_path.write_bytes(b"GEO,GEO\n10,10\n")
        self.fixture.manifest["output_sha256"][self.fixture.panel_path.name]=hashlib.sha256(self.fixture.panel_path.read_bytes()).hexdigest()
        self.fixture.manifest_path.write_text(json.dumps(self.fixture.manifest))
        with self.assertRaisesRegex(ValueError,"duplicate"):
            self.fixture.read()

    def test_malformed_code_lists_rejected_before_panel_read(self):
        original=copy.deepcopy(self.fixture.manifest)
        for field in ("geography_keys","industry_keys"):
            for value in (None,"10",{},[["10"]],list(original["configuration"][field])+["10"]):
                self.fixture.manifest=copy.deepcopy(original)
                self.fixture.manifest["configuration"][field]=value
                self.fixture.manifest_path.write_text(json.dumps(self.fixture.manifest))
                with self.subTest(field=field,value=value),self.assertRaisesRegex(ValueError,field):
                    self.fixture.read()

    def test_missing_reference_id_column_is_a_schema_error(self):
        self.fixture.eligibility_path.write_text("wrong_column\nvalue\n")
        with self.assertRaisesRegex(ValueError,"reference schema"):
            self.fixture.build(self.root/"bad-reference-schema")
        self.assertFalse((self.root/"bad-reference-schema").exists())

    def test_duplicate_and_missing_keys_rejected(self):
        for role in ("panel", "lineage"):
            original = copy.deepcopy(getattr(self.fixture, role))
            for changed in (original[:-1], original+[original[0]]):
                setattr(self.fixture, role, changed)
                self.fixture.save()
                with self.subTest(role=role), self.assertRaises(ValueError):
                    self.fixture.read()
            setattr(self.fixture, role, original)

    def test_wrong_period_and_composite_identifier_rejected(self):
        original = copy.deepcopy(self.fixture.panel)
        for field, value in (("Year","2026"), ("NAICS","31"), ("GEO","10.0")):
            self.fixture.panel = copy.deepcopy(original)
            self.fixture.panel[0][field] = value
            self.fixture.save()
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.fixture.read()

    def test_three_reported_lineage_contradictions_rejected(self):
        original = copy.deepcopy(self.fixture.lineage)
        for field, value in (("original_status","D"), ("source_dguid","2021A000211"),
                             ("source_unit","Number"), ("source_scalar","6"),
                             ("source_sha256","c"*64), ("original_industry","Industry 21 [21]")):
            self.fixture.lineage = copy.deepcopy(original)
            self.fixture.lineage[0][field] = value
            self.fixture.save()
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.fixture.read()

    def test_industry_label_change_requires_review(self):
        self.fixture.lineage[-1]["original_industry"] = "Different label [81]"
        self.fixture.save()
        with self.assertRaisesRegex(ValueError, "inconsistent industry"):
            self.fixture.read()

    def test_wrong_manifest_period_rejected_before_panel_read(self):
        self.fixture.manifest["configuration"]["years"] = [2025,2026]
        self.fixture.save()
        original = t._input_bytes
        opened = []
        def checked(path):
            opened.append(Path(path).name)
            return original(path)
        with patch.object(t, "_input_bytes", side_effect=checked), self.assertRaises(ValueError):
            self.fixture.read()
        self.assertEqual(opened, ["manifest.json"])

    def test_structural_absence_preserved_without_invented_source(self):
        row, origin = self.fixture.panel[0], self.fixture.lineage[0]
        row.update(actual_use_pct="", actual_quality="", actual_value_state="structurally_absent", source_row_present="False")
        for field in t.LINEAGE_FIELDS:
            if field not in ("GEO","NAICS","Year","original_geography","original_industry"):
                origin[field] = ""
        self.fixture.save()
        result = t.development_transition_rows(self.fixture.read()[0])[0]
        self.assertEqual(result["predictor_value_state"], "structurally_absent")
        self.assertFalse(result["predictor_source_row_present"])
        self.assertIsNone(result["adoption_change_pp"])

    def test_zero_equivalence_model_schema_and_leakage_exclusions(self):
        rows = t.development_transition_rows(self.fixture.read()[0])
        result = t.compare_model_reference(rows, self.fixture.model_path.read_bytes())
        self.assertEqual(result["pairs_compared"], 156)
        model = t.model_development_rows(rows)
        self.assertEqual(tuple(model[0]), t.MODEL_FIELDS)
        self.assertEqual(t.MODEL_PREDICTORS, ("geography_code","industry_code","prior_q2_adoption_percent"))
        self.assertNotIn("adoption_change_pp", model[0])
        self.assertNotIn("eligible_primary", model[0])

    def test_pairwise_mismatch_fails_even_if_totals_match(self):
        records = t._csv_records(self.fixture.eligibility_path.read_bytes())
        records[0]["predictor_flag"] = "B"
        self.fixture.eligibility_path.write_bytes(csv_bytes(records, records[0]))
        with self.assertRaisesRegex(ValueError, "consistency mismatch"):
            self.fixture.build(self.root/"mismatch")
        self.assertFalse((self.root/"mismatch").exists())

    def test_model_id_or_value_mismatch_rejected(self):
        original = self.fixture.model_path.read_bytes()
        for field, value in (("transition_id","10:11:2024:2025"), ("next_q2_adoption_percent","1.0")):
            records = t._csv_records(original)
            records[0][field] = value
            self.fixture.model_path.write_bytes(csv_bytes(records,t.MODEL_FIELDS))
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.fixture.build(self.root/"model-mismatch")

    def test_summary_denominators_means_and_empty_groups(self):
        rows = t.development_transition_rows(self.fixture.read()[0])
        summary = t.summarize_development_changes(rows)
        self.assertEqual(len(summary), 60)
        for r in summary:
            self.assertEqual(r["increase_pairs"]+r["decrease_pairs"]+r["no_change_pairs"], r["n_pairs"])
            self.assertEqual(r["small_group"], r["n_pairs"] < 5)
        overall = next(r for r in summary if r["dimension"] == "overall" and r["sample"] == "primary")
        self.assertEqual((overall["n_pairs"],overall["candidate_pairs"]),(156,208))
        self.assertEqual(overall["median_change_pp"], Decimal(0))
        empty = next(r for r in summary if r["dimension"] == "geography" and r["code"] == "10" and r["sample"] == "primary")
        self.assertEqual(empty["n_pairs"],0)
        self.assertIsNone(empty["mean_change_pp"])

    def test_summary_rounding_is_export_only_and_does_not_touch_model_values(self):
        endpoints,_,_=self.fixture.read()
        key=("24","41")
        endpoints["2024"][key].update(value=1.23456,decimal_value=Decimal("1.23456"))
        endpoints["2025"][key].update(value=1.23499,decimal_value=Decimal("1.23499"))
        rows=t.development_transition_rows(endpoints)
        row=next(r for r in rows if (r["geography_code"],r["industry_code"])==key)
        self.assertTrue(row["eligible_primary"])
        self.assertEqual(row["adoption_change_pp"],Decimal("0.00043"))
        summary=t.summarize_development_changes(rows)
        before=copy.deepcopy(summary)
        path=self.root/"rounded.csv"
        t._week3_csv(path,summary,rounded_fields=t.SUMMARY_MEAN_FIELDS)
        self.assertEqual(summary,before)
        exported=t._csv_records(path.read_bytes())
        for result in exported:
            for field in t.SUMMARY_MEAN_FIELDS:
                if result[field]:self.assertRegex(result[field],r"^-?\d+\.\d{3}$")
        model_path=self.root/"unrounded-model.csv"
        t._week3_csv(model_path,t.model_development_rows(rows),t.MODEL_FIELDS)
        model=next(r for r in t._csv_records(model_path.read_bytes()) if r["transition_id"]==row["transition_id"])
        self.assertEqual(model["prior_q2_adoption_percent"],"1.23456")
        self.assertEqual(model["next_q2_adoption_percent"],"1.23499")
        self.assertEqual(t._summary_mean_text(Decimal("1.2345")),"1.235")
        self.assertEqual(t._summary_mean_text(Decimal("-1.2345")),"-1.235")
        self.assertEqual(t._summary_mean_text(Decimal("-0.0004")),"0.000")

    def test_provisional_status_and_deterministic_atomic_bundle(self):
        first, second = self.root/"one",self.root/"two"
        result = self.fixture.build(first)
        self.fixture.build(second)
        self.assertEqual(result["status"],"PROVISIONAL_NOT_ACCEPTED")
        self.assertFalse(result["dataset_frozen"])
        self.assertFalse(result["official_model_input"])
        self.assertEqual({p.name:p.read_bytes() for p in first.iterdir()},
                         {p.name:p.read_bytes() for p in second.iterdir()})
        for name, digest in result["output_sha256"].items():
            self.assertEqual(hashlib.sha256((first/name).read_bytes()).hexdigest(),digest)
        before = {p.name:p.read_bytes() for p in first.iterdir()}
        with self.assertRaisesRegex(ValueError,"overwrite"):
            self.fixture.build(first)
        self.assertEqual(before,{p.name:p.read_bytes() for p in first.iterdir()})

    def test_render_write_failure_leaves_no_partial_bundle(self):
        destination = self.root/"failed"
        with patch.object(t, "_week3_csv", side_effect=OSError("simulated write failure")), self.assertRaises(OSError):
            self.fixture.build(destination)
        self.assertFalse(destination.exists())
        self.assertEqual(list(self.root.glob(".week3-transition-stage-*")),[])

    def test_new_route_reads_only_five_explicit_input_files(self):
        allowed = {p.resolve() for p in (self.fixture.panel_path,self.fixture.lineage_path,
                    self.fixture.manifest_path,self.fixture.eligibility_path,self.fixture.model_path)}
        original = t._input_bytes
        reads = []
        def checked(path):
            self.assertIn(Path(path).resolve(), allowed)
            reads.append(Path(path).resolve())
            return original(path)
        with patch.object(t,"_input_bytes",side_effect=checked), \
                patch.object(t,"_load_audit_module", side_effect=AssertionError("No audit import in Week 3")):
            self.fixture.build(self.root/"bounded")
        self.assertEqual(set(reads),allowed)
        self.assertEqual(len(reads),5)

    def test_cli_panel_route(self):
        result = subprocess.run([sys.executable,"-B",str(MODULE),"--panel",str(self.fixture.panel_path),
            "--lineage",str(self.fixture.lineage_path),"--panel-manifest",str(self.fixture.manifest_path),
            "--eligibility-reference",str(self.fixture.eligibility_path),"--model-reference",str(self.fixture.model_path),
            "--output-root",str(self.root/"cli")],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["counts"]["primary"],156)


REAL_BUNDLE = os.environ.get("DAMO_WEEK3_BUNDLE_ROOT")
BASELINE = os.environ.get("DAMO_WEEK3_BASELINE_ROOT")


@unittest.skipUnless(REAL_BUNDLE and BASELINE, "Supply explicit reviewed development bundle and reference roots")
class ActualBundleTests(unittest.TestCase):
    def test_real_bundle_pairwise_refs_changes_counts_and_model_contract(self):
        bundle, baseline = Path(REAL_BUNDLE),Path(BASELINE)
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp)/"result"
            result = t.build_development_transitions(panel_path=bundle/"development_panel.csv",
                lineage_path=bundle/"source_lineage.csv",manifest_path=bundle/"manifest.json",
                eligibility_reference_path=baseline/"transition_eligibility_preliminary.csv",
                model_reference_path=baseline/"development.csv",output_dir=destination)
            self.assertEqual(result["counts"],dict(candidates=208,primary=156,sensitivity=193))
            self.assertEqual(result["availability"],dict(both_numeric=193,only_2024=8,only_2025=6,neither_numeric=1))
            rows=t._csv_records((destination/"transition_pairs.csv").read_bytes())
            primary=[r for r in rows if r["eligible_primary"]=="True"]
            self.assertEqual(sum(r["change_direction"]=="no_change" for r in primary),25)
            self.assertEqual(sum(r["zero_to_zero"]=="True" for r in primary),24)
            self.assertEqual(sum(abs(Decimal(r["adoption_change_pp"]))<1 for r in primary),49)
            summaries=t._csv_records((destination/"change_summary.csv").read_bytes())
            internal_summaries=t.summarize_development_changes(t.development_transition_rows(
                t.read_development_panel(panel_path=bundle/"development_panel.csv",
                    lineage_path=bundle/"source_lineage.csv",manifest_path=bundle/"manifest.json")[0]))
            internal_by_key={(r["sample"],r["dimension"],r["code"]):r for r in internal_summaries}
            small={r["code"]:int(r["n_pairs"]) for r in summaries if r["sample"]=="primary" and r["dimension"]=="industry"}
            self.assertEqual({i:small[i] for i in ("52","51","54")},{"52":3,"51":4,"54":6})
            # Rational arithmetic independently verifies every summary statistic, not just totals.
            for summary in summaries:
                candidates=[r for r in rows if summary["dimension"]=="overall" or
                            r[summary["dimension"]+"_code"]==summary["code"]]
                selected=[r for r in candidates if r["eligible_"+summary["sample"]]=="True"]
                n=len(selected)
                self.assertEqual(int(summary["candidate_pairs"]),len(candidates))
                self.assertEqual(int(summary["n_pairs"]),n)
                self.assertEqual(summary["small_group"]=="True",n<5)
                for field,source in (("mean_prior_adoption_percent","prior_q2_adoption_percent"),
                                     ("mean_next_adoption_percent","next_q2_adoption_percent"),
                                     ("mean_change_pp","adoption_change_pp")):
                    if n:
                        expected=sum((Fraction(r[source]) for r in selected),Fraction(0))/n
                        internal=internal_by_key[summary["sample"],summary["dimension"],summary["code"]][field]
                        self.assertLess(abs(Fraction(internal)-expected),Fraction(1,10**24))
                        scaled=abs(expected)*1000
                        integer=(2*scaled.numerator+scaled.denominator)//(2*scaled.denominator)
                        rounded=Fraction(-integer if expected<0 else integer,1000)
                        self.assertEqual(Fraction(summary[field]),rounded)
                        self.assertRegex(summary[field],r"^-?\d+\.\d{3}$")
                    else:
                        self.assertEqual(summary[field],"")
                changes=sorted(Fraction(r["adoption_change_pp"]) for r in selected)
                if n:
                    expected=changes[n//2] if n%2 else (changes[n//2-1]+changes[n//2])/2
                    self.assertEqual(Fraction(summary["median_change_pp"]),expected)
                else:
                    self.assertEqual(summary["median_change_pp"],"")
                for direction in ("increase","decrease","no_change"):
                    self.assertEqual(int(summary[direction+"_pairs"]),
                                     sum(r["change_direction"]==direction for r in selected))
                self.assertEqual(int(summary["zero_to_zero_pairs"]),sum(r["zero_to_zero"]=="True" for r in selected))
            # A direct join/subtraction oracle avoids obtaining expected values from the adapter.
            panel=t._csv_records((bundle/"development_panel.csv").read_bytes())
            keyed={(r["GEO"],r["NAICS"],r["Year"]):r for r in panel}
            for row in rows:
                a=keyed[row["geography_code"],row["industry_code"],"2024"]
                b=keyed[row["geography_code"],row["industry_code"],"2025"]
                expected="" if "" in (a["actual_use_pct"],b["actual_use_pct"]) else Decimal(b["actual_use_pct"])-Decimal(a["actual_use_pct"])
                self.assertEqual(Decimal(row["adoption_change_pp"]) if row["adoption_change_pp"] else "",expected)
            # Verify the existing seven-column validator without calling its package loader or any test-data path.
            model_spec=importlib.util.spec_from_file_location("historical_core_model_contract",baseline/"core_model_data.py")
            model=importlib.util.module_from_spec(model_spec);model_spec.loader.exec_module(model)
            exported=t._csv_records((destination/"development.csv").read_bytes())
            model.validate_rows(exported,model.DEVELOPMENT_FIELDS,(2024,2025),expected_count=156)
            self.assertEqual(tuple(model.feature_matrix(exported)[0]),t.MODEL_PREDICTORS)

    def test_legacy_function_implementations_and_constants_preserved(self):
        baseline=Path(BASELINE)/"transition_dataset.py"
        original=ast.parse(baseline.read_text())
        changed=ast.parse(MODULE.read_text())
        old={n.name:ast.dump(n,include_attributes=False) for n in original.body if isinstance(n,ast.FunctionDef) and n.name!="main"}
        new={n.name:ast.dump(n,include_attributes=False) for n in changed.body if isinstance(n,ast.FunctionDef)}
        for name,implementation in old.items():
            self.assertEqual(implementation,new[name],name)
        for name in ("GEOGRAPHIES","INDUSTRIES","MEASURE","YES_RESPONSE","SOURCE_TABLES"):
            def assignment(tree):
                return next(ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,ast.Assign) and
                            any(isinstance(x,ast.Name) and x.id==name for x in n.targets))
            self.assertEqual(assignment(original),assignment(changed),name)


if __name__ == "__main__":
    unittest.main()
