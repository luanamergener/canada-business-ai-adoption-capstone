"""Verify saved temporal artifacts without executing predict/score or reading labels.

Artifact replay is a target-free arithmetic check of already submitted predictions.
Aggregate consistency never substitutes for authorized row-level metric validation.
"""
from __future__ import annotations
import argparse
from datetime import datetime
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import subprocess

from . import temporal_evaluation as evaluation
from . import temporal_handoff as handoff
from . import temporal_preparation as preparation
from .temporal_candidate_validation import verify_temporal_candidate

ROOT=Path(__file__).resolve().parents[1]
RESULT_FILES=('README.md','prediction_execution_record.json','scoring_receipt.json',
              'temporal_predictions.csv','temporal_metrics.csv','temporal_baseline_comparisons.csv')
METRIC_FIELDS=('model','dimension','group','n','mae_pp','rmse_pp','r2','r2_status','below_zero_count','above_100_count')
GAIN_FIELDS=('model','baseline','n','mae_gain_pp','rmse_gain_pp','mae_relative_gain_pct','interpretation')


def require(condition,message):
    if not condition:raise ValueError(message)


def close(a,b):
    return math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-10)


def validate_predictions(rows,features,packet,coefficients,residuals,original_bytes):
    """Independent frozen-coefficient replay, not the real-data execution adapter."""
    wanted=set(packet['expected_ids']);indexed={r['transition_id']:r for r in features}
    require(len(indexed)==len(features)==packet['expected_test_count'] and set(indexed)==wanted,'Feature membership differs')
    expected={(i,m) for i in wanted for m in evaluation.MODELS};seen=set();predictions={}
    # Reuse coefficient contract validation; independently apply the saved formula.
    beta=evaluation.linear_parameters(coefficients)
    training=[r for r in residuals if r['sample']=='primary_AD']
    require(len(training)==len({r['transition_id'] for r in training})==156,'Frozen development membership differs')
    mean=math.fsum(float(r['observed_percent']) for r in training)/len(training)
    require(mean==packet['development_training_mean_percent'],'Frozen baseline differs')
    differences=[]
    for row in rows:
        value,below,above=evaluation.validate_prediction(row)
        key=row['transition_id'],row['model']
        require(key in expected and key not in seen,'Missing, duplicate or unexpected prediction membership')
        require(float(row['range_tolerance_pp'])==packet['range_tolerance_pp'],'Range tolerance differs from frozen specification')
        seen.add(key);feature=indexed[key[0]]
        require(all(row[k]==feature[k] for k in feature if k!='prior_q2_adoption_percent') and
                Decimal(row['prior_q2_adoption_percent'])==Decimal(feature['prior_q2_adoption_percent']), 'Prediction feature differs')
        x=float(feature['prior_q2_adoption_percent'])
        formula=math.fsum((beta['intercept',''],beta['prior_q2_adoption_percent','']*x,
                          beta['geography_code',feature['geography_code']],beta['industry_code',feature['industry_code']]))
        replay={'linear':formula,'persistence':x,'training_mean':mean}[row['model']]
        differences.append(abs(value-replay));require(close(value,replay),'Saved prediction differs from frozen replay')
        predictions[key]={'row':row,'value':value,'below':below,'above':above,'replay':replay}
    require(seen==expected,'Missing prediction records')
    # Byte replay includes canonical ordering, numeric serialization and flags.
    replay_rows=[]
    for identifier in sorted(indexed):
        for method in evaluation.MODELS:
            item=predictions[identifier,method];r=indexed[identifier]
            replay_rows.append({**r,'sample':'primary_AD','model':method,'predicted_percent':item['replay'],
                                'prediction_below_zero':item['below'],'prediction_above_100':item['above'],
                                'range_tolerance_pp':packet['range_tolerance_pp']})
    byte_match=handoff.csv_bytes(replay_rows,handoff.PREDICTION_FIELDS)==original_bytes
    by_model={}
    for method in evaluation.MODELS:
        values=[v for (_,m),v in predictions.items() if m==method]
        by_model[method]={'n':len(values),'below_zero':sum(v['below'] for v in values),
                         'above_100':sum(v['above'] for v in values),
                         'prediction_min':min(v['value'] for v in values),'prediction_max':max(v['value'] for v in values)}
    return predictions,{'mode':'INDEPENDENT_TARGET_FREE_SAVED_ARTIFACT_REPLAY_NOT_PREDICT_ONLY',
                        'rows':len(rows),'segments':len(wanted),'maximum_absolute_difference':max(differences),
                        'byte_identical_replay':byte_match,'by_model':by_model}


