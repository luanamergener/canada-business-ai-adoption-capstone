"""Create provisional 2024–2025 actual AI-use heatmaps."""

from pathlib import Path
from io import BytesIO
import argparse
import textwrap

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


KEY = ["GEO", "NAICS", "Year"]
YEARS = [2024, 2025]

STATE_LABELS = {
    "quality_unpublished": "F",
    "confidentiality_suppressed": "x",
    "unavailable": "..",
    "not_applicable": "...",
    "structurally_absent": "X",
}

SOURCE_TABLES = {
    2024: "33-10-0825-01",
    2025: "33-10-1004-01",
}


def load_panel(bundle):
    """Load development data and join source labels without modifying inputs."""
    panel = pd.read_csv(
        bundle / "development_panel.csv",
        dtype={"GEO": str, "NAICS": str},
    )

    lineage = pd.read_csv(
        bundle / "source_lineage.csv",
        dtype={"GEO": str, "NAICS": str},
    )

    required_panel = KEY + [
        "actual_use_pct",
        "actual_quality",
        "actual_value_state",
        "source_row_present",
    ]

    required_lineage = KEY + [
        "original_geography",
        "original_industry",
        "original_status",
        "source_table_id",
        "source_unit",
    ]

    for name, frame, required in [
        ("panel", panel, required_panel),
        ("lineage", lineage, required_lineage),
    ]:
        missing = set(required) - set(frame.columns)
        if missing:
            raise ValueError(f"{name}: missing columns {sorted(missing)}")

        if frame[KEY].isna().any().any():
            raise ValueError(f"{name}: missing key values.")

        if frame.duplicated(KEY).any():
            raise ValueError(f"{name}: duplicate keys.")

        if set(frame["Year"]) != set(YEARS):
            raise ValueError(
                f"{name}: only development years 2024 and 2025 are allowed."
            )

    panel_keys = set(map(tuple, panel[KEY].to_numpy()))
    lineage_keys = set(map(tuple, lineage[KEY].to_numpy()))

    if panel_keys != lineage_keys:
        raise ValueError("Panel and lineage keys do not match.")

    data = panel.merge(lineage, on=KEY, validate="one_to_one")

    allowed_states = {"numeric"} | set(STATE_LABELS)
    if not data["actual_value_state"].isin(allowed_states).all():
        raise ValueError("Unknown actual-value state.")

    data["actual_use_pct"] = pd.to_numeric(
        data["actual_use_pct"], errors="raise"
    )

    numeric = data["actual_value_state"].eq("numeric")
    values = data["actual_use_pct"]

    if not np.isfinite(values[numeric].to_numpy(dtype=float)).all():
        raise ValueError("Numeric estimates must be finite.")

    if not values[numeric].between(0, 100).all():
        raise ValueError("Numeric estimates must be between 0 and 100.")

    if values[~numeric].notna().any():
        raise ValueError("Nonnumeric states must have missing estimates.")

    if not data["source_unit"].eq("Percent").all():
        raise ValueError("Unexpected source units.")

    if not data["actual_quality"].fillna("").eq(
        data["original_status"].fillna("")
    ).all():
        raise ValueError("Panel quality and lineage status do not match.")

    for code, label in [
        ("GEO", "original_geography"),
        ("NAICS", "original_industry"),
    ]:
        if data[label].isna().any():
            raise ValueError(f"Missing {label}.")

        if data.groupby(code)[label].nunique().gt(1).any():
            raise ValueError(f"Inconsistent labels for {code}.")

    for year, table in SOURCE_TABLES.items():
        expected = table.replace("-", "")[:-2]
        actual = data.loc[data["Year"].eq(year), "source_table_id"].astype(str)
        if not actual.eq(expected).all():
            raise ValueError(f"Unexpected source table for {year}.")

    return data


def cell_label(row):
    """Keep unavailable values distinct from valid published zeros."""
    if row["display_eligible"]:
        return f"{row['actual_use_pct']:.1f}"

    if row["actual_value_state"] == "numeric":
        return "E" if row["actual_quality"] == "E" else "Q?"

    return STATE_LABELS[row["actual_value_state"]]


