"""W1-07 coverage figures and tables.

Builds the quality-flag distribution table for the Q2 actual-use coverage
universe from the validated W1-01 reconciliation output. Standard library only.

Input:  outputs/coverage/coverage_reconciliation.json (W1-01, Fernando Vera)
Output: outputs/tables/quality_flag_distribution.csv
        outputs/tables/quality_flag_distribution.md

The input contains counts only; no adoption values are read or written.
Usage (from the repository root):
    python -B src/coverage_figures.py
    python -B src/coverage_figures.py --crosscheck outputs/tables/selection_quality.csv
"""

import argparse
import csv
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

# Pinned input: W1-01 reconciliation at PR 5 head commit. A changed file must be
# reviewed explicitly; the script fails rather than silently accepting new counts.
INPUT_PATH = Path("outputs/coverage/coverage_reconciliation.json")
INPUT_SHA256 = "fcb9df2e51ac9e651efb5aa40031794a5e82941f4861aeb2c96547becf6f1f99"
INPUT_COMMIT = "ec9965da1a4e4f9e3093fc09363beaf31c78915f"

YEARS = ("2024", "2025", "2026")
DENOMINATOR = 208  # 13 provinces/territories x 16 industries per Q2 survey year

# Flag, interpretation, standard-error band, project treatment (W1-04 measurement note, section 6).
FLAGS = [
    ("A", "Excellent", "0 to <2.5", "Primary and sensitivity"),
    ("B", "Very good", "2.5 to <5", "Primary and sensitivity"),
    ("C", "Good", "5 to <7.5", "Primary and sensitivity"),
    ("D", "Acceptable", "7.5 to <10", "Primary and sensitivity"),
    ("E", "Use with caution", "10 to <15", "Sensitivity only"),
    ("F", "Too unreliable to publish", ">=15", "No estimate; not reconstructed"),
    ("..", "Unavailable for reference period", "-", "Reason preserved"),
    ("x", "Confidentiality suppression", "-", "Not reconstructed"),
    ("...", "Not applicable", "-", "Preserved separately"),
    ("X", "Source row absent", "-", "Not invented"),
]
EXPECTED_FLAGS = {"A", "B", "C", "D", "E", "F", ".."}

# Fixed controls from docs/W1-01_coverage_methodology.md (approved snapshot).
CONTROLS = {"A-D": 527, "E": 65, "F": 28, "..": 4, "numeric": 592, "zeros": 113}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_counts(path):
    """Read and validate per-year counts. Returns {year: {flag: n}} plus memo rows."""
    digest = sha256(path)
    if digest != INPUT_SHA256:
        raise ValueError(f"{path} does not match the pinned W1-01 reconciliation "
                         f"(expected {INPUT_SHA256[:12]}, found {digest[:12]}). Review the change "
                         "and update INPUT_SHA256 and INPUT_COMMIT explicitly.")
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not data.get("validation_passed"):
        raise ValueError("W1-01 reconciliation does not report validation_passed = true")
    counts, memo = {}, {}
    for year in YEARS:
        y = data["by_year"][year]
        flags = dict(y["quality_flags"])
        unexpected = set(flags) - EXPECTED_FLAGS
        if unexpected:
            raise ValueError(f"{year}: unexpected quality flags {sorted(unexpected)}")
        if y["candidate_keys"] != DENOMINATOR:
            raise ValueError(f"{year}: candidate keys {y['candidate_keys']} != {DENOMINATOR}")
        flags = {f: flags.get(f, 0) for f, *_ in FLAGS}
        flags["X"] = y["candidate_keys"] - y["source_rows"]
        classes = y["coverage_classes"]
        a_d = sum(flags[f] for f in "ABCD")
        checks = {
            "flags sum to denominator": sum(flags.values()) == DENOMINATOR,
            "A+B+C+D equals A-D class": a_d == classes.get("quality_A_D", 0) == y["retained_primary"],
            "E equals E class": flags["E"] == classes.get("quality_E", 0),
            "F equals F class": flags["F"] == classes.get("unreliable_F", 0),
            ".. equals unavailable class": flags[".."] == classes.get("unavailable", 0),
            "X equals structurally absent class": flags["X"] == classes.get("structurally_absent", 0),
            "numeric equals A-D + E": y["numeric_available"] == a_d + flags["E"] == y["retained_sensitivity"],
        }
        failed = [name for name, ok in checks.items() if not ok]
        if failed:
            raise ValueError(f"{year}: failed checks: {failed}")
        counts[year] = flags
        memo[year] = {"numeric": y["numeric_available"], "zeros": y["published_zeros"]}
    totals = {
        "A-D": sum(counts[y][f] for y in YEARS for f in "ABCD"),
        "E": sum(counts[y]["E"] for y in YEARS),
        "F": sum(counts[y]["F"] for y in YEARS),
        "..": sum(counts[y][".."] for y in YEARS),
        "numeric": sum(memo[y]["numeric"] for y in YEARS),
        "zeros": sum(memo[y]["zeros"] for y in YEARS),
    }
    if totals != CONTROLS:
        raise ValueError(f"Totals {totals} differ from W1-01 controls {CONTROLS}")
    if totals["zeros"] != data["published_zeros"] or totals["numeric"] != data["numeric_available"]:
        raise ValueError("Per-year memo rows do not reconcile with the W1-01 totals")
    return counts, memo


