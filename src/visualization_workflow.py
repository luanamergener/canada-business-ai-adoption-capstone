"""Rebuild four capstone graphics from validated data, preserving all originals.

Purpose: compare analytical questions and implement report/slide designs.
Inputs: frozen derived W1/W2 tables, metadata-only eligibility and the fixed
2024/2025 development export through its previously validated loader.
Outputs: six PNG/SVG pairs, plotted-value traceability and validation records.
Run: set DAMO699_SOURCE_ARCHIVE and run python src/redesign_figures.py.
Use --review-root to locate an equivalent validated repository checkout.
No model fitting, temporal outcome loading or shared-file mutation occurs.
"""

from __future__ import annotations
import argparse
import hashlib
from decimal import Decimal, ROUND_HALF_UP
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import textwrap
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.text import Text

ROOT = Path(__file__).resolve().parents[1]
COLORS = {
    "ink": "#172B3A",
    "blue": "#206095",
    "amber": "#A65A00",
    "amber_light": "#E7C179",
    "muted": "#5B6770",
    "grid": "#DEE5EB",
    "excluded": "#DDE4EA",
    "white": "#FFFFFF",
}
DISPLAY = {
    "11": "Agriculture, forestry, fishing & hunting [11]",
    "21": "Mining, quarrying & oil/gas extraction [21]",
    "23": "Construction [23]",
    "31-33": "Manufacturing [31–33]",
    "41": "Wholesale trade [41]",
    "44-45": "Retail trade [44–45]",
    "48-49": "Transportation & warehousing [48–49]",
    "51": "Information & cultural industries [51]",
    "52": "Finance & insurance [52]",
    "53": "Real estate, rental & leasing [53]",
    "54": "Professional, scientific & technical services [54]",
    "56": "Administrative/support & waste management [56]",
    "62": "Health care & social assistance [62]",
    "71": "Arts, entertainment & recreation [71]",
    "72": "Accommodation & food services [72]",
    "81": "Other services, except public administration [81]",
}
PLOT_LOG, FIGURE_LOG = [], []


