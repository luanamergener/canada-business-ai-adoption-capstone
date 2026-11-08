"""Build a concise landscape review PDF from already verified model exports.

Requires reportlab and Pillow. This script never imports model-fitting code.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import textwrap

from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import ImageReader
from PIL import Image

WIDTH, HEIGHT = 792, 612


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(result_dir, presentation_dir, output_pdf):
    result, presentation, output = Path(result_dir), Path(presentation_dir), Path(output_pdf)
    if output.exists():
        raise ValueError("Choose a fresh PDF destination")
    manifest = json.loads((result / "manifest.json").read_text())
    charts = json.loads((presentation / "presentation_manifest.json").read_text())
    if charts["source_model_manifest_sha256"] != digest(result / "manifest.json"):
        raise ValueError("Presentation/model version mismatch")
    for root, evidence in ((result, manifest), (presentation, charts)):
        for name, expected in evidence["output_sha256"].items():
            if digest(root / name) != expected:
                raise ValueError("Unverified presentation input: " + name)
    with (result / "model_comparison.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    output.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(output), pagesize=(WIDTH, HEIGHT), pageCompression=1)
    pdf.setTitle("Development Linear handoff - O1.4")
    pdf.setAuthor("DAMO 699 Group 3")
    pdf.setSubject("Accepted 2024-2025 development results; descriptive adjusted associations")
    page_layout = []

    def frame(page):
        pdf.setFillColor(HexColor("#18364a"))
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(32, HEIGHT - 25, "DAMO 699 | GROUP 3 | DEVELOPMENT LINEAR HANDOFF")
        pdf.setStrokeColor(HexColor("#c7d3dc"))
        pdf.line(32, HEIGHT - 33, WIDTH - 32, HEIGHT - 33)
        pdf.setFont("Helvetica", 9)
        pdf.setFillColor(HexColor("#526575"))
        pdf.drawString(32, 20, "2024-2025 only | Descriptive associations | No causal or significance claims")
        pdf.drawRightString(WIDTH - 32, 20, str(page) + " / 6")

    def wrapped(text, x, y, width=116, size=11):
        pdf.setFillColor(HexColor("#263c4b"))
        pdf.setFont("Helvetica", size)
        for line in textwrap.wrap(text, width=width):
            pdf.drawString(x, y, line)
            y -= 15
        return y

    frame(1)
    pdf.setFillColor(HexColor("#18364a"))
    pdf.setFont("Helvetica-Bold", 27)
    pdf.drawString(36, 529, "Linear model handoff")
    pdf.setFont("Helvetica", 13)
    pdf.drawString(36, 505, "O1.4 - adjusted associations across industries and provinces/territories")
    wrapped("Outcome: 2025 actual AI adoption. Controls: 2024 actual adoption, region and industry.", 36, 478)
    wrapped("Primary A-D: 156 pairs; sensitivity A-E: 193 pairs. Full Linear designs: rank 29/29 in both samples.", 36, 461)
    x = [36, 186, 346, 396, 511, 626, 756]
    top = 433
    pdf.setFillColor(HexColor("#18364a"))
    pdf.rect(36, top - 24, 720, 24, fill=1, stroke=0)
    pdf.setFillColor(white)
    pdf.setFont("Helvetica-Bold", 11)
    for i, label in enumerate(("Sample", "Method", "n", "MAE (pp)", "RMSE (pp)", "R-squared")):
        pdf.drawString(x[i] + 8, top - 16, label)
    labels = {"training_mean": "Training mean", "persistence": "Persistence", "linear": "Linear", "ridge": "Ridge"}
    for i, row in enumerate(rows):
        y = top - 24 * (i + 2)
        pdf.setFillColor(HexColor("#f0f5f8") if i % 2 == 0 else white)
        pdf.rect(36, y, 720, 24, fill=1, stroke=0)
        pdf.setFillColor(HexColor("#263c4b"))
        pdf.setFont("Helvetica", 11)
        values = ["Primary A-D" if row["sample"] == "primary_AD" else "Sensitivity A-E",
                  labels[row["model"]], row["n"], f"{float(row['mae_pp']):.3f}",
                  f"{float(row['rmse_pp']):.3f}", f"{float(row['r2']):.3f}" if row["r2"] else "Undefined"]
        for j, value in enumerate(values):
            pdf.drawString(x[j] + 8, y + 8, value)
    y = wrapped("These are pooled region-held-out errors, not full-fit training errors or a 2026 temporal test. "
                "Preprocessing uses training folds only; Ridge tuning uses inner regional holdouts.", 36, 194)
    y = wrapped("For O1.4, use the separately fitted full-development coefficients and all 396 pairwise contrasts. "
                "Both fits control for prior adoption; do not average cross-validation coefficients.", 36, y - 8)
    y = wrapped("Primary support is small for Finance and insurance (n=3) and Information and cultural industries "
                "(n=4). Negative fitted percentages remain visible as an OLS limitation; no clipping or automatic "
                "diagnostic exclusions were applied.", 36, y - 8)
    wrapped("Read docs/fernando_linear_handoff.md for units, references, export fields and reproduction. "
            "The exact adopted configuration and input/output hashes accompany the results.", 36, y - 8)
    page_layout.append({"page": 1, "body_font_pt": 11, "footer_font_pt": 9})
    pdf.showPage()
    images = [presentation / "linear_coefficients_geography_code.png",
              presentation / "linear_coefficients_industry_code.png",
              presentation / "model_comparison.png",
              result / "linear_diagnostics_primary_AD.png",
              result / "linear_diagnostics_sensitivity_AE.png"]
    for page, image in enumerate(images, start=2):
        frame(page)
        with Image.open(image) as im:
            w, h = im.size
        scale = min(728 / w, 516 / h)
        drawn_w, drawn_h = w * scale, h * scale
        left, bottom = (WIDTH - drawn_w) / 2, 45 + (516 - drawn_h) / 2
        pdf.drawImage(ImageReader(str(image)), left, bottom, width=drawn_w, height=drawn_h)
        # Figure minimum is 11 pt at its authored dimensions. The paired plots
        # are 11x9 inches and diagnostics 11x8: the minimum here remains >8.5 pt.
        original_width_inches = 11
        effective_minimum = 11 * drawn_w / (original_width_inches * 72)
        if effective_minimum < 8.5:
            raise ValueError("Figure text becomes too small in the PDF")
        page_layout.append({"page": page, "image": image.name,
                            "image_sha256": digest(image), "effective_minimum_figure_font_pt": effective_minimum,
                            "bounds_points": [left, bottom, left + drawn_w, bottom + drawn_h]})
        pdf.showPage()
    pdf.save()
    evidence = {"schema": "week4-visual-summary-pdf-v1", "pages": 6,
                "pdf_sha256": digest(output), "source_model_manifest_sha256": digest(result / "manifest.json"),
                "presentation_manifest_sha256": digest(presentation / "presentation_manifest.json"),
                "script_sha256": digest(__file__), "layout": page_layout, "analytical_values_changed": False}
    (output.parent / "pdf_review_manifest.json").write_text(json.dumps(evidence, indent=2) + "\n")
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("result_dir", type=Path)
    parser.add_argument("presentation_dir", type=Path)
    parser.add_argument("output_pdf", type=Path)
    args = parser.parse_args()
    result = build(args.result_dir, args.presentation_dir, args.output_pdf)
    print(json.dumps({"pages": result["pages"], "path": str(args.output_pdf)}))