def crosscheck(counts, path):
    """Compare with the W1-03 selection_quality.csv (Villarreal); report, do not alter."""
    other = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            other[(row["Year"], row["actual_quality"])] = int(row["candidate_cells"])
    diffs = [(y, f, counts[y][f], other.get((y, f), 0))
             for y in YEARS for f in EXPECTED_FLAGS if counts[y][f] != other.get((y, f), 0)]
    if diffs:
        raise ValueError(f"W1-01 and W1-03 quality counts differ: {diffs}")
    return "W1-01 and W1-03 quality counts agree for all flags and years"


def pct(n):
    """Percentage of the annual denominator, one decimal, rounding halves up (13/208 = 6.25 -> 6.3)."""
    value = Decimal(100 * n) / Decimal(DENOMINATOR)
    return str(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def write_csv(counts, out):
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["survey_year", "quality_flag", "interpretation", "se_band", "project_treatment",
                    "segment_year_keys", "denominator", "percent"])
        for year in YEARS:
            for flag, interp, band, treat in FLAGS:
                n = counts[year][flag]
                w.writerow([year, flag, interp, band, treat, n, DENOMINATOR, pct(n)])


def cell(n):
    return f"{n} ({pct(n)})"


def write_markdown(counts, memo, out):
    rows = ["| Flag | Interpretation | Project treatment | 2024 | 2025 | 2026 | Total |",
            "|---|---|---|---|---|---|---|"]
    def line(label, interp, treat, values, bold=False):
        total = sum(values)
        vals = [cell(v) for v in values] + [str(total)]
        if bold:
            label, vals = f"**{label}**", [f"**{v}**" for v in vals]
        rows.append(f"| {label} | {interp} | {treat} | " + " | ".join(vals) + " |")
    for flag, interp, band, treat in FLAGS[:4]:
        line(flag, f"{interp} (SE {band})", treat, [counts[y][flag] for y in YEARS])
    line("A–D", "Primary single-year coverage", "Primary and sensitivity", [sum(counts[y][f] for f in "ABCD") for y in YEARS], bold=True)
    for flag, interp, band, treat in FLAGS[4:]:
        label = f"{interp} (SE {band.replace('>=', '≥ ')})" if band != "-" else interp
        line(f"`{flag}`" if flag in ("..", "...") else flag, label, treat, [counts[y][flag] for y in YEARS])
    rows.append("| **Total** | Candidate segment-year keys | | " +
                " | ".join(f"**{DENOMINATOR}**" for _ in YEARS) + f" | **{DENOMINATOR * 3}** |")
    rows.append("| *Memo* | Numeric estimates (A–E) | | " +
                " | ".join(cell(memo[y]["numeric"]) for y in YEARS) +
                f" | {sum(memo[y]['numeric'] for y in YEARS)} |")
    rows.append("| *Memo* | Published zeros (valid estimates, not a quality class) | | " +
                " | ".join(str(memo[y]["zeros"]) for y in YEARS) +
                f" | {sum(memo[y]['zeros'] for y in YEARS)} |")
    note = (
        "*Note.* Provisional: built from W1-01 outputs pending peer review. Measure: published "
        "estimates of the share of businesses and organizations reporting AI use to produce goods or "
        "deliver services in the previous 12 months (Q2 CSBC); each estimate refers to the in-scope "
        "employer-establishment population of its segment (W1-04). "
        "Cells show segment-year keys, n (% of 208). Each Q2 survey year has 208 candidate "
        "keys (13 provinces/territories × 16 industries); 624 across the three years. These are "
        "single-year coverage counts, not transition pairs: primary 2024→2025 and 2025→2026 "
        "transition samples (156 and 146 pairs of 208) are defined in W1-02. Quality letters are "
        "standard-error (SE) bands on the percentage scale, not coefficients of variation (W1-04). "
        "Because the standard error of a proportion depends on the proportion itself, shifts in the "
        "letter distribution across years should not be read solely as changes in survey quality. "
        "F denotes estimates too unreliable to be published, which Statistics Canada suppresses for "
        "quality reasons; confidentiality suppression (x), not-applicable "
        "cells (...) and absent source rows (X) do not occur in this scope. Published zeros are valid numeric estimates. "
        "2026 entries are quality and availability metadata only; no adoption values are shown. "
        "Source: Statistics Canada, Tables 33-10-0825-01, 33-10-1004-01 and 33-10-1167-01 "
        "(Statistics Canada, 2024e, 2025g, 2026g); W1-01 coverage reconciliation "
        f"(commit {INPUT_COMMIT[:12]})."
    )
    title = ("**Table N**\n\n*Quality Flags of Q2 Actual-Use Estimates by Survey Year, "
             "Provinces/Territories × Industries, 2024–2026*\n\n")
    Path(out).write_text(title + "\n".join(rows) + "\n\n" + note + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", default=str(INPUT_PATH))
    parser.add_argument("--output-dir", default="outputs/tables")
    parser.add_argument("--crosscheck", help="optional W1-03 selection_quality.csv")
    args = parser.parse_args()
    counts, memo = load_counts(args.input)
    if args.crosscheck:
        print(crosscheck(counts, args.crosscheck))
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(counts, out / "quality_flag_distribution.csv")
    write_markdown(counts, memo, out / "quality_flag_distribution.md")
    print(f"Wrote {out / 'quality_flag_distribution.csv'} and {out / 'quality_flag_distribution.md'}")


if __name__ == "__main__":
    main()
