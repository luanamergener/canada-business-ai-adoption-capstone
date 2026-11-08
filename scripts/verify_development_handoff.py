"""Independent exported-result checks, with optional statsmodels cross-check.

Recomputes OLS, nested Ridge and baselines from exported development rows as an
independent check. Does not import the modeling module, read raw sources, open
future outcomes or replace any analytical input/output.
"""

import argparse
import csv
import hashlib
import json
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
    args = parser.parse_args()
    result = verify(args.result_dir)
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.report:
        args.report.write_text(text)
    print(text)
