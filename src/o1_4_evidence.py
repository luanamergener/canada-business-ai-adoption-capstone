"""Consume pinned O1.4 exports; never fit, score or select a predictive model.

Reuses the statistical-findings parsers. Source hashes establish byte identity,
not independent reproduction, execution authorization or inferential precision.
"""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
from .output_layout import output_path, historical_processor_sha256
import statistics

from src.statistical_findings import GEOS, INDUSTRIES, csv_rows, number, require, unique

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "config/o1_4_sources.json"
PREFIX = "outputs/model_results/development/"
COMMIT = "c31b5be1dce53448431a602132520f420c551b38"
SAMPLES = ("primary_AD", "sensitivity_AE")
DIMENSIONS = {"geography_code": GEOS, "industry_code": INDUSTRIES}
PRIOR = "prior_q2_adoption_percent"
SCHEMAS = {
    "linear_coefficients.csv": ("sample", "term", "code", "label", "reference_code", "reference_label", "estimate", "units", "status", "n_fit", "n_group", "n_reference", "small_group"),
    "linear_contrasts.csv": ("sample", "dimension", "first_code", "first_label", "second_code", "second_label", "direction", "difference_pp", "estimable", "n_fit", "n_first", "n_second", "shared_other_dimension_categories", "prior_range_overlap", "small_group"),
    "linear_group_support.csv": ("sample", "dimension", "code", "label", "candidate_segments", "included_segments", "excluded_segments", "small_group", "prior_min_percent", "prior_max_percent"),
    "sample_membership.csv": ("sample", "transition_id", "geography_code", "industry_code", "predictor_flag", "target_flag", "included", "reason"),
    "linear_residuals.csv": ("sample", "transition_id", "geography_code", "industry_code", PRIOR, "observed_percent", "fitted_percent", "residual_pp", "leverage", "internally_studentized_residual", "cooks_distance", "high_leverage_2p_over_n", "high_cook_4_over_n", "prediction_below_zero", "prediction_above_100", "range_tolerance_pp"),
}


def flag(value):
    require(value in ("True", "False"), "Expected explicit boolean text")
    return value == "True"


def integer(value):
    n = number(str(value), "count")
    require(n >= 0 and n == n.to_integral_value(), "Invalid integer count")
    return int(n)


def close(a, b, context):
    require(math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-9), context)


def load_sources(contract_path=CONTRACT, source_root=None):
    contract = json.loads(Path(contract_path).read_text(encoding="utf-8"))
    require(contract["source_pr"] == 25 and contract["source_commit"] == COMMIT,
            "Only the explicitly reviewed PR/commit is supported; review new pins separately")
    base = Path(source_root) if source_root is not None else ROOT / contract["snapshot_root"]
    allowed = {PREFIX + n for n in (*SCHEMAS, "linear_diagnostics.json", "model_configuration.json", "manifest.json")}
    allowed.add("docs/fernando_linear_handoff.md")
    specs = unique(contract["files"], ("path",), "source contract")
    require({k[0] for k in specs} == allowed, "Source contract file inventory mismatch")
    raw = {}
    for (relative,), spec in specs.items():
        path = base / relative
        require(not any(p.is_symlink() for p in (path, *path.parents)), "Symlink source prohibited")
        require(path.is_file(), f"Missing source: {relative}")
        data = path.read_bytes()
        require(hashlib.sha256(data).hexdigest() == spec["sha256"], f"Source SHA-256 mismatch: {relative}")
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        require(blob == spec["git_blob_sha"], f"Source Git blob mismatch: {relative}")
        raw[relative] = data
    model_manifest = json.loads(raw[PREFIX + "manifest.json"])
    for path, data in raw.items():
        name = Path(path).name
        if path.startswith(PREFIX) and name != "manifest.json":
            require(hashlib.sha256(data).hexdigest() == model_manifest["output_sha256"].get(name),
                    f"Model output fingerprint mismatch: {name}")
    tables = {n: csv_rows(raw[PREFIX + n], fields, n) for n, fields in SCHEMAS.items()}
    return contract, tables, json.loads(raw[PREFIX + "linear_diagnostics.json"]), model_manifest, json.loads(raw[PREFIX + "model_configuration.json"])


