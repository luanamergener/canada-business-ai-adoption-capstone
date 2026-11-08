"""Week 2 eligibility and Week 3 development transitions for Q2 actual AI use.

Week 3: --panel, --lineage, --panel-manifest, --eligibility-reference,
--model-reference and --output-root read the explicit 2024–2025 handoff and
development-only references. No source discovery, 2026 file read, model fit,
or implicit dataset acceptance. See docs/week3_transition_dataset.md when integrated.

Legacy Week 2 source mode remains available and unchanged below:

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
import io
import json
import math
import re
import shutil
import tempfile
from collections import Counter
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from statistics import mean, median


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


# Week 3 reads the handoff files, never the preprocessing implementation.
# Keep the Week 2 source-facing functions above compatible with Carlos's builder.
PANEL_TO_TRANSITION = {"GEO": "geography_code", "NAICS": "industry_code"}
PANEL_FIELDS = ("GEO", "NAICS", "Year", "actual_use_pct", "actual_quality",
                "actual_value_state", "source_row_present")
LINEAGE_FIELDS = ("GEO", "NAICS", "Year", "source_table_id", "source_coordinate",
                  "source_dguid", "original_geography", "original_industry",
                  "original_status", "original_nonnumeric_symbol", "source_sha256",
                  "source_population_id", "source_unit", "source_scalar")
MODEL_FIELDS = ("transition_id", "geography_code", "industry_code", "predictor_year",
                "target_year", "prior_q2_adoption_percent", "next_q2_adoption_percent")
MODEL_PREDICTORS = ("geography_code", "industry_code", "prior_q2_adoption_percent")
SUMMARY_MEAN_FIELDS = ("mean_prior_adoption_percent", "mean_next_adoption_percent", "mean_change_pp")
STATE_FLAGS = {"numeric": tuple("ABCDE"), "quality_unpublished": ("F",),
               "confidentiality_suppressed": ("x",), "unavailable": ("..",),
               "not_applicable": ("...",), "structurally_absent": ("",)}
# Original VALUE symbols are distinct from STATUS quality flags. Match the
# reviewed Q2 lineage contract, including an unavailable VALUE with STATUS F.
STATE_SYMBOLS = {"numeric": ("",), "quality_unpublished": ("", ".."),
                 "confidentiality_suppressed": ("", "x"), "unavailable": ("", ".."),
                 "not_applicable": ("", "..."), "structurally_absent": ("",)}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def _input_bytes(path):
    path = Path(path)
    _require(path.is_file() and not path.is_symlink(), f"Regular input file required: {path}")
    return path.read_bytes()


def _csv_records(data, *, fields=None, label="CSV", ordered=True):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    header = reader.fieldnames or []
    _require(bool(header) and len(header) == len(set(header)), f"{label}: duplicate/missing columns")
    if fields is not None:
        matches = tuple(header) == tuple(fields) if ordered else set(header) == set(fields)
        _require(matches, f"{label}: unexpected columns or column order")
    records = list(reader)
    _require(all(None not in row and all(v is not None for v in row.values()) for row in records),
             f"{label}: malformed CSV row")
    return records


def _decimal_rate(token):
    try:
        number = Decimal(token)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Invalid numeric estimate") from exc
    _require(number.is_finite() and 0 <= number <= 100, "Estimate must be finite and within 0–100")
    return number


def _decimal_text(number):
    if number is None:
        return ""
    if number == 0:
        return "0"
    return format(number.normalize(), "f")


def _unique_records(records, fields, label):
    result = {}
    for row in records:
        key = tuple(row[field] for field in fields)
        _require(key not in result, f"{label}: duplicate key {key}")
        result[key] = row
    return result


def read_development_panel(*, panel_path, lineage_path, manifest_path):
    """Validate the handoff contract, not the original source audit or acceptance.

    Hash and parse the same bytes. Open only the three supplied handoff paths;
    never scan directories, import Carlos's modules, or follow source pointers.
    """
    paths = {role: Path(path) for role, path in
             (("panel", panel_path), ("lineage", lineage_path), ("manifest", manifest_path))}
    _require(len({p.resolve() for p in paths.values()}) == 3, "Distinct handoff files required")
    manifest_bytes = _input_bytes(paths["manifest"])
    manifest = json.loads(manifest_bytes)
    _require(isinstance(manifest, dict), "Panel manifest must be an object")
    config = manifest.get("configuration", {})
    _require(isinstance(config, dict), "Panel configuration must be an object")
    _require(config.get("years") == [2024, 2025], "Only the 2024–2025 development panel is permitted")
    for field, expected_keys in (("geography_keys", GEOGRAPHIES), ("industry_keys", INDUSTRIES)):
        keys = config.get(field)
        _require(isinstance(keys, list) and len(keys) == len(expected_keys) and
                 all(isinstance(key, str) for key in keys) and set(keys) == set(expected_keys),
                 f"Panel {field} must list each canonical string code exactly once")
    _require(type(manifest.get("dataset_frozen")) is bool and
             isinstance(manifest.get("status"), str) and bool(manifest["status"]),
             "Explicit input freeze status required")
    _require(not (manifest["status"] == "PROVISIONAL_NOT_ACCEPTED" and manifest["dataset_frozen"]),
             "Contradictory provisional/frozen status")
    provenance = manifest.get("provenance", {})
    _require(isinstance(provenance, dict), "Panel provenance must be an object")
    _require(provenance.get("scope") == "ACTUAL_DEVELOPMENT_ONLY_2024_2025" and
             provenance.get("protected_outcomes_accessed") is False,
             "Explicit development-only handoff scope required")
    sources = provenance.get("sources", [])
    _require(isinstance(sources, list) and len(sources) == 2 and
             all(isinstance(source, dict) for source in sources),
             "Exactly two development source references required")
    source_by_year = {}
    for source in sources:
        year = str(source.get("year"))
        _require(year in SOURCE_TABLES and year not in source_by_year and
                 source.get("source_table_id", source.get("table_id")) == SOURCE_TABLES[year] and
                 isinstance(source.get("source_csv_sha256"), str) and
                 re.fullmatch(r"[0-9a-f]{64}", source.get("source_csv_sha256", "")) is not None,
                 "Unexpected development source identity/fingerprint")
        source_by_year[year] = source
    _require(set(source_by_year) == set(SOURCE_TABLES), "Both development cycles required")
    raw = {"manifest": manifest_bytes}
    _require(isinstance(manifest.get("output_sha256"), dict), "Panel output fingerprints must be an object")
    for role in ("panel", "lineage"):
        path = paths[role]
        expected = manifest.get("output_sha256", {}).get(path.name)
        _require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected) is not None,
                 f"Manifest lacks fingerprint for {role}")
        raw[role] = _input_bytes(path)
        _require(_fingerprint(raw[role]) == expected, f"{role}: manifest hash mismatch")
    panel = _csv_records(raw["panel"], fields=PANEL_FIELDS, label="panel")
    # The producer's lineage schema is name-based; it does not fix column order.
    lineage = _csv_records(raw["lineage"], fields=LINEAGE_FIELDS, label="lineage", ordered=False)
    panel_by_key = _unique_records(panel, ("GEO", "NAICS", "Year"), "panel")
    lineage_by_key = _unique_records(lineage, ("GEO", "NAICS", "Year"), "lineage")
    expected_keys = {(g, i, y) for g in GEOGRAPHIES for i in INDUSTRIES for y in SOURCE_TABLES}
    _require(set(panel_by_key) == expected_keys and set(lineage_by_key) == expected_keys,
             "Panel and lineage must each contain the same complete 416-key development grid")
    labels = {}
    for origin in lineage:
        industry = origin["NAICS"]
        match = re.fullmatch(r"(.+?)\s*\[([0-9-]+)\]", origin["original_industry"].strip())
        if origin["original_industry"]:
            _require(match is not None and match[2] == industry, "Lineage industry label/code mismatch")
            label = match[1].strip()
            _require(bool(label), "Blank lineage industry display label")
            _require(industry not in labels or labels[industry] == label,
                     "Review inconsistent industry labels before combining years")
            labels[industry] = label
    _require(set(labels) == set(INDUSTRIES), "A lineage display label is required for each industry")
    endpoints = {year: {} for year in SOURCE_TABLES}
    for key, row in panel_by_key.items():
        geo, industry, year = key
        origin = lineage_by_key[key]
        state, flag = row["actual_value_state"], row["actual_quality"]
        _require(state in STATE_FLAGS and flag in STATE_FLAGS[state], "Panel state/quality contradiction")
        _require(row["source_row_present"] in ("True", "False"), "Explicit source-presence boolean required")
        present = row["source_row_present"] == "True"
        _require(present == (state != "structurally_absent"), "Source presence/state contradiction")
        value = _decimal_rate(row["actual_use_pct"]) if state == "numeric" else None
        _require(state == "numeric" or row["actual_use_pct"] == "", "Unpublished estimate must be empty")
        if present:
            _require(origin["source_table_id"] == SOURCE_TABLES[year] and
                     origin["source_sha256"] == source_by_year[year]["source_csv_sha256"],
                     "Lineage source year/table/fingerprint mismatch")
            _require(origin["source_dguid"] == "2021A0002" + geo and
                     origin["original_geography"] == GEOGRAPHIES[geo], "Lineage geography mismatch")
            _require(bool(origin["original_industry"]) and origin["original_status"] == flag,
                     "Lineage status/label disagrees with current Q2 panel contract")
            _require(origin["source_unit"] == "Percent" and origin["source_scalar"] == "0",
                     "Lineage unit/scalar mismatch")
            _require(bool(origin["source_population_id"].strip()) and
                     re.fullmatch(r"\d+(?:\.\d+)+", origin["source_coordinate"]) is not None,
                     "Lineage population/coordinate missing or malformed")
            _require(origin["original_nonnumeric_symbol"] in STATE_SYMBOLS[state],
                     "Lineage nonnumeric symbol contradicts state")
            quality_class, _ = _classify(str(value) if value is not None else "", flag)
        else:
            # Missing candidates can carry display labels, but cannot claim an observed source row.
            evidence = set(LINEAGE_FIELDS) - {"GEO", "NAICS", "Year", "original_geography", "original_industry"}
            _require(all(origin[field] == "" for field in evidence), "Absent candidate claims source evidence")
            _require(origin["original_geography"] in ("", GEOGRAPHIES[geo]), "Absent geography label mismatch")
            quality_class = "structurally_absent"
        mapped = {target: row[source] for source, target in PANEL_TO_TRANSITION.items()}
        endpoints[year][mapped["geography_code"], mapped["industry_code"]] = {
            "geography": GEOGRAPHIES[geo], "industry": labels[industry], "flag": flag,
            "class": quality_class, "value": float(value) if value is not None else None,
            "decimal_value": value, "state": state, "source_row_present": present,
            "source_table": origin["source_table_id"], "source_coordinate": origin["source_coordinate"],
            "source_dguid": origin["source_dguid"], "source_sha256": origin["source_sha256"],
            "source_population_id": origin["source_population_id"],
        }
    evidence = {role: {"filename": paths[role].name, "sha256": _fingerprint(data)}
                for role, data in raw.items()}
    return endpoints, manifest, evidence


def development_transition_rows(endpoints):
    """Extend the unchanged eligibility calculation with published-value changes."""
    rows = build_eligibility(endpoints["2024"], endpoints["2025"])
    for row in rows:
        key = row["geography_code"], row["industry_code"]
        p, t = endpoints["2024"][key], endpoints["2025"][key]
        prior, target = p["decimal_value"], t["decimal_value"]
        comparable = prior is not None and target is not None
        change = target - prior if comparable else None
        row.update(prior_q2_adoption_percent=prior, next_q2_adoption_percent=target,
                   adoption_change_pp=change, both_numeric=comparable,
                   change_direction=("not_comparable" if change is None else
                                     "increase" if change > 0 else "decrease" if change < 0 else "no_change"),
                   zero_to_zero=comparable and prior == target == 0)
        for endpoint, record in (("predictor", p), ("target", t)):
            row.update({f"{endpoint}_value_state": record["state"],
                        f"{endpoint}_source_row_present": record["source_row_present"],
                        f"{endpoint}_source_sha256": record["source_sha256"],
                        f"{endpoint}_source_population_id": record["source_population_id"]})
    return rows


def compare_eligibility_reference(rows, data):
    """Pipeline consistency only: the earlier path shares extraction logic."""
    reference = _csv_records(data, label="Week 2 eligibility reference")
    fields = tuple(reference[0]) if reference else ()
    # Use every legacy eligibility field, not just aggregate counts or masks.
    legacy_fields = ("transition_id", "transition", "role", "geography_code", "geography",
                     "industry_code", "industry", "predictor_year", "target_year", "eligible_primary",
                     "eligible_sensitivity", "exclusion_reason") + tuple(
        f"{endpoint}_{field}" for endpoint in ("predictor", "target") for field in
        ("flag", "class", "numeric_available", "source_table", "source_coordinate", "source_dguid"))
    _require(set(fields) == set(legacy_fields), "Unexpected Week 2 reference schema")
    new = _unique_records(rows, ("transition_id",), "new transitions")
    old = _unique_records(reference, ("transition_id",), "Week 2 reference")
    _require(new.keys() == old.keys(), "Week 2 reference transition IDs differ")
    for identifier in new:
        _require(all(str(new[identifier][field]) == old[identifier][field] for field in legacy_fields),
                 f"Week 2 pipeline consistency mismatch: {identifier}")
    return {"kind": "pipeline consistency check", "pairs_compared": len(new), "differences": 0,
            "independent_validation": False}


def model_development_rows(rows, *, sample="primary"):
    _require(sample in ("primary", "sensitivity"), "Unknown development sample")
    result = []
    for row in rows:
        if row[f"eligible_{sample}"]:
            _require(row["both_numeric"], "Eligible pair lacks published numeric endpoints")
            result.append({field: row[field] for field in MODEL_FIELDS})
    return result


def compare_model_reference(rows, data):
    reference = _csv_records(data, fields=MODEL_FIELDS, label="Historical development reference")
    new = _unique_records(model_development_rows(rows), ("transition_id",), "new model input")
    old = _unique_records(reference, ("transition_id",), "historical model input")
    _require(new.keys() == old.keys(), "Historical model reference transition IDs differ")
    for identifier, row in new.items():
        prior = old[identifier]
        _require(all(str(row[field]) == prior[field] for field in MODEL_FIELDS[:-2]),
                 f"Model identity mismatch: {identifier}")
        _require(all(row[field] == _decimal_rate(prior[field]) for field in MODEL_FIELDS[-2:]),
                 f"Model numeric-value mismatch: {identifier}")
    return {"kind": "pipeline consistency check", "pairs_compared": len(new), "differences": 0,
            "numeric_comparison": "Exact decimal equality; 0 and 0.0 are equivalent",
            "independent_validation": False}


def summarize_development_changes(rows):
    """Unweighted paired segment summaries; no national estimate or inference."""
    groups = [("overall", "all", "All study segments", rows)]
    groups += [("geography", g, label, [r for r in rows if r["geography_code"] == g])
               for g, label in GEOGRAPHIES.items()]
    groups += [("industry", i, next(r["industry"] for r in rows if r["industry_code"] == i),
                [r for r in rows if r["industry_code"] == i]) for i in INDUSTRIES]
    result = []
    for sample in ("primary", "sensitivity"):
        for dimension, code, label, subset in groups:
            selected = [r for r in subset if r[f"eligible_{sample}"]]
            n = len(selected)
            changes = [r["adoption_change_pp"] for r in selected]
            directions = Counter(r["change_direction"] for r in selected)
            result.append({"transition": "2024_2025", "sample": sample,
                "quality_rule": "A-D at both endpoints" if sample == "primary" else "A-E at both endpoints",
                "dimension": dimension, "code": code, "category": label,
                "candidate_pairs": len(subset), "n_pairs": n,
                "denominator_basis": "Same paired segments with eligible published estimates at both endpoints",
                "small_group": n < 5, "small_group_threshold": 5,
                "mean_prior_adoption_percent": mean(r["prior_q2_adoption_percent"] for r in selected) if n else None,
                "mean_next_adoption_percent": mean(r["next_q2_adoption_percent"] for r in selected) if n else None,
                "mean_change_pp": mean(changes) if n else None,
                "median_change_pp": median(changes) if n else None,
                "increase_pairs": directions["increase"], "decrease_pairs": directions["decrease"],
                "no_change_pairs": directions["no_change"],
                "zero_to_zero_pairs": sum(r["zero_to_zero"] for r in selected)})
    return result


def _summary_mean_text(number):
    rounded = number.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return format(abs(rounded) if rounded == 0 else rounded, ".3f")


def _week3_csv(path, rows, fields=None, *, rounded_fields=()):
    fields = tuple(fields or rows[0])
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (_summary_mean_text(v) if k in rounded_fields else _decimal_text(v))
                             if isinstance(v, Decimal) else "" if v is None else v
                             for k, v in row.items()})


def _week3_findings(rows, upstream):
    primary = [r for r in rows if r["eligible_primary"]]
    sensitivity = [r for r in rows if r["eligible_sensitivity"]]
    additional = [r for r in sensitivity if not r["eligible_primary"]]
    def displayed_mean(records, field, *, signed=False):
        if not records:
            return "not available"
        value = mean(r[field] for r in records)
        return format(value, "+.1f" if signed else ".1f")
    finance_primary = [r for r in primary if r["industry_code"] == "52"]
    finance_sensitivity = [r for r in sensitivity if r["industry_code"] == "52"]
    numeric = sum(r["both_numeric"] for r in rows)
    zero = sum(r["change_direction"] == "no_change" for r in primary)
    zero_to_zero = sum(r["zero_to_zero"] for r in primary)
    under_one = sum(r["both_numeric"] and abs(r["adoption_change_pp"]) < 1 for r in primary)
    relation = ("coincides with" if all(r["both_numeric"] == r["eligible_sensitivity"] for r in rows)
                else "differs from")
    return ("# Week 3 development transitions: preliminary findings\n\n"
        f"Input status: `{upstream['status']}`; `dataset_frozen={str(upstream['dataset_frozen']).lower()}`. "
        "Outputs await review; input freeze status is not transition acceptance or training permission.\n\n"
        f"The 208 candidate 2024→2025 Q2 actual-use pairs contain {len(primary)} primary A–D pairs "
        f"and {len(sensitivity)} A–E sensitivity pairs. {numeric} pairs have both estimates numeric; "
        f"numeric availability {relation} sensitivity eligibility in this input. "
        "They remain distinct definitions. Both earlier references pass pairwise pipeline consistency checks; "
        "shared extraction logic means these checks are not independent validation.\n\n"
        f"Among the {len(primary)} primary pairs, {zero} have no change in the published estimate, "
        f"including {zero_to_zero} zero-to-zero pairs. {under_one} have absolute change below 1 p.p., "
        f"including those {zero} unchanged pairs. Differences describe published percentages, "
        "not statistical significance or population stability; rounded estimates may hide change.\n\n"
        f"Including E-quality pairs changes the mean change from {displayed_mean(primary, 'adoption_change_pp', signed=True)} "
        f"to {displayed_mean(sensitivity, 'adoption_change_pp', signed=True)} p.p. The {len(additional)} additional pairs "
        f"have mean published adoption of {displayed_mean(additional, 'prior_q2_adoption_percent')}% in 2024 and "
        f"{displayed_mean(additional, 'next_q2_adoption_percent')}% in 2025, compared with "
        f"{displayed_mean(primary, 'prior_q2_adoption_percent')}% and {displayed_mean(primary, 'next_q2_adoption_percent')}% "
        f"in the primary sample. Finance and insurance changes from n={len(finance_primary)} "
        f"({displayed_mean(finance_primary, 'adoption_change_pp', signed=True)} p.p.) to n={len(finance_sensitivity)} "
        f"({displayed_mean(finance_sensitivity, 'adoption_change_pp', signed=True)} p.p.). "
        "These descriptive differences reflect sample composition, not evidence of bias or improved prediction; "
        "primary industry summaries with n < 5 require particular caution.\n\n"
        "Summary tables use the same paired sample for both years, with n, candidate denominators, "
        "mean and median changes. Only exported summary means are rounded to three decimal places "
        "(ROUND_HALF_UP); internal calculations, paired changes and model estimates are not rounded. "
        "`n < 5` is a descriptive review flag, not an inferential cutoff. "
        "Segment averages are unweighted, are not national business-adoption estimates, and support "
        "no causal or long-term trend claims. EDA and graphics remain with their assigned owners.\n\n"
        "No 2026 observation file is opened and no 2025→2026 pair is constructed. Q3 and contextual "
        "sources are excluded. No model is fitted or scored. The development exports retain the existing "
        "seven-column model schema; eligibility flags and changes remain in the master table and are "
        "not predictors. Re-run from the reviewed frozen bundle before agreeing on an official model input.\n")


def build_development_transitions(*, panel_path, lineage_path, manifest_path,
                                 eligibility_reference_path, model_reference_path, output_dir):
    """Week 3 entry point: validate and reconcile fully before publishing a new bundle.

    Never overwrite an existing bundle or the historical Week 2/model package.
    Future accepted handoffs must retain this reviewed contract or receive an
    explicit adapter review; no 'latest' discovery or silent format conversion.
    """
    requested_destination = Path(output_dir)
    _require(not requested_destination.exists() and not requested_destination.is_symlink(),
             "New output directory required; refusing overwrite")
    # Resolve system aliases such as macOS /var -> /private/var before staging.
    destination = requested_destination.resolve()
    _require("processed" not in destination.parts and "model_package" not in destination.parts,
             "Do not replace accepted data or the historical model package")
    input_paths = [Path(p).resolve() for p in (panel_path, lineage_path, manifest_path,
                                             eligibility_reference_path, model_reference_path)]
    _require(all(not p.is_relative_to(destination) for p in input_paths), "Output directory cannot contain an input")
    endpoints, upstream, inputs = read_development_panel(panel_path=panel_path,
        lineage_path=lineage_path, manifest_path=manifest_path)
    rows = development_transition_rows(endpoints)
    counts = check_controls(rows)
    for role, path in (("eligibility_reference", eligibility_reference_path),
                       ("model_reference", model_reference_path)):
        data = _input_bytes(path)
        inputs[role] = {"filename": Path(path).name, "sha256": _fingerprint(data)}
        if role == "eligibility_reference":
            eligibility_check = compare_eligibility_reference(rows, data)
        else:
            model_check = compare_model_reference(rows, data)
    summaries = summarize_development_changes(rows)
    prior_pinned_hash = upstream.get("provenance", {}).get("shared_files_sha256", {}).get("transition_dataset.py")
    module_hash = _fingerprint(Path(__file__).read_bytes())
    result = {"schema_version": "week3-development-transitions-v1", "status": upstream["status"],
        "dataset_frozen": upstream["dataset_frozen"], "transition_review_status": "PENDING_REVIEW",
        "official_model_input": False, "models_fitted": False, "models_scored": False,
        "scope": "Q2 actual use only; 2024→2025 development transition", "years": [2024, 2025],
        "protected_outcomes_accessed": False, "future_transition_constructed": False,
        "inputs": inputs, "module_sha256": module_hash, "counts": counts,
        "availability": dict(Counter(
            "both_numeric" if r["both_numeric"] else "only_2024" if r["predictor_numeric_available"]
            else "only_2025" if r["target_numeric_available"] else "neither_numeric" for r in rows)),
        "reconciliations": {"week2_eligibility": eligibility_check, "historical_development": model_check},
        "independent_validation": "Separate preprocessing/sample review and team freeze decision",
        "model_schema": list(MODEL_FIELDS), "predictor_allowlist": list(MODEL_PREDICTORS),
        "summary_export": {"rounded_fields": list(SUMMARY_MEAN_FIELDS), "decimal_places": 3,
            "rounding": "ROUND_HALF_UP", "negative_zero_normalized": True,
            "internal_calculations_rounded": False, "pair_and_model_estimates_rounded": False},
        "small_group_convention": "n < 5; descriptive flag only; no inference implied",
        "label_source": "Keyed source_lineage.csv from the same checked input bundle",
        "input_boundary": "Three explicit handoff files plus two development-only reference CSVs; no source scan",
        "upstream_builder_dependency": {"reviewed_transition_sha256": prior_pinned_hash,
            "new_module_differs_from_pin": module_hash != prior_pinned_hash,
            "coordination": "Keep the old pinned snapshot for reproduction; Carlos reviews any pin/commit update and rebuild."},
        "interpretation": "Published-estimate percentage-point change; unweighted paired segment summaries; no significance claims",
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".week3-transition-stage-", dir=destination.parent))
    try:
        _week3_csv(stage / "transition_pairs.csv", rows)
        _week3_csv(stage / "change_summary.csv", summaries, rounded_fields=SUMMARY_MEAN_FIELDS)
        for sample, name in (("primary", "development.csv"), ("sensitivity", "sensitivity_development.csv")):
            _week3_csv(stage / name, model_development_rows(rows, sample=sample), MODEL_FIELDS)
        (stage / "transition_findings.md").write_text(_week3_findings(rows, upstream), encoding="utf-8")
        result["output_sha256"] = {name: _fingerprint((stage / name).read_bytes()) for name in
            ("transition_pairs.csv", "change_summary.csv", "development.csv", "sensitivity_development.csv", "transition_findings.md")}
        (stage / "transition_manifest.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        _require(not destination.exists(), "Destination appeared during staging; refusing overwrite")
        stage.rename(destination)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-root", type=Path,
                        help="Package/repository root containing data/raw and the two original CSVs")
    mode.add_argument("--panel", type=Path, help="Explicit Week 3 development panel CSV")
    parser.add_argument("--lineage", type=Path)
    parser.add_argument("--panel-manifest", type=Path)
    parser.add_argument("--eligibility-reference", type=Path)
    parser.add_argument("--model-reference", type=Path)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--audit-src-dir", type=Path,
                        help="Explicit src folder containing the published data_audit.py and config")
    args = parser.parse_args()
    week3_args = (args.lineage, args.panel_manifest, args.eligibility_reference, args.model_reference)
    if args.panel and (not all(week3_args) or args.output_root is None or args.audit_src_dir is not None):
        parser.error("Week 3 requires --lineage, --panel-manifest, --eligibility-reference, --model-reference, --output-root; no --audit-src-dir")
    if args.source_root and any(week3_args):
        parser.error("Week 3 handoff arguments cannot be mixed with the legacy source mode")
    try:
        if args.panel:
            result = build_development_transitions(panel_path=args.panel, lineage_path=args.lineage,
                manifest_path=args.panel_manifest, eligibility_reference_path=args.eligibility_reference,
                model_reference_path=args.model_reference, output_dir=args.output_root)
            print(json.dumps({"counts": result["counts"], "status": result["status"],
                              "dataset_frozen": result["dataset_frozen"], "output_dir": str(args.output_root)}, sort_keys=True))
            return
        paths = build_transition_eligibility(source_root=args.source_root, tables_dir=args.output_root,
                                              audit_src_dir=args.audit_src_dir)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Transition assessment stopped: {exc}\n")
    print(f"Saved {len(paths)} outputs for 2024 to 2025. No models fitted.")
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
