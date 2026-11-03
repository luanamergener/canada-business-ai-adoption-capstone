"""Select provisional statistical evidence from reviewed summaries, without refitting.

This standard-library-only consumer does not load observations, construct pairs,
aggregate estimates, or infer survey uncertainty. The reviewed manifest is the
version-control trust anchor; hashes establish byte identity, not source authenticity.
"""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import io
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "config/statistical_findings_sources.json"
PROVISIONAL = "PROVISIONAL_NOT_ACCEPTED"
COMMITS = {20: "f2bea677ec640902d4bc98551f86c778e0342bd2",
           18: "161975d25b220e3142aa6e77cabe1aae6870376f"}
GEOS = ("10", "11", "12", "13", "24", "35", "46", "47", "48", "59", "60", "61", "62")
INDUSTRIES = ("11", "21", "23", "31-33", "41", "44-45", "48-49", "51", "52", "53", "54", "56", "62", "71", "72", "81")
ANNUAL_METRICS = ("unweighted_mean_pct", "median_pct", "segment_sd_pp", "min_pct", "q1_pct", "q3_pct", "max_pct")
MATCHED_METRICS = ("mean_prior_adoption_percent", "mean_next_adoption_percent", "mean_change_pp", "median_change_pp",
                   "increase_pairs", "decrease_pairs", "no_change_pairs", "zero_to_zero_pairs")
COUNTS = MATCHED_METRICS[4:]
FIELDS = ("finding_id", "evidence_id", "research_objective", "finding_category", "comparison_type", "metric", "value", "unit", "period",
          "dimension", "category_code", "category", "quality_regime", "n_eligible", "n_candidates", "population_definition",
          "source_pr", "source_commit", "source_file", "source_row_selector", "source_sha256", "provisional_status", "interpretation_limit")
LIMITS = {
    "F01": "Selected eligible industry samples, not all industries or identical geographic populations; no adjusted or significant industry difference is established.",
    "F02": "Regional summaries use different eligible industry populations; these are not official provincial rates or causal regional effects.",
    "F03": "Selected aggregate segments, not individual businesses. Equal published estimates may reflect rounding, not true population stability.",
    "F04": "A-E contains A-D; samples overlap and are not independent. Composition and estimate quality change together; the difference cannot be attributed exclusively to bias or quality.",
    "F05": "Annual eligible populations differ; a difference between annual means is not the matched-change estimand or an official population trend.",
}
CATEGORIES = {"F01": "industry_comparisons", "F02": "regional_heterogeneity", "F03": "overall_matched_change",
              "F04": "quality_regime_sensitivity", "F05": "annual_versus_matched"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(token, context, *, nullable=False):
    if token == "" and nullable:
        return None
    try:
        value = Decimal(token)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{context}: expected a finite number; received {token!r}") from exc
    require(value.is_finite(), f"{context}: nonfinite number")
    return value


def count(token, context):
    require(isinstance(token, str) and re.fullmatch(r"0|[1-9][0-9]*", token) is not None,
            f"{context}: expected a nonnegative integer")
    return int(token)


def unique(rows, keys, context):
    result = {}
    for row in rows:
        key = tuple(row[k] for k in keys)
        require(key not in result, f"{context}: duplicate analytical key {key}")
        result[key] = row
    return result


def csv_rows(raw, required, context):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    header = reader.fieldnames or []
    require(header and len(header) == len(set(header)), f"{context}: missing or duplicate columns")
    require(set(required) <= set(header), f"{context}: missing required columns {sorted(set(required) - set(header))}")
    rows = list(reader)
    require(rows and all(None not in row and all(v is not None for v in row.values()) for row in rows),
            f"{context}: empty or malformed source table")
    return rows


def source_path(kind, regime):
    if kind in ("year", "industry", "geography"):
        return f"outputs/analysis/provisional_descriptive_{kind}_{regime}.csv"
    return {"matched": "data/interim/week3_transitions_provisional_v3/change_summary.csv",
            "accounting": "outputs/analysis/provisional_statistical_value_accounting.csv",
            "validation": "outputs/analysis/statistical_panel_checks.json"}[kind]


def load_snapshot(spec, root):
    """Read and hash exactly the same allowlisted bytes, before parsing values."""
    kind, regime, pr = spec["kind"], spec["regime"], spec["pr"]
    require(kind in ("year", "industry", "geography", "matched", "accounting", "validation"), "Unknown source kind")
    require(pr == (18 if kind == "matched" else 20) and spec["commit"] == COMMITS[pr],
            f"{spec['id']}: source commit/PR is not the reviewed version")
    require(regime in ("primary_AD", "sensitivity_AE") if kind in ("year", "industry", "geography") else regime is None,
            f"{spec['id']}: unexpected quality regime")
    require(spec["source_file"] == source_path(kind, regime), f"{spec['id']}: unexpected upstream source path")
    relative = Path(spec["local_file"])
    require(not relative.is_absolute() and ".." not in relative.parts and relative.parts[:3] == ("data", "reference", "statistical_findings"),
            f"{spec['id']}: source must be inside the dedicated reference directory")
    path = root / relative
    require(not any(p.is_symlink() for p in [path, *path.parents]), f"{spec['id']}: symlink input prohibited")
    require(path.is_file(), f"{spec['id']}: required tracked snapshot missing: {relative.as_posix()}")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == spec["sha256"], f"{spec['id']}: SHA-256 mismatch; restore the reviewed snapshot, do not refresh pins silently")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(blob == spec["git_blob_sha"], f"{spec['id']}: upstream Git blob mismatch")
    return raw


