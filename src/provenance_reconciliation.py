"""Saved-development verification extracted from c18a417; no model execution."""
from __future__ import annotations
import argparse
import csv
from decimal import Decimal
import hashlib
import importlib.metadata
import io
import json
import math
from pathlib import Path
import platform

ROOT=Path(__file__).resolve().parents[1]
def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def csv_rows(path):
    return list(csv.DictReader(io.StringIO(Path(path).read_bytes().decode("utf-8-sig"))))

def compare_rows(actual, expected, keys, numeric=(), tolerance=1e-12):
    """Compare exact keys/text and finite numbers; never silently drop rows."""
    def index(rows):
        result = {}
        for row in rows:
            key = tuple(str(row[k]) for k in keys)
            require(key not in result, "Duplicate comparison key")
            result[key] = row
        return result
    left, right = index(actual), index(expected)
    require(left.keys() == right.keys(), "Historical/current membership differs")
    comparisons = 0
    for key, row in left.items():
        other = right[key]
        require(row.keys() == other.keys(), "Historical/current fields differ")
        for field, value in row.items():
            if field in numeric:
                a, b = float(value or "nan"), float(other[field] or "nan")
                both_missing = math.isnan(a) and math.isnan(b)
                require(both_missing or (math.isfinite(a) and math.isfinite(b) and
                        math.isclose(a, b, rel_tol=tolerance, abs_tol=tolerance)),
                        f"Historical/current numeric mismatch: {field}")
            else:
                require(str(value) == str(other[field]), f"Historical/current text mismatch: {field}")
            comparisons += 1
    return {"rows": len(left), "fields_compared": comparisons, "differences": 0}

def reconcile_history():
    from . import statistical_analysis as descriptive
    from . import transition_dataset as transitions

    canonical = ROOT / "data/processed"
    manifest = json.loads((canonical / "cleaned_analytical_dataset_manifest.json").read_bytes())
    require(manifest["status"] == "ACCEPTED" and manifest["dataset_frozen"] is True,
            "Canonical development release is not accepted/frozen")
    historical = ROOT / "data/interim/development_panel_provisional_v1"
    for current, old in (("cleaned_analytical_dataset.csv", "development_panel.csv"),
                         ("cleaned_analytical_dataset_lineage.csv", "source_lineage.csv")):
        raw = (canonical / current).read_bytes()
        require(sha(raw) == manifest["output_sha256"][current], "Canonical CSV hash differs")
        require(raw == (historical / old).read_bytes(), "Historical/canonical CSV bytes differ")
    data, _ = descriptive.load_and_validate(historical)
    contract = json.loads((ROOT / "config/statistical_findings_sources.json").read_bytes())
    source = {item["id"]: item for item in contract["sources"]}
    numeric = ("eligible_pct", "unweighted_mean_pct", "median_pct", "segment_sd_pp", "min_pct", "q1_pct", "q3_pct", "max_pct")
    reconciled = {}
    annual_counts = {}
    for allowed, sample in (("ABCD", "primary_AD"), ("ABCDE", "sensitivity_AE")):
        for dimension, grouping in (("year", ["Year"]),
                ("industry", ["Year", "NAICS", "original_industry"]),
                ("geography", ["Year", "GEO", "original_geography"])):
            identifier = f"{dimension}_{sample}"
            computed = descriptive.summarize(data, grouping, allowed, sample)
            # Preserve the historical producer's serialization and status vocabulary.
            expected = list(csv.DictReader(io.StringIO(computed.to_csv(index=False))))
            actual = csv_rows(ROOT / source[identifier]["local_file"])
            reconciled[identifier] = compare_rows(actual, expected, grouping, numeric)
            if dimension == "year":
                annual_counts[sample] = {r["Year"]: int(r["eligible_n"]) for r in actual}
    accounting = data.groupby(["Year", "actual_value_state", "actual_quality"], dropna=False).size().rename("segment_year_n").reset_index()
    expected = list(csv.DictReader(io.StringIO(accounting.to_csv(index=False))))
    reconciled["accounting"] = compare_rows(csv_rows(ROOT / source["accounting"]["local_file"]), expected,
                                          ["Year", "actual_value_state", "actual_quality"])
    # Recompute changes from the accepted 2024-2025 panel, using existing rules.
    endpoints, _, _ = transitions.read_development_panel(
        panel_path=canonical / "cleaned_analytical_dataset.csv",
        lineage_path=canonical / "cleaned_analytical_dataset_lineage.csv",
        manifest_path=canonical / "cleaned_analytical_dataset_manifest.json")
    pairs = transitions.development_transition_rows(endpoints)
    computed = transitions.summarize_development_changes(pairs)
    rounded = set(transitions.SUMMARY_MEAN_FIELDS)
    expected = [{k: (transitions._summary_mean_text(v) if k in rounded else transitions._decimal_text(v))
                 if isinstance(v, Decimal) else "" if v is None else str(v) for k, v in r.items()} for r in computed]
    matched = csv_rows(ROOT / source["matched"]["local_file"])
    reconciled["matched_accepted_panel"] = compare_rows(matched, expected, ["sample", "dimension", "code"])
    for version in ("v3", "v4"):
        rows = csv_rows(ROOT / f"data/interim/week3_transitions_provisional_{version}/change_summary.csv")
        reconciled[f"matched_{version}"] = compare_rows(matched, rows, ["sample", "dimension", "code"])
    validation = json.loads((ROOT / source["validation"]["local_file"]).read_bytes())
    for role, filename in (("panel", "cleaned_analytical_dataset.csv"),
                           ("lineage", "cleaned_analytical_dataset_lineage.csv")):
        raw = (canonical / filename).read_bytes()
        require(validation[role + "_sha256"] == sha(raw.replace(b"\n", b"\r\n")),
                "Historical CRLF provenance differs from canonical bytes")
    require(validation["panel_rows"] == validation["lineage_rows"] == len(data) == 416,
            "Historical validation counts differ")
    for sample, counts in annual_counts.items():
        require({str(r["Year"]): r["eligible_n"] for r in validation["annual_samples"][sample]} == counts,
                "Historical annual sample counts differ")
    return {"status": "RECONCILED_SAVED_DEVELOPMENT_ONLY", "comparisons": reconciled,
            "annual_eligible_counts": annual_counts, "candidate_pairs": len(pairs),
            "matched_primary": sum(r["eligible_primary"] for r in pairs),
            "matched_sensitivity": sum(r["eligible_sensitivity"] for r in pairs),
            "historical_status_and_pins_preserved": True, "independent_acceptance_created": False,
            "legacy_all_year_metadata_handoff": "Separate archived record remains pending; no source archive opened",
            "numeric_comparison_tolerance": 1e-12}

