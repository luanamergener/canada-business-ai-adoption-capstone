"""Prepare a minimal transfer bundle; this operation does not create isolation."""
import argparse
import json
import shutil
from pathlib import Path

from . import core_model_data as model
from . import coverage_matrix as coverage

REPO_ROOT = Path(__file__).resolve().parent.parent


def policy_template():
    return {"schema_version": 1, "expected_principal": None, "expected_runtime_manifest_sha256": None,
            "approval": {"reviewer": "Carlos Villarreal", "approved": False, "record_reference": None},
            "offline_network_configuration_confirmed": False,
            "filesystem": [{"role": role, "path": None, "expectation": "permission_denied",
                            "custodian_confirmed_location": False, "host_existence_and_no_mount_confirmed": False}
                           for role in ("raw_2026", "restricted_labels", "w1_01_coverage", "git_history")],
            "network_probes": [{"purpose": purpose, "host": host, "port": 443, "baseline_reachable_confirmed": False}
                               for purpose, host in (("github", "github.com"),
                                                     ("statistics_canada", "www150.statcan.gc.ca"),
                                                     ("direct_ip_control", "REVIEWER_SUPPLIED_KNOWN_REACHABLE_IP"))]}


def export_runtime(package_root, output_dir):
    package, output = Path(package_root).resolve(), Path(output_dir).resolve()
    if output.is_relative_to(package) or package.is_relative_to(output):
        raise ValueError("Runtime output must be disjoint from model package")
    model.load_model_package(package)  # Only approved schemas, no raw sources/labels.
    sources = {"core_model_data.py": Path(model.__file__),
               "isolation_check.py": Path(__file__).with_name("core_isolation_check.py"),
               **{f"model_package/{name}": package / name for name in (*model.FILES, "package_manifest.json")}}
    expected = set(sources) | {"policy.template.json", "runtime_manifest.json"}
    if output.exists():
        entries = list(output.rglob("*"))
        if (any(p.is_symlink() for p in entries)
                or any(p.relative_to(output).as_posix() not in expected for p in entries if p.is_file())
                or any(p.relative_to(output).as_posix() != "model_package" for p in entries if p.is_dir())):
            raise ValueError("Runtime output contains non-allowlisted files or symlinks")
    output.mkdir(parents=True, exist_ok=True)
    (output / "model_package").mkdir(exist_ok=True)
    for relative, original in sources.items():
        destination = output / relative
        if destination.is_symlink():
            raise ValueError("Runtime destination must not be a symlink")
        shutil.copyfile(original, destination)
    def write_json(path, obj):
        with path.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(obj, indent=2) + "\n")
    write_json(output / "policy.template.json", policy_template())
    manifest = {"schema_version": 1, "task": "W1-02", "isolation_established": False,
                "status": "TRANSFER_BUNDLE_ONLY_NOT_AN_ISOLATED_ENVIRONMENT",
                "files": {name: coverage.sha256(output / name) for name in (*sources, "policy.template.json")}}
    write_json(output / "runtime_manifest.json", manifest)
    return {"files": len(expected), "isolation_established": False, "restricted_values_copied": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, default=Path("outputs/core/model_package"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/core/runtime_bundle"))
    args = parser.parse_args()
    print(json.dumps(export_runtime(args.package_root, args.output_dir), indent=2))


if __name__ == "__main__":
    main()