def validate_annual(rows, kind, regime, geos, industries):
    keys = ["Year", "sample"] + (["NAICS"] if kind == "industry" else ["GEO"] if kind == "geography" else [])
    index = unique(rows, keys, f"{kind}/{regime}")
    categories = industries if kind == "industry" else geos if kind == "geography" else (None,)
    expected = {(str(y), regime) + ((code,) if code is not None else ()) for y in (2024, 2025) for code in categories}
    require(set(index) == expected, f"{kind}/{regime}: unexpected year, sample, category or incomplete comparison grid")
    denominator = len(geos) if kind == "industry" else len(industries) if kind == "geography" else len(geos) * len(industries)
    for key, row in index.items():
        context = f"{kind}/{regime}/{key}"
        n, candidates = count(row["eligible_n"], context), count(row["candidate_n"], context)
        require(candidates == denominator and n <= candidates, f"{context}: inconsistent denominator")
        require(count(row["excluded_n"], context) + n == candidates and count(row["published_zero_n"], context) <= n,
                f"{context}: inconsistent sample or zero counts")
        require(abs(number(row["eligible_pct"], context) - Decimal(n) * 100 / candidates) < Decimal("1e-10"), f"{context}: inconsistent eligibility percentage")
        require(row["dataset_status"] == PROVISIONAL, f"{context}: input is not explicitly provisional")
        for metric in ANNUAL_METRICS:
            value = number(row[metric], f"{context}/{metric}", nullable=True)
            if metric == "segment_sd_pp":
                require(value is None if n < 2 else value is not None and value >= 0, f"{context}: invalid segment dispersion")
            else:
                require(value is None if n == 0 else value is not None and 0 <= value <= 100, f"{context}: invalid/missing descriptive value")
        if kind != "year":
            require(bool(row["original_industry" if kind == "industry" else "original_geography"].strip()), f"{context}: missing label")
    return index


def validate_matched(rows, geos, industries):
    index = unique(rows, ("sample", "dimension", "code"), "matched")
    groups = [("overall", "all", len(geos) * len(industries))]
    groups += [("geography", g, len(industries)) for g in geos] + [("industry", i, len(geos)) for i in industries]
    expected = {(sample, dim, code) for sample in ("primary", "sensitivity") for dim, code, _ in groups}
    require(set(index) == expected, "matched: unexpected sample/dimension/code or incomplete comparison grid")
    for sample in ("primary", "sensitivity"):
        for dim, code, denominator in groups:
            row = index[sample, dim, code]
            context = f"matched/{sample}/{dim}/{code}"
            n = count(row["n_pairs"], context)
            require(count(row["candidate_pairs"], context) == denominator and n <= denominator, f"{context}: inconsistent denominator")
            require(row["transition"] == "2024_2025", f"{context}: only development transition is permitted")
            require(row["quality_rule"] == ("A-D at both endpoints" if sample == "primary" else "A-E at both endpoints"), f"{context}: inconsistent quality rule")
            require(row["denominator_basis"] == "Same paired segments with eligible published estimates at both endpoints", f"{context}: unexpected matched population")
            require(row["small_group"] == str(n < 5) and row["small_group_threshold"] == "5", f"{context}: inconsistent descriptive small-group flag")
            require(bool(row["category"].strip()), f"{context}: missing category label")
            counts = {metric: count(row[metric], context) for metric in COUNTS}
            require(sum(counts[m] for m in COUNTS[:3]) == n and counts["zero_to_zero_pairs"] <= counts["no_change_pairs"], f"{context}: inconsistent direction counts")
            for metric in MATCHED_METRICS[:4]:
                value = number(row[metric], f"{context}/{metric}", nullable=True)
                lower = -100 if metric.endswith("_pp") else 0
                require(value is None if not n else value is not None and lower <= value <= 100, f"{context}: invalid/missing paired statistic")
            if n:
                difference = number(row["mean_next_adoption_percent"], context) - number(row["mean_prior_adoption_percent"], context)
                require(abs(difference - number(row["mean_change_pp"], context)) <= Decimal("0.002"), f"{context}: inconsistent rounded paired means")
    for dim, code, _ in groups:
        require(int(index["primary", dim, code]["n_pairs"]) <= int(index["sensitivity", dim, code]["n_pairs"]), "matched: A-D cannot exceed A-E sample")
    return index


