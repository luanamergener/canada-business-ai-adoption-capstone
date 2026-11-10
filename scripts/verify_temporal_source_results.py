"""Read-only source and saved-result audit; never fit, predict or change scoring receipts."""
import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

SOURCE_SHA = 'f1a913a677f60c599db0e6a4341b403428b85303337284f6a4bc70e78a22735f'
METADATA_SHA = 'f5d60c4d7fe6844901f1907bb5fba09ae0246db0e68673203163f08ae952cfc7'
PREDICTION_SHA = '253b5b3f59249d848699fbe5c1dcc5635af139ee94230987251160f88213557a'
LABEL_SHA = '6789c961b971c5cc693a07b6249f46329487072642db69fc0932614aa3ddf976'
FEATURE_SHA = '60768a051d082b26ba3046908dbfc5d17aa708e8950a71e3485e27a4285c615a'
MODELS = ('linear', 'persistence', 'training_mean')
FIELDS = ('transition_id', 'geography_code', 'industry_code', 'target_year', 'observed_percent')
FEATURE_FIELDS = ('transition_id','geography_code','industry_code','predictor_year','target_year','prior_q2_adoption_percent')
MEASURE = 'Use of artificial intelligence (AI) by businesses or organizations in producing goods or delivering services over the last 12 months'
RESPONSE = 'Yes, business used AI for producing goods or delivering services over the last 12 months'

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_csv(raw):
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    require(reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames), 'Invalid header')
    rows = list(reader)
    require(all(None not in r and all(v is not None for v in r.values()) for r in rows), 'Malformed CSV')
    return rows

def csv_bytes(rows, fields):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
    writer.writeheader(); writer.writerows(rows)
    return stream.getvalue().encode()

def close(a, b, message):
    require(math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12), message)

