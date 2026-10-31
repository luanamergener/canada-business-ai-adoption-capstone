"""Week 2 preliminary eligibility for the 2024 to 2025 Q2 actual-use transition.

Use the published data_audit.load_table interface and its pinned source registry.
Only tables 33100825 (2024) and 33101004 (2025) are requested. No coverage matrix,
Q3 planned-use table, 2026 observation file, model fitting or scoring is required.
The output describes published region/industry cells, not individual businesses.

From a repository containing Carlos's data_audit.py and config:
    python -m src.transition_dataset --source-root PATH_TO_SOURCE_PACKAGE

For this standalone file, add --audit-src-dir PATH_TO_CARLOS_SRC. The source root
must contain data/raw/33100825.csv and data/raw/33101004.csv. Paths are explicit;
the module never searches for or downloads sources. Python 3.10+; standard library.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import importlib.util
import json
import math
import re
from collections import Counter
from pathlib import Path
from statistics import mean


SOURCE_TABLES = {"2024": "33100825", "2025": "33101004"}
GEOGRAPHIES = {
    "10": "Newfoundland and Labrador", "11": "Prince Edward Island",
    "12": "Nova Scotia", "13": "New Brunswick", "24": "Quebec", "35": "Ontario",
    "46": "Manitoba", "47": "Saskatchewan", "48": "Alberta",
    "59": "British Columbia", "60": "Yukon", "61": "Northwest Territories", "62": "Nunavut",
}
INDUSTRIES = ("11", "21", "23", "31-33", "41", "44-45", "48-49", "51",
              "52", "53", "54", "56", "62", "71", "72", "81")
MEASURE = ("Use of artificial intelligence (AI) by businesses or organizations "
           "in producing goods or delivering services over the last 12 months")
YES_RESPONSE = "Yes, business used AI for producing goods or delivering services over the last 12 months"
EXPECTED_COUNTS = {"candidates": 208, "primary": 156, "sensitivity": 193}
ROOT = Path(__file__).resolve().parent
if ROOT.name == "src":
    ROOT = ROOT.parent


def _load_audit_module(audit_src_dir=None):
    """Import the shared loader without changing it or falling back to raw reads."""
    if audit_src_dir is not None:
        path = Path(audit_src_dir).resolve() / "data_audit.py"
        spec = importlib.util.spec_from_file_location("week2_shared_data_audit", path)
        if spec is None or spec.loader is None:
            raise ValueError("Cannot load the supplied data_audit.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    name = f"{__package__}.data_audit" if __package__ else "data_audit"
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name != name:
            raise
        raise ValueError("Shared data_audit.py is required. Use the project src folder "
                         "or pass --audit-src-dir explicitly.") from exc


def _classify(value, flag):
    """Check numeric availability as well as quality; preserve observed zeros."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = None
    if number is not None and (not math.isfinite(number) or not 0 <= number <= 100):
        raise ValueError("Actual-use estimate must be a finite percentage from 0 to 100")
    if flag in ("A", "B", "C", "D", "E"):
        if number is None:
            raise ValueError("Published quality flag without a numeric estimate")
        return ("quality_E" if flag == "E" else "quality_A_D"), number
    classes = {"F": "unreliable_F", "..": "unavailable", "x": "suppressed",
               "...": "not_applicable"}
    if flag not in classes or number is not None:
        raise ValueError("Unexpected actual-use value/quality combination")
    return classes[flag], None


def extract_actual_records(rows, year, table):
    """Select the overall Yes response at the explicit 13 by 16 study grain."""
    if year not in SOURCE_TABLES or SOURCE_TABLES[year] != table:
        raise ValueError("Week 2 input must be Q2 actual use for 2024 or 2025")
    by_name = {name: code for code, name in GEOGRAPHIES.items()}
    selected = {}
    for row in rows:
        if row["REF_DATE"] != year:
            raise ValueError("Unexpected reference year in actual-use source")
        if row[MEASURE] != YES_RESPONSE:
            continue
        geography_code = by_name.get(row["GEO"])
        label = row["Business characteristics"].strip()
        match = re.search(r"\[([0-9-]+)\]$", label)
        industry_code = match.group(1) if match else None
        if geography_code is None or industry_code not in INDUSTRIES:
            continue
        key = geography_code, industry_code
        if key in selected:
            raise ValueError(f"Duplicate actual-use source key: {table}, {key}")
        if row["DGUID"] != "2021A0002" + geography_code:
            raise ValueError("Geography label and DGUID disagree")
        if (row["UOM"] != "Percent" or row["SCALAR_FACTOR"] != "units"
                or row["SCALAR_ID"] != "0"):
            raise ValueError("Unexpected actual-use unit or scalar")
        quality_class, number = _classify(row["VALUE"], row["STATUS"])
        selected[key] = {
            "geography": row["GEO"], "industry": label[:match.start()].strip(),
            "flag": row["STATUS"], "class": quality_class, "value": number,
            "source_table": table, "source_coordinate": row["COORDINATE"],
            "source_dguid": row["DGUID"],
        }
    expected = {(g, i) for g in GEOGRAPHIES for i in INDUSTRIES}
    if selected.keys() != expected:
        raise ValueError(f"{table}: expected all 208 unique in-scope cells; "
                         f"missing={len(expected - selected.keys())}, "
                         f"extra={len(selected.keys() - expected)}")
    return selected


