"""Trusted W1-02 preparation: never import or run in the model-selection runtime."""
import argparse
import csv
import json
import platform
from collections import Counter
from decimal import Decimal
from itertools import product
from pathlib import Path

from . import coverage_matrix as coverage
from . import core_model_data as model

REPO_ROOT = Path(__file__).resolve().parent.parent
DEPENDENCY_FILE = REPO_ROOT / "config" / "W1-02_dependency.json"
PAIRS = ((2024, 2025), (2025, 2026))
EXPECTED_COUNTS = {(2024, 2025): (156, 193), (2025, 2026): (146, 188)}
RECORD_FIELDS = ("geography_code", "industry_code", "survey_year", "value", "status",
                 "source_table", "source_coordinate", "source_dguid")
LABEL_FIELDS = ("transition_id", "geography_code", "industry_code", "predictor_year", "target_year",
                "target_q2_adoption_percent", "target_quality_flag", "target_source_table",
                "target_source_coordinate", "target_source_dguid")
AUDIT_FIELDS = ("transition_id", "geography_code", "industry_code", "predictor_year", "target_year",
                "predictor_row_present", "target_row_present", "predictor_numeric_available",
                "target_numeric_available", "predictor_quality_flag", "target_quality_flag",
                "eligible_primary", "eligible_sensitivity", "exclusion_reason",
                "predictor_source_table", "predictor_source_coordinate", "predictor_source_dguid",
                "target_source_table", "target_source_coordinate", "target_source_dguid")


def require(condition, message):
    coverage.require(condition, message)


def dependency_record():
    dependency = json.loads(DEPENDENCY_FILE.read_text(encoding="utf-8"))
    require(coverage.sha256(coverage.APPROVED_INPUT_MANIFEST) == dependency["approved_input_manifest_sha256"],
            "W1-01 approved-input dependency changed; review and update dependency record")
    require(coverage.sha256(Path(coverage.__file__)) == dependency["coverage_implementation_sha256"],
            "W1-01 implementation dependency changed; review and update dependency record")
    return dependency


def source_records(source_root):
    dependency = dependency_record()
    observations, provenance = coverage.load_sources(source_root)
    rows = [{"geography_code": geo, "industry_code": industry, "survey_year": year,
             "value": row["VALUE"], "status": row["STATUS"],
             "source_table": coverage.SOURCES[year][1], "source_coordinate": row["COORDINATE"],
             "source_dguid": row["DGUID"]} for (geo, industry, year), row in observations.items()]
    return rows, {"w1_01_dependency": dependency, "source_provenance": provenance}


def index_records(rows):
    indexed = {}
    for row in rows:
        require(set(row) == set(RECORD_FIELDS), "Unexpected or missing source record fields")
        geo, industry, year = row["geography_code"], row["industry_code"], row["survey_year"]
        require(geo in coverage.GEOGRAPHIES and industry in coverage.INDUSTRIES and type(year) is int and year in coverage.YEARS,
                "Source record outside approved geography/industry/year universe")
        key = (geo, industry, year)
        require(key not in indexed, "Duplicate source join key")
        require(row["source_table"] == coverage.SOURCES[year][1] and row["source_coordinate"] and row["source_dguid"],
                "Invalid or missing source identifiers")
        # Classification validates every number/status contradiction, including zero versus missing.
        coverage.classify(row["value"], row["status"])
        indexed[key] = row
    return indexed


