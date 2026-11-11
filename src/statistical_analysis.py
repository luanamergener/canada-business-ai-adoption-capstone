"""Validate provisional development records and export descriptive statistics."""

from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
import pandas as pd


KEY = ["GEO", "NAICS", "Year"]
YEARS = {2024, 2025}
GEO_CODES = {
    "10", "11", "12", "13", "24", "35", "46",
    "47", "48", "59", "60", "61", "62",
}
STATES = {
    "numeric", "quality_unpublished", "confidentiality_suppressed",
    "unavailable", "not_applicable", "structurally_absent",
}


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_and_validate(bundle):
    panel_path = bundle / "development_panel.csv"
    lineage_path = bundle / "source_lineage.csv"

    panel = pd.read_csv(
        panel_path, dtype={"GEO": str, "NAICS": str}
    )
    lineage = pd.read_csv(
        lineage_path,
        dtype={
            "GEO": str, "NAICS": str,
            "source_table_id": str, "source_dguid": str,
        },
    )

    panel_fields = KEY + [
        "actual_use_pct", "actual_quality",
        "actual_value_state", "source_row_present",
    ]
    lineage_fields = KEY + [
        "original_geography", "original_industry", "original_status",
        "source_table_id", "source_dguid", "source_unit",
        "source_scalar", "source_sha256",
    ]

    for name, frame, fields in [
        ("Panel", panel, panel_fields),
        ("Lineage", lineage, lineage_fields),
    ]:
        require(
            set(fields).issubset(frame.columns),
            f"{name}: required columns missing.",
        )
        require(
            not frame[KEY].isna().any().any(),
            f"{name}: missing key.",
        )
        require(
            not frame.duplicated(KEY).any(),
            f"{name}: duplicate key.",
        )
        require(
            set(frame["Year"]) == YEARS,
            f"{name}: only 2024–2025 are permitted.",
        )

    require(len(panel) == 416, "Expected 416 candidate segment-years.")
    require(
        set(panel["GEO"]) == GEO_CODES,
        "Unexpected geography codes.",
    )
    require(panel["NAICS"].nunique() == 16, "Expected 16 industry codes.")

    industries = sorted(panel["NAICS"].unique())
    expected_keys = {
        (geo, industry, year)
        for geo in GEO_CODES
        for industry in industries
        for year in YEARS
    }
    panel_keys = set(map(tuple, panel[KEY].to_numpy()))
    lineage_keys = set(map(tuple, lineage[KEY].to_numpy()))
    require(panel_keys == expected_keys, "Incomplete candidate grid.")
    require(panel_keys == lineage_keys, "Lineage keys do not match panel.")

    require(
        panel["actual_value_state"].isin(STATES).all(),
        "Unknown value state.",
    )

    # Parse booleans explicitly rather than treating nonempty text as True.
    presence = panel["source_row_present"].astype(str).str.lower()
    require(presence.isin(["true", "false"]).all(), "Invalid row-presence flag.")
    panel["source_row_present"] = presence.eq("true")

    absent = panel["actual_value_state"].eq("structurally_absent")
    require(
        panel["source_row_present"].eq(~absent).all(),
        "Structural absence and row-presence flags disagree.",
    )

    panel["actual_use_pct"] = pd.to_numeric(
        panel["actual_use_pct"], errors="raise"
    )
    numeric = panel["actual_value_state"].eq("numeric")
    values = panel["actual_use_pct"]

    require(
        np.isfinite(values[numeric].to_numpy(dtype=float)).all(),
        "Numeric estimates must be finite.",
    )
    require(values[numeric].between(0, 100).all(), "Rate outside 0–100.")
    require(values[~numeric].isna().all(), "Nonnumeric state has an estimate.")

    quality = panel["actual_quality"].fillna("")
    require(
        quality[numeric].isin(list("ABCDE")).all(),
        "Numeric estimate has missing or unexpected quality; review required.",
    )
    require(
        quality[panel["actual_value_state"].eq("quality_unpublished")]
        .eq("F").all(),
        "Quality-unpublished row must carry F.",
    )

    data = panel.merge(lineage, on=KEY, validate="one_to_one")
    require(
        data["actual_quality"].fillna("").eq(
            data["original_status"].fillna("")
        ).all(),
        "Panel quality differs from lineage status.",
    )
    require(data["source_unit"].eq("Percent").all(), "Unexpected unit.")
    require(
        pd.to_numeric(data["source_scalar"], errors="raise").eq(0).all(),
        "Unexpected source scalar ID.",
    )

    for year, table in [(2024, "33100825"), (2025, "33101004")]:
        require(
            data.loc[data["Year"].eq(year), "source_table_id"].eq(table).all(),
            f"Unexpected source table for {year}.",
        )

    expected_dguid = "2021A0002" + data["GEO"]
    require(
        data["source_dguid"].eq(expected_dguid).all(),
        "DGUID does not match geography.",
    )
    require(
        data["source_sha256"].fillna("").str.fullmatch(
            r"[0-9a-fA-F]{64}"
        ).all(),
        "Invalid source SHA-256 format.",
    )
    for code, label in [
        ("GEO", "original_geography"),
        ("NAICS", "original_industry"),
    ]:
        require(data[label].notna().all(), f"Missing {label}.")
        require(
            data.groupby(code)[label].nunique().eq(1).all(),
            f"Inconsistent labels for {code}.",
        )

    evidence = {
        "status": "PASSED_SCOPED_PANEL_CHECKS",
        "dataset_status": "PROVISIONAL_NOT_ACCEPTED",
        "dataset_frozen": False,
        "panel_rows": len(panel),
        "lineage_rows": len(lineage),
        "years": sorted(YEARS),
        "geographies": len(GEO_CODES),
        "industry_categories": len(industries),
        "panel_sha256": fingerprint(panel_path),
        "lineage_sha256": fingerprint(lineage_path),
        "scope": (
            "Panel structure, values and internal lineage consistency. "
            "No source-archive reparse or independent provenance authentication."
        ),
        "limitations": [
            "Industry count checked; exact industry-code mapping needs reviewed contract.",
            "Quality bands are not exact uncertainty variances.",
            "No transition eligibility, training or dataset-freeze approval.",
            "Source SHA-256 format checked; raw-source bytes not authenticated.",
        ],
    }
    return data, evidence