def sha(path):
    """Return a byte fingerprint; this does not interpret dataset values."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_inputs(repo):
    """Verify frozen inputs and independently reconcile every plotted statistic.

    Parameters: repo is a validated checkout containing the inherited W1 base.
    Returns: validated derived tables and a numerical-check record.
    Temporal rows are read only from a metadata-only derived projection; the
    original temporal-test and combined-panel outcome files are never opened.
    """
    manifest = json.loads((ROOT / "outputs/validation/visualization/input_manifest.json").read_text())
    for item in manifest["files"]:
        if sha(repo / item["path"]) != item["sha256"]:
            raise ValueError(f'Frozen input changed; review required: {item["path"]}')
    sys.path.insert(0, str(repo / "src"))
    import week2_workflow as w
    from selection_workflow import summarize_groups

    if not os.environ.get("DAMO699_SOURCE_ARCHIVE"):
        raise ValueError("Set the authorized source archive environment variable")
    # This loader independently guards filename, columns, years, keys and hash.
    development = w.read_development()
    names = w.labels()
    annual, matched = w.industry_tables(development, names)
    regimes, observed, quality, composition, distances = w.sensitivity_tables(
        development, names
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
    for name, calculated in tables.items():
        stored = pd.read_csv(
            repo / f"outputs/tables/{name}.csv",
            dtype={"NAICS": "string", "code": "string"},
        )
        pd.testing.assert_frame_equal(
            calculated, stored, check_dtype=False, atol=1e-8, rtol=1e-9
        )
    columns = [
        "target_year",
        "predictor_year",
        "GEO",
        "NAICS",
        "target_quality",
        "lag_actual_quality",
        "core_numeric",
        "core_AD",
    ]
    pairs = pd.read_csv(
        repo / "outputs/tables/selection_pairs.csv",
        usecols=columns,
        dtype={"NAICS": "string"},
        keep_default_na=False,
    )
    if set(pairs.target_year) != {2025, 2026} or len(pairs) != 416:
        raise ValueError("Unexpected metadata-only transition scope")
    w.validate_keys(
        pairs, ["target_year", "GEO", "NAICS"], "inherited eligibility metadata"
    )
    for col in ("core_numeric", "core_AD"):
        pairs[col] = w.as_boolean(pairs[col])
    if not pairs.predictor_year.eq(pairs.target_year - 1).all():
        raise ValueError("Invalid metadata lag")
    w.classify_pairs(pairs, recompute=False)
    # Reconcile development flags at key level; no temporal values are needed.
    keys = ["GEO", "NAICS"]
    check = pairs.loc[pairs.target_year.eq(2025)].set_index(keys).sort_index()
    actual = development.set_index(keys).sort_index()
    for col in ("core_AD", "core_numeric", "target_quality", "lag_actual_quality"):
        pd.testing.assert_series_equal(
            check[col], actual[col], check_names=False, check_dtype=False
        )
    for dimension, file in (
        ("GEO", "selection_geography"),
        ("NAICS", "selection_industry"),
    ):
        calculated = summarize_groups(pairs, dimension)
        stored = pd.read_csv(
            repo / f"outputs/tables/{file}.csv", dtype={"NAICS": "string"}
        )
        pd.testing.assert_frame_equal(
            calculated, stored, check_dtype=False, atol=1e-8, rtol=1e-9
        )
        tables[file] = calculated
    if not tables["selection_geography"].candidate_pairs.eq(16).all():
        raise ValueError("Geography denominator changed")
    if not tables["selection_industry"].candidate_pairs.eq(13).all():
        raise ValueError("Industry denominator changed")
    if not pairs.groupby("target_year").size().eq(208).all():
        raise ValueError("Candidate universe changed")
    unknown = int(
        observed.set_index(["regime", "group"]).loc[
            ("A-D", "Excluded"), "unknown_2025_n"
        ]
    )
    if unknown != 9:
        raise ValueError("Unknown-outcome reference changed")
    labels = pd.DataFrame(
        [
            {"NAICS": code, "source_label": names[code], "display_label": DISPLAY[code]}
            for code in sorted(DISPLAY)
        ]
    )
    labels.to_csv(ROOT / "outputs/tables/visualization_industry_labels.csv", index=False)
    checks = {
        "frozen_inputs_verified": len(manifest["files"]),
        "recomputed_W2_tables": 7,
        "reconciled_W1_group_tables": 2,
        "development_flags_reconciled_by_key": True,
        "development_candidates": len(development),
        "primary_retained": int(development.core_AD.sum()),
        "unknown_2025_excluded_outcomes": unknown,
        "temporal_source": "Inherited eligibility metadata only; availability not recomputed from outcomes",
        "temporal_numeric_outcome_files_opened": False,
        "models_fitted": False,
        "permitted_source_reads": w.READ_LOG,
        "local_table_reads": {
            "metadata_pairs_columns": columns,
            "W2_summary_tables": list(tables.keys()),
        },
    }
    return tables, checks


def theme():
    """Use consistent typography, selectable SVG text and deterministic metadata."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "text.color": COLORS["ink"],
            "axes.labelcolor": COLORS["ink"],
            "xtick.color": COLORS["muted"],
            "ytick.color": COLORS["ink"],
            "axes.edgecolor": COLORS["grid"],
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "svg.fonttype": "none",
            "svg.hashsalt": "damo699-group3-redesign-v1",
            "savefig.facecolor": "white",
            "figure.facecolor": "white",
        }
    )


def heading(fig, title, subtitle, slide=False):
    """Separate the evidence-based message from methods and qualifications."""
    fig.text(
        0.035,
        0.955,
        title,
        ha="left",
        va="top",
        fontsize=26 if slide else 15.5,
        fontweight="bold",
    )
    fig.text(
        0.035,
        0.892,
        subtitle,
        ha="left",
        va="top",
        fontsize=16 if slide else 10.5,
        color=COLORS["muted"],
    )


def footer(fig, text, slide=False):
    """Keep essential limitations inside the exported image, not just a caption."""
    fig.text(
        0.035,
        0.035,
        text if slide else "\n".join(textwrap.fill(line, 96) for line in text.splitlines()),
        ha="left",
        va="bottom",
        fontsize=11.5 if slide else 8.5,
        color=COLORS["muted"],
        linespacing=1.4,
    )


def clean_axis(ax, slide=False):
    """Use light reference lines and no decorative framing."""
    ax.grid(axis="x", color=COLORS["grid"], linewidth=0.7, zorder=0)
    ax.tick_params(axis="y", length=0, pad=9, labelsize=16 if slide else 10)
    ax.tick_params(axis="x", length=0, pad=8, labelsize=15 if slide else 9.5)
    ax.set_axisbelow(True)


def trace(
    chart, variant, category, series, value, unit, denominator, source, column, key
):
    """Record the exact numerical value used by the corresponding plotted mark."""
    PLOT_LOG.append(
        dict(
            figure=chart,
            variant=variant,
            category=str(category),
            series=series,
            value=float(value),
            unit=unit,
            denominator=denominator,
            source_table=source,
            source_column=column,
            source_key=str(key),
        )
    )


