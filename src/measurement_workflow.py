"""Extract traceable source definitions without loading survey outcome values.

This builder reads archived metadata, CSV headers, and documented local code.
It does not execute the original analytical package or retrieve new datasets.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "src/config/us03_us04.json").read_text())
SOURCE = Path(os.environ.get("DAMO699_SOURCE_ARCHIVE", CONFIG["source_package"])).expanduser()
if not SOURCE.is_absolute():
    SOURCE = ROOT / SOURCE
FAMILIES = {
    "actual": ["33100825", "33101004", "33101167"],
    "planned": ["33100878", "33101045", "33101207"],
    "reasons": ["33100879", "33101046", "33101208"],
    "changes": ["33100881", "33101048", "33101210"],
    "counts": ["33100761", "33101014", "33101174"],
    "gdp": ["36100711"], "productivity": ["36100713"],
}
METHOD_URLS = {
    "2024Q2": "https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1538792",
    "2025Q2": "https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1566926",
    "2026Q2": "https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1584178",
    "2024Q3": "https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1541992",
    "2025Q3": "https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1574468",
    "2026Q3": "https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1586194",
}
RELEASES = {"2024Q2": "2024-05-27", "2025Q2": "2025-05-27", "2026Q2": "2026-05-27",
            "2024Q3": "2024-08-27", "2025Q3": "2025-08-27", "2026Q3": "2026-08-31"}
POPULATION = "Weighted CSBC domain estimates for active employer establishments in Canada; official excluded NAICS sectors/subsectors apply. Not an unweighted respondent percentage."
QUALITY = "Official SE bands (percentage points): A [0,2.5), B [2.5,5), C [5,7.5), D [7.5,10), E [10,15), F >=15; not CV or exact variance. A-D primary; E separate sensitivity; F too unreliable to publish; x confidential suppression; .. unavailable; ... not applicable; published numeric zero retained."


def write_csv(path: Path, rows: list[dict]) -> None:
    """Write an explicit UTF-8 schema for reproducible interchange.

    Parameters: path is an isolated output; rows have identical field names.
    Returns: None. Assumptions: rows is nonempty.
    Limitations: CSV contains definitions, not formatting or Excel formulas.
    """
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def extract_metadata(table: str, family: str, index: int) -> dict:
    """Recover source titles, notes and dimensions from original metadata.

    Parameters: table is the eight-digit ID, family its role, index its year slot.
    Returns: catalogue record with verifiable provenance and explicit gaps.
    Assumptions: metadata follows Statistics Canada's multi-section CSV layout.
    Limitations: archived notes verify a snapshot, not the latest website revision.
    """
    path = SOURCE / "data_raw" / f"{table}_MetaData.csv"
    rows = list(csv.reader(path.open(encoding="utf-8-sig")))
    cube = dict(zip(rows[0], rows[1]))
    note_start = next(i for i, row in enumerate(rows) if row and row[0] == "Note ID")
    notes = []
    for row in rows[note_start + 1:]:
        if row and row[0] == "Correction ID":
            break
        if row and row[0].isdigit() and len(row) > 1:
            # A few original note rows contain unescaped quotes; join fragments
            # rather than silently discarding the remainder of the source note.
            notes.append((row[0], ",".join(row[1:])))
    dimensions = []
    in_dimensions = False
    for row in rows:
        if row and row[0] == "Dimension ID":
            in_dimensions = len(row) > 1 and row[1] == "Dimension name"
            continue
        if in_dimensions and row and row[0].isdigit():
            dimensions.append(row[1])
    year = str(2024 + index) if family not in ["gdp", "productivity"] else "Multiple reference years; inspect metadata"
    quarter = "Q2" if family == "actual" else ("Q3" if family in ["planned", "reasons", "changes"] else "June" if family == "counts" else "Annual")
    cycle = year + quarter
    denominator = {
        "actual": "All in-scope establishments represented in the published domain; overall Yes response.",
        "planned": "All in-scope establishments represented in the published domain; overall planned-use Yes response. Application-type subrows are not the overall rate.",
        "reasons": "Conditional on establishments selecting No (no plans) to AI planning; overall unknown responses excluded; multiple responses need not sum to 100%.",
        "changes": "Conditional on establishments planning AI use; intended changes, not realized changes; multiple responses need not sum to 100%.",
        "counts": "Count of statistical locations with employees by source geography/NAICS; no survey respondent denominator.",
        "gdp": "Economic-account industry output; no CSBC respondent denominator.",
        "productivity": "Labour productivity is real GDP per hour worked in the defined economic-account population.",
    }[family]
    evidence = json.loads((ROOT / "outputs/validation/us03_us04/official_definition_checks.json").read_text())
    instrument = evidence["instruments"].get(cycle, {})
    return {
        "instrument_url": instrument.get("url", "Not a CSBC questionnaire measure"),
        "instrument_item": instrument.get("item", "Not applicable"),
        "verification_scope": "Relevant construct and routing checked; full invariance not claimed" if instrument else "Archived nonsurvey definition and unit-category projection checked; historical vintage pending",
        "table_id": table, "title": cube["Cube Title"], "family": family,
        "year": year, "quarter": quarter,
        "reference_period": f"{cube.get('Start Reference Period', '')} to {cube.get('End Reference Period', '')}",
        "dimensions": "; ".join(dimensions), "denominator": denominator,
        "population": POPULATION if family in ["actual", "planned", "reasons", "changes"] else "Separate administrative/economic population; broad code matches do not establish CSBC equivalence.",
        "collection_note": " ".join(text for _, text in notes if "collection" in text.lower()) or "Not stated in archived table notes; do not infer.",
        "conditioning_note": " ".join(text for _, text in notes if "Respondents were asked if" in text) or "Not applicable or not stated in archived notes.",
        "publication_date": RELEASES.get(cycle, "Pending official release verification; local timing audit is reported evidence only"),
        "methodology_url": METHOD_URLS.get(cycle, "Not a CSBC survey source"),
        "source_url": cube["URL"], "metadata_path": "SOURCE_ARCHIVE_NOT_INCLUDED/" + path.relative_to(SOURCE).as_posix(),
        "metadata_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "quality": QUALITY if family in ["actual", "planned", "reasons", "changes"] else "Do not apply CSBC A-F quality bands to this nonsurvey source.",
        "analytical_role": "Core lag/target; 2026 target values prohibited in Week 1" if family == "actual" else "Exploratory prior-cycle candidate only; not retained in Core" if family in ["planned", "counts"] else "Conditional descriptive context; excluded from prediction" if family in ["reasons", "changes"] else "Descriptive context only; current vintage/release timing not eligible for prediction",
        "status": "Archived metadata verified; analytical local package not published/reconciled",
        "unresolved": "Exact raw retrieval timestamp and shared-release identity pending; relevant questionnaire constructs checked; independent review pending.",
    }


def build_dictionary(catalogue: list[dict]) -> list[dict]:
    """Map used source measures and diagnostic fields to explicit definitions.

    Parameters: catalogue holds the seventeen verified metadata snapshots.
    Returns: long-form dictionary rows for source measures and diagnostic datasets.
    Assumptions: only fields actually used in Carlos's scoped workflow are mapped.
    Limitations: Fernando's final published schema reconciliation remains pending;
    unused legacy package fields are not falsely presented as fully documented.
    """
    rows = []
    for record in catalogue:
        definition = {"actual": "Reported AI use to produce goods/deliver services over the previous 12 months",
            "planned": "Intended AI use over the next 12 months",
            "reasons": "Named reason for not planning AI use",
            "changes": "Named organizational change planned when using AI",
            "counts": "Statistical locations with employees; Total, with employees",
            "gdp": "GDP at basic prices, Chained (2017) dollars",
            "productivity": "Labour productivity"}[record["family"]]
        row = dict(record)
        row.update(dataset="source_measure", variable=record["family"], definition=definition,
            source_column="VALUE", source_response="Overall Yes response only" if record["family"] in ["actual", "planned"] else "Named response category" if record["family"] in ["reasons", "changes"] else definition,
            unit="Percent (0-100); differences are percentage points" if record["family"] in ["actual", "planned", "reasons", "changes"] else "Locations" if record["family"] == "counts" else "Millions of chained 2017 dollars" if record["family"] == "gdp" else "Dollars per hour of work (real value added / hours); raw UOM Dollars, scalar units; base-year not independently certified",
            transformation="Source percentage preserved; no imputation" if record["family"] in ["actual", "planned", "reasons", "changes"] else "Source-specific filter; no growth-rate inference from Business Counts",
            missing_conventions=record["quality"],
            predictive_eligibility=record["analytical_role"],
            provenance="Archived metadata path/hash; official instrument item and source role recorded")
        rows.append(row)
    definitions = {
        "GEO": "Province/territory label. Canada total excluded.",
        "NAICS": "Broad industry code extracted from source label brackets; stored as text.",
        "segment_id": "GEO + '|' + NAICS; aggregate domain identifier, not a business identifier.",
        "Year": "Survey/reference cycle year; not a fixed twelve-month recall window.",
        "target_year": "Outcome cycle year: 2025 development or 2026 metadata-only temporal cohort.",
        "predictor_year": "Previous survey year, target_year minus one.",
        "actual_quality": "Published STATUS for overall Q2 actual-use estimate.",
        "planned_quality": "Published STATUS for overall Q3 planned-use estimate.",
        "target_quality": "Published STATUS for target-cycle overall Q2 actual-use estimate.",
        "lag_actual_quality": "Published STATUS for previous-cycle overall Q2 actual-use estimate.",
        "target_actual": "Overall Q2 2025 reported past-twelve-month use; never loaded for 2026.",
        "lag_actual": "Overall Q2 2024 use for development diagnostics; not loaded in test metadata.",
        "core_numeric": "Both required overall Q2 rates numeric. Recomputed for development; inherited for test metadata.",
        "core_AD": "core_numeric AND both required quality flags in A-D. Development recomputed; test inherited and quality-consistency checked.",
        "selection_category": "Exclusive precedence: retained A-D; otherwise nonnumeric; otherwise numeric E; otherwise other quality.",
        "has_F": "Either required rate has F status. Nonexclusive reason; do not sum with other reason flags.",
        "has_x": "Either required rate has confidentiality-suppression x status. Nonexclusive.",
        "has_unavailable": "Either required rate has '..' status. Nonexclusive.",
        "has_not_applicable": "Either required rate has '...' status. Nonexclusive.",
        "has_E": "Either required rate has E status. Nonexclusive; may coincide with nonnumeric other-cycle value.",
        "candidate_pairs": "Number of unique candidate domains within the stated transition/group.",
        "retained_pairs": "Sum of core_AD within the stated transition/group.",
        "numeric_pairs": "Sum of core_numeric within the stated transition/group.",
        "excluded_pairs": "candidate_pairs minus retained_pairs.",
        "retained_percent": "100 times retained_pairs divided by candidate_pairs.",
        "excluded_percent": "100 minus retained_percent.",
        "pairs": "Count within an exclusive selection category and transition.",
        "candidate_cells": "Count of panel keys in the stated year/quality category; not transition pairs.",
        "selection_group": "Retained when core_AD is True, otherwise Excluded; development only.",
        "observable_2025_outcomes": "Count of numeric target_actual values in the development selection group.",
        "mean_observed_2025_percent": "Unweighted mean of observable 2025 domain percentages in group; not a national or business-weighted estimate.",
        "median_observed_2025_percent": "Median of observable 2025 domain percentages in group; excludes unobservable outcomes.",
        "unobservable_2025_outcomes": "candidate_pairs minus observable_2025_outcomes; no outcome reconstruction.",
    }
    schemas = {"development_input": CONFIG["development_allowlist"], "test_metadata_input": CONFIG["test_metadata_allowlist"],
               "panel_metadata_input": CONFIG["panel_metadata_allowlist"]}
    # Dictionary also covers every exported diagnostic-table field, from headers
    # only. This does not read output or held-out numerical outcomes.
    for path in sorted((ROOT / "outputs/tables").glob("selection_*.csv")):
        with path.open() as handle:
            schemas[path.name] = next(csv.reader(handle))
    for dataset, columns in schemas.items():
        for column in columns:
            if column not in definitions:
                raise ValueError(f"Unmapped diagnostic field: {dataset}/{column}")
            row = {key: "Not applicable to derived diagnostic field" for key in rows[0]}
            row.update(dataset=dataset, variable=column, definition=definitions[column],
                table_id="33100825;33101004;33101167" if "planned" not in column else "33100878;33101045;33101207",
                family="Diagnostic metadata / derived field", source_column=column,
                source_response="Overall actual-use Yes response; only status/eligibility in 2026",
                unit="Percent" if "percent" in column or column in ["target_actual", "lag_actual"] else "Year" if "year" in column.lower() else "Domain count" if column in ["candidate_pairs", "retained_pairs", "numeric_pairs", "excluded_pairs", "pairs", "candidate_cells", "observable_2025_outcomes", "unobservable_2025_outcomes"] else "Identifier, category or Boolean as defined",
                population="Aggregate province/territory-industry domains; not businesses or respondents",
                denominator="Explicit candidate domains for the stated year/group (208 per transition; 624 panel keys over three years); observed means use observed counts only",
                transformation=definitions[column], year="2024-2026 identifiers/quality; numerical adoption outcomes restricted to development",
                quarter="Q2 actual; Q3 only for planned_quality metadata", quality=QUALITY,
                predictive_eligibility="Diagnostic only; no predictive model is fitted or selected",
                analytical_role="Selection/measurement diagnostic", status="Local implementation verified; shared schema reconciliation pending",
                source_url="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401",
                provenance="Local package projections recorded in outputs/validation/us03_us04/selection_validation.json",
                unresolved="Fernando's published input schema and shared version pending",
                missing_conventions=QUALITY)
            # Narrow provenance by cycle and field instead of citing the 2025
            # actual-use table for every variable. No source values are read.
            planned = column == "planned_quality"
            tables = FAMILIES["planned" if planned else "actual"]
            if column in {"lag_actual", "lag_actual_quality"} and dataset == "development_input":
                tables = [FAMILIES["actual"][0]]
            elif column in {"target_actual", "target_quality"} and dataset == "development_input":
                tables = [FAMILIES["actual"][1]]
            elif column == "lag_actual_quality" and dataset == "test_metadata_input":
                tables = [FAMILIES["actual"][1]]
            elif column == "target_quality" and dataset == "test_metadata_input":
                tables = [FAMILIES["actual"][2]]
            elif dataset == "development_input" or "observed" in dataset:
                tables = FAMILIES["actual"][:2]
            elif dataset == "test_metadata_input":
                tables = FAMILIES["actual"][1:]
            sources = [record for record in catalogue if record["table_id"] in tables]
            row.update(table_id=";".join(tables),
                source_url="; ".join(record["source_url"] for record in sources),
                title="Derived from: " + "; ".join(record["title"] for record in sources),
                dimensions="Province/territory x industry x survey/transition cycle; grouping fields as defined",
                instrument_url="; ".join(record["instrument_url"] for record in sources),
                instrument_item="; ".join(record["instrument_item"] for record in sources),
                verification_scope="Underlying overall construct checked; local derived rules validated; Fernando reconciliation pending",
                methodology_url="; ".join(record["methodology_url"] for record in sources),
                metadata_path="; ".join(record["metadata_path"] for record in sources),
                metadata_sha256="; ".join(record["metadata_sha256"] for record in sources),
                publication_date="; ".join(record["publication_date"] for record in sources),
                reference_period="Source survey cycles; see year-specific source_measure records",
                collection_note="; ".join(record["collection_note"] for record in sources),
                conditioning_note="No conditional Q3 reason/change population enters these diagnostics",
                source_response="Overall planned-use Yes; STATUS only" if planned else "Overall actual-use Yes; metadata only for 2026")
            count_fields = {"candidate_pairs", "retained_pairs", "numeric_pairs", "excluded_pairs", "pairs", "candidate_cells", "observable_2025_outcomes", "unobservable_2025_outcomes"}
            boolean_fields = {"core_numeric", "core_AD", "has_F", "has_x", "has_unavailable", "has_not_applicable", "has_E"}
            quality_fields = {"actual_quality", "planned_quality", "target_quality", "lag_actual_quality"}
            if column in {"target_actual", "lag_actual"}:
                denominator = "Calibrated in-scope employer-establishment population within the source domain; not respondent count"
                unit = "Percent (0-100)"
            elif column in {"retained_percent", "excluded_percent"}:
                denominator = "candidate_pairs in the same transition and geography/industry group; 208 only for the full transition"
                unit = "Percent of candidate domain pairs (0-100)"
            elif column in {"mean_observed_2025_percent", "median_observed_2025_percent"}:
                denominator = "observable_2025_outcomes in the same retained/excluded development group; no business weighting"
                unit = "Percent (0-100); summary of domain percentages"
            else:
                denominator = "Not a ratio: domain count, identifier, category or Boolean as defined"
                unit = "Domain cells" if column == "candidate_cells" else "Domain pairs" if column in count_fields else "Boolean" if column in boolean_fields else "Published quality/suppression code" if column in quality_fields else "Year" if "year" in column.lower() else "Text category or identifier"
            row.update(denominator=denominator, unit=unit,
                population=POPULATION if column in {"target_actual", "lag_actual"} else "Aggregate domain metadata/statistic; not respondent microdata",
                quarter="Q3 planned-use status" if planned else "Q2 overall actual-use / transition diagnostic",
                quality=QUALITY if column in quality_fields else "Source-quality restrictions inherited; this derived field has no independent A-F precision grade",
                missing_conventions=QUALITY if column in quality_fields or column in {"target_actual", "lag_actual"} else "Counts/flags are derived; unknown source outcomes are not replaced by zero")
            # Keep a uniform schema: additional fields are added to all rows below.
            rows.append(row)
    columns = list(dict.fromkeys(key for row in rows for key in row))
    return [{column: row.get(column, "Not applicable") for column in columns} for row in rows]


def execute_measurement() -> None:
    """Save catalogue/dictionary and provenance checks without changing inputs.

    Parameters: none. Returns: None.
    Assumptions: sources are the recorded local archive.
    Limitations: neither publication nor independent acceptance is implied.
    """
    catalogue = [extract_metadata(table, family, index) for family, tables in FAMILIES.items()
                 for index, table in enumerate(tables)]
    dictionary = build_dictionary(catalogue)
    records = []
    for path in sorted(SOURCE.rglob("*")):
        if path.is_file():
            records.append({"source_path": "SOURCE_ARCHIVE_NOT_INCLUDED/" + path.relative_to(SOURCE).as_posix(), "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "operation": "byte fingerprint only; not outcome analysis"})
    # Preserve the initial fingerprint baseline. Regeneration must detect source
    # drift, never overwrite its own evidence with the changed source hashes.
    baseline = ROOT / "outputs/validation/us03_us04/input_fingerprints.csv"
    if baseline.exists():
        original = {row["source_path"]: row["sha256"] for row in csv.DictReader(baseline.open())}
        current = {row["source_path"]: row["sha256"] for row in records}
        if current != original:
            raise ValueError("Source archive differs from the original fingerprint baseline")
    else:
        write_csv(baseline, records)
    write_csv(ROOT / "docs/US-04_source_measurement_catalogue.csv", catalogue)
    write_csv(ROOT / "docs/US-04_data_dictionary.csv", dictionary)
    checks = {"metadata_tables": len(catalogue), "dictionary_rows": len(dictionary),
        "duplicate_dataset_variable_rows": len(dictionary) - len({(x["dataset"],x["variable"],x["table_id"]) for x in dictionary}),
        "raw_outcome_data_loaded_by_measurement_builder": False,
        "shared_schema_reconciled": False,
        "period_methodology_urls": METHOD_URLS,
        "unresolved": ["Original retrieval timestamps", "Fernando's published final column mapping", "Full invariance is not established by relevant-module comparison", "Nonsurvey historical release/vintage proof and productivity base-year remain unverified"]}
    (ROOT / "outputs/validation/us03_us04/measurement_validation.json").write_text(json.dumps(checks, indent=2))
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    execute_measurement()
