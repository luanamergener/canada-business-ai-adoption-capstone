"""Standalone evidence probe; never authorizes model selection or reads target bytes.

Run in the proposed offline runtime under its actual model-running identity.
Reviewer approval is an external governance step, not a security property of JSON.
"""
import argparse
import csv
import hashlib
import io
import ipaddress
import json
import os
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROLES = {"raw_2026", "restricted_labels", "w1_01_coverage", "git_history"}


def actual_identity():
    """Use OS identity, not spoofable USER/USERNAME environment variables."""
    if os.name == "nt":
        result = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"], text=True)
        account, sid = next(csv.reader(io.StringIO(result.strip())))
        return {"principal": sid, "account": account}
    return {"principal": f"uid:{os.geteuid()}", "account": subprocess.check_output(["id", "-un"], text=True).strip()}


def runtime_integrity(root, expected_manifest_sha256=None):
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        return False
    manifest_path = root / "runtime_manifest.json"
    try:
        manifest_bytes = manifest_path.read_bytes()
        if expected_manifest_sha256 is not None and hashlib.sha256(manifest_bytes).hexdigest() != expected_manifest_sha256:
            return False
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        hashes = manifest["files"]
        required = {"core_model_data.py", "isolation_check.py", "policy.template.json",
                    "model_package/development.csv", "model_package/temporal_test_features.csv",
                    "model_package/package_manifest.json"}
        directories={"model_package"}
        if manifest['schema_version']==2:
            required={"isolation_check.py","policy.template.json","temporal_bound_freeze.json",
                      "model_package/development.csv","model_package/temporal_test_features.csv","model_package/package_manifest.json",
                      "src/__init__.py","src/core_model_data.py","src/temporal_evaluation.py","src/temporal_handoff.py",
                      "frozen_model/manifest.json","frozen_model/model_configuration.json",
                      "frozen_model/linear_coefficients.csv","frozen_model/linear_residuals.csv"}
            directories={"model_package","src","frozen_model"}
        elif manifest['schema_version']!=1:
            return False
        if set(hashes) != required:
            return False
        entries = list(root.rglob("*"))
        if any(p.is_symlink() for p in entries):
            return False
        actual_files = {p.relative_to(root).as_posix() for p in entries if p.is_file()}
        actual_dirs = {p.relative_to(root).as_posix() for p in entries if p.is_dir()}
        if actual_files != required | {"runtime_manifest.json"} or actual_dirs != directories:
            return False
        for relative, expected in hashes.items():
            with (root / relative).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    return False
        return True
    except (OSError, KeyError, ValueError, TypeError):
        return False


def probe_file(item):
    """Try opening only; never read, log, return or hash denied file contents."""
    result = {"role": item.get("role"), "passed": False}
    path_text = item.get("path")
    if (not isinstance(path_text, str) or not Path(path_text).is_absolute()
            or item.get("custodian_confirmed_location") is not True):
        return {**result, "observed": "unconfirmed_location"}
    try:
        with Path(path_text).open("rb"):
            pass
        observed = "readable"
    except PermissionError:
        observed = "permission_denied"
    except FileNotFoundError:
        observed = "not_mounted"
    except OSError:
        observed = "other_error"
    # Missing/typoed files are not equivalent to permission denial. Carlos must confirm host
    # existence and the no-mount topology before a NOT_MOUNTED expectation is permitted.
    passed = observed == item.get("expectation") and observed in ("permission_denied", "not_mounted")
    if observed == "not_mounted":
        passed = passed and item.get("host_existence_and_no_mount_confirmed") is True
    return {**result, "observed": observed, "passed": passed}


def probe_network(item):
    result = {"host": item.get("host"), "port": item.get("port"), "passed": False}
    host, port = item.get("host"), item.get("port")
    if not isinstance(host, str) or type(port) is not int or not 0 < port < 65536 or item.get("baseline_reachable_confirmed") is not True:
        return {**result, "observed": "unconfirmed_positive_baseline"}
    try:
        connection = socket.create_connection((host, port), timeout=3)
        connection.close()
        return {**result, "observed": "connected"}
    except OSError:
        # Finite failed probes are evidence, not proof of global network unavailability.
        return {**result, "observed": "connection_failed", "passed": True}


def run_checks(bundle_root, policy):
    identity = actual_identity()
    manifest_pin = policy.get("expected_runtime_manifest_sha256")
    pin_present = isinstance(manifest_pin, str) and len(manifest_pin) == 64 and all(c in "0123456789abcdef" for c in manifest_pin)
    evidence = {"schema_version": 1, "task": "W1-02", "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                "identity": identity, "runtime_integrity": runtime_integrity(bundle_root, expected_manifest_sha256=manifest_pin),
                "status": "NOT_VERIFIED", "model_selection_authorized": False,
                "full_target_isolation_established": False, "file_checks": [], "network_checks": []}
    approval = policy.get("approval", {})
    prerequisites = (evidence["runtime_integrity"] and pin_present and policy.get("schema_version") == 1
                     and approval.get("reviewer") == "Carlos Villarreal" and approval.get("approved") is True
                     and bool(approval.get("record_reference"))
                     and policy.get("expected_principal") == identity["principal"])
    files = policy.get("filesystem", [])
    network = policy.get("network_probes", [])
    try:
        direct_controls = [r for r in network if r.get("purpose") == "direct_ip_control"]
        valid_ip_control = bool(direct_controls) and all(ipaddress.ip_address(r["host"]) for r in direct_controls)
    except (ValueError, KeyError, TypeError):
        valid_ip_control = False
    prerequisites = (prerequisites and len(files) == 4 and {r.get("role") for r in files} == ROLES
                     and policy.get("offline_network_configuration_confirmed") is True
                     and isinstance(network, list) and len(network) >= 3 and valid_ip_control
                     and {r.get("purpose") for r in network} >= {"github", "statistics_canada", "direct_ip_control"}
                     and any(r.get("purpose") == "github" and r.get("host") == "github.com" and r.get("port") == 443 for r in network)
                     and any(r.get("purpose") == "statistics_canada" and r.get("host") == "www150.statcan.gc.ca" and r.get("port") == 443 for r in network))
    if not prerequisites:
        evidence["reason"] = "Reviewer-approved policy, actual identity, offline configuration and complete probe baseline required; no access probes attempted"
        return evidence
    evidence["file_checks"] = [probe_file(item) for item in files]
    evidence["network_checks"] = [probe_network(item) for item in network]
    passed = all(r["passed"] for r in evidence["file_checks"] + evidence["network_checks"])
    evidence["status"] = "CHECKS_PASSED_PENDING_REVIEWER_SIGNOFF" if passed else "CHECKS_FAILED"
    evidence["reason"] = "Scoped checks require Carlos's independent OS topology/network review and evidence signoff; no automatic selection authorization"
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity", action="store_true", help="Print OS principal for a reviewer-approved policy; no network/file probes")
    parser.add_argument("--bundle-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--policy", type=Path)
    args = parser.parse_args()
    if args.identity:
        print(json.dumps(actual_identity(), indent=2))
        return
    if args.policy is None:
        parser.error("--policy is required unless --identity is used")
    with args.policy.open(encoding="utf-8") as stream:
        policy = json.load(stream)
    result = run_checks(args.bundle_root, policy)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "CHECKS_PASSED_PENDING_REVIEWER_SIGNOFF" else 2)


if __name__ == "__main__":
    main()
