"""Create release-aware 2024–2025 actual AI-use visualizations."""

from pathlib import Path
from io import BytesIO
import argparse
import hashlib
import json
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


def read_panel_release(bundle=None, panel_path=None, lineage_path=None, manifest_path=None):
    """Verify the two input files against their own release manifest."""
    if bundle is None:
        base = Path("data/processed")
        defaults = (base / "cleaned_analytical_dataset.csv",
                    base / "cleaned_analytical_dataset_lineage.csv",
                    base / "cleaned_analytical_dataset_manifest.json")
    else:
        base = Path(bundle)
        defaults = (base / "development_panel.csv", base / "source_lineage.csv", base / "manifest.json")
    panel_path = Path(panel_path) if panel_path else defaults[0]
    lineage_path = Path(lineage_path) if lineage_path else defaults[1]
    manifest_path = Path(manifest_path) if manifest_path else defaults[2]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    status = manifest.get("status")
    frozen = manifest.get("dataset_frozen")
    if not isinstance(status, str) or not status.strip() or type(frozen) is not bool:
        raise ValueError("Manifest requires a nonblank status and boolean dataset_frozen.")
    # Fail closed on unknown states. ACCEPTED is the supported canonical
    # contract; confirm the final publisher's vocabulary before integration.
    allowed_release_states = {
        ("PROVISIONAL_NOT_ACCEPTED", False),
        ("ACCEPTED", True),
    }
    if (status, frozen) not in allowed_release_states:
        raise ValueError("Manifest release state contradicts the supported status/frozen combinations.")
    hashes = manifest.get("output_sha256", {})
    verification = {}
    contents = []
    for path in (panel_path, lineage_path):
        expected = hashes.get(path.name)
        if not isinstance(expected, str) or len(expected) != 64:
            raise ValueError(f"Manifest has no SHA256 for {path.name}.")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() == expected:
            verification[path.name] = "exact"
        elif (not frozen and hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == expected):
            # Historical Git checkouts may convert LF to CRLF. Never rewrite inputs.
            verification[path.name] = "LF-normalized provisional checkout"
        else:
            raise ValueError(f"SHA256 mismatch for {path.name}.")
        contents.append(raw)
    return contents, {"status": status, "dataset_frozen": frozen,
                      "dataset_version": manifest.get("dataset_version", manifest.get("proposed_dataset_version", "unspecified")),
                      "manifest_path": str(manifest_path), "hash_verification": verification}


def load_panel(bundle=None, panel_path=None, lineage_path=None, manifest_path=None):
    """Read verified input bytes; retain the recorded release status."""
    contents, release = read_panel_release(bundle, panel_path, lineage_path, manifest_path)
    panel = pd.read_csv(BytesIO(contents[0]), dtype={"GEO": str, "NAICS": str})
    lineage = pd.read_csv(BytesIO(contents[1]), dtype={"GEO": str, "NAICS": str})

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

    data.attrs["release"] = release
    return data


def cell_label(row):
    """Keep unavailable values distinct from valid published zeros."""
    if row["display_eligible"]:
        return f"{row['actual_use_pct']:.1f}"

    if row["actual_value_state"] == "numeric":
        return "E" if row["actual_quality"] == "E" else "Q?"

    return STATE_LABELS[row["actual_value_state"]]


def q2_release_metadata(data):
    """Read Q2 lifecycle metadata carried by the verified panel loader."""
    release = data.attrs.get("release", {})
    return {
        "dataset_status": release.get("status", "PROVISIONAL_NOT_ACCEPTED"),
        "dataset_frozen": release.get("dataset_frozen", False),
        "dataset_version": release.get("dataset_version", "unspecified"),
    }


def q2_release_label(data):
    metadata = q2_release_metadata(data)
    return "Accepted" if metadata["dataset_status"] == "ACCEPTED" else "Provisional"


def q2_release_note(data):
    metadata = q2_release_metadata(data)
    if metadata["dataset_status"] == "ACCEPTED":
        return f"ACCEPTED — frozen Q2 input; version: {metadata['dataset_version']}. "
    return "PROVISIONAL — input not accepted or frozen. "


def add_q2_release_metadata(frame, data):
    for column, value in q2_release_metadata(data).items():
        frame[column] = value


def create_distribution_chart(data, output, table_directory=None):
    table_output = Path(table_directory) if table_directory is not None else Path(output)
    table_output.mkdir(parents=True, exist_ok=True)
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
    add_q2_release_metadata(summary, data)
    summary.to_csv(
        table_output / "provisional_adoption_distribution_summary.csv",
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
        f"{q2_release_label(data)} Distribution of Actual AI Use\n"
        "Across Province/Territory × Industry Segments"
    )
    ax.grid(axis="y", alpha=0.25)

    note = (
        q2_release_note(data)
        + "Population: "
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
            "Title": f"{q2_release_label(data)} actual AI-use distributions, 2024–2025",
            "Description": note,
        },
    )
    plt.close(fig)
    print("Created distribution chart and backing summary table.")

def create_group_comparisons(data, output, table_directory=None):
    table_output = Path(table_directory) if table_directory is not None else Path(output)
    table_output.mkdir(parents=True, exist_ok=True)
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

        add_q2_release_metadata(summary, data)
        summary.to_csv(
            table_output / f"provisional_{name}_comparison.csv",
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
            f"{q2_release_label(data)} Actual AI Use by {name.title()}\n"
            "Annual A–D Segment Means, Q2 2024–2025"
        )
        ax.legend(title="Q2 survey cycle", loc="lower right")
        ax.grid(axis="x", alpha=0.25)
        ax.set_axisbelow(True)

        note = (
            q2_release_note(data)
                + ""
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
                "Title": f"{q2_release_label(data)} actual AI use by {name}",
                "Description": note,
            },
        )
        plt.close(fig)

    print("Created industry/geographic comparisons and backing tables.")

