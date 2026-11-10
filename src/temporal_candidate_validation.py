"""Saved-development verification extracted from c18a417; no model execution."""
from __future__ import annotations
import argparse
import csv
from decimal import Decimal
import hashlib
import importlib.metadata
import io
import json
import math
from pathlib import Path
import platform

ROOT=Path(__file__).resolve().parents[1]
def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def csv_rows(path):
    return list(csv.DictReader(io.StringIO(Path(path).read_bytes().decode("utf-8-sig"))))

def verify_temporal_candidate(root=ROOT):
    root=Path(root)
    """Inspect draft metadata/code hashes only; no features, labels or execution."""
    directory = root / "outputs/validation/technical_closure/temporal_candidate"
    raw = (directory / "temporal_bound_freeze.json").read_bytes()
    packet = json.loads(raw)
    require(packet["status"] == "DRAFT_NOT_AUTHORIZED" and
            all(v is None for v in packet["member_approval_links"].values()), "Candidate must remain unapproved")
    require(not packet["operational_readiness_verified"] and not packet["custodian_test_eligibility_confirmed"],
            "Candidate must not imply readiness or custodian acceptance")
    expected = {name: sha((root / "src" / name).read_bytes()) for name in
                ("__init__.py", "core_model_data.py", "temporal_evaluation.py", "temporal_handoff.py")}
    require(packet["implementation_sha256"] == expected, "Candidate implementation pins are stale")
    require(packet["models"] == ["linear", "persistence", "training_mean"] and
            packet["expected_test_count"] == len(packet["expected_ids"]) == len(set(packet["expected_ids"])) == 146 and
            packet["sample"] == "primary_AD" and packet["years"] == [2025, 2026] and
            packet["range_tolerance_pp"] == 1e-10 and packet["prediction_clipping"] is False,
            "Candidate frozen specification differs")
    require(packet["feature_sha256"] == "60768a051d082b26ba3046908dbfc5d17aa708e8950a71e3485e27a4285c615a",
            "Candidate feature pin differs")
    sources = {name: sha((root / "outputs/model_results/development" / name).read_bytes()) for name in
               ("manifest.json", "model_configuration.json", "linear_coefficients.csv", "linear_residuals.csv")}
    require(packet["source_sha256"] == sources, "Candidate development pins differ")
    residuals = [r for r in csv_rows(root / "outputs/model_results/development/linear_residuals.csv")
                 if r['sample'] == 'primary_AD']
    require(len(residuals) == 156 and packet['development_training_mean_percent'] ==
            math.fsum(float(r['observed_percent']) for r in residuals) / len(residuals), "Candidate training mean differs")
    template = json.loads((directory / "execution_record_TEMPLATE.json").read_bytes())
    require(template['status'] == 'DRAFT_NOT_AUTHORIZED' and template['freeze_sha256'] == sha(raw) and
            all(v is None for v in template['member_approval_links'].values()) and
            template['runtime_identity'] == {'host': None, 'user': None}, "Execution template must remain draft")
    original = (root / "outputs/validation/temporal_bound_freeze_draft/temporal_bound_freeze.json").read_bytes()
    require(sha(original) == "0f61f6b17703924d2dc86075cfb7c3d2aa24c6ced734793df67376f17db688f5",
            "Original temporal draft changed")
    return {"candidate_sha256": sha(raw), "original_draft_preserved": True,
            "status": "DRAFT_NOT_AUTHORIZED", "features_or_outcomes_read": False,
            "implementation_sha256": expected}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',required=True)
    parser.parse_args()
    print(json.dumps(verify_temporal_candidate(),indent=2))