def validate(contract, tables, diagnostics, manifest, config):
    require(manifest.get("data_kind") == "ACCEPTED_DEVELOPMENT_2024_2025"
            and manifest.get("dataset_version") == contract["dataset_version"]
            and manifest.get("dataset_frozen") is True and manifest.get("real_data_fitted") is True
            and manifest.get("years") == [2024, 2025]
            and manifest.get("protected_outcomes_accessed") is False, "Incompatible development manifest")
    require(config.get("predictors") == ["geography_code", "industry_code", PRIOR]
            and config.get("linear_estimator") == "ordinary_least_squares"
            and config.get("intercept") is True and config.get("interactions") is False
            and config.get("sample_weights") is None and config.get("prediction_clipping") is False
            and config.get("categorical_encoding") == "drop_first_observed_code_sorted"
            and config.get("numeric_scaling") == "training_fit_standardization", "Unsupported O1.4 specification")
    require(type(config["settings"]["small_group_n"]) is int and config["settings"]["small_group_n"] >= 2,
            "Invalid small-group convention")
    for name, rows in tables.items():
        require({r["sample"] for r in rows} == set(SAMPLES), f"Missing/unknown sample in {name}")
    coefs = unique(tables["linear_coefficients.csv"], ("sample", "term", "code"), "coefficients")
    groups = unique(tables["linear_group_support.csv"], ("sample", "dimension", "code"), "support")
    members = unique(tables["sample_membership.csv"], ("sample", "transition_id"), "membership")
    residuals = unique(tables["linear_residuals.csv"], ("sample", "transition_id"), "residuals")
    contrasts = unique(tables["linear_contrasts.csv"], ("sample", "dimension", "first_code", "second_code"), "contrasts")
    fits = unique(diagnostics["fits"], ("sample",), "diagnostics")
    require(set(fits) == {(s,) for s in SAMPLES}, "Missing/unknown diagnostic sample")
    require(set(groups) == {(s, dim, code) for s in SAMPLES for dim, codes in DIMENSIONS.items() for code in codes},
            "Group inventory mismatch")
    require(set(contrasts) == {(s, dim, a, b) for s in SAMPLES for dim, codes in DIMENSIONS.items()
                               for a, b in itertools.combinations(codes, 2)}, "Contrast inventory mismatch")
    included = {}
    for sample in SAMPLES:
        n = contract["expected_counts"][sample]
        require(manifest["sample_counts"]["primary" if sample == SAMPLES[0] else "sensitivity"] == n,
                "Manifest sample count mismatch")
        expected_ids = {f"core:{g}:{i}:2024:2025" for g in GEOS for i in INDUSTRIES}
        ms = [r for r in tables["sample_membership.csv"] if r["sample"] == sample]
        require({r["transition_id"] for r in ms} == expected_ids, "Candidate membership grid mismatch")
        quality = "ABCD" if sample == SAMPLES[0] else "ABCDE"
        for r in ms:
            require(r["transition_id"] == f"core:{r['geography_code']}:{r['industry_code']}:2024:2025", "Membership key mismatch")
            require(r["predictor_flag"] in (*"ABCDEF", "..") and r["target_flag"] in (*"ABCDEF", ".."), "Unknown quality flag")
            require(flag(r["included"]) == (r["predictor_flag"] in quality and r["target_flag"] in quality), "Quality eligibility mismatch")
        included[sample] = {r["transition_id"] for r in ms if flag(r["included"])}
        rs = [r for r in tables["linear_residuals.csv"] if r["sample"] == sample]
        require(len(included[sample]) == n and len(rs) == n
                and {r["transition_id"] for r in rs} == included[sample], "Population count/keys mismatch")
        d = fits[(sample,)]
        require(d["n"] == n and d["rank"] == d["design_columns_with_intercept"] == 29
                and d["rank_deficient"] is False and d["residual_degrees_of_freedom"] == n - 29,
                "Unsupported/contradictory design rank or population")
        require(set(d["training_transition_ids"]) == included[sample]
                and len(d["training_transition_ids"]) == n, "Diagnostic fit membership mismatch")
        expected_terms = {("intercept", ""), (PRIOR, "")} | {(dim, code) for dim, codes in DIMENSIONS.items() for code in codes}
        require({(r["term"], r["code"]) for r in tables["linear_coefficients.csv"] if r["sample"] == sample} == expected_terms,
                "Coefficient term inventory mismatch")
        for term, code in expected_terms:
            r = coefs[sample, term, code]
            require(integer(r["n_fit"]) == n, "Coefficient population mismatch")
            number(r["estimate"], "coefficient")
            require(r["status"] in ("estimated", "reference_coding"), "Unidentified coefficient")
            expected_unit = ("2025 adoption percentage points per +1 percentage point in 2024" if term == PRIOR else
                             "2025 adoption percentage points" if term == "intercept" else
                             "adjusted difference in 2025 adoption percentage points versus reference")
            require(r["units"] == expected_unit, "Coefficient units mismatch")
        for dim, codes in DIMENSIONS.items():
            refs = [coefs[sample, dim, c] for c in codes if coefs[sample, dim, c]["status"] == "reference_coding"]
            require(len(refs) == 1 and refs[0]["code"] == d["reference_categories"][dim], "Reference category mismatch")
            ref = refs[0]
            require(ref["code"] == min(codes) and d["reference_labels"][dim] == ref["label"], "Reference coding/label mismatch")
            require(number(ref["estimate"], "reference") == 0, "Reference must be a coding zero")
            for code in codes:
                c, g = coefs[sample, dim, code], groups[sample, dim, code]
                subset = [r for r in rs if r[dim] == code]
                candidate_n = 16 if dim == "geography_code" else 13
                require(integer(g["included_segments"]) == integer(c["n_group"]) == len(subset)
                        and integer(g["candidate_segments"]) == candidate_n
                        and integer(g["excluded_segments"]) == candidate_n - len(subset), "Group support mismatch")
                require(c["reference_code"] == ref["code"] and c["reference_label"] == ref["label"]
                        and integer(c["n_reference"]) == integer(ref["n_group"]) and c["label"] == g["label"], "Reference/label support mismatch")
                require(flag(g["small_group"]) == (len(subset) < config["settings"]["small_group_n"]), "Small-group mismatch")
                require(flag(c["small_group"]) == (len(subset) < config["settings"]["small_group_n"]
                        or integer(ref["n_group"]) < config["settings"]["small_group_n"]), "Coefficient small-group mismatch")
                close(g["prior_min_percent"], min(number(r[PRIOR], "prior") for r in subset), "Prior support minimum mismatch")
                close(g["prior_max_percent"], max(number(r[PRIOR], "prior") for r in subset), "Prior support maximum mismatch")
            expected_pairs = set(itertools.combinations(codes, 2))
            require({(r["first_code"], r["second_code"]) for r in tables["linear_contrasts.csv"] if r["sample"] == sample and r["dimension"] == dim} == expected_pairs,
                    "Contrast coverage mismatch")
            for first, second in expected_pairs:
                r = contrasts[sample, dim, first, second]
                a, b = coefs[sample, dim, first], coefs[sample, dim, second]
                require(flag(r["estimable"]) and r["direction"] == "first minus second" and integer(r["n_fit"]) == n,
                        "Contrast estimability/direction mismatch")
                close(r["difference_pp"], number(a["estimate"], "a") - number(b["estimate"], "b"), "Contrast does not reconcile")
                require(integer(r["n_first"]) == integer(a["n_group"]) and integer(r["n_second"]) == integer(b["n_group"]), "Contrast support mismatch")
                require(r["first_label"] == a["label"] and r["second_label"] == b["label"]
                        and flag(r["small_group"]) == (integer(r["n_first"]) < config["settings"]["small_group_n"]
                        or integer(r["n_second"]) < config["settings"]["small_group_n"]), "Contrast labels/small-group mismatch")
                aa, bb = [x for x in rs if x[dim] == first], [x for x in rs if x[dim] == second]
                other = "industry_code" if dim == "geography_code" else "geography_code"
                require(integer(r["shared_other_dimension_categories"]) == len({x[other] for x in aa} & {x[other] for x in bb}), "Shared support mismatch")
                overlap = max(min(number(x[PRIOR], "prior") for x in aa), min(number(x[PRIOR], "prior") for x in bb)) <= min(max(number(x[PRIOR], "prior") for x in aa), max(number(x[PRIOR], "prior") for x in bb))
                require(flag(r["prior_range_overlap"]) == overlap, "Prior-range overlap mismatch")
        for r in rs:
            require(r["transition_id"] == f"core:{r['geography_code']}:{r['industry_code']}:2024:2025", "Residual key mismatch")
            for field in (PRIOR, "observed_percent"):
                require(0 <= number(r[field], field) <= 100, "Invalid observed endpoint")
            close(r["residual_pp"], number(r["observed_percent"], "observed") - number(r["fitted_percent"], "fitted"), "Residual identity mismatch")
            h = number(r["leverage"], "leverage")
            require(0 <= h < 1, "Unsupported leverage")
            tol = number(r["range_tolerance_pp"], "range tolerance")
            require(tol == Decimal(str(config["settings"]["range_tolerance_pp"])), "Range convention mismatch")
            fitted = number(r["fitted_percent"], "fitted")
            require(flag(r["prediction_below_zero"]) == (fitted < -tol) and flag(r["prediction_above_100"]) == (fitted > 100 + tol), "Range flags mismatch")
            require(flag(r["high_leverage_2p_over_n"]) == (float(h) > 2 * d["rank"] / n), "Leverage flag mismatch")
            require(flag(r["high_cook_4_over_n"]) == (float(number(r["cooks_distance"], "Cook")) > 4 / n), "Cook flag mismatch")
        sse = math.fsum(float(number(r["residual_pp"], "residual")) ** 2 for r in rs)
        close(sse, d["residual_sse_pp2"], "Residual SSE mismatch")
        close(math.sqrt(sse / d["residual_degrees_of_freedom"]), d["residual_standard_error_pp"], "Residual standard error mismatch")
        mse = sse / d["residual_degrees_of_freedom"]
        for r in rs:
            e, h = float(r["residual_pp"]), float(r["leverage"])
            close(r["internally_studentized_residual"], e / math.sqrt(mse * (1 - h)), "Studentized residual mismatch")
            close(r["cooks_distance"], e * e * h / (d["rank"] * mse * (1 - h) ** 2), "Cook formula mismatch")
        observed = [float(r["observed_percent"]) for r in rs]
        total = math.fsum((x - statistics.mean(observed)) ** 2 for x in observed)
        fit_metrics = d["in_sample_metrics_not_validation"]
        require(fit_metrics["n"] == n and fit_metrics["r2_status"] == "defined", "In-sample metric population/status mismatch")
        close(fit_metrics["r2"], 1 - sse / total, "In-sample R-squared mismatch")
        close(fit_metrics["rmse_pp"], math.sqrt(sse / n), "In-sample RMSE mismatch")
        close(fit_metrics["mae_pp"], statistics.mean(abs(float(r["residual_pp"])) for r in rs), "In-sample MAE mismatch")
        for field in ("condition_number_original_units", "condition_number_standardized_prior"):
            require(number(str(d[field]), field) > 0, "Invalid conditioning diagnostic")
        for v in d["vif"]:
            if v["vif"] is not None:
                require(number(str(v["vif"]), "VIF") >= 1 - Decimal("1e-9"), "Invalid VIF")
        close(sum(float(r["leverage"]) for r in rs), d["rank"], "Leverage trace mismatch")
        require(sum(flag(r["high_cook_4_over_n"]) for r in rs) == d["high_cook_count"]
                and sum(flag(r["high_leverage_2p_over_n"]) for r in rs) == d["high_leverage_count"], "Diagnostic flag totals mismatch")
    require(included[SAMPLES[0]] <= included[SAMPLES[1]], "Primary is not a sensitivity subset")
    for identifier in expected_ids:
        a, b = members[SAMPLES[0], identifier], members[SAMPLES[1], identifier]
        require((a["predictor_flag"], a["target_flag"]) == (b["predictor_flag"], b["target_flag"]), "Cross-sample quality mismatch")
    for identifier in included[SAMPLES[0]]:
        a, b = residuals[SAMPLES[0], identifier], residuals[SAMPLES[1], identifier]
        require(number(a[PRIOR], "prior") == number(b[PRIOR], "prior") and number(a["observed_percent"], "target") == number(b["observed_percent"], "target"), "Sample endpoints disagree")
    return coefs, contrasts, fits