def create_quality_composition(data, output, table_directory=None):
    table_output = Path(table_directory) if table_directory is not None else Path(output)
    table_output.mkdir(parents=True, exist_ok=True)
    """Show quality and availability for all development candidate rows."""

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
    add_q2_release_metadata(backing, data)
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
        f"{q2_release_label(data)} Quality and Availability of Actual AI-Use Estimates\n"
        "Province/Territory × Industry, Q2 2024–2025"
    )
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=2,
        fontsize=9,
    )

    note = (
        q2_release_note(data)
                + ""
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
            "Title": f"{q2_release_label(data)} quality composition, Q2 2024–2025",
            "Description": note,
        },
    )
    plt.close(fig)
    print("Created quality-composition chart and backing table.")

def create_highest_segment_charts(data, output, table_directory=None):
    table_output = Path(table_directory) if table_directory is not None else Path(output)
    table_output.mkdir(parents=True, exist_ok=True)
    """Show highest A–D published estimates; include cutoff ties."""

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
        add_q2_release_metadata(selected, data)

        columns = [
            "GEO", "NAICS", "Year",
            "original_geography", "original_industry",
            "actual_use_pct", "actual_quality",
            "estimate_rank", "eligible_n", "candidate_n",
            "source_table_id", "dataset_status", "dataset_frozen", "dataset_version",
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
            f"{q2_release_label(data)} Highest Eligible Actual AI-Use Estimates, Q2 {year}\n"
            f"Top 10 Including Cutoff Ties — {len(selected)} Segments Shown"
        )
        ax.grid(axis="x", alpha=0.25)
        ax.set_axisbelow(True)

        note = (
            q2_release_note(data)
                + ""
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
                "Title": f"{q2_release_label(data)} highest eligible segment estimates, Q2 {year}",
                "Description": note,
            },
        )
        plt.close(fig)

    print("Created highest-segment charts and backing tables.")

def create_visualizations(bundle=None, output=Path("outputs/figures"), table_directory=None, **panel_options):
    data = load_panel(bundle, **panel_options)
    output = Path(output)
    table_output = (Path(table_directory) if table_directory is not None else
                    Path("outputs/tables") if output == Path("outputs/figures") else output)
    table_output.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "svg.hashsalt": "development-adoption-v1",
    })
    create_distribution_chart(data, output, table_output)
    create_group_comparisons(data, output, table_output)
    create_quality_composition(data, output, table_output)
    create_highest_segment_charts(data, output, table_output)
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

    tableau["dataset_status"] = data.attrs.get("release", {}).get("status", "PROVISIONAL_NOT_ACCEPTED")
    tableau["dataset_frozen"] = data.attrs.get("release", {}).get("dataset_frozen", False)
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

    export_path = table_output / "tableau_actual_use_provisional.csv"


    tableau[export_columns].sort_values(KEY).to_csv(
        export_path,
        index=False,
        encoding="utf-8-sig",
    )

    print(f"Exported {len(tableau)} {q2_release_label(data).lower()} Tableau rows.")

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
            f"{q2_release_label(data)} Q2 Actual AI Use, {year}\n"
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
                q2_release_note(data)
                + ""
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
                "Title": f"{q2_release_label(data)} Q2 actual AI use, {year}",
                "Description": note,
            },
        )

        plt.close(fig)
        print(f"{year}: displayed {n}/208 A–D estimates.")

    print(f"Created four {q2_release_label(data).lower()} figure files in {output}")


# Week 4: separate Q3 populations, using 2024–2025 sources only.

WEEK4_SOURCES = {
    "planned": {2024: "33100878", 2025: "33101045"},
    "reasons": {2024: "33100879", 2025: "33101046"},
    "changes": {2024: "33100881", 2025: "33101048"},
}

WEEK4_POPULATIONS = {
    "planned": "All in-scope businesses or organizations",
    "reasons": (
        "Businesses or organizations NOT planning to use AI "
        "over the next 12 months"
    ),
    "changes": (
        "Businesses or organizations planning to use AI "
        "over the next 12 months"
    ),
}

ALL_INDUSTRIES = (
    "North American Industry Classification System (NAICS), all industries"
)


WEEK4_GEOGRAPHIES = frozenset({
    "Canada", "Newfoundland and Labrador", "Prince Edward Island",
    "Nova Scotia", "New Brunswick", "Quebec", "Ontario", "Manitoba",
    "Saskatchewan", "Alberta", "British Columbia", "Yukon",
    "Northwest Territories", "Nunavut",
})
WEEK4_INDUSTRY_CODES = frozenset({
    "11", "21", "23", "31-33", "41", "44-45", "48-49", "51",
    "52", "53", "54", "56", "62", "71", "72", "81",
})


def validate_week4_members(data, table_id):
    """Require the approved geography and industry-code members, not counts alone."""
    if set(data["GEO"]) != WEEK4_GEOGRAPHIES:
        raise ValueError(f"{table_id}: unexpected geography members")
    industries = data["Business characteristics"].drop_duplicates()
    codes = industries.str.extract(r"\[([\d-]+)\]$")[0]
    if (set(codes.dropna()) != WEEK4_INDUSTRY_CODES
            or industries.nunique() != 17
            or set(industries[codes.isna()]) != {ALL_INDUSTRIES}):
        raise ValueError(f"{table_id}: unexpected industry members")


