"""W1-07 coverage figures and tables.

1. Quality-flag distribution table (Taiga #48), from the validated W1-01
   reconciliation output. Standard library only.
2. coverage_figures.pdf (Taiga #49): compiles the Week 1 coverage figures
   (W1-01 heatmap; W1-03 retention figures) and the quality-flag table with
   APA-style numbering, titles and notes. Requires the pinned packages in
   src/requirements_w1_07.txt (reportlab, svglib).

Inputs are pinned by SHA-256 and source commit; the script fails rather than
silently accepting a changed input. Only counts and quality metadata are read;
no adoption values are read or written.

Outputs: outputs/tables/quality_flag_distribution.csv
         outputs/tables/quality_flag_distribution.md
         outputs/figures/coverage_figures.pdf

Usage (from the repository root):
    python -B src/coverage_figures.py
    python -B src/coverage_figures.py --tables-only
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


def table_note():
    """Note for the quality-flag table, shared by the Markdown and PDF outputs."""
    return (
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
    note = table_note()
    title = ("**Table N**\n\n*Quality Flags of Q2 Actual-Use Estimates by Survey Year, "
             "Provinces/Territories × Industries, 2024–2026*\n\n")
    Path(out).write_text(title + "\n".join(rows) + "\n\n" + note + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# Taiga #49: coverage_figures.pdf
# ---------------------------------------------------------------------------

PDF_PATH = Path("outputs/figures/coverage_figures.pdf")
TABLE_TITLE = ("Quality Flags of Q2 Actual-Use Estimates by Survey Year, "
               "Provinces/Territories × Industries, 2024–2026")
SOURCES_Q2 = ("Statistics Canada, Tables 33-10-0825-01, 33-10-1004-01 and 33-10-1167-01 "
              "(Statistics Canada, 2024e, 2025g, 2026g)")

W1_01_COMMIT = INPUT_COMMIT                                  # PR 5, Vera
W1_03_COMMIT = "00d33243084edf01fd1fd41cb48b34aa76120813"    # PR 1, Villarreal

# Pinned figure and backing-table inputs (hashes match the owners' manifests).
PDF_INPUTS = {
    "heatmap": ("outputs/coverage/coverage_heatmap.svg",
                "74e117891118b150313886bf32521401c00b6688cba8b759a2bb27ef911a0238", W1_01_COMMIT),
    "geo_png": ("outputs/figures/geographic_selection.png",
                "855d4c34c8c80a65f73d5f34d7b33ffc165202a68fa23908bb9a34f21d4cf399", W1_03_COMMIT),
    "ind_png": ("outputs/figures/industry_selection.png",
                "d69f6b7d17c0ba8de7e139e369f97fbbc73478155f00bfb00f2dad738fce7e71", W1_03_COMMIT),
    "counts": ("outputs/tables/selection_counts.csv",
               "286f66537902224e17ab0199f9ac5af3c9cae0b8a0a2eb11ebe915a766c61ad8", W1_03_COMMIT),
    "geo_csv": ("outputs/tables/selection_geography.csv",
                "8711bdee341fcbd180815f18406fdb56c214eb1f3291d71cc849185e2ceae2de", W1_03_COMMIT),
    "ind_csv": ("outputs/tables/selection_industry.csv",
                "955523982021d020774fd164e78340ac47762629b90bf47e3c769bd2619c2dfb", W1_03_COMMIT),
}
TRANSITIONS = {"2025": "2024 to 2025", "2026": "2025 to 2026"}

# APA 7 references for the in-text citations, verbatim from the W1-05 source register (Antonio).
REFERENCES = [
    ("Statistics Canada. (2024e). <i>Use of artificial intelligence by businesses and organizations in producing "
     "goods or delivering services over the last 12 months, second quarter of 2024</i> (Table 33-10-0825-01) "
     "[Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501"),
    ("Statistics Canada. (2025g). <i>Use of artificial intelligence by businesses and organizations in producing "
     "goods or delivering services over the last 12 months, second quarter of 2025</i> (Table 33-10-1004-01) "
     "[Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401"),
    ("Statistics Canada. (2026g). <i>Use of artificial intelligence by businesses and organizations in producing "
     "goods or delivering services over the last 12 months, second quarter of 2026</i> (Table 33-10-1167-01) "
     "[Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310116701"),
]


def check_pdf_inputs():
    for key, (path, expected, commit) in PDF_INPUTS.items():
        if not Path(path).is_file():
            raise FileNotFoundError(f"{path} not found. It is provided by commit {commit[:12]}; "
                                    "merge or check out that work before building the PDF.")
        digest = sha256(path)
        if digest != expected:
            raise ValueError(f"{path} does not match the pinned version (expected {expected[:12]}, "
                             f"found {digest[:12]}). Review the change and update PDF_INPUTS explicitly.")


def load_retention():
    """Read W1-03 retention counts and check them against the per-group tables."""
    def rows(key):
        with open(PDF_INPUTS[key][0], newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    totals = {r["target_year"]: {k: int(r[k]) for k in ("candidate_pairs", "retained_pairs",
                                                         "numeric_pairs", "excluded_pairs")}
              for r in rows("counts")}
    if set(totals) != set(TRANSITIONS):
        raise ValueError(f"Unexpected transitions in selection_counts.csv: {sorted(totals)}")
    for year, t in totals.items():
        if t["candidate_pairs"] != DENOMINATOR or t["retained_pairs"] + t["excluded_pairs"] != DENOMINATOR:
            raise ValueError(f"{year}: retained + excluded pairs do not equal {DENOMINATOR}")
        for key, groups, per_group in (("geo_csv", 13, 16), ("ind_csv", 16, 13)):
            sel = [r for r in rows(key) if r["target_year"] == year]
            if len(sel) != groups or any(int(r["candidate_pairs"]) != per_group for r in sel):
                raise ValueError(f"{year}: {key} does not have {groups} groups of {per_group} pairs")
            if sum(int(r["retained_pairs"]) for r in sel) != t["retained_pairs"]:
                raise ValueError(f"{year}: {key} retained pairs do not sum to {t['retained_pairs']}")
    return totals


def build_pdf(counts, memo, out):
    """Compile the Week 1 coverage figures and the quality-flag table (Taiga #49)."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate,
                                    PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
    from svglib.svglib import svg2rlg

    check_pdf_inputs()
    retention = load_retention()

    font, bold, italic = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
    body = ParagraphStyle("body", fontName=font, fontSize=10, leading=13, alignment=TA_LEFT)
    small = ParagraphStyle("small", parent=body, fontSize=9, leading=11.5)
    cellstyle = ParagraphStyle("cell", parent=body, fontSize=8.5, leading=10)
    h1 = ParagraphStyle("h1", parent=body, fontName=bold, fontSize=16, leading=20, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=body, fontName=bold, fontSize=11, leading=14, spaceBefore=10, spaceAfter=3)
    label = ParagraphStyle("label", parent=body, fontName=bold, spaceAfter=6)
    title = ParagraphStyle("title", parent=body, fontName=italic, spaceAfter=8)

    def esc(text):
        # Standard PDF fonts (WinAnsi) have no arrow glyph; spell it out so copied text stays correct.
        text = text.replace("→", " to ")
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def note(text):
        return Paragraph("<i>Note.</i> " + esc(text), small)

    def short(commit):
        return commit[:12]

    margin = inch
    portrait_size, landscape_size = letter, landscape(letter)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(colors.HexColor("#5b6770"))
        w, _ = canvas._pagesize
        canvas.drawString(margin, 0.6 * inch, "DAMO 699 Group 3 · W1-07 coverage figures · Provisional")
        canvas.drawRightString(w - margin, 0.6 * inch, f"Page {doc.page}")
        canvas.restoreState()

    doc = BaseDocTemplate(str(out), pagesize=portrait_size, leftMargin=margin, rightMargin=margin,
                          topMargin=margin, bottomMargin=margin, invariant=1,
                          title="W1-07 Coverage Figures (provisional)",
                          author="DAMO 699 Group 3", subject="Week 1 coverage and quality figures",
                          creator="src/coverage_figures.py")
    pw, ph = portrait_size
    lw, lh = landscape_size
    doc.addPageTemplates([
        PageTemplate("portrait", frames=[Frame(margin, margin, pw - 2 * margin, ph - 2 * margin, id="p")],
                     pagesize=portrait_size, onPage=footer),
        PageTemplate("landscape", frames=[Frame(margin, margin, lw - 2 * margin, lh - 2 * margin, id="l")],
                     pagesize=landscape_size, onPage=footer),
    ])
    frame_w_land = lw - 2 * margin
    story = []

    # Cover and scope ---------------------------------------------------------
    story += [
        Paragraph("Coverage Figures: Week 1", h1),
        Paragraph("DAMO 699 Capstone · Group 3 · Predictive Analytics of AI Adoption Across "
                  "Canadian Business Segments · W1-07 (Taiga #49)", body),
        Spacer(1, 6),
        Paragraph("<b>Status:</b> provisional. All inputs are pending peer review "
                  "(W1-01 in PR 5; W1-03 in PR 1).", body),
        Paragraph("Scope", h2),
        Paragraph(esc("Q2 actual AI use from the Canadian Survey on Business Conditions (CSBC) only, 2024–2026, "
                      "for 13 provinces/territories × 16 industries. "
                      "Coverage of the Q3 survey families (planned use, reasons for not planning, planned "
                      "changes) is assessed where those measures are used (W4-03, W4-04). Week 2 outputs "
                      "are outside the scope of this compilation."), body),
        Paragraph("Contents", h2),
    ]
    mono = ParagraphStyle("mono", parent=cellstyle, fontName="Courier", fontSize=7.5, leading=9)
    def item(name, path):
        return Paragraph(esc(name) + f'<br/><font face="Courier" size="7">{esc(path)}</font>', cellstyle)
    contents = [[Paragraph(h, ParagraphStyle("hd", parent=cellstyle, fontName=bold))
                 for h in ("Item and source file", "Owner / task", "Commit", "SHA-256")]]
    contents.append([item("Table 1. Quality flags by survey year", "outputs/tables/quality_flag_distribution.csv"),
                     Paragraph("Mergener / W1-07", cellstyle), Paragraph("W1-07", cellstyle),
                     Paragraph("generated by this script", cellstyle)])
    for name, key in (("Figure 1. Coverage and quality class", "heatmap"),
                      ("Figure 2. Retention by province/territory", "geo_png"),
                      ("Figure 3. Retention by industry", "ind_png")):
        path, digest, commit = PDF_INPUTS[key]
        owner = "Vera / W1-01" if commit == W1_01_COMMIT else "Villarreal / W1-03"
        contents.append([item(name, path), Paragraph(owner, cellstyle),
                         Paragraph(short(commit), mono), Paragraph(digest[:12], mono)])
    ctab = Table(contents, colWidths=[3.25 * inch, 1.25 * inch, 1.0 * inch, 1.0 * inch], repeatRows=1)
    ctab.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    story += [ctab, Paragraph("Conventions", h2), Paragraph(esc(
        "Encodings, terminology and note content follow docs/visual_standards.md (W1-07). Figures are "
        "reproduced unaltered from their source commits, including titles and notes drawn inside the "
        "images. They were drawn at about 16–17 in wide for diagnostic review and are reduced here, so "
        "their text is below the APA 7 minimum of 8 pt at this size; report versions at final size will be "
        "prepared when the figures are incorporated into the report. Counts are segment-year keys or "
        "transition pairs as stated in each note, not businesses, respondents or survey weights. No 2026 "
        "adoption values are shown."), body)]

    # Table 1 -----------------------------------------------------------------
    story += [PageBreak(), Paragraph("Table 1", label), Paragraph(esc(TABLE_TITLE), title)]
    header = ["Flag", "Interpretation", "Project treatment", "2024", "2025", "2026", "Total"]
    data = [header]
    bold_rows = []
    def add(flag, interp, treat, values, emphasis=False):
        data.append([flag, interp, treat] + [cell(v) for v in values] + [str(sum(values))])
        if emphasis:
            bold_rows.append(len(data) - 1)
    for flag, interp, band, treat in FLAGS[:4]:
        add(flag, f"{interp} (SE {band})", treat, [counts[y][flag] for y in YEARS])
    add("A–D", "Primary single-year coverage", "Primary and sensitivity",
        [sum(counts[y][f] for f in "ABCD") for y in YEARS], emphasis=True)
    for flag, interp, band, treat in FLAGS[4:]:
        add(flag, f"{interp} (SE {band.replace('>=', '>= ')})" if band != "-" else interp, treat,
            [counts[y][flag] for y in YEARS])
    data.append(["Total", "Candidate segment-year keys", "", str(DENOMINATOR), str(DENOMINATOR),
                 str(DENOMINATOR), str(DENOMINATOR * 3)])
    bold_rows.append(len(data) - 1)
    data.append(["Memo", "Numeric estimates (A–E)", ""] + [cell(memo[y]["numeric"]) for y in YEARS] +
                [str(sum(memo[y]["numeric"] for y in YEARS))])
    data.append(["Memo", "Published zeros (valid estimates, not a quality class)", ""] +
                [str(memo[y]["zeros"]) for y in YEARS] + [str(sum(memo[y]["zeros"] for y in YEARS))])
    tdata = []
    for i, row in enumerate(data):
        st = ParagraphStyle(f"r{i}", parent=cellstyle, fontName=bold if (i == 0 or i in bold_rows) else font)
        tdata.append([Paragraph(esc(c), st) for c in row])
    t1 = Table(tdata, colWidths=[0.45 * inch, 1.9 * inch, 1.25 * inch, 0.72 * inch, 0.72 * inch,
                                 0.72 * inch, 0.5 * inch], repeatRows=1)
    t1.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
        ("LINEABOVE", (0, bold_rows[-1]), (-1, bold_rows[-1]), 0.5, colors.black),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    md_note = table_note().replace("*Note.* ", "", 1)
    story += [t1, Spacer(1, 6), note(md_note)]

    # Figures -----------------------------------------------------------------
    def fit_image(path, max_w, max_h):
        img = Image(path)
        scale = min(max_w / img.imageWidth, max_h / img.imageHeight)
        img.drawWidth, img.drawHeight = img.imageWidth * scale, img.imageHeight * scale
        return img

    def fit_svg(path, max_w, max_h):
        drawing = svg2rlg(path)
        scale = min(max_w / drawing.width, max_h / drawing.height)
        drawing.width, drawing.height = drawing.width * scale, drawing.height * scale
        drawing.scale(scale, scale)
        return drawing

    max_fig_h = lh - 2 * margin - 2.3 * inch
    d, n = retention["2025"], retention["2026"]
    fig_common = (
        f"Bars show the share of candidate transition pairs retained under the primary rule (numeric and "
        f"A–D quality in both cycles); labels show retained/candidate pairs. Denominator: 208 candidate "
        f"pairs per transition. Retained: {d['retained_pairs']} of {d['candidate_pairs']} "
        f"({pct(d['retained_pairs'])}%) for {TRANSITIONS['2025']} and {n['retained_pairs']} of "
        f"{n['candidate_pairs']} ({pct(n['retained_pairs'])}%) for {TRANSITIONS['2026']}. The "
        f"{TRANSITIONS['2026']} panel uses eligibility metadata only; no 2026 adoption values are shown. "
        "Pair counts are not business counts or survey weights. The figure was labelled provisional by its "
        "author pending reconciliation with W1-01 and W1-02.")
    figures = [
        ("Figure 1", "Coverage and Quality Class of Q2 Actual-Use Estimates by Province/Territory and "
         "Industry, 2024–2026", fit_svg(PDF_INPUTS["heatmap"][0], frame_w_land, max_fig_h),
         "Provisional (W1-01 pending peer review). Measure: quality and availability class of each published "
         "Q2 estimate of AI use in the previous 12 months; each estimate refers to the in-scope "
         "employer-establishment population of its segment (W1-04). Cell labels show the class, not adoption rates. "
         "Denominator: 208 candidate segments per survey year (13 provinces/territories × 16 industries); 624 "
         "in total. Classes: A–D primary and sensitivity; E sensitivity only; F too unreliable to be published "
         "(suppressed by Statistics Canada for quality); .. unavailable; X source row absent (none in this "
         "scope). Retention shown is single-year coverage, not transition eligibility; counts by class are "
         f"given in Table 1. 2026 cells show quality metadata only. Source: {SOURCES_Q2}; Vera, W1-01 "
         f"(commit {short(W1_01_COMMIT)})."),
        ("Figure 2", "Retention of Core A–D Transition Pairs by Province/Territory, 2024 to 2025 and "
         "2025 to 2026", fit_image(PDF_INPUTS["geo_png"][0], frame_w_land, max_fig_h),
         "Provisional (W1-03). Groups: 16 candidate pairs per province/territory. " + fig_common +
         f" Source: {SOURCES_Q2}; Villarreal, W1-03 (commit {short(W1_03_COMMIT)})."),
        ("Figure 3", "Retention of Core A–D Transition Pairs by Industry, 2024 to 2025 and 2025 to 2026",
         fit_image(PDF_INPUTS["ind_png"][0], frame_w_land, max_fig_h),
         "Provisional (W1-03). Groups: 13 candidate pairs per industry. " + fig_common +
         f" Source: {SOURCES_Q2}; Villarreal, W1-03 (commit {short(W1_03_COMMIT)})."),
    ]
    story.append(NextPageTemplate("landscape"))
    for i, (num, ttl, flowable, txt) in enumerate(figures):
        story.append(PageBreak())
        story.append(KeepTogether([Paragraph(num, label), Paragraph(esc(ttl), title), flowable,
                                   Spacer(1, 6), note(txt)]))

    # References ---------------------------------------------------------------
    hanging = ParagraphStyle("ref", parent=body, leftIndent=0.5 * inch, firstLineIndent=-0.5 * inch,
                             spaceAfter=8)
    story += [NextPageTemplate("portrait"), PageBreak(), Paragraph("References", h2)]
    story += [Paragraph(ref, hanging) for ref in REFERENCES]

    out.parent.mkdir(parents=True, exist_ok=True)
    doc.build(story)
    return retention


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", default=str(INPUT_PATH))
    parser.add_argument("--output-dir", default="outputs/tables")
    parser.add_argument("--pdf", default=str(PDF_PATH))
    parser.add_argument("--tables-only", action="store_true", help="skip coverage_figures.pdf")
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
    if not args.tables_only:
        build_pdf(counts, memo, Path(args.pdf))
        print(f"Wrote {args.pdf}")


if __name__ == "__main__":
    main()
