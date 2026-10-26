"""Development-only descriptive analysis for Group 3 W2-03 and W2-04.

Only the explicit 2024-to-2025 development export and two label metadata files
are parsed. No model is fitted. Outputs summarize aggregate domains, not firms.
"""

from __future__ import annotations
import csv
import hashlib
import json
import os
from pathlib import Path
import textwrap
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from selection_workflow import as_boolean, classify_pairs, validate_keys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(
    os.environ.get("DAMO699_SOURCE_ARCHIVE", "SOURCE_ARCHIVE_NOT_INCLUDED")
).expanduser()
DEVELOPMENT = "data_cleaned/predictive_development_2024_2025.csv"
# This independent allowlist cannot be widened by changing Week 1 configuration.
COLUMNS = (
    "target_year",
    "GEO",
    "NAICS",
    "segment_id",
    "predictor_year",
    "target_actual",
    "lag_actual",
    "target_quality",
    "lag_actual_quality",
    "core_numeric",
    "core_AD",
)
REGIMES = {"A-C": set("ABC"), "A-D": set("ABCD"), "A-E": set("ABCDE")}
QUALITY = tuple("ABCDEF") + ("x", "..", "...")
READ_LOG = []
plt.rcParams.update({"font.size": 9, "svg.hashsalt": "damo-week2"})


