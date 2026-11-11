"""Policy/probe tests use synthetic paths and mocked sockets; no live network access."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from src import core_isolation_check as check
from src import core_runtime as runtime


def approved_synthetic_policy():
    policy = runtime.policy_template()
    policy["expected_principal"] = "synthetic-model-principal"
    policy["expected_runtime_manifest_sha256"] = "a" * 64
    policy["approval"].update(approved=True, record_reference="synthetic-test-record-not-real-approval")
    policy["offline_network_configuration_confirmed"] = True
    for item in policy["filesystem"]:
        item.update(path=str(Path.cwd() / "synthetic-denied-file"), custodian_confirmed_location=True)
    for item in policy["network_probes"]:
        item["baseline_reachable_confirmed"] = True
        if item["purpose"] == "direct_ip_control":
            item["host"] = "192.0.2.1"  # Documentation-only synthetic fixture, never connected.
    return policy


class IsolationProbeTests(unittest.TestCase):
    def test_unapproved_policy_and_wrong_identity_never_probe_access(self):
        policies = [runtime.policy_template(), approved_synthetic_policy()]
        policies[1]["expected_principal"] = "different-principal"
        for policy in policies:
            with patch.object(check, "actual_identity", return_value={"principal": "synthetic-model-principal", "account": "synthetic"}), \
                 patch.object(check, "runtime_integrity", return_value=True), \
                 patch.object(check, "probe_file", side_effect=AssertionError("No file probe allowed")), \
                 patch.object(check, "probe_network", side_effect=AssertionError("No network probe allowed")):
                result = check.run_checks("unused", policy)
            self.assertEqual(result["status"], "NOT_VERIFIED")
            self.assertFalse(result["model_selection_authorized"])

    def test_file_probe_never_reads_contents_and_rejects_readable_target(self):
        item = approved_synthetic_policy()["filesystem"][0]
        handle = Mock()
        handle.__enter__ = Mock(return_value=handle)
        handle.__exit__ = Mock(return_value=False)
        handle.read.side_effect = AssertionError("File contents must never be read")
        with patch.object(Path, "open", return_value=handle):
            result = check.probe_file(item)
        self.assertFalse(result["passed"])
        self.assertEqual(result["observed"], "readable")
        handle.read.assert_not_called()

    def test_permission_denial_is_distinct_from_unconfirmed_missing_path(self):
        item = approved_synthetic_policy()["filesystem"][0]
        with patch.object(Path, "open", side_effect=PermissionError):
            self.assertTrue(check.probe_file(item)["passed"])
        with patch.object(Path, "open", side_effect=FileNotFoundError):
            self.assertFalse(check.probe_file(item)["passed"])
            item["expectation"] = "not_mounted"
            self.assertFalse(check.probe_file(item)["passed"])
            item["host_existence_and_no_mount_confirmed"] = True
            self.assertTrue(check.probe_file(item)["passed"])

    def test_missing_positive_network_baseline_never_connects(self):
        item = runtime.policy_template()["network_probes"][0]
        with patch.object(check.socket, "create_connection", side_effect=AssertionError("No socket call allowed")):
            self.assertFalse(check.probe_network(item)["passed"])

    def test_network_connectivity_fails_offline_check_and_failures_need_signoff(self):
        item = approved_synthetic_policy()["network_probes"][0]
        connection = Mock()
        with patch.object(check.socket, "create_connection", return_value=connection):
            self.assertFalse(check.probe_network(item)["passed"])
        connection.close.assert_called_once()
        with patch.object(check.socket, "create_connection", side_effect=OSError):
            self.assertTrue(check.probe_network(item)["passed"])

    def test_successful_mocked_checks_never_authorize_selection(self):
        policy = approved_synthetic_policy()
        with patch.object(check, "actual_identity", return_value={"principal": policy["expected_principal"], "account": "synthetic"}), \
             patch.object(check, "runtime_integrity", return_value=True), \
             patch.object(Path, "open", side_effect=PermissionError), \
             patch.object(check.socket, "create_connection", side_effect=OSError):
            result = check.run_checks("unused", policy)
        self.assertEqual(result["status"], "CHECKS_PASSED_PENDING_REVIEWER_SIGNOFF")
        self.assertFalse(result["model_selection_authorized"])
        self.assertFalse(result["full_target_isolation_established"])
        self.assertEqual(len(result["file_checks"]), 4)
        self.assertEqual(len(result["network_checks"]), 3)

    def test_incomplete_probe_inventory_or_bad_ip_cannot_pass_prerequisites(self):
        for modification in ("missing_file", "invalid_ip", "offline_unconfirmed"):
            policy = approved_synthetic_policy()
            if modification == "missing_file":
                policy["filesystem"].pop()
            elif modification == "invalid_ip":
                policy["network_probes"][-1]["host"] = "not-an-ip.invalid"
            else:
                policy["offline_network_configuration_confirmed"] = False
            with patch.object(check, "actual_identity", return_value={"principal": policy["expected_principal"], "account": "synthetic"}), \
                 patch.object(check, "runtime_integrity", return_value=True), \
                 patch.object(check, "probe_network", side_effect=AssertionError("No live network")):
                self.assertEqual(check.run_checks("unused", policy)["status"], "NOT_VERIFIED")


@unittest.skipUnless(os.environ.get("CAPSTONE_SOURCE_ROOT"), "Set source root and generate the public model package first")
class RuntimeBundleTests(unittest.TestCase):
    def test_minimal_bundle_hashes_schema_and_forbidden_artifact_rejection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = runtime.REPO_ROOT / "outputs/model_results/core_handoff/model_package"
            a, b = root / "a", root / "b"
            runtime.export_runtime(package, a)
            runtime.export_runtime(package, b)
            self.assertTrue(check.runtime_integrity(a))
            self.assertTrue(check.runtime_integrity(b))
            expected_pin = runtime.coverage.sha256(a / "runtime_manifest.json")
            self.assertTrue(check.runtime_integrity(a, expected_manifest_sha256=expected_pin))
            self.assertFalse(check.runtime_integrity(a, expected_manifest_sha256="0" * 64))
            for p in a.rglob("*"):
                if p.is_file():
                    self.assertEqual(runtime.coverage.sha256(p), runtime.coverage.sha256(b / p.relative_to(a)))
            for forbidden in ("core_test_labels.csv", ".git/config", "coverage_matrix.csv"):
                target = a / forbidden
                target.parent.mkdir(exist_ok=True)
                target.write_text("synthetic-forbidden-artifact", encoding="utf-8")
                self.assertFalse(check.runtime_integrity(a))
                with self.assertRaises(ValueError):
                    runtime.export_runtime(package, a)
                target.unlink()
                if target.parent != a:
                    target.parent.rmdir()
            policy = json.loads((a / "policy.template.json").read_text())
            self.assertFalse(policy["approval"]["approved"])
            self.assertIsNone(policy["expected_principal"])
            (a / "core_model_data.py").write_text("synthetic-tampered-code", encoding="utf-8")
            self.assertFalse(check.runtime_integrity(a))


if __name__ == "__main__":
    unittest.main()