def normalize_week4_response(label, family):
    """Handle known wording changes between the two source years."""
    label = (
        label.strip()
        .replace("Artificial intelligence (AI)", "AI")
        .replace("artificial intelligence (AI)", "AI")
    )

    if family == "planned":
        if label.startswith("Yes, business plans to use "):
            return "Plans to use AI"

        if label.startswith("No, business or organization does not plan "):
            return "Does not plan to use AI"

        if label.startswith("Use of AI by ") and label.endswith(", unknown"):
            return "Unknown plans"

        # Application types have a different, conditional population.
        if label.startswith("Type of AI"):
            return None

    elif family == "reasons":
        if label.endswith(", other reason"):
            return "Other reason"

        if label == "Too expensive":
            label = "AI is too expensive"

        allowed = {
            "AI is too expensive",
            "AI is not a mature enough technology yet",
            "Lack of knowledge on the capabilities of AI",
            "Concerns about privacy or security",
            "Concerns about bias",
            "Lack of skilled workforce",
            "Lack of required data",
            "Laws and regulations prevent or restrict use of AI",
            "Previous or current use of AI did not meet expectations",
            "AI is not relevant to the goods produced or services delivered",
        }

        if label in allowed:
            return label

    elif family == "changes":
        if label.startswith("Changes business or organization will make "):
            endings = {
                "other change": "Other change",
                "unknown": "Unknown changes",
                "none": "No changes",
            }
            ending = label.rsplit(", ", 1)[-1]

            if ending in endings:
                return endings[ending]

        allowed = {
            "Train current staff to use AI",
            "Hire staff trained in AI",
            "Purchase computing power or specialized equipment",
            "Purchase cloud services or cloud storage",
            "Change data collection or data management practices",
            "Develop new workflows",
            "Use vendors or consulting services to install or integrate AI",
        }

        if label in allowed:
            return label

    raise ValueError(f"Unexpected {family} response: {label!r}")


def load_week4_data(raw_directory, family):
    """Read source cells without pooling different populations."""
    frames = []
    response_count = {"planned": 3, "reasons": 11, "changes": 10}[family]

    for year, table_id in WEEK4_SOURCES[family].items():
        path = Path(raw_directory) / f"{table_id}.csv"

        if not path.exists():
            raise FileNotFoundError(f"Required source file not found: {path}")

        data = pd.read_csv(path, encoding="utf-8-sig")
        data.columns = data.columns.str.strip()

        required = {
            "REF_DATE", "GEO", "Business characteristics",
            "UOM", "SCALAR_FACTOR", "VALUE", "STATUS",
            "VECTOR", "COORDINATE",
        }

        if not required.issubset(data.columns):
            raise ValueError(f"{table_id}: missing required columns")

        response_columns = [
            column for column in data.columns
            if column.startswith((
                "Use of artificial",
                "Reasons business",
                "Changes business",
            ))
        ]

        if len(response_columns) != 1:
            raise ValueError(f"{table_id}: ambiguous response column")

        if set(data["REF_DATE"]) != {year}:
            raise ValueError(f"{table_id}: unexpected reference year")

        response_column = response_columns[0]

        data["response"] = data[response_column].map(
            lambda value: normalize_week4_response(value, family)
        )

        # Keep 16 industry categories plus the all-industries context.
        industry_rows = data["Business characteristics"].str.contains(
            r"\[\d[\d-]*\]$",
            regex=True,
            na=False,
        )

        data = data.loc[
            (
                industry_rows
                | data["Business characteristics"].eq(ALL_INDUSTRIES)
            )
            & data["response"].notna()
        ].copy()

        validate_week4_members(data, table_id)

        keys = ["GEO", "Business characteristics", "response"]

        if data.duplicated(keys).any():
            raise ValueError(f"{table_id}: duplicate source cells")

        expected_rows = 14 * 17 * response_count

        if (
            data["GEO"].nunique() != 14
            or data["Business characteristics"].nunique() != 17
            or len(data) != expected_rows
        ):
            raise ValueError(f"{table_id}: unexpected source grid")

        if (
            not data["UOM"].eq("Percent").all()
            or not data["SCALAR_FACTOR"].eq("units").all()
        ):
            raise ValueError(f"{table_id}: unexpected units")

        quality = data["STATUS"].fillna("").astype(str)
        allowed_quality = list("ABCDEF") + ["..", "...", "x", ""]

        if not quality.isin(allowed_quality).all():
            raise ValueError(f"{table_id}: unexpected quality flag")

        values = pd.to_numeric(data["VALUE"], errors="raise")
        numeric = quality.isin(list("ABCDE"))

        if (
            not np.isfinite(values[numeric]).all()
            or not values[numeric].between(0, 100).all()
        ):
            raise ValueError(f"{table_id}: invalid numeric estimates")

        if values[~numeric].notna().any():
            raise ValueError(f"{table_id}: suppressed state has a value")

        data["Year"] = year
        data["survey_cycle"] = "Q3"
        data["family"] = family
        data["population"] = WEEK4_POPULATIONS[family]
        data["original_response"] = data[response_column]
        data["quality"] = quality
        data["published_estimate_pct"] = values

        data["primary_eligible"] = (
            numeric & quality.isin(list("ABCD"))
        )
        data["sensitivity_eligible"] = numeric

        data["primary_estimate_pct"] = values.where(
            data["primary_eligible"]
        )

        data["geography_scope"] = np.where(
            data["GEO"].eq("Canada"),
            "National context",
            "Province/Territory",
        )

        data["industry_scope"] = np.where(
            data["Business characteristics"].eq(ALL_INDUSTRIES),
            "All industries",
            "Industry",
        )

        data["source_table_id"] = table_id
        data["source_url"] = (
            "https://www150.statcan.gc.ca/t1/tbl1/en/"
            f"tv.action?pid={table_id}01"
        )
        data["dataset_status"] = "PROVISIONAL_NOT_ACCEPTED"
        data["dataset_frozen"] = False

        export_columns = [
            "GEO", "Business characteristics", "Year",
            "survey_cycle", "family", "population",
            "response", "original_response",
            "published_estimate_pct", "quality",
            "primary_eligible", "sensitivity_eligible",
            "primary_estimate_pct",
            "geography_scope", "industry_scope",
            "source_table_id", "source_url",
            "VECTOR", "COORDINATE", "UOM",
            "dataset_status", "dataset_frozen",
        ]

        frames.append(data[export_columns])

    return pd.concat(frames, ignore_index=True).sort_values(
        ["Year", "GEO", "Business characteristics", "response"]
    )