def load_sources(manifest_path=DEFAULT_MANIFEST, root=ROOT):
    root = Path(root).resolve()
    config = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    require(config["schema_version"] == 1 and config["status"] == PROVISIONAL and config["years"] == [2024, 2025], "Unsupported manifest version, status or period")
    require(config["repository"] == "luanamergener/canada-business-ai-adoption-capstone", "Unexpected source repository")
    require(config["geography_codes"] == list(GEOS) and config["industry_codes"] == list(INDUSTRIES), "Manifest must preserve the reviewed candidate universe")
    specs = {s["id"]: s for s in config["sources"]}
    expected = {f"{kind}_{regime}" for kind in ("year", "industry", "geography") for regime in ("primary_AD", "sensitivity_AE")} | {"matched", "accounting", "validation"}
    require(len(specs) == len(config["sources"]) and set(specs) == expected, "Manifest needs exactly nine unique reviewed sources")
    loaded = {}
    annual_fields = ("Year", "sample", "candidate_n", "eligible_n", "excluded_n", "eligible_pct", "published_zero_n", "dataset_status") + ANNUAL_METRICS
    for identifier in sorted(specs):
        spec = specs[identifier]
        raw = load_snapshot(spec, root)
        kind, regime = spec["kind"], spec["regime"]
        require(identifier == (f"{kind}_{regime}" if kind in ("year", "industry", "geography") else kind), "Manifest source ID/kind mismatch")
        if kind == "validation":
            value = json.loads(raw)
            require(value["dataset_status"] == PROVISIONAL and value["dataset_frozen"] is False and value["years"] == [2024, 2025], "Validation metadata must remain development-only and provisional")
        elif kind == "accounting":
            value = csv_rows(raw, ("Year", "actual_value_state", "actual_quality", "segment_year_n"), identifier)
            unique(value, ("Year", "actual_value_state", "actual_quality"), identifier)
            rules = {"numeric": tuple("ABCDE"), "quality_unpublished": ("F",), "unavailable": ("..",),
                     "confidentiality_suppressed": ("x",), "not_applicable": ("...",), "structurally_absent": ("",)}
            require(all(r["actual_value_state"] in rules and r["actual_quality"] in rules[r["actual_value_state"]] for r in value),
                    "Accounting contains an inconsistent value-state/quality population")
        elif kind == "matched":
            rows = csv_rows(raw, ("sample", "dimension", "code", "category", "candidate_pairs", "n_pairs", "transition", "quality_rule", "denominator_basis", "small_group", "small_group_threshold") + MATCHED_METRICS, identifier)
            value = validate_matched(rows, GEOS, INDUSTRIES)
        else:
            extra = ("NAICS", "original_industry") if kind == "industry" else ("GEO", "original_geography") if kind == "geography" else ()
            value = validate_annual(csv_rows(raw, annual_fields + extra, identifier), kind, regime, GEOS, INDUSTRIES)
        loaded[identifier] = (spec, value)
    for year in ("2024", "2025"):
        totals = {}
        for regime in ("primary_AD", "sensitivity_AE"):
            annual = loaded[f"year_{regime}"][1][year, regime]
            n = int(annual["eligible_n"])
            for kind in ("industry", "geography"):
                grouped = loaded[f"{kind}_{regime}"][1]
                require(sum(int(r["eligible_n"]) for k, r in grouped.items() if k[0] == year) == n, f"{kind}/{regime}: counts disagree with annual population")
            totals[regime] = n
        require(totals["primary_AD"] <= totals["sensitivity_AE"], "Annual A-D cannot exceed A-E sample")
        accounting = [r for r in loaded["accounting"][1] if r["Year"] == year]
        require(sum(count(r["segment_year_n"], "accounting") for r in accounting) == len(GEOS) * len(INDUSTRIES), "Accounting denominator mismatch")
        for regime, flags in (("primary_AD", "ABCD"), ("sensitivity_AE", "ABCDE")):
            require(sum(int(r["segment_year_n"]) for r in accounting if r["actual_value_state"] == "numeric" and r["actual_quality"] in tuple(flags)) == totals[regime], "Accounting quality population mismatch")
    require(all(r["Year"] in ("2024", "2025") for r in loaded["accounting"][1]), "Accounting contains a non-development period")
    return config, loaded


