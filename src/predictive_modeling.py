"""Candidate Week 4 modeling components, exercised with synthetic data only.

The real-data entry point remains blocked. No source or historical package loader
is imported. The candidate encoding is not an approved reproduction of the
proposal's frozen Linear challenger. These library functions are not OS isolation.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import tempfile
import warnings
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Mapping, Sequence

FIELDS = ("transition_id", "geography_code", "industry_code", "predictor_year",
          "target_year", "prior_q2_adoption_percent", "next_q2_adoption_percent")
FEATURES = ("geography_code", "industry_code", "prior_q2_adoption_percent")
GEOGRAPHIES = ("10", "11", "12", "13", "24", "35", "46", "47", "48", "59", "60", "61", "62")
INDUSTRIES = ("11", "21", "23", "31-33", "41", "44-45", "48-49", "51", "52", "53", "54", "56", "62", "71", "72", "81")
TERRITORIES = frozenset(("60", "61", "62"))
MODELS = ("training_mean", "persistence", "linear", "ridge")
DATA_KIND = "SYNTHETIC"
PREDICTION_FIELDS = ("data_kind", "sample", "model", "fold_id", "transition_id",
                     "geography_code", "industry_code", "prior_q2_adoption_percent",
                     "observed_percent", "predicted_percent", "residual_pp",
                     "absolute_error_pp", "squared_error_pp2", "prediction_below_zero",
                     "prediction_above_100")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def percentage(value):
    require(isinstance(value, str), "Percentages must retain their source text")
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("Invalid percentage") from exc
    require(number.is_finite() and 0 <= number <= 100, "Invalid percentage range")
    return number


def validate_development_rows(rows: Sequence[Mapping[str, str]]):
    """Validate in-memory development records; never open a file or fit a model."""
    require(bool(rows), "Empty development sample")
    seen = set()
    for row in rows:
        require(isinstance(row, Mapping) and set(row) == set(FIELDS), "Unexpected development columns")
        geo, industry = row["geography_code"], row["industry_code"]
        require(isinstance(geo, str) and geo in GEOGRAPHIES, "Invalid geography code")
        require(isinstance(industry, str) and industry in INDUSTRIES, "Invalid industry code")
        require((row["predictor_year"], row["target_year"]) == ("2024", "2025"), "Development years must be 2024 to 2025")
        identifier = f"core:{geo}:{industry}:2024:2025"
        require(row["transition_id"] == identifier, "Transition ID mismatch")
        require(identifier not in seen, "Duplicate transition key")
        seen.add(identifier)
        percentage(row["prior_q2_adoption_percent"])
        percentage(row["next_q2_adoption_percent"])
    return sorted((dict(row) for row in rows), key=lambda row: row["transition_id"])


def validate_samples(primary, sensitivity):
    primary = validate_development_rows(primary)
    sensitivity = validate_development_rows(sensitivity)
    by_id = {row["transition_id"]: row for row in sensitivity}
    for row in primary:
        require(row["transition_id"] in by_id, "Primary is not a sensitivity subset")
        other = by_id[row["transition_id"]]
        for field in FIELDS:
            if field.endswith("adoption_percent"):
                require(percentage(row[field]) == percentage(other[field]), "Primary/sensitivity values disagree")
            else:
                require(row[field] == other[field], "Primary/sensitivity keys disagree")
    return primary, sensitivity


@dataclass(frozen=True)
class CandidateConfig:
    """Explicit synthetic candidate, never a claim about the frozen Linear model."""

    ridge_alphas: tuple[float, ...] = (0.1, 1.0, 10.0)
    tie_tolerance: float = 1e-10
    small_group_n: int = 5

    def __post_init__(self):
        require(isinstance(self.ridge_alphas, tuple) and bool(self.ridge_alphas), "Supply alpha candidates")
        require(all(type(a) in (int, float) and math.isfinite(a) and a > 0 for a in self.ridge_alphas), "Alpha must be finite and positive")
        require(len(set(self.ridge_alphas)) == len(self.ridge_alphas), "Duplicate alpha candidates")
        require(type(self.tie_tolerance) in (int, float) and math.isfinite(self.tie_tolerance) and self.tie_tolerance >= 0, "Invalid comparison tolerance")
        require(type(self.small_group_n) is int and self.small_group_n >= 2, "Invalid small-group convention")


def numeric_targets(rows):
    return [float(percentage(row["next_q2_adoption_percent"])) for row in rows]


def feature_array(rows):
    """Only the three allowlisted predictors enter a regression design."""
    import numpy as np
    return np.asarray([[float(percentage(row["prior_q2_adoption_percent"])),
                        row["geography_code"], row["industry_code"]] for row in rows], dtype=object)


def grouped_folds(rows):
    regions = sorted({row["geography_code"] for row in rows})
    require(len(regions) >= 2, "At least two represented regions are needed")
    for geo in regions:
        train = [row for row in rows if row["geography_code"] != geo]
        held = [row for row in rows if row["geography_code"] == geo]
        yield geo, train, held


def build_candidate_pipeline(model, alpha=None):
    """Testing convention: centered/scaled prior, reference-coded categories.

    Unknown categories map to the all-zero reference code. For an unseen region
    this supplies no estimated regional effect. No claim of optimality or exact
    proposal reproduction is made. All transforms are fitted by Pipeline.fit.
    """
    from sklearn.compose import ColumnTransformer
    from sklearn.linear_model import LinearRegression, Ridge
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    require(model in ("linear", "ridge"), "Unknown regression")
    encoder = OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False)
    transform = ColumnTransformer([
        ("prior", StandardScaler(), [0]),
        ("category", encoder, [1, 2]),
    ], remainder="drop", sparse_threshold=0)
    if model == "linear":
        estimator = LinearRegression(fit_intercept=True)
    else:
        require(type(alpha) in (int, float) and math.isfinite(alpha) and alpha > 0, "Invalid Ridge alpha")
        estimator = Ridge(alpha=alpha, fit_intercept=True, solver="svd")
    return Pipeline([("transform", transform), ("regression", estimator)])


def regression_predictions(pipeline, rows):
    # The declared unknown-category event is recorded explicitly in fit evidence.
    # Filter only sklearn's expected warning; all fit/numerical warnings survive.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Found unknown categories.*", category=UserWarning)
        result = pipeline.predict(feature_array(rows))
    require(all(math.isfinite(float(value)) for value in result), "Nonfinite prediction")
    return [float(value) for value in result]


def metrics(actual, predicted):
    require(len(actual) == len(predicted) and len(actual) > 0, "Metrics need a nonempty matched sample")
    actual, predicted = list(map(float, actual)), list(map(float, predicted))
    require(all(math.isfinite(v) for v in [*actual, *predicted]), "Nonfinite metric input")
    residuals = [y - p for y, p in zip(actual, predicted)]
    n = len(actual)
    try:
        squared = math.fsum(r * r for r in residuals)
        mean = math.fsum(actual) / n
        total = math.fsum((y - mean) ** 2 for y in actual)
    except OverflowError as exc:
        raise ValueError("Nonfinite derived metric") from exc
    require(all(math.isfinite(v) for v in (squared, mean, total)), "Nonfinite derived metric")
    # Detect equal input values directly: rounding in mean(0.1, 0.1, 0.1)
    # can otherwise produce a tiny nonzero denominator and a misleading R².
    constant = all(y == actual[0] for y in actual)
    reason = "fewer_than_two_observations" if n < 2 else "constant_target" if constant else "defined"
    require(reason != "defined" or total > 0, "Unresolvable target variance")
    r2 = 1 - squared / total if reason == "defined" else None
    require(r2 is None or math.isfinite(r2), "Nonfinite derived R²")
    return {"n": n, "mae_pp": math.fsum(abs(r) for r in residuals) / n,
            "rmse_pp": math.sqrt(squared / n),
            "r2": r2,
            "r2_status": reason}


def select_ridge_alpha(training_rows, config, *, evidence=None):
    """Pooled inner held-out MAE; fresh preprocessing per alpha and inner fold."""
    folds = list(grouped_folds(training_rows))
    scores = []
    for alpha in sorted(config.ridge_alphas):
        actual, predictions = [], []
        for geo, train, held in folds:
            pipeline = build_candidate_pipeline("ridge", alpha)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                pipeline.fit(feature_array(train), numeric_targets(train))
                held_predictions = regression_predictions(pipeline, held)
            if evidence is not None:
                evidence.append({"alpha": float(alpha), "inner_held_out_geography": geo,
                                 "training_transition_ids": [r["transition_id"] for r in train],
                                 "held_out_transition_ids": [r["transition_id"] for r in held],
                                 "warnings": [str(w.message) for w in caught]})
            actual.extend(numeric_targets(held))
            predictions.extend(held_predictions)
        scores.append({"alpha": float(alpha), "inner_pooled_mae_pp": metrics(actual, predictions)["mae_pp"]})
    best = min(row["inner_pooled_mae_pp"] for row in scores)
    chosen = min(row["alpha"] for row in scores if row["inner_pooled_mae_pp"] <= best + config.tie_tolerance)
    return chosen, scores


def fit_evidence(pipeline, train, held):
    import numpy as np
    transform = pipeline.named_steps["transform"]
    design = transform.transform(feature_array(train))
    augmented = np.column_stack((np.ones(len(train)), design))
    rank = int(np.linalg.matrix_rank(augmented))
    width = augmented.shape[1]
    condition = float(np.linalg.cond(augmented))
    encoder = transform.named_transformers_["category"]
    scaler = transform.named_transformers_["prior"]
    coef = pipeline.named_steps["regression"].coef_
    feature_names = transform.get_feature_names_out(
        ["prior_q2_adoption_percent", "geography_code", "industry_code"])
    return {
        "n_design_columns_with_intercept": width, "design_rank": rank,
        "rank_deficient": rank < width,
        "condition_number": condition if math.isfinite(condition) else None,
        "condition_status": "rank_deficient" if rank < width else "finite" if math.isfinite(condition) else "nonfinite",
        "max_absolute_coefficient": float(np.max(np.abs(coef))) if len(coef) else 0.0,
        "coefficients": {str(name): float(value) for name, value in zip(feature_names, coef)},
        "intercept": float(pipeline.named_steps["regression"].intercept_),
        "coefficient_scale": "transformed_design; prior coefficient is per training-standard-deviation",
        "reference_categories": {"geography_code": str(encoder.categories_[0][0]),
                                 "industry_code": str(encoder.categories_[1][0])},
        "prior_training_mean": float(scaler.mean_[0]),
        "prior_training_scale": float(scaler.scale_[0]),
        "training_geographies": list(map(str, encoder.categories_[0])),
        "training_industries": list(map(str, encoder.categories_[1])),
        "unknown_geography_rows": sum(row["geography_code"] not in encoder.categories_[0] for row in held),
        "unknown_industry_rows": sum(row["industry_code"] not in encoder.categories_[1] for row in held),
    }


def evaluate_candidate(rows, *, sample, config):
    """Candidate library computation for explicit in-memory development records.

    Called here only by synthetic tests/demo. This is not the approved real-data
    runner and does not establish dataset acceptance or execution isolation.
    """
    rows = validate_development_rows(rows)
    require(isinstance(sample, str) and sample.startswith("synthetic_"), "Candidate sample must be labeled synthetic")
    require(isinstance(config, CandidateConfig), "Supply the explicit candidate configuration")
    regions = {row["geography_code"] for row in rows}
    require(len(regions) >= 3, "Nested region validation needs at least three regions")
    predictions, fold_metrics, fitting, tuning = [], [], [], []
    for geo, train, held in grouped_folds(rows):
        targets = numeric_targets(train)
        training_mean = math.fsum(targets) / len(targets)
        inner_evidence = []
        alpha, scores = select_ridge_alpha(train, config, evidence=inner_evidence)
        tuning.append({"sample": sample, "held_out_geography": geo, "selected_alpha": alpha,
                       "criterion": "inner_pooled_mae", "tie_rule": "smallest_alpha_within_tolerance",
                       "scores": scores, "training_transition_ids": [r["transition_id"] for r in train],
                       "inner_fits": inner_evidence})
        for model in MODELS:
            evidence = {}
            fit_warnings = []
            if model == "training_mean":
                p_train = [training_mean] * len(train)
                p_held = [training_mean] * len(held)
            elif model == "persistence":
                p_train = [float(percentage(r["prior_q2_adoption_percent"])) for r in train]
                p_held = [float(percentage(r["prior_q2_adoption_percent"])) for r in held]
            else:
                pipeline = build_candidate_pipeline(model, alpha if model == "ridge" else None)
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    pipeline.fit(feature_array(train), targets)
                    p_train = regression_predictions(pipeline, train)
                    p_held = regression_predictions(pipeline, held)
                    evidence = fit_evidence(pipeline, train, held)
                fit_warnings = [str(w.message) for w in caught]
            training = metrics(targets, p_train)
            held_metrics = metrics(numeric_targets(held), p_held)
            fold_metrics.append({"data_kind": DATA_KIND, "sample": sample, "model": model,
                                 "held_out_geography": geo, "n_train": len(train), "n_held_out": len(held),
                                 "train_mae_pp": training["mae_pp"], "train_rmse_pp": training["rmse_pp"],
                                 "held_out_mae_pp": held_metrics["mae_pp"], "held_out_rmse_pp": held_metrics["rmse_pp"],
                                 "mae_gap_pp": held_metrics["mae_pp"] - training["mae_pp"],
                                 "rmse_gap_pp": held_metrics["rmse_pp"] - training["rmse_pp"],
                                 "small_held_out_group": len(held) < config.small_group_n})
            fitting.append({"sample": sample, "model": model, "held_out_geography": geo,
                            "selected_alpha": alpha if model == "ridge" else None,
                            "training_transition_ids": [r["transition_id"] for r in train],
                            "held_out_transition_ids": [r["transition_id"] for r in held],
                            "warnings": fit_warnings, **evidence})
            for row, observed, predicted in zip(held, numeric_targets(held), p_held):
                residual = observed - predicted
                predictions.append({"data_kind": DATA_KIND, "sample": sample, "model": model,
                                    "fold_id": f"leave_out:{geo}", "transition_id": row["transition_id"],
                                    "geography_code": geo, "industry_code": row["industry_code"],
                                    "prior_q2_adoption_percent": float(percentage(row["prior_q2_adoption_percent"])),
                                    "observed_percent": observed, "predicted_percent": predicted,
                                    "residual_pp": residual, "absolute_error_pp": abs(residual),
                                    "squared_error_pp2": residual * residual,
                                    "prediction_below_zero": predicted < 0,
                                    "prediction_above_100": predicted > 100})
    predictions.sort(key=lambda r: (r["sample"], r["model"], r["transition_id"]))
    expected = {(model, r["transition_id"]) for model in MODELS for r in rows}
    require(len(predictions) == len(expected) and {(r["model"], r["transition_id"]) for r in predictions} == expected,
            "Incomplete or duplicated matched predictions")
    return {"predictions": predictions, "fold_metrics": fold_metrics, "fit_evidence": fitting,
            "tuning": tuning, "absent_geographies": sorted(set(GEOGRAPHIES) - regions)}


def validate_predictions(predictions):
    """Check matched keyed predictions and cached diagnostics before aggregation."""
    require(bool(predictions), "Empty prediction collection")
    seen, reference, model_ids = set(), {}, {}
    for row in predictions:
        require(isinstance(row, Mapping) and set(row) == set(PREDICTION_FIELDS), "Unexpected prediction fields")
        sample, model = row["sample"], row["model"]
        require(row["data_kind"] == DATA_KIND and isinstance(sample, str) and sample.startswith("synthetic_"),
                "Invalid synthetic prediction label")
        require(model in MODELS, "Unknown prediction model")
        geo, industry = row["geography_code"], row["industry_code"]
        require(isinstance(geo, str) and geo in GEOGRAPHIES and isinstance(industry, str) and industry in INDUSTRIES,
                "Invalid prediction geography/industry")
        require(row["transition_id"] == f"core:{geo}:{industry}:2024:2025" and row["fold_id"] == f"leave_out:{geo}",
                "Prediction ID/fold mismatch")
        key = (sample, model, row["transition_id"])
        require(key not in seen, "Duplicate prediction key")
        seen.add(key)
        model_ids.setdefault((sample, model), set()).add(row["transition_id"])
        numeric = ("prior_q2_adoption_percent", "observed_percent", "predicted_percent",
                   "residual_pp", "absolute_error_pp", "squared_error_pp2")
        require(all(type(row[field]) in (int, float) and math.isfinite(row[field]) for field in numeric),
                "Nonfinite or invalid prediction value")
        require(0 <= row["observed_percent"] <= 100 and 0 <= row["prior_q2_adoption_percent"] <= 100,
                "Invalid prediction endpoint range")
        if model == "persistence":
            require(row["predicted_percent"] == row["prior_q2_adoption_percent"],
                    "Persistence prediction must equal the prior published rate")
        endpoint = (geo, industry, row["fold_id"], row["prior_q2_adoption_percent"], row["observed_percent"])
        common_key = (sample, row["transition_id"])
        if common_key in reference:
            require(reference[common_key] == endpoint, "Matched comparison targets disagree or endpoint metadata differs")
        else:
            reference[common_key] = endpoint
        residual = row["observed_percent"] - row["predicted_percent"]
        expected = {"residual_pp": residual, "absolute_error_pp": abs(residual), "squared_error_pp2": residual * residual}
        require(all(math.isfinite(value) and math.isclose(row[field], value, rel_tol=1e-12, abs_tol=1e-12)
                    for field, value in expected.items()), "Inconsistent cached prediction errors")
        for flag, expected_flag in (("prediction_below_zero", row["predicted_percent"] < 0),
                                    ("prediction_above_100", row["predicted_percent"] > 100)):
            require(type(row[flag]) is bool and row[flag] == expected_flag, "Inconsistent prediction range flag")
    for sample in {row["sample"] for row in predictions}:
        baseline_ids = model_ids.get((sample, "persistence"), set())
        require(bool(baseline_ids) and all(model_ids.get((sample, model)) == baseline_ids for model in MODELS),
                "Comparison samples differ or a model is missing")


def summarize_predictions(predictions, config):
    """Pooled/group metrics plus matched persistence differences, never p-values."""
    require(isinstance(config, CandidateConfig), "Supply the explicit candidate configuration")
    validate_predictions(predictions)
    output = []
    for sample in sorted({r["sample"] for r in predictions}):
        sample_rows = [r for r in predictions if r["sample"] == sample]
        groups = [("overall", "all")]
        groups += [("geography", g) for g in sorted({r["geography_code"] for r in sample_rows})]
        groups += [("industry", g) for g in sorted({r["industry_code"] for r in sample_rows})]
        groups += [("domain", "provinces"), ("domain", "territories"), ("prior_rate", "zero"), ("prior_rate", "nonzero")]
        for group, key in groups:
            def included(r):
                if group == "geography": return r["geography_code"] == key
                if group == "industry": return r["industry_code"] == key
                if group == "domain": return (r["geography_code"] in TERRITORIES) == (key == "territories")
                if group == "prior_rate": return (r["prior_q2_adoption_percent"] == 0) == (key == "zero")
                return True
            subset = [r for r in sample_rows if included(r)]
            baseline = {r["transition_id"]: r for r in subset if r["model"] == "persistence"}
            for model in MODELS:
                values = [r for r in subset if r["model"] == model]
                ids = {r["transition_id"] for r in values}
                require(len(values) == len(ids) and ids == set(baseline), "Comparison samples differ")
                require(all(r["observed_percent"] == baseline[r["transition_id"]]["observed_percent"]
                            for r in values), "Matched comparison targets disagree")
                result = metrics([r["observed_percent"] for r in values], [r["predicted_percent"] for r in values]) if values else {
                    "n": 0, "mae_pp": None, "rmse_pp": None, "r2": None, "r2_status": "empty_group"}
                base = metrics([r["observed_percent"] for r in baseline.values()], [r["predicted_percent"] for r in baseline.values()]) if baseline else None
                improved = tied = worse = 0
                for geo in sorted({r["geography_code"] for r in values}):
                    region = [r for r in values if r["geography_code"] == geo]
                    difference = math.fsum(
                        abs(r["observed_percent"] - baseline[r["transition_id"]]["predicted_percent"])
                        - abs(r["observed_percent"] - r["predicted_percent"])
                        for r in region) / len(region)
                    if difference > config.tie_tolerance: improved += 1
                    elif difference < -config.tie_tolerance: worse += 1
                    else: tied += 1
                output.append({"data_kind": DATA_KIND, "sample": sample, "model": model,
                               "group_type": group, "group_code": key, **result,
                               "denominator_basis": "matched held-out segment predictions",
                               "small_group": len(values) < config.small_group_n,
                               "mae_reduction_vs_persistence_pp": base["mae_pp"] - result["mae_pp"] if base else None,
                               "rmse_reduction_vs_persistence_pp": base["rmse_pp"] - result["rmse_pp"] if base else None,
                               "regions_improved": improved, "regions_tied": tied, "regions_worse": worse,
                               "region_denominator": improved + tied + worse,
                               "predictions_below_zero": sum(r["prediction_below_zero"] for r in values),
                               "predictions_above_100": sum(r["prediction_above_100"] for r in values)})
    return output


def sensitivity_comparison(primary_predictions, sensitivity_predictions):
    """Describe common/additional sample errors; do not assert causal decomposition."""
    validate_predictions(primary_predictions)
    validate_predictions(sensitivity_predictions)
    require(len({r["sample"] for r in primary_predictions}) == 1 and
            len({r["sample"] for r in sensitivity_predictions}) == 1,
            "Supply one sample per sensitivity input")
    result = []
    for model in MODELS:
        p_rows = [r for r in primary_predictions if r["model"] == model]
        s_rows = [r for r in sensitivity_predictions if r["model"] == model]
        p = {r["transition_id"]: r for r in p_rows}
        s = {r["transition_id"]: r for r in s_rows}
        require(bool(p) and bool(s) and len(p_rows) == len(p) and len(s_rows) == len(s),
                "Missing or duplicate sensitivity comparison predictions")
        require(set(p) <= set(s), "Primary predictions are not a sensitivity subset")
        for identifier, row in p.items():
            other = s[identifier]
            require(row["observed_percent"] == other["observed_percent"] and row["prior_q2_adoption_percent"] == other["prior_q2_adoption_percent"], "Sensitivity endpoints disagree")
        selections = (("primary_fit_common_pairs", list(p.values())),
                      ("sensitivity_fit_common_pairs", [s[i] for i in sorted(p)]),
                      ("sensitivity_fit_additional_pairs", [s[i] for i in sorted(set(s) - set(p))]),
                      ("sensitivity_fit_all_pairs", list(s.values())))
        for label, values in selections:
            m = metrics([r["observed_percent"] for r in values], [r["predicted_percent"] for r in values]) if values else {
                "n": 0, "mae_pp": None, "rmse_pp": None, "r2": None, "r2_status": "empty_group"}
            result.append({"data_kind": DATA_KIND, "model": model, "comparison": label, **m})
    return result


def synthetic_samples():
    """Deterministic invented rates; no source file is consulted."""
    primary, sensitivity = [], []
    for g, geo in enumerate(("10", "24", "35", "60")):
        for i, industry in enumerate(("11", "31-33", "54", "52")):
            prior = 0 if i == 0 else 5 * i + 2 * g
            target = 0 if i == 0 else prior + 2 + g + (i % 2)
            row = dict(zip(FIELDS, (f"core:{geo}:{industry}:2024:2025", geo, industry,
                                    "2024", "2025", str(prior), str(target))))
            sensitivity.append(row)
            if industry != "52": primary.append(row)
    return validate_samples(primary, sensitivity)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def write_csv(path, rows):
    require(bool(rows), "Refuse an untyped empty CSV")
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_synthetic_demo(output_dir, config=None):
    """Only generated synthetic samples are accepted by this filesystem runner."""
    import numpy as np
    import scipy
    import sklearn
    if config is None:
        config = CandidateConfig()
    require(isinstance(config, CandidateConfig), "Invalid candidate configuration")
    output = Path(output_dir).absolute()
    require(not output.exists() and not output.is_symlink(), "Output already exists; choose a fresh demo directory")
    primary, sensitivity = synthetic_samples()
    p = evaluate_candidate(primary, sample="synthetic_primary", config=config)
    s = evaluate_candidate(sensitivity, sample="synthetic_sensitivity", config=config)
    predictions = p["predictions"] + s["predictions"]
    summary = summarize_predictions(predictions, config)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".week4-synthetic-", dir=output.parent) as temp:
        stage = Path(temp) / "bundle"
        stage.mkdir()
        write_csv(stage / "oof_predictions.csv", predictions)
        write_csv(stage / "model_comparison.csv", [r for r in summary if r["group_type"] == "overall"])
        write_csv(stage / "group_metrics.csv", [r for r in summary if r["group_type"] != "overall"])
        write_csv(stage / "fold_metrics.csv", p["fold_metrics"] + s["fold_metrics"])
        write_csv(stage / "sample_sensitivity.csv", sensitivity_comparison(p["predictions"], s["predictions"]))
        write_json(stage / "fit_evidence.json", {"data_kind": DATA_KIND, "fits": p["fit_evidence"] + s["fit_evidence"],
                                                "absent_geographies": {"primary": p["absent_geographies"], "sensitivity": s["absent_geographies"]}})
        write_json(stage / "ridge_tuning.json", {"data_kind": DATA_KIND, "folds": p["tuning"] + s["tuning"]})
        (stage / "findings.md").write_text(
            "# Synthetic demonstration only\n\n"
            "These invented rates test software behavior. They are not Statistics Canada data, "
            "capstone findings or evidence of real predictive value.\n\n"
            "All four candidates use matched region-held-out samples. Ridge selection uses "
            "inner region-held-out training folds. The candidate encoding is reference coding "
            "with training-only scaling and unknown categories represented by the reference code. "
            "This has not been verified against the proposal's frozen Linear implementation.\n\n"
            "Real-data execution remains disabled pending the accepted frozen input, reviewed "
            "Linear configuration and existing execution requirements. No 2026 files were read.\n",
            encoding="utf-8")
        manifest = {"status": "COMPLETED_SYNTHETIC_ONLY", "data_kind": DATA_KIND,
                    "real_data_fitted": False, "frozen_linear_reproduced": False,
                    "protected_outcomes_accessed": False, "official_model_input": False,
                    "config": {**asdict(config), "ridge_alphas": list(config.ridge_alphas)},
                    "features": list(FEATURES),
                    "candidate_encoding": "drop_first; unknown_ignore; training_fold_numeric_standardization",
                    "clipping": False, "validation": "outer_region_holdout; inner_region_holdout_Ridge",
                    "sample_counts": {"primary": len(primary), "sensitivity": len(sensitivity)},
                    "dependencies": {"python": platform.python_version(), "numpy": np.__version__,
                                     "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
                    "module_sha256": sha256(__file__),
                    "output_sha256": {p.name: sha256(p) for p in sorted(stage.iterdir())}}
        write_json(stage / "manifest.json", manifest)
        require(not output.exists(), "Destination appeared during demo generation")
        os.rename(stage, output)
    return manifest


def run_predictive_modeling(*, development_csv, sensitivity_csv, transition_manifest,
                            acceptance_manifest, config, output_dir):
    """Reserved shared interface. Reject before opening any supplied input path."""
    raise PermissionError(
        "Real-data modeling is disabled in this candidate: the accepted/frozen input "
        "adapter, exact frozen Linear configuration and existing execution readiness "
        "must be reviewed separately. No override is provided.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Week 4 synthetic modeling demo; real-data runner disabled")
    parser.add_argument("--synthetic-demo", action="store_true", help="Use only built-in invented samples")
    parser.add_argument("--output-dir", type=Path, required=True, help="Fresh synthetic output directory")
    args = parser.parse_args(argv)
    if not args.synthetic_demo:
        parser.error("Only --synthetic-demo is available in this candidate")
    manifest = write_synthetic_demo(args.output_dir)
    print(json.dumps({"status": manifest["status"], "output_dir": str(args.output_dir)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
