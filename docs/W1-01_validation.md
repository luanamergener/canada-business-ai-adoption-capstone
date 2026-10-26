# W1-01 validation evidence

Validation date: October 25, 2026 (America/New_York).

## Execution and results

- Feature branch: `feature/W1-01-coverage-matrix`, created from clean `main` at `41e79c9b3cb93e398655982e5044161c192821f2`.
- Standard-library suite after review corrections: **24 tests passed; zero failures, errors or skips**, with `CAPSTONE_SOURCE_ROOT` set to the original local source directory. The full updated suite passed in both bundled CPython 3.12.14 and the existing Anaconda Python 3.13.5 environment.
- Notebook: all **three code cells executed**, zero error outputs; nbformat schema validation passed. The saved notebook contains the executed summary and categorical SVG figure.
- Existing notebook environment: Anaconda Python 3.13.5; nbformat 5.10.4; nbclient 0.10.2; ipykernel 6.30.0; jupyter_client 8.6.3. No packages were installed. The default Python installation had an incomplete notebook stack; the existing Anaconda installation provided the complete stack.
- Initial notebook execution emitted a nonfatal Windows Proactor/ZeroMQ compatibility warning. It succeeded. Final execution selected the Windows selector event-loop policy in the execution driver and completed without that warning.
- Reconciliation: 624 unique keys, 208 in each Q2 year; 527 A-D primary-retained; 65 E; 28 F; four `..`; no structural absences. Numeric availability and sensitivity eligibility both total 592. All 113 published numeric zeros are preserved (53, 37 and 23 by year). Unpublished values remain 32 blank numeric fields.
- All original flags and published numeric strings match selected source rows. CSV export was reopened and every field checked against the in-memory matrix.
- Integration tests generated all four pipeline outputs twice in disposable directories and confirmed byte-for-byte equality within the same Python runtime. The environment version is recorded in the manifest, so manifests can intentionally differ across Python versions.
- SHA256 verification after execution: all **51 original data-folder files** still match `Inventario.csv`; no raw source changes detected. The six used source/metadata hashes are recorded in `coverage_manifest.json`. Output and implementation hashes also match their manifest entries.
- Portability scan found no absolute Windows paths embedded in source code, notebook, documentation or generated coverage outputs.
- Figure review: the categorical 13-by-16 panels, cell labels, legend, full geography labels, denominators, source references and interpretation notes were inspected using a temporary raster preview. Industry-header spacing was adjusted during review. The delivered SVG remains scalable and has full-label tooltips.
- Git checks: `main` and feature HEAD both remain at the original commit; no commits were made. `git diff --check` found no whitespace errors. Git emitted an informational LF-to-CRLF conversion warning for the modified README. No remote operations were performed.

## Automated coverage

The 24 tests cover primary versus sensitivity eligibility, valid zero preservation, F semantics, unavailable versus structural absence, invalid flags/numbers, value/flag contradictions, all 624 candidate keys, duplicate source keys, year/units, exclusion of national totals and marginal categories, out-of-universe observations, altered exported evidence, metadata membership drift, source-root write protection, independently pinned source hash rejection, original-source totals, deterministic export and CSV round-trip behavior. Added review regressions cover a changed published estimate with a matching updated inventory, an inventory-only change, mixed-class heatmap positions/colors/text/tooltips/accessible metadata, intentionally corrupted SVG cells, and delivered CSV-to-SVG/source consistency.

Synthetic fixtures test failure cases only. They do not enter the delivered coverage dataset. Integration outputs are disposable; the published matrix is built exclusively from the verified original snapshot.

## Independent review corrections

Both review findings were addressed on the existing feature branch.