def export(fig, name, variant, title, alt):
    """Validate text bounds and export fixed-size high-resolution PNG/vector SVG.

    No tight bounding-box crop hides layout errors or changes the intended size.
    SVG title/description and companion data provide text alternatives. These
    checks do not substitute for visual inspection or audience usability tests.
    """
    if variant == "report":
        # Report geometry is rebuilt at 6.5 inches; keep physical font sizes.
        fig.set_size_inches(6.5, fig.get_figheight(), forward=True)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    bounds = fig.bbox
    texts = [x for x in fig.findobj(Text) if x.get_visible() and x.get_text().strip()]
    outside = []
    for item in texts:
        box = item.get_window_extent(renderer)
        if (
            box.x0 < -1
            or box.y0 < -1
            or box.x1 > bounds.width + 1
            or box.y1 > bounds.height + 1
        ):
            outside.append(item.get_text())
    if outside:
        raise ValueError(f"Text outside {name}_{variant}: {outside}")
    # Text-to-text overlaps are surfaced for review rather than suppressed.
    overlaps = []
    for i, a in enumerate(texts):
        aa = a.get_window_extent(renderer).padded(-0.7)
        for b in texts[i + 1 :]:
            bb = b.get_window_extent(renderer).padded(-0.7)
            if aa.overlaps(bb):
                overlaps.append([a.get_text(), b.get_text()])
    output = ROOT / "outputs/figures" / f"{name}_{variant}"
    metadata = {"Title": title, "Description": alt, "Creator": "DAMO 699 Group 3"}
    fig.savefig(output.with_suffix(".png"), dpi=300, metadata=metadata)
    fig.savefig(output.with_suffix(".svg"), metadata={**metadata, "Date": None})
    ns = "http://www.w3.org/2000/svg"
    ET.register_namespace("", ns)
    for prefix, url in [
        ("xlink", "http://www.w3.org/1999/xlink"),
        ("dc", "http://purl.org/dc/elements/1.1/"),
        ("cc", "http://creativecommons.org/ns#"),
        ("rdf", "http://www.w3.org/1999/02/22-rdf-syntax-ns#"),
    ]:
        ET.register_namespace(prefix, url)
    tree = ET.parse(output.with_suffix(".svg"))
    root = tree.getroot()
    title_element = root.find("{" + ns + "}title")
    if title_element is None:
        title_element = ET.Element("{" + ns + "}title")
        root.insert(0, title_element)
    title_element.set("id", "chart-title")
    title_element.text = title
    desc = ET.Element("{" + ns + "}desc", {"id": "chart-description"})
    desc.text = alt
    root.insert(1, desc)
    root.set("role", "img")
    root.set("aria-labelledby", "chart-title chart-description")
    tree.write(output.with_suffix(".svg"), encoding="utf-8", xml_declaration=True)
    svg = output.with_suffix(".svg")
    svg.write_text("\n".join(x.rstrip() for x in svg.read_text().splitlines()) + "\n")
    FIGURE_LOG.append(
        {
            "figure": name,
            "variant": variant,
            "png": output.with_suffix(".png").relative_to(ROOT).as_posix(),
            "svg": svg.relative_to(ROOT).as_posix(),
            "width_inches": fig.get_figwidth(),
            "height_inches": fig.get_figheight(),
            "png_dpi": 300,
            "text_outside_canvas": outside,
            "text_overlap_candidates": overlaps,
            "alt_text": alt,
            "visual_inspection": "Pending separate contact-sheet/full-size review",
        }
    )
    plt.close(fig)