def create_distribution_chart(data, output):
    """Compare annual A–D segment-rate distributions."""
    eligible = data.loc[
        data["actual_value_state"].eq("numeric")
        & data["actual_quality"].isin(list("ABCD"))
    ].copy()

    samples = [
        eligible.loc[
            eligible["Year"].eq(year), "actual_use_pct"
        ].to_numpy()
        for year in YEARS
    ]

    if any(len(sample) == 0 for sample in samples):
        raise ValueError("Each year needs eligible estimates.")

    summary = (
        eligible.groupby("Year")["actual_use_pct"]
        .describe()
        .reset_index()
    )
    summary["candidate_segment_years"] = 208
    summary["dataset_status"] = "PROVISIONAL_NOT_ACCEPTED"
    summary.to_csv(
        output / "provisional_adoption_distribution_summary.csv",
        index=False,
    )

    fig, ax = plt.subplots(figsize=(8, 8))

    boxes = ax.boxplot(
        samples,
        tick_labels=[
            f"{year}\nn = {len(sample)}/208"
            for year, sample in zip(YEARS, samples)
        ],
        patch_artist=True,
        widths=0.4,
        showfliers=True,
        medianprops={"color": "#172a3a", "linewidth": 2},
    )

    for box in boxes["boxes"]:
        box.set_facecolor("#bdd7e7")
        box.set_edgecolor("#172a3a")

    ax.set_ylim(0, 100)
    ax.set_ylabel("Published segment AI-use estimate (%)")
    ax.set_xlabel("Q2 survey cycle")
    ax.set_title(
        "Provisional Distribution of Actual AI Use\n"
        "Across Province/Territory × Industry Segments"
    )
    ax.grid(axis="y", alpha=0.25)

    note = (
        "PROVISIONAL — input not accepted or frozen. Population: "
        "published estimates for each segment’s in-scope establishments. "
        "A–D numeric estimates only; valid zeros retained. "
        "208 candidate segments per year. Boxes show the middle 50% "
        "of segment rates; lines show medians. Whiskers extend to the "
        "most extreme values within 1.5 × IQR; circles show values beyond "
        "the whiskers, not data errors. These are distributions of aggregate "
        "segment estimates, not business-level observations or confidence "
        "intervals. Annual eligible samples differ; this is not a matched "
        "change analysis. Source: Statistics Canada, Tables "
        "33-10-0825-01 and 33-10-1004-01."
    )

    fig.text(
        0.04, 0.025,
        textwrap.fill(note, width=110),
        fontsize=9,
        va="bottom",
    )
    fig.subplots_adjust(left=0.13, right=0.96, top=0.88, bottom=0.30)

    stem = output / "provisional_adoption_distribution"
    fig.savefig(stem.with_suffix(".png"), dpi=300)
    fig.savefig(
        stem.with_suffix(".svg"),
        metadata={
            "Date": None,
            "Title": "Provisional actual AI-use distributions, 2024–2025",
            "Description": note,
        },
    )
    plt.close(fig)
    print("Created distribution chart and backing summary table.")

