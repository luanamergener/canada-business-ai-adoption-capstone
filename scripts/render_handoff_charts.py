"""Render human-readable views of verified development exports, without fitting."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import os
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.text import Text
import numpy as np

SAMPLES = ("primary_AD", "sensitivity_AE")
COLORS = ("#2166ac", "#555555")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def table(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def render(result_dir, output_dir):
    result, output = Path(result_dir), Path(output_dir)
    if output.exists():
        raise ValueError("Choose a fresh presentation directory")
    source_manifest = json.loads((result / "manifest.json").read_text())
    for name, expected in source_manifest["output_sha256"].items():
        if digest(result / name) != expected:
            raise ValueError("Result fingerprint mismatch: " + name)
    if source_manifest["data_kind"] != "ACCEPTED_DEVELOPMENT_2024_2025" or source_manifest["years"] != [2024, 2025]:
        raise ValueError("Presentation requires accepted development-only results")
    coefficients = table(result / "linear_coefficients.csv")
    comparisons = table(result / "model_comparison.csv")
    summaries = []
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".handoff-presentation-", dir=output.parent) as temp:
        stage = Path(temp) / "bundle"
        stage.mkdir()

        def save(fig, name, backing):
            fig.canvas.draw()
            visible = [t for t in fig.findobj(Text) if t.get_visible() and t.get_text().strip()]
            minimum = min(t.get_fontsize() for t in visible)
            if minimum < 11:
                raise ValueError("Presentation text below declared size")
            renderer = fig.canvas.get_renderer()
            width, height = fig.canvas.get_width_height()
            clipped = []
            for t in visible:
                box = t.get_window_extent(renderer)
                if box.x0 < -1 or box.y0 < -1 or box.x1 > width + 1 or box.y1 > height + 1:
                    clipped.append(t.get_text())
            if clipped:
                raise ValueError("Text outside canvas: " + repr(clipped))
            for extension in ("png", "svg"):
                path = stage / (name + "." + extension)
                fig.savefig(path, dpi=300)
                if extension == "svg":
                    path.write_bytes(b"\n".join(line.rstrip(b" \t\r") for line in path.read_bytes().split(b"\n")))
            summaries.append({"figure": name, "minimum_font_pt": minimum,
                              "size_inches": list(map(float, fig.get_size_inches())), "dpi": 300,
                              "text_clipping_check": "PASSED", "backing_values": backing})
            plt.close(fig)

        with plt.rc_context({"font.size": 12, "axes.titlesize": 13, "axes.labelsize": 12,
                             "xtick.labelsize": 12, "ytick.labelsize": 12, "svg.fonttype": "none"}):
            for field, title in (("geography_code", "Regions"), ("industry_code", "Industries")):
                rows = [r for r in coefficients if r["term"] == field]
                sample_n = {}
                for sample in SAMPLES:
                    sizes = {int(r["n_fit"]) for r in rows if r["sample"] == sample}
                    if len(sizes) != 1:
                        raise ValueError("Inconsistent full-fit sample size")
                    sample_n[sample] = sizes.pop()
                keys = list(dict.fromkeys(r["code"] for r in rows))
                by_key = {(r["sample"], r["code"]): r for r in rows}
                if len(rows) != len(keys) * 2 or any((s, key) not in by_key for s in SAMPLES for key in keys):
                    raise ValueError("Incomplete sample/category coefficient grid")
                fig = plt.figure(figsize=(11, 9))
                ax = fig.add_axes((.43, .18, .49, .68))
                labels, points = [], []
                for pos, key in enumerate(keys):
                    primary, sensitivity = [by_key[(sample, key)] for sample in SAMPLES]
                    small = any(int(row["n_group"]) < 5 for row in (primary, sensitivity))
                    label = key + "  " + primary["label"] + (" *" if small else "")
                    labels.append("\n".join(textwrap.wrap(label, width=44)))
                    ax.text(1.025, pos, primary["n_group"] + " / " + sensitivity["n_group"],
                            transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=12)
                    for sample, color, marker, offset in zip(SAMPLES, COLORS, ("o", "D"), (-.13, .13)):
                        row = by_key[(sample, key)]
                        estimate = float(row["estimate"]) if row["estimate"] != "" else None
                        if estimate is not None:
                            ax.scatter(estimate, pos + offset, color=color, marker=marker, s=39, zorder=3)
                        points.append({"sample": sample, "code": key, "estimate": estimate,
                                       "n": int(row["n_group"]), "status": row["status"], "label": row["label"]})
                ax.set_yticks(range(len(keys)), labels)
                ax.set_ylim(len(keys) - .5, -.5)
                ax.axvline(0, color="#999999", linestyle="--", linewidth=1)
                ax.grid(axis="x", color="#e2e7eb", linewidth=.7)
                ax.set_axisbelow(True)
                ax.set_xlabel("Adjusted difference in 2025 adoption (percentage points)")
                ax.text(1.14, 1.025, "n: A-D / A-E", transform=ax.transAxes, fontsize=11, ha="right")
                fig.text(.025, .965, title + ": adjusted Linear coefficients", fontsize=16, weight="bold")
                fig.legend(handles=[Line2D([], [], marker="o", linestyle="", color=COLORS[0], label=f"Primary A-D (n={sample_n[SAMPLES[0]]})"),
                                    Line2D([], [], marker="D", linestyle="", color=COLORS[1], label=f"Sensitivity A-E (n={sample_n[SAMPLES[1]]})")],
                           loc="upper right", bbox_to_anchor=(.985, .94), ncol=2, frameon=False, fontsize=12)
                reference = rows[0]["reference_label"] + " (" + rows[0]["reference_code"] + ")"
                ref_lines = textwrap.wrap("Reference: " + reference + ".", width=108)
                note = "\n".join(ref_lines + [
                    "Controls: 2024 actual adoption and the other categorical dimension. Reference zeros are coding identities.",
                    "* At least one sample has n < 5. Points are descriptive coefficients; no confidence intervals or significance claims.",
                    "Source: accepted Statistics Canada development panel, 2024-2025. Full pairwise contrasts are in the CSV table."])
                fig.text(.025, .035, note, fontsize=11, ha="left", va="bottom", linespacing=1.3)
                save(fig, "linear_coefficients_" + field, points)

            models = ("training_mean", "persistence", "linear", "ridge")
            display = ("Training mean", "Persistence", "Linear", "Ridge")
            fig, axes = plt.subplots(1, 2, figsize=(11, 8), constrained_layout=True)
            maximum = max(float(r["rmse_pp"]) for r in comparisons) * 1.20
            backing = []
            for ax, sample, title in zip(axes, SAMPLES, ("Primary A-D", "Sensitivity A-E")):
                by_model = {r["model"]: r for r in comparisons if r["sample"] == sample}
                if set(by_model) != set(models) or len({r["n"] for r in by_model.values()}) != 1:
                    raise ValueError("Unmatched model-comparison sample")
                positions = np.arange(len(models))
                for field, color, offset, label in (("mae_pp", "#2166ac", -.18, "MAE"),
                                                     ("rmse_pp", "#657887", .18, "RMSE")):
                    values = [float(by_model[m][field]) for m in models]
                    ax.barh(positions + offset, values, height=.32, color=color, label=label)
                    for position, value in zip(positions + offset, values):
                        ax.text(value + .09, position, f"{value:.3f}", va="center", fontsize=11)
                ax.set_yticks(positions, display)
                ax.invert_yaxis()
                ax.set_xlim(0, maximum)
                ax.set_xticks(np.arange(0, maximum, 2))
                ax.set_title(title + " (n=" + next(iter(by_model.values()))["n"] + ")")
                ax.set_xlabel("Held-out error (percentage points)")
                ax.grid(axis="x", color="#e2e7eb")
                ax.set_axisbelow(True)
                ax.legend(frameon=False, loc="lower right", fontsize=12)
                backing += [{"sample": sample, "model": m, "n": int(by_model[m]["n"]),
                             "mae_pp": float(by_model[m]["mae_pp"]), "rmse_pp": float(by_model[m]["rmse_pp"])}
                            for m in models]
            fig.suptitle("Predictive comparison on matched regional holdouts", fontsize=16)
            fig.supxlabel("Note. Lower errors are better. A-D and A-E are separate samples; compare models within each panel.\n"
                          "Training-only preprocessing; Ridge uses inner regional holdouts. This is not the 2026 temporal test.\n"
                          "Source: accepted Statistics Canada development panel, 2024-2025. Raw predictions are not clipped.", fontsize=11)
            save(fig, "model_comparison", backing)
        manifest = {"schema": "week4-handoff-presentation-v1", "scope": "2024-2025 development only",
                    "source_model_manifest_sha256": digest(result / "manifest.json"),
                    "script_sha256": digest(__file__), "matplotlib": matplotlib.__version__,
                    "figures": summaries,
                    "output_sha256": {f.name: digest(f) for f in sorted(stage.iterdir())}}
        (stage / "presentation_manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
        if output.exists():
            raise ValueError("Destination appeared during rendering")
        os.rename(stage, output)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("result_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    result = render(args.result_dir, args.output_dir)
    print(json.dumps({"status": "PASSED", "figures": len(result["figures"]),
                      "minimum_font_pt": min(f["minimum_font_pt"] for f in result["figures"])}))