def coverage_report(tables, dimension):
    """Compare two eligibility transitions with aligned dots and exact count columns."""
    industry = dimension == "NAICS"
    name = "industry_selection" if industry else "geographic_selection"
    source = "selection_industry" if industry else "selection_geography"
    D = 13 if industry else 16
    data = tables[source]
    development = data.loc[data.target_year.eq(2025)].set_index(dimension)
    temporal = data.loc[data.target_year.eq(2026)].set_index(dimension)
    order = development.sort_values(
        (
            ["retained_pairs", dimension]
            if dimension in development.columns
            else "retained_pairs"
        ),
        ascending=False,
    ).index.tolist()
    # Break count ties lexically so output order is reproducible and nonselective.
    order = sorted(order, key=lambda c: (-development.loc[c, "retained_pairs"], str(c)))
    fig, ax = plt.subplots(figsize=(8.3, 9.7 if industry else 8.2))
    fig.subplots_adjust(
        left=0.37 if industry else 0.31, right=0.79, bottom=0.16, top=0.79
    )
    title = (
        "Industry eligibility across transitions"
        if industry
        else "Geographic eligibility across transitions"
    )
    heading(
        fig,
        title,
        f"A–D eligibility • {D} candidate domain pairs per "
        + ("industry" if industry else "geography"),
    )
    for i, code in enumerate(order):
        a, b = int(development.loc[code, "retained_pairs"]), int(
            temporal.loc[code, "retained_pairs"]
        )
        ax.hlines(
            i, min(a, b), max(a, b), color=COLORS["grid"], linewidth=1.5, zorder=1
        )
        ax.scatter(a, i - 0.12, s=42, color=COLORS["blue"], marker="o", zorder=3)
        ax.scatter(
            b,
            i + 0.12,
            s=42,
            facecolor="white",
            edgecolor=COLORS["muted"],
            marker="D",
            linewidth=1.2,
            zorder=3,
        )
        for year, value, x in [(2025, a, 1.10 if industry else 1.045), (2026, b, 1.38 if industry else 1.30)]:
            ax.text(
                x,
                i,
                f"{value}/{D}",
                transform=ax.get_yaxis_transform(),
                ha="center",
                va="center",
                fontsize=9.5,
            )
            trace(
                name,
                "report",
                code,
                str(year),
                value,
                "retained domain pairs",
                D,
                source,
                "retained_pairs",
                f"{year}|{code}",
            )
    labels = [
        (
            textwrap.fill(DISPLAY[c], 29)
            if industry
            else c.replace("Newfoundland and Labrador", "Newfoundland & Labrador")
        )
        for c in order
    ]
    ax.set_yticks(range(len(order)), labels)
    ax.set_ylim(len(order) - 0.5, -0.7)
    ax.set_xlim(0, D + 0.45)
    ax.set_xticks([0, 3, 6, 9, 13] if industry else [0, 4, 8, 12, 16])
    ax.set_xlabel(f"Eligible domain pairs (out of {D})", labelpad=12)
    clean_axis(ax)
    handles = [
        Line2D(
            [],
            [],
            marker="o",
            color="none",
            markerfacecolor=COLORS["blue"],
            markeredgecolor=COLORS["blue"],
            label="2024–25 development",
        ),
        Line2D(
            [],
            [],
            marker="D",
            color="none",
            markerfacecolor="white",
            markeredgecolor=COLORS["muted"],
            label="2025–26 metadata only",
        ),
    ]
    fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.035, 0.855),
        frameon=False,
        ncol=1,
        fontsize=9.3,
        labelspacing=0.6,
    )
    ax.text(
        1.045,
        1.025,
        "2024–25",
        transform=ax.transAxes,
        ha="center",
        fontsize=8.8,
        fontweight="bold",
    )
    ax.text(
        1.30,
        1.025,
        "2025–26*",
        transform=ax.transAxes,
        ha="center",
        fontsize=8.8,
        fontweight="bold",
    )
    footer(
        fig,
        "*2025–26 uses inherited eligibility metadata; no 2026 adoption values are analysed.\nDomain counts are not business counts or population representation.\nProvisional source archive; final input reconciliation and independent review pending.",
    )
    export(
        fig,
        name,
        "report",
        title,
        f"All {len(order)} "
        + ("industries" if industry else "geographies")
        + f" are shown. Dots and count columns compare eligible pairs out of {D} for development versus inherited temporal metadata. No 2026 adoption values or predictive results appear.",
    )