def summarize(data, group_columns, allowed_quality, sample_name):
    """Include every candidate group, even when eligible n is zero."""
    working = data.copy()
    eligible = (
        working["actual_value_state"].eq("numeric")
        & working["actual_quality"].isin(list(allowed_quality))
    )
    working["eligible_value"] = working["actual_use_pct"].where(eligible)

    rows = []
    for group_key, group in working.groupby(group_columns, sort=True):
        if not isinstance(group_key, tuple):
            group_key = (group_key,)
        row = dict(zip(group_columns, group_key))
        values = group["eligible_value"].dropna()
        n = len(values)

        row.update({
            "sample": sample_name,
            "candidate_n": len(group),
            "eligible_n": n,
            "excluded_n": len(group) - n,
            "eligible_pct": n / len(group) * 100,
            "published_zero_n": int(values.eq(0).sum()),
            "unweighted_mean_pct": values.mean(),
            "median_pct": values.median(),
            "segment_sd_pp": values.std(ddof=1),
            "min_pct": values.min(),
            "q1_pct": values.quantile(0.25) if n else np.nan,
            "q3_pct": values.quantile(0.75) if n else np.nan,
            "max_pct": values.max(),
            "dataset_status": "PROVISIONAL_NOT_ACCEPTED",
        })
        rows.append(row)

    return pd.DataFrame(rows)