def load_actual_year(year, *, source_root, audit, registry):
    """Request one pre-2026 source through Carlos's integrity-checked loader."""
    if year not in SOURCE_TABLES:
        raise ValueError("Only 2024 and 2025 are in this Week 2 assessment")
    table = SOURCE_TABLES[year]
    contract = registry[table]
    if (contract["family"] != "actual" or contract["reference_years"] != [year]
            or contract["access"] != "pre2026_observations"):
        raise ValueError("Source registry does not match the Week 2 actual-use contract")
    with audit.load_table(table, source_root=source_root, registry=registry,
                          raw_subdir="data/raw") as reader:
        columns = tuple(reader.fieldnames)
        records = list(reader)
    diagnostics = audit.audit_source_rows(records, columns, contract)
    if diagnostics["status"] != "PASSED_STRUCTURAL":
        raise ValueError(f"{table}: shared source audit failed: {diagnostics['errors']}")
    return extract_actual_records(records, year, table), {
        "year": year, "table_id": table, "csv_sha256": contract["csv_sha256"],
        "raw_rows_checked": diagnostics["row_count"], "selected_cells": 208,
        "source_url": contract["source_url"],
    }


def build_eligibility(predictors, targets):
    """Return all candidate keys, including ineligible pairs and their reasons."""
    expected = {(g, i) for g in GEOGRAPHIES for i in INDUSTRIES}
    if predictors.keys() != expected or targets.keys() != expected:
        raise ValueError("Both endpoint tables must contain the same 208 study keys")
    rows = []
    for g in GEOGRAPHIES:
        for i in INDUSTRIES:
            p, t = predictors[g, i], targets[g, i]
            if p["industry"] != t["industry"]:
                raise ValueError(f"Review changed industry labels before joining code {i}")
            p_ok, t_ok = p["class"] == "quality_A_D", t["class"] == "quality_A_D"
            reason = ("" if p_ok and t_ok else "both_ineligible" if not p_ok and not t_ok
                      else "predictor_only_ineligible" if not p_ok else "target_only_ineligible")
            row = {
                "transition_id": f"core:{g}:{i}:2024:2025", "transition": "2024_2025",
                "role": "development", "geography_code": g, "geography": p["geography"],
                "industry_code": i, "industry": p["industry"],
                "predictor_year": "2024", "target_year": "2025",
                "eligible_primary": p_ok and t_ok,
                "eligible_sensitivity": all(x["class"] in ("quality_A_D", "quality_E") for x in (p, t)),
                "exclusion_reason": reason,
            }
            for endpoint, record in (("predictor", p), ("target", t)):
                row.update({f"{endpoint}_flag": record["flag"],
                            f"{endpoint}_class": record["class"],
                            f"{endpoint}_numeric_available": record["value"] is not None,
                            f"{endpoint}_source_table": record["source_table"],
                            f"{endpoint}_source_coordinate": record["source_coordinate"],
                            f"{endpoint}_source_dguid": record["source_dguid"]})
            rows.append(row)
    return rows


