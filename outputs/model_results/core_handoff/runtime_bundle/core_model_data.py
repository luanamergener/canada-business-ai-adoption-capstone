"""Standalone model-facing audit loader. No raw-source or restricted-label loader.

Deploy this module and the three-file model package WITHOUT the full repository.
The default audit read is not an assertion of OS isolation. Actual model selection
is blocked until a separately reviewed isolation boundary is provisioned.
"""
import csv
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

FEATURES = ("geography_code", "industry_code", "prior_q2_adoption_percent")
COMMON_FIELDS = ("transition_id", "geography_code", "industry_code", "predictor_year",
                 "target_year", "prior_q2_adoption_percent")
DEVELOPMENT_FIELDS = COMMON_FIELDS + ("next_q2_adoption_percent",)
TEST_FIELDS = COMMON_FIELDS
FILES = {"development.csv": (DEVELOPMENT_FIELDS, 156, (2024, 2025)),
         "temporal_test_features.csv": (TEST_FIELDS, 146, (2025, 2026))}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_rows(rows, fields, years, expected_count=None):
    """Validate allowlisted schemas and keys without inspecting other files."""
    require(tuple(fields) in (DEVELOPMENT_FIELDS, TEST_FIELDS), "Unapproved model-facing schema")
    allowed_years = (2024, 2025) if tuple(fields) == DEVELOPMENT_FIELDS else (2025, 2026)
    require(tuple(years) == allowed_years, "Invalid model-facing temporal direction")
    ids, keys = set(), set()
    for row in rows:
        require(set(row) == set(fields), "Unexpected or missing model-facing columns")
        geo, industry = row["geography_code"], row["industry_code"]
        require(geo in ("10", "11", "12", "13", "24", "35", "46", "47", "48", "59", "60", "61", "62"), "Invalid geography")
        require(industry in ("11", "21", "23", "31-33", "41", "44-45", "48-49", "51", "52", "53", "54", "56", "62", "71", "72", "81"), "Invalid industry")
        require((row["predictor_year"], row["target_year"]) == tuple(map(str, years)), "Unexpected model-facing years")
        key = (geo, industry, *years)
        identifier = f"core:{geo}:{industry}:{years[0]}:{years[1]}"
        require(row["transition_id"] == identifier, "Transition identifier mismatch")
        require(key not in keys and identifier not in ids, "Duplicate model-facing transition key")
        ids.add(identifier)
        keys.add(key)
        for field in ("prior_q2_adoption_percent",) + (("next_q2_adoption_percent",) if tuple(fields) == DEVELOPMENT_FIELDS else ()):
            try:
                number = Decimal(row[field])
            except (InvalidOperation, TypeError) as exc:
                raise ValueError("Invalid or missing model-facing numeric estimate") from exc
            require(number.is_finite() and 0 <= number <= 100, "Invalid model-facing percentage")
    if expected_count is not None:
        require(len(rows) == expected_count, "Unexpected model-facing row count")


def load_model_package(package_root, *, for_model_selection=False):
    if for_model_selection:
        raise PermissionError("Model selection blocked: isolated runtime/access restrictions have not been verified")
    root = Path(package_root)
    require(root.is_dir() and not root.is_symlink(), "Supply the dedicated model-package directory")
    expected_names = set(FILES) | {"package_manifest.json"}
    entries = list(root.iterdir())
    require({p.name for p in entries} == expected_names, "Only the three allowlisted model-package files are permitted")
    require(all(p.is_file() and not p.is_symlink() for p in entries), "Symlinks and extra directories are not permitted")
    with (root / "package_manifest.json").open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    require(set(manifest) == {"schema_version", "features", "files", "isolation_verified"}, "Unexpected package manifest schema")
    require(manifest["schema_version"] == 1 and manifest["features"] == list(FEATURES), "Feature allowlist mismatch")
    require(manifest["isolation_verified"] is False and set(manifest["files"]) == set(FILES), "Invalid package access contract")
    loaded = {}
    for name, (fields, count, years) in FILES.items():
        path = root / name
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        require(digest == manifest["files"][name], "Model package hash mismatch")
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            require(tuple(reader.fieldnames or ()) == fields, "Unexpected model-facing CSV schema")
            rows = list(reader)
        validate_rows(rows, fields, years, count)
        loaded[name] = rows
    return loaded


def feature_matrix(rows):
    """Only explicitly approved predictors; identifiers, dates and outcomes excluded."""
    return [{field: row[field] for field in FEATURES} for row in rows]