def run_statistical_analysis(bundle, tables, validation):
    data, evidence = load_and_validate(bundle)

    results = {}
    for allowed, sample in [
        ("ABCD", "primary_AD"),
        ("ABCDE", "sensitivity_AE"),
    ]:
        for name, grouping in [
            ("year", ["Year"]),
            ("industry", ["Year", "NAICS", "original_industry"]),
            ("geography", ["Year", "GEO", "original_geography"]),
        ]:
            results[f"{name}_{sample}"] = summarize(
                data, grouping, allowed, sample
            )

    accounting = (
        data.groupby(
            ["Year", "actual_value_state", "actual_quality"],
            dropna=False,
        )
        .size()
        .rename("segment_year_n")
        .reset_index()
    )

    # Internal reconciliation across independently grouped outputs.
    for sample in ["primary_AD", "sensitivity_AE"]:
        annual = results[f"year_{sample}"].set_index("Year")["eligible_n"]
        for name in ["industry", "geography"]:
            totals = results[f"{name}_{sample}"].groupby("Year")[
                "eligible_n"
            ].sum()
            require(
                totals.eq(annual).all(),
                f"{name} eligibility totals do not reconcile.",
            )

    evidence["annual_samples"] = {
        sample: results[f"year_{sample}"][
            ["Year", "candidate_n", "eligible_n", "published_zero_n"]
        ].to_dict(orient="records")
        for sample in ["primary_AD", "sensitivity_AE"]
    }

    tables.mkdir(parents=True, exist_ok=True)
    validation.mkdir(parents=True, exist_ok=True)

    for name, frame in results.items():
        frame.to_csv(
            tables / f"provisional_descriptive_{name}.csv",
            index=False,
            encoding="utf-8-sig",
        )
    accounting.to_csv(
        tables / "provisional_statistical_value_accounting.csv",
        index=False,
        encoding="utf-8-sig",
    )

    validation_summary = pd.DataFrame([
        ("Panel size", f"{len(data)} segment-year records", "Passed"),
        ("Survey scope", "Q2 2024–2025 only", "Passed"),
        ("Candidate grid", "13 geographies × 16 industries × 2 years", "Passed"),
        ("Keys", "Complete grid; no missing or duplicate keys", "Passed"),
        ("Lineage matching", "All panel keys match lineage", "Passed"),
        ("Numeric estimates", "Finite and within 0–100 percent", "Passed"),
        ("Nonnumeric states", "No numerical estimates assigned", "Passed"),
        ("Quality flags", "Consistent with lineage status", "Passed"),
        ("Source metadata", "Table IDs, units, scalar and DGUID checks", "Passed"),
        ("Sample accounting", "Grouped counts reconcile to annual totals", "Passed"),
        ("Exact industry mapping", "Requires reviewed contract confirmation", "Pending"),
        ("Independent source verification", "Not performed by this module", "Not assessed"),
        ("Dataset freeze", "Provisional; not accepted or frozen", "Pending"),
    ], columns=["Validation check", "Result", "Status"])

    validation_summary.to_csv(
        tables / "provisional_validation_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )

    (validation / "statistical_panel_checks.json").write_text(
        json.dumps(evidence, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    print("Scoped panel and lineage checks passed.")
    for sample in ["primary_AD", "sensitivity_AE"]:
        print(f"\n{sample}")
        print(results[f"year_{sample}"][
            ["Year", "candidate_n", "eligible_n",
             "published_zero_n", "unweighted_mean_pct", "median_pct"]
        ].to_string(index=False))

    print(
        "\nExported six descriptive tables, one accounting table, "
        "and one validation JSON."
    )
    print(
        "Unweighted segment summaries are not official population rates. "
        "Annual samples differ; no matched-change or causal claim is made."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--bundle",
        type=Path,
        default=Path("data/interim/development_panel_provisional_v1"),
    )
    parser.add_argument(
        "--tables",
        type=Path,
        default=Path("outputs/tables"),
    )
    parser.add_argument(
        "--validation",
        type=Path,
        default=Path("outputs/validation"),
    )
    args = parser.parse_args()
    run_statistical_analysis(args.bundle, args.tables, args.validation)
