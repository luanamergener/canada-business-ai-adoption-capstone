"""Offline orchestration of the current analytical model; no historical overwrite.

Accepted mode starts with the frozen cleaned release. Raw mode additionally
reconstructs that release from the two local, hash-checked source tables. A run
is a reproduction, not a newly untouched temporal experiment. Private outcomes
are opened only after the fixed-specification predictions have been serialized
and hashed. No model selection uses those outcomes.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import csv
import hashlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import shutil
import socket
import tempfile
from unittest.mock import patch
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LABEL_FIELDS = ('transition_id','geography_code','industry_code','target_year','observed_percent')
DEFAULTS = {
    'schema': 'offline-pipeline-v1', 'mode': 'full', 'data_mode': 'accepted',
    'output_parent': '../capstone-runs', 'private_labels': None,
    'source_root': None, 'context_mode': 'cached', 'render_figures': True,
}
INPUTS = {
    'panel_path': 'data/processed/cleaned_analytical_dataset.csv',
    'lineage_path': 'data/processed/cleaned_analytical_dataset_lineage.csv',
    'acceptance_manifest': 'data/processed/cleaned_analytical_dataset_manifest.json',
    'development_csv': 'data/interim/week3_transitions_provisional_v4/development.csv',
    'sensitivity_csv': 'data/interim/week3_transitions_provisional_v4/sensitivity_development.csv',
    'transition_pairs_csv': 'data/interim/week3_transitions_provisional_v4/transition_pairs.csv',
    'transition_manifest': 'data/reference/week4_modeling/transition_manifest.json',
}
ACCEPTANCE_SHA256 = '16ba7fc39cbd475184eb98e5d5010003b8920d3c92972ea2638e94978393e9e0'
PACKAGE = 'outputs/model_results/core_handoff/model_package'
CONTEXT_TABLES = (
    'tableau_dashboard_provisional.csv','tableau_week4_planned_provisional.csv',
    'tableau_week4_reasons_provisional.csv','tableau_week4_changes_provisional.csv',
    'week4_planned_canada.csv','week4_planned_geography.csv',
    'week4_reasons_canada.csv','week4_changes_canada.csv',
)
CONTEXT_FIGURES=tuple('week4_'+name+'.'+suffix for name in
    ('planned_canada','planned_geography','reasons_canada','changes_canada') for suffix in ('png','svg'))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n', encoding='utf-8')


def rows(path):
    return parse_csv(Path(path).read_bytes())


def parse_csv(raw):
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    require(reader.fieldnames and len(reader.fieldnames)==len(set(reader.fieldnames)), 'Invalid CSV header')
    output = list(reader)
    require(output and all(None not in r and None not in r.values() for r in output), 'Empty or malformed CSV')
    return output


def write_csv(path, data):
    require(bool(data), 'Refuse an empty analytical export')
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]), lineterminator='\n')
        writer.writeheader(); writer.writerows(data)


def resolve(root, value):
    path = Path(value).expanduser()
    return (Path(root)/path).resolve() if not path.is_absolute() else path.resolve()


def configuration(path=None):
    cfg = dict(DEFAULTS)
    if path is not None:
        value = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        require(isinstance(value, dict) and set(value)<=set(DEFAULTS), 'Unknown pipeline configuration field')
        cfg.update(value)
    require(cfg['schema']=='offline-pipeline-v1', 'Unknown pipeline configuration schema')
    require(cfg['mode'] in ('full','predict-only'), 'Choose full or predict-only mode')
    require(cfg['data_mode'] in ('accepted','raw'), 'Choose accepted or raw data mode')
    require(cfg['context_mode'] in ('cached','raw'), 'Choose cached or raw context mode')
    require(type(cfg['render_figures']) is bool, 'render_figures must be Boolean')
    require(isinstance(cfg['output_parent'],str) and bool(cfg['output_parent'].strip()), 'Set an output parent')
    for name in ('private_labels','source_root'):
        require(cfg[name] is None or isinstance(cfg[name],str) and bool(cfg[name].strip()), 'Invalid input location')
    return cfg


@contextmanager
def offline():
    """Prevent this synchronous workflow from making network connections."""
    def blocked(*args, **kwargs):
        raise RuntimeError('Offline pipeline: network access is disabled')
    with patch.object(socket.socket, 'connect', blocked), patch.object(socket.socket, 'connect_ex', blocked), \
         patch.object(socket, 'create_connection', blocked), patch.object(socket, 'getaddrinfo', blocked):
        yield


def choose_labels():
    try:
        import tkinter as tk
        from tkinter.filedialog import askopenfilename
        window=tk.Tk();window.withdraw()
        try:
            value=askopenfilename(title='Select PRIVATE 2026 scoring labels (CSV or ZIP)',
                filetypes=[('Scoring labels','*.csv *.zip')])
        finally:
            window.destroy()
    except Exception as exc:
        raise ValueError('Set private_labels in config/offline_pipeline.local.json; a file dialog is unavailable') from exc
    require(bool(value), 'No private labels selected; run cancelled before model fitting')
    return value


def preflight(cfg, root=ROOT):
    """Validate public inputs and file locations. Never open private outcomes here."""
    from . import predictive_modeling as model
    from . import core_model_data as loader
    from . import visualization as visual
    root=Path(root).resolve()
    for package in ('numpy','pandas','scipy','scikit-learn','matplotlib','Pillow'):
        try:
            importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError as exc:
            raise ValueError('Missing dependency '+package+'; install requirements_closure.txt before going offline') from exc
    inputs={name:root/value for name,value in INPUTS.items()}
    loaded=model.load_accepted_development_inputs(**inputs,expected_acceptance_sha256=ACCEPTANCE_SHA256)
    model_config=json.loads((root/'config/week4_model_configuration.json').read_bytes())
    model.adopted_configuration(model_config)
    preservation=json.loads((root/'config/development_verification_sources.json').read_bytes())['preserved_sha256']
    require(sha(root/'config/week4_model_configuration.json')==preservation['config/week4_model_configuration.json'],
            'Model settings differ from the frozen specification; do not retune during reproduction')
    recorded=json.loads((root/'outputs/model_results/development/manifest.json').read_bytes())
    require(sha(model.__file__)==recorded['module_sha256'],'Model implementation differs from the recorded specification')
    package=root/PACKAGE
    feature_rows=loader.load_model_package(package)['temporal_test_features.csv']
    require(len(feature_rows)==146, 'Expected the fixed 146-segment temporal cohort')
    panel=visual.load_panel(panel_path=inputs['panel_path'],lineage_path=inputs['lineage_path'],manifest_path=inputs['acceptance_manifest'])
    lookup={(str(r.GEO),str(r.NAICS)):r for r in panel[panel.Year==2025].itertuples()}
    from decimal import Decimal
    for row in feature_rows:
        item=lookup.get((row['geography_code'],row['industry_code']))
        require(item is not None and item.actual_quality in set('ABCD') and item.actual_value_state=='numeric',
                'Invalid 2025 temporal predictor')
        require(Decimal(str(item.actual_use_pct))==Decimal(row['prior_q2_adoption_percent']), 'Temporal predictor differs from accepted panel')
    feature_hash=sha(package/'temporal_test_features.csv')
    package_hash=sha(package/'package_manifest.json')
    core_manifest=json.loads((package.parent/'core_manifest.json').read_bytes())
    require(feature_hash==core_manifest['output_hashes']['model_package/temporal_test_features.csv'] and
            package_hash==core_manifest['output_hashes']['model_package/package_manifest.json'],
            'Temporal cohort differs from the fixed original handoff')
    output=resolve(root,cfg['output_parent'])
    protected=[root/'data',root/'outputs',root/'config',root/'src']
    for source in protected:
        require(not output.is_relative_to(source) and not source.is_relative_to(output),
                'Use a separate run parent outside the repository data, code and recorded outputs')
    label_path=None
    if cfg['mode']=='full':
        require(cfg['private_labels'] is not None, 'Full mode needs the private 2026 label CSV/ZIP; select it with the F5 launcher')
        candidate=Path(cfg['private_labels']).expanduser()
        require(not candidate.is_symlink(), 'Private labels must be a regular file')
        label_path=resolve(root,candidate)
        require(label_path.is_file() and label_path.suffix.lower() in ('.csv','.zip'), 'Select a regular private CSV or ZIP')
        require(not label_path.is_relative_to(root) and not label_path.is_relative_to(output),
                'Keep private labels outside the repository and outside the run output parent')
        require(not any((p/'.git').exists() for p in (label_path.parent,*label_path.parent.parents)),
                'Private labels are inside a Git worktree; place them in an external folder such as C:/capstone-private')
    if cfg['data_mode']=='raw' or cfg['context_mode']=='raw':
        require(cfg['source_root'] is not None, 'Raw mode needs a local source_root; no downloads are performed')
        require(resolve(root,cfg['source_root']).is_dir(), 'Local source_root is missing')
    context={}
    if cfg['context_mode']=='cached':
        for name in CONTEXT_TABLES:
            path=root/'outputs/tables'/name
            require(path.is_file(), 'Missing cached context table: '+name)
            context[name]=sha(path)
        if cfg['render_figures']:
            for name in CONTEXT_FIGURES:
                require((root/'outputs/figures'/name).is_file(),'Missing cached context figure: '+name)
        cached=rows(root/'outputs/tables/tableau_dashboard_provisional.csv')
        require({r['Year'] for r in cached}=={'2024','2025'}, 'Context cache has unsupported years')
        require({r['family'] for r in cached}=={'actual','planned','reasons','changes'}, 'Context cache families differ')
    return dict(root=root,inputs=inputs,loaded=loaded,panel=panel,features=feature_rows,
                model_config=model_config,output_parent=output,label_path=label_path,context_hashes=context,
                feature_hash=feature_hash,package_hash=package_hash)


def prepare_data(plan,cfg,stage):
    import pandas as pd
    from . import data_preprocessing as prep
    from . import transition_dataset as transition
    accepted=json.loads(plan['inputs']['acceptance_manifest'].read_bytes())
    conf=accepted['configuration']
    frame=pd.read_csv(plan['inputs']['panel_path'],dtype={'GEO':str,'NAICS':str})
    if cfg['data_mode']=='raw':
        from . import data_audit as audit
        from . import build_development_panel as builder
        registry=audit.source_registry()
        source_root=resolve(plan['root'],cfg['source_root'])
        source_rows={}
        for year,table in ((2024,'33100825'),(2025,'33101004')):
            with audit.load_table(table,source_root=source_root,registry=registry,raw_subdir='data/raw') as reader:
                data=list(reader)
            audit_result=audit.audit_source_rows(data,tuple(data[0]) if data else (),registry[table])
            require(audit_result['status']=='PASSED_STRUCTURAL','Raw source structural audit failed')
            source_rows[year]=data
        rebuilt,lineage,_=builder.assemble(source_rows,audit_registry=registry,transition=transition)
        def canonical(data):
            data=data.sort_values(['Year','GEO','NAICS']).reset_index(drop=True)
            if 'actual_use_pct' in data:
                data=data.copy();data['actual_use_pct']=pd.to_numeric(data.actual_use_pct,errors='raise').astype(float)
            return data.astype(str).replace({'nan':'','None':''})
        expected=canonical(frame)
        actual=canonical(rebuilt)
        require(expected.equals(actual), 'Rebuilt raw panel differs from accepted panel; do not silently create a new release')
        expected_lineage=pd.read_csv(plan['inputs']['lineage_path'],dtype=str,keep_default_na=False)
        require(set(lineage.columns)==set(expected_lineage.columns),'Rebuilt lineage schema differs')
        actual_lineage=lineage[list(expected_lineage.columns)].astype(str)
        require(canonical(expected_lineage).equals(canonical(actual_lineage)), 'Rebuilt lineage differs from accepted release')
        frame=rebuilt
    prepared=prep.prepare_development_panel(years=(2024,2025),
        load_endpoint=lambda year:frame.loc[frame.Year==year,list(prep.STATE_COLUMNS)].copy(),
        adapt_endpoint=lambda data,year:data,geography_keys=conf['geography_keys'],
        industry_keys=conf['industry_keys'],state_quality_rules=conf['state_quality_rules'])
    require(len(prepared)==416, 'Prepared panel must retain all 416 candidates')
    target=stage/'validation/rebuilt_transitions'
    transition.build_development_transitions(panel_path=plan['inputs']['panel_path'],lineage_path=plan['inputs']['lineage_path'],
        manifest_path=plan['inputs']['acceptance_manifest'],
        eligibility_reference_path=plan['root']/'outputs/tables/transition_eligibility_preliminary.csv',
        model_reference_path=plan['root']/PACKAGE/'development.csv',output_dir=target)
    for filename,role in [('development.csv','development_csv'),('sensitivity_development.csv','sensitivity_csv'),('transition_pairs.csv','transition_pairs_csv')]:
        require((target/filename).read_bytes()==plan['inputs'][role].read_bytes(), 'Rebuilt transition export differs: '+filename)
    prepared.to_csv(stage/'tables/prepared_development_panel.csv',index=False)
    write_json(stage/'validation/preparation.json',{'data_mode':cfg['data_mode'],'rows':len(prepared),
        'raw_sources_rebuilt':cfg['data_mode']=='raw','accepted_release_replaced':False,
        'transition_exports_rebuilt_and_identical':True,'model_input_policy':'Original accepted seven files, after exact reconstruction checks'})


def descriptive(plan,stage):
    from . import statistical_analysis as stats
    data=plan['panel']
    for allowed,sample in [('ABCD','primary_AD'),('ABCDE','sensitivity_AE')]:
        for dimension,keys in [('year',['Year']),('geography',['Year','GEO','original_geography']),('industry',['Year','NAICS','original_industry'])]:
            out=stats.summarize(data,keys,allowed,sample)
            out['dataset_status']='ACCEPTED';out['dataset_frozen']=True
            out.to_csv(stage/'tables'/f'provisional_descriptive_{dimension}_{sample}.csv',index=False)
    from . import statistical_findings as findings
    table,report,excluded=findings.generate(plan['root']/'config/statistical_findings_sources.json',plan['root'])
    (stage/'tables/statistical_findings.csv').write_bytes(table)
    (stage/'validation/statistical_findings_historical_packet.md').write_bytes(report)
    write_json(stage/'validation/statistical_findings_source.json',{
        'role':'HISTORICAL_PINNED_FINDINGS_PACKET_REPRODUCTION',
        'fresh_descriptive_tables':'provisional_descriptive_*.csv in this run; release status ACCEPTED',
        'historical_source_metadata_preserved':True,'excluded_findings':len(excluded)})


def associations(plan,stage,development):
    from . import o1_4_evidence as evidence
    from . import o1_4_nested_models as nested
    from . import predictive_modeling as model
    import numpy as np
    from sklearn.linear_model import LinearRegression
    tables={name:rows(development/name) for name in evidence.SCHEMAS}
    manifest=json.loads((development/'manifest.json').read_bytes())
    contract=json.loads((plan['root']/'config/o1_4_sources.json').read_bytes())
    diagnostic=json.loads((development/'linear_diagnostics.json').read_bytes())
    aa,ss,dd=evidence.evidence(contract,tables,diagnostic,manifest,plan['model_config'])
    # Correct lineage strings to THIS run's exports, not the historical checkout.
    for group in (aa,ss,dd):
        for row in group:
            for key,value in list(row.items()):
                if key.startswith('source_') and isinstance(value,str):
                    row[key]=value.replace('outputs/model_results/development/','model_results/development/')
    for name,data in [('o1_4_adjusted_associations.csv',aa),('o1_4_sensitivity.csv',ss),('o1_4_diagnostic_summary.csv',dd)]:
        write_csv(stage/'tables'/name,data)
    metrics=[]
    for sample,key in [('primary_AD','primary_rows'),('sensitivity_AE','sensitivity_rows')]:
        data=plan['loaded'][key];x=model.feature_array(data);y=np.asarray(model.numeric_targets(data))
        full=model.build_candidate_pipeline('linear');full.fit(x,y)
        transform=full.named_steps['transform'];matrix=transform.transform(x)
        names=transform.get_feature_names_out([evidence.PRIOR,'geography_code','industry_code'])
        for name,indices in nested.restriction_columns(names).items():
            xx=matrix[:,indices];design=np.column_stack((np.ones(len(data)),xx))
            pred=LinearRegression().fit(xx,y).predict(xx)
            sse=math.fsum(float(a-b)**2 for a,b in zip(y,pred))
            mean=math.fsum(map(float,y))/len(y);sst=math.fsum((float(a)-mean)**2 for a in y)
            result=nested.scalar_fit_metrics(len(data),int(np.linalg.matrix_rank(design)),design.shape[1],sse,sst)
            metrics.append({'sample':sample,'model':name,'formula':nested.FORMULAS[name],
                'predictor_blocks':';'.join(nested.MODELS[name]),**result,
                'sample_ids_sha256':hashlib.sha256(json.dumps([r['transition_id'] for r in data]).encode()).hexdigest(),
                'response_sha256':hashlib.sha256(json.dumps([r['next_q2_adoption_percent'] for r in data]).encode()).hexdigest(),
                'fit_role':'IN_SAMPLE_REPRODUCTION_NOT_TEMPORAL_ACCURACY'})
    write_csv(stage/'tables/o1_4_nested_model_metrics.csv',metrics)
    write_csv(stage/'tables/o1_4_incremental_r2.csv',nested.incremental_variation(metrics))
    write_json(stage/'validation/association_provenance.json',{
        'source':'THIS_RUN_DEVELOPMENT_EXPORTS','development_manifest_sha256':sha(development/'manifest.json'),
        'fits':'Unweighted 2024-to-2025 adjusted associations and nested in-sample models',
        'historical_source_pins_modified':False,'causal_interpretation':False})


def frozen_predictions(plan,stage,development):
    from . import temporal_evaluation as temporal
    from . import temporal_handoff as handoff
    require(sha(plan['root']/PACKAGE/'temporal_test_features.csv')==plan['feature_hash'] and
            sha(plan['root']/PACKAGE/'package_manifest.json')==plan['package_hash'],'Temporal package changed during execution')
    expected=sorted(row['transition_id'] for row in plan['features'])
    coefficients=rows(development/'linear_coefficients.csv')
    mean=temporal.training_mean(rows(development/'linear_residuals.csv'))
    prediction=temporal.predict_frozen(plan['features'],coefficients,mean,expected)
    location=stage/'model_results/temporal_2026';location.mkdir()
    path=location/'temporal_predictions.csv';write_csv(path,prediction)
    freeze={'schema':'local-pipeline-reproduction-freeze-v1','purpose':'REPRODUCTION_NOT_NEW_UNTOUCHED_HOLDOUT',
        'models':list(temporal.MODELS),'selected_predictive_model':'linear','test_count':146,
        'expected_ids':expected,'feature_sha256':sha(plan['root']/PACKAGE/'temporal_test_features.csv'),
        'coefficient_sha256':sha(development/'linear_coefficients.csv'),
        'prediction_sha256':sha(path),'prediction_saved_at_utc':datetime.now(timezone.utc).isoformat(),
        'outcomes_opened':False,'retuning_using_2026':False,'prediction_clipping':False,
        'OS_isolation_established':False,'independent_approval_created':False,
        'implementation_sha256':handoff.implementation_hashes()}
    write_json(stage/'validation/prediction_freeze.json',freeze)
    return path,freeze


def read_private_labels(path):
    """Only called after predictions are frozen. Never writes outcome rows."""
    path=Path(path)
    require(path.stat().st_size<=32*1024*1024,'Private label package exceeds the size limit')
    raw=path.read_bytes()
    label_hash=hashlib.sha256(raw).hexdigest()
    if path.suffix.lower()=='.csv':
        data=parse_csv(raw)
        require(set(data[0])==set(LABEL_FIELDS), 'Private labels need exactly the five scoring columns')
        return data,label_hash
    matches=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(len(archive.infolist())<=30, 'Private ZIP has too many entries')
        require(sum(item.file_size for item in archive.infolist())<=32*1024*1024,'Private ZIP expands beyond the size limit')
        for entry in archive.infolist():
            name=Path(entry.filename)
            require(not name.is_absolute() and '..' not in name.parts and not entry.flag_bits&1,
                    'Unsafe private ZIP member')
            require(entry.file_size<=16*1024*1024 and (entry.external_attr>>16)&0o170000!=0o120000,
                    'Unsupported private ZIP member')
            if name.suffix.lower()=='.csv':
                data=parse_csv(archive.read(entry))
                if set(data[0])==set(LABEL_FIELDS):matches.append(data)
    require(len(matches)==1, 'Private ZIP must contain exactly one five-column scoring-label CSV')
    return matches[0],label_hash


def score_frozen(path,freeze,label_path,stage):
    from . import temporal_evaluation as temporal
    require(sha(path)==freeze['prediction_sha256'], 'Predictions changed after freezing')
    try:
        labels,label_hash=read_private_labels(label_path)
        scored=temporal.score_predictions(rows(path),labels,freeze['expected_ids'])
    except Exception:
        raise ValueError('2026 label or prediction validation failed; private values omitted from error log') from None
    require(sha(path)==freeze['prediction_sha256'], 'Predictions changed during scoring')
    directory=path.parent
    write_csv(directory/'temporal_metrics.csv',scored['metrics'])
    write_csv(directory/'temporal_baseline_comparisons.csv',scored['baseline_comparisons'])
    write_json(stage/'validation/scoring_receipt.json',{'schema':'local-reproduction-scoring-v1',
        'prediction_sha256':freeze['prediction_sha256'],'label_sha256':label_hash,
        'labels_opened_after_prediction_freeze':True,'segments':len(labels),'prediction_rows':len(rows(path)),
        'row_level_outcomes_exported':False,'models_refitted_after_labels':False,
        'independent_review_created':False,'purpose':'LOCAL_REPRODUCTION_OF_ALREADY_EVALUATED_TRANSITION'})
    # The scorer's row-level result is intentionally never serialized.
    del labels,scored


def exports(plan,cfg,stage,development):
    from . import visualization as visual
    options={name:plan['inputs'][name] for name in ('panel_path','lineage_path')}
    options['manifest_path']=plan['inputs']['acceptance_manifest']
    if cfg['render_figures']:
        visual.create_visualizations(output=stage/'figures',table_directory=stage/'tables',**options)
    else:
        # Existing standalone exporter, without rendering the figure workflows.
        data=visual.load_panel(**options)
        data=data.copy()
        data['primary_eligible']=data.actual_value_state.eq('numeric') & data.actual_quality.isin(list('ABCD'))
        data['sensitivity_eligible']=data.actual_value_state.eq('numeric') & data.actual_quality.isin(list('ABCDE'))
        data['primary_actual_use_pct']=data.actual_use_pct.where(data.primary_eligible)
        data['dataset_status']='ACCEPTED';data['dataset_frozen']=True
        data['survey_cycle']='Q2';data['unit']='Percent'
        columns=['GEO','NAICS','Year','original_geography','original_industry','actual_use_pct',
            'actual_quality','actual_value_state','source_row_present','primary_eligible','sensitivity_eligible',
            'primary_actual_use_pct','source_table_id','survey_cycle','unit','dataset_status','dataset_frozen']
        data[columns].sort_values(['GEO','NAICS','Year']).to_csv(stage/'tables/tableau_actual_use_provisional.csv',index=False,encoding='utf-8-sig')
    lineage=[]
    if cfg['context_mode']=='raw':
        raw=resolve(plan['root'],cfg['source_root'])/'data/raw'
        if cfg['render_figures']:
            visual.create_week4_visualizations(raw,stage/'figures',stage/'tables')
        else:
            for family in visual.WEEK4_SOURCES:
                data=visual.load_week4_data(raw,family)
                data.to_csv(stage/'tables'/f'tableau_week4_{family}_provisional.csv',index=False,encoding='utf-8-sig')
                national=data.loc[data.GEO.eq('Canada') & data['Business characteristics'].eq(visual.ALL_INDUSTRIES)]
                national.to_csv(stage/'tables'/f'week4_{family}_canada.csv',index=False,encoding='utf-8-sig')
                if family=='planned':
                    regional=data.loc[~data.GEO.eq('Canada') & data['Business characteristics'].eq(visual.ALL_INDUSTRIES)
                        & data.response.eq('Plans to use AI')]
                    regional.to_csv(stage/'tables/week4_planned_geography.csv',index=False,encoding='utf-8-sig')
        visual.export_combined_dashboard(raw_directory=raw,output=stage/'tables/tableau_dashboard_provisional.csv',**options)
        lineage.append({'kind':'Q3/national context','status':'REBUILT_FROM_LOCAL_RAW_TABLES'})
    else:
        for name,value in plan['context_hashes'].items():
            source=plan['root']/'outputs/tables'/name
            raw=source.read_bytes()
            require(hashlib.sha256(raw).hexdigest()==value, 'Context cache changed during execution')
            (stage/'tables'/name).write_bytes(raw)
            lineage.append({'file':'tables/'+name,'status':'REUSED_CACHED_CONTEXT','sha256':value})
        if cfg['render_figures']:
            for name in CONTEXT_FIGURES:
                source=plan['root']/'outputs/figures'/name
                raw=source.read_bytes();(stage/'figures'/name).write_bytes(raw)
                lineage.append({'file':'figures/'+name,'status':'REUSED_CACHED_CONTEXT','sha256':hashlib.sha256(raw).hexdigest()})
    for name in ('linear_coefficients.csv','linear_contrasts.csv','model_comparison.csv','group_metrics.csv','oof_predictions.csv'):
        shutil.copyfile(development/name,stage/'tables'/name)
    temporal=stage/'model_results/temporal_2026'
    for name in ('temporal_predictions.csv','temporal_metrics.csv','temporal_baseline_comparisons.csv'):
        if (temporal/name).exists():shutil.copyfile(temporal/name,stage/'tables'/name)
    write_json(stage/'validation/export_lineage.json',{'context':lineage,'development_and_temporal_exports':'THIS_RUN'})
    if cfg['render_figures']:evaluation_figures(stage)


def evaluation_figures(stage):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    metrics_path=stage/'tables/temporal_metrics.csv'
    prediction=[r for r in rows(stage/'tables/temporal_predictions.csv') if r['model']=='linear']
    fig,ax=plt.subplots(figsize=(7,5))
    x=[float(r['prior_q2_adoption_percent']) for r in prediction]
    y=[float(r['predicted_percent']) for r in prediction]
    ax.scatter(x,y,alpha=.65,s=20);low=min(0,*x,*y);high=max(*x,*y)
    ax.plot([low,high],[low,high],color='grey',label='No projected change')
    ax.set_xlabel('Actual 2025 adoption (%)');ax.set_ylabel('Predicted 2026 adoption (%)')
    ax.set_title('2025 actual vs 2026 predicted adoption');ax.legend();fig.tight_layout()
    fig.savefig(stage/'figures/temporal_projected_change.png',dpi=300);plt.close(fig)
    if not metrics_path.exists():return
    data=rows(metrics_path);pooled=[r for r in data if r['dimension']=='pooled']
    fig,ax=plt.subplots(figsize=(9,4))
    y=list(range(len(pooled)));ax.barh([v-.17 for v in y],[float(r['mae_pp']) for r in pooled],height=.34,label='MAE')
    ax.barh([v+.17 for v in y],[float(r['rmse_pp']) for r in pooled],height=.34,label='RMSE')
    ax.set_yticks(y,[r['model'] for r in pooled]);ax.set_xlabel('Prediction error (pp)');ax.set_title('2026 prediction error by model');ax.legend()
    fig.tight_layout();fig.savefig(stage/'figures/temporal_model_errors.png',dpi=300);plt.close(fig)
    regional=[r for r in data if r['dimension']=='geography_code' and r['model']=='linear']
    fig,ax=plt.subplots(figsize=(10,4));ax.bar([r['group'] for r in regional],[float(r['mae_pp']) for r in regional])
    ax.set_xlabel('Province/territory code');ax.set_ylabel('Mean absolute error (pp)');ax.set_title('2026 Linear prediction error by region')
    fig.tight_layout();fig.savefig(stage/'figures/temporal_regional_errors.png',dpi=300);plt.close(fig)


def run(cfg,root=ROOT,check_only=False):
    """One ordered workflow; every trained model precedes every private label read."""
    with offline():
        plan=preflight(cfg,root)
        if check_only:
            return {'status':'PREFLIGHT_PASSED','mode':cfg['mode'],'output_dir':str(plan['output_parent']),
                    'models_fitted':False,'private_outcomes_opened':False}
        output_parent=plan['output_parent'];output_parent.mkdir(parents=True,exist_ok=True)
        identifier=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
        destination=output_parent/identifier
        require(not destination.exists(), 'Run destination already exists')
        with tempfile.TemporaryDirectory(prefix='.offline-pipeline-',dir=output_parent) as temporary:
            stage=Path(temporary)/'run';stage.mkdir()
            for name in ('figures','tables','model_results','validation'):(stage/name).mkdir()
            stages=[]
            def execute(name,func):
                print('Pipeline: '+name,flush=True)
                result=func();stages.append({'name':name,'status':'COMPLETED'});return result
            execute('data_preparation_and_transition_reconstruction',lambda:prepare_data(plan,cfg,stage))
            execute('descriptive_statistics',lambda:descriptive(plan,stage))
            from . import predictive_modeling as model
            development=stage/'model_results/development'
            execute('development_training_and_regional_holdouts',lambda:model.run_predictive_modeling(
                **plan['inputs'],expected_acceptance_sha256=ACCEPTANCE_SHA256,
                config=plan['model_config'],output_dir=development,render_figures=False))
            execute('adjusted_associations_and_nested_model_fit',lambda:associations(plan,stage,development))
            path,freeze=execute('2026_prediction_and_freeze',lambda:frozen_predictions(plan,stage,development))
            if cfg['mode']=='full':
                execute('2026_scoring_without_refitting',lambda:score_frozen(path,freeze,plan['label_path'],stage))
            else:
                stages.append({'name':'2026_scoring_without_refitting','status':'NOT_REQUESTED_PREDICT_ONLY'})
            execute('charts_and_tableau_exports',lambda:exports(plan,cfg,stage,development))
            report={'schema':'offline-pipeline-run-v1','status':'COMPLETED_FULL_REPRODUCTION' if cfg['mode']=='full' else 'COMPLETED_PREDICTION_ONLY',
                'mode':cfg['mode'],'run_id':identifier,'stages':stages,'data_mode':cfg['data_mode'],
                'context_mode':cfg['context_mode'],'network_access':'DISABLED','historical_results_overwritten':False,
                'model_selection_used_2026':False,'test_transition_previously_evaluated':True,
                'OS_isolation_established':False,'independent_approval_created':False,
                'original_model_configuration_sha256':sha(plan['root']/'config/week4_model_configuration.json'),
                'model_configuration_note':'Historical specification and its execution_basis retained verbatim; this manifest identifies the new local reproduction',
                'input_sha256':plan['loaded']['evidence']['input_sha256'],
                'source_sha256':{name:sha(plan['root']/name) for name in ('src/main.py','src/pipeline.py','src/predictive_modeling.py','src/temporal_evaluation.py')},
                'packages':{p:importlib.metadata.version(p) for p in ('numpy','pandas','scipy','scikit-learn','matplotlib')},
                'files_sha256':{p.relative_to(stage).as_posix():sha(p) for p in sorted(stage.rglob('*')) if p.is_file()}}
            write_json(stage/'validation/pipeline_manifest.json',report)
            require(not destination.exists(),'Run destination appeared during execution')
            os.rename(stage,destination)
        report['output_dir']=str(destination)
        print('Pipeline complete: '+str(destination),flush=True)
        return report
