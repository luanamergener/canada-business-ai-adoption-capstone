"""File-based temporal handoff; preparation is separate from authorized execution.

A matching JSON digest is an integrity check, not independent approval or OS
isolation. Reviewer evidence must be established outside this program first.
"""
from __future__ import annotations
import argparse
import csv
from decimal import Decimal
import getpass
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import tempfile

from . import temporal_evaluation as t
from . import core_model_data
from .core_model_data import TEST_FIELDS, validate_rows

ROOT=Path(__file__).resolve().parents[1]
MEMBERS=('Carlos Villarreal','Fernando Vera','Angelyza Antonio','Luana Mergener')
PREDICTION_FIELDS=(*TEST_FIELDS,'sample','model','predicted_percent','prediction_below_zero',
                   'prediction_above_100','range_tolerance_pp')


def implementation_hashes():
    """Pin all project modules imported by the deployed prediction/scoring code."""
    paths = (Path(__file__), Path(t.__file__), Path(core_model_data.__file__),
             Path(__file__).with_name('__init__.py'))
    return {path.name: t.sha(path.read_bytes()) for path in paths}


def json_bytes(value):
    return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()


def read_exact(path,expected):
    path=Path(path)
    t.require(path.is_file() and not path.is_symlink(),'Supply a regular non-symlink file')
    raw=path.read_bytes()
    t.require(t.sha(raw)==expected,f'Hash mismatch: {path.name}')
    return raw


def csv_rows(raw,fields=None):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8')))
    t.require(reader.fieldnames and len(reader.fieldnames)==len(set(reader.fieldnames)),'Invalid CSV header')
    if fields is not None:t.require(tuple(reader.fieldnames)==tuple(fields),'Unexpected CSV schema')
    rows=list(reader)
    t.require(all(None not in r and all(v is not None for v in r.values()) for r in rows),'Malformed CSV row')
    return rows


def csv_bytes(rows,fields=None):
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output,fieldnames=fields or tuple(rows[0]),lineterminator='\n')
    writer.writeheader();writer.writerows(rows)
    return output.getvalue().encode()


def publish(path,files,protected=(),private=False):
    path=Path(path).absolute();resolved=path.resolve()
    t.require(not path.exists() and not path.is_symlink(),'Choose a fresh destination')
    if private:t.require(not resolved.is_relative_to(ROOT),'Private evaluation output must be outside this repository')
    for p in protected:
        source=Path(p).resolve()
        t.require(not resolved.is_relative_to(source) and not source.is_relative_to(resolved),'Output overlaps input')
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent,prefix='.temporal-stage-') as tmp:
        stage=Path(tmp)/'bundle';stage.mkdir()
        for name,raw in files.items():
            t.require(Path(name).name==name,'Unsafe output filename')
            (stage/name).write_bytes(raw)
        t.require(not path.exists() and not path.is_symlink(),'Destination appeared')
        os.rename(stage,path)