def plot_week4_comparison(
    data, category, title, filename, family,
    figure_directory, table_directory,
):
    """Use stacked bars, grouped bars, or dumbbells by population."""
    colours = {2024: "#6BAED6", 2025: "#08519C"}

    labels = sorted(data[category].unique())
    planned_summary = family == "planned" and category == "response"
    regional = category == "GEO"

    if planned_summary:
        labels = [
            "Plans to use AI",
            "Does not plan to use AI",
            "Unknown plans",
        ]

    annual = {}
    for year in [2024, 2025]:
        rows = data.loc[data["Year"].eq(year)]

        if rows.duplicated(category).any():
            raise ValueError(f"{filename}: duplicate chart categories")

        annual[year] = rows.set_index(category).reindex(labels)

        if annual[year]["quality"].isna().any():
            raise ValueError(f"{filename}: missing backing rows")

    fig, ax = plt.subplots(
        figsize=(13.66, max(7.68, len(labels) * 0.58 + 3))
    )

    if planned_summary:
        # Only stack complete, eligible published distributions.
        for year, rows in annual.items():
            if not rows["primary_eligible"].all():
                plt.close(fig)
                raise ValueError(
                    f"{year}: stacked bars require all three "
                    "categories to have A-D estimates."
                )

            total = rows["primary_estimate_pct"].sum()
            if not np.isclose(total, 100, atol=0.2, rtol=0):
                plt.close(fig)
                raise ValueError(
                    f"{year}: published categories total {total:.1f}%, "
                    "so a 100% composition chart is inappropriate."
                )

        stack_colours = ["#08519C", "#6BAED6", "#DEEBF7"]

        for position, year in enumerate([2024, 2025]):
            left = 0.0

            for label, colour in zip(labels, stack_colours):
                value = float(
                    annual[year].loc[label, "primary_estimate_pct"]
                )

                ax.barh(
                    position,
                    value,
                    left=left,
                    height=0.48,
                    color=colour,
                    edgecolor="white",
                    label=label if position == 0 else None,
                )

                if value >= 4:
                    ax.text(
                        left + value / 2,
                        position,
                        f"{value:.1f}%",
                        ha="center",
                        va="center",
                        color="white" if colour == "#08519C" else "#172A3A",
                        fontsize=12,
                        fontweight="bold",
                    )
                else:
                    ax.annotate(
                        f"{label}: {value:.1f}%",
                        (left + value / 2, position),
                        xytext=(0, 25),
                        textcoords="offset points",
                        ha="center",
                        fontsize=9,
                        arrowprops={"arrowstyle": "-", "color": "#526575"},
                    )

                left += value

        ax.set_yticks([0, 1], ["Q3 2024", "Q3 2025"])
        ax.set_ylim(1.65, -0.65)
        ax.set_xlim(0, 101)
        ax.set_xlabel("Published share of in-scope businesses (%)")
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.13),
            ncol=3,
            frameon=False,
        )
        chart_note = (
            "Published categories are stacked without rescaling; "
            "totals may differ slightly from 100% due to rounding."
        )
        left_margin = 0.15
        bottom_margin = 0.34

    else:
        positions = np.arange(len(labels))

        if regional:
            # Join only regions with eligible estimates in both years.
            paired = (
                annual[2024]["primary_eligible"]
                & annual[2025]["primary_eligible"]
            )

            ax.hlines(
                positions[paired.to_numpy()],
                annual[2024].loc[paired, "primary_estimate_pct"],
                annual[2025].loc[paired, "primary_estimate_pct"],
                color="#A6B6C4",
                linewidth=3,
                zorder=1,
            )

        for year, offset, marker in [
            (2024, -0.19, "o"),
            (2025, 0.19, "D"),
        ]:
            rows = annual[year]
            values = rows["primary_estimate_pct"]
            y_positions = positions if regional else positions + offset

            if regional:
                ax.scatter(
                    values,
                    y_positions,
                    color=colours[year],
                    marker=marker,
                    s=65,
                    label=f"Q3 {year}",
                    zorder=3,
                )
            else:
                ax.barh(
                    y_positions,
                    values,
                    height=0.34,
                    color=colours[year],
                    label=f"Q3 {year}",
                    zorder=3,
                )

            for position, (_, row) in zip(
                y_positions, rows.iterrows()
            ):
                if row["primary_eligible"]:
                    value = float(row["primary_estimate_pct"])

                    ax.annotate(
                        f"{value:.1f}%",
                        (value, position),
                        xytext=(
                            (0, -13 if year == 2024 else 12)
                            if regional else (5, 0)
                        ),
                        textcoords="offset points",
                        ha="center" if regional else "left",
                        va="center",
                        fontsize=9,
                        color="#172A3A",
                    )
                else:
                    flag = row["quality"] or "quality unknown"
                    ax.annotate(
                        f"{year}: {flag} (excluded)",
                        (0, position),
                        xytext=(5, -12 if year == 2024 else 12),
                        textcoords="offset points",
                        fontsize=8,
                        va="center",
                    )

        ax.set_yticks(
            positions,
            [textwrap.fill(label, 42) for label in labels],
            fontsize=10,
        )
        ax.set_ylim(len(labels) - 0.4, -0.6)

        eligible_values = data["primary_estimate_pct"].dropna()
        maximum = (
            float(eligible_values.max())
            if not eligible_values.empty else 0
        )

        # Leave room for labels; preserve a zero baseline.
        upper_limit = min(
            110,
            max(20, np.ceil((maximum + 5) / 10) * 10),
        )
        ax.set_xlim(0, upper_limit)
        ax.set_xlabel(
            "Published estimate (%) within the stated population"
        )
        ax.legend(loc="lower right", frameon=False)

        chart_note = (
            "Connecting lines compare independent annual regional "
            "estimates; they do not track the same businesses or "
            "establish statistically significant changes."
            if regional else
            "Responses can overlap. Bars are separate percentages "
            "within the stated population and are not stacked."
        )
        left_margin = 0.34
        bottom_margin = 0.27

    ax.set_title(
        f"{title}\nQ3 2024 and Q3 2025",
        loc="left",
        fontsize=15,
        pad=20,
    )
    ax.grid(axis="x", alpha=0.2)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    source_ids = ", ".join(WEEK4_SOURCES[family].values())
    eligible_count = int(data["primary_eligible"].sum())

    note = (
        f"Population: {WEEK4_POPULATIONS[family]}. "
        "Canada/all-industries context unless geography is listed. "
        f"{chart_note} "
        "A-D numeric estimates displayed; E (caution), F (unpublished), "
        "and unavailable values excluded. Valid zeros retained; "
        "no imputation. Descriptive comparisons; no causal conclusions. "
        "Expectations cover the next 12 months from response. "
        f"Source: Statistics Canada CSBC, tables {source_ids}. "
        f"Eligible cells: {eligible_count}/{len(data)}; "
        "these are not respondent counts. Separate Q3 context; outside the frozen Q2 development panel."
    )

    fig.text(
        0.025,
        0.025,
        textwrap.fill(note, 150),
        fontsize=9,
        va="bottom",
    )
    fig.subplots_adjust(
        left=left_margin,
        right=0.96,
        bottom=bottom_margin,
        top=0.86,
    )

    stem = Path(figure_directory) / filename
    fig.savefig(stem.with_suffix(".png"), dpi=300)

    svg_path = stem.with_suffix(".svg")
    fig.savefig(
        svg_path,
        metadata={"Date": None, "Description": note},
    )
    plt.close(fig)

    # Remove generated trailing spaces so Git's whitespace check passes.
    svg_text = svg_path.read_text(encoding="utf-8")
    svg_path.write_text(
        "\n".join(line.rstrip() for line in svg_text.splitlines()) + "\n",
        encoding="utf-8",
    )

    data.to_csv(
        Path(table_directory) / f"{filename}.csv",
        index=False,
        encoding="utf-8-sig",
    )

