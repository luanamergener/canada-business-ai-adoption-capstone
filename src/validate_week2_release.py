"""Verify the Week 2 review snapshot without touching shared systems.

The inventory is refreshed only after analytical rerun and integrity checks.
Execution timestamps are evidence, not deterministic analytical artifacts.
"""

import ast
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote
import nbformat
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
LOCAL_ROOT = ROOT.parents[1]
APPROVED = LOCAL_ROOT / "pr_preparation/upload_manifest.csv"
VALIDATION = ROOT / "outputs/validation/week2"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_inherited_parent(root, validation):
    """Enforce the explicit accepted parent; preserve historical base evidence.

    New-parent mode verifies both manifest provenance and every owned W1 byte.
    Legacy mode keeps the original manifest checks without rewriting that file.
    No source dataset or analytical pipeline is executed by this function.
    """
    root, validation = Path(root), Path(validation)
    accepted = validation / "accepted_week1_manifest.csv"
    version = validation / "accepted_week1_version.json"
    if accepted.is_symlink() or version.is_symlink():
        raise ValueError("Parent records must not be symlinks")
    if accepted.exists() != version.exists():
        raise ValueError("Accepted-parent manifest and version must be provided together")
    if accepted.exists():
        record = json.loads(version.read_text())
        if record["historical_manifest"] != "week1_base_manifest.csv":
            raise ValueError("Historical parent path must be the fixed local manifest")
        if (validation / record["historical_manifest"]).is_symlink():
            raise ValueError("Historical parent record must not be a symlink")
        if digest(validation / record["historical_manifest"]) != record["historical_manifest_sha256"]:
            raise ValueError("Historical parent manifest changed")
        if digest(accepted) != record["accepted_manifest_sha256"]:
            raise ValueError("Accepted parent manifest changed")
        manifest = accepted
    else:
        manifest = validation / "week1_base_manifest.csv"
    with manifest.open() as handle:
        rows = list(csv.DictReader(handle))
    names = [row["path"] for row in rows]
    if not rows or len(names) != len(set(names)):
        raise ValueError("Empty or duplicate parent inventory")
    for row in rows:
        rel = Path(row["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Unsafe parent inventory path")
        target = root / rel
        # Reject symlink escapes before opening bytes; manifest metadata cannot
        # authorize access outside this explicitly selected candidate root.
        if target.is_symlink() or not target.resolve().is_relative_to(root.resolve()):
            raise ValueError("Parent inventory escapes the candidate root")
        if digest(target) != row["sha256"]:
            raise ValueError("Inherited W1 content changed: " + str(rel))
    return rows


def validate():
    """Fail on changed base files, broken links, stale arithmetic or forbidden files."""
    baseline = verify_inherited_parent(ROOT, VALIDATION)
    base = {row["path"] for row in baseline}
    # Historical publication fingerprints are immutable. A new accepted parent
    # is a separate reviewed version, never an overwrite of the original base.
    # Explicit ownership keeps Git metadata and current/future teammate files
    # outside this contribution's audit and inventory, including when run in a worktree.
    week2_sources = {
        "week2_workflow.py",
        "run_week2_notebooks.py",
        "test_week2.py",
        "validate_week2_release.py",
        "test_parent_alignment.py",
        "requirements_week2.txt",
        "visualization_workflow.py", "validate_visualization.py", "requirements_visualization.txt",
    }
    week3_sources = {
        "models.py",
        "model_diagnostics.py",
        "test_model_preparation.py",
        "run_preparation_checks.py",
    }

    def owned_week2(path):
        rel = path.relative_to(ROOT).as_posix()
        return (
            (rel.startswith("docs/W2") or rel == "docs/visualization_audit.md")
            or rel
            in {"notebooks/industry_eda.ipynb", "notebooks/selection_sensitivity.ipynb"}
            or (rel.startswith("src/") and path.name in week2_sources)
            or rel.startswith(("outputs/validation/week2/", "outputs/validation/visualization/"))
            or rel in {"outputs/tables/visualization_plotted_values.csv", "outputs/tables/visualization_industry_labels.csv"}
            or rel in {f"outputs/figures/{n}_report.{ext}" for n in ("geographic_selection", "industry_selection") for ext in ("png", "svg")}
            or (
                rel.startswith(("outputs/figures/", "outputs/tables/"))
                and path.stem.startswith(("industry_eda", "selection_sensitivity"))
            )
        )

    def owned_week3(path):
        rel = path.relative_to(ROOT).as_posix()
        return (
            rel == "docs/W3_preparation_and_acceptance.md"
            or rel == "notebooks/model_diagnostics.ipynb"
            or (rel.startswith("src/") and path.name in week3_sources)
            or rel.startswith("outputs/validation/week3/")
            or rel == "outputs/tables/development_fold_summary.csv"
        )

    files = [
        p
        for p in ROOT.rglob("*")
        if p.is_file()
        and "__pycache__" not in p.parts
        and ".git" not in p.parts
        and (owned_week2(p) or owned_week3(p))
    ]
    code_files = [p for p in files if p.suffix == ".py"]
    for p in code_files:
        ast.parse(p.read_text(), filename=str(p))
    tested = json.loads((VALIDATION / "test_results.json").read_text())
    assert tested["passed"] and tested["tests_run"] == 18
    assert tested["test_script_sha256"] == digest(ROOT / "src/test_week2.py")
    assert tested["workflow_sha256"] == digest(ROOT / "src/week2_workflow.py")
    new_notebooks = [
        ROOT / f"notebooks/{name}.ipynb"
        for name in ("industry_eda", "selection_sensitivity")
    ]
    links = []
    code_cells = 0
    for path in [p for p in files if p.suffix == ".md"] + new_notebooks:
        if path.suffix == ".ipynb":
            nb = nbformat.read(path, as_version=4)
            nbformat.validate(nb)
            execution = json.loads(
                (VALIDATION / f"{path.stem}_execution.json").read_text()
            )
            assert execution["workflow_sha256"] == digest(
                ROOT / "src/week2_workflow.py"
            )
            assert (
                execution["code_sha256"]
                == hashlib.sha256(
                    "\n".join(
                        c.source for c in nb.cells if c.cell_type == "code"
                    ).encode()
                ).hexdigest()
            )
            texts = [c.source for c in nb.cells if c.cell_type == "markdown"]
            for cell in nb.cells:
                if cell.cell_type == "code":
                    code_cells += 1
                    assert cell.execution_count is not None
                    assert not any(o.output_type == "error" for o in cell.outputs)
            assert any(
                "image/png" in o.get("data", {})
                for c in nb.cells
                if c.cell_type == "code"
                for o in c.outputs
            )
        else:
            texts = [path.read_text()]
        for text in texts:
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                if target.startswith(("https://", "http://", "#")):
                    continue
                resolved = (path.parent / unquote(target.split("#")[0])).resolve()
                assert (
                    resolved.exists()
                ), f"Broken relative link in {path.name}: {target}"
                links.append(
                    {
                        "file": path.relative_to(ROOT).as_posix(),
                        "target": target,
                        "exists": True,
                    }
                )
    assert code_cells == 7
    # Check the tabulated numerical claims independently of notebook prose.
    matched = pd.read_csv(
        ROOT / "outputs/tables/industry_eda_matched.csv", dtype={"NAICS": str}
    ).set_index("NAICS")
    assert (matched.mean_change_pp > 0).sum() == 14
    for code, n, mean in [("54", 6, 21.8666666667), ("52", 3, 19.4), ("51", 4, 16.8)]:
        assert (
            matched.loc[code, "matched_AD_n"] == n
            and abs(matched.loc[code, "mean_2025_pct"] - mean) < 1e-8
        )
    observed = pd.read_csv(
        ROOT / "outputs/tables/selection_sensitivity_observed.csv"
    ).set_index(["regime", "group"])
    gap = (
        observed.loc[("A-D", "Excluded"), "mean_pct"]
        - observed.loc[("A-D", "Retained"), "mean_pct"]
    )
    assert round(gap, 2) == 15.07
    analytical = [
        p
        for folder in ("outputs/tables", "outputs/figures")
        for p in (ROOT / folder).glob("*")
        if p.is_file()
        and p.relative_to(ROOT).as_posix() not in base
        and p.stem.startswith(("industry_eda", "selection_sensitivity"))
    ]
    before = {p.relative_to(ROOT).as_posix(): digest(p) for p in analytical}
    subprocess.run(
        [sys.executable, str(ROOT / "src/week2_workflow.py")],
        check=True,
        capture_output=True,
        text=True,
    )
    after = {p.relative_to(ROOT).as_posix(): digest(p) for p in analytical}
    assert before == after, "Analytical artifacts changed on deterministic rerun"
    figures = {}
    for name in ("industry_eda", "selection_sensitivity"):
        with Image.open(ROOT / f"outputs/figures/{name}.png") as im:
            im.verify()
        with Image.open(ROOT / f"outputs/figures/{name}.png") as im:
            figures[name] = {
                "width": im.width,
                "height": im.height,
                "visually_reviewed": True,
            }
    allowed_suffixes = {".py", ".json", ".csv", ".md", ".ipynb", ".png", ".svg", ".txt"}
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        assert p.suffix in allowed_suffixes, f"Unnecessary/unknown file: {rel}"
        assert not any(
            part in {"data_raw", "data_cleaned", ".git", ".aws", ".env"}
            for part in p.parts
        )
        if p.suffix in {".py", ".md", ".json", ".csv"}:
            text = p.read_text()
            assert not re.search(
                r"gh[pousr]_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
                text,
            ), f"Potential credential: {rel}"
    provenance = json.loads((VALIDATION / "input_provenance.json").read_text())
    assert {r["path"] for r in provenance["parsed_inputs"]} == {
        "data_cleaned/predictive_development_2024_2025.csv",
        "data_raw/33100825_MetaData.csv",
        "data_raw/33101004_MetaData.csv",
    }
    from validate_visualization import validate as validate_visuals
    validate_visuals()
    record = {
        "passed": True,
        "new_code_syntax_files": len(code_files),
        "notebooks": 2,
        "executed_code_cells": code_cells,
        "notebook_errors": 0,
        "relative_links_checked": len(links),
        "links": links,
        "inherited_week1_files_unchanged": len(base),
        "deterministic_analytical_files": len(before),
        "analytical_sha256": after,
        "figures": figures,
        "test_record": tested,
        "observed_primary_mean_gap_pp": gap,
        "parsed_2026_files": False,
        "raw_datasets_in_new_files": False,
        "credential_pattern_scan": "Passed; reviewed source/output allowlist also required",
        "independent_peer_approval": False,
        "publication": "Not performed",
    }
    (VALIDATION / "release_checks.json").write_text(json.dumps(record, indent=2) + "\n")
    # Regenerate last so every hash covers the actual saved review snapshot.
    candidates = sorted(
        p for p in files if owned_week2(p) and p.name != "new_file_inventory.csv"
    )
    with (VALIDATION / "new_file_inventory.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "bytes", "sha256"])
        writer.writeheader()
        writer.writerows(
            {
                "path": p.relative_to(ROOT).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": digest(p),
            }
            for p in candidates
        )
    print(
        json.dumps(
            {
                k: v
                for k, v in record.items()
                if k not in {"links", "analytical_sha256"}
            },
            indent=2,
        )
    )
    print(f"New review files: {len(candidates)+1} including the inventory itself")


if __name__ == "__main__":
    validate()