def create_group_comparisons(data, output):
    """Display annual unweighted means, retaining group sample counts."""
    eligible = (
        data["actual_value_state"].eq("numeric")
        & data["actual_quality"].isin(list("ABCD"))
    )
    working = data.copy()
    working["eligible_value"] = working["actual_use_pct"].where(eligible)

    for key, label, name, denominator in [
        ("NAICS", "original_industry", "industry", 13),
        ("GEO", "original_geography", "geography", 16),
    ]:
        summary = (
            working.groupby([key, label, "Year"], as_index=False)
            .agg(
                mean_pct=("eligible_value", "mean"),
                eligible_n=("eligible_value", "count"),
                candidate_n=("actual_value_state", "size"),
            )
            .sort_values([key, "Year"])
        )

        if not summary["candidate_n"].eq(denominator).all():
            raise ValueError(f"Unexpected {name} candidate counts.")

        summary["dataset_status"] = "PROVISIONAL_NOT_ACCEPTED"
        summary.to_csv(
            output / f"provisional_{name}_comparison.csv",
            index=False,
        )

        groups = sorted(summary[key].unique())
        labels = summary.drop_duplicates(key).set_index(key)[label]
        positions = np.arange(len(groups))

        fig, ax = plt.subplots(figsize=(11.5, 11.5))

        for year, offset, marker, colour in [
            (2024, -0.15, "o", "#2166ac"),
            (2025, 0.15, "^", "#b35806"),
        ]:
            annual = (
                summary.loc[summary["Year"].eq(year)]
                .set_index(key)
                .reindex(groups)
            )

            ax.scatter(
                annual["mean_pct"],
                positions + offset,
                marker=marker,
                color=colour,
                s=45,
                label=str(year),
                zorder=3,
            )

            for position, (_, row) in zip(
                positions + offset, annual.iterrows()
            ):
                n = int(row["eligible_n"])
                if pd.isna(row["mean_pct"]):
                    ax.text(
                        1, position, f"No A–D estimate (0/{denominator})",
                        fontsize=8, va="center",
                    )
                else:
                    ax.annotate(
                        f"{row['mean_pct']:.1f} ({n}/{denominator})",
                        (row["mean_pct"], position),
                        xytext=(7, 0),
                        textcoords="offset points",
                        fontsize=8,
                        va="center",
                    )

        ax.set_yticks(
            positions,
            [textwrap.fill(labels[g], 38) for g in groups],
            fontsize=9,
        )
        ax.set_ylim(len(groups) - 0.5, -0.5)
        ax.set_xlim(0, 30)
        ax.set_xlabel("Unweighted mean of eligible segment estimates (%)")
        ax.set_title(
            f"Provisional Actual AI Use by {name.title()}\n"
            "Annual A–D Segment Means, Q2 2024–2025"
        )
        ax.legend(title="Q2 survey cycle", loc="lower right")
        ax.grid(axis="x", alpha=0.25)
        ax.set_axisbelow(True)

        note = (
            "PROVISIONAL — input not accepted or frozen. "
            "Measure: reported AI use during the previous 12 months "
            "among each segment’s in-scope establishments. "
            f"Each dot averages eligible {'geographic' if key == 'NAICS' else 'industry'} "
            "segment estimates equally; these are not official regional, "
            "industry-wide or national adoption rates. "
            f"Labels show mean (%) and eligible n/{denominator} candidate "
            "segments per group and year. A–D numeric estimates only; "
            "valid zeros retained. E and unpublished/unavailable values "
            "excluded. Annual eligible samples differ; dot differences "
            "are not matched-segment changes. "
            "Source: Statistics Canada, Tables 33-10-0825-01 and "
            "33-10-1004-01. Descriptive; no causal conclusions."
        )

        fig.text(
            0.03, 0.02,
            textwrap.fill(note, 145),
            fontsize=9, va="bottom",
        )
        fig.subplots_adjust(
            left=0.34, right=0.97, top=0.91, bottom=0.21
        )

        stem = output / f"provisional_{name}_comparison"
        fig.savefig(stem.with_suffix(".png"), dpi=300)
        fig.savefig(
            stem.with_suffix(".svg"),
            metadata={
                "Date": None,
                "Title": f"Provisional actual AI use by {name}",
                "Description": note,
            },
        )
        plt.close(fig)

    print("Created industry/geographic comparisons and backing tables.")

