"""External, allowlisted synthetic and saved-development audit; no temporal execution."""
import hashlib
import json
import os
import pathlib
import platform
import re
import subprocess
import sys

workspace = pathlib.Path(r'C:\MDA\2026\Term 5\Final_Project')
root = pathlib.Path(sys.argv[1]).resolve()
output = pathlib.Path(sys.argv[2]).resolve()
output.mkdir(parents=True, exist_ok=False)
temporary = output / 'temporary'
temporary.mkdir()
accepted = output / 'accepted_inputs'
sources = {f'data/processed/{n}':f'data/processed/{n}' for n in ('cleaned_analytical_dataset.csv','cleaned_analytical_dataset_lineage.csv','cleaned_analytical_dataset_manifest.json')}
sources.update({f'development_transitions/{n}':f'data/interim/week3_transitions_provisional_v4/{n}' for n in ('development.csv','sensitivity_development.csv','transition_pairs.csv')})
sources['development_transitions/transition_manifest.json']='data/reference/week4_modeling/transition_manifest.json'
hashes = {}
for destination, source in sources.items():
    raw = (root/source).read_bytes()
    target=accepted/destination
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(raw)
    hashes[source]=hashlib.sha256(raw).hexdigest()
env={k:v for k,v in os.environ.items() if not k.startswith(('DAMO','CAPSTONE'))}
env.update(TEMP=str(temporary),TMP=str(temporary),MPLCONFIGDIR=str(temporary/'matplotlib'),PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',DAMO_WEEK4_ACCEPTED_ROOT=str(accepted),DAMO_WEEK4_ACCEPTED_MANIFEST_SHA256=hashes['data/processed/cleaned_analytical_dataset_manifest.json'],DAMO_PANEL_SHARED_SRC=str(workspace/'Repo/phase2-development-verification/data/reference/technical_closure/shared-62ae3f'))
allowlist=('test_predictive_modeling.py','test_model_inputs.py','test_model_handoff.py','test_model_integration.py','test_statistical_findings.py','test_week3_transitions.py','test_state_panel.py','test_panel_handoff.py','test_development_panel_build.py','test_visualization_export.py','test_o1_4_evidence.py','test_o1_4_nested_models.py','test_data_audit.py','test_audit_diagnostics.py','test_data_quality.py','test_coverage_matrix.py','test_coverage_visualization.py','test_core_transitions.py','test_core_isolation.py','test_transition_dataset.py','test_panel_contract.py')
results=[]
for name in allowlist:
    if not (root/'tests'/name).is_file(): continue
    command=[sys.executable,'-B','-m','unittest','discover','-s','tests','-p',name,'-v']
    completed=subprocess.run(command,cwd=root,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
    log=completed.stdout+completed.stderr
    (output/(name+'.log')).write_text(log,encoding='utf-8')
    count=re.search(r'Ran (\d+) tests? in',log)
    skips=re.search(r'skipped=(\d+)',log)
    item=dict(suite=name,returncode=completed.returncode,tests_run=int(count[1]) if count else 0,skipped=int(skips[1]) if skips else 0,log_sha256=hashlib.sha256(log.encode()).hexdigest())
    item['passed']=item['returncode']==0 and item['tests_run']>0
    results.append(item)
    print(json.dumps(item),flush=True)
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in hashes.items())
report=dict(schema='integration-main-safe-tests-v1',target_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),target_tree=subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=root,text=True).strip(),python=platform.python_version(),external_runner_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),external_pinned_shared_code=str(env['DAMO_PANEL_SHARED_SRC']),suites=results,tests_run=sum(x['tests_run'] for x in results),skipped=sum(x['skipped'] for x in results),passed=all(x['passed'] for x in results),accepted_input_sha256=hashes,protected_outcomes_accessed=False,real_temporal_predictions_or_scores_generated=False,independent_human_review=False)
(output/'test_results.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('suites','accepted_input_sha256')}),flush=True)
raise SystemExit(0 if report['passed'] else 1)