def evidence(contract, tables, diagnostics, manifest, config):
    coefs, contrasts, fits = validate(contract, tables, diagnostics, manifest, config)
    associations = []
    for sample in SAMPLES:
        for (s, term, code), r in sorted(coefs.items()):
            if s != sample:
                continue
            associations.append(dict(sample=sample, evidence_id=f"coefficient:{term}:{code}", kind="coefficient", status=r["status"], dimension=term,
                first_code=code, second_code=r["reference_code"], first_label=r["label"], second_label=r["reference_label"],
                estimate=r["estimate"], units=r["units"], n_fit=r["n_fit"], n_first=r["n_group"], n_second=r["n_reference"],
                small_group=r["small_group"], prior_range_overlap="", shared_categories="", priority=term == PRIOR,
                source_file=PREFIX + "linear_coefficients.csv", source_selector=f"sample={sample};term={term};code={code}"))
        for (s, dim, first, second), r in sorted(contrasts.items()):
            if s != sample:
                continue
            associations.append(dict(sample=sample, evidence_id=f"contrast:{dim}:{first}:{second}", kind="contrast", status="adjusted_contrast", dimension=dim,
                first_code=first, second_code=second, first_label=r["first_label"], second_label=r["second_label"],
                estimate=r["difference_pp"], units="adjusted 2025 adoption difference in percentage points; first minus second",
                n_fit=r["n_fit"], n_first=r["n_first"], n_second=r["n_second"], small_group=r["small_group"],
                prior_range_overlap=r["prior_range_overlap"], shared_categories=r["shared_other_dimension_categories"],
                priority=(dim, first, second) in (("geography_code", "35", "47"), ("industry_code", "31-33", "62")),
                source_file=PREFIX + "linear_contrasts.csv", source_selector=f"sample={sample};dimension={dim};first={first};second={second}"))
    index = {(r["sample"], r["evidence_id"]): r for r in associations}
    sensitivity = []
    for r in associations:
        if r["sample"] != SAMPLES[0]:
            continue
        other = index[SAMPLES[1], r["evidence_id"]]
        a, b = number(r["estimate"], "primary"), number(other["estimate"], "sensitivity")
        sensitivity.append(dict(evidence_id=r["evidence_id"], primary_status=r["status"], sensitivity_status=other["status"],
            primary_estimate=r["estimate"], sensitivity_estimate=other["estimate"],
            sensitivity_minus_primary=str(b - a), units=r["units"], direction_changed=a * b < 0,
            n_primary=r["n_fit"], n_sensitivity=other["n_fit"], priority=r["priority"],
            interpretation_limit="Overlapping populations and refitting; not a causal effect of quality E or a significance test"))
    summary = []
    for sample in SAMPLES:
        d = fits[sample,]
        rs = [r for r in tables["linear_residuals.csv"] if r["sample"] == sample]
        values = sorted(float(r["residual_pp"]) for r in rs)
        q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
        metrics = {"n": d["n"], "excluded_candidates": 208 - d["n"], "rank": d["rank"],
            "design_columns": d["design_columns_with_intercept"], "residual_df": d["residual_degrees_of_freedom"],
            "condition_original": d["condition_number_original_units"], "condition_standardized": d["condition_number_standardized_prior"],
            "maximum_vif": max(v["vif"] for v in d["vif"] if v["vif"] is not None),
            "residual_min_pp": min(values), "residual_q1_pp": q1, "residual_median_pp": statistics.median(values),
            "residual_q3_pp": q3, "residual_max_pp": max(values), "residual_mean_pp": statistics.mean(values),
            "fitted_below_zero": sum(flag(r["prediction_below_zero"]) for r in rs),
            "fitted_above_100": sum(flag(r["prediction_above_100"]) for r in rs),
            "high_leverage_flags": d["high_leverage_count"], "cook_flags": d["high_cook_count"],
            "regions_present": len({r["geography_code"] for r in rs}), "industries_present": len({r["industry_code"] for r in rs}),
            "small_groups": sum(flag(r["small_group"]) for r in tables["linear_group_support.csv"] if r["sample"] == sample)}
        metrics.update({"in_sample_" + k: v for k, v in d["in_sample_metrics_not_validation"].items() if k in ("mae_pp", "rmse_pp", "r2")})
        for metric, value in metrics.items():
            derived = metric in {"residual_min_pp", "residual_q1_pp", "residual_median_pp", "residual_q3_pp", "residual_max_pp", "residual_mean_pp",
                                 "fitted_below_zero", "fitted_above_100", "maximum_vif", "regions_present", "industries_present", "small_groups", "excluded_candidates"}
            summary.append(dict(sample=sample, metric=metric, value=value,
                evidence_basis="derived from published exports" if derived else "extracted from source diagnostics",
                source_files=PREFIX + ("linear_residuals.csv; " + PREFIX + "linear_group_support.csv; " + PREFIX + "linear_diagnostics.json" if derived else "linear_diagnostics.json"),
                limitation="Full-development diagnostics; no new fit, influence deletion test, inference or predictive validation"))
    return associations, sensitivity, summary


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def products(contract_path=CONTRACT, source_root=None):
    contract, tables, diagnostics, manifest, config = load_sources(contract_path, source_root)
    associations, sensitivity, summary = evidence(contract, tables, diagnostics, manifest, config)
    out = {"outputs/analysis/o1_4_adjusted_associations.csv": csv_bytes(associations),
           "outputs/analysis/o1_4_sensitivity.csv": csv_bytes(sensitivity),
           "outputs/analysis/o1_4_diagnostic_summary.csv": csv_bytes(summary)}
    provenance = {"schema": "o1-4-evidence-v1", "source_repository": contract["source_repository"],
        "source_pr": 25, "source_commit": contract["source_commit"], "dataset_version": manifest["dataset_version"],
        "dataset_frozen_in_source": manifest["dataset_frozen"], "source_status": manifest["status"],
        "source_files": contract["files"], "upstream_input_sha256": manifest["input_sha256"],
        "model_specification": config, "population_counts": contract["expected_counts"],
        "population_definition": "Matched GEO x NAICS 2024-to-2025 aggregate Q2 actual-use estimates; A-D primary/A-E sensitivity at both endpoints",
        "validation": "Pinned bytes, table keys, eligibility, units, all contrasts, support and exported diagnostic consistency",
        "reconciliation_tolerance": {"relative": 1e-9, "absolute": 1e-9,
            "purpose": "Allow floating-point export arithmetic differences; not sampling uncertainty or a substantive threshold"},
        "independent_model_reproduction": False, "operational_authorization_verified": False,
        "protected_outcomes_accessed": False, "models_fitted_or_scored": False,
        "pending": ["PR25 operational execution decision/evidence", "Independent peer review of O1.4 nested comparison and documented execution departure", "Report integration"],
        "source_contract_sha256": hashlib.sha256(Path(contract_path).read_bytes()).hexdigest(),
        "processor_sha256": historical_processor_sha256(__file__)}
    priorities = [r for r in associations if r["priority"]]
    doc = """# O1.4 technical evidence package

## Analytical objective
Organize descriptive adjusted aggregate associations of Q2 2025 actual AI use with Q2 2024 actual AI use, geography and industry. Q2 measures use over the previous twelve months, not new calendar-year adoption. This is technical evidence, not an academic Results or Discussion section.

## Data and populations
The accepted development-panel-v1 is the upstream dataset. The model handoff remains under peer review. Primary A-D and sensitivity A-E require eligible quality at both endpoints: 156 and 193 unique matched segments from 208 candidates; exclusions are 52 and 15. Both include 13 geographies and 16 industries. Published zero estimates remain valid. No missing-value imputation or new population construction is performed here. Source snapshots preserve the complete coefficient, contrast, support and membership tables.

## Model specification
Q2 2025 adoption (%) = intercept + beta * Q2 2024 adoption (%) + region indicators + industry indicators + error.
The upstream full-development OLS fits are additive and unweighted, with no interactions. References are identified from the exports and checked against diagnostics: Newfoundland and Labrador (10), and Agriculture, forestry, fishing and hunting (11). Exported prior coefficients are pp of 2025 adoption per +1 pp in 2024; categorical coefficients and contrasts are adjusted pp differences. Coefficients are not averaged across LORO folds. No historical Python implementation or exact reproduction of proposal feasibility scores is claimed.

## Verified statistical evidence
The associations table preserves all 62 coefficient/reference rows and 396 contrasts. Each row includes its source file and selector. The three priorities below were selected before this processor, following the reviewed handoff; they do not replace the complete tables or establish rankings.
The association `status` preserves `estimated` or `reference_coding` from the coefficient source; adjusted comparisons use `adjusted_contrast`. The sensitivity table retains both `primary_status` and `sensitivity_status`. Reference-category zeros are coding identities, not estimates of absent association. Status is determined by source metadata, never by whether an estimate equals zero. Reference rows remain in both exports for completeness; their zero differences are not empirical stability evidence.

| Sample | Evidence ID | Estimate | n fit | First-group n | Second-group n |
| --- | --- | ---: | ---: | ---: | ---: |
"""
    for r in priorities:
        doc += f"| {r['sample']} | {r['evidence_id']} | {r['estimate']} | {r['n_fit']} | {r['n_first']} | {r['n_second']} |\n"
    doc += "\n## Diagnostic evidence index\n\n| Sample | Metric | Value | Basis |\n| --- | --- | ---: | --- |\n"
    for r in summary:
        doc += f"| {r['sample']} | {r['metric']} | {r['value']} | {r['evidence_basis']} |\n"
    doc += """
## Sensitivity
The sensitivity table reports A-E minus A-D and directional changes for every coefficient/contrast. These are overlapping, separately fitted populations. Differences combine eligibility composition and refitting; they are not causal effects of quality E or independent-sample significance tests. Numerical estimability and preserved sign do not establish precision or influence robustness.

## Diagnostics
The long diagnostic table separates extracted fit diagnostics from summaries calculated from published residual/support exports. It includes rank, conditioning, VIF, residual quantiles, in-sample fit, range flags, leverage, Cook flags and coverage. In-sample R-squared is not LORO or temporal performance. Negative fitted values are retained as model limitations, not valid adoption percentages. Leverage/Cook thresholds are inspection flags; no observations are removed. Finance and Information have sparse primary support. No influential-observation deletion analysis is performed or claimed.

## Interpretation boundaries
Aggregate segments are not individual businesses. Equal-weight domain regressions are not national business-weighted estimates. No causal effects, unsupported policy conclusions, p-values or confidence intervals are produced. Quality letters do not identify exact sampling variances/covariances. Regional/industry dependence, bounded rates, influence, unequal support and specification constrain interpretation.

## Outstanding evidence gaps
The exact accepted transition manifest is now published at PR25 commit d1b48267dc53905eb57962ba8b104f3492c0e9d8, path `data/reference/week4_modeling/transition_manifest.json`, with verified SHA-256 `e650ce7bc7350db96f7a25064c6eb62e2043933d7c58d17728330c1191f55238`. The updated documentation at d9ea55c0994234b9397c82545ed38ec0260937e8 identifies all seven inputs. Original model outputs and the nine historical snapshots remain unchanged; the older handoff guide is preserved as reviewed evidence, not rewritten as current documentation.

PR25 explicitly documents its historical operational-control deviation; its proposed team decision remains separate from this contribution. Fernando explicitly instructed execution of the new development-only nested OLS comparison on 2026-11-09, with actual conditions and departures recorded rather than claiming W1-02 compliance or independent signoff. The eight model records and ten incremental comparisons are now available in `outputs/analysis/o1_4_nested_model_metrics.csv` and `outputs/analysis/o1_4_incremental_r2.csv`, with execution conditions, hashes and M3 reconciliation in `o1_4_nested_provenance.json`. See `docs/o1_4_nested_model_comparison.md` for results and limitations. The original association exports and nine snapshots remain unchanged. These numerical checks do not establish operational compliance, causal inference or independent peer reproduction.

Methods literature for the eventual academic narrative has not been independently verified here; no APA citations or final Results/Discussion are invented. Carlos's peer review and Fernando's report integration remain separate. The proposal and Revised Plan define the descriptive aggregate scope; no additional syllabus/student-guide requirements are asserted because those documents were not located in the available project workspace.

## Reproduce this evidence integration
Run `python -B -m src.o1_4_evidence` and then `python -B -m src.o1_4_evidence --check` from the repository root. This reads nine pinned snapshots, never fits a model and never reads 2026 outcomes. `--source-root PATH` can instead consume the same relative source paths from a reviewed checkout/archive; all pinned hashes must still match. `--output-root PATH` writes the evidence package outside the checkout if needed. Updating source pins requires a new explicit review.

## Source provenance
"""
    doc += f"Source PR: #25; commit: `{contract['source_commit']}`. Contract: `config/o1_4_sources.json`.\n\n"
    for spec in contract["files"]:
        doc += f"- `{spec['path']}` — SHA-256 `{spec['sha256']}`\n"
    out["docs/o1_4_evidence_package.md"] = doc.encode("utf-8")
    provenance["output_sha256"] = {p: hashlib.sha256(b).hexdigest() for p, b in out.items()}
    out["outputs/analysis/o1_4_provenance.json"] = (json.dumps(provenance, indent=2, sort_keys=True) + "\n").encode()
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--output-root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true", help="Read-only byte comparison of all generated artifacts")
    args = parser.parse_args(argv)
    output = products(source_root=args.source_root)
    # Validate every input before any output write. No source files are rewritten.
    for relative, data in output.items():
        path = output_path(args.output_root, relative)
        if args.check:
            require(path.is_file() and path.read_bytes() == data, f"Missing/stale evidence output: {relative}")
        else:
            require(not any(p.is_symlink() for p in (path, *path.parents)), "Symlink output prohibited")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    print(f"{'Checked' if args.check else 'Wrote'} {len(output)} historical O1.4 evidence artifacts; no models fitted")
    print("Current routing source SHA-256:", hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