def create_quality_composition(data, output):
    """Show quality and availability for all development candidate rows."""
    table_output = Path("outputs/tables")
    table_output.mkdir(parents=True, exist_ok=True)

    categories = [
        "A–D numeric",
        "E numeric",
        "F: unpublished",
        "Unavailable",
        "Other",
    ]
    colours = [
        "#9ECAE1",
        "#6BAED6",
        "#4292C6",
        "#DEEBF7",
        "#FFFFFF",
    ]

    working = data.copy()
    working["quality_class"] = "Other"

    numeric = working["actual_value_state"].eq("numeric")
    working.loc[
        numeric & working["actual_quality"].isin(list("ABCD")),
        "quality_class",
    ] = "A–D numeric"

    working.loc[
        numeric & working["actual_quality"].eq("E"),
        "quality_class",
    ] = "E numeric"

    working.loc[
        working["actual_value_state"].eq("quality_unpublished"),
        "quality_class",
    ] = "F: unpublished"

    working.loc[
        working["actual_value_state"].eq("unavailable"),
        "quality_class",
    ] = "Unavailable"

    counts = (
        working.groupby(["Year", "quality_class"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=YEARS, columns=categories, fill_value=0)
    )

    if not counts.sum(axis=1).eq(208).all():
        raise ValueError("Quality counts must total 208 per year.")

    backing = counts.rename_axis(columns="quality_class").stack().rename(
        "segment_year_count"
    ).reset_index()
    backing["candidate_n"] = 208
    backing["percentage"] = backing["segment_year_count"] / 208 * 100
    backing["dataset_status"] = "PROVISIONAL_NOT_ACCEPTED"
    backing.to_csv(
        table_output / "provisional_quality_composition.csv",
        index=False,
    )

    fig, ax = plt.subplots(figsize=(8, 6))
    positions = np.arange(len(YEARS))
    left = np.zeros(len(YEARS))

    for category, colour in zip(categories, colours):
        values = counts[category].to_numpy()
        if not values.any():
            continue

        ax.barh(
            positions,
            values,
            left=left,
            color=colour,
            edgecolor="#74818b",
            linewidth=0.8,
            label=category,
        )
        for i, value in enumerate(values):
            if value >= 8:
                ax.text(
                    left[i] + value / 2,
                    i,
                    str(value),
                    ha="center",
                    va="center",
                    color="#172a3a",
                    fontsize=10,
                )
        left += values

    # Direct text accounts for every class, including very small bars.
    for i, year in enumerate(YEARS):
        breakdown = "; ".join(
            f"{category}: {int(counts.loc[year, category])}"
            for category in categories
            if counts.loc[year, category] > 0
        )
        ax.text(
            0, i + 0.48,
            breakdown,
            fontsize=8,
            va="center",
        )

    ax.set_yticks(positions, [str(year) for year in YEARS])
    ax.set_ylim(1.8, -0.6)
    ax.set_xlim(0, 208)
    ax.set_xlabel("Candidate segment-years (208 per Q2 survey cycle)")
    ax.set_title(
        "Provisional Quality and Availability of Actual AI-Use Estimates\n"
        "Province/Territory × Industry, Q2 2024–2025"
    )
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=2,
        fontsize=9,
    )

    note = (
        "PROVISIONAL — input not accepted or frozen. "
        "Each year contains 208 candidate province/territory × industry "
        "segment estimates, not 208 businesses. A–D numeric: primary "
        "and sensitivity; E numeric: use with caution, sensitivity only; "
        "F: too unreliable to publish; unavailable: no estimate available. "
        "Valid zeros remain numeric. Colours encode quality, not adoption "
        "levels. Source: Statistics Canada, Tables 33-10-0825-01 "
        "and 33-10-1004-01."
    )

    fig.text(
        0.04, 0.02,
        textwrap.fill(note, 110),
        fontsize=8,
        va="bottom",
    )
    fig.subplots_adjust(
        left=0.12, right=0.96, top=0.83, bottom=0.42
    )

    stem = output / "provisional_quality_composition"
    fig.savefig(stem.with_suffix(".png"), dpi=300)
    fig.savefig(
        stem.with_suffix(".svg"),
        metadata={
            "Date": None,
            "Title": "Provisional quality composition, Q2 2024–2025",
            "Description": note,
        },
    )
    plt.close(fig)
    print("Created quality-composition chart and backing table.")