def evidence_item(finding, spec, row, metric, selector, config):
    matched = spec["kind"] == "matched"
    n = int(row["n_pairs" if matched else "eligible_n"])
    value = number(row[metric], metric, nullable=True)
    require(n > 0 and value is not None, f"{finding}: selected population has no eligible evidence for {metric}")
    unit = "segment_count" if metric in COUNTS else "percentage_points" if metric.endswith("_pp") else "percent"
    regime = ("A-D" if row["sample"] == "primary" else "A-E") if matched else ("A-D" if row["sample"] == "primary_AD" else "A-E")
    limit = LIMITS[finding] + (" Descriptive small-group flag: n < 5; not an inferential threshold." if n < 5 else "")
    return dict(finding_id=finding, research_objective="O1;O2" if finding in ("F04", "F05") else "O1",
        finding_category=CATEGORIES[finding], comparison_type="matched_transition" if matched else "annual_cross_section",
        metric=metric, value=row[metric], unit=unit, period="2024_2025" if matched else row["Year"],
        dimension=row["dimension"] if matched else "overall", category_code=row["code"] if matched else "all",
        category=row["category"] if matched else "All eligible study segments", quality_regime=regime,
        n_eligible=str(n), n_candidates=row["candidate_pairs" if matched else "candidate_n"],
        population_definition=config["population_definitions"]["matched" if matched else "annual"],
        source_pr=str(spec["pr"]), source_commit=spec["commit"], source_file=spec["source_file"],
        source_row_selector=json.dumps(selector, sort_keys=True, separators=(",", ":")), source_sha256=spec["sha256"],
        provisional_status=PROVISIONAL, interpretation_limit=limit)


def build_evidence(config, loaded):
    """Use explicit illustrative selectors, without ranking all categories."""
    choices = {
        "F01": [("primary", "industry", "31-33"), ("primary", "industry", "62")],
        "F02": [("primary", "geography", "35"), ("primary", "geography", "47")],
        "F03": [("primary", "overall", "all")],
        "F04": [(sample, dim, code) for dim, code in (("overall", "all"), ("geography", "47")) for sample in ("primary", "sensitivity")],
        "F05": [("primary", "overall", "all")],
    }
    rows, excluded = [], []
    spec, matched = loaded["matched"]
    for finding, selectors in choices.items():
        selected = []
        try:
            for key in selectors:
                require(key in matched, f"{finding}: source selector missing: {key}")
                selector = dict(zip(("sample", "dimension", "code"), key))
                selected.extend(evidence_item(finding, spec, matched[key], metric, selector, config) for metric in MATCHED_METRICS)
            if finding == "F05":
                source, annual = loaded["year_primary_AD"]
                for year in ("2024", "2025"):
                    selector = {"Year": year, "sample": "primary_AD"}
                    selected.extend(evidence_item(finding, source, annual[year, "primary_AD"], metric, selector, config)
                                    for metric in ("unweighted_mean_pct", "median_pct", "segment_sd_pp"))
        except (ValueError, KeyError) as exc:
            excluded.append((finding, str(exc)))
            continue
        rows.extend(selected)
    rows.sort(key=lambda r: tuple(r[k] for k in ("finding_id", "comparison_type", "dimension", "category_code", "quality_regime", "period", "metric")))
    for i, row in enumerate(rows, 1):
        row["evidence_id"] = f"{row['finding_id']}-E{i:03d}"
    return rows, excluded


def display(token, *, preserve_nonzero=False):
    original = number(token, "report display")
    value = original.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if preserve_nonzero and value == 0 and original != 0:
        return token
    return format(abs(value) if value == 0 else value, ".1f")