def create_week4_visualizations(raw_directory, figure_directory, table_directory):
    """Generate four charts and three separate Tableau exports."""
    # Validate all six sources before writing outputs.
    datasets = {
        family: load_week4_data(raw_directory, family)
        for family in WEEK4_SOURCES
    }

    figure_directory = Path(figure_directory)
    table_directory = Path(table_directory)

    figure_directory.mkdir(parents=True, exist_ok=True)
    table_directory.mkdir(parents=True, exist_ok=True)

    titles = {
        "planned": "Planned AI use | Canada",
        "reasons": "Why businesses do not plan to use AI | Canada",
        "changes": "Intended changes among businesses planning AI use | Canada",
    }

    for family, data in datasets.items():
        data.to_csv(
            table_directory / f"tableau_week4_{family}_provisional.csv",
            index=False,
            encoding="utf-8-sig",
        )

        national = data.loc[
            data["GEO"].eq("Canada")
            & data["Business characteristics"].eq(ALL_INDUSTRIES)
        ].copy()

        plot_week4_comparison(
            national,
            "response",
            titles[family],
            f"week4_{family}_canada",
            family,
            figure_directory,
            table_directory,
        )

        print(
            f"{family}: exported {len(data)} rows; "
            f"{int(data['primary_eligible'].sum())} A-D eligible."
        )

    planned = datasets["planned"]

    regional = planned.loc[
        ~planned["GEO"].eq("Canada")
        & planned["Business characteristics"].eq(ALL_INDUSTRIES)
        & planned["response"].eq("Plans to use AI")
    ].copy()

    plot_week4_comparison(
        regional,
        "GEO",
        "Planned AI use | Provinces and territories",
        "week4_planned_geography",
        "planned",
        figure_directory,
        table_directory,
    )

    print(f"Created four Week 4 charts (PNG/SVG) in {figure_directory}")
    print(f"Created three Tableau exports and four backing tables in {table_directory}")