def coverage_presentation(tables, dimension):
    """Show development coverage alone; label any deliberate category selection."""
    industry = dimension == "NAICS"
    name = "industry_selection" if industry else "geographic_selection"
    source = "selection_industry" if industry else "selection_geography"
    D = 13 if industry else 16
    data = tables[source].loc[lambda f: f.target_year.eq(2025)].copy()
    if industry:
        data = data.loc[data.retained_percent.lt(50) | data.retained_pairs.eq(D)]
    data = data.sort_values(
        ["retained_pairs", dimension], ascending=[False, True]
    ).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(16, 9))
    fig.subplots_adjust(
        left=0.34 if not industry else 0.36, right=0.97, bottom=0.19, top=0.82
    )
    title = (
        "Three industries retain fewer than half of their domains"
        if industry
        else "Development coverage ranges from 9 to 15 of 16 domains"
    )
    subtitle = (
        "2024–25 • Three industries below 50%, plus two full-coverage reference industries"
        if industry
        else "2024–25 • A–D quality in both cycles • All 13 provinces and territories"
    )
    heading(fig, title, subtitle, True)
    for i, row in data.iterrows():
        code = row[dimension]
        n = int(row.retained_pairs)
        ax.barh(i, n, color=COLORS["blue"], height=0.6, zorder=2)
        ax.text(
            n - 0.22,
            i,
            f"{n}/{D}  ·  {((Decimal(n)*100/Decimal(D)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))}%",
            ha="right",
            va="center",
            fontsize=17 if industry else 15.5,
            color="white",
            fontweight="bold",
        )
        trace(
            name,
            "presentation",
            code,
            "2025",
            n,
            "retained domain pairs",
            D,
            source,
            "retained_pairs",
            f"2025|{code}",
        )
    labels = [
        (
            textwrap.fill(DISPLAY[c], 35)
            if industry
            else c.replace("Newfoundland and Labrador", "Newfoundland & Labrador")
        )
        for c in data[dimension]
    ]
    ax.set_yticks(range(len(data)), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, D)
    ax.set_xticks([0, 3, 6, 9, 13] if industry else [0, 4, 8, 12, 16])
    clean_axis(ax, True)
    ax.set_xlabel(f"Retained domain pairs (out of {D})", fontsize=16, labelpad=13)
    note = (
        "Selected 5 of 16 industries using the stated coverage rule; the report contains all industries."
        if industry
        else "Counts refer to industry–geography domains, not businesses or adoption rates."
    )
    footer(
        fig,
        note
        + "\nProvisional archive; final reconciliation and independent review pending. No 2026 outcomes analysed.",
        True,
    )
    export(
        fig,
        name,
        "presentation",
        title,
        note
        + " Development A–D coverage only; direct labels give counts and percentages. No national representativeness or causal claim.",
    )


def industry_report(tables):
    """Use matched means with an aligned coverage column, not 32 extra bars."""
    data = (
        tables["industry_eda_matched"]
        .sort_values(["mean_2025_pct", "NAICS"], ascending=[False, True])
        .reset_index(drop=True)
    )
    fig, ax = plt.subplots(figsize=(8.3, 9.7))
    fig.subplots_adjust(left=0.37, right=0.87, bottom=0.20, top=0.79)
    title = "Industry means and coverage differ"
    heading(fig, title, "Same A–D domains in 2024 and 2025 • Unweighted domain means")
    for i, row in data.iterrows():
        ax.plot(
            [row.mean_2024_pct, row.mean_2025_pct],
            [i, i],
            color=COLORS["grid"],
            lw=2,
            zorder=1,
        )
        ax.scatter(
            row.mean_2024_pct,
            i,
            s=60,
            facecolor="white",
            edgecolor=COLORS["blue"],
            linewidth=1.3,
            zorder=2,
        )
        ax.scatter(row.mean_2025_pct, i, s=22, color=COLORS["blue"], zorder=3)
        ax.text(
            1.13,
            i,
            f"{int(row.matched_AD_n)}/13" + (" *" if row.matched_AD_n < 7 else ""),
            transform=ax.get_yaxis_transform(),
            ha="center",
            va="center",
            fontsize=9.5,
        )
        for year, col in [(2024, "mean_2024_pct"), (2025, "mean_2025_pct")]:
            trace(
                "industry_eda",
                "report",
                row.NAICS,
                str(year),
                row[col],
                "mean domain percentage",
                int(row.matched_AD_n),
                "industry_eda_matched",
                col,
                row.NAICS,
            )
        trace(
            "industry_eda",
            "report",
            row.NAICS,
            "matched coverage",
            row.matched_AD_n,
            "retained domain pairs",
            13,
            "industry_eda_matched",
            "matched_AD_n",
            row.NAICS,
        )
    ax.set_yticks(range(len(data)), [textwrap.fill(DISPLAY[c], 29) for c in data.NAICS])
    ax.set_ylim(len(data) - 0.5, -0.7)
    ax.set_xlim(0, 25)
    ax.set_xticks([0, 5, 10, 15, 20, 25])
    clean_axis(ax)
    ax.set_xlabel("Mean reported Q2 actual AI use (%)", labelpad=12)
    ax.text(
        1.13,
        1.025,
        "Matched n",
        transform=ax.transAxes,
        ha="center",
        fontsize=9,
        fontweight="bold",
    )
    handles = [
        Line2D(
            [],
            [],
            marker="o",
            color="none",
            markerfacecolor="white",
            markeredgecolor=COLORS["blue"],
            label="2024",
        ),
        Line2D(
            [],
            [],
            marker="o",
            color="none",
            markerfacecolor=COLORS["blue"],
            markeredgecolor=COLORS["blue"],
            label="2025",
        ),
    ]
    fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.035, 0.85),
        frameon=False,
        ncol=2,
        fontsize=10,
    )
    footer(
        fig,
        "Means describe retained domains, not official national industry rates. Industry samples differ; * means fewer than half of 13 domains.\nQ2 actual use recalls the previous 12 months; no confidence intervals or causal effects are inferred.\nProvisional; full cycle-specific quality counts remain in the supporting tables.",
    )
    export(
        fig,
        "industry_eda",
        "report",
        title,
        "All 16 industries are sorted by observed 2025 matched-domain mean. Hollow and filled dots show 2024 and 2025 means; the adjacent n/13 column shows unequal coverage. No significance or national ranking is claimed.",
    )


