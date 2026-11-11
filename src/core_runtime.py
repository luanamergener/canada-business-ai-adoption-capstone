"""Prepare a minimal transfer bundle; this operation does not create isolation."""
import argparse
import json
import shutil
import hashlib
import os
import tempfile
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


def export_temporal_runtime(package_root, result_dir, freeze_path, output_dir):
    """Export only the frozen prediction dependencies; never execute prediction.

    Schema 1 remains the unchanged loader-only bundle. Schema 2 has its own
    explicit checker inventory and requires a newly reviewed manifest/policy.
    """
    from . import temporal_handoff as handoff
    package,result,freeze,output=map(lambda p:Path(p).resolve(),(package_root,result_dir,freeze_path,output_dir))
    if output.exists() or Path(output_dir).is_symlink():
        raise ValueError('Use a fresh temporal runtime destination')
    if any((p/'.git').exists() for p in (output,*output.parents)):
        raise ValueError('Temporal transfer bundle must be outside every Git worktree')
    if any(output.is_relative_to(p) or p.is_relative_to(output) for p in (package,result,freeze)):
        raise ValueError('Temporal runtime overlaps its sources')
    loaded = model.load_model_package(package)
    freeze_raw=freeze.read_bytes();packet=json.loads(freeze_raw)
    if (packet['status']!='DRAFT_NOT_AUTHORIZED' or
            packet['implementation_sha256']!=handoff.implementation_hashes() or
            packet['models']!=list(handoff.t.MODELS) or packet['sample']!='primary_AD' or
            packet['years']!=[2025,2026] or packet['prediction_clipping'] is not False):
        raise ValueError('Unreviewed runtime/packet specification')
    names={'manifest.json','model_configuration.json','linear_coefficients.csv','linear_residuals.csv'}
    if set(packet['source_sha256'])!=names:
        raise ValueError('Unexpected frozen model inventory')
    files={f'model_package/{name}':(package/name).read_bytes() for name in (*model.FILES,'package_manifest.json')}
    if hashlib.sha256(files['model_package/temporal_test_features.csv']).hexdigest()!=packet['feature_sha256']:
        raise ValueError('Runtime feature hash differs from freeze')
    ids = sorted(r['transition_id'] for r in loaded['temporal_test_features.csv'])
    if (packet['package_manifest_sha256'] != hashlib.sha256(files['model_package/package_manifest.json']).hexdigest()
            or packet['expected_ids'] != ids or packet['expected_test_count'] != len(ids)):
        raise ValueError('Runtime package/cohort differs from freeze')
    for name,expected in packet['source_sha256'].items():
        files['frozen_model/'+name]=handoff.read_exact(result/name,expected)
    for name in ('__init__.py','core_model_data.py','temporal_evaluation.py','temporal_handoff.py'):
        files['src/'+name]=(REPO_ROOT/'src'/name).read_bytes()
    files['temporal_bound_freeze.json']=freeze_raw
    files['isolation_check.py']=Path(__file__).with_name('core_isolation_check.py').read_bytes()
    files['policy.template.json']=(json.dumps(policy_template(),indent=2)+'\n').encode()
    manifest={'schema_version':2,'task':'FROZEN_TEMPORAL_PREDICTION_TRANSFER',
              'isolation_established':False,'execution_authorized':False,
              'freeze_sha256':hashlib.sha256(freeze_raw).hexdigest(),
              'status':'TRANSFER_BUNDLE_ONLY_NOT_AN_ISOLATED_ENVIRONMENT',
              'files':{name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()}}
    files['runtime_manifest.json']=(json.dumps(manifest,indent=2)+'\n').encode()
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent,prefix='.temporal-runtime-') as temp:
        stage=Path(temp)/'bundle';stage.mkdir()
        for name,raw in files.items():
            target=stage/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        from .core_isolation_check import runtime_integrity
        if not runtime_integrity(stage,hashlib.sha256(files['runtime_manifest.json']).hexdigest()):
            raise ValueError('Temporal runtime inventory/hash validation failed')
        if output.exists() or output.is_symlink():
            raise ValueError('Runtime destination appeared')
        os.rename(stage,output)
    return {'files':len(files),'schema_version':2,'isolation_established':False,
            'execution_authorized':False,'restricted_values_copied':False,
            'runtime_manifest_sha256':hashlib.sha256(files['runtime_manifest.json']).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, default=Path("outputs/model_results/core_handoff/model_package"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/model_results/core_handoff/runtime_bundle"))
    parser.add_argument('--temporal-freeze',type=Path,help='Opt in to the schema-2 frozen prediction transfer bundle')
    parser.add_argument('--result-dir',type=Path,default=REPO_ROOT/'outputs/model_results/development')
    args = parser.parse_args()
    result=(export_temporal_runtime(args.package_root,args.result_dir,args.temporal_freeze,args.output_dir)
            if args.temporal_freeze else export_runtime(args.package_root,args.output_dir))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
