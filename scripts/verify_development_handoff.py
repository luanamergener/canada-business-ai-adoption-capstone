"""Independent exported-result checks, with optional statsmodels cross-check.

The historical default recomputes OLS, nested Ridge and baselines. The explicit
--artifacts-only mode checks saved outputs without model fitting. Neither mode
imports the modeling module, reads raw sources or future outcomes, or replaces
analytical input/output files.
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def close(a, b, label, atol=1e-8):
    if not np.allclose(a, b, atol=atol, rtol=1e-8):
        raise AssertionError(label)


def manual_predictions(train, held, *, alpha=None):
    """Independent explicit design; no sklearn or modeling-module calls."""
    mean = np.mean([float(r["prior_q2_adoption_percent"]) for r in train])
    scale = np.std([float(r["prior_q2_adoption_percent"]) for r in train])
    if scale == 0:
        scale = 1.
    geos = sorted({r["geography_code"] for r in train})
    industries = sorted({r["industry_code"] for r in train})
    def design(rows):
        return np.array([[1., (float(r["prior_q2_adoption_percent"]) - mean) / scale,
                          *[float(r["geography_code"] == g) for g in geos[1:]],
                          *[float(r["industry_code"] == i) for i in industries[1:]]] for r in rows])
    x, x_held = design(train), design(held)
    y = np.array([float(r["observed_percent"]) for r in train])
    if alpha is None:
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
    else:
        penalty = np.eye(x.shape[1]) * alpha
        penalty[0, 0] = 0.  # Intercept is not penalized.
        beta = np.linalg.solve(x.T @ x + penalty, x.T @ y)
    return x_held @ beta


def artifact_require(condition, message):
    if not condition:
        raise ValueError(message)


def artifact_metrics(observed, predicted):
    """Independent arithmetic only; undefined R-squared remains explicit."""
    artifact_require(len(observed) == len(predicted), "Metric sample mismatch")
    y, p = list(map(float, observed)), list(map(float, predicted))
    artifact_require(all(math.isfinite(x) for x in y + p), "Nonfinite metric input")
    if not y:
        return dict(n=0, mae_pp=None, rmse_pp=None, r2=None, r2_status="empty_group")
    errors = [a - b for a, b in zip(y, p)]
    mean = math.fsum(y) / len(y)
    total = math.fsum((a - mean) ** 2 for a in y)
    squared = math.fsum(e * e for e in errors)
    status = "fewer_than_two_observations" if len(y) < 2 else "constant_target" if all(a == y[0] for a in y) else "defined"
    return dict(n=len(y), mae_pp=math.fsum(abs(e) for e in errors) / len(y),
                rmse_pp=math.sqrt(squared / len(y)),
                r2=1 - squared / total if status == "defined" else None, r2_status=status)


def artifact_number(actual, expected, label):
    if expected is None:
        artifact_require(actual is None or actual == "", label + ": expected empty")
    else:
        value = float(actual)
        artifact_require(math.isfinite(value) and math.isfinite(float(expected)) and
                         math.isclose(value, expected, rel_tol=1e-8, abs_tol=1e-8), label)


def check_artifact_errors(row, prediction_field, expected_tolerance=None):
    """Check cached errors and range flags without changing the raw prediction."""
    y, p = float(row["observed_percent"]), float(row[prediction_field])
    artifact_require(math.isfinite(y) and math.isfinite(p), "Nonfinite prediction")
    error = y - p
    artifact_number(row["residual_pp"], error, "Residual sign/value")
    if prediction_field == "predicted_percent":
        artifact_require({"absolute_error_pp", "squared_error_pp2"} <= set(row), "Missing cached prediction errors")
    for field, expected in (("absolute_error_pp", abs(error)), ("squared_error_pp2", error * error)):
        if field in row:
            artifact_number(row[field], expected, field)
    tolerance = float(row["range_tolerance_pp"])
    artifact_require(math.isfinite(tolerance) and 0 <= tolerance < 1, "Invalid range tolerance")
    if expected_tolerance is not None:
        artifact_require(tolerance == expected_tolerance, "Range convention mismatch")
    flags = {"prediction_below_zero": p < -tolerance, "prediction_above_100": p > 100 + tolerance,
             "prediction_near_zero": -tolerance <= p <= tolerance,
             "prediction_near_100": 100 - tolerance <= p <= 100 + tolerance}
    for field, expected in flags.items():
        artifact_require(row[field] == str(expected), "Inconsistent " + field)


def verify_recorded_artifacts(result_dir):
    """Validate exports using arithmetic/matrix identities; never refit a model.

    Complements the historical alternate-estimator review. Does not call
    manual_predictions, sklearn, statsmodels fitting or the modeling module.
    """
    root = Path(result_dir)
    manifest = json.loads((root / "manifest.json").read_text())
    required = {"model_configuration.json", "oof_predictions.csv", "linear_residuals.csv", "linear_diagnostics.json",
                "fit_evidence.json", "ridge_tuning.json", "model_comparison.csv", "group_metrics.csv",
                "linear_coefficients.csv", "linear_contrasts.csv", "sample_membership.csv"}
    artifact_require(required <= set(manifest["output_sha256"]), "Missing result hashes")
    for name, digest in manifest["output_sha256"].items():
        artifact_require(Path(name).name == name and (root / name).is_file(), "Invalid result filename")
        artifact_require(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, "Result hash: " + name)
    config = json.loads((root / "model_configuration.json").read_text())
    artifact_require(hashlib.sha256((root / "model_configuration.json").read_bytes()).hexdigest()
                     == manifest["configuration_sha256"], "Configuration hash")
    predictions = read_csv(root / "oof_predictions.csv")
    residuals = read_csv(root / "linear_residuals.csv")
    diagnostics = json.loads((root / "linear_diagnostics.json").read_text())["fits"]
    fits = json.loads((root / "fit_evidence.json").read_text())["fits"]
    models = {"linear", "ridge", "training_mean", "persistence"}
    expected_samples = {"primary_AD": manifest["sample_counts"]["primary"],
                        "sensitivity_AE": manifest["sample_counts"]["sensitivity"]}
    artifact_require(len(diagnostics) == len(expected_samples) and
                     {d["sample"] for d in diagnostics} == set(expected_samples), "Diagnostic sample coverage")
    source, lookup, fit_index = {}, {}, {}
    for row in residuals:
        key = row["sample"], row["transition_id"]
        artifact_require(key not in source, "Duplicate full-fit key")
        source[key] = row
        check_artifact_errors(row, "fitted_percent", config["settings"]["range_tolerance_pp"])
    artifact_require({s for s, _ in source} == set(expected_samples) and
                     all(sum(s == sample for s, _ in source) == count for sample, count in expected_samples.items()),
                     "Full-fit sample coverage")
    membership = read_csv(root / "sample_membership.csv")
    member_keys = set()
    universe = {}
    for sample in expected_samples:
        candidates = [m for m in membership if m["sample"] == sample]
        artifact_require(len(candidates) == manifest["sample_counts"]["candidates"], "Candidate membership coverage")
        for row in candidates:
            key = sample, row["transition_id"]
            artifact_require(key not in member_keys and row["included"] in {"True", "False"}, "Duplicate/invalid membership")
            member_keys.add(key)
            artifact_require((row["included"] == "True") == (key in source), "Membership inclusion mismatch")
        universe[sample] = {field: sorted({m[field] for m in candidates}) for field in ("geography_code", "industry_code")}
    artifact_require(len(member_keys) == len(membership), "Unknown membership sample")
    for row in predictions:
        key = row["sample"], row["model"], row["transition_id"]
        artifact_require(row["model"] in models and key not in lookup, "Unknown model or duplicate prediction")
        artifact_require(row["data_kind"] == manifest["data_kind"], "Prediction data-kind mismatch")
        reference = source[(row["sample"], row["transition_id"])]
        for field in ("geography_code", "industry_code"):
            artifact_require(row[field] == reference[field], "Prediction key mismatch")
        for field in ("prior_q2_adoption_percent", "observed_percent"):
            artifact_number(row[field], float(reference[field]), "Endpoint mismatch")
        artifact_require(row["fold_id"] == "leave_out:" + row["geography_code"], "Prediction fold mismatch")
        check_artifact_errors(row, "predicted_percent", config["settings"]["range_tolerance_pp"])
        lookup[key] = row
    for sample in {s for s, _ in source}:
        ids = {i for s, i in source if s == sample}
        for model in models:
            artifact_require({i for s, m, i in lookup if (s, m) == (sample, model)} == ids, "Unmatched model samples")
    for fit in fits:
        sample, model, geo = fit["sample"], fit["model"], fit["held_out_geography"]
        key = sample, model, geo
        artifact_require(key not in fit_index and model in models, "Duplicate/unknown fit record")
        fit_index[key] = fit
        all_ids = {i for s, i in source if s == sample}
        held = {i for i in all_ids if source[(sample, i)]["geography_code"] == geo}
        train = all_ids - held
        artifact_require(len(fit["training_transition_ids"]) == len(train) and
                         len(fit["held_out_transition_ids"]) == len(held), "Duplicate fold member")
        artifact_require(set(fit["training_transition_ids"]) == train and
                         set(fit["held_out_transition_ids"]) == held, "Fold membership mismatch")
        training = [source[(sample, i)] for i in fit["training_transition_ids"]]
        if model in {"linear", "ridge"}:
            prior = [float(r["prior_q2_adoption_percent"]) for r in training]
            mean = math.fsum(prior) / len(prior)
            scale = math.sqrt(math.fsum((a - mean) ** 2 for a in prior) / len(prior)) or 1.
            artifact_number(fit["prior_training_mean"], mean, "Training-only centering")
            artifact_number(fit["prior_training_scale"], scale, "Training-only scaling")
            for field, categories in (("geography_code", "training_geographies"), ("industry_code", "training_industries")):
                codes = sorted({r[field] for r in training})
                artifact_require(fit[categories] == codes and fit["reference_categories"][field] == codes[0], "Training categories")
            for i in held:
                row = source[(sample, i)]
                expected = fit["intercept"]
                for term, beta in fit["coefficients"].items():
                    if term == "prior__prior_q2_adoption_percent":
                        value = (float(row["prior_q2_adoption_percent"]) - fit["prior_training_mean"]) / fit["prior_training_scale"]
                    elif term.startswith("category__geography_code_"):
                        value = float(row["geography_code"] == term.removeprefix("category__geography_code_"))
                    elif term.startswith("category__industry_code_"):
                        value = float(row["industry_code"] == term.removeprefix("category__industry_code_"))
                    else:
                        raise ValueError("Unknown fitted coefficient")
                    expected += beta * value
                artifact_number(lookup[(sample, model, i)]["predicted_percent"], expected, "Saved-coefficient prediction")
        elif model == "training_mean":
            expected = math.fsum(float(r["observed_percent"]) for r in training) / len(training)
            for i in held:
                artifact_number(lookup[(sample, model, i)]["predicted_percent"], expected, "Training-mean baseline")
        else:
            for i in held:
                artifact_number(lookup[(sample, model, i)]["predicted_percent"], float(source[(sample, i)]["prior_q2_adoption_percent"]), "Persistence baseline")
    expected_fits = {(s, m, r["geography_code"]) for (s, _), r in source.items() for m in models}
    artifact_require(set(fit_index) == expected_fits, "Incomplete fold records")
    tuning = json.loads((root / "ridge_tuning.json").read_text())["folds"]
    tuning_keys, inner_count = set(), 0
    for record in tuning:
        key = record["sample"], record["held_out_geography"]
        artifact_require(key not in tuning_keys, "Duplicate tuning record")
        tuning_keys.add(key)
        fit = fit_index[(key[0], "ridge", key[1])]
        outer = set(fit["training_transition_ids"])
        artifact_require(set(record["training_transition_ids"]) == outer, "Ridge outer training mismatch")
        scores = record["scores"]
        artifact_require(len(scores) == len(config["settings"]["ridge_alphas"]) and
                         {s["alpha"] for s in scores} == set(config["settings"]["ridge_alphas"]), "Alpha grid mismatch")
        best = min(s["inner_pooled_mae_pp"] for s in scores)
        chosen = min(s["alpha"] for s in scores if s["inner_pooled_mae_pp"] <= best + config["settings"]["tie_tolerance"])
        artifact_require(chosen == record["selected_alpha"] == fit["selected_alpha"], "Ridge selection mismatch")
        inner_keys = set()
        for inner in record["inner_fits"]:
            inner_key = inner["alpha"], inner["inner_held_out_geography"]
            artifact_require(inner_key not in inner_keys, "Duplicate inner fit")
            inner_keys.add(inner_key)
            held = {i for i in outer if source[(key[0], i)]["geography_code"] == inner_key[1]}
            artifact_require(len(inner["held_out_transition_ids"]) == len(held) and
                             len(inner["training_transition_ids"]) == len(outer - held), "Duplicate inner member")
            artifact_require(set(inner["held_out_transition_ids"]) == held and
                             set(inner["training_transition_ids"]) == outer - held, "Inner membership leakage/mismatch")
            inner_count += 1
        expected = {(a, source[(key[0], i)]["geography_code"]) for a in config["settings"]["ridge_alphas"] for i in outer}
        artifact_require(inner_keys == expected, "Incomplete inner folds")
    artifact_require(tuning_keys == {(s, g) for s, m, g in expected_fits if m == "ridge"}, "Incomplete tuning records")
    metric_count, metric_keys = 0, set()
    comparisons, groups = read_csv(root / "model_comparison.csv"), read_csv(root / "group_metrics.csv")
    artifact_require(all(x["group_type"] == "overall" for x in comparisons) and
                     all(x["group_type"] != "overall" for x in groups), "Misrouted metric rows")
    for item in comparisons + groups:
        group, code = item["group_type"], item["group_code"]
        metric_key = item["sample"], item["model"], group, code
        artifact_require(metric_key not in metric_keys, "Duplicate metric row")
        metric_keys.add(metric_key)
        artifact_require(group in {"overall", "geography", "industry", "domain", "prior_rate"}, "Unknown metric group")
        def included(row):
            if group == "geography": return row["geography_code"] == code
            if group == "industry": return row["industry_code"] == code
            if group == "domain": return (row["geography_code"] in {"60", "61", "62"}) == (code == "territories")
            if group == "prior_rate": return (float(row["prior_q2_adoption_percent"]) == 0) == (code == "zero")
            return True
        subset = [p for p in predictions if (p["sample"], p["model"]) == (item["sample"], item["model"]) and included(p)]
        expected = artifact_metrics([p["observed_percent"] for p in subset], [p["predicted_percent"] for p in subset])
        artifact_require(int(item["n"]) == expected["n"] and item["r2_status"] == expected["r2_status"], "Metric support/status")
        for field in ("mae_pp", "rmse_pp", "r2"): artifact_number(item[field], expected[field], field)
        baseline = [lookup[(p["sample"], "persistence", p["transition_id"])] for p in subset]
        base = artifact_metrics([p["observed_percent"] for p in baseline], [p["predicted_percent"] for p in baseline])
        for field, metric in (("mae_reduction_vs_persistence_pp", "mae_pp"), ("rmse_reduction_vs_persistence_pp", "rmse_pp")):
            artifact_number(item[field], base[metric] - expected[metric] if subset else None, "Baseline improvement direction")
        artifact_require(item["small_group"] == str(len(subset) < config["settings"]["small_group_n"]), "Small-group flag")
        for field, flag in (("predictions_below_zero", "prediction_below_zero"), ("predictions_above_100", "prediction_above_100"),
                            ("predictions_near_zero", "prediction_near_zero"), ("predictions_near_100", "prediction_near_100")):
            artifact_require(int(item[field]) == sum(p[flag] == "True" for p in subset), "Range-summary count")
        artifact_require(float(item["range_tolerance_pp"]) == config["settings"]["range_tolerance_pp"], "Summary range convention")
        metric_count += 1
    expected_metric_keys = set()
    for sample in expected_samples:
        sample_rows = [p for p in predictions if p["sample"] == sample]
        group_keys = [("overall", "all"), ("domain", "provinces"), ("domain", "territories"),
                      ("prior_rate", "zero"), ("prior_rate", "nonzero")]
        group_keys += [("geography", c) for c in {p["geography_code"] for p in sample_rows}]
        group_keys += [("industry", c) for c in {p["industry_code"] for p in sample_rows}]
        expected_metric_keys.update((sample, model, group, code) for model in models for group, code in group_keys)
    artifact_require(metric_keys == expected_metric_keys, "Metric coverage mismatch")
    coefficients = read_csv(root / "linear_coefficients.csv")
    contrasts = read_csv(root / "linear_contrasts.csv")
    coefficient_keys = [(c["sample"], c["term"], c["code"]) for c in coefficients]
    expected_coefficient_keys = {(sample, term, "") for sample in expected_samples for term in ("intercept", "prior_q2_adoption_percent")}
    expected_coefficient_keys.update((sample, field, code) for sample in expected_samples for field, codes in universe[sample].items() for code in codes)
    artifact_require(len(coefficient_keys) == len(set(coefficient_keys)) and set(coefficient_keys) == expected_coefficient_keys,
                     "Coefficient coverage mismatch")
    contrast_keys = [(c["sample"], c["dimension"], c["first_code"], c["second_code"]) for c in contrasts]
    expected_contrast_keys = {(sample, field, a, b) for sample in expected_samples for field, codes in universe[sample].items()
                             for a, b in itertools.combinations(codes, 2)}
    artifact_require(len(contrast_keys) == len(set(contrast_keys)) and set(contrast_keys) == expected_contrast_keys,
                     "Contrast coverage mismatch")
    checked_contrasts = 0
    for d in diagnostics:
        sample_rows = [r for r in residuals if r["sample"] == d["sample"]]
        artifact_require(len(sample_rows) == d["n"], "Full-fit sample count")
        terms = [(t[0], t[1]) for t in d["original_unit_terms"]]
        x = np.array([[1. if term == "intercept" else float(r[term]) if term == "prior_q2_adoption_percent"
                       else float(r[term] == code) for term, code in terms] for r in sample_rows])
        beta = np.array(d["original_unit_coefficients"])
        index = {term: j for j, term in enumerate(terms)}
        for coefficient in [c for c in coefficients if c["sample"] == d["sample"]]:
            if coefficient["status"] == "estimated":
                artifact_number(coefficient["estimate"], beta[index[(coefficient["term"], coefficient["code"])]], "Original-unit coefficient")
            elif coefficient["status"] == "reference_coding":
                artifact_number(coefficient["estimate"], 0., "Reference coding identity")
        for contrast in [c for c in contrasts if c["sample"] == d["sample"]]:
            artifact_require(contrast["direction"] == "first minus second", "Contrast direction label")
            if contrast["estimable"] == "True":
                first = beta[index[(contrast["dimension"], contrast["first_code"])]] if (contrast["dimension"], contrast["first_code"]) in index else 0.
                second = beta[index[(contrast["dimension"], contrast["second_code"])]] if (contrast["dimension"], contrast["second_code"]) in index else 0.
                artifact_number(contrast["difference_pp"], first - second, "Contrast direction/value")
            else:
                artifact_number(contrast["difference_pp"], None, "Non-estimable contrast")
            checked_contrasts += 1
        close(x @ beta, [float(r["fitted_percent"]) for r in sample_rows], "Original-unit reconstruction")
        u, singular, _ = np.linalg.svd(x, full_matrices=False)
        rank = int(np.sum(singular > np.finfo(float).eps * max(x.shape) * singular[0]))
        artifact_require(rank == d["rank"], "Design rank")
        artifact_require(d["design_columns_with_intercept"] == x.shape[1] and
                         d["rank_deficient"] == (rank < x.shape[1]), "Design dimensions/status")
        close(singular, d["singular_values_original_units"], "Design singular values")
        artifact_number(d["condition_number_original_units"], float(np.linalg.cond(x)), "Design condition number")
        leverage = np.sum(u[:, :rank] ** 2, axis=1)
        close(leverage, [float(r["leverage"]) for r in sample_rows], "Leverage")
        error = np.array([float(r["residual_pp"]) for r in sample_rows])
        df = len(error) - rank
        artifact_require(df == d["residual_degrees_of_freedom"], "Residual degrees of freedom")
        mse = float(error @ error) / df if df > 0 else None
        exact = np.allclose([float(r["observed_percent"]) for r in sample_rows], x @ beta, atol=1e-12, rtol=1e-12)
        for j, row in enumerate(sample_rows):
            defined = not exact and mse is not None and mse > 0 and 1 - leverage[j] > 1e-12
            studentized = float(error[j] / math.sqrt(mse * (1 - leverage[j]))) if defined else None
            cook = float(error[j] ** 2 / (rank * mse) * leverage[j] / (1 - leverage[j]) ** 2) if defined else None
            artifact_number(row["internally_studentized_residual"], studentized, "Studentized residual")
            artifact_number(row["cooks_distance"], cook, "Cook distance")
            artifact_require(row["high_leverage_2p_over_n"] == str(bool(leverage[j] > 2 * rank / len(error))), "Leverage inspection flag")
            artifact_require(row["high_cook_4_over_n"] == str(cook is not None and cook > 4 / len(error)), "Cook inspection flag")
        if rank == x.shape[1]:
            pseudoinverse = np.linalg.pinv(x)
            inverse = pseudoinverse @ pseudoinverse.T
            for j, item in enumerate(d["vif"], start=1):
                artifact_number(item["vif"], float(np.sum((x[:, j] - np.mean(x[:, j])) ** 2) * inverse[j, j]), "VIF")
        measured = artifact_metrics([r["observed_percent"] for r in sample_rows], [r["fitted_percent"] for r in sample_rows])
        for field in ("mae_pp", "rmse_pp", "r2"): artifact_number(d["in_sample_metrics_not_validation"][field], measured[field], "Full-fit metric")
    return {"status": "PASSED", "mode": "ARTIFACTS_ONLY_NO_REFIT", "prediction_rows_checked": len(predictions),
            "cached_error_and_range_rows_checked": len(predictions) + len(residuals), "metric_rows_checked": metric_count,
            "outer_model_fold_records_checked": len(fits), "ridge_inner_membership_records_checked": inner_count,
            "full_fit_rows_checked": len(residuals), "contrasts_checked": checked_contrasts, "diagnostic_designs_checked": len(diagnostics),
            "coefficient_rows_checked": len(coefficients), "sample_membership_rows_checked": len(membership),
            "table_coverage": "Complete unique metric, coefficient, contrast and diagnostic sample keys verified",
            "output_hashes_checked": len(manifest["output_sha256"]),
            "model_result_manifest_sha256": hashlib.sha256((root / "manifest.json").read_bytes()).hexdigest(),
            "validator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "numeric_comparison": {"relative_tolerance": 1e-8, "absolute_tolerance": 1e-8,
                                   "range_flags": "Exact Boolean comparison using the recorded range_tolerance_pp"},
            "new_model_fitting_performed": False, "protected_outcomes_accessed": False,
            "independence": "Standalone arithmetic/matrix checks; no modeling-module import or model fitting. Historical alternate-estimator evidence is retained separately.",
            "peer_approval_established": False, "OS_isolation_established": False}


def verify(result_dir):
    root = Path(result_dir)
    manifest = json.loads((root / "manifest.json").read_text())
    for filename, digest in manifest["output_sha256"].items():
        assert hashlib.sha256((root / filename).read_bytes()).hexdigest() == digest, filename
    comparisons = read_csv(root / "model_comparison.csv")
    predictions = read_csv(root / "oof_predictions.csv")
    groups = read_csv(root / "group_metrics.csv")
    checked_metrics = 0
    for item in comparisons + groups:
        rows = [r for r in predictions if r["sample"] == item["sample"] and r["model"] == item["model"]]
        group, code = item["group_type"], item["group_code"]
        if group == "geography":
            rows = [r for r in rows if r["geography_code"] == code]
        elif group == "industry":
            rows = [r for r in rows if r["industry_code"] == code]
        elif group == "domain":
            rows = [r for r in rows if (r["geography_code"] in ("60", "61", "62")) == (code == "territories")]
        elif group == "prior_rate":
            rows = [r for r in rows if (float(r["prior_q2_adoption_percent"]) == 0) == (code == "zero")]
        assert len(rows) == int(item["n"])
        if not rows:
            assert item["mae_pp"] == item["rmse_pp"] == item["r2"] == ""
            continue
        y = np.array([float(r["observed_percent"]) for r in rows])
        p = np.array([float(r["predicted_percent"]) for r in rows])
        close(float(item["mae_pp"]), np.mean(np.abs(y - p)), "MAE")
        close(float(item["rmse_pp"]), np.sqrt(np.mean((y - p) ** 2)), "RMSE")
        if len(y) > 1 and not np.all(y == y[0]):
            close(float(item["r2"]), 1 - np.sum((y - p) ** 2) / np.sum((y - np.mean(y)) ** 2), "R-squared")
        else:
            assert item["r2"] == ""
        checked_metrics += 1
    coefficients = read_csv(root / "linear_coefficients.csv")
    contrasts = read_csv(root / "linear_contrasts.csv")
    residuals = read_csv(root / "linear_residuals.csv")
    tuning = json.loads((root / "ridge_tuning.json").read_text())["folds"]
    independently_checked_predictions = inner_fits = 0
    for sample in sorted({r["sample"] for r in residuals}):
        sample_rows = [r for r in residuals if r["sample"] == sample]
        for geo in sorted({r["geography_code"] for r in sample_rows}):
            train = [r for r in sample_rows if r["geography_code"] != geo]
            held = [r for r in sample_rows if r["geography_code"] == geo]
            record = next(t for t in tuning if t["sample"] == sample and t["held_out_geography"] == geo)
            scores = {}
            for candidate in record["scores"]:
                errors = []
                alpha = candidate["alpha"]
                for inner_geo in sorted({r["geography_code"] for r in train}):
                    inner_train = [r for r in train if r["geography_code"] != inner_geo]
                    inner_held = [r for r in train if r["geography_code"] == inner_geo]
                    fitted = manual_predictions(inner_train, inner_held, alpha=alpha)
                    errors += [abs(float(r["observed_percent"]) - p) for r, p in zip(inner_held, fitted)]
                    inner_fits += 1
                scores[alpha] = float(np.mean(errors))
                close(scores[alpha], candidate["inner_pooled_mae_pp"], "Independent inner Ridge score")
            best = min(scores.values())
            selected = min(alpha for alpha, score in scores.items() if score <= best + 1e-10)
            assert selected == record["selected_alpha"]
            expected = {
                "training_mean": np.full(len(held), np.mean([float(r["observed_percent"]) for r in train])),
                "persistence": np.array([float(r["prior_q2_adoption_percent"]) for r in held]),
                "linear": manual_predictions(train, held),
                "ridge": manual_predictions(train, held, alpha=selected)}
            for model, values in expected.items():
                actual = {r["transition_id"]: r for r in predictions
                          if r["sample"] == sample and r["model"] == model and r["geography_code"] == geo}
                assert set(actual) == {r["transition_id"] for r in held}
                close([float(actual[r["transition_id"]]["predicted_percent"]) for r in held],
                      values, "Independent outer " + model)
                independently_checked_predictions += len(values)
    diagnostics = json.loads((root / "linear_diagnostics.json").read_text())["fits"]
    optional = {}
    try:
        import statsmodels.api as sm
        from statsmodels.stats.outliers_influence import variance_inflation_factor
        import statsmodels
        optional["version"] = statsmodels.__version__
    except ImportError:
        sm = None
        optional["status"] = "not_installed; NumPy cross-check still performed"
    checked_contrasts = 0
    for d in diagnostics:
        rows = [r for r in residuals if r["sample"] == d["sample"]]
        geos = sorted({r["geography_code"] for r in rows})
        industries = sorted({r["industry_code"] for r in rows})
        terms = [("intercept", ""), ("prior_q2_adoption_percent", "")]
        terms += [("geography_code", c) for c in geos[1:]] + [("industry_code", c) for c in industries[1:]]
        x = np.array([[1., float(r["prior_q2_adoption_percent"]),
                       *[float(r["geography_code"] == c) for c in geos[1:]],
                       *[float(r["industry_code"] == c) for c in industries[1:]]] for r in rows])
        y = np.array([float(r["observed_percent"]) for r in rows])
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        fit = x @ beta
        close([float(r["fitted_percent"]) for r in rows], fit, "Independent OLS predictions")
        close([float(r["residual_pp"]) for r in rows], y - fit, "Residual sign")
        index = {term: i for i, term in enumerate(terms)}
        for c in coefficients:
            if c["sample"] != d["sample"] or c["status"] != "estimated":
                continue
            close(float(c["estimate"]), beta[index[(c["term"], c["code"])]], "Original-unit coefficient")
        for c in contrasts:
            if c["sample"] != d["sample"]:
                continue
            v = np.zeros(x.shape[1])
            for key, sign in (("first_code", 1.), ("second_code", -1.)):
                term = c["dimension"], c[key]
                if term in index:
                    v[index[term]] += sign
            if c["estimable"] == "True":
                close(float(c["difference_pp"]), v @ beta, "Contrast direction")
            else:
                assert c["difference_pp"] == ""
            checked_contrasts += 1
        rank = np.linalg.matrix_rank(x)
        assert rank == d["rank"] == x.shape[1]
        hat = np.diag(x @ np.linalg.pinv(x))
        close([float(r["leverage"]) for r in rows], hat, "Independent leverage")
        if sm is not None:
            model = sm.OLS(y, x).fit()
            influence = model.get_influence()
            close(model.params, beta, "Statsmodels coefficients")
            close(influence.hat_matrix_diag, hat, "Statsmodels leverage")
            close(influence.resid_studentized_internal,
                  [float(r["internally_studentized_residual"]) for r in rows], "Statsmodels studentized residual")
            close(influence.cooks_distance[0], [float(r["cooks_distance"]) for r in rows], "Statsmodels Cook")
            for j, item in enumerate(d["vif"], start=1):
                close(item["vif"], variance_inflation_factor(x, j), "Statsmodels VIF")
            optional[d["sample"]] = "coefficients, leverage, studentized residuals, Cook and all VIFs agree"
    assert len(predictions) == 4 * sum(d["n"] for d in diagnostics)
    assert manifest["years"] == [2024, 2025] and manifest["protected_outcomes_accessed"] is False
    membership = read_csv(root / "sample_membership.csv")
    for d in diagnostics:
        sample = [r for r in membership if r["sample"] == d["sample"]]
        assert len(sample) == 208
        assert sum(r["included"] == "True" for r in sample) == d["n"]
        assert all((r["reason"] == "included") == (r["included"] == "True") for r in sample)
    return {"status": "PASSED", "metric_rows_checked": checked_metrics, "contrasts_checked": checked_contrasts,
            "full_fit_rows_checked": len(residuals), "prediction_rows_checked": len(predictions),
            "independent_cv_predictions_checked": independently_checked_predictions,
            "independent_ridge_inner_fits_checked": inner_fits,
            "output_hashes_checked": len(manifest["output_sha256"]),
            "independent_implementation": "Manual NumPy OLS and penalized normal equations; full nested regional validation; no sklearn/modeling-module import",
            "optional_statsmodels_checks": optional, "protected_outcomes_accessed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("result_dir", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--artifacts-only", action="store_true", help="Check saved artifacts without any model refitting")
    args = parser.parse_args()
    result = verify_recorded_artifacts(args.result_dir) if args.artifacts_only else verify(args.result_dir)
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.report:
        args.report.write_text(text)
    print(text)