def render_report(rows, excluded, config):
    def summary(finding, *, code="all", regime="A-D", comparison="matched_transition", period="2024_2025"):
        return {r["metric"]: r for r in rows if (r["finding_id"], r["category_code"], r["quality_regime"], r["comparison_type"], r["period"]) == (finding, code, regime, comparison, period)}
    def matched_text(finding, code, regime="A-D"):
        values = summary(finding, code=code, regime=regime)
        r = values["mean_change_pp"]
        ids = ", ".join(v["evidence_id"] for v in values.values())
        change = f"mean published-estimate change {display(r['value'], preserve_nonzero=True)} percentage points"
        original = number(r["value"], "report mean change")
        if original != 0 and original.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) == 0:
            change = f"near-zero mean change ({r['value']} percentage points)"
        return (f"{r['category']} ({regime}): {change}, "
                f"median {display(values['median_change_pp']['value'], preserve_nonzero=True)} percentage points; "
                f"n = {r['n_eligible']}/{r['n_candidates']} matched candidates. "
                f"Direction counts: {values['increase_pairs']['value']} increases, {values['decrease_pairs']['value']} decreases, "
                f"{values['no_change_pairs']['value']} unchanged; zero-to-zero pair count: {values['zero_to_zero_pairs']['value']}. "
                f"Evidence: {ids}.")
    available = {r["finding_id"] for r in rows}
    lines = ["# Provisional statistical findings — development cycles 2024–2025", "",
        "Status: PROVISIONAL_NOT_ACCEPTED. This is a reusable interpretation draft, not a finalized Results section, dataset freeze, or modeling authorization.", "",
        "## 1. Analytical population and measurement", "",
        "The unit is a province/territory × industry segment in a Q2 survey cycle. Actual use is reported use during the preceding 12 months, not a calendar-year adoption flow. Q3 planned use and its distinct conditional populations are not analyzed here. Segment counts are not business or survey-respondent counts.", "",
        "A–D is the primary quality regime; A–E is sensitivity and contains the primary sample. Published zeros remain observed values. Unpublished or unavailable estimates are not reconstructed. Means are unweighted segment summaries, not official national, provincial, or industry-wide population rates.", "",
        "### Illustrative case selection", "",
        "The examples use explicit selectors with usable evidence in the verified development summaries. Manufacturing and health care and social assistance illustrate positive matched changes in two sectors with different eligible geographic samples. Ontario and Saskatchewan illustrate contrasting regional patterns; Saskatchewan also illustrates how the reported mean changes when the quality regime expands from A–D to A–E. These are selected, non-exhaustive illustrations, not a comprehensive ranking, a representative sample of industries or regions, or a formally preregistered selection procedure. The examples do not establish causal explanations.", "",
        "## 2. Annual descriptive versus matched comparisons", ""]
    if "F05" in available:
        for year in ("2024", "2025"):
            r = summary("F05", comparison="annual_cross_section", period=year)["unweighted_mean_pct"]
            lines.append(f"The {year} annual A–D mean is {display(r['value'])}% across {r['n_eligible']}/{r['n_candidates']} eligible candidate segment-years ({r['evidence_id']}).")
        lines += ["", matched_text("F05", "all"), "",
                  "The annual means use different eligible cross-sectional populations. Their difference is not the mean change within the same segments. Matched estimates must be used for within-segment change claims; the annual and matched populations must not be pooled."]
    else:
        lines.append("F05 is excluded; no annual-versus-matched numerical interpretation is issued.")
    for heading, finding, codes in [("3. Industry findings", "F01", ("31-33", "62")), ("4. Regional findings", "F02", ("35", "47")), ("5. Overall matched changes", "F03", ("all",))]:
        lines += ["", f"## {heading}", ""]
        if finding in available:
            lines += [matched_text(finding, code) + "\n" for code in codes]
            lines += [LIMITS[finding]]
        else:
            lines.append(f"{finding} is excluded; no numerical claim is issued.")
    lines += ["", "## 6. Quality-regime sensitivity", ""]
    if "F04" in available:
        for code in ("all", "47"):
            for regime in ("A-D", "A-E"):
                lines += [matched_text("F04", code, regime), ""]
        lines += ["Interpret changes in sign or magnitude together with the reported eligible samples. " + LIMITS["F04"]]
    else:
        lines.append("F04 is excluded; no sensitivity conclusion is issued.")
    lines += ["", "## 7. Methodological limitations", "",
        "These are descriptive associations between published aggregate estimates, not causal effects or statistically established differences. Published values and exported summary means are rounded; unchanged values do not establish true population stability. Group populations differ, including geographic support across industries. A descriptive n < 5 flag is not an inferential validity threshold, and a larger n does not establish representativeness.", "",
        "Report values normally use one decimal; a nonzero mean change that would round to zero is described as a near-zero mean change, with the original source value retained in parentheses and in the evidence table. Near-zero describes magnitude, not proof of no change or statistical significance. Retaining source digits preserves traceability and does not establish additional statistical precision.", "",
        "Between-segment standard deviation is dispersion across estimates, not survey standard error. Quality bands do not provide exact variances or covariance. No p-values, confidence intervals, precision weights, or significance claims are produced. The two development cycles do not support long-term forecasting conclusions.", "",
        "All inputs retain their provisional status. Final publication requires the accepted dataset version and applicable reviews. PR approvals do not authorize dataset freeze, model selection, or final temporal evaluation. This component reads only reviewed development summaries and opens no protected 2026 observation files.", "",
        "## 8. Outstanding O1.4 dependency", "",
        "The submitted proposal (p. 5) commits regression contrasts for aggregate associations. Traceability item O1.4 marks these as optional and pending a team decision. Marginal descriptive summaries and matched changes do not establish the corresponding adjusted association. No contrast result is supplied here.", "",
        "Any later interpretation must reuse the authorized Core + Linear development model, accepted development data, reviewed preprocessing/coding, and estimable contrasts with explicit references and diagnostics. It must not fit another regression here, average LORO coefficients as a single regional association, infer causality, or use 2026 outcomes. O1.4 remains deferred until those inputs and the scope decision exist.", "",
        "## Evidence and reproduction", "",
        "Each numerical statement is keyed to statistical_findings.csv evidence IDs. Rows are evidence items, not independent statistical observations. Do not sum n across findings, regimes, or dimensions. For Tableau, use this table as an explanatory/provenance layer rather than joining it indiscriminately to segment observations or summing its measures.", "",
        "Run `python -B -m src.statistical_findings` from the repository root. The reviewed manifest and small tracked snapshots make this step offline and independent of untracked inputs. See docs/statistical_findings.md for the contract and checks.", "",
        config["input_representation_note"], "", "### Source snapshots", ""]
    used = {(r["source_pr"], r["source_commit"], r["source_file"]) for r in rows}
    for pr, commit, path in sorted(used):
        lines.append(f"- PR #{pr}, `{commit}`, [`{path}`](https://github.com/{config['repository']}/blob/{commit}/{path}). Exact selectors and SHA-256 values are recorded per evidence item.")
    lines += ["", "### Excluded candidate findings", ""]
    lines += [f"- {finding}: {reason}" for finding, reason in excluded] if excluded else ["None. All five preselected candidates have usable evidence under the checked contracts."]
    return "\n".join(lines).rstrip() + "\n"