def industry_presentation(tables):
    """Show all 16 mean/coverage pairs without implying a fitted relationship."""
    data = tables["industry_eda_matched"]
    highlight = {"54", "52", "51"}
    fig, ax = plt.subplots(figsize=(16, 9))
    fig.subplots_adjust(left=0.10, right=0.97, bottom=0.21, top=0.82)
    title = "The three highest industry means use 3–6 domains"
    heading(
        fig,
        title,
        "2025 matched A–D means • The three highest use 3–6 of 13 domains • All 16 industries shown",
        True,
    )
    for row in data.itertuples():
        ax.scatter(
            row.matched_AD_n,
            row.mean_2025_pct,
            s=130 if row.NAICS in highlight else 18,
            color=COLORS["blue"] if row.NAICS in highlight else COLORS["muted"],
            zorder=3,
        )
        for series, value, col, unit, D in [
            ("coverage", row.matched_AD_n, "matched_AD_n", "retained domain pairs", 13),
            (
                "2025 mean",
                row.mean_2025_pct,
                "mean_2025_pct",
                "mean domain percentage",
                row.matched_AD_n,
            ),
        ]:
            trace(
                "industry_eda",
                "presentation",
                row.NAICS,
                series,
                value,
                unit,
                int(D),
                "industry_eda_matched",
                col,
                row.NAICS,
            )
    names = {
        "54": "Professional/technical services",
        "52": "Finance & insurance",
        "51": "Information & cultural industries",
    }
    for code in ("54", "52", "51"):
        row = data.set_index("NAICS").loc[code]
        ax.annotate(
            f"{names[code]}\n{row.mean_2025_pct:.1f}%; n={int(row.matched_AD_n)}/13",
            xy=(row.matched_AD_n, row.mean_2025_pct),
            xytext=(15, 8 if code == "54" else -3),
            textcoords="offset points",
            fontsize=16,
            ha="left",
            va="center",
            color=COLORS["blue"],
            fontweight="bold",
        )
    ax.set_xlim(0, 13.7)
    ax.set_ylim(0, 25)
    ax.set_xticks([0, 3, 6, 9, 13])
    ax.set_yticks([0, 5, 10, 15, 20, 25])
    clean_axis(ax, True)
    ax.grid(axis="y", color=COLORS["grid"], lw=0.7)
    ax.set_xlabel(
        "Retained geographical domains per industry (out of 13)",
        fontsize=16,
        labelpad=13,
    )
    ax.set_ylabel("Unweighted mean Q2 actual use (%)", fontsize=16, labelpad=12)
    footer(
        fig,
        "The three highest observed means have n=3–6. Other industries are grey; no trend line is fitted.\nDomain averages are not national industry rates. Provisional; no 2026 outcomes analysed.",
        True,
    )
    export(
        fig,
        "industry_eda",
        "presentation",
        title,
        "A descriptive scatterplot of all 16 industries compares retained geographical-domain count with the 2025 matched mean. Labels identify the three highest means with n=3, 4 and 6. No fitted correlation, significance or causal effect is shown.",
    )