def sha(path):
    """Fingerprint bytes without parsing source values."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_development(relative=DEVELOPMENT, columns=COLUMNS):
    """Reject an alternative path or projection before the CSV parser runs.

    This application guard is not an operating-system isolation guarantee.
    The approved file is checked against the frozen Week 1 byte fingerprint.
    """
    if relative != DEVELOPMENT or tuple(columns) != COLUMNS:
        raise ValueError("Only the fixed development file and projection are allowed")
    path = SOURCE / relative
    baseline = pd.read_csv(ROOT / "outputs/validation/us03_us04/input_fingerprints.csv")
    expected = baseline.loc[
        baseline.source_path.eq("SOURCE_ARCHIVE_NOT_INCLUDED/" + relative), "sha256"
    ].item()
    if sha(path) != expected:
        raise ValueError(
            "Development input changed; reconciliation required before analysis"
        )
    frame = pd.read_csv(
        path, usecols=list(COLUMNS), keep_default_na=False, dtype={"NAICS": "string"}
    )
    READ_LOG.append({"path": relative, "columns": list(COLUMNS), "sha256": expected})
    return validate_development(frame)


def validate_development(frame):
    """Verify temporal scope, complete grid, flags and publishability of values."""
    frame = frame.copy()
    if not frame.target_year.eq(2025).all() or not frame.predictor_year.eq(2024).all():
        raise ValueError("Only predictor 2024 and target 2025 are permitted")
    validate_keys(frame, ["GEO", "NAICS"], "development")
    validate_keys(frame, ["segment_id"], "segment identifiers")
    if len(frame) != 208 or frame.GEO.nunique() != 13 or frame.NAICS.nunique() != 16:
        raise ValueError("Expected 13 geographies by 16 industries")
    if (
        not frame.groupby("GEO").size().eq(16).all()
        or not frame.groupby("NAICS").size().eq(13).all()
    ):
        raise ValueError("Incomplete candidate grid")
    for flag in ("core_numeric", "core_AD"):
        frame[flag] = as_boolean(frame[flag])
    return classify_pairs(frame, recompute=True)


def labels():
    """Require the same NAICS labels in the two archived Q2 metadata sources."""
    mappings = []
    for product in ("33100825", "33101004"):
        relative = f"data_raw/{product}_MetaData.csv"
        path = SOURCE / relative
        with path.open(encoding="utf-8-sig") as handle:
            mapping = {
                r[2].strip("[]"): r[1]
                for r in csv.reader(handle)
                if len(r) > 2 and r[0] == "2" and r[2].startswith("[")
            }
        mappings.append(mapping)
        READ_LOG.append(
            {
                "path": relative,
                "operation": "industry label metadata only",
                "sha256": sha(path),
            }
        )
    if mappings[0] != mappings[1]:
        raise ValueError(
            "Industry coding/labels differ; explicit reconciliation required"
        )
    return mappings[0]


def describe(values):
    """Describe available domain estimates without inventing survey weights."""
    x = values.dropna()
    return {
        "observed_n": len(x),
        "mean_pct": x.mean(),
        "median_pct": x.median(),
        "q25_pct": x.quantile(0.25),
        "q75_pct": x.quantile(0.75),
        "min_pct": x.min(),
        "max_pct": x.max(),
    }


def regime_mask(frame, regime):
    """Require two numeric rates and both cycle quality codes within a regime."""
    codes = REGIMES[regime]
    return (
        frame.core_numeric
        & frame.target_quality.isin(codes)
        & frame.lag_actual_quality.isin(codes)
    )


def industry_tables(frame, names):
    """Keep cross-sectional valid-cell summaries separate from matched changes."""
    annual, matched = [], []
    for code, group in frame.groupby("NAICS", sort=True):
        if code not in names:
            raise ValueError(f"Unknown industry code {code}")
        for year, value, quality in (
            (2024, "lag_actual", "lag_actual_quality"),
            (2025, "target_actual", "target_quality"),
        ):
            valid = group[value].notna() & group[quality].isin(REGIMES["A-D"])
            row = {
                "NAICS": code,
                "industry": names[code],
                "year": year,
                "candidate_domains": len(group),
                "numeric_n": int(group[value].notna().sum()),
                "AD_n": int(valid.sum()),
                "E_n": int(group[quality].eq("E").sum()),
                "unknown_n": int(group[value].isna().sum()),
                **describe(group.loc[valid, value]),
            }
            row.update(
                {f"quality_{q}_n": int(group[quality].eq(q).sum()) for q in QUALITY}
            )
            annual.append(row)
        selected = group.loc[regime_mask(group, "A-D")]
        changes = selected.target_actual - selected.lag_actual
        matched.append(
            {
                "NAICS": code,
                "industry": names[code],
                "candidate_pairs": len(group),
                "matched_AD_n": len(selected),
                "retention_pct": 100 * len(selected) / len(group),
                "mean_2024_pct": selected.lag_actual.mean(),
                "mean_2025_pct": selected.target_actual.mean(),
                "median_2024_pct": selected.lag_actual.median(),
                "median_2025_pct": selected.target_actual.median(),
                "mean_change_pp": changes.mean(),
                "median_change_pp": changes.median(),
            }
        )
    return pd.DataFrame(annual), pd.DataFrame(matched)


def total_variation(selected_share, candidate_share):
    """Return descriptive composition distance, not population selection bias."""
    return float(
        0.5 * np.abs(np.asarray(selected_share) - np.asarray(candidate_share)).sum()
    )


def sensitivity_tables(frame, names):
    """Compare predeclared quality regimes using only observed 2024/2025 rates."""
    regimes, observed, composition, distances, quality_rows = [], [], [], [], []
    for regime in REGIMES:
        mask = regime_mask(frame, regime)
        subset = frame.loc[mask]
        regimes.append(
            {
                "regime": regime,
                "candidate_pairs": len(frame),
                "retained_n": len(subset),
                "excluded_n": int((~mask).sum()),
                "retention_pct": 100 * mask.mean(),
                "mean_2024_pct": subset.lag_actual.mean(),
                "mean_change_pp": (subset.target_actual - subset.lag_actual).mean(),
                **describe(subset.target_actual),
            }
        )
        for retained, label in ((True, "Retained"), (False, "Excluded")):
            group = frame.loc[mask if retained else ~mask]
            observed.append(
                {
                    "regime": regime,
                    "group": label,
                    "group_n": len(group),
                    "unknown_2025_n": int(group.target_actual.isna().sum()),
                    **describe(group.target_actual),
                }
            )
            for q in QUALITY:
                quality_rows.append(
                    {
                        "regime": regime,
                        "group": label,
                        "target_quality": q,
                        "domains_n": int(group.target_quality.eq(q).sum()),
                        "observed_2025_n": int(
                            (
                                group.target_quality.eq(q) & group.target_actual.notna()
                            ).sum()
                        ),
                    }
                )
        for dimension, denominator in (("GEO", 16), ("NAICS", 13)):
            counts = frame.groupby(dimension).size()
            kept = subset.groupby(dimension).size().reindex(counts.index, fill_value=0)
            selected_share, candidate_share = kept / len(subset), counts / len(frame)
            for key in counts.index:
                composition.append(
                    {
                        "regime": regime,
                        "dimension": dimension,
                        "code": key,
                        "label": names[key] if dimension == "NAICS" else key,
                        "candidate_n": int(counts[key]),
                        "expected_candidate_n": denominator,
                        "retained_n": int(kept[key]),
                        "retention_pct": 100 * kept[key] / counts[key],
                        "candidate_share": candidate_share[key],
                        "selected_share": selected_share[key],
                        "representation_ratio": selected_share[key]
                        / candidate_share[key],
                    }
                )
            distances.append(
                {
                    "regime": regime,
                    "dimension": dimension,
                    "total_variation": total_variation(selected_share, candidate_share),
                }
            )
    return [
        pd.DataFrame(x)
        for x in (regimes, observed, quality_rows, composition, distances)
    ]


def save_figure(fig, name):
    """Write deterministic PNG/SVG figures with no run timestamp in metadata."""
    folder = ROOT / "outputs/figures"
    fig.savefig(folder / f"{name}.png", dpi=170, facecolor="white")
    fig.savefig(folder / f"{name}.svg", metadata={"Date": None}, facecolor="white")
    plt.close(fig)


def industry_figure(annual, matched):
    """Show matched-domain rates alongside cycle-specific coverage exclusions."""
    data = matched.sort_values("mean_2025_pct", na_position="first").reset_index(
        drop=True
    )
    y = np.arange(len(data))
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(15, 11), gridspec_kw={"width_ratios": [1.35, 1]}
    )
    for i, row in data.iterrows():
        left.plot(
            [row.mean_2024_pct, row.mean_2025_pct], [i, i], color="#b0b0b0", zorder=1
        )
    left.scatter(data.mean_2024_pct, y, color="#306998", label="2024", zorder=2)
    left.scatter(
        data.mean_2025_pct, y, color="#b45617", marker="D", label="2025", zorder=2
    )
    left.set_yticks(
        y,
        [
            "\n".join(
                textwrap.wrap(f"{r.industry} [{r.NAICS}] (n={r.matched_AD_n}/13)", 44)
            )
            for r in data.itertuples()
        ],
    )
    left.set_xlabel("Unweighted mean Q2 actual-use estimate (%)")
    left.set_title("A. Same domains, A–D quality in both cycles")
    left.set_xlim(left=0)
    left.legend(loc="lower right")
    left.grid(axis="x", alpha=0.2)
    for offset, year in ((-0.16, 2024), (0.16, 2025)):
        rows = annual.loc[annual.year.eq(year)].set_index("NAICS").loc[data.NAICS]
        bottom = np.zeros(len(rows))
        for column, color, label in (
            ("AD_n", "#306998", "A–D"),
            ("E_n", "#e9ad42", "E: caution"),
            ("unknown_n", "#cccccc", "Unavailable / suppressed"),
        ):
            right.barh(
                y + offset,
                rows[column],
                left=bottom,
                height=0.29,
                color=color,
                label=label if year == 2024 else None,
                hatch="//" if column == "E_n" else None,
            )
            bottom += rows[column].to_numpy()
    right.set_yticks(
        [v for i in y for v in (i - 0.16, i + 0.16)],
        ["2024", "2025"] * len(y),
        fontsize=7,
    )
    right.set_xlim(0, 13)
    right.set_xticks([0, 4, 8, 13])
    right.set_xlabel("Geographical domains per industry (13 candidates)")
    right.set_title("B. Cycle-specific coverage (E hatched)")
    right.legend(loc="upper center", bbox_to_anchor=(0.5, -0.055), ncol=3, fontsize=8)
    fig.suptitle(
        "Industry differences in observed AI use, 2024–2025\nProvisional local archive; domain averages are not national industry rates",
        fontsize=14,
    )
    fig.text(
        0.02,
        0.015,
        "Q2 actual use over the previous 12 months. Panel A retains the same domains in both cycles; Panel B uses each cycle separately.\nNo survey weights, firm counts, confidence intervals, causal effects or held-out outcomes are estimated.",
        fontsize=9,
    )
    fig.tight_layout(rect=[0, 0.10, 1, 0.94])
    save_figure(fig, "industry_eda")


def sensitivity_figure(regimes, composition):
    """Display sample retention and geographical composition without outcomes."""
    fig, axes = plt.subplots(
        1, 2, figsize=(13, 5.5), gridspec_kw={"width_ratios": [0.8, 1.6]}
    )
    axes[0].bar(
        regimes.regime, regimes.retained_n, color=["#84a9c7", "#306998", "#e9ad42"]
    )
    for i, row in regimes.iterrows():
        axes[0].text(
            i,
            row.retained_n + 2,
            f"{row.retained_n}/208\n({row.retention_pct:.1f}%)",
            ha="center",
        )
    axes[0].set_ylim(0, 225)
    axes[0].set_ylabel("Retained matched domains")
    axes[0].set_xlabel("Quality required in both cycles")
    geo = composition.loc[
        composition.dimension.eq("GEO") & composition.regime.eq("A-D")
    ].sort_values("retention_pct")
    axes[1].barh(geo.label, geo.retention_pct, color="#306998")
    axes[1].set_xlim(0, 105)
    axes[1].set_xlabel("Primary A–D retention (%) of 16 candidate industries")
    fig.suptitle(
        "Selection sensitivity: predeclared quality rules and geographical coverage\nA–C stricter; A–D primary; A–E caution sensitivity — provisional"
    )
    fig.text(
        0.02,
        0.015,
        "Counts represent aggregate GEO × industry domains, not businesses. Inclusion of E does not improve source precision.\nRepresentation describes the candidate grid; it does not establish population representativeness or selection bias.",
        fontsize=9,
    )
    fig.tight_layout(rect=[0, 0.09, 1, 0.91])
    save_figure(fig, "selection_sensitivity")


def run(export_legacy=True):
    """Compute permitted development tables and optionally preserve legacy exports.

    Both-year numeric/quality eligibility is unchanged. Set export_legacy=False
    when the notebook uses the portable visualization workflow instead.
    """
    READ_LOG.clear()
    frame, names = read_development(), labels()
    annual, matched = industry_tables(frame, names)
    regimes, observed, quality, composition, distances = sensitivity_tables(
        frame, names
    )
    tables = dict(
        industry_eda_summary=annual,
        industry_eda_matched=matched,
        selection_sensitivity_regimes=regimes,
        selection_sensitivity_observed=observed,
        selection_sensitivity_quality=quality,
        selection_sensitivity_composition=composition,
        selection_sensitivity_distances=distances,
    )
    for name, table in tables.items():
        table.to_csv(
            ROOT / "outputs/tables" / f"{name}.csv", index=False, float_format="%.10f"
        )
    if export_legacy:
        industry_figure(annual, matched)
        sensitivity_figure(regimes, composition)
    (ROOT / "outputs/validation/week2/input_provenance.json").write_text(
        json.dumps(
            {
                "parsed_inputs": READ_LOG,
                "provisional": True,
                "models_fitted": False,
                "held_out_files_parsed": False,
                "unit": "unweighted GEO x NAICS domain",
                "temporal_scope": [2024, 2025],
            },
            indent=2,
        )
        + "\n"
    )
    return tables


if __name__ == "__main__":
    results = run()
    print(results["selection_sensitivity_regimes"].to_string(index=False))