def prepare(*,result_dir,feature_path,package_manifest,panel_path,output_dir):
    """Bind only target-free features and 2025 predictors into a draft freeze."""
    result_dir=Path(result_dir)
    with tempfile.TemporaryDirectory() as tmp:
        packet=t.prepare_freeze(result_dir,Path(tmp)/'development')['source_sha256']
    package_raw=Path(package_manifest).read_bytes();package=json.loads(package_raw)
    t.require(package['schema_version']==1 and package['features']==list(TEST_FIELDS[1:3])+['prior_q2_adoption_percent'],
              'Unexpected package feature contract')
    raw=read_exact(feature_path,package['files']['temporal_test_features.csv'])
    rows=csv_rows(raw,TEST_FIELDS);validate_rows(rows,TEST_FIELDS,(2025,2026),146)
    development=json.loads((result_dir/'manifest.json').read_bytes())
    panel_raw=Path(panel_path).read_bytes()
    expected=development['input_sha256']['panel']['sha256']
    exact=t.sha(panel_raw)==expected
    t.require(exact or t.sha(panel_raw.replace(b'\r\n',b'\n'))==expected,
              'Panel differs from the recorded accepted panel')
    panel_rows=csv_rows(panel_raw)
    current={}
    for r in panel_rows:
        if r['Year']=='2025':
            key=r['GEO'],r['NAICS'];t.require(key not in current,'Duplicate 2025 panel key');current[key]=r
    for r in rows:
        q=current.get((r['geography_code'],r['industry_code']))
        t.require(q is not None and q['actual_quality'] in {'A','B','C','D'} and q['actual_value_state']=='numeric',
                  'Ineligible 2025 predictor')
        t.require(Decimal(q['actual_use_pct'])==Decimal(r['prior_q2_adoption_percent']),'2025 predictor differs')
    frozen={'schema':'temporal-bound-freeze-v1','status':'DRAFT_NOT_AUTHORIZED',
            'sample':'primary_AD','years':[2025,2026],'expected_test_count':146,'models':list(t.MODELS),
            'source_sha256':packet,'feature_sha256':t.sha(raw),
            'package_manifest_sha256':t.sha(package_raw),'panel_working_bytes_sha256':t.sha(panel_raw),
            'panel_matches_recorded_hash_exactly':exact,'panel_LF_equivalent_to_recorded_bytes':not exact,
            'expected_ids':sorted(r['transition_id'] for r in rows),
            'range_tolerance_pp':1e-10,'prediction_clipping':False,
            'development_training_mean_percent':t.training_mean(csv_rows((result_dir/'linear_residuals.csv').read_bytes())),
            'implementation_sha256':implementation_hashes(),
            'custodian_test_eligibility_confirmed':False,'member_approval_links':{m:None for m in MEMBERS},
            'operational_readiness_verified':False,'outcomes_accessed':False,'predictions_generated':False,
            'note':'Candidate freeze only; review eligibility, exact hashes, implementation and execution arrangement.'}
    record={'schema':'temporal-execution-record-v1','status':'DRAFT_NOT_AUTHORIZED',
            'phase':'PREDICT_ONLY_OR_SCORE_ONCE','freeze_sha256':t.sha(json_bytes(frozen)),
            'models':list(t.MODELS),'sample':'primary_AD','years':[2025,2026],
            'member_approval_links':{m:None for m in MEMBERS},'readiness_signoff_reference':None,
            'custodian_test_eligibility_reference':None,'runtime_identity':{'host':None,'user':None},
            'prediction_sha256':None,'label_sha256':None,'scoring_receipt_path':None,
            'note':'Reviewer must review/adopt this contract. Filling fields is not evidence or permission. Separate phase-specific records required.'}
    files={'temporal_bound_freeze.json':json_bytes(frozen),'execution_record_TEMPLATE.json':json_bytes(record)}
    publish(output_dir,files,[result_dir,feature_path,package_manifest,panel_path])
    return frozen


def authorize(record_path,expected_record_hash,freeze_path,phase):
    """Validate the externally approved record before any features/labels are read."""
    record=json.loads(read_exact(record_path,expected_record_hash))
    t.require(record['schema']=='temporal-execution-record-v1' and record['status']=='APPROVED_FOR_THIS_EXECUTION'
              and record['phase']==phase,'No applicable execution approval')
    t.require(record['models']==list(t.MODELS) and record['sample']=='primary_AD' and record['years']==[2025,2026],
              'Approval scope differs')
    t.require(set(record['member_approval_links'])==set(MEMBERS) and
              all(isinstance(v,str) and v.strip() for v in record['member_approval_links'].values()),'Four member approvals required')
    for name in ('readiness_signoff_reference','custodian_test_eligibility_reference'):
        t.require(isinstance(record.get(name),str) and record[name].strip(),'Missing independently verified evidence reference')
    t.require(record['runtime_identity']=={'host':platform.node(),'user':getpass.getuser()},'Approved runtime identity differs')
    frozen=json.loads(read_exact(freeze_path,record['freeze_sha256']))
    t.require(frozen['schema']=='temporal-bound-freeze-v1' and frozen['sample']=='primary_AD'
              and frozen['years']==[2025,2026] and frozen['models']==list(t.MODELS)
              and frozen['expected_test_count']==146 and len(frozen['expected_ids'])==146
              and len(set(frozen['expected_ids']))==146 and frozen['range_tolerance_pp']==1e-10
              and frozen['prediction_clipping'] is False,'Frozen scope differs')
    t.require(frozen['implementation_sha256']==implementation_hashes(),'Implementation changed after freeze')
    return record,frozen