def make_transitions(rows, pairs=PAIRS):
    require(tuple(pairs) == PAIRS, "Only ordered Q2 transitions 2024->2025 and 2025->2026 are permitted")
    indexed = index_records(rows)
    development, test_features, labels, audit = [], [], [], []
    for before, after in pairs:
        for geo, industry in product(coverage.GEOGRAPHIES, coverage.INDUSTRIES):
            prior, target = indexed.get((geo, industry, before)), indexed.get((geo, industry, after))
            def status(record):
                return coverage.classify(record["value"], record["status"]) if record else coverage.classify("", "", False)
            pc, tc = status(prior), status(target)
            retained, sensitivity = pc[2] and tc[2], pc[3] and tc[3]
            reason = ("" if retained else "predictor_only_ineligible" if not pc[2] and tc[2]
                      else "target_only_ineligible" if pc[2] and not tc[2] else "both_ineligible")
            identifier = f"core:{geo}:{industry}:{before}:{after}"
            base = {"transition_id": identifier, "geography_code": geo, "industry_code": industry,
                    "predictor_year": str(before), "target_year": str(after)}
            entry = {**base, "predictor_row_present": prior is not None, "target_row_present": target is not None,
                     "predictor_numeric_available": pc[1], "target_numeric_available": tc[1],
                     "predictor_quality_flag": prior["status"] if prior else "",
                     "target_quality_flag": target["status"] if target else "",
                     "eligible_primary": retained, "eligible_sensitivity": sensitivity, "exclusion_reason": reason}
            for prefix, record in (("predictor", prior), ("target", target)):
                for field in ("source_table", "source_coordinate", "source_dguid"):
                    entry[f"{prefix}_{field}"] = record[field] if record else ""
            audit.append(entry)
            if not retained:
                continue
            feature = {**base, "prior_q2_adoption_percent": prior["value"]}
            if after == 2025:
                development.append({**feature, "next_q2_adoption_percent": target["value"]})
            else:
                test_features.append(feature)
                labels.append({**base, "target_q2_adoption_percent": target["value"],
                               "target_quality_flag": target["status"], "target_source_table": target["source_table"],
                               "target_source_coordinate": target["source_coordinate"], "target_source_dguid": target["source_dguid"]})
    return {"development": development, "temporal_test_features": test_features, "restricted_labels": labels, "audit": audit}