def sensitivity_report(tables):
    """Compare sample size and grid composition rather than repeat geography bars."""
    regimes = tables["selection_sensitivity_regimes"].set_index("regime")
    distance = tables["selection_sensitivity_distances"].set_index(
        ["regime", "dimension"]
    )
    order = ["A-C", "A-D", "A-E"]
    labels = ["A–C\nStricter", "A–D\nPrimary", "A–E\nCaution"]
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(8.3, 5.5), gridspec_kw={"width_ratios": [1, 1.15]}
    )
    fig.subplots_adjust(left=0.14, right=0.96, bottom=0.28, top=0.70, wspace=0.45)
    title = "Quality rules change sample and composition"
    heading(fig, title, "Development 2024–25 • Three prespecified descriptive rules")
    left.set_title(
        "Retained domain pairs", loc="left", fontsize=10.5, fontweight="bold", pad=18
    )
    right.set_title(
        "Composition difference\nfrom candidate grid",
        loc="left",
        fontsize=10.5,
        fontweight="bold",
        pad=18,
    )
    for i, regime in enumerate(order):
        row = regimes.loc[regime]
        color = COLORS["amber"] if regime == "A-E" else COLORS["blue"]
        left.scatter(
            row.retained_n,
            i,
            s=55,
            facecolor=color if regime == "A-D" else "white",
            edgecolor=color,
            linewidth=1.4,
            zorder=3,
        )
        left.annotate(
            f"{int(row.retained_n)}/208 ({row.retention_pct:.1f}%)",
            xy=(row.retained_n, i),
            xytext=(-8, 7),
            textcoords="offset points",
            ha="right",
            fontsize=9.3,
        )
        trace(
            "selection_sensitivity",
            "report",
            regime,
            "retained",
            row.retained_n,
            "retained domain pairs",
            208,
            "selection_sensitivity_regimes",
            "retained_n",
            regime,
        )
        for dimension, offset, marker, color in [
            ("GEO", -0.14, "o", COLORS["blue"]),
            ("NAICS", 0.14, "s", COLORS["muted"]),
        ]:
            value = distance.loc[(regime, dimension), "total_variation"]
            right.scatter(value, i + offset, s=38, marker=marker, color=color, zorder=3)
            right.annotate(
                f"{value:.3f}",
                xy=(value, i + offset),
                xytext=(6, 0),
                textcoords="offset points",
                va="center",
                fontsize=9,
            )
            trace(
                "selection_sensitivity",
                "report",
                regime,
                dimension,
                value,
                "total variation distance",
                1,
                "selection_sensitivity_distances",
                "total_variation",
                f"{regime}|{dimension}",
            )
    left.set_yticks(range(3), labels)
    right.set_yticks([])
    for ax in (left, right):
        ax.set_ylim(2.55, -0.65)
        clean_axis(ax)
    left.set_xlim(0, 208)
    left.set_xticks([0, 52, 104, 156, 208])
    left.set_xlabel("Count out of 208", labelpad=11)
    right.set_xlim(0, 0.205)
    right.set_xticks([0, 0.05, 0.10, 0.15, 0.20])
    right.set_xlabel("Total variation (0 = same composition)", labelpad=11, fontsize=9)
    handles = [
        Line2D(
            [],
            [],
            marker="o",
            color="none",
            markerfacecolor=COLORS["blue"],
            markeredgecolor=COLORS["blue"],
            label="Geography",
        ),
        Line2D(
            [],
            [],
            marker="s",
            color="none",
            markerfacecolor=COLORS["muted"],
            markeredgecolor=COLORS["muted"],
            label="Industry",
        ),
    ]
    fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.49, 0.87),
        ncol=2,
        frameon=False,
        fontsize=9,
    )
    footer(
        fig,
        "A–D excludes 52 domains: 43 observed and 9 unknown 2025 outcomes. No values are imputed.\nLarger distance means greater departure from grid shares, not population selection bias.\nPossible distance range: 0–1. A–E admits caution-quality estimates; more coverage is not greater precision.",
    )
    export(
        fig,
        "selection_sensitivity",
        "report",
        title,
        "Aligned dot panels compare retained sample size and geographical/industry total variation for A-C, A-D and A-E. Counts are 132, 156 and 193 of 208; all six composition distances are shown. Nine excluded 2025 outcomes remain unknown.",
    )