def predict(*,record_path,record_sha256,freeze_path,feature_path,result_dir,output_dir):
    record,frozen=authorize(record_path,record_sha256,freeze_path,'PREDICT_ONLY')
    features=csv_rows(read_exact(feature_path,frozen['feature_sha256']),TEST_FIELDS)
    result_dir=Path(result_dir)
    # Re-verify every pinned development artifact used for predictions.
    expected={'manifest.json','model_configuration.json','linear_coefficients.csv','linear_residuals.csv'}
    t.require(set(frozen['source_sha256'])==expected,'Frozen development file inventory differs')
    sources={name:read_exact(result_dir/name,digest) for name,digest in frozen['source_sha256'].items()}
    # Parse the bytes that were verified, rather than reopening mutable files.
    coefficients=csv_rows(sources['linear_coefficients.csv'])
    mean=t.training_mean(csv_rows(sources['linear_residuals.csv']))
    t.require(mean==frozen['development_training_mean_percent'],'Frozen training mean differs')
    rows=t.predict_frozen(features,coefficients,mean,frozen['expected_ids'],frozen['range_tolerance_pp'])
    raw=csv_bytes(rows,PREDICTION_FIELDS)
    evidence={'mode':'FROZEN_TEMPORAL_PREDICTIONS_NO_LABELS','prediction_sha256':t.sha(raw),
              'freeze_sha256':record['freeze_sha256'],'feature_sha256':frozen['feature_sha256'],
              'execution_record_sha256':record_sha256,'n':146,'rows':len(rows),'outcomes_accessed':False,
              'OS_isolation_established_by_this_program':False}
    publish(output_dir,{'temporal_predictions.csv':raw,'prediction_manifest.json':json_bytes(evidence)},
            [record_path,freeze_path,feature_path,result_dir],private=True)
    return evidence