def validate_transitions(bundle, rows, *, strict_snapshot=True):
    indexed = index_records(rows)
    audit = bundle["audit"]
    expected_ids = {f"core:{g}:{i}:{a}:{b}" for a, b in PAIRS for g, i in product(coverage.GEOGRAPHIES, coverage.INDUSTRIES)}
    require(len(audit) == 416 and {r["transition_id"] for r in audit} == expected_ids, "Candidate transition keys are not unique/complete")
    # Validate actual join columns independently of the caller-supplied ID.
    audit_keys = set()
    for entry in audit:
        require(set(entry) == set(AUDIT_FIELDS), "Unexpected or missing audit fields")
        key = (entry["geography_code"], entry["industry_code"], entry["predictor_year"], entry["target_year"])
        require(key not in audit_keys, "Duplicate audit composite key")
        audit_keys.add(key)
    expected_keys = {(g, i, str(a), str(b)) for a, b in PAIRS for g, i in product(coverage.GEOGRAPHIES, coverage.INDUSTRIES)}
    require(audit_keys == expected_keys, "Audit geography/industry/year universe mismatch")
    for entry in audit:
        expected_id = f"core:{entry['geography_code']}:{entry['industry_code']}:{entry['predictor_year']}:{entry['target_year']}"
        require(entry["transition_id"] == expected_id, "Audit ID disagrees with composite key")
    # Independent endpoint-join oracle, separate from make_transitions.
    oracle, counts = {}, {}
    for before, after in PAIRS:
        primary_ids, sensitivity_ids = set(), set()
        reasons = Counter()
        missing_targets = 0
        for geo, industry in product(coverage.GEOGRAPHIES, coverage.INDUSTRIES):
            prior, target = indexed.get((geo, industry, before)), indexed.get((geo, industry, after))
            valid = lambda r: r is not None and r["value"] != "" and r["status"] in ("A", "B", "C", "D")
            numeric = lambda r: r is not None and r["value"] != "" and r["status"] in ("A", "B", "C", "D", "E")
            p, t = valid(prior), valid(target)
            identifier = f"core:{geo}:{industry}:{before}:{after}"
            reason = "" if p and t else "predictor_only_ineligible" if not p and t else "target_only_ineligible" if p and not t else "both_ineligible"
            oracle[identifier] = (prior, target, p and t, numeric(prior) and numeric(target), reason)
            if p and t:
                primary_ids.add(identifier)
            if numeric(prior) and numeric(target):
                sensitivity_ids.add(identifier)
            if reason:
                reasons[reason] += 1
            missing_targets += not numeric(target)
        if strict_snapshot:
            require((len(primary_ids), len(sensitivity_ids)) == EXPECTED_COUNTS[(before, after)], "Approved transition counts differ; investigate source eligibility, do not force counts")
        counts[f"{before}->{after}"] = {"candidates": 208, "retained_primary": len(primary_ids),
                                      "excluded_primary": 208 - len(primary_ids), "sensitivity_numeric_pairs": len(sensitivity_ids),
                                      "exclusion_reasons": dict(sorted(reasons.items())), "missing_targets_before_filter": missing_targets,
                                      "retained_missing_outcomes": 0}
    for entry in audit:
        prior, target, eligible, sensitivity, reason = oracle[entry["transition_id"]]
        for record, year_field in ((prior, "predictor_year"), (target, "target_year")):
            if record is not None:
                require((entry["geography_code"], entry["industry_code"], entry[year_field]) ==
                        (record["geography_code"], record["industry_code"], str(record["survey_year"])),
                        "Audit metadata disagrees with source-key oracle")
        require((entry["eligible_primary"], entry["eligible_sensitivity"], entry["exclusion_reason"]) == (eligible, sensitivity, reason), "Eligibility audit differs from source join")
        for prefix, record in (("predictor", prior), ("target", target)):
            require(entry[f"{prefix}_row_present"] == (record is not None), "Source row presence mismatch")
            require(entry[f"{prefix}_numeric_available"] == (record is not None and record["value"] != ""), "Source numeric availability mismatch")
            require(entry[f"{prefix}_quality_flag"] == (record["status"] if record else ""), "Source flag mismatch")
            for field in ("source_table", "source_coordinate", "source_dguid"):
                require(entry[f"{prefix}_{field}"] == (record[field] if record else ""), "Source provenance mismatch")
    for name, fields, years in (("development", model.DEVELOPMENT_FIELDS, (2024, 2025)),
                                ("temporal_test_features", model.TEST_FIELDS, (2025, 2026))):
        data = bundle[name]
        model.validate_rows(data, fields, years)
        actual_ids = {r["transition_id"] for r in data}
        require(actual_ids == {k for k, (_, _, eligible, _, _) in oracle.items()
                               if eligible and k.endswith(f":{years[0]}:{years[1]}")}, "Retained transition identities differ")
        for row in data:
            prior, target, _, _, _ = oracle[row["transition_id"]]
            require(row["prior_q2_adoption_percent"] == prior["value"], "Predictor value/zero altered")
            if name == "development":
                require(row["next_q2_adoption_percent"] == target["value"], "Development outcome/zero altered")
    labels = bundle["restricted_labels"]
    require(len(labels) == len(bundle["temporal_test_features"]) and len({r["transition_id"] for r in labels}) == len(labels), "Restricted label keys are not unique")
    require({r["transition_id"] for r in labels} == {r["transition_id"] for r in bundle["temporal_test_features"]}, "Restricted label/feature alignment mismatch")
    for row in labels:
        require(set(row) == set(LABEL_FIELDS), "Invalid restricted label schema")
        prior, target, _, _, _ = oracle[row["transition_id"]]
        require(row["target_q2_adoption_percent"] == target["value"] and row["target_q2_adoption_percent"] != "", "Restricted target missing or changed")
        require((row["geography_code"], row["industry_code"], row["predictor_year"], row["target_year"])
                == (target["geography_code"], target["industry_code"], "2025", "2026"), "Restricted label identity mismatch")
        for label_field, source_field in (("target_quality_flag", "status"), ("target_source_table", "source_table"),
                                           ("target_source_coordinate", "source_coordinate"), ("target_source_dguid", "source_dguid")):
            require(row[label_field] == target[source_field], "Restricted label provenance mismatch")
    return {"counts": counts, "source_keys_unique": True, "transition_keys_unique": True,
            "source_values_and_zeros_preserved": True, "model_facing_schema_audit_passed": True,
            "model_selection_access_verified": False, "model_selection_status": "BLOCKED_PENDING_ISOLATED_RUNTIME",
            "note": "No fitting, tuning, selection or temporal scoring. Code/schema checks are not OS access isolation."}


def csv_write(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with path.open(encoding="utf-8", newline="") as stream:
        require(list(csv.DictReader(stream)) == [{field: str(r[field]) for field in fields} for r in rows], "CSV round-trip failed")


def json_write(path, content):
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(content, indent=2, ensure_ascii=False) + "\n")


def validate_destinations(source_root, output_dir, restricted_dir):
    source, output, restricted = map(lambda p: Path(p).resolve(), (source_root, output_dir, restricted_dir))
    require(not output.is_relative_to(source) and not restricted.is_relative_to(source), "Outputs must be outside raw sources")
    require(not restricted.is_relative_to(output) and not output.is_relative_to(restricted), "Public and restricted outputs must be disjoint")
    require(not any((p / ".git").exists() for p in (restricted, *restricted.parents)), "Restricted labels must be outside every Git working tree")
    return output, restricted


def build(source_root, output_dir, restricted_dir):
    output, restricted = validate_destinations(source_root, output_dir, restricted_dir)
    rows, provenance = source_records(source_root)
    bundle = make_transitions(rows)
    report = validate_transitions(bundle, rows)
    package = output / "model_package"
    package.mkdir(parents=True, exist_ok=True)
    restricted.mkdir(parents=True, exist_ok=True)
    csv_write(package / "development.csv", model.DEVELOPMENT_FIELDS, bundle["development"])
    csv_write(package / "temporal_test_features.csv", model.TEST_FIELDS, bundle["temporal_test_features"])
    json_write(package / "package_manifest.json", {"schema_version": 1, "features": list(model.FEATURES),
               "files": {name: coverage.sha256(package / name) for name in model.FILES}, "isolation_verified": False})
    model.load_model_package(package)  # Reopen/validate exactly the artifacts that an isolated runtime may receive.
    csv_write(output / "transition_eligibility.csv", AUDIT_FIELDS, bundle["audit"])
    label_path = restricted / "core_test_labels.csv"
    csv_write(label_path, LABEL_FIELDS, bundle["restricted_labels"])
    json_write(restricted / "core_restricted_manifest.json", {"task": "W1-02", "rows": len(bundle["restricted_labels"]),
               "label_file": label_path.name, "label_sha256": coverage.sha256(label_path),
               "features_sha256": coverage.sha256(package / "temporal_test_features.csv"),
               "approval_manifest_sha256": coverage.sha256(coverage.APPROVED_INPUT_MANIFEST),
               "storage_note": "Outside Git; plaintext; same-user isolation NOT enforced. Restrict access before selection."})
    json_write(output / "core_reconciliation.json", report)
    files = [output / "transition_eligibility.csv", output / "core_reconciliation.json", *[package / n for n in (*model.FILES, "package_manifest.json")]]
    json_write(output / "core_manifest.json", {**provenance, "task": "W1-02", "python_version": platform.python_version(),
               "implementation_sha256": coverage.sha256(Path(__file__)), "model_loader_sha256": coverage.sha256(Path(model.__file__)),
               "dependency_record_sha256": coverage.sha256(DEPENDENCY_FILE),
               "output_hashes": {str(p.relative_to(output)).replace("\\", "/"): coverage.sha256(p) for p in files},
               "restricted_labels": "External package, not published; 146 primary labels. No access-isolation claim.",
               "counts": report["counts"]})
    coverage.validate_approved_inputs(source_root)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/model_results/core_handoff"))
    parser.add_argument("--restricted-dir", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.source_root, args.output_dir, args.restricted_dir), indent=2))


if __name__ == "__main__":
    main()