1. **Independent approval authority:** `config/W1-01_approved_inputs.json` pins the three original Q2 CSVs, their three metadata CSVs and `Inventario.csv`. Approval hashes were copied from the previously verified execution provenance, not established from possibly modified current sources. The loader validates these independent pins before parsing external inputs. Execution provenance separately records the approved-manifest digest and snapshot ID; it never rewrites the approval configuration.
2. **Revised-estimate regression:** a disposable copy has one nonzero published estimate changed and its inventory hash/size updated to match. The test verifies that the old classification/zero controls still pass, but the new loader raises `Approved input SHA-256 mismatch` for the source CSV before metadata parsing. An additional test rejects an inventory-only revision.
3. **Semantic figure verification:** mixed-class fixtures include A-D, E, F, `..` and structurally absent cells across multiple geography/industry/year positions. Tests check every cell's independently expected geometry, category, color, visible label and full tooltip, plus panel/axis labels and SVG accessibility references. Wrong cell position, color, visible label and tooltip year are deliberately introduced and detected. Delivered CSV rows are compared with original-source reconstruction, then every delivered SVG cell is compared with those rows. Fresh temporary exports receive the same semantic checks.
4. **Executed evidence:** the updated complete suite ran 24/24 successfully on both Python runtimes. The notebook was updated and executed with the existing Anaconda environment: three code cells, valid notebook schema, zero error outputs. No dependencies were installed.
5. **Unchanged analytical outputs:** regenerated `coverage_matrix.csv` and `coverage_heatmap.svg` are byte-for-byte identical to the pre-review versions. The CSV SHA256 remains `211c39e0ed885263c115b52eeb02b1f975c9982ce988c96a8d5191643823562f`; the SVG SHA256 remains `74e117891118b150313886bf32521401c00b6688cba8b759a2bb27ef911a0238`. The reconciliation output is unchanged; execution provenance now records the independent approval manifest and updated implementation. The notebook's embedded SVG matches the delivered figure.
6. **Post-run integrity:** all 51 original data-folder files still match their inventory hashes. There remain exactly 624 unique keys, 527 A-D primary, 65 E, 28 F, four unavailable, zero structural absences and 113 numeric zeros. Source data were not modified. Hashes for the updated implementation, independent manifest and generated CSV/SVG match execution provenance.

## Limitations and review boundary

- Raw data remain outside the repository. Reproduction requires the same original snapshot; the supplied inventory has no verified retrieval date. No online refresh or independent website authentication was performed.
- Classification rules deliberately reject unexpected flags, new members, hashes that differ from the independently approved manifest, and changed audited counts. Revised snapshots require explicit review of the repository approval manifest and controls; a revised external inventory alone cannot approve them.
- Hash-based approval establishes equality with reviewed local bytes, not independent Statistics Canada authentication, a retrieval date, statistical validity or historical predictor availability. The approval manifest itself is a review-controlled trust anchor; the pipeline cannot protect against an authorized change to both that configuration and the implementation. Non-Windows execution was not tested.
- A structurally absent key is represented explicitly, but would fail the approved snapshot reconciliation because this snapshot has zero such absences.
- The SVG is the delivered figure; a PNG/PDF conversion is optional and was not added as a pipeline dependency.
- The CSV preserves Q2 2026 published rates for traceability. This coverage output is not permission to inspect target relationships, select models or score the temporal test.
- Single-year retention is not predictive transition eligibility. W1-02 and subsequent model work were not implemented.

All requested W1-01 validation checks passed. No unresolved execution failure was observed. Files remain uncommitted for review.

## Formal-review packaging audit

The final full suite passed 24/24 before staging. The candidate file list was reviewed for unrelated raw datasets, temporary artifacts, environment files, credential patterns and notebook error outputs; none were found. Included data are the approved public aggregate coverage results, not individual-business records. All 51 original input files still matched their inventory hashes.

The audit identified Git automatic line-ending conversion as a risk to stored provenance hashes. Targeted `.gitattributes` rules preserve bytes for the hash-referenced implementation, approved-input manifest and generated coverage outputs. Staged content hashes are checked against provenance before the focused W1-01 commit. No code or analytical output changed during packaging.

The preceding uncommitted-review notes describe the implementation stage; the subsequent formal-review workflow authorizes the focused commit and feature-branch push only. No main-branch change or W1-02 work is included.
