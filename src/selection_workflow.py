"""Week 1 descriptive diagnostics; no model fitting or temporal target loading.

Inputs remain in the original package. Only this isolated workspace receives
outputs. Local-package results remain provisional until Fernando's published
coverage and transition rules have been reconciled with the recorded versions.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

WORKSPACE = Path(__file__).resolve().parents[1]
CONFIG = json.loads((WORKSPACE / "src/config/us03_us04.json").read_text())
SOURCE = Path(os.environ.get("DAMO699_SOURCE_ARCHIVE", CONFIG["source_package"])).expanduser()
if not SOURCE.is_absolute():
    SOURCE = WORKSPACE / SOURCE
PRIMARY_QUALITY = set(CONFIG["primary_quality"])
KEYS = ["GEO", "NAICS"]
READ_LOG: list[dict] = []
# Explicit ownership prevents later team scripts from entering this audit scope.
SCOPED_SCRIPTS = ("build_notebook.py", "execute_notebook_inprocess.py",
    "measurement_workflow.py", "reconcile_handoff.py", "selection_workflow.py",
    "validate_deliverables.py", "test_integration_contract.py")


def read_columns(path: Path, columns: list[str]) -> pd.DataFrame:
    """Load an explicit projection rather than materializing forbidden fields.

    Parameters: path is a source CSV; columns is the approved field allowlist.
    Returns: a DataFrame containing exactly those columns.
    Assumptions: source headers are stable; identifiers must remain strings.
    Limitations: parser projection is a workflow control, not OS access isolation.
    """
    frame = pd.read_csv(path, usecols=columns, dtype={"NAICS": "string"},
                        keep_default_na=False)
    if set(frame.columns) != set(columns):
        raise ValueError(f"Unexpected projection: {path.name}")
    READ_LOG.append({"file": "SOURCE_ARCHIVE_NOT_INCLUDED/" + path.relative_to(SOURCE).as_posix(), "columns": columns,
                     "operation": "explicit usecols projection"})
    return frame


def validate_keys(frame: pd.DataFrame, keys: list[str], name: str) -> None:
    """Reject ambiguous joins before aggregating counts.

    Parameters: frame is the input; keys define its unit; name labels failures.
    Returns: None; raises ValueError for blank or duplicate keys.
    Assumptions: one record represents one declared aggregate unit.
    Limitations: unique codes do not prove equivalent source populations.
    """
    if frame[keys].isna().any().any() or frame[keys].astype(str).apply(lambda column: column.str.strip().eq("")).any().any():
        raise ValueError(f"Blank identifier in {name}")
    if frame.duplicated(keys).any():
        raise ValueError(f"Duplicate key in {name}")


def as_boolean(series: pd.Series) -> pd.Series:
    """Parse eligibility flags without treating a nonempty 'False' as True.

    Parameters: series contains exported true/false flags.
    Returns: a Boolean Series with identical index.
    Assumptions: only explicit true/false representations are valid.
    Limitations: missing flags are errors, not inferred ineligible observations.
    """
    normalized = series.astype(str).str.lower()
    if not normalized.isin(["true", "false"]).all():
        raise ValueError("Eligibility flag contains an unknown value")
    return normalized.eq("true")


def load_inputs() -> dict[str, pd.DataFrame]:
    """Read permitted inputs without loading any 2026 outcome-value column.

    Parameters: none; paths and allowlists are in src/config/us03_us04.json.
    Returns: development values, test metadata, panel metadata and source labels.
    Assumptions: the development-only file contains target year 2025 exclusively.
    Limitations: shared-source reconciliation is pending; never use combined
    candidate-pair or master-panel outcome values in this workflow.
    """
    READ_LOG.clear()
    clean = SOURCE / "data_cleaned"
    development = read_columns(clean / "predictive_development_2024_2025.csv",
                               CONFIG["development_allowlist"])
    if not development["target_year"].eq(2025).all():
        raise ValueError("Development-only file has an unexpected target year")
    # This projection omits target_actual and all numeric lag predictors in 2026.
    test_metadata = read_columns(clean / "predictive_temporal_test_2025_2026.csv",
                                 CONFIG["test_metadata_allowlist"])
    panel_metadata = read_columns(clean / "master_segment_year_panel.csv",
                                  CONFIG["panel_metadata_allowlist"])
    for name, frame in [("development", development), ("test_metadata", test_metadata)]:
        validate_keys(frame, ["target_year"] + KEYS, name)
        for flag in ["core_numeric", "core_AD"]:
            frame[flag] = as_boolean(frame[flag])
        if not (frame.predictor_year == frame.target_year - 1).all():
            raise ValueError(f"Invalid temporal lag: {name}")
    if not test_metadata.target_year.eq(2026).all():
        raise ValueError("Test metadata has an unexpected year")
    validate_keys(panel_metadata, ["Year"] + KEYS, "panel metadata")
    # Metadata supplies industry labels without reading additional survey values.
    metadata = SOURCE / "data_raw/33100825_MetaData.csv"
    rows = list(csv.reader(metadata.open(encoding="utf-8-sig")))
    industries = {}
    for row in rows:
        if len(row) > 2 and row[0] == "2" and row[2].startswith("["):
            industries[row[2].strip("[]")] = row[1]
    return {"development": development, "test_metadata": test_metadata,
            "panel_metadata": panel_metadata, "industry_labels": industries}


def classify_pairs(frame: pd.DataFrame, recompute: bool) -> pd.DataFrame:
    """Create exclusive exclusion categories while retaining original flags.

    Parameters: frame is a transition; recompute allows development-value checks.
    Returns: keys, flags, quality, classification, and permitted development values.
    Assumptions: nonnumeric exclusion takes priority over numeric E/other quality.
    Limitations: test numeric availability is inherited, not independently inferred
    from outcomes. Quality flags may overlap; exclusive categories are descriptive.
    """
    result = frame.copy()
    if recompute:
        for column in ["target_actual", "lag_actual"]:
            # Empty strings remain missing; numeric zero remains a valid value.
            result[column] = pd.to_numeric(result[column], errors="raise")
        numeric = result[["target_actual", "lag_actual"]].notna().all(axis=1)
        eligible = numeric & result.target_quality.isin(PRIMARY_QUALITY) & result.lag_actual_quality.isin(PRIMARY_QUALITY)
        if not numeric.equals(result.core_numeric) or not eligible.equals(result.core_AD):
            raise ValueError("Development flags disagree with documented Core rules")
        for value, quality in [("target_actual", "target_quality"), ("lag_actual", "lag_actual_quality")]:
            observed = result[value].dropna()
            if not observed.between(0, 100).all():
                raise ValueError("Development percentages outside 0-100")
            if result.loc[result[quality].isin(["F", "x", "..", "..."]), value].notna().any():
                raise ValueError("Nonpublishable development value unexpectedly numeric")
    if (result.core_AD & ~result.core_numeric).any():
        raise ValueError("A-D eligible flag without numeric pair")
    if (result.core_AD & ~(result.target_quality.isin(PRIMARY_QUALITY) & result.lag_actual_quality.isin(PRIMARY_QUALITY))).any():
        raise ValueError("A-D eligible flag with incompatible quality")
    # Equality also catches false-negative eligibility flags. This uses only
    # numeric-availability metadata and quality, never held-out rate values.
    expected_ad = result.core_numeric & result.target_quality.isin(PRIMARY_QUALITY) & result.lag_actual_quality.isin(PRIMARY_QUALITY)
    if not expected_ad.equals(result.core_AD):
        raise ValueError("Core A-D flags disagree with numeric/quality metadata")
    known_quality = set("ABCDEF") | {"x", "..", "..."}
    if not result[["target_quality", "lag_actual_quality"]].isin(known_quality).all().all():
        raise ValueError("Unknown source quality code")
    unavailable = result[["target_quality", "lag_actual_quality"]].isin({"F", "x", "..", "..."}).any(axis=1)
    if (result.core_numeric & unavailable).any():
        raise ValueError("Numeric availability conflicts with nonpublishable status")
    has_e = result[["target_quality", "lag_actual_quality"]].eq("E").any(axis=1)
    result["selection_category"] = np.select(
        [result.core_AD, ~result.core_numeric, has_e],
        ["Retained A-D", "Excluded: nonnumeric", "Excluded: numeric E"],
        default="Excluded: other quality")
    # These reason flags are intentionally nonexclusive; never add them as a total.
    for status, label in [("F", "has_F"), ("x", "has_x"), ("..", "has_unavailable"), ("...", "has_not_applicable")]:
        result[label] = result[["target_quality", "lag_actual_quality"]].eq(status).any(axis=1)
    result["has_E"] = has_e
    return result


def summarize_groups(pairs: pd.DataFrame, group: str) -> pd.DataFrame:
    """Calculate unweighted domain-retention rates with explicit denominators.

    Parameters: pairs contains transition metadata; group is GEO or NAICS.
    Returns: counts and percent retained for each transition/group.
    Assumptions: each unique domain is one candidate pair, not one business.
    Limitations: rates measure analytical coverage, not population adoption.
    """
    summary = pairs.groupby(["target_year", group], dropna=False).agg(
        candidate_pairs=("core_AD", "size"), retained_pairs=("core_AD", "sum"),
        numeric_pairs=("core_numeric", "sum"))
    summary["excluded_pairs"] = summary.candidate_pairs - summary.retained_pairs
    summary["retained_percent"] = 100 * summary.retained_pairs / summary.candidate_pairs
    summary["excluded_percent"] = 100 - summary.retained_percent
    return summary.reset_index()


def build_diagnostics(inputs: dict) -> dict:
    """Compute descriptive selection diagnostics within the authorized boundary.

    Parameters: inputs is the explicit-projection output of load_inputs.
    Returns: tables, safe pair-level metadata, and an auditable check summary.
    Assumptions: local rules are unchanged from the documented proposal package.
    Limitations: results remain provisional; no causal or survey-inference tests.
    """
    development = classify_pairs(inputs["development"], recompute=True)
    test = classify_pairs(inputs["test_metadata"], recompute=False)
    # Exported combined metadata contains no target or lagged numeric outcomes.
    safe_columns = CONFIG["test_metadata_allowlist"] + ["selection_category", "has_F", "has_x", "has_unavailable", "has_not_applicable", "has_E"]
    pairs = pd.concat([development[safe_columns], test[safe_columns]], ignore_index=True)
    counts = pairs.groupby("target_year").agg(candidate_pairs=("core_AD", "size"),
        retained_pairs=("core_AD", "sum"), numeric_pairs=("core_numeric", "sum"))
    counts["excluded_pairs"] = counts.candidate_pairs - counts.retained_pairs
    counts["retained_percent"] = 100 * counts.retained_pairs / counts.candidate_pairs
    exclusive = pairs.groupby(["target_year", "selection_category"]).size().reset_index(name="pairs")
    reasons = pairs.groupby("target_year")[["has_F", "has_x", "has_unavailable", "has_not_applicable", "has_E"]].sum().reset_index()
    quality = inputs["panel_metadata"].groupby(["Year", "actual_quality"], dropna=False).size().reset_index(name="candidate_cells")
    # Observable excluded development outcomes can be described. Unknown outcomes
    # are separately counted and never filled, predicted, or reconstructed.
    development["selection_group"] = np.where(development.core_AD, "Retained", "Excluded")
    observed = development.groupby("selection_group").agg(
        candidate_pairs=("target_actual", "size"), observable_2025_outcomes=("target_actual", "count"),
        mean_observed_2025_percent=("target_actual", "mean"),
        median_observed_2025_percent=("target_actual", "median"))
    observed["unobservable_2025_outcomes"] = observed.candidate_pairs - observed.observable_2025_outcomes
    checks = {
        "panel_rows": len(inputs["panel_metadata"]),
        "geographies": inputs["panel_metadata"].GEO.nunique(),
        "industries": inputs["panel_metadata"].NAICS.nunique(),
        "candidate_transition_rows": len(pairs),
        "per_transition_counts": counts.reset_index().to_dict("records"),
        "test_numeric_availability": "Inherited core_numeric flag; outcome values not loaded",
        "test_target_value_columns_loaded": [],
        "test_flags_independently_recomputed_from_values": False,
        "development_flags_independently_recomputed": True,
        "independent_reviewer_approval": False,
        "publication_status": "Local only",
        "source_status": CONFIG["source_status"],
    }
    # Counts are reconciliation references: a disagreement is surfaced, not fixed.
    references = {2025: 156, 2026: 146}
    checks["count_reconciliation"] = [{"year": int(year), "reference": references[int(year)],
        "observed": int(row.retained_pairs), "matches": int(row.retained_pairs) == references[int(year)]}
        for year, row in counts.iterrows()]
    checks["structural_checks_pass"] = (len(inputs["panel_metadata"]) == 624 and len(pairs) == 416
        and pairs.groupby("target_year").size().eq(208).all()
        and inputs["panel_metadata"].GEO.nunique() == 13
        and inputs["panel_metadata"].NAICS.nunique() == 16)
    if not checks["structural_checks_pass"]:
        raise ValueError("Candidate universe differs from the documented protocol")
    return {"pairs": pairs, "counts": counts.reset_index(), "exclusive": exclusive,
        "reasons": reasons, "quality": quality, "observed": observed.reset_index(),
        "geography": summarize_groups(pairs, "GEO"), "industry": summarize_groups(pairs, "NAICS"),
        "checks": checks, "industry_labels": inputs["industry_labels"]}


def plot_composition(summary: pd.DataFrame, group: str, labels: dict, destination: Path) -> None:
    """Plot comparable coverage panels with counts and denominators.

    Parameters: summary holds group counts; labels maps NAICS; destination is PNG.
    Returns: None; saves PNG and SVG in the isolated output directory.
    Assumptions: chronological panels use the same group order and 0-100 scale.
    Limitations: 2026 panels show eligibility metadata, never adoption outcomes.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import textwrap

    # Stable SVG IDs and removed date metadata make repeat rendering testable.
    matplotlib.rcParams["svg.hashsalt"] = "Carlos-W1-selection-v2"
    groups = sorted(summary[group].unique())
    fig, axes = plt.subplots(1, 2, figsize=(16, max(7, len(groups) * .52)), sharey=True)
    for axis, year in zip(axes, [2025, 2026]):
        table = summary[summary.target_year.eq(year)].set_index(group).reindex(groups)
        y = np.arange(len(groups))
        axis.barh(y, table.retained_percent, color="#23688a", label="Retained A-D")
        axis.barh(y, table.excluded_percent, left=table.retained_percent, color="#d8dfe5", label="Excluded")
        for position, (_, row) in enumerate(table.iterrows()):
            axis.text(101, position, f"{int(row.retained_pairs)}/{int(row.candidate_pairs)}", va="center", fontsize=9)
        axis.set_xlim(0, 116)
        axis.set_xticks([0, 25, 50, 75, 100])
        axis.set_xlabel("Candidate domain pairs retained / excluded (%)")
        axis.set_title("2024 to 2025 development" if year == 2025 else "2025 to 2026 eligibility metadata only")
        axis.spines[["top", "right"]].set_visible(False)
    names = ["\n".join(textwrap.wrap(labels.get(g, g), 42)) for g in groups]
    axes[0].set_yticks(np.arange(len(groups)), names)
    axes[0].invert_yaxis()
    axes[0].legend(loc="lower left", bbox_to_anchor=(0, -.17), ncol=2, frameon=False)
    title = "Geographic" if group == "GEO" else "Industry"
    fig.suptitle(f"{title} coverage after Core A-D selection", fontsize=17, y=.99)
    fig.text(.02, .015,
        "Note. Labels show retained/candidate pairs. Equal domain counts are not business counts or survey weights.\n"
        "Source: local proposal-stage package; provisional pending Fernando's published handoff. No 2026 outcome values loaded.", fontsize=10)
    fig.tight_layout(rect=(0, .09, 1, .96))
    destination.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destination, dpi=180, bbox_inches="tight")
    fig.savefig(destination.with_suffix(".svg"), bbox_inches="tight", metadata={"Date": None})
    # Strip XML indentation tails so generated SVGs pass normal Git whitespace checks.
    # This changes formatting only; path coordinates, labels and styles are retained.
    svg_path = destination.with_suffix(".svg")
    svg_path.write_text("\n".join(line.rstrip() for line in svg_path.read_text().splitlines()) + "\n")
    plt.close(fig)