def score(*,record_path,record_sha256,freeze_path,prediction_path,label_path,receipt_path,output_dir):
    record,frozen=authorize(record_path,record_sha256,freeze_path,'SCORE_ONCE')
    t.require(record['prediction_sha256'] and record['label_sha256'],'Custodian must approve prediction and label hashes')
    # Prediction integrity and scope are checked before opening labels.
    raw=read_exact(prediction_path,record['prediction_sha256']);predictions=csv_rows(raw,PREDICTION_FIELDS)
    keys={(r['transition_id'],r['model']) for r in predictions}
    t.require(len(predictions)==438 and keys=={(i,m) for i in frozen['expected_ids'] for m in t.MODELS},'Prediction membership differs')
    t.require(all(float(r['range_tolerance_pp'])==frozen['range_tolerance_pp'] for r in predictions),'Frozen tolerance differs')
    receipt=Path(receipt_path).absolute();dest=Path(output_dir).absolute()
    t.require(not receipt.resolve().is_relative_to(ROOT) and not dest.resolve().is_relative_to(ROOT),
              'Custodian receipt and results must stay outside repository')
    t.require(not Path(label_path).resolve().is_relative_to(ROOT),'Private labels must stay outside repository')
    t.require(isinstance(record.get('scoring_receipt_path'),str) and
              Path(record['scoring_receipt_path']).resolve()==receipt.resolve(),
              'Use the fixed custodian receipt path in the reviewed record')
    t.require(not dest.exists() and not dest.is_symlink(),'Choose a fresh scoring destination')
    t.require(receipt.resolve()!=dest.resolve() and not receipt.resolve().is_relative_to(dest.resolve()),'Receipt overlaps output')
    for path in (record_path,freeze_path,prediction_path,label_path):
        source=Path(path).resolve()
        t.require(receipt.resolve()!=source and not source.is_relative_to(dest.resolve()) and not dest.resolve().is_relative_to(source),
                  'Scoring destination overlaps input')
    seen_features={}
    for row in predictions:
        t.validate_prediction(row)
        feature={k:row[k] for k in TEST_FIELDS}
        validate_rows([feature],TEST_FIELDS,(2025,2026))
        t.require(row['sample']=='primary_AD','Prediction sample differs')
        old=seen_features.setdefault(row['transition_id'],feature)
        t.require(old==feature,'Models use different feature values')
    receipt.parent.mkdir(parents=True,exist_ok=True)
    # The reviewer controls a single fixed receipt path for this freeze. A failed
    # attempt consumes it too; no automatic retry/deletion is provided.
    with receipt.open('x',encoding='utf-8') as stream:
        json.dump({'status':'ATTEMPT_STARTED','freeze_sha256':record['freeze_sha256'],
                   'prediction_sha256':record['prediction_sha256'],'label_sha256':record['label_sha256']},stream)
    labels=csv_rows(read_exact(label_path,record['label_sha256']))
    results=t.score_predictions(predictions,labels,frozen['expected_ids'])
    # Verify predictions against frozen features/coefficients in prediction phase;
    # this phase accepts only the exact prediction digest separately reviewed by custodian.
    files={'temporal_metrics_PRIVATE.csv':csv_bytes(results['metrics']),
           'temporal_baseline_comparisons_PRIVATE.csv':csv_bytes(results['baseline_comparisons'])}
    summary={'mode':'CUSTODIAN_TEMPORAL_SCORING','n':146,'prediction_rows':len(predictions),
             'freeze_sha256':record['freeze_sha256'],'execution_record_sha256':record_sha256,
             'prediction_sha256':record['prediction_sha256'],'label_sha256':record['label_sha256'],
             'output_sha256':{name:t.sha(data) for name,data in files.items()},
             'release_status':'PRIVATE_CUSTODIAN_REVIEW_REQUIRED','row_level_outcomes_exported':False,
             'OS_isolation_established_by_this_program':False}
    files['temporal_evaluation_manifest_PRIVATE.json']=json_bytes(summary)
    publish(output_dir,files,[record_path,freeze_path,prediction_path,label_path],private=True)
    receipt.write_bytes(json_bytes({'status':'COMPLETED','freeze_sha256':record['freeze_sha256'],
                                  'evaluation_manifest_sha256':t.sha(files['temporal_evaluation_manifest_PRIVATE.json'])}))
    return summary


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    prepare_parser=commands.add_parser('prepare-features')
    for name in ('result-dir','feature-path','package-manifest','panel-path','output-dir'):
        prepare_parser.add_argument('--'+name,type=Path,required=True)
    for phase in ('predict','score'):
        cmd=commands.add_parser(phase)
        for name in ('record-path','freeze-path','output-dir'):
            cmd.add_argument('--'+name,type=Path,required=True)
        cmd.add_argument('--record-sha256',required=True,help='Digest independently approved outside the runtime; not computed as self-approval')
        extra=('feature-path','result-dir') if phase=='predict' else ('prediction-path','label-path','receipt-path')
        for name in extra:cmd.add_argument('--'+name,type=Path,required=True)
    args=vars(parser.parse_args(argv));command=args.pop('command')
    if command=='prepare-features':
        prepare(**args);print('Bound freeze DRAFT prepared; no 2026 outcomes, predictions or scores generated.')
    elif command=='predict':
        predict(**args);print('Frozen predictions exported privately; no labels read.')
    else:
        score(**args);print('Private custodian scoring completed. No metrics displayed or automatically released.')


if __name__=='__main__':main()