def verify_nested():
    from . import o1_4_nested_models as nested
    provenance = json.loads((ROOT / "outputs/analysis/o1_4_nested_provenance.json").read_bytes())
    for name, digest in provenance["output_sha256"].items():
        require(Path(name).name == name, "Unsafe nested output name")
        require(sha((ROOT / "outputs/analysis" / name).read_bytes()) == digest, "Nested output changed")
    metrics = csv_rows(ROOT / "outputs/analysis/o1_4_nested_model_metrics.csv")
    increments = csv_rows(ROOT / "outputs/analysis/o1_4_incremental_r2.csv")
    require(len(metrics) == 8 and len(increments) == 10, "Nested result inventory differs")
    index = {(r["sample"], r["model"]): r for r in metrics}
    require(set(index) == {(s, m) for s in nested.evidence.SAMPLES for m in nested.MODELS}, "Nested model keys differ")
    for row in metrics:
        result = nested.scalar_fit_metrics(int(row["n"]), int(row["rank"]), int(row["parameters"]), float(row["sse"]), float(row["sst"]))
        for field in ("r2", "adjusted_r2"):
            nested.compatible(row[field], result[field], "Nested metric arithmetic differs")
    for row in increments:
        change = float(index[row["sample"], row["expanded_model"]]["r2"]) - float(index[row["sample"], row["reduced_model"]]["r2"])
        nested.compatible(row["delta_r2"], change, "Nested increment differs")
        nested.compatible(row["variance_explained_percentage_points"], 100 * change, "Nested increment units differ")
    return {"metrics_checked": len(metrics), "increments_checked": len(increments),
            "reference": nested.preparation_status(), "models_fitted": False}


def verify_provenance(output_dir):
    output=Path(output_dir).absolute()
    require(not output.exists() and not output.resolve().is_relative_to(ROOT), 'Use a fresh destination outside checkout')
    contract=json.loads((ROOT/'config/provenance_reconciliation_sources.json').read_bytes())
    def check():
        for name,digest in contract['preserved_sha256'].items():
            require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'Unsafe inventory path')
            require(sha((ROOT/name).read_bytes())==digest, 'Historical bytes changed: '+name)
    check()
    report={'schema':'phase2-provenance-reconciliation-v1','status':'VERIFIED_PENDING_INDEPENDENT_REVIEW',
            'historical_reconciliation':reconcile_history(),'nested_arithmetic':verify_nested(),
            'preserved_files':len(contract['preserved_sha256']),
            'new_project_data_model_fitting':False,'protected_outcomes_accessed':False,
            'execution_authorization_created':False,'workstream_closed':False}
    check();output.mkdir(parents=True)
    (output/'provenance_report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(verify_provenance(args.output_dir),indent=2))