def export_combined_dashboard(
    bundle=None,
    raw_directory=Path("data/raw"),
    output=Path("outputs/tables/tableau_dashboard_provisional.csv"),
    **panel_options,
):
    """Append populations with their own release scope; national context is not panel-frozen."""
    frames = []

    # Actual use: verified canonical Q2 panel unless an explicit bundle is selected.
    actual = load_panel(bundle, **panel_options).copy()

    actual["family"] = "actual"
    actual["population"] = (
        "All in-scope businesses or organizations within the stated "
        "geography and industry"
    )
    actual["survey_cycle"] = "Q2"
    actual["response"] = "Used AI during the previous 12 months"
    actual["original_response"] = actual["response"]

    # Use readable geography labels consistently across all families.
    actual["GEO"] = actual["original_geography"]
    actual["industry"] = actual["original_industry"]

    actual["quality"] = actual["actual_quality"].fillna("")
    actual["value_state"] = actual["actual_value_state"]
    actual["published_estimate_pct"] = actual["actual_use_pct"]

    numeric = actual["actual_value_state"].eq("numeric")

    actual["primary_eligible"] = (
        numeric & actual["quality"].isin(list("ABCD"))
    )
    actual["sensitivity_eligible"] = (
        numeric & actual["quality"].isin(list("ABCDE"))
    )
    actual["primary_estimate_pct"] = actual[
        "published_estimate_pct"
    ].where(actual["primary_eligible"])

    actual["geography_scope"] = "Province/Territory"
    actual["industry_scope"] = "Industry"
    actual["source_table_id"] = actual[
        "source_table_id"
    ].astype(str)

    actual["source_url"] = actual["source_table_id"].map(
        lambda table_id: (
            "https://www150.statcan.gc.ca/t1/tbl1/en/"
            f"tv.action?pid={table_id}01"
        )
    )

    actual["unit"] = "Percent"
    actual["dataset_status"] = actual.attrs["release"]["status"]
    actual["dataset_frozen"] = actual.attrs["release"]["dataset_frozen"]
    actual["dataset_version"] = actual.attrs["release"].get("dataset_version", "unspecified")
    actual["release_scope"] = "Q2 province/territory x industry development panel"
    frames.append(actual)

    # Official national context; separate from the 416 segment rows.
    for year, table_id in [
        (2024, "33100825"),
        (2025, "33101004"),
    ]:
        source = pd.read_csv(
            Path(raw_directory) / f"{table_id}.csv",
            encoding="utf-8-sig",
        )
        source.columns = source.columns.str.strip()

        response_columns = [
            column for column in source.columns
            if column.startswith("Use of artificial")
        ]
        if len(response_columns) != 1:
            raise ValueError(f"{table_id}: ambiguous response column")

        response_column = response_columns[0]
        response_label = (
            "Yes, business used AI for producing goods or delivering "
            "services over the last 12 months"
        )

        national = source.loc[
            source["GEO"].eq("Canada")
            & source["Business characteristics"].eq(ALL_INDUSTRIES)
            & source[response_column].str.strip().eq(response_label)
        ].copy()

        if len(national) != 1:
            raise ValueError(
                f"{table_id}: expected exactly one national actual-use row"
            )

        row = national.iloc[0]
        value = pd.to_numeric(row["VALUE"], errors="raise")
        quality = str(row["STATUS"]).strip()

        if (
            int(row["REF_DATE"]) != year
            or row["UOM"] != "Percent"
            or row["SCALAR_FACTOR"] != "units"
            or quality not in {"A", "B", "C", "D"}
            or not np.isfinite(value)
            or not 0 <= value <= 100
        ):
            raise ValueError(f"{table_id}: invalid national estimate")

        frames.append(pd.DataFrame([{
            "family": "actual",
            "population": (
                "All in-scope businesses or organizations; "
                "reported AI use during the previous 12 months"
            ),
            "GEO": "Canada",
            "industry": ALL_INDUSTRIES,
            "Year": year,
            "survey_cycle": "Q2",
            "response": "Used AI during the previous 12 months",
            "original_response": row[response_column],
            "published_estimate_pct": float(value),
            "primary_estimate_pct": float(value),
            "quality": quality,
            "value_state": "numeric",
            "primary_eligible": True,
            "sensitivity_eligible": True,
            "geography_scope": "National context",
            "industry_scope": "All industries",
            "source_table_id": table_id,
            "source_url": (
                "https://www150.statcan.gc.ca/t1/tbl1/en/"
                f"tv.action?pid={table_id}01"
            ),
            "unit": "Percent",
            "dataset_status": "PUBLISHED_CONTEXT_NOT_FROZEN",
            "dataset_frozen": False,
            "dataset_version": "not_part_of_development_panel",
            "release_scope": "Separate national Q2 context; outside panel acceptance",
        }]))

    # Planned use, reasons, and intended changes retain separate populations.
    for family in WEEK4_SOURCES:
        data = load_week4_data(
            Path(raw_directory), family
        ).copy()

        data["industry"] = data["Business characteristics"]
        data["unit"] = data["UOM"]
        data["value_state"] = data["quality"].map({
            **{flag: "numeric" for flag in "ABCDE"},
            "F": "quality_unpublished",
            "..": "unavailable",
            "...": "not_applicable",
            "x": "confidentiality_suppressed",
            "": "quality_unknown",
        })

        data["dataset_version"] = "unspecified"
        data["release_scope"] = "Separate Q3 population; outside Q2 panel acceptance"
        frames.append(data)

    columns = [
        "family",
        "population",
        "GEO",
        "industry",
        "Year",
        "survey_cycle",
        "response",
        "original_response",
        "published_estimate_pct",
        "primary_estimate_pct",
        "quality",
        "value_state",
        "primary_eligible",
        "sensitivity_eligible",
        "geography_scope",
        "industry_scope",
        "source_table_id",
        "source_url",
        "unit",
        "dataset_status",
        "dataset_frozen",
        "dataset_version",
        "release_scope",
    ]

    combined = pd.concat(
        [frame[columns] for frame in frames],
        ignore_index=True,
    )

    # Remove trailing NAICS codes from display labels consistently.
    combined["industry"] = (
        combined["industry"]
        .str.replace(r"\s*\[[\d-]+\]$", "", regex=True)
        .str.strip()
    )
    combined["GEO"] = combined["GEO"].str.strip()

    keys = [
        "family", "GEO", "industry",
        "Year", "survey_cycle", "response",
    ]

    if combined[keys].isna().any().any():
        raise ValueError("Combined dashboard export has missing keys.")

    if combined.duplicated(keys).any():
        raise ValueError("Combined dashboard export has duplicate keys.")

    if set(combined["Year"]) != {2024, 2025}:
        raise ValueError("Only 2024 and 2025 are permitted.")

    excluded = ~combined["primary_eligible"]

    if combined.loc[excluded, "primary_estimate_pct"].notna().any():
        raise ValueError("Excluded cells contain primary display values.")

    eligible_values = combined.loc[
        combined["primary_eligible"], "primary_estimate_pct"
    ]

    if (
        not np.isfinite(eligible_values).all()
        or not eligible_values.between(0, 100).all()
    ):
        raise ValueError("Invalid primary percentage values.")

    combined = combined.sort_values(keys).reset_index(drop=True)

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output, index=False, encoding="utf-8-sig")

    print(f"Created combined Tableau export: {output}")
    print(f"Total rows: {len(combined)}")
    print(combined.groupby("family").size().to_string())

    return combined



