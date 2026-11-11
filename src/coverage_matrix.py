"""W1-01: source-backed Q2 single-year coverage, never predictive eligibility."""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import os
import platform
from collections import Counter
from decimal import Decimal, InvalidOperation
from itertools import product
from pathlib import Path

YEARS = (2024, 2025, 2026)
GEOGRAPHIES = {
    "10": "Newfoundland and Labrador", "11": "Prince Edward Island",
    "12": "Nova Scotia", "13": "New Brunswick", "24": "Quebec",
    "35": "Ontario", "46": "Manitoba", "47": "Saskatchewan",
    "48": "Alberta", "59": "British Columbia", "60": "Yukon",
    "61": "Northwest Territories", "62": "Nunavut",
}
INDUSTRIES = {
    "11": "Agriculture, forestry, fishing and hunting",
    "21": "Mining, quarrying, and oil and gas extraction", "23": "Construction",
    "31-33": "Manufacturing", "41": "Wholesale trade", "44-45": "Retail trade",
    "48-49": "Transportation and warehousing", "51": "Information and cultural industries",
    "52": "Finance and insurance", "53": "Real estate and rental and leasing",
    "54": "Professional, scientific and technical services",
    "56": "Administrative and support, waste management and remediation services",
    "62": "Health care and social assistance", "71": "Arts, entertainment and recreation",
    "72": "Accommodation and food services", "81": "Other services (except public administration)",
}
SOURCES = {
    2024: ("01_Actual_Adoption_Q2_2024", "33100825"),
    2025: ("02_Actual_Adoption_Q2_2025", "33101004"),
    2026: ("03_Actual_Adoption_Q2_2026", "33101167"),
}
APPROVED_INPUT_MANIFEST = Path(__file__).resolve().parent.parent / "config" / "W1-01_approved_inputs.json"
MEASURE = "Use of artificial intelligence (AI) by businesses or organizations in producing goods or delivering services over the last 12 months"
RESPONSE = "Yes, business used AI for producing goods or delivering services over the last 12 months"
EXPECTED = {
    2024: {"A": 118, "B": 34, "C": 29, "D": 13, "E": 7, "F": 5, "..": 2},
    2025: {"A": 86, "B": 35, "C": 25, "D": 21, "E": 32, "F": 7, "..": 2},
    2026: {"A": 38, "B": 40, "C": 45, "D": 43, "E": 26, "F": 16},
}
EXPECTED_ZEROS = {2024: 53, 2025: 37, 2026: 23}
CLASSES = {
    "quality_A_D": ("A-D: primary + sensitivity", "#b9dfce", "AD"),
    "quality_E": ("E: sensitivity only", "#f5d68a", "E"),
    "unreliable_F": ("F: too unreliable to publish", "#deb7c7", "F"),
    "unavailable": ("..: unavailable", "#d6dde4", ".."),
    "structurally_absent": ("X: source row absent", "#ffffff", "X"),
}
FIELDS = (
    "geography_code", "geography", "industry_code", "industry", "survey_year",
    "survey_cycle", "measure_id", "source_table", "source_coordinate", "source_dguid",
    "source_row_present", "source_quality_flag", "coverage_class", "numeric_available",
    "published_value_percent", "retained_primary_single_year", "retained_sensitivity_single_year",
    "exclusion_reason", "predictive_transition_eligibility",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def classify(value, flag, present=True):
    """Reject contradictions rather than inferring or replacing source flags."""
    if not present:
        require(value == "" and flag == "", "Absent row must not contain source evidence")
        return "structurally_absent", False, False, False, "source_row_absent"
    require(flag in {"A", "B", "C", "D", "E", "F", ".."}, f"Unexpected quality flag: {flag!r}")
    if flag in {"F", ".."}:
        require(value == "", f"Unexpected numeric value for {flag}")
        return ("unreliable_F" if flag == "F" else "unavailable", False, False, False,
                "too_unreliable_to_publish" if flag == "F" else "not_available")
    require(value != "", f"Missing numeric estimate for quality {flag}")
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid numeric estimate: {value!r}") from exc
    require(number.is_finite() and 0 <= number <= 100, f"Invalid percentage: {value}")
    if flag == "E":
        return "quality_E", True, False, True, "quality_E_primary_exclusion"
    return "quality_A_D", True, True, True, ""


def metadata_dimensions(text, year):
    rows = list(csv.reader(io.StringIO(text)))
    require(len(rows) > 1 and str(year) in rows[1][0] and "second quarter" in rows[1][0],
            "Metadata title must identify the expected Q2 year")
    geos = {r[2].strip("[]"): r[1] for r in rows
            if len(r) >= 5 and r[0] == "1" and r[2].startswith("[") and r[2] != "[11124]"}
    industries = {r[2].strip("[]"): r[1] for r in rows
                  if len(r) >= 5 and r[0] == "2" and r[2].startswith("[") and r[4] == "1"}
    require(geos == GEOGRAPHIES, "Source geography membership differs from approved universe")
    require(industries == INDUSTRIES, "Source industry membership differs from approved universe")
    return geos, industries


def select_observations(rows, year):
    selected = {}
    industry_labels = {f"{name} [{code}]": code for code, name in INDUSTRIES.items()}
    geography_codes = {v: k for k, v in GEOGRAPHIES.items()}
    for row in rows:
        require(row["REF_DATE"] == str(year), "Unexpected source reference year")
        if (row["GEO"] not in geography_codes or
                row["Business characteristics"] not in industry_labels or row[MEASURE] != RESPONSE):
            continue
        require(row["UOM"] == "Percent" and row["SCALAR_FACTOR"] == "units",
                "Unexpected unit or scalar for selected adoption estimate")
        key = (geography_codes[row["GEO"]], industry_labels[row["Business characteristics"]], year)
        require(key not in selected, f"Duplicate selected source key: {key}")
        require(bool(row["COORDINATE"]) and bool(row["DGUID"]), "Missing source locator")
        classify(row["VALUE"], row["STATUS"])
        selected[key] = row
    return selected


def construct_matrix(observations):
    candidates = set(product(GEOGRAPHIES, INDUSTRIES, YEARS))
    require(set(observations) <= candidates, "Observation outside approved universe")
    matrix = []
    for year, geo, industry in product(YEARS, GEOGRAPHIES, INDUSTRIES):
        source = observations.get((geo, industry, year))
        present = source is not None
        value, flag = (source["VALUE"], source["STATUS"]) if present else ("", "")
        category, numeric, primary, sensitivity, reason = classify(value, flag, present)
        matrix.append(dict(zip(FIELDS, (
            geo, GEOGRAPHIES[geo], industry, INDUSTRIES[industry], year, "Q2",
            "past_12_month_actual_AI_use", SOURCES[year][1], source["COORDINATE"] if present else "",
            source["DGUID"] if present else "", present, flag, category, numeric, value,
            primary, sensitivity, reason, "not_assessed_W1_02",
        ))))
    return matrix


def reconcile(matrix, observations, strict_snapshot=True):
    keys = [(r["geography_code"], r["industry_code"], r["survey_year"]) for r in matrix]
    require(len(matrix) == 624 and len(set(keys)) == 624, "Expected 624 unique candidate rows")
    require(set(keys) == set(product(GEOGRAPHIES, INDUSTRIES, YEARS)), "Candidate grid mismatch")
    for row, key in zip(matrix, keys):
        source = observations.get(key)
        require(row["source_row_present"] == (source is not None), f"Presence mismatch: {key}")
        if source is not None:
            require(row["published_value_percent"] == source["VALUE"] and
                    row["source_quality_flag"] == source["STATUS"], f"Source evidence altered: {key}")
        expected = classify(row["published_value_percent"], row["source_quality_flag"], source is not None)
        actual = tuple(row[k] for k in ("coverage_class", "numeric_available", "retained_primary_single_year",
                                       "retained_sensitivity_single_year", "exclusion_reason"))
        require(actual == expected, f"Classification mismatch: {key}")
    by_year = {}
    for year in YEARS:
        subset = [r for r in matrix if r["survey_year"] == year]
        source = [r for k, r in observations.items() if k[2] == year]
        flags = Counter(r["source_quality_flag"] for r in subset if r["source_row_present"])
        require(len(subset) == 208, f"Expected 208 rows for {year}")
        require(flags == Counter(r["STATUS"] for r in source), f"Source flag reconciliation failed: {year}")
        zeros = sum(r["numeric_available"] and Decimal(r["published_value_percent"]) == 0 for r in subset)
        require(zeros == sum(r["VALUE"] != "" and Decimal(r["VALUE"]) == 0 for r in source),
                f"Zero reconciliation failed: {year}")
        if strict_snapshot:
            require(flags == Counter(EXPECTED[year]), f"Approved snapshot quality totals differ: {year}")
            require(zeros == EXPECTED_ZEROS[year], f"Approved snapshot zero count differs: {year}")
        counts = dict(Counter(r["coverage_class"] for r in subset))
        by_year[str(year)] = {"candidate_keys": len(subset), "source_rows": len(source),
                              "quality_flags": dict(sorted(flags.items())), "coverage_classes": counts,
                              "numeric_available": sum(r["numeric_available"] for r in subset),
                              "retained_primary": sum(r["retained_primary_single_year"] for r in subset),
                              "retained_sensitivity": sum(r["retained_sensitivity_single_year"] for r in subset),
                              "published_zeros": zeros}
    margins = {}
    for field in ("geography_code", "industry_code"):
        margins[field] = {code: dict(Counter(r["coverage_class"] for r in matrix if r[field] == code))
                          for code in (GEOGRAPHIES if field == "geography_code" else INDUSTRIES)}
    return {"validation_passed": True, "candidate_keys": 624, "annual_denominator": 208,
            "primary_retained": sum(r["retained_primary_single_year"] for r in matrix),
            "numeric_available": sum(r["numeric_available"] for r in matrix),
            "published_zeros": sum(y["published_zeros"] for y in by_year.values()),
            "by_year": by_year, "marginal_classifications": margins,
            "denominator_note": "13 provinces/territories x 16 CSBC industries x 3 Q2 survey years. "
                                "Not calendar-year adoption and not predictive transition eligibility."}


def validate_approved_inputs(source_root):
    """Enforce independently pinned bytes before parsing any external input."""
    approved = json.loads(APPROVED_INPUT_MANIFEST.read_text(encoding="utf-8"))
    require(approved.get("schema_version") == 1, "Unsupported approved-input manifest schema")
    expected_paths = {f"{folder}/{table}{suffix}" for folder, table in SOURCES.values()
                      for suffix in (".csv", "_MetaData.csv")} | {"Inventario.csv"}
    records = approved.get("inputs", [])
    paths = [r["relative_path"] for r in records]
    require(len(paths) == len(set(paths)) and set(paths) == expected_paths,
            "Approved-input manifest must pin exactly the six source files and inventory")
    # Validate data and metadata first; a revised inventory cannot conceal a changed estimate.
    for record in sorted(records, key=lambda r: r["relative_path"] == "Inventario.csv"):
        relative = record["relative_path"]
        path = Path(source_root) / relative
        require(path.is_file(), f"Required approved input missing: {relative}")
        observed = sha256(path)
        require(observed == record["sha256"],
                f"Approved input SHA-256 mismatch: {relative}; expected {record['sha256']}, observed {observed}")
        if "bytes" in record:
            require(path.stat().st_size == record["bytes"], f"Approved input size mismatch: {relative}")
    return approved


def load_sources(source_root):
    source_root = Path(source_root)
    approved = validate_approved_inputs(source_root)
    inventory_path = source_root / "Inventario.csv"
    with inventory_path.open(encoding="utf-8-sig", newline="") as stream:
        inventory = {(r["Dataset"], r["Archivo"]): r for r in csv.DictReader(stream)}
    observations, provenance = {}, []
    required = {"REF_DATE", "GEO", "DGUID", "Business characteristics", MEASURE,
                "UOM", "SCALAR_FACTOR", "COORDINATE", "VALUE", "STATUS"}
    for year, (folder, table) in SOURCES.items():
        for name in (f"{table}.csv", f"{table}_MetaData.csv"):
            path = source_root / folder / name
            require(path.is_file(), f"Required source file missing: {folder}/{name}")
            reference = inventory.get((folder, name))
            require(reference is not None, f"Missing inventory entry: {folder}/{name}")
            digest = sha256(path)
            require(digest == reference["SHA256"] and path.stat().st_size == int(reference["Bytes"]),
                    f"Input integrity mismatch: {folder}/{name}")
            provenance.append({"relative_path": f"{folder}/{name}", "bytes": path.stat().st_size,
                               "sha256": digest, "source_url": reference["Fuente"]})
        metadata_dimensions((source_root / folder / f"{table}_MetaData.csv").read_text(encoding="utf-8-sig"), year)
        with (source_root / folder / f"{table}.csv").open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            require(required <= set(reader.fieldnames or []), f"Required columns missing: {table}")
            observations.update(select_observations(reader, year))
    return observations, {"inventory_sha256": sha256(inventory_path), "inputs": provenance,
                          "approved_snapshot_id": approved["snapshot_id"],
                          "approved_input_manifest": "config/W1-01_approved_inputs.json",
                          "approved_input_manifest_sha256": sha256(APPROVED_INPUT_MANIFEST),
                          "python_version": platform.python_version(), "pipeline": "W1-01/Q2-single-year-v2",
                          "implementation_sha256": sha256(Path(__file__)),
                          "retrieval_date": "not established by local inventory; hashes identify snapshot"}


def heatmap_svg(matrix):
    lookup = {(r["survey_year"], r["geography_code"], r["industry_code"]): r for r in matrix}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1620" height="650" viewBox="0 0 1620 650" role="img" aria-labelledby="title description">',
             '<title id="title">Q2 actual AI adoption: segment coverage</title>',
             '<desc id="description">Three panels of 13 provinces and territories by 16 industries. Cell labels show published quality coverage, never adoption levels.</desc>',
             '<rect width="1620" height="650" fill="white"/>',
             '<g font-family="Arial, sans-serif" fill="#172a3a">']
    def text(x, y, label, size=14, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}">{html.escape(label)}</text>')
    text(24, 30, "Q2 actual AI adoption - retained/excluded segment coverage", 23)
    text(24, 53, "Published aggregate estimates; cell colors indicate quality/availability, not adoption rates.")
    for gi, (geo, name) in enumerate(GEOGRAPHIES.items()):
        text(218, 123 + gi * 28, name, 13, "end")
    for yi, year in enumerate(YEARS):
        left = 232 + yi * 458
        text(left + 208, 78, f"Q2 {year} (208 candidate keys)", 17, "middle")
        for ii, industry in enumerate(INDUSTRIES):
            x = left + ii * 27
            text(x + 12, 99, industry, 9, "middle")
            for gi, geo in enumerate(GEOGRAPHIES):
                row = lookup[(year, geo, industry)]
                label, color, code = CLASSES[row["coverage_class"]]
                y = 106 + gi * 28
                tip = f"{GEOGRAPHIES[geo]} / {INDUSTRIES[industry]} / Q2 {year}: {label}"
                parts.append(f'<rect x="{x}" y="{y}" width="25" height="26" fill="{color}" stroke="#74818b"><title>{html.escape(tip)}</title></rect>')
                text(x + 12, y + 17, code, 10, "middle")
    for i, (label, color, code) in enumerate(CLASSES.values()):
        x, y = 24 + (i % 3) * 530, 496 + (i // 3) * 28
        parts.append(f'<rect x="{x}" y="{y}" width="23" height="21" fill="{color}" stroke="#74818b"/>')
        text(x + 31, y + 16, label)
    text(24, 573, "Denominators: 13 provinces/territories x 16 CSBC industries = 208 per survey year; 624 across all three years.")
    text(24, 596, "Q2 survey years describe reported use in the previous 12 months, not calendar-year adoption. Valid numeric zeros are preserved.")
    text(24, 619, "A-D retention is for primary single-year coverage only; predictive temporal-transition eligibility is not assessed here.")
    text(24, 642, "Sources: Statistics Canada tables 33-10-0825-01, 33-10-1004-01 and 33-10-1167-01. Column codes are CSBC NAICS categories.", 12)
    parts.append("</g></svg>")
    return "\n".join(parts)


def write_outputs(matrix, report, manifest, output_dir=None):
    if output_dir is None:
        root = Path(__file__).resolve().parents[1] / "outputs"
        csv_path = root / "tables/coverage_matrix.csv"
        svg_path = root / "figures/coverage_heatmap.svg"
        report_path = root / "validation/q2_coverage_reconciliation.json"
        manifest_path = root / "validation/q2_coverage_manifest.json"
    else:
        output_dir = Path(output_dir)
        csv_path = output_dir / "coverage_matrix.csv"
        svg_path = output_dir / "coverage_heatmap.svg"
        report_path = output_dir / "coverage_reconciliation.json"
        manifest_path = output_dir / "coverage_manifest.json"
    for path in (csv_path, svg_path, report_path, manifest_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(matrix)
    # Reopen the exported CSV: check blanks, values, flags and all classifications survive serialization.
    with csv_path.open(encoding="utf-8", newline="") as stream:
        exported = list(csv.DictReader(stream))
    require(len(exported) == 624, "CSV export lost rows")
    require(all(all(out[field] == str(original[field]) for field in FIELDS)
                for out, original in zip(exported, matrix)), "CSV round-trip changed evidence")
    svg_path.write_text(heatmap_svg(matrix), encoding="utf-8")
    report["csv_round_trip_passed"] = True
    manifest["outputs_sha256"] = {
        os.path.relpath(path, manifest_path.parent).replace(os.sep, "/"): sha256(path)
        for path in (csv_path, svg_path)
    }
    for path, content in ((report_path, report), (manifest_path, manifest)):
        path.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build(source_root, output_dir=None):
    source_path = Path(source_root).resolve()
    destinations = ([Path(output_dir).resolve()] if output_dir is not None else
                    [Path(__file__).resolve().parents[1] / "outputs" / name
                     for name in ("tables", "figures", "validation")])
    for destination in destinations:
        require(not destination.resolve().is_relative_to(source_path),
                "Output directory must be outside raw source root")
    observations, manifest = load_sources(source_root)
    matrix = construct_matrix(observations)
    report = reconcile(matrix, observations)
    write_outputs(matrix, report, manifest, output_dir)
    for item in manifest["inputs"]:
        require(sha256(source_path / item["relative_path"]) == item["sha256"], "Raw input changed during execution")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True, help="Directory containing Inventario.csv and original source folders")
    parser.add_argument("--output-dir", type=Path, default=None, help="Default: tables, figures and validation under outputs; an explicit directory keeps a self-contained bundle")
    args = parser.parse_args()
    report = build(args.source_root, args.output_dir)
    print(json.dumps({k: report[k] for k in ("validation_passed", "candidate_keys", "primary_retained", "numeric_available", "published_zeros", "csv_round_trip_passed")}, indent=2))


if __name__ == "__main__":
    main()