def check_controls(rows, expected=EXPECTED_COUNTS):
    """Reconcile calculated totals with prior counts; never force sample sizes."""
    ids = [r["transition_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate transition IDs")
    counts = {"candidates": len(rows), "primary": sum(r["eligible_primary"] for r in rows),
              "sensitivity": sum(r["eligible_sensitivity"] for r in rows)}
    if counts != expected:
        raise ValueError(f"Observed totals {counts} differ from reference {expected}. "
                         "Investigate the inputs/rules; no rows were forced or dropped.")
    return counts


def summarize(rows):
    groups = [("overall", "all", "All study segments", rows)]
    groups += [("geography", g, name, [r for r in rows if r["geography_code"] == g])
               for g, name in GEOGRAPHIES.items()]
    groups += [("industry", i, next(r["industry"] for r in rows if r["industry_code"] == i),
                [r for r in rows if r["industry_code"] == i]) for i in INDUSTRIES]
    result = []
    for dimension, code, label, subset in groups:
        n_primary = sum(r["eligible_primary"] for r in subset)
        n_sensitivity = sum(r["eligible_sensitivity"] for r in subset)
        result.append({"transition": "2024_2025", "dimension": dimension, "code": code,
                       "category": label, "candidates": len(subset),
                       "eligible_primary": n_primary, "eligible_sensitivity": n_sensitivity,
                       "sensitivity_only": n_sensitivity - n_primary,
                       "excluded_primary": len(subset) - n_primary})
    return result


def modeling_limitations(rows, targets, summary):
    retained = [targets[r["geography_code"], r["industry_code"]] for r in rows if r["eligible_primary"]]
    excluded = [targets[r["geography_code"], r["industry_code"]] for r in rows if not r["eligible_primary"]]
    observed = [r for r in excluded if r["value"] is not None]
    e_count = sum(r["class"] == "quality_E" for r in observed)
    observed_mean = f"{mean(r['value'] for r in observed):.1f}%" if observed else "not available"
    retained_mean = f"{mean(r['value'] for r in retained):.1f}%" if retained else "not available"
    sparse = min((s for s in summary if s["dimension"] != "overall"),
                 key=lambda s: (s["eligible_primary"], s["dimension"], s["code"]))
    items = [
        ("Preliminary Week 2 assessment", "Only 2024 to 2025 Q2 actual-use eligibility is assessed.",
         "The 2025 to 2026 transition is deferred. No 2026 file or outcome-bearing coverage matrix is opened."),
        ("One development transition", "Two observed years provide one year-to-year development transition.",
         "This assessment cannot demonstrate predictive performance, temporal stability or long-term trends."),
        ("Sample restricted by quality", f"{len(retained)} of {len(rows)} candidate pairs meet A-D at both endpoints; "
         f"{len(excluded)} pairs do not.",
         "A-E eligibility is a separate sensitivity sample, including the primary pairs; it is not model validation."),
        ("Observed difference between retained and excluded segments",
         f"Unweighted 2025 segment means: {retained_mean} among {len(retained)} retained pairs; "
         f"{observed_mean} among {len(observed)} excluded pairs with an observed rate. "
         f"{len(excluded)-len(observed)} excluded rates are not published; {e_count} observed excluded rates have quality E.",
         "This descriptive comparison mixes quality groups and excludes unknown outcomes. "
         "It does not establish the missingness mechanism, cause of exclusion, national rates or population representativeness."),
        ("Sparse categories", f"Smallest primary category: {sparse['category']}, "
         f"{sparse['eligible_primary']} of {sparse['candidates']} candidate pairs.",
         "Regional and industry comparisons can be unstable; report actual subgroup counts."),
        ("Many potential coefficients", "One lag, 12 region indicators, 15 industry indicators and an intercept "
         f"would give 29 coefficients for {len(retained)} primary development pairs.",
         "Consider complexity and regularization during later development; no model is selected or fitted here."),
        ("Aggregate survey estimates", "Rows are published region-industry estimates, not sampled businesses; "
         "quality letters describe standard-error bands in the source metadata.",
         "Do not interpret cell counts as business counts, unweighted domain means as national estimates, "
         "or differences as individual-business or causal effects."),
    ]
    return [dict(limitation=title, evidence=evidence, implication=implication)
            for title, evidence, implication in items]


def _write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_transition_eligibility(*, source_root, tables_dir=None, audit_src_dir=None):
    """Shared entry point for main.py; validate inputs before writing outputs."""
    audit = _load_audit_module(audit_src_dir)
    registry = audit.source_registry()
    predictors, source_2024 = load_actual_year("2024", source_root=source_root, audit=audit, registry=registry)
    targets, source_2025 = load_actual_year("2025", source_root=source_root, audit=audit, registry=registry)
    rows = build_eligibility(predictors, targets)
    counts = check_controls(rows)
    summary = summarize(rows)
    limitations = modeling_limitations(rows, targets, summary)
    output = Path(tables_dir) if tables_dir is not None else ROOT / "outputs/tables"
    output.mkdir(parents=True, exist_ok=True)
    products = {"transition_eligibility_preliminary.csv": rows,
                "transition_eligibility_summary.csv": summary,
                "modeling_limitations.csv": limitations}
    for name, records in products.items():
        _write_csv(output / name, records)
    note = output / "modeling_limitations.md"
    note.write_text("# Week 2 preliminary transition assessment\n\n" + "\n\n".join(
        f"## {r['limitation']}\n\n{r['evidence']}\n\n{r['implication']}" for r in limitations) + "\n", encoding="utf-8")
    paths = [output / name for name in products] + [note]
    manifest = {
        "scope": "Week 2; 2024 to 2025 Q2 actual use; preliminary eligibility only",
        "counts": counts, "sources": [source_2024, source_2025],
        "shared_loader_sha256": hashlib.sha256(Path(audit.__file__).read_bytes()).hexdigest(),
        "module_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "shared_loader_used": True, "models_fitted": False,
        "input_boundary": "Only two explicitly requested pre-2026 observation files; no source directory scan",
        "scope_limitations": ["2025 to 2026 deferred", "Q3 planned use excluded from this task",
                              "Structural checks and count reconciliation do not establish independent acceptance"],
        "outputs": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
    }
    manifest_path = output / "transition_eligibility_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return paths + [manifest_path]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path,
                        help="Package/repository root containing data/raw and the two original CSVs")
    parser.add_argument("--output-root", type=Path, default=ROOT / "outputs/tables")
    parser.add_argument("--audit-src-dir", type=Path,
                        help="Explicit src folder containing the published data_audit.py and config")
    args = parser.parse_args()
    try:
        paths = build_transition_eligibility(source_root=args.source_root, tables_dir=args.output_root,
                                              audit_src_dir=args.audit_src_dir)
    except (ValueError, FileNotFoundError) as exc:
        parser.exit(1, f"Transition assessment stopped: {exc}\n")
    print(f"Saved {len(paths)} outputs for 2024 to 2025. No models fitted.")
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