def execute_workflow() -> dict:
    """Run diagnostics and save reproducibility evidence only inside workspace.

    Parameters: none; uses versioned local configuration.
    Returns: diagnostics for transparent notebook inspection.
    Assumptions: no source changes during execution.
    Limitations: no approval/publication is implied; test numeric flags are inherited.
    """
    result = build_diagnostics(load_inputs())
    tables = WORKSPACE / "outputs/tables"
    tables.mkdir(parents=True, exist_ok=True)
    for name in ["pairs", "counts", "exclusive", "reasons", "quality", "observed", "geography", "industry"]:
        result[name].to_csv(tables / f"selection_{name}.csv", index=False)
    figures = WORKSPACE / "outputs/figures"
    plot_composition(result["geography"], "GEO", {}, figures / "geographic_selection.png")
    plot_composition(result["industry"], "NAICS", result["industry_labels"], figures / "industry_selection.png")
    evidence = {"checks": result["checks"], "read_operations": READ_LOG,
        "environment": {p: importlib.metadata.version(p) for p in ["pandas", "numpy", "matplotlib"]}}
    (WORKSPACE / "outputs/validation/us03_us04/selection_validation.json").write_text(json.dumps(evidence, indent=2, default=str))
    return result


if __name__ == "__main__":
    results = execute_workflow()
    print(results["counts"].to_string(index=False))
    print("Local provisional diagnostics completed. No model training or 2026 target values loaded.")