def audit(repo, results_dir, source, metadata, output, labels=None):
    require(not output.exists(), 'Choose a fresh audit destination; original evidence is never overwritten')
    inputs = {}
    def load(path, expected=None):
        path = Path(path)
        raw = path.read_bytes()
        if expected:
            require(sha(raw) == expected, 'Pinned input mismatch: ' + path.name)
        inputs[path.name] = sha(raw)
        return raw
    source_raw = load(source, SOURCE_SHA)
    meta_raw = load(metadata, METADATA_SHA)
    meta = list(csv.reader(io.StringIO(meta_raw.decode('utf-8-sig'))))
    require(meta[1][1] == '33101167' and 'second quarter of 2026' in meta[1][0].lower(), 'Wrong source metadata')
    geos = {r[2].strip('[]'): (r[1], r[3]) for r in meta if len(r) >= 5 and r[0] == '1' and r[4] == '1' and r[2].startswith('[')}
    industries = {r[2].strip('[]'): (r[1], r[3]) for r in meta if len(r) >= 5 and r[0] == '2' and r[4] == '1' and r[2].startswith('[')}
    require(set(geos) == set('10 11 12 13 24 35 46 47 48 59 60 61 62'.split()), 'Wrong geographic universe')
    require(set(industries) == set('11 21 23 31-33 41 44-45 48-49 51 52 53 54 56 62 71 72 81'.split()), 'Wrong industry universe')
    geography_labels = {v[0]: k for k, v in geos.items()}
    industry_labels = {v[0] + ' [' + k + ']': k for k, v in industries.items()}
    observed = {}
    for r in read_csv(source_raw):
        if r['REF_DATE'] != '2026' or r['GEO'] not in geography_labels or r['Business characteristics'] not in industry_labels or r[MEASURE] != RESPONSE:
            continue
        g, i = geography_labels[r['GEO']], industry_labels[r['Business characteristics']]
        require((g, i) not in observed, 'Duplicate original-source domain')
        require(r['COORDINATE'] == '.'.join((geos[g][1], industries[i][1], '1')), 'Metadata/source coordinate mismatch')
        require(r['DGUID'] == '2021A0002' + g, 'Unexpected source geography DGUID')
        require(r['UOM'] == 'Percent' and r['SCALAR_FACTOR'] == 'units', 'Source unit mismatch')
        if r['STATUS'] in {'A','B','C','D','E'}:
            value = Decimal(r['VALUE'])
            require(value.is_finite() and 0 <= value <= 100, 'Invalid published percentage')
        else:
            require(r['STATUS'] == 'F' and r['VALUE'] == '', 'Unexpected unpublished state')
        observed[g, i] = r
    require(len(observed) == 208, 'Original source does not cover the exact 208-domain grid')
    panel = read_csv(load(repo / 'data/processed/cleaned_analytical_dataset.csv'))
    prior = {}
    for r in panel:
        if r['Year'] == '2025':
            key = r['GEO'], r['NAICS']
            require(key not in prior, 'Duplicate panel endpoint')
            prior[key] = r
    require(set(prior) == set(observed), 'Panel/source universe mismatch')
    candidates = {k for k,r in prior.items() if r['actual_quality'] in {'A','B','C','D'} and r['actual_value_state'] == 'numeric'}
    retained = {k for k in candidates if observed[k]['STATUS'] in {'A','B','C','D'}}
    excluded = candidates - retained
    require((len(candidates),len(retained),len(excluded)) == (167,146,21), 'Eligibility counts differ')
    require(Counter(observed[k]['STATUS'] for k in excluded) == {'E':11,'F':10}, 'Exclusion flags differ')
    mapping = read_csv(load(repo / 'docs/temporal_review/source_confirmation/temporal_source_mapping.csv'))
    require(len(mapping) == len({r['transition_id'] for r in mapping}) == 167, 'Mapping is not unique')
    require({(r['geography_code'],r['industry_code']) for r in mapping} == candidates, 'Mapping candidates differ')
    for r in mapping:
        key = r['geography_code'], r['industry_code']; src = observed[key]
        require(r['transition_id'] == f'core:{key[0]}:{key[1]}:2025:2026', 'Mapping ID differs')
        require(r['predictor_year'] == '2025' and r['target_year'] == '2026', 'Mapping years differ')
        require(r['predictor_quality_flag'] == prior[key]['actual_quality'], 'Prior flag differs')
        require(r['target_quality_flag'] == src['STATUS'] and r['target_source_coordinate'] == src['COORDINATE'] and r['target_source_dguid'] == src['DGUID'] and r['target_source_table'] == '33101167', 'Source locator or flag differs')
        require(r['target_numeric_available'].lower() == str(bool(src['VALUE'])).lower(), 'Numeric metadata differs')
        require(r['included_in_private_label_package'].lower() == str(key in retained).lower(), 'Retained membership differs')
        reason = '' if key in retained else ('quality_E_outside_primary_AD' if src['STATUS']=='E' else 'F_too_unreliable_to_publish')
        require(r['exclusion_reason'] == reason, 'Exclusion reason differs')
    label_rows = [dict(transition_id=f'core:{g}:{i}:2025:2026', geography_code=g,industry_code=i,target_year='2026',observed_percent=observed[g,i]['VALUE']) for g,i in retained]
    label_rows.sort(key=lambda r:r['transition_id'])
    require(sha(csv_bytes(label_rows,FIELDS)) == LABEL_SHA, 'Source-derived labels differ from scored label fingerprint')
    if labels:
        actual_labels = load(labels, LABEL_SHA)
        require(actual_labels == csv_bytes(label_rows,FIELDS), 'Private labels differ from original observations')
    prediction_raw = load(results_dir / 'temporal_predictions.csv', PREDICTION_SHA)
    predictions = read_csv(prediction_raw)
    ids = {r['transition_id'] for r in label_rows}
    require(len(predictions) == len({(r['transition_id'],r['model']) for r in predictions}) == 438, 'Duplicate/missing predictions')
    require({(r['transition_id'],r['model']) for r in predictions} == {(i,m) for i in ids for m in MODELS}, 'Prediction membership differs')
    features = {}
    actual = {r['transition_id']:float(r['observed_percent']) for r in label_rows}
    groups = defaultdict(list)
    for r in predictions:
        key=r['geography_code'],r['industry_code']
        require(r['predictor_year']=='2025' and r['target_year']=='2026' and r['sample']=='primary_AD', 'Prediction scope differs')
        require(Decimal(r['prior_q2_adoption_percent'])==Decimal(prior[key]['actual_use_pct']), 'Predictor endpoint mismatch')
        feature={k:r[k] for k in FEATURE_FIELDS}
        require(features.setdefault(r['transition_id'],feature)==feature, 'Methods use different features')
        p=float(r['predicted_percent']); y=actual[r['transition_id']]
        require(math.isfinite(p) and float(r['range_tolerance_pp'])==1e-10, 'Invalid prediction')
        below=p < -1e-10; above=p > 100+1e-10
        require(r['prediction_below_zero']==str(below) and r['prediction_above_100']==str(above), 'Range flags differ')
        for dim,group in [('pooled','all'),('geography_code',key[0]),('industry_code',key[1])]:
            groups[r['model'],dim,group].append((y,p,below,above))
    require(sha(csv_bytes([features[i] for i in sorted(features)],FEATURE_FIELDS))==FEATURE_SHA, 'Feature fingerprint differs')
    receipt=json.loads(load(results_dir / 'scoring_receipt.json'))
    require(receipt['status']=='COMPLETED' and receipt['prediction_sha256']==PREDICTION_SHA and receipt['label_sha256']==LABEL_SHA, 'Scoring receipt differs')
    metrics_raw=load(results_dir / 'temporal_metrics.csv',receipt['output_sha256']['temporal_metrics_PRIVATE.csv'])
    saved=read_csv(metrics_raw)
    require(len(saved)==len(groups)==90 and len({(r['model'],r['dimension'],r['group']) for r in saved})==90, 'Metric inventory differs')
    calculated={}
    for r in saved:
        key=r['model'],r['dimension'],r['group']; require(key in groups, 'Unexpected metric group'); values=groups[key]; n=len(values)
        ymean=math.fsum(v[0] for v in values)/n
        sse=math.fsum((p-y)**2 for y,p,_,_ in values); sst=math.fsum((y-ymean)**2 for y,_,_,_ in values)
        result=dict(n=n,mae_pp=math.fsum(abs(p-y) for y,p,_,_ in values)/n,rmse_pp=math.sqrt(sse/n),r2=1-sse/sst if n>1 and sst>0 else None,below_zero_count=sum(v[2] for v in values),above_100_count=sum(v[3] for v in values))
        for name in ['n','below_zero_count','above_100_count']:
            require(int(r[name])==result[name], 'Count mismatch: '+str(key))
        for name in ['mae_pp','rmse_pp']:
            close(r[name],result[name], 'Metric mismatch: '+str(key))
        if result['r2'] is None:
            require(r['r2']=='' and r['r2_status']=='undefined_constant_or_single_outcome','Undefined R2 mismatch')
        else:
            require(r['r2_status']=='defined','R2 status differs');close(r['r2'],result['r2'],'R2 mismatch')
        calculated[key]=result
    baseline_raw=load(results_dir/'temporal_baseline_comparisons.csv',receipt['output_sha256']['temporal_baseline_comparisons_PRIVATE.csv'])
    baseline=read_csv(baseline_raw)
    require(len(baseline)==2 and {r['baseline'] for r in baseline}=={'persistence','training_mean'},'Baseline inventory differs')
    for r in baseline:
        a=calculated['linear','pooled','all']; b=calculated[r['baseline'],'pooled','all']
        require(r['model']=='linear' and int(r['n'])==146,'Baseline scope differs')
        close(r['mae_gain_pp'],b['mae_pp']-a['mae_pp'],'MAE gain differs')
        close(r['rmse_gain_pp'],b['rmse_pp']-a['rmse_pp'],'RMSE gain differs')
        close(r['mae_relative_gain_pct'],100*(b['mae_pp']-a['mae_pp'])/b['mae_pp'],'Relative gain differs')
    report={'schema':'temporal-source-metric-audit-v1','status':'TECHNICAL_CHECKS_PASSED_PENDING_HUMAN_REVIEW','checked_at_utc':datetime.now(timezone.utc).isoformat(),
        'script_sha256':sha(Path(__file__).read_bytes()),'source_table':'33-10-1167-01','source_reference_period':'Q2 2026','original_source_domains':208,'candidates':167,'retained':146,'excluded':21,'excluded_flags':{'E':11,'F':10},
        'source_derived_label_sha256':LABEL_SHA,'private_label_file_compared':bool(labels),'prediction_rows':438,'metric_rows_independently_recalculated':90,'baseline_rows_independently_recalculated':2,'relative_tolerance':1e-12,'absolute_tolerance':1e-12,
        'V08':'Original-source label fingerprint and all saved aggregate metrics match','V09':'Pinned source/metadata bytes and exact source coordinates, DGUIDs, canonical IDs and exclusions match',
        'retrieval_vintage_independently_authenticated':False,'limitation':'Checks identify the exact supplied snapshot; they do not authenticate its original retrieval date or guarantee the current live release is unchanged.',
        'verification_type':'Separate arithmetic implementation, not the project scoring function','independent_human_signoff':False,'new_predictions_generated':False,'models_refitted_or_retuned':False,'original_receipts_modified':False,'row_level_outcomes_exported':False,'input_sha256':inputs}
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as stream:json.dump(report,stream,indent=2,allow_nan=False)
    print('PASS: Original-source eligibility/mapping and all 90 metric rows plus two benchmark rows agree.')
    print('Audit evidence:',output)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path('.'))
    p.add_argument('--results-dir',type=Path)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--metadata',type=Path,required=True)
    p.add_argument('--labels',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();audit(a.repo,a.results_dir or a.repo/'outputs/model_results/temporal_2026',a.source,a.metadata,a.output,a.labels)