def create_highest_segment_charts(data, output):
    """Show highest A–D published estimates; include cutoff ties."""
    table_output = Path("outputs/tables")
    table_output.mkdir(parents=True, exist_ok=True)

    eligible = data.loc[
        data["actual_value_state"].eq("numeric")
        & data["actual_quality"].isin(list("ABCD"))
    ].copy()

    for year in YEARS:
        annual = eligible.loc[eligible["Year"].eq(year)].copy()
        ordered = annual.sort_values(
            ["actual_use_pct", "GEO", "NAICS"],
            ascending=[False, True, True],
        )

        if ordered.empty:
            raise ValueError(f"No eligible estimates for {year}.")

        cutoff = ordered.iloc[min(9, len(ordered) - 1)]["actual_use_pct"]
        selected = ordered.loc[
            ordered["actual_use_pct"].ge(cutoff)
        ].copy()

        selected["estimate_rank"] = selected["actual_use_pct"].rank(
            method="min", ascending=False
        ).astype(int)
        selected["eligible_n"] = len(annual)
        selected["candidate_n"] = 208
        selected["dataset_status"] = "PROVISIONAL_NOT_ACCEPTED"

        columns = [
            "GEO", "NAICS", "Year",
            "original_geography", "original_industry",
            "actual_use_pct", "actual_quality",
            "estimate_rank", "eligible_n", "candidate_n",
            "source_table_id", "dataset_status",
        ]
        selected[columns].to_csv(
            table_output / f"provisional_highest_segments_{year}.csv",
            index=False,
        )

        positions = np.arange(len(selected))
        labels = [
            textwrap.fill(
                f"{row.original_geography} — {row.original_industry}",
                width=48,
            )
            for row in selected.itertuples()
        ]

        fig, ax = plt.subplots(
            figsize=(11.5, max(8, len(selected) * 0.55 + 2.5))
        )

        ax.scatter(
            selected["actual_use_pct"],
            positions,
            color="#2166AC",
            s=55,
            zorder=3,
        )

        for position, row in zip(positions, selected.itertuples()):
            ax.annotate(
                f"{row.actual_use_pct:.1f}% | {row.actual_quality}",
                (row.actual_use_pct, position),
                xytext=(8, 0),
                textcoords="offset points",
                va="center",
                fontsize=9,
            )

        ax.set_yticks(positions, labels, fontsize=9)
        ax.set_ylim(len(selected) - 0.5, -0.5)
        ax.set_xlim(0, 100)
        ax.set_xlabel("Published segment AI-use estimate (%)")
        ax.set_title(
            f"Provisional Highest Eligible Actual AI-Use Estimates, Q2 {year}\n"
            f"Top 10 Including Cutoff Ties — {len(selected)} Segments Shown"
        )
        ax.grid(axis="x", alpha=0.25)
        ax.set_axisbelow(True)

        note = (
            "PROVISIONAL — input not accepted or frozen. "
            "Measure: reported AI use during the previous 12 months among "
            "each segment’s in-scope establishments. "
            f"Selection: highest estimates among {len(annual)}/208 "
            "A–D numeric candidate segment-years; all ties at the tenth "
            "estimate are included using full precision. Labels show "
            "percentage and source quality flag. E-quality and unpublished/"
            "unavailable estimates excluded. Ordering describes published "
            "point estimates, not statistically established differences or "
            "a ranking of every segment. Annual eligible samples differ. "
            f"Source: Statistics Canada, Table {SOURCE_TABLES[year]}."
        )

        fig.text(
            0.03, 0.02,
            textwrap.fill(note, width=140),
            fontsize=9,
            va="bottom",
        )
        fig.subplots_adjust(
            left=0.43, right=0.97, top=0.88, bottom=0.24
        )

        stem = output / f"provisional_highest_segments_{year}"

        with BytesIO() as buffer:
            fig.savefig(buffer, format="png", dpi=300)
            stem.with_suffix(".png").write_bytes(buffer.getvalue())

        fig.savefig(
            stem.with_suffix(".svg"),
            metadata={
                "Date": None,
                "Title": f"Highest eligible segment estimates, Q2 {year}",
                "Description": note,
            },
        )
        plt.close(fig)

    print("Created highest-segment charts and backing tables.")