def create_findings_visualizations(output=Path('outputs/figures'), table_directory=Path('outputs/tables')):
    """Plot existing analytical outputs; never load temporal outcomes or predictions."""
    output, table_directory = Path(output), Path(table_directory)
    output.mkdir(parents=True, exist_ok=True)
    table_directory.mkdir(parents=True, exist_ok=True)
    colors = ['#315b8a', '#80aeca', '#b36225', '#71836f']

    def read(path, columns):
        frame = pd.read_csv(path)
        missing = set(columns) - set(frame)
        if missing:
            raise ValueError(f'{path}: missing columns {sorted(missing)}')
        return frame

    def save(fig, stem, frame, note):
        for chart_ax in fig.axes:
            chart_ax.margins(y=.15)
        fig.text(.04, .025, textwrap.fill(note, 130), fontsize=9, va='bottom')
        fig.tight_layout(rect=(0, .17, 1, 1))
        fig.savefig(output / f'{stem}.png', dpi=300)
        fig.savefig(output / f'{stem}.svg', metadata={'Date': None, 'Description': note})
        frame.to_csv(table_directory / f'{stem}.csv', index=False)
        plt.close(fig)
        print(f'Created {stem} (PNG/SVG and backing CSV).')

    panel = read('data/processed/cleaned_analytical_dataset.csv', KEY + ['actual_use_pct', 'actual_quality', 'actual_value_state'])
    if panel.duplicated(KEY).any():
        raise ValueError('Duplicate segment-year keys.')
    eligible = panel.loc[panel.actual_value_state.eq('numeric') & panel.actual_quality.isin(list('ABCD'))]
    matched = eligible.pivot(index=['GEO', 'NAICS'], columns='Year', values='actual_use_pct').dropna(subset=[2024, 2025])
    delta = matched[2025] - matched[2024]
    counts = pd.DataFrame({'direction': ['Increased', 'Unchanged', 'Decreased'], 'n': [(delta > 1e-10).sum(), (delta.abs() <= 1e-10).sum(), (delta < -1e-10).sum()]})
    counts['percentage'] = counts.n / len(matched) * 100
    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(counts.direction, counts.n, color=colors[:3])
    ax.bar_label(bars, labels=[f'{n} ({p:.1f}%)' for n, p in zip(counts.n, counts.percentage)], padding=5)
    ax.set_ylim(0, max(counts.n) * 1.2)
    ax.set_ylabel('Matched segments')
    ax.set_title('Direction of Actual AI Adoption Change, 2024–2025')
    save(fig, 'matched_adoption_change_direction', counts, f'A–D estimates at both endpoints; n={len(matched)} matched province/territory × industry segments. Direction uses published estimates with numerical tolerance 1e-10 pp; no statistical significance or causal claim. Source: cleaned analytical dataset. This descriptive sample may differ from model eligibility.')

    metrics = read('outputs/tables/o1_4_nested_model_metrics.csv', ['sample', 'model', 'n', 'r2', 'adjusted_r2'])
    metrics = metrics.loc[metrics['sample'].eq('primary_AD')].sort_values('model')
    if metrics.empty or metrics['model'].duplicated().any() or metrics.n.nunique() != 1:
        raise ValueError('Regression comparison requires unique models and one common sample size.')
    labels = {'M0': 'Prior use', 'M1': 'Prior use + region', 'M2': 'Prior use + industry', 'M3': 'Prior use + region + industry'}
    fig, ax = plt.subplots(figsize=(11, 6))
    x = np.arange(len(metrics))
    for offset, column, label, color in [(-.18, 'r2', 'R²', colors[0]), (.18, 'adjusted_r2', 'Adjusted R²', colors[1])]:
        bars = ax.bar(x + offset, metrics[column], .36, label=label, color=color)
        ax.bar_label(bars, fmt='%.3f', padding=3)
    ax.set_xticks(x, [labels.get(m, m) for m in metrics.model], rotation=12)
    ax.set_ylabel('Explained variation')
    ax.set_title('Explained Variation Across Regression Specifications')
    ax.legend()
    save(fig, 'regression_explained_variation', metrics, f'Primary A–D sample; n={int(metrics.n.iloc[0])}. In-sample descriptive OLS fit; R² does not measure held-out prediction accuracy. Aggregate associations only. Source: o1_4_nested_model_metrics.csv.')

    regional = read('outputs/model_results/development/group_metrics.csv', ['data_kind', 'sample', 'model', 'group_type', 'group_code', 'n', 'mae_pp', 'rmse_pp'])
    regional = regional.loc[regional.data_kind.eq('ACCEPTED_DEVELOPMENT_2024_2025') & regional['sample'].eq('primary_AD') & regional.group_type.eq('geography')].copy()
    geo_names = {10:'NL',11:'PE',12:'NS',13:'NB',24:'QC',35:'ON',46:'MB',47:'SK',48:'AB',59:'BC',60:'YT',61:'NT',62:'NU'}
    fig, axes = plt.subplots(2, 1, figsize=(13, 9), sharex=True)
    for ax, metric in zip(axes, ['mae_pp', 'rmse_pp']):
        wide = regional.pivot(index='group_code', columns='model', values=metric).sort_index()
        if wide.empty or wide.isna().any().any():
            raise ValueError('Incomplete regional model comparison.')
        wide.plot.bar(ax=ax, color=colors, width=.8)
        ax.set_ylabel(metric.upper().replace('_PP', '') + ' (pp)')
        ax.set_xlabel('Province/territory')
        ax.set_xticklabels([geo_names.get(int(code), str(code)) for code in wide.index], rotation=0)
        ax.grid(axis='y', alpha=.2)
    axes[0].set_title('Regional Holdout Prediction Errors, 2024–2025')
    axes[1].get_legend().remove()
    save(fig, 'regional_holdout_prediction_errors', regional, 'Primary A–D development sample. MAE and RMSE summarize held-out segment predictions by region; lower is better. Regional sample sizes vary (see backing CSV). Model names follow the existing evaluation outputs. Source: development/group_metrics.csv.')

    sensitivity = read('outputs/model_results/development/sample_sensitivity.csv', ['data_kind', 'model', 'comparison', 'n', 'mae_pp', 'rmse_pp'])
    sensitivity = sensitivity.loc[sensitivity.data_kind.eq('ACCEPTED_DEVELOPMENT_2024_2025') & sensitivity.comparison.isin(['primary_fit_common_pairs', 'sensitivity_fit_common_pairs'])].copy()
    fig, axes = plt.subplots(1, 2, figsize=(12, 6))
    for ax, metric in zip(axes, ['mae_pp', 'rmse_pp']):
        wide = sensitivity.pivot(index='model', columns='comparison', values=metric)
        if wide.empty or wide.isna().any().any():
            raise ValueError('Incomplete common-pair sensitivity comparison.')
        wide = wide.rename(columns={'primary_fit_common_pairs': 'A–D fit', 'sensitivity_fit_common_pairs': 'A–E fit'})
        wide.plot.bar(ax=ax, color=colors[:2], rot=15)
        ax.set_ylabel(metric.upper().replace('_PP', '') + ' (pp)')
        ax.set_xlabel('Model')
    fig.suptitle('Model Performance Under Alternative Quality Rules')
    save(fig, 'model_performance_quality_sensitivity', sensitivity, 'Both fits evaluated on the same common pairs, isolating the effect of admitting E-rated training estimates from changes in the evaluation sample. E estimates require caution. Lower error is better. Source: development/sample_sensitivity.csv.')

    temporal = read('outputs/model_results/temporal_2026/temporal_metrics.csv', ['model', 'dimension', 'group', 'n', 'mae_pp', 'rmse_pp'])
    temporal = temporal.loc[temporal.dimension.eq('pooled') & temporal['group'].eq('all')].copy()
    if temporal.empty or temporal.model.duplicated().any() or temporal.n.nunique() != 1:
        raise ValueError('Temporal chart requires unique pooled models and a common sample size.')
    fig, ax = plt.subplots(figsize=(10, 6))
    temporal.set_index('model')[['mae_pp', 'rmse_pp']].rename(columns={'mae_pp': 'MAE', 'rmse_pp': 'RMSE'}).plot.bar(ax=ax, color=colors[:2], rot=0)
    for container in ax.containers:
        ax.bar_label(container, fmt='%.3f', padding=3)
    ax.set_ylabel('Prediction error (pp)')
    ax.set_xlabel('Model')
    ax.set_title('Temporal Prediction Errors, 2025–2026')
    save(fig, 'temporal_prediction_errors_2026', temporal, f'Pooled evaluation; n={int(temporal.n.iloc[0])} matched segments. Lower error is better. Only aggregate error metrics are displayed; no 2026 outcomes or individual predictions are loaded. Source: temporal_2026/temporal_metrics.csv.')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate release-aware Q2 and separate provisional Q3 visualizations."
    )

    parser.add_argument(
        "--bundle",
        type=Path,
        default=None,
        help="Explicit historical bundle; omitted uses canonical data/processed files.",
    )
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--week4", action="store_true")
    parser.add_argument("--findings", action="store_true", help="Create five report figures from existing analytical outputs.")
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument(
        "--tables",
        type=Path,
        default=None,
        help="Backing-table destination. Custom Q2 --output also contains tables unless overridden.",
    )

    parser.add_argument("--combined-dashboard", action="store_true")

    parser.add_argument("--panel-path", type=Path)
    parser.add_argument("--lineage-path", type=Path)
    parser.add_argument("--manifest-path", type=Path)

    args = parser.parse_args()
    panel_options = dict(panel_path=args.panel_path, lineage_path=args.lineage_path,
                         manifest_path=args.manifest_path)

    if sum([args.week4, args.combined_dashboard, args.findings]) > 1:
        parser.error("Choose only one of --week4, --combined-dashboard, or --findings.")

    if args.findings:
        create_findings_visualizations(args.output or Path("outputs/figures"), args.tables or Path("outputs/tables"))
    elif args.combined_dashboard:
        export_combined_dashboard(
            bundle=args.bundle,
            **panel_options,
            raw_directory=args.raw,
            output=args.output or Path(
                "outputs/tables/tableau_dashboard_provisional.csv"
            ),
        )
    elif args.week4:
        create_week4_visualizations(
            args.raw,
            args.output or Path("outputs/figures"),
            args.tables or Path("outputs/tables"),
        )
    else:
        create_visualizations(
            args.bundle,
            args.output or Path("outputs/figures"),
            table_directory=args.tables,
            **panel_options,
        )