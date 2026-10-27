# Visual Standards — Coverage and Quality Figures

**W1-07 — Create coverage visualization standards** · Owner: Luana Mergener · Reviewer: Fernando Vera
**Status:** Draft v0.2 for team review (revised after review comments on PR 8).

## 1. Purpose and scope

This standard governs how coverage, quality and exclusion information is displayed in every project output: report figures and tables, the Tableau dashboard, the poster and the presentation. It codifies the encodings already implemented in W1-01 (coverage matrix and heatmap) and W1-03 (selection diagnostics) rather than introducing a competing design. Existing figures are not redrawn; any alignment is requested in their owners' pull requests.

Scope for Sprint 1 is limited to coverage and quality displays. Palettes for adoption rates (W2-07) and model comparisons (W3-07) will be defined when those figures are produced and appended to this document.

Basis: six-sprint work plan (W1-07, W2-07, W3-07, W4-07, W4-08, W5-08, W6-07; Section 5 safeguards); Capstone Final Report Checklist (§1, §6, §8, §13, §15); project proposal; W1-01 and W1-02 methodology (Vera); W1-03 and W1-04 documentation (Villarreal); W1-05 source register and W1-06 ethics checklist (Antonio); W1-08 dashboard wireframe.

## 2. Terminology

| Term | Use | Avoid |
|---|---|---|
| Segment | Province/territory × industry cell (13 × 16 = 208 segments). Its estimate for a given Q2 survey year is an aggregate published estimate, not a business. Display term; "domain" (W1-03, W1-04) is accepted as a synonym in technical documents. | "Business", "firm", "observation" for a segment |
| Segment-year key | A segment in one Q2 survey year; one of 624 candidate keys (13 × 16 × 3), 208 per survey year. Use this term whenever the year is part of the unit. | Using 624 as a transition denominator |
| Transition pair | Same segment in consecutive Q2 cycles; 208 candidates per transition, 416 across 2024→2025 and 2025→2026. | "Observation" without stating the level |
| Candidate / retained / excluded | Candidate = structural universe; retained = meets the stated rule; excluded = does not. | "Missing" for a retained-rule exclusion |
| Q2 survey cycle | Reported AI use during the previous 12 months, collected in Q2. | "Calendar-year adoption" |
| Planned use, reasons, planned changes | Q3 intentions; reasons apply only to businesses not planning AI use; planned changes only to businesses planning use and are intentions. | Presenting conditional percentages as shares of all businesses |
| F | Too unreliable to be published (standard error ≥ 15); Statistics Canada suppresses these estimates for quality reasons (Statistics Canada, n.d.). | Conflating F with confidentiality suppression (x) |
| x | Confidentiality suppression. None occurs in the current Q2 scope. | Using "x" and "F" interchangeably |
| Percentage-point difference | Difference between two rates. | "Percent change" for a difference in rates |

## 3. Quality and availability encoding

Adopted from W1-01 (`src/coverage_matrix.py`; `outputs/coverage/coverage_heatmap.svg`). Labels are reproduced verbatim.

| Class | Fill | Label text |
|---|---|---|
| A–D numeric estimate | `#b9dfce` | A-D: primary + sensitivity |
| E numeric estimate | `#f5d68a` | E: sensitivity only |
| F | `#deb7c7` | F: too unreliable to publish |
| `..` | `#d6dde4` | ..: unavailable |
| Structurally absent | `#ffffff` | X: source row absent |

Cell border `#74818b`; text `#172a3a`. These colours encode quality and availability only and must never be used to encode adoption rates.

Quality letters are standard-error bands on the percentage scale (W1-04 measurement note, §6):

| Flag | Interpretation | Standard-error band | Project treatment |
|---|---|---|---|
| A | Excellent | 0 to < 2.5 | Primary and sensitivity |
| B | Very good | 2.5 to < 5 | Primary and sensitivity |
| C | Good | 5 to < 7.5 | Primary and sensitivity |
| D | Acceptable | 7.5 to < 10 | Primary and sensitivity |
| E | Use with caution | 10 to < 15 | Sensitivity only |
| F | Too unreliable to publish | ≥ 15 | No estimate; not reconstructed |
| x | Confidentiality suppression | — | Not reconstructed |
| `..` | Unavailable for reference period | — | Reason preserved |
| `...` | Not applicable | — | Preserved separately |

Bands are not coefficients of variation or exact variances and must not be presented as such.

Published zeros are valid estimates (113 in the Q2 universe). Any display must distinguish a published zero from a blank or unpublished value; "0s" (rounded to zero) retains its distinction where present.

## 4. Retained / excluded encoding

Adopted from W1-03 (`src/selection_workflow.py`): retained `#23688a`, excluded `#d8dfe5`. Retention is labelled as retained/candidate counts (for example, 15/16), and every panel states its group denominator (16 industries per region; 13 regions per industry; 208 pairs per transition).

## 5. Colour and labelling

**Colour is never the only carrier of meaning.** Every colour-encoded category is also identified by a direct text label, cell label, value label, position or pattern. A legend alone is insufficient where categories must be matched by colour.

Accessibility check of the adopted palettes: colour-vision deficiency simulated with the model of Machado et al. (2009) and compared by CIELAB distance; contrast ratios computed as defined in WCAG 2.1 (World Wide Web Consortium [W3C], 2018):

- Quality palette: the weakest pair is A–D vs F under deuteranopia (ΔE ≈ 7.3), followed by A–D vs `..` (≈ 7.8). Classes remain identifiable because W1-01 prints the class label in every cell. Unlabelled use of these fills is therefore not permitted.
- Text `#172a3a` on every quality fill: contrast ≥ 8.2:1.
- Quality fills against white are below 3:1; the `#74818b` border (4.0:1) is required to delimit cells.
- Retained `#23688a` vs excluded `#d8dfe5`: 4.6:1; retained vs white: 6.1:1.

## 6. Titles, captions, notes and sources

Titles describe what is shown, not a conclusion, and contain no causal language.

Every figure and table carries, in its caption or note: measure · survey cycle and year · population (stating conditional populations explicitly) · denominator · n · unit · quality rule (A–D primary; E sensitivity) · principal caveat · source table ID(s).

Report figures follow APA 7 layout: figure number in bold above the figure; title one line below the number, in italic title case; image; notes below the image, included only as needed. Figures are numbered in the order in which they are first mentioned in the text. The *Note.*/*Source:* convention already used in W1-03 is consistent with this layout.

> **Figure N**
> *Coverage and Quality Class of Q2 Actual-Use Estimates by Province/Territory and Industry, 2024–2026*
> [image]
> *Note.* Measure: quality and availability class of each published estimate of reported AI use in the previous 12 months (Q2, 2024–2026); each estimate refers to the in-scope employer-establishment population of its segment. Denominator: 208 candidate segments per survey year; n = 624 in total. Classes: A–D primary and sensitivity; E sensitivity only; F too unreliable to be published; `..` unavailable. Cell labels show the class, not adoption rates. Published zeros are retained. Source: Statistics Canada, Tables 33-10-0825-01, 33-10-1004-01 and 33-10-1167-01 (Statistics Canada, 2024e, 2025g, 2026g).

In report versions, sources appear in the figure note, with full references in the reference list following the W1-05 source register (APA 7). Standalone versions (dashboard, slides) cite table IDs on the image. Outputs built on inputs not yet reviewed are labelled *provisional*, as in W1-03.

## 7. Numbers and units

- Survey rates on a 0–100 percentage scale; differences in percentage points.
- Counts as integers; retention as n/N with percentage.
- One decimal for percentages and percentage points (75.0%); three decimals for MAE and RMSE (4.568), consistent with the proposal.
- Calculations use full precision; rounding is applied only to displayed values.
- Unweighted means of segment rates are labelled as such and never presented as national estimates. National figures use official estimates only.

## 8. Axes and scales

- Bar axes start at zero.
- Panels intended for comparison share a common scale (W1-03 practice).
- No dual axes.
- Every axis states its unit.

## 9. Typography and layout

### 9.1 Requirement for the report (APA 7)

The final report follows APA 7 (American Psychological Association, 2020). Text within a figure image uses a legible sans serif typeface at 8 to 14 points **at final reproduction size**. Legends, where used, sit within the borders of the figure, with entries in title case. In the report, the figure number and title sit outside the image (§6); titles drawn inside an image are suitable for standalone use but should not duplicate the APA title in report versions.

Tables in the report are document text, not images, and use the same typeface and size as the body text.

### 9.2 Recommended practice

The following sizes are recommended to keep outputs as consistent as possible. Adjustments are acceptable where a figure requires them (for example, a dense grid); the reason should be noted in the pull request.

- Typeface: Arial (fallbacks: Helvetica, Liberation Sans, DejaVu Sans), as already used in W1-01.
- Design figures at their final size rather than scaling them down afterwards: 6.5 in wide for a full-width report figure (letter page, 1 in margins). Figures drawn larger and reduced to page width lose legibility; for example, a 16 in figure with 9 pt text falls to about 4 pt at 6.5 in, below the APA minimum.

| Element | Report | Tableau dashboard |
|---|---|---|
| Cell labels, value labels, axis tick labels | 9 pt | 10 pt (9 pt in dense grids) |
| Axis titles, legend | 10 pt | 11 pt |
| Chart or panel title | 11 pt | 13 pt |
| Main title | Outside the image (APA) | 16 pt |
| Tooltip | — | 10 pt |

For Tableau:

- Set fonts once at workbook level (Format → Workbook) so that all sheets, titles and tooltips share them.
- Keep the dashboard size flexible: start from a 1366 × 768 layout and confirm readability on the intended screens (laptops and the presentation projector) before fixing the size.

Poster and slide sizes will be added in W5-08 and W6.

Existing figures (§14) were drawn at about 16–17 in width. Report versions will need to be regenerated at final size when they are incorporated into the report; no change is requested for Sprint 1 diagnostics.

## 10. Data-integrity rules for displays

- Unpublished estimates (F, `..`, x) are not reconstructed, imputed or shown as zero.
- Until the authorized one-time temporal evaluation (W4-01), no output may reveal reserved 2026 segment outcomes. This applies to charts, year selectors and other filters, segment rates, hovers/tooltips, derived changes (including 2025→2026), test errors, downloads/extracts and underlying data exposed through interactions. 2026 quality/availability metadata (as in W1-01 and W1-03) and published national context remain allowed and are clearly distinguished from segment outcomes.
- Conditional populations and intentions are labelled on the figure itself.
- Clusters are labelled exploratory and are not presented as business types.
- Low adoption is not presented as evidence of need for intervention.

## 11. Files, reproducibility and provenance

- Figures are generated by script from versioned inputs in a single run; code in `src/`.
- Report-ready figures in `outputs/figures/` (W1-01 uses `outputs/coverage/`; existing locations are not moved).
- PNG at 300 dpi plus SVG, as in the 6.5 in report versions of the W1-03 figures (PR 9); the Sprint 1 diagnostic figures exported at 180 dpi are not regenerated. SVG output deterministic (W1-03 sets a fixed hash salt and removes the date stamp).
- SVG figures include `title` and `desc` elements (W1-01); report figures include alt text.
- Compiled documents record the source commit of each included figure.

## 12. Numbering and consistency across outputs

Figure and table numbers are assigned in the final report and reused in the dashboard, poster and slides. Every displayed number must match its backing table across all outputs (checklist §15; W5-04 numbers audit; W6-07 visual QA).

## 13. Application in Tableau

- Custom palettes with the hex values in §3 and §4.
- Cell or mark labels for quality classes; tooltips show segment, survey year, value, quality letter, class and source table ID.
- Quality filter defaults to A–D, with an option to include E.
- Warning banners for conditional populations, non-causality and sealed-test status, as specified in the W1-08 wireframe.
- Apply the 2026 protection rule (§10) to filters, tooltips, extracts and data sources, not only to visible charts.

## 14. Inventory of existing figures

| Figure | Owner / task | File | Source commit | Conformance | Notes |
|---|---|---|---|---|---|
| Q2 segment coverage heatmap | Vera / W1-01 | `outputs/coverage/coverage_heatmap.svg` | `ec9965da1a4e` (PR 5) | Conforms: class labels in cells, denominators, sources, accessible SVG | Caveats are free-standing lines rather than *Note.*/*Source:* format |
| Geographic coverage after Core A–D selection | Villarreal / W1-03 | `outputs/figures/geographic_selection.png/.svg` | `00d33243084e` (PR 1) | Conforms: n/N labels, common scale, Note/Source | Provisional pending W1-01/W1-02 reconciliation; uses "domain"; default matplotlib font |
| Industry coverage after Core A–D selection | Villarreal / W1-03 | `outputs/figures/industry_selection.png/.svg` | `00d33243084e` (PR 1) | As above | As above |

## References

American Psychological Association. (2020). *Publication manual of the American Psychological Association* (7th ed.). https://doi.org/10.1037/0000165-000

Machado, G. M., Oliveira, M. M., & Fernandes, L. A. F. (2009). A physiologically-based model for simulation of color vision deficiency. *IEEE Transactions on Visualization and Computer Graphics, 15*(6), 1291–1298. https://doi.org/10.1109/TVCG.2009.113

Statistics Canada. (n.d.). *Surveys and statistical programs: Canadian Survey on Business Conditions (CSBC)*. https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&SDDS=5318

Statistics Canada. (2024e). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2024* (Table 33-10-0825-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310082501

Statistics Canada. (2025g). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2025* (Table 33-10-1004-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310100401

Statistics Canada. (2026g). *Use of artificial intelligence by businesses and organizations in producing goods or delivering services over the last 12 months, second quarter of 2026* (Table 33-10-1167-01) [Data table]. https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310116701

World Wide Web Consortium. (2018). *Web content accessibility guidelines (WCAG) 2.1*. https://www.w3.org/TR/2018/REC-WCAG21-20180605/