def create_visualizations(bundle, output):
    data = load_panel(bundle)
    output.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "svg.hashsalt": "development-adoption-v1",
    })
    create_distribution_chart(data, output)
    create_group_comparisons(data, output)
    create_quality_composition(data, output)
    create_highest_segment_charts(data, output)
    geos = sorted(data["GEO"].unique())
    industries = sorted(data["NAICS"].unique())

    tableau = data.copy()

    tableau["primary_eligible"] = (
        tableau["actual_value_state"].eq("numeric")
        & tableau["actual_quality"].isin(list("ABCD"))
    )

    tableau["sensitivity_eligible"] = (
        tableau["actual_value_state"].eq("numeric")
        & tableau["actual_quality"].isin(list("ABCDE"))
    )

    tableau["primary_actual_use_pct"] = tableau["actual_use_pct"].where(
        tableau["primary_eligible"]
    )

    tableau["dataset_status"] = "PROVISIONAL_NOT_ACCEPTED"
    tableau["dataset_frozen"] = False
    tableau["survey_cycle"] = "Q2"
    tableau["unit"] = "Percent"

    export_columns = [
        "GEO",
        "NAICS",
        "Year",
        "original_geography",
        "original_industry",
        "actual_use_pct",
        "actual_quality",
        "actual_value_state",
        "source_row_present",
        "primary_eligible",
        "sensitivity_eligible",
        "primary_actual_use_pct",
        "source_table_id",
        "survey_cycle",
        "unit",
        "dataset_status",
        "dataset_frozen",
    ]

    table_output = Path("outputs/tables")
    table_output.mkdir(parents=True, exist_ok=True)
    export_path = table_output / "tableau_actual_use_provisional.csv"


    tableau[export_columns].sort_values(KEY).to_csv(
        export_path,
        index=False,
        encoding="utf-8-sig",
    )

    print(f"Exported {len(tableau)} provisional Tableau rows.")

    if len(geos) != 13 or len(industries) != 16:
        raise ValueError("Expected 13 geographies and 16 industries.")

    geo_labels = (
        data.drop_duplicates("GEO")
        .set_index("GEO")["original_geography"]
    )

    industry_labels = (
        data.drop_duplicates("NAICS")
        .set_index("NAICS")["original_industry"]
    )

    for year in YEARS:
        annual = data.loc[data["Year"].eq(year)].copy()

        if len(annual) != 208:
            raise ValueError(f"{year}: expected 208 candidate segment-years.")

        annual["display_eligible"] = (
            annual["actual_value_state"].eq("numeric")
            & annual["actual_quality"].isin(list("ABCD"))
        )

        annual["display_value"] = annual["actual_use_pct"].where(
            annual["display_eligible"]
        )

        grid = annual.pivot(
            index="NAICS",
            columns="GEO",
            values="display_value",
        ).reindex(index=industries, columns=geos)

        fig, ax = plt.subplots(figsize=(11.5, 11.5))

        cmap = plt.get_cmap("Blues").copy()
        cmap.set_bad("#eeeeee")

        image = ax.imshow(
            np.ma.masked_invalid(grid.to_numpy(dtype=float)),
            cmap=cmap,
            vmin=0,
            vmax=100,
            aspect="auto",
            interpolation="nearest",
        )

        for _, row in annual.iterrows():
            i = industries.index(row["NAICS"])
            j = geos.index(row["GEO"])

            colour = "#172a3a"
            if row["display_eligible"] and row["actual_use_pct"] >= 60:
                colour = "white"

            ax.text(
                j,
                i,
                cell_label(row),
                ha="center",
                va="center",
                fontsize=8,
                color=colour,
            )

        ax.set_xticks(
            range(len(geos)),
            [geo_labels[g] for g in geos],
            rotation=90,
            fontsize=8,
        )

        ax.set_yticks(
            range(len(industries)),
            [
                textwrap.fill(industry_labels[i], width=32)
                for i in industries
            ],
            fontsize=8,
        )

        ax.tick_params(axis="both", length=0, pad=5)

        # Cell borders keep pale and unavailable cells distinguishable.
        ax.set_xticks(np.arange(-0.5, len(geos), 1), minor=True)
        ax.set_yticks(np.arange(-0.5, len(industries), 1), minor=True)
        ax.grid(which="minor", color="#74818b", linewidth=0.35)
        ax.tick_params(which="minor", bottom=False, left=False)

        ax.set_title(
            f"Provisional Q2 Actual AI Use, {year}\n"
            "Province/Territory × Industry",
            fontsize=11,
            pad=12,
        )

        colourbar = fig.colorbar(
            image,
            ax=ax,
            fraction=0.035,
            pad=0.03,
        )
        colourbar.set_label("Published estimate (%)", fontsize=9)
        colourbar.ax.tick_params(labelsize=8)

        n = int(annual["display_eligible"].sum())
        table = SOURCE_TABLES[year]

        paragraphs = [
            (
                "PROVISIONAL — input not accepted or frozen. "
                f"Q2 {year}: A–D numeric estimates displayed for "
                f"{n}/208 candidate segment-years."
            ),
            (
                "Measure: reported AI use during the previous 12 months. "
                "Each percentage refers to its segment’s in-scope "
                "establishments; segment counts are not business counts."
            ),
            (
                "E: use with caution; F: too unreliable to publish; "
                "..: unavailable; Q?: numeric without A–E quality; "
                "X: source row absent; x: confidential; "
                "...: not applicable. Valid published zeros retained."
            ),
            (
                f"Source: Statistics Canada, Table {table}. "
                "Descriptive display; no causal conclusions."
            ),
        ]

        note = "\n".join(
            textwrap.fill(paragraph, width=100)
            for paragraph in paragraphs
        )

        fig.text(
            0.02,
            0.015,
            note,
            fontsize=8,
            va="bottom",
            ha="left",
            linespacing=1.25,
        )

        fig.subplots_adjust(
            left=0.27,
            right=0.92,
            top=0.92,
            bottom=0.30,
        )

        stem = output / f"provisional_actual_use_heatmap_{year}"

        fig.savefig(stem.with_suffix(".png"), dpi=300)

        fig.savefig(
            stem.with_suffix(".svg"),
            metadata={
                "Date": None,
                "Title": f"Provisional Q2 actual AI use, {year}",
                "Description": note,
            },
        )

        plt.close(fig)
        print(f"{year}: displayed {n}/208 A–D estimates.")

    print(f"Created four provisional figure files in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate provisional development-only adoption heatmaps."
    )

    parser.add_argument(
        "--bundle",
        type=Path,
        default=Path("data/interim/development_panel_provisional_v1"),
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/figures"),
    )

    args = parser.parse_args()
    create_visualizations(args.bundle, args.output)
