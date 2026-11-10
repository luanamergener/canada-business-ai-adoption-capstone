"""Development modeling and descriptive Linear handoff for 2024 to 2025.

Explicit accepted inputs are validated before fitting. The adopted configuration
is documented rather than claimed to reproduce unrecovered proposal code.
No source, historical model package or future-outcome loader is imported.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from io import StringIO
import json
import math
import os
import platform
import re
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
DEVELOPMENT_KIND = "ACCEPTED_DEVELOPMENT_2024_2025"
PREDICTION_FIELDS = ("data_kind", "sample", "model", "fold_id", "transition_id",
                     "geography_code", "industry_code", "prior_q2_adoption_percent",
                     "observed_percent", "predicted_percent", "residual_pp",
                     "absolute_error_pp", "squared_error_pp2", "prediction_below_zero",
                     "prediction_above_100", "range_tolerance_pp", "prediction_near_zero",
                     "prediction_near_100")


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


def _checked_csv(raw, *, fields=None, required=()):
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig")))
    names = reader.fieldnames or []
    require(bool(names) and len(names) == len(set(names)), "Missing or duplicate CSV headers")
    if fields is not None:
        require(tuple(names) == tuple(fields), "Unexpected CSV column schema/order")
    require(set(required) <= set(names), "Missing required CSV fields")
    rows = list(reader)
    require(all(None not in row and all(value is not None for value in row.values()) for row in rows),
            "Malformed CSV row")
    return rows


def _decoded_manifest(raw, label):
    try:
        value = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"Invalid {label} JSON") from exc
    require(isinstance(value, dict), f"{label} must be an object")
    return value


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _checked_members(values, expected, label):
    """Dimension-member order is metadata; membership and uniqueness are strict."""
    require(isinstance(values, list) and all(isinstance(value, str) for value in values)
            and len(values) == len(expected) and len(set(values)) == len(values)
            and set(values) == set(expected), f"Accepted {label} members mismatch")


def load_accepted_development_inputs(*, panel_path, lineage_path, acceptance_manifest,
                                     development_csv, sensitivity_csv, transition_pairs_csv,
                                     transition_manifest, expected_acceptance_sha256):
    """Validate the accepted 2024–2025 handoff without fitting or authorizing models.

    Only seven explicit, fixed-role files are read. The accepted-manifest digest
    must come from the independently reviewed handoff, not a local discovery scan.
    Official export selection and model execution remain separate decisions.
    """
    supplied = {"panel": (panel_path, "cleaned_analytical_dataset.csv"),
                "lineage": (lineage_path, "cleaned_analytical_dataset_lineage.csv"),
                "acceptance": (acceptance_manifest, "cleaned_analytical_dataset_manifest.json"),
                "primary": (development_csv, "development.csv"),
                "sensitivity": (sensitivity_csv, "sensitivity_development.csv"),
                "pairs": (transition_pairs_csv, "transition_pairs.csv"),
                "transitions": (transition_manifest, "transition_manifest.json")}
    paths = {}
    for role, (value, filename) in supplied.items():
        path = Path(value)
        require(path.name == filename and path.is_file() and not path.is_symlink(),
                f"Supply the exact reviewed regular file for {role}")
        paths[role] = path
    require(len({p.resolve() for p in paths.values()}) == len(paths), "Input roles must use distinct files")
    require(isinstance(expected_acceptance_sha256, str) and len(expected_acceptance_sha256) == 64
            and all(c in "0123456789abcdef" for c in expected_acceptance_sha256), "Invalid approved manifest digest")
    raw = {"acceptance": paths["acceptance"].read_bytes()}
    require(_sha(raw["acceptance"]) == expected_acceptance_sha256, "Accepted manifest digest mismatch")
    accepted = _decoded_manifest(raw["acceptance"], "Accepted manifest")
    require(accepted.get("status") == "ACCEPTED" and accepted.get("dataset_frozen") is True,
            "Input dataset must be accepted and frozen")
    record, config = accepted.get("acceptance_record"), accepted.get("configuration")
    require(isinstance(record, dict) and isinstance(config, dict), "Missing acceptance/configuration record")
    version = accepted.get("dataset_version")
    require(isinstance(version, str) and bool(version.strip()) and record.get("dataset_version") == version
            and record.get("decision") == "ACCEPTED_AND_FROZEN" and record.get("dataset_frozen") is True,
            "Inconsistent accepted dataset version/decision")
    provenance = accepted.get("provenance")
    require(isinstance(provenance, dict) and provenance.get("scope") == "ACTUAL_DEVELOPMENT_ONLY_2024_2025",
            "Unapproved accepted dataset scope")
    require(config.get("years") == [2024, 2025], "Accepted development years mismatch")
    _checked_members(config.get("geography_keys"), GEOGRAPHIES, "geography")
    _checked_members(config.get("industry_keys"), INDUSTRIES, "industry")
    raw["transitions"] = paths["transitions"].read_bytes()
    transitions = _decoded_manifest(raw["transitions"], "Transition manifest")
    require(transitions.get("schema_version") == "week3-development-transitions-v1"
            and transitions.get("status") == "ACCEPTED" and transitions.get("dataset_frozen") is True
            and transitions.get("years") == [2024, 2025], "Unapproved transition release")
    require(transitions.get("model_schema") == list(FIELDS)
            and transitions.get("predictor_allowlist") == list(FEATURES), "Transition model allowlist mismatch")
    require(transitions.get("protected_outcomes_accessed") is False
            and transitions.get("future_transition_constructed") is False
            and transitions.get("models_fitted") is False and transitions.get("models_scored") is False,
            "Transition handoff must be development-only and unfitted")
    require(type(transitions.get("official_model_input")) is bool, "Missing official-input selection status")
    for manifest in (accepted, transitions):
        require(isinstance(manifest.get("output_sha256"), dict), "Output hash map must be an object")
    inputs = transitions.get("inputs")
    require(isinstance(inputs, dict), "Transition input provenance must be an object")
    for role, source_role in (("panel", "panel"), ("lineage", "lineage"), ("manifest", "acceptance")):
        item = inputs.get(role)
        require(isinstance(item, dict) and item.get("filename") == paths[source_role].name,
                "Transition input filenames do not match accepted handoff")
    for role in ("panel", "lineage", "primary", "sensitivity", "pairs"):
        raw[role] = paths[role].read_bytes()
        owner = accepted if role in ("panel", "lineage") else transitions
        require(_sha(raw[role]) == owner["output_sha256"].get(paths[role].name), f"{role}: file hash mismatch")
    for role, source_role in (("panel", "panel"), ("lineage", "lineage"), ("manifest", "acceptance")):
        require(inputs[role].get("sha256") == _sha(raw[source_role]), "Accepted-to-transition fingerprint chain mismatch")
    panel_fields = ("GEO", "NAICS", "Year", "actual_use_pct", "actual_quality", "actual_value_state", "source_row_present")
    panel = _checked_csv(raw["panel"], fields=panel_fields)
    require(len(panel) == 2 * len(GEOGRAPHIES) * len(INDUSTRIES), "Incomplete accepted panel grid")
    state_flags = {"numeric": set("ABCDE"), "quality_unpublished": {"F"}, "unavailable": {".."},
                   "not_applicable": {"..."}, "confidentiality_suppressed": {"x"}, "structurally_absent": {""}}
    endpoints = {}
    for row in panel:
        geo, industry, year = row["GEO"], row["NAICS"], row["Year"]
        require(geo in GEOGRAPHIES and industry in INDUSTRIES and year in ("2024", "2025"), "Invalid accepted panel key")
        key = (geo, industry, year)
        require(key not in endpoints, "Duplicate accepted panel key")
        state, flag = row["actual_value_state"], row["actual_quality"]
        require(state in state_flags and flag in state_flags[state], "Panel value-state/quality contradiction")
        require(row["source_row_present"] == ("False" if state == "structurally_absent" else "True"),
                "Panel source-presence contradiction")
        value = percentage(row["actual_use_pct"]) if state == "numeric" else None
        require(value is not None or row["actual_use_pct"] == "", "Unpublished panel value must be empty")
        endpoints[key] = (value, flag)
    lineage = _checked_csv(raw["lineage"], required=("GEO", "NAICS", "Year", "original_status"))
    lineage_keys = [(r["GEO"], r["NAICS"], r["Year"]) for r in lineage]
    require(len(lineage_keys) == len(set(lineage_keys)) and set(lineage_keys) == set(endpoints),
            "Accepted lineage key coverage mismatch")
    require(all(r["original_status"] == endpoints[k][1] for r, k in zip(lineage, lineage_keys)),
            "Accepted panel/lineage flags disagree")
    required_pairs = ("transition_id", "geography_code", "industry_code", "predictor_year", "target_year",
                      "eligible_primary", "eligible_sensitivity", "predictor_flag", "target_flag",
                      "prior_q2_adoption_percent", "next_q2_adoption_percent")
    pairs = _checked_csv(raw["pairs"], required=required_pairs)
    eligible = {"primary": set(), "sensitivity": set()}
    pair_ids = set()
    for row in pairs:
        geo, industry = row["geography_code"], row["industry_code"]
        require(geo in GEOGRAPHIES and industry in INDUSTRIES
                and (row["predictor_year"], row["target_year"]) == ("2024", "2025"), "Invalid transition pair key/year")
        identifier = f"core:{geo}:{industry}:2024:2025"
        require(row["transition_id"] == identifier and identifier not in pair_ids, "Invalid or duplicate transition pair ID")
        pair_ids.add(identifier)
        prior, target = endpoints[(geo, industry, "2024")], endpoints[(geo, industry, "2025")]
        for label, endpoint, rate_field in (("predictor", prior, "prior_q2_adoption_percent"),
                                            ("target", target, "next_q2_adoption_percent")):
            require(row[label + "_flag"] == endpoint[1], "Transition pair quality mismatch")
            value = percentage(row[rate_field]) if row[rate_field] != "" else None
            require(value == endpoint[0], "Transition pair endpoint mismatch")
        for sample, flags in (("primary", "ABCD"), ("sensitivity", "ABCDE")):
            included = prior[0] is not None and target[0] is not None and prior[1] in flags and target[1] in flags
            require(row["eligible_" + sample] == str(included), "Transition quality eligibility mismatch")
            if included: eligible[sample].add(identifier)
    require(len(pair_ids) == len(GEOGRAPHIES) * len(INDUSTRIES), "Incomplete transition pair grid")
    primary, sensitivity = validate_samples(_checked_csv(raw["primary"], fields=FIELDS),
                                            _checked_csv(raw["sensitivity"], fields=FIELDS))
    for sample, rows in (("primary", primary), ("sensitivity", sensitivity)):
        require({r["transition_id"] for r in rows} == eligible[sample], "Export membership disagrees with accepted eligibility")
        for row in rows:
            geo, industry = row["geography_code"], row["industry_code"]
            require(percentage(row["prior_q2_adoption_percent"]) == endpoints[(geo, industry, "2024")][0]
                    and percentage(row["next_q2_adoption_percent"]) == endpoints[(geo, industry, "2025")][0],
                    "Model export endpoint disagrees with accepted panel")
    counts = {"candidates": len(pair_ids), "primary": len(primary), "sensitivity": len(sensitivity)}
    require(transitions.get("counts") == counts, "Transition count evidence mismatch")
    labels = {"geography_code": {}, "industry_code": {}}
    for row in lineage:
        for field, source, key in (("geography_code", "original_geography", "GEO"),
                                   ("industry_code", "original_industry", "NAICS")):
            # Minimal synthetic fixtures can omit labels; real handoffs retain
            # the canonical code as a fallback, never invent a geographic name.
            label = row.get(source, row[key]).strip()
            if field == "industry_code":
                label = re.sub(r"\s+\[[^\]]+\]$", "", label)
            require(bool(label), "Empty lineage label")
            previous = labels[field].setdefault(row[key], label)
            require(previous == label, "Conflicting lineage labels for one canonical code")
    return {"primary_rows": primary, "sensitivity_rows": sensitivity,
            "pair_rows": pairs, "labels": labels,
            "evidence": {"status": "ACCEPTED_INPUTS_VALIDATED_NOT_MODEL_EXECUTION", "dataset_version": version,
                         "dataset_frozen": True, "counts": counts,
                         "official_model_input": transitions["official_model_input"],
                         "models_fitted": False, "execution_authorized_by_validation": False,
                         "input_sha256": {role: {"filename": paths[role].name, "sha256": _sha(data)}
                                          for role, data in raw.items()}}}


@dataclass(frozen=True)
class CandidateConfig:
    """Explicit development settings; no claim about unrecovered proposal code."""

    ridge_alphas: tuple[float, ...] = (0.1, 1.0, 10.0)
    tie_tolerance: float = 1e-10
    small_group_n: int = 5
    range_tolerance_pp: float = 1e-10

    def __post_init__(self):
        require(isinstance(self.ridge_alphas, tuple) and bool(self.ridge_alphas), "Supply alpha candidates")
        require(all(type(a) in (int, float) and math.isfinite(a) and a > 0 for a in self.ridge_alphas), "Alpha must be finite and positive")
        require(len(set(self.ridge_alphas)) == len(self.ridge_alphas), "Duplicate alpha candidates")
        require(type(self.tie_tolerance) in (int, float) and math.isfinite(self.tie_tolerance) and self.tie_tolerance >= 0, "Invalid comparison tolerance")
        require(type(self.small_group_n) is int and self.small_group_n >= 2, "Invalid small-group convention")
        require(type(self.range_tolerance_pp) in (int, float) and math.isfinite(self.range_tolerance_pp)
                and 0 <= self.range_tolerance_pp < 1, "Invalid numerical range tolerance")


def range_diagnostics(prediction, tolerance_pp):
    """Numerical diagnostics only; never clip, round or replace a prediction.

    The tolerance (in percentage points) is an execution convention, unrelated
    to sampling error or a stakeholder usefulness threshold. Raw predictions
    remain available for any strict mathematical sign inspection.
    """
    require(type(prediction) in (int, float) and math.isfinite(prediction), "Invalid prediction")
    require(type(tolerance_pp) in (int, float) and math.isfinite(tolerance_pp)
            and 0 <= tolerance_pp < 1, "Invalid numerical range tolerance")
    return {"prediction_below_zero": prediction < -tolerance_pp,
            "prediction_above_100": prediction > 100 + tolerance_pp,
            "range_tolerance_pp": float(tolerance_pp),
            "prediction_near_zero": -tolerance_pp <= prediction <= tolerance_pp,
            "prediction_near_100": 100 - tolerance_pp <= prediction <= 100 + tolerance_pp}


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


def evaluate_candidate(rows, *, sample, config, data_kind=DATA_KIND):
    """Matched regional holdouts; fitting is entered only after input checks."""
    rows = validate_development_rows(rows)
    require((data_kind == DATA_KIND and isinstance(sample, str) and sample.startswith("synthetic_"))
            or (data_kind == DEVELOPMENT_KIND and sample in ("primary_AD", "sensitivity_AE")),
            "Sample/data-kind label mismatch")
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
            fold_metrics.append({"data_kind": data_kind, "sample": sample, "model": model,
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
                predictions.append({"data_kind": data_kind, "sample": sample, "model": model,
                                    "fold_id": f"leave_out:{geo}", "transition_id": row["transition_id"],
                                    "geography_code": geo, "industry_code": row["industry_code"],
                                    "prior_q2_adoption_percent": float(percentage(row["prior_q2_adoption_percent"])),
                                    "observed_percent": observed, "predicted_percent": predicted,
                                    "residual_pp": residual, "absolute_error_pp": abs(residual),
                                    "squared_error_pp2": residual * residual,
                                    **range_diagnostics(predicted, config.range_tolerance_pp)})
    predictions.sort(key=lambda r: (r["sample"], r["model"], r["transition_id"]))
    expected = {(model, r["transition_id"]) for model in MODELS for r in rows}
    require(len(predictions) == len(expected) and {(r["model"], r["transition_id"]) for r in predictions} == expected,
            "Incomplete or duplicated matched predictions")
    return {"predictions": predictions, "fold_metrics": fold_metrics, "fit_evidence": fitting,
            "tuning": tuning, "absent_geographies": sorted(set(GEOGRAPHIES) - regions)}


def validate_predictions(predictions):
    """Check matched keyed predictions and cached diagnostics before aggregation."""
    require(bool(predictions), "Empty prediction collection")
    seen, reference, model_ids, tolerances = set(), {}, {}, set()
    for row in predictions:
        require(isinstance(row, Mapping) and set(row) == set(PREDICTION_FIELDS), "Unexpected prediction fields")
        sample, model = row["sample"], row["model"]
        require((row["data_kind"] == DATA_KIND and isinstance(sample, str) and sample.startswith("synthetic_"))
                or (row["data_kind"] == DEVELOPMENT_KIND and sample in ("primary_AD", "sensitivity_AE")),
                "Invalid prediction sample/data-kind label")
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
        diagnostics = range_diagnostics(row["predicted_percent"], row["range_tolerance_pp"])
        tolerances.add(row["range_tolerance_pp"])
        for flag in ("prediction_below_zero", "prediction_above_100", "prediction_near_zero", "prediction_near_100"):
            expected_flag = diagnostics[flag]
            require(type(row[flag]) is bool and row[flag] == expected_flag, "Inconsistent prediction range flag")
    require(len(tolerances) == 1, "Inconsistent range tolerances across predictions")
    require(len({r["data_kind"] for r in predictions}) == 1, "Mixed synthetic and development predictions")
    for sample in {row["sample"] for row in predictions}:
        baseline_ids = model_ids.get((sample, "persistence"), set())
        require(bool(baseline_ids) and all(model_ids.get((sample, model)) == baseline_ids for model in MODELS),
                "Comparison samples differ or a model is missing")


def summarize_predictions(predictions, config):
    """Pooled/group metrics plus matched persistence differences, never p-values."""
    require(isinstance(config, CandidateConfig), "Supply the explicit candidate configuration")
    validate_predictions(predictions)
    require(all(r["range_tolerance_pp"] == config.range_tolerance_pp for r in predictions),
            "Prediction/configuration range tolerance mismatch")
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
                output.append({"data_kind": sample_rows[0]["data_kind"], "sample": sample, "model": model,
                               "group_type": group, "group_code": key, **result,
                               "denominator_basis": "matched held-out segment predictions",
                               "small_group": len(values) < config.small_group_n,
                               "mae_reduction_vs_persistence_pp": base["mae_pp"] - result["mae_pp"] if base else None,
                               "rmse_reduction_vs_persistence_pp": base["rmse_pp"] - result["rmse_pp"] if base else None,
                               "regions_improved": improved, "regions_tied": tied, "regions_worse": worse,
                               "region_denominator": improved + tied + worse,
                               "predictions_below_zero": sum(r["prediction_below_zero"] for r in values),
                               "predictions_above_100": sum(r["prediction_above_100"] for r in values),
                               "predictions_near_zero": sum(r["prediction_near_zero"] for r in values),
                               "predictions_near_100": sum(r["prediction_near_100"] for r in values),
                               "range_tolerance_pp": config.range_tolerance_pp})
    return output


def sensitivity_comparison(primary_predictions, sensitivity_predictions):
    """Describe common/additional sample errors; do not assert causal decomposition."""
    validate_predictions(primary_predictions)
    validate_predictions(sensitivity_predictions)
    require(primary_predictions[0]["range_tolerance_pp"] == sensitivity_predictions[0]["range_tolerance_pp"],
            "Sensitivity samples use different numerical range conventions")
    require(primary_predictions[0]["data_kind"] == sensitivity_predictions[0]["data_kind"],
            "Sensitivity samples use different data kinds")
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
            result.append({"data_kind": primary_predictions[0]["data_kind"], "model": model, "comparison": label, **m})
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


def normalize_svg_whitespace(path):
    """Remove renderer-added line-ending spaces without changing SVG tokens."""
    path = Path(path)
    require(path.suffix.lower() == ".svg", "Whitespace normalization is SVG-only")
    raw = path.read_bytes()
    clean = b"\n".join(line.rstrip(b" \t\r") for line in raw.split(b"\n"))
    path.write_bytes(clean)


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
            "The current adopted configuration is documented separately; exact reproduction "
            "of the unrecovered proposal implementation is not claimed.\n\n"
            "Range flags use a numerical boundary band of " + str(config.range_tolerance_pp) +
            " percentage points; near-boundary predictions are identified separately and "
            "all raw predictions and errors are preserved without clipping.\n\n"
            "These synthetic files remain distinct from the accepted-development analysis. "
            "The separate accepted-input validator never fits a model; the development runner "
            "requires the explicit adopted configuration and all seven checked inputs. "
            "No 2026 files were read.\n",
            encoding="utf-8")
        manifest = {"status": "COMPLETED_SYNTHETIC_ONLY", "data_kind": DATA_KIND,
                    "real_data_fitted": False, "frozen_linear_reproduced": False,
                    "protected_outcomes_accessed": False, "official_model_input": False,
                    "config": {**asdict(config), "ridge_alphas": list(config.ridge_alphas)},
                    "features": list(FEATURES),
                    "candidate_encoding": "drop_first; unknown_ignore; training_fold_numeric_standardization",
                    "clipping": False, "prediction_schema": "week4-held-out-predictions-v2",
                    "range_diagnostics": "Outside-range flags exclude the declared numerical boundary bands; raw predictions unchanged",
                    "validation": "outer_region_holdout; inner_region_holdout_Ridge",
                    "sample_counts": {"primary": len(primary), "sensitivity": len(sensitivity)},
                    "dependencies": {"python": platform.python_version(), "numpy": np.__version__,
                                     "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
                    "module_sha256": sha256(__file__),
                    "output_sha256": {p.name: sha256(p) for p in sorted(stage.iterdir())}}
        write_json(stage / "manifest.json", manifest)
        require(not output.exists(), "Destination appeared during demo generation")
        os.rename(stage, output)
    return manifest


def adopted_configuration(value):
    """Resolve an explicit development specification, not historical reproduction."""
    require(isinstance(value, dict), "Supply the documented development configuration")
    expected = {
        "schema": "week4-adopted-development-v1",
        "scope": "ACTUAL_DEVELOPMENT_ONLY_2024_2025",
        "predictors": list(FEATURES), "linear_estimator": "ordinary_least_squares",
        "intercept": True, "categorical_encoding": "drop_first_observed_code_sorted",
        "numeric_scaling": "training_fit_standardization",
        "sample_weights": None, "interactions": False, "prediction_clipping": False,
        "proposal_implementation_reproduced": False, "temporal_outcome_access": False,
    }
    require(set(value) == set(expected) | {"settings", "execution_basis", "proposal_note"},
            "Unexpected or incomplete adopted configuration fields")
    require(all(value[key] == item and type(value[key]) is type(item) for key, item in expected.items()),
            "Unsupported development model specification")
    require(isinstance(value["execution_basis"], str) and bool(value["execution_basis"].strip())
            and isinstance(value["proposal_note"], str) and bool(value["proposal_note"].strip()),
            "Document the execution basis and historical limitation")
    require(isinstance(value["settings"], dict), "Model settings must be a JSON object")
    settings = dict(value["settings"])
    require(set(settings) == set(asdict(CandidateConfig())), "Unexpected model settings")
    require(isinstance(settings["ridge_alphas"], list), "Alpha settings must be a JSON list")
    settings["ridge_alphas"] = tuple(settings["ridge_alphas"])
    return CandidateConfig(**settings)


def _finite(value):
    return float(value) if math.isfinite(float(value)) else None


def fit_linear_handoff(rows, *, sample, labels, config):
    """One full-development OLS fit per sample; never average holdout coefficients.

    Coefficients and pairwise additive contrasts are exported in original units.
    Rank, estimability and support are exposed; no standard errors or p-values
    are inferred from the published quality letters.
    """
    import itertools
    import numpy as np
    rows = validate_development_rows(rows)
    require(sample in ("primary_AD", "sensitivity_AE"), "Unknown handoff sample")
    require(isinstance(config, CandidateConfig), "Invalid handoff settings")
    pipeline = build_candidate_pipeline("linear")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pipeline.fit(feature_array(rows), numeric_targets(rows))
    transformed = pipeline.named_steps["transform"].transform(feature_array(rows))
    z = np.column_stack((np.ones(len(rows)), transformed))
    x = z.copy()
    x[:, 1] = [float(r["prior_q2_adoption_percent"]) for r in rows]
    scaler = pipeline.named_steps["transform"].named_transformers_["prior"]
    encoder = pipeline.named_steps["transform"].named_transformers_["category"]
    estimator = pipeline.named_steps["regression"]
    beta = np.r_[float(estimator.intercept_), estimator.coef_].astype(float)
    beta[1] /= float(scaler.scale_[0])
    beta[0] -= beta[1] * float(scaler.mean_[0])
    predicted = np.asarray(regression_predictions(pipeline, rows), dtype=float)
    require(np.allclose(x @ beta, predicted, rtol=1e-10, atol=1e-10),
            "Original-unit coefficients fail prediction reconstruction")
    u, singular, vt = np.linalg.svd(x, full_matrices=False)
    tolerance = np.finfo(float).eps * max(x.shape) * singular[0]
    rank = int(np.sum(singular > tolerance))
    projection = vt[:rank].T @ vt[:rank]
    leverage = np.sum(u[:, :rank] ** 2, axis=1)
    observed = np.asarray(numeric_targets(rows))
    residual = observed - predicted
    df = len(rows) - rank
    sse = float(residual @ residual)
    mse = sse / df if df > 0 else None
    terms = [("intercept", ""), ("prior_q2_adoption_percent", "")]
    references, observed_codes = {}, {}
    for field, categories in zip(("geography_code", "industry_code"), encoder.categories_):
        codes = list(map(str, categories))
        references[field], observed_codes[field] = codes[0], set(codes)
        terms += [(field, code) for code in codes[1:]]
    require(len(terms) == len(beta), "Coefficient/design term mismatch")
    index = {term: i for i, term in enumerate(terms)}

    def estimable(vector):
        return bool(np.linalg.norm(vector - projection @ vector)
                    <= 1e-8 * max(1., np.linalg.norm(vector)))

    def vector(field, code):
        result = np.zeros(x.shape[1])
        if code != references[field]:
            result[index[(field, code)]] = 1.
        return result

    def name(field, code):
        return labels.get(field, {}).get(code, code)

    def support(field, code):
        return [r for r in rows if r[field] == code]

    coefficients, contrasts, groups = [], [], []
    for i, (field, code) in enumerate(terms[:2]):
        v = np.eye(x.shape[1])[i]
        identified = estimable(v)
        coefficients.append({"sample": sample, "term": field, "code": code,
                             "label": "Intercept" if i == 0 else "2024 actual AI adoption",
                             "reference_code": "", "reference_label": "",
                             "estimate": float(beta[i]) if identified else None,
                             "units": "2025 adoption percentage points" if i == 0 else
                                      "2025 adoption percentage points per +1 percentage point in 2024",
                             "status": "estimated" if identified else "not_estimable",
                             "n_fit": len(rows), "n_group": len(rows), "n_reference": "",
                             "small_group": False})
    for field, universe in (("geography_code", GEOGRAPHIES), ("industry_code", INDUSTRIES)):
        ref = references[field]
        for code in universe:
            group = support(field, code)
            present = code in observed_codes[field]
            v = vector(field, code) if present else None
            identified = present and estimable(v)
            status = ("not_in_sample" if not present else "reference_coding" if code == ref
                      else "estimated" if identified else "not_estimable")
            n_ref = len(support(field, ref))
            coefficients.append({"sample": sample, "term": field, "code": code,
                                 "label": name(field, code), "reference_code": ref,
                                 "reference_label": name(field, ref),
                                 "estimate": float(v @ beta) if identified else None,
                                 "units": "adjusted difference in 2025 adoption percentage points versus reference",
                                 "status": status, "n_fit": len(rows), "n_group": len(group),
                                 "n_reference": n_ref,
                                 "small_group": len(group) < config.small_group_n or n_ref < config.small_group_n})
            groups.append({"sample": sample, "dimension": field, "code": code, "label": name(field, code),
                           "candidate_segments": 16 if field == "geography_code" else 13,
                           "included_segments": len(group),
                           "excluded_segments": (16 if field == "geography_code" else 13) - len(group),
                           "small_group": len(group) < config.small_group_n,
                           "prior_min_percent": min((float(r["prior_q2_adoption_percent"]) for r in group), default=None),
                           "prior_max_percent": max((float(r["prior_q2_adoption_percent"]) for r in group), default=None)})
        other = "industry_code" if field == "geography_code" else "geography_code"
        for first, second in itertools.combinations(universe, 2):
            a, b = support(field, first), support(field, second)
            present = first in observed_codes[field] and second in observed_codes[field]
            v = vector(field, first) - vector(field, second) if present else None
            identified = present and estimable(v)
            shared = len({r[other] for r in a} & {r[other] for r in b})
            low = max(min((float(r["prior_q2_adoption_percent"]) for r in a), default=math.inf),
                      min((float(r["prior_q2_adoption_percent"]) for r in b), default=math.inf))
            high = min(max((float(r["prior_q2_adoption_percent"]) for r in a), default=-math.inf),
                       max((float(r["prior_q2_adoption_percent"]) for r in b), default=-math.inf))
            contrasts.append({"sample": sample, "dimension": field,
                              "first_code": first, "first_label": name(field, first),
                              "second_code": second, "second_label": name(field, second),
                              "direction": "first minus second", "difference_pp": float(v @ beta) if identified else None,
                              "estimable": bool(identified), "n_fit": len(rows),
                              "n_first": len(a), "n_second": len(b),
                              "shared_other_dimension_categories": shared,
                              "prior_range_overlap": bool(present and low <= high),
                              "small_group": len(a) < config.small_group_n or len(b) < config.small_group_n,
                              "interpretation": "descriptive additive adjusted association; not a causal effect or significance test"})
    numerically_exact_fit = bool(np.allclose(observed, predicted, atol=1e-12, rtol=1e-12))
    residual_rows = []
    for i, row in enumerate(rows):
        one_minus_h = max(0., 1. - float(leverage[i]))
        defined = not numerically_exact_fit and mse is not None and mse > 0 and one_minus_h > 1e-12
        studentized = float(residual[i]) / math.sqrt(mse * one_minus_h) if defined else None
        cook = float(residual[i]) ** 2 * float(leverage[i]) / (rank * mse * one_minus_h ** 2) if defined else None
        residual_rows.append({"sample": sample, "transition_id": row["transition_id"],
                              "geography_code": row["geography_code"], "industry_code": row["industry_code"],
                              "prior_q2_adoption_percent": float(row["prior_q2_adoption_percent"]),
                              "observed_percent": float(observed[i]), "fitted_percent": float(predicted[i]),
                              "residual_pp": float(residual[i]), "leverage": float(leverage[i]),
                              "internally_studentized_residual": studentized, "cooks_distance": cook,
                              "influence_diagnostic_status": "defined" if defined else "numerically_exact_fit_or_unit_leverage_or_no_residual_df",
                              "high_leverage_2p_over_n": bool(leverage[i] > 2 * rank / len(rows)),
                              "high_cook_4_over_n": cook is not None and cook > 4 / len(rows),
                              **range_diagnostics(float(predicted[i]), config.range_tolerance_pp)})
    vif = []
    for j, term in enumerate(terms[1:], start=1):
        y = x[:, j]
        total = float(np.sum((y - np.mean(y)) ** 2))
        remaining = np.delete(x, j, axis=1)
        fitted = remaining @ np.linalg.lstsq(remaining, y, rcond=None)[0]
        error = float(np.sum((y - fitted) ** 2))
        value = total / error if total > 0 and error > total * 1e-12 else None
        vif.append({"term": term[0], "code": term[1], "vif": value,
                    "status": "defined" if value is not None else "constant_or_perfect_collinearity"})
    diagnostics = {"sample": sample, "n": len(rows), "design_columns_with_intercept": x.shape[1],
                   "rank": rank, "rank_deficient": rank < x.shape[1], "residual_degrees_of_freedom": df,
                   "condition_number_original_units": _finite(np.linalg.cond(x)),
                   "condition_number_standardized_prior": _finite(np.linalg.cond(z)),
                   "singular_values_original_units": singular.tolist(), "rank_tolerance": float(tolerance),
                   "in_sample_metrics_not_validation": metrics(observed, predicted),
                   "residual_mean_pp": float(np.mean(residual)), "residual_sse_pp2": sse,
                   "numerically_exact_fit": numerically_exact_fit,
                   "residual_standard_error_pp": math.sqrt(mse) if mse is not None else None,
                   "sum_leverage": float(np.sum(leverage)),
                   "high_leverage_count": sum(r["high_leverage_2p_over_n"] for r in residual_rows),
                   "high_cook_count": sum(r["high_cook_4_over_n"] for r in residual_rows),
                   "reference_categories": references,
                   "reference_labels": {f: name(f, c) for f, c in references.items()},
                   "prior_mean_used_for_scaling": float(scaler.mean_[0]),
                   "prior_scale_used_for_scaling": float(scaler.scale_[0]),
                   "transformed_intercept": float(estimator.intercept_),
                   "transformed_coefficients": list(map(float, estimator.coef_)),
                   "original_unit_terms": [list(t) for t in terms],
                   "original_unit_coefficients": beta.tolist(),
                   "training_transition_ids": [r["transition_id"] for r in rows],
                   "vif": vif, "warnings": [str(w.message) for w in caught],
                   "influence_conventions": "2p/n leverage; 4/n Cook; descriptive flags only; no automatic exclusion",
                   "vif_note": "Individual VIFs depend on the chosen dummy/reference coding; not a significance test",
                   "uncertainty": "No survey-design standard errors, p-values or confidence intervals are manufactured"}
    return {"coefficients": coefficients, "contrasts": contrasts, "groups": groups,
            "residuals": residual_rows, "diagnostics": diagnostics}


def sample_membership(loaded):
    rows = []
    for pair in loaded["pair_rows"]:
        for sample, mask, flags in (("primary_AD", "eligible_primary", "ABCD"),
                                    ("sensitivity_AE", "eligible_sensitivity", "ABCDE")):
            prior_ok = pair["prior_q2_adoption_percent"] != "" and pair["predictor_flag"] in flags
            next_ok = pair["next_q2_adoption_percent"] != "" and pair["target_flag"] in flags
            reason = ("included" if prior_ok and next_ok else "both_ineligible" if not prior_ok and not next_ok
                      else "predictor_only_ineligible" if not prior_ok else "target_only_ineligible")
            included = pair[mask] == "True"
            require(included == (reason == "included"), "Membership reason disagrees with pair mask")
            rows.append({"sample": sample, "transition_id": pair["transition_id"],
                         "geography_code": pair["geography_code"], "industry_code": pair["industry_code"],
                         "predictor_flag": pair["predictor_flag"], "target_flag": pair["target_flag"],
                         "included": included, "reason": reason})
    return rows


def render_linear_diagnostics(stage, handoffs):
    """Standalone export figures, independent of significance assumptions."""
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy.stats import norm
    with plt.rc_context({"font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11,
                         "xtick.labelsize": 11, "ytick.labelsize": 11, "svg.fonttype": "none"}):
        for item in handoffs:
            rows, d = item["residuals"], item["diagnostics"]
            residual = np.array([r["residual_pp"] for r in rows])
            fig, ax = plt.subplots(2, 2, figsize=(11, 8), constrained_layout=True)
            ax[0, 0].scatter([r["fitted_percent"] for r in rows], residual, s=14, alpha=.7)
            ax[0, 0].axhline(0, color="grey", linewidth=1)
            ax[0, 0].set(xlabel="Fitted 2025 adoption (%)", ylabel="Residual (percentage points)", title="Residuals versus fitted values")
            quantiles = norm.ppf((np.arange(len(rows)) + .5) / len(rows))
            ax[0, 1].scatter(quantiles, np.sort(residual), s=14)
            ax[0, 1].set(xlabel="Standard-normal reference quantile", ylabel="Ordered residual (percentage points)",
                         title="Q–Q view (diagnostic, no normality test)")
            ax[1, 0].scatter([r["leverage"] for r in rows], residual, s=14)
            ax[1, 0].axvline(2 * d["rank"] / d["n"], color="grey", linestyle="--")
            ax[1, 0].axhline(0, color="grey", linewidth=1)
            ax[1, 0].set(xlabel="Leverage", ylabel="Residual (percentage points)", title="Leverage and residuals")
            cooks = [r["cooks_distance"] if r["cooks_distance"] is not None else np.nan for r in rows]
            ax[1, 1].scatter(np.arange(1, len(rows) + 1), cooks, s=14)
            ax[1, 1].axhline(4 / d["n"], color="grey", linestyle="--")
            ax[1, 1].set(xlabel="Sorted transition row", ylabel="Cook's distance", title="Influence (no automatic exclusions)")
            fig.suptitle(f"Full-development Linear diagnostics — {d['sample']} (n = {d['n']})", fontsize=14)
            fig.supxlabel("Note. Accepted Statistics Canada segment estimates, 2024–2025. Residual = observed minus fitted.\n"
                          "Dashed lines: 2p/n leverage and 4/n Cook conventions; no automatic exclusions.", fontsize=11)
            for extension in ("png", "svg"):
                path = stage / f"linear_diagnostics_{d['sample']}.{extension}"
                fig.savefig(path, dpi=300)
                if extension == "svg":
                    normalize_svg_whitespace(path)
            plt.close(fig)
    return {"matplotlib_version": matplotlib.__version__, "dpi": 300,
            "figure_size_inches": [11, 8], "minimum_font_pt": 11}


def run_predictive_modeling(*, development_csv, sensitivity_csv, transition_manifest,
                            acceptance_manifest, config, output_dir, panel_path=None, lineage_path=None,
                            transition_pairs_csv=None, expected_acceptance_sha256=None, render_figures=True):
    """Run the requested development analysis on seven explicit accepted files.

    Existing acceptance records are immutable. Selecting reconciled transition
    exports for this run is recorded here, not retroactively in upstream records.
    """
    import numpy as np
    import scipy
    import sklearn
    settings = adopted_configuration(config)
    require(panel_path is not None and lineage_path is not None and transition_pairs_csv is not None,
            "Supply the explicit accepted panel, lineage and pair paths")
    output = Path(output_dir).absolute()
    require(not output.exists() and not output.is_symlink(), "Output exists; choose a fresh development directory")
    loaded = load_accepted_development_inputs(panel_path=panel_path, lineage_path=lineage_path,
        acceptance_manifest=acceptance_manifest, development_csv=development_csv, sensitivity_csv=sensitivity_csv,
        transition_pairs_csv=transition_pairs_csv, transition_manifest=transition_manifest,
        expected_acceptance_sha256=expected_acceptance_sha256)
    # All paths and scope are validated before a model factory is called.
    p = evaluate_candidate(loaded["primary_rows"], sample="primary_AD", config=settings, data_kind=DEVELOPMENT_KIND)
    s = evaluate_candidate(loaded["sensitivity_rows"], sample="sensitivity_AE", config=settings, data_kind=DEVELOPMENT_KIND)
    handoffs = [fit_linear_handoff(loaded[key], sample=sample, labels=loaded["labels"], config=settings)
                for key, sample in (("primary_rows", "primary_AD"), ("sensitivity_rows", "sensitivity_AE"))]
    predictions = p["predictions"] + s["predictions"]
    summary = summarize_predictions(predictions, settings)
    membership = sample_membership(loaded)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".week4-development-", dir=output.parent) as temp:
        stage = Path(temp) / "bundle"
        stage.mkdir()
        write_csv(stage / "oof_predictions.csv", predictions)
        write_csv(stage / "model_comparison.csv", [r for r in summary if r["group_type"] == "overall"])
        write_csv(stage / "group_metrics.csv", [r for r in summary if r["group_type"] != "overall"])
        write_csv(stage / "fold_metrics.csv", p["fold_metrics"] + s["fold_metrics"])
        write_csv(stage / "sample_sensitivity.csv", sensitivity_comparison(p["predictions"], s["predictions"]))
        write_json(stage / "fit_evidence.json", {"data_kind": DEVELOPMENT_KIND, "fits": p["fit_evidence"] + s["fit_evidence"],
                    "absent_geographies": {"primary": p["absent_geographies"], "sensitivity": s["absent_geographies"]}})
        write_json(stage / "ridge_tuning.json", {"data_kind": DEVELOPMENT_KIND, "folds": p["tuning"] + s["tuning"]})
        for key, filename in (("coefficients", "linear_coefficients.csv"), ("contrasts", "linear_contrasts.csv"),
                              ("groups", "linear_group_support.csv"), ("residuals", "linear_residuals.csv")):
            write_csv(stage / filename, [r for item in handoffs for r in item[key]])
        write_csv(stage / "sample_membership.csv", membership)
        write_json(stage / "linear_diagnostics.json", {"fits": [h["diagnostics"] for h in handoffs]})
        write_json(stage / "model_configuration.json", config)
        write_json(stage / "accepted_input_verification.json", loaded["evidence"])
        figure_rendering = render_linear_diagnostics(stage, handoffs) if render_figures else None
        report = [
            "# Development modeling and O1.4 handoff", "",
            f"Scope: accepted {loaded['evidence']['dataset_version']}, Q2 actual use, 2024 predictor and 2025 target. "
            "No 2026 files are opened and no temporal-test performance is claimed.", "",
            "The Linear configuration is the documented current implementation, adopted for this work. "
            "The proposal implementation was not recovered; identical reproduction of its preliminary metrics is not claimed. "
            "That historical limitation does not prevent this reproducible development fit.", "",
            "## Samples and predictive evaluation", "",
            "| Sample | Model | n | Region-held-out MAE (pp) | RMSE (pp) | R-squared |",
            "| --- | --- | ---: | ---: | ---: | ---: |"]
        for row in summary:
            if row["group_type"] != "overall": continue
            r2 = f"{row['r2']:.3f}" if row["r2"] is not None else row["r2_status"]
            report.append(f"| {row['sample']} | {row['model']} | {row['n']} | {row['mae_pp']:.3f} | {row['rmse_pp']:.3f} | {r2} |")
        overall = {(r["sample"], r["model"]): r for r in summary if r["group_type"] == "overall"}
        report += ["", "For the primary sample, compare the full metric table rather than assume that additional "
            "predictors outperform persistence. The Linear minus persistence MAE difference is "
            f"{overall[('primary_AD', 'linear')]['mae_pp'] - overall[('primary_AD', 'persistence')]['mae_pp']:+.3f} pp "
            "(positive means higher Linear error). In the A–E sensitivity sample the same difference is "
            f"{overall[('sensitivity_AE', 'linear')]['mae_pp'] - overall[('sensitivity_AE', 'persistence')]['mae_pp']:+.3f} pp. "
            "Differences between samples are not evidence of temporal improvement or causal sample-selection effects."]
        report += ["", "MAE/RMSE are pooled over matched held-out segments, not averages of region-level scores. "
            "Each outer fold holds out one region. Ridge uses nested regional holdouts; Linear is not selected or "
            "reconfigured from these scores. An unseen region receives the training reference code and has no learned "
            "regional effect; this is geographic development validation, not next-year validation. "
            "Raw predictions and errors are never clipped.", "",
            "## O1.4: descriptive adjusted associations", "",
            "The full-development Linear fits are separate from held-out scoring. Do not average fold coefficients. "
            "The model is 2025 adoption = intercept + 2024 adoption + region indicators + industry indicators, "
            "with no interactions and equal weight per eligible aggregate segment. "
            "The prior coefficient is exported per +1 percentage point in 2024; category contrasts are differences "
            "in fitted 2025 adoption in percentage points, holding the other terms fixed.", ""]
        for h in handoffs:
            d = h["diagnostics"]
            excluded = loaded["evidence"]["counts"]["candidates"] - d["n"]
            report.append(f"- **{d['sample']}**: n = {d['n']}; excluded = {excluded}; design rank "
                          f"{d['rank']}/{d['design_columns_with_intercept']}; references: "
                          f"{d['reference_labels']['geography_code']} and {d['reference_labels']['industry_code']}.")
            slope = next(c["estimate"] for c in h["coefficients"] if c["term"] == "prior_q2_adoption_percent")
            slope_text = f"{slope:.3f}" if slope is not None else "not estimable"
            outside = sum(r["prediction_below_zero"] or r["prediction_above_100"] for r in h["residuals"])
            sparse = [g["label"] for g in h["groups"] if g["small_group"]]
            report.append(f"  Prior-adoption slope: {slope_text} pp per +1 pp in 2024. "
                          f"Outside-range full-fit predictions: {outside}/{d['n']}; high-leverage flags: "
                          f"{d['high_leverage_count']}; Cook flags: {d['high_cook_count']}. "
                          f"Groups with n < {settings.small_group_n}: {', '.join(sparse) if sparse else 'none'}.")
        report += ["", "All 13 regions and 16 industries are listed with support; all within-dimension pairwise "
            "contrasts are retained, not just favorable or large results. Non-estimable contrasts have empty estimates. "
            "Reference-category coefficients of zero are coding identities, not evidence of no association. "
            "n < 5 is a descriptive support flag. Prior-rate range overlap and shared categories flag weak comparison "
            "support; overlapping ranges do not establish full common support.", "",
            "A–D and A–E are separately fitted samples. Differences can reflect sample composition and fit changes; "
            "they do not establish selection bias. Published zeros are preserved; no unavailable values are imputed. "
            "The 208 candidate segments are not individual firms, and unweighted fits are not national estimates.", "",
            "Residuals, leverage, Cook's distance, singular values, rank and coding-dependent VIFs are supplied. "
            "Diagnostic flags do not trigger removal or assert significance. Regional/industry dependence, "
            "survey-estimate uncertainty, sparse groups, possible nonlinearity and predictions outside 0–100 "
            "limit interpretation. No causal effects, survey-design confidence intervals or unsupported p-values are claimed.", "",
            "## Reproduction and review", "",
            "Run the explicit development CLI documented in docs/fernando_linear_handoff.md. "
            "model_configuration.json records the adopted specification; manifest.json pins all seven inputs, "
            "configuration, module and output hashes. Coefficients and numerical CSVs retain calculation precision; "
            "only the prose table rounds to three decimals. Independent peer review and shared main.py integration "
            "remain team integration tasks. This run does not alter upstream acceptance or authorize a future test.", ""]
        (stage / "findings.md").write_text("\n".join(report), encoding="utf-8")
        manifest = {"schema": "week4-development-modeling-v1", "status": "COMPLETED_DEVELOPMENT_HANDOFF_PENDING_PEER_REVIEW",
                    "data_kind": DEVELOPMENT_KIND, "years": [2024, 2025], "dataset_version": loaded["evidence"]["dataset_version"],
                    "dataset_frozen": True, "real_data_fitted": True, "protected_outcomes_accessed": False,
                    "future_transition_constructed": False, "proposal_implementation_reproduced": False,
                    "execution_basis": config["execution_basis"], "input_sha256": loaded["evidence"]["input_sha256"],
                    "upstream_official_model_input": loaded["evidence"]["official_model_input"],
                    "transition_exports_selected_for_this_run": True, "upstream_records_changed": False,
                    "sample_counts": loaded["evidence"]["counts"], "features": list(FEATURES),
                    "configuration_sha256": sha256(stage / "model_configuration.json"), "module_sha256": sha256(__file__),
                    "dependencies": {"python": platform.python_version(), "numpy": np.__version__,
                                     "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
                    "prediction_schema": "week4-held-out-predictions-v2",
                    "figure_rendering": figure_rendering,
                    "output_sha256": {f.name: sha256(f) for f in sorted(stage.iterdir())}}
        write_json(stage / "manifest.json", manifest)
        require(not output.exists(), "Destination appeared during development generation")
        os.rename(stage, output)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description="Week 4 synthetic demo or accepted 2024–2025 development analysis")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--synthetic-demo", action="store_true", help="Use only built-in invented samples")
    mode.add_argument("--development-config", type=Path, help="Explicit adopted JSON configuration")
    parser.add_argument("--output-dir", type=Path, required=True, help="Fresh output directory")
    for flag in ("panel-path", "lineage-path", "acceptance-manifest", "development-csv", "sensitivity-csv",
                 "transition-pairs-csv", "transition-manifest"):
        parser.add_argument("--" + flag, type=Path)
    parser.add_argument("--expected-acceptance-sha256")
    args = parser.parse_args(argv)
    inputs = {name: getattr(args, name) for name in ("panel_path", "lineage_path", "acceptance_manifest",
              "development_csv", "sensitivity_csv", "transition_pairs_csv", "transition_manifest",
              "expected_acceptance_sha256")}
    if args.synthetic_demo:
        if any(v is not None for v in inputs.values()):
            parser.error("Synthetic mode does not accept external inputs")
        manifest = write_synthetic_demo(args.output_dir)
    else:
        if not all(v is not None for v in inputs.values()):
            parser.error("Development mode requires all seven input files and the accepted-manifest digest")
        config = _decoded_manifest(args.development_config.read_bytes(), "Development configuration")
        manifest = run_predictive_modeling(**inputs, config=config, output_dir=args.output_dir)
    print(json.dumps({"status": manifest["status"], "output_dir": str(args.output_dir)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