def sensitivity_presentation(tables):
    """Show nested sample rules with a separate hatched caution-quality increment."""
    data = tables["selection_sensitivity_regimes"].set_index("regime")
    order = ["A-C", "A-D", "A-E"]
    fig, ax = plt.subplots(figsize=(16, 9))
    fig.subplots_adjust(left=0.17, right=0.86, bottom=0.22, top=0.75)
    title = "The retained sample ranges from 132 to 193 domains"
    heading(
        fig, title, "2024–25 • Primary A–D retains 156 of 208 candidate domains", True
    )
    primary = int(data.loc["A-D", "retained_n"])
    for i, regime in enumerate(order):
        n = int(data.loc[regime, "retained_n"])
        base = min(n, primary)
        extra = n - base
        excluded = 208 - n
        ax.barh(i, 100 * base / 208, color=COLORS["blue"], height=0.52, zorder=2)
        if extra:
            ax.barh(
                i,
                100 * extra / 208,
                left=100 * base / 208,
                color=COLORS["amber_light"],
                edgecolor=COLORS["amber"],
                hatch="///",
                height=0.52,
                zorder=2,
            )
        ax.barh(
            i,
            100 * excluded / 208,
            left=100 * n / 208,
            color=COLORS["excluded"],
            height=0.52,
            zorder=2,
        )
        ax.text(
            100 * base / 208 / 2,
            i,
            f"{base} retained",
            ha="center",
            va="center",
            fontsize=19,
            color="white",
            fontweight="bold",
        )
        if extra:
            ax.text(
                100 * (base + extra / 2) / 208,
                i,
                f"+{extra} E",
                ha="center",
                va="center",
                fontsize=17,
                color=COLORS["ink"],
                fontweight="bold",
            )
        ax.text(
            100 * (n + excluded / 2) / 208,
            i,
            str(excluded),
            ha="center",
            va="center",
            fontsize=17,
            color=COLORS["ink"],
        )
        ax.text(
            1.035,
            i,
            f"{n}/208\n{100*n/208:.1f}%",
            transform=ax.get_yaxis_transform(),
            va="center",
            fontsize=18,
            fontweight="bold",
        )
        for series, value, col in [
            ("retained", n, "retained_n"),
            ("excluded", excluded, "excluded_n"),
        ]:
            trace(
                "selection_sensitivity",
                "presentation",
                regime,
                series,
                value,
                "domain pairs",
                208,
                "selection_sensitivity_regimes",
                col,
                regime,
            )
        if extra:
            trace(
                "selection_sensitivity",
                "presentation",
                regime,
                "additional E",
                extra,
                "domain pairs",
                208,
                "selection_sensitivity_regimes",
                "retained_n[A-E]-retained_n[A-D]",
                "A-E minus A-D",
            )
    ax.set_yticks(
        range(3), ["A–C\nStricter", "A–D\nPrimary", "A–E\nCaution sensitivity"]
    )
    ax.set_ylim(2.6, -0.65)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    clean_axis(ax, True)
    ax.set_xlabel(
        "Candidate domain pairs (%) • denominator = 208", fontsize=16, labelpad=13
    )
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=COLORS["blue"], label="Retained under row’s A–C/A–D rule"),
        plt.Rectangle(
            (0, 0),
            1,
            1,
            facecolor=COLORS["amber_light"],
            edgecolor=COLORS["amber"],
            hatch="///",
            label="Additional E-quality pairs",
        ),
        plt.Rectangle((0, 0), 1, 1, color=COLORS["excluded"], label="Excluded"),
    ]
    fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.17, 0.81),
        ncol=3,
        frameon=False,
        fontsize=14,
    )
    footer(
        fig,
        "A–E adds 37 caution-quality pairs; more coverage does not mean greater precision.\nNine excluded 2025 outcomes remain unknown. No imputation, model fitting or 2026 outcome analysis.",
        True,
    )
    export(
        fig,
        "selection_sensitivity",
        "presentation",
        title,
        "Three 100% stacked bars show retained and excluded shares of 208 candidates. A-E separates the 37 additional E-quality pairs with a hatch. A-D is the primary rule; larger samples are not claimed to be more precise or more representative.",
    )


def run(repo=None):
    """Generate the six approved designs and retain exact numerical/visual audit records."""
    repo = Path(repo).resolve() if repo is not None else ROOT
    PLOT_LOG.clear()
    FIGURE_LOG.clear()
    for folder in ("outputs/figures", "outputs/tables", "outputs/validation/visualization"):
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
    tables, checks = read_inputs(repo)
    theme()
    for dimension in ("GEO", "NAICS"):
        coverage_report(tables, dimension)
        # Optional legacy coverage slides are deliberately not regenerated.
    industry_report(tables)
    industry_presentation(tables)
    sensitivity_report(tables)
    sensitivity_presentation(tables)
    pd.DataFrame(PLOT_LOG).to_csv(
        ROOT / "outputs/tables/visualization_plotted_values.csv", index=False, float_format="%.12g"
    )
    checks["figures"] = FIGURE_LOG
    checks["plotted_mark_records"] = len(PLOT_LOG)
    checks["runtime"] = {
        name: importlib.metadata.version(name)
        for name in ("pandas", "numpy", "matplotlib")
    }
    checks["script_sha256"] = sha(Path(__file__))
    (ROOT / "outputs/validation/visualization/execution_checks.json").write_text(
        json.dumps(checks, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in checks.items()
                if k not in {"figures", "permitted_source_reads"}
            },
            indent=2,
        )
    )
    print(
        "Overlap candidates:",
        sum(len(x["text_overlap_candidates"]) for x in FIGURE_LOG),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--review-root", type=Path, default=ROOT
    )
    args = parser.parse_args()
    run(args.review_root.resolve())