def validate_metrics(rows,predictions):
    """Check aggregate identities only; never reconstruct individual outcomes."""
    index={};expected={}
    for method in evaluation.MODELS:
        members=[v for (_,m),v in predictions.items() if m==method]
        expected[method,'pooled','all']=members
        for dimension in ('geography_code','industry_code'):
            for group in {v['row'][dimension] for v in members}:
                expected[method,dimension,group]=[v for v in members if v['row'][dimension]==group]
    for row in rows:
        key=row['model'],row['dimension'],row['group']
        require(key in expected and key not in index,'Duplicate, missing or unexpected metric group')
        n=int(row['n']);mae=float(row['mae_pp']);rmse=float(row['rmse_pp'])
        require(n==len(expected[key]) and n>0,'Metric denominator differs from prediction membership')
        require(math.isfinite(mae) and math.isfinite(rmse) and mae>=0 and rmse>=0,'Invalid error metric')
        require(mae<=rmse+1e-10 and rmse<=math.sqrt(n)*mae+1e-10,'MAE/RMSE inequality violated')
        require(int(row['below_zero_count'])==sum(v['below'] for v in expected[key]) and
                int(row['above_100_count'])==sum(v['above'] for v in expected[key]),'Metric range counts differ')
        if row['r2_status']=='defined':
            require(n>1 and row['r2']!='' and math.isfinite(float(row['r2'])) and float(row['r2'])<=1,'Invalid defined R2')
            require((float(row['r2'])==1)==(rmse==0),'Perfect R2 and zero error disagree')
        else:
            require(row['r2_status']=='undefined_constant_or_single_outcome' and row['r2']=='','Invalid undefined R2')
        index[key]={'n':n,'mae':mae,'rmse':rmse,'r2':float(row['r2']) if row['r2'] else None}
    require(set(index)==set(expected),'Incomplete metric groups')
    for method in evaluation.MODELS:
        pooled=index[method,'pooled','all']
        for dimension in ('geography_code','industry_code'):
            groups=[v for (m,d,g),v in index.items() if m==method and d==dimension]
            require(sum(r['n'] for r in groups)==pooled['n'],'Group denominators do not partition pooled sample')
            require(close(sum(r['n']*r['mae'] for r in groups)/pooled['n'],pooled['mae']),'Pooled/group MAE inconsistency')
            require(close(math.sqrt(sum(r['n']*r['rmse']**2 for r in groups)/pooled['n']),pooled['rmse']),'Pooled/group RMSE inconsistency')
    # All methods on the same labels must imply the same aggregate SST in each group.
    for dimension,group in {(d,g) for m,d,g in index}:
        values=[index[m,dimension,group] for m in evaluation.MODELS]
        require(len({v['r2'] is None for v in values})==1,'Inconsistent R2 availability across methods')
        sst=[v['n']*v['rmse']**2/(1-v['r2']) for v in values if v['r2'] is not None and v['r2']<1]
        require(not sst or all(close(sst[0],v) for v in sst[1:]),'Methods imply different aggregate outcome SST')
    heterogeneity={}
    for dimension in ('geography_code','industry_code'):
        groups=sorted({g for m,d,g in index if d==dimension})
        comparisons=[{'group':g,'n':index['linear',dimension,g]['n'],
                      'linear_mae_pp':index['linear',dimension,g]['mae'],
                      'persistence_mae_gain_pp':index['persistence',dimension,g]['mae']-index['linear',dimension,g]['mae'],
                      'linear_r2':index['linear',dimension,g]['r2']} for g in groups]
        heterogeneity[dimension]={'groups':comparisons,'linear_lower_mae_than_persistence':sum(v['persistence_mae_gain_pp']>0 for v in comparisons),
                                  'group_count':len(groups),'n_min':min(v['n'] for v in comparisons),'n_max':max(v['n'] for v in comparisons)}
    return index,{'metric_rows':len(rows),'weighted_mae_and_mse_identities':True,
                  'same_group_denominators_all_methods':True,'implied_aggregate_sst_consistent':True,
                  'label_level_arithmetic_independently_verified':False,'heterogeneity':heterogeneity,
                  'r2_convention':'1-SSE/SST around each evaluation group mean; undefined for singleton or constant outcomes. R2 is not additive.'}