def generate(manifest_path=DEFAULT_MANIFEST, root=ROOT):
    config, loaded = load_sources(manifest_path, root)
    rows, excluded = build_evidence(config, loaded)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8"), render_report(rows, excluded, config).encode("utf-8"), excluded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--root", type=Path, default=ROOT, help="Root containing the tracked snapshots")
    parser.add_argument("--output-root", type=Path, default=ROOT, help="Destination root for the two owned outputs")
    parser.add_argument("--check", action="store_true", help="Compare expected bytes without writing")
    args = parser.parse_args()
    try:
        table, report, excluded = generate(args.manifest, args.root)
        for relative, content in (("outputs/analysis/statistical_findings.csv", table), ("reports/statistical_findings.md", report)):
            path = args.output_root / relative
            if args.check:
                require(path.is_file() and path.read_bytes() == content, f"{relative}: missing or stale; regenerate the two owned outputs")
            else:
                inputs = [args.manifest.resolve()] + [(args.root / s["local_file"]).resolve() for s in json.loads(args.manifest.read_text(encoding="utf-8"))["sources"]]
                require(path.resolve() not in inputs and not path.is_symlink(), "Output cannot overwrite a source or symlink")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
        print(f"{'Verified' if args.check else 'Generated'} provisional evidence; excluded findings: {len(excluded)}")
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.exit(2, f"Statistical findings blocked: {exc}\n")


if __name__ == "__main__":
    main()