def validate_gains(rows,index):
    require(len(rows)==2 and {r['baseline'] for r in rows}=={'persistence','training_mean'},'Unexpected baseline comparisons')
    recomputed=[]
    for row in rows:
        a=index[row['baseline'],'pooled','all'];b=index['linear','pooled','all']
        require(row['model']=='linear' and int(row['n'])==a['n']==b['n'],'Baseline comparison scope differs')
        values={'mae_gain_pp':a['mae']-b['mae'],'rmse_gain_pp':a['rmse']-b['rmse'],
                'mae_relative_gain_pct':100*(a['mae']-b['mae'])/a['mae'] if a['mae'] else None}
        for key,value in values.items():
            require(row[key]=='' if value is None else close(row[key],value),'Baseline improvement arithmetic differs')
        recomputed.append({'model':'linear','baseline':row['baseline'],'n':b['n'],**values,
                           'rmse_relative_gain_pct':100*(a['rmse']-b['rmse'])/a['rmse'] if a['rmse'] else None})
    return recomputed


def validate(result_dir,feature_path,output_dir,root=ROOT):
    root=Path(root);directory=Path(result_dir);output=Path(output_dir)
    require(not output.exists(),'Choose a fresh validation output directory')
    require(not output.resolve().is_relative_to(directory.resolve()) and not directory.resolve().is_relative_to(output.resolve()),'Validation must not overlap original results')
    raw={name:(directory/name).read_bytes() for name in RESULT_FILES}
    original_hashes={n:evaluation.sha(b) for n,b in raw.items()}
    execution=json.loads(raw['prediction_execution_record.json']);receipt=json.loads(raw['scoring_receipt.json'])
    candidate=root/'outputs/validation/technical_closure/temporal_candidate/temporal_bound_freeze.json'
    packet_raw=candidate.read_bytes();packet=json.loads(packet_raw)
    verify_temporal_candidate(root)
    require(execution['freeze_sha256']==receipt['freeze_sha256']==evaluation.sha(packet_raw),'Candidate digest differs')
    require(execution['prediction_sha256']==receipt['prediction_sha256']==original_hashes['temporal_predictions.csv'],'Prediction digest differs')
    for published,original in [('temporal_metrics.csv','temporal_metrics_PRIVATE.csv'),('temporal_baseline_comparisons.csv','temporal_baseline_comparisons_PRIVATE.csv')]:
        require(original_hashes[published]==receipt['output_sha256'][original],'Published aggregate digest differs')
    for name,pin in packet['source_sha256'].items():
        require(evaluation.sha((root/'outputs/model_results/development'/name).read_bytes())==pin,'Frozen artifact differs')
    require(packet['implementation_sha256']==handoff.implementation_hashes(),'Frozen imported execution code differs from current main')
    feature_raw=Path(feature_path).read_bytes();require(evaluation.sha(feature_raw)==packet['feature_sha256'],'Target-free feature digest differs')
    features=handoff.csv_rows(feature_raw,handoff.TEST_FIELDS)
    rows=handoff.csv_rows(raw['temporal_predictions.csv'],handoff.PREDICTION_FIELDS)
    predictions,replay=validate_predictions(rows,features,packet,
        handoff.csv_rows((root/'outputs/model_results/development/linear_coefficients.csv').read_bytes()),
        handoff.csv_rows((root/'outputs/model_results/development/linear_residuals.csv').read_bytes()),raw['temporal_predictions.csv'])
    index,metrics=validate_metrics(handoff.csv_rows(raw['temporal_metrics.csv'],METRIC_FIELDS),predictions)
    gains=validate_gains(handoff.csv_rows(raw['temporal_baseline_comparisons.csv'],GAIN_FIELDS),index)
    metadata=root/'data/reference/temporal_preparation/official_metadata'
    _,official=preparation.load_metadata(metadata);records,_=preparation.accepted_records(root)
    archive=root/'docs/temporal_review/evidence/temporal_id_mapping_METADATA_ONLY.csv'
    candidate_features,_,_,counts=preparation.reconcile_metadata(records,preparation.csv_rows(archive.read_bytes()),official['33101167'])
    require({r['transition_id'] for r in candidate_features}==set(packet['expected_ids']),'Archived eligibility IDs differ')
    accepted={(r['geography_code'],r['industry_code']):r['value'] for r in records if r['survey_year']==2025}
    require(all(Decimal(r['prior_q2_adoption_percent'])==Decimal(accepted[r['geography_code'],r['industry_code']]) for r in features),'Accepted 2025 predictors differ')
    confirmation=json.loads((root/'docs/temporal_review/source_confirmation/source_reconciliation.json').read_bytes())
    require(receipt['label_sha256']==confirmation['label_sha256'],'Label reference differs from archived confirmation')
    require(execution['segments']==receipt['segments']==len(features) and execution['prediction_rows']==len(rows),'Record population differs')
    times=[datetime.fromisoformat(execution['recorded_at_utc']),datetime.fromisoformat(receipt['started_at_utc']),datetime.fromisoformat(receipt['completed_at_utc'])]
    require(times==sorted(times) and receipt['status']=='COMPLETED','Execution chronology/receipt status inconsistent')
    source_match=re.search(r'^Source implementation: ([0-9a-f]{40})\.$',raw['README.md'].decode(),re.MULTILINE)
    require(source_match is not None,'Missing source implementation claim')
    source_commit=source_match[1]
    def git_bytes(path):
        return subprocess.check_output(['git','-C',str(root),'show',source_commit+':'+path])
    source_paths={**{'src/'+n:h for n,h in packet['implementation_sha256'].items()},
                  **{'outputs/model_results/development/'+n:h for n,h in packet['source_sha256'].items()}}
    require(all(evaluation.sha(git_bytes(p))==h for p,h in source_paths.items()),'Claimed source tree differs from frozen pins')
    source_commit_time=subprocess.check_output(['git','-C',str(root),'show','-s','--format=%cI',source_commit],text=True).strip()
    require(datetime.fromisoformat(source_commit_time)<=times[0],'Claimed source commit postdates recorded prediction')
    require(original_hashes=={n:evaluation.sha((directory/n).read_bytes()) for n in RESULT_FILES},'Original result bytes changed during review')
    report={'mode':'INDEPENDENT_SAVED_ARTIFACT_VALIDATION_NO_REAL_EXECUTION_OR_LABEL_ACCESS',
            'original_result_sha256':original_hashes,'candidate_sha256':evaluation.sha(packet_raw),
            'label_sha256_reference':receipt['label_sha256'],'bundle_inventory_sha256_reference':execution['bundle_inventory_sha256'],
            'bundle_inventory_independently_available':False,'actual_runtime_source_commit_independently_attested':False,
            'declared_source_commit':source_commit,'declared_source_commit_time':source_commit_time,
            'declared_source_tree_matches_frozen_artifacts_and_current_main':True,
            'recorded_chronology_internally_consistent':True,'prediction_validation':replay,'aggregate_metric_validation':metrics,
            'recomputed_baseline_comparisons':gains,'cohort_reconciliation':counts,
            'coverage':{'retained_of_eligible_pct':100*len(features)/counts['eligible_2025'],'retained_of_candidate_domains_pct':100*len(features)/counts['candidate_domains']},
            'official_contract':{'table':'33-10-1167-01','release':official['33101167']['release_time'],
                                 'measure':official['33101167']['title'],'unit':'Percent','classification_verified':'Canonical codes and official labels; classification type74'},
            'current_private_source_version_and_outcome_mapping_verified':False,
            'protocol':{'execution_status':execution['status'],'readiness_established':execution['independent_readiness_signoff_established'],
                        'four_member_freeze_established':execution['four_member_freeze_established'],
                        'direct_instruction_claim_independently_authenticated':False,'no_retrospective_approval_created':True,
                        'interpretation':'Retrospective and previously exposed; not established as unseen/prospective. Reconcile the consumed scoring receipt before any further execution.'},
            'originals_unchanged':True,'protected_outcomes_accessed':False,'predict_only_or_score_once_executed':False,
            'recommendation':'HOLD_PENDING_AUTHORIZED_LABEL_ARITHMETIC_AND_SOURCE_MAPPING_VALIDATION',
            'statistical_limit':'Aggregate identities and replay can pass despite wrong labels or a shared scoring defect; no confidence intervals or significance claims established.'}
    preparation.publish(output,{'validation_report.json':handoff.json_bytes(report),
                                'recomputed_baseline_comparisons.csv':handoff.csv_bytes(gains)})
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('result-dir','feature-path','output-dir'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();report=validate(args.result_dir,args.feature_path,args.output_dir)
    print(json.dumps({'prediction_replay':report['prediction_validation'],'aggregate_checks_passed':True,
                      'authorized_label_arithmetic_verified':False,'recommendation':report['recommendation']}))


if __name__=='__main__':main()
