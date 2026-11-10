"""Temporal evaluation primitives and draft freeze preparation.

Real-data execution is deliberately not exposed by this CLI. Reviewer custody,
four-member freeze acceptance and runtime controls are prerequisites, not facts
that a user-editable JSON file or hash can authenticate.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import tempfile

from .core_model_data import TEST_FIELDS, validate_rows

MODELS = ('linear', 'persistence', 'training_mean')
GEO = ('10','11','12','13','24','35','46','47','48','59','60','61','62')
INDUSTRY = ('11','21','23','31-33','41','44-45','48-49','51','52','53','54','56','62','71','72','81')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def percentage(value):
    number = float(value)
    require(math.isfinite(number) and 0 <= number <= 100, 'Invalid percentage')
    return number


def linear_parameters(coefficients):
    """Accept the complete primary full-development original-unit export only."""
    rows = [r for r in coefficients if r['sample'] == 'primary_AD']
    expected = {('intercept',''), ('prior_q2_adoption_percent','')}
    expected |= {('geography_code', c) for c in GEO}
    expected |= {('industry_code', c) for c in INDUSTRY}
    require(len(rows) == len(expected), 'Incomplete or duplicate primary coefficient inventory')
    result = {}
    for row in rows:
        key = row['term'], row['code']
        require(key in expected and key not in result, 'Unexpected or duplicate coefficient')
        value = float(row['estimate'])
        require(math.isfinite(value), 'Nonfinite coefficient')
        require(int(row['n_fit']) == 156, 'Coefficient fit sample differs')
        reference = key in {('geography_code','10'), ('industry_code','11')}
        require(row['status'] == ('reference_coding' if reference else 'estimated'), 'Coefficient status differs')
        if reference:
            require(value == 0, 'Reference coding must be zero')
        result[key] = value
    require(set(result) == expected, 'Incomplete coefficient inventory')
    return result


def training_mean(residuals):
    """Mean of the fixed 156 development outcomes; never test outcomes."""
    rows = [r for r in residuals if r['sample'] == 'primary_AD']
    require(len(rows) == 156 and len({r['transition_id'] for r in rows}) == 156,
            'Expected 156 unique primary development observations')
    for row in rows:
        require(row['transition_id'] == f"core:{row['geography_code']}:{row['industry_code']}:2024:2025",
                'Development ID or direction differs')
    return math.fsum(percentage(r['observed_percent']) for r in rows) / len(rows)


def predict_frozen(features, coefficients, development_mean, expected_ids, range_tolerance=1e-10):
    """Pure computation: call only in the independently authorized prediction session.

    Membership must come from the reviewer's approved feature package. No fit,
    scaling, tuning, clipping or outcome-dependent filtering occurs here.
    """
    validate_rows(features, TEST_FIELDS, (2025, 2026))
    require(bool(features), 'Empty temporal features')
    require(len(expected_ids) == len(set(expected_ids)) and
            {r['transition_id'] for r in features} == set(expected_ids), 'Temporal feature IDs differ')
    require(math.isfinite(range_tolerance) and range_tolerance >= 0, 'Invalid range tolerance')
    mean = percentage(development_mean)
    beta = linear_parameters(coefficients)
    output = []
    for row in sorted(features, key=lambda r:r['transition_id']):
        prior = percentage(row['prior_q2_adoption_percent'])
        linear = math.fsum((beta['intercept',''], beta['prior_q2_adoption_percent',''] * prior,
                          beta['geography_code',row['geography_code']], beta['industry_code',row['industry_code']]))
        for model, value in zip(MODELS, (linear, prior, mean)):
            require(math.isfinite(value), 'Nonfinite prediction')
            output.append({**row, 'sample':'primary_AD', 'model':model, 'predicted_percent':value,
                           'prediction_below_zero': value < -range_tolerance,
                           'prediction_above_100': value > 100 + range_tolerance,
                           'range_tolerance_pp':range_tolerance})
    return output


def metric_row(rows, model, dimension='pooled', group='all'):
    errors = [r['error_pp'] for r in rows]
    y = [r['observed_percent'] for r in rows]
    n = len(rows)
    mean = math.fsum(y) / n
    sse = math.fsum(e*e for e in errors)
    sst = math.fsum((v-mean)**2 for v in y)
    return {'model':model, 'dimension':dimension, 'group':group, 'n':n,
            'mae_pp':math.fsum(abs(e) for e in errors)/n, 'rmse_pp':math.sqrt(sse/n),
            'r2':1-sse/sst if n > 1 and sst > 0 else None,
            'r2_status':'defined' if n > 1 and sst > 0 else 'undefined_constant_or_single_outcome',
            'below_zero_count':sum(r['prediction_below_zero'] for r in rows),
            'above_100_count':sum(r['prediction_above_100'] for r in rows)}


def validate_prediction(row):
    """Validate a prediction independently of any real or invented label."""
    require(row['sample']=='primary_AD' and str(row['predictor_year'])=='2025' and str(row['target_year'])=='2026',
            'Prediction scope differs')
    require(row['geography_code'] in GEO and row['industry_code'] in INDUSTRY, 'Invalid prediction category')
    require(row['transition_id']==f"core:{row['geography_code']}:{row['industry_code']}:2025:2026", 'Prediction ID differs')
    percentage(row['prior_q2_adoption_percent'])
    predicted=float(row['predicted_percent']); tolerance=float(row['range_tolerance_pp'])
    require(math.isfinite(predicted) and math.isfinite(tolerance) and tolerance>=0,'Invalid prediction/tolerance')
    def boolean(value):
        require(value in (True,False,'True','False'), 'Invalid Boolean range flag')
        return value is True or value=='True'
    below=predicted < -tolerance; above=predicted > 100+tolerance
    require(boolean(row['prediction_below_zero'])==below and boolean(row['prediction_above_100'])==above,
            'Prediction range flag differs')
    return predicted, below, above


def score_predictions(predictions, labels, expected_ids):
    """Pure scorer for the authorized label-custodian session, not model selection.

    Labels have exactly transition_id, geography_code, industry_code,
    target_year, observed_percent. Outputs contain outcomes and residuals and
    must stay in custodian storage unless separately approved for release.
    """
    require(bool(expected_ids) and len(expected_ids)==len(set(expected_ids)), 'Invalid approved IDs')
    wanted=set(expected_ids)
    fields={'transition_id','geography_code','industry_code','target_year','observed_percent'}
    label_index={}
    for row in labels:
        require(set(row)==fields, 'Unexpected label schema')
        require(row['target_year']=='2026' and row['geography_code'] in GEO and row['industry_code'] in INDUSTRY,
                'Invalid label year or category')
        identifier=f"core:{row['geography_code']}:{row['industry_code']}:2025:2026"
        require(row['transition_id']==identifier and identifier not in label_index, 'Invalid or duplicate label ID')
        label_index[identifier]={**row,'observed_percent':percentage(row['observed_percent'])}
    require(set(label_index)==wanted, 'Labels differ from approved membership; do not drop rows')
    expected={(i,m) for i in wanted for m in MODELS}
    seen=set(); scored=[]
    for row in predictions:
        key=row['transition_id'],row['model']
        require(key in expected and key not in seen, 'Unexpected or duplicate prediction')
        seen.add(key)
        label=label_index[key[0]]
        predicted, below, above = validate_prediction(row)
        require(all(row[c]==label[c] for c in ('geography_code','industry_code')), 'Prediction key differs')
        observed=label['observed_percent']
        scored.append({**row,'observed_percent':observed,'error_pp':predicted-observed,
                       'prediction_below_zero':below,'prediction_above_100':above})
    require(seen==expected, 'Missing model predictions; do not drop rows')
    metrics=[]
    for model in MODELS:
        rows=[r for r in scored if r['model']==model]
        metrics.append(metric_row(rows,model))
        for dimension in ('geography_code','industry_code'):
            for group in sorted({r[dimension] for r in rows}):
                metrics.append(metric_row([r for r in rows if r[dimension]==group],model,dimension,group))
    pooled={r['model']:r for r in metrics if r['dimension']=='pooled'}
    gains=[]
    for baseline in ('persistence','training_mean'):
        a,b=pooled[baseline],pooled['linear']
        gains.append({'model':'linear','baseline':baseline,'n':b['n'],
                      'mae_gain_pp':a['mae_pp']-b['mae_pp'], 'rmse_gain_pp':a['rmse_pp']-b['rmse_pp'],
                      'mae_relative_gain_pct':100*(a['mae_pp']-b['mae_pp'])/a['mae_pp'] if a['mae_pp'] else None,
                      'interpretation':'Positive gain means smaller Linear error; no automatic retuning'})
    return {'predictions_with_labels_custodian_only':scored,'metrics':metrics,'baseline_comparisons':gains}


def prepare_freeze(result_dir, output_dir):
    """Verify saved development artifacts and draft a freeze; no test input reads."""
    from .main import result_verifier
    result_dir=Path(result_dir)
    report=result_verifier().verify_recorded_artifacts(result_dir)
    require(report['status']=='PASSED', 'Development artifact verification failed')
    def read(name):
        return list(csv.DictReader(io.StringIO((result_dir/name).read_text(encoding='utf-8'))))
    parameters=linear_parameters(read('linear_coefficients.csv'))
    mean=training_mean(read('linear_residuals.csv'))
    manifest=json.loads((result_dir/'manifest.json').read_text(encoding='utf-8'))
    config=json.loads((result_dir/'model_configuration.json').read_text(encoding='utf-8'))
    require(config['prediction_clipping'] is False and config['interactions'] is False and
            config['linear_estimator']=='ordinary_least_squares', 'Unexpected frozen specification')
    packet={'schema':'temporal-freeze-draft-v1','status':'DRAFT_REQUIRES_FOUR_MEMBER_ACCEPTANCE_AND_READINESS',
            'development_years':[2024,2025],'test_years':[2025,2026], 'sample':'primary_AD',
            'expected_test_count':146,'test_membership_verified':False,'models':list(MODELS),
            'development_training_mean_percent':mean,'coefficient_count':len(parameters),
            'development_input_sha256':manifest['input_sha256'],
            'source_sha256':{n:sha((result_dir/n).read_bytes()) for n in
                             ('manifest.json','model_configuration.json','linear_coefficients.csv','linear_residuals.csv')},
            'implementation_sha256':sha(Path(__file__).read_bytes()),
            'range_tolerance_pp':config['settings']['range_tolerance_pp'],
            'required_member_acceptances':{'Carlos Villarreal':None,'Fernando Vera':None,'Angelyza Antonio':None,'Luana Mergener':None},
            'operational_readiness_evidence_reference':None,'approved_feature_digest':None,
            'custodian_label_manifest_reference':None,'temporal_predictions_generated':False,'temporal_outcomes_accessed':False,
            'note':'Draft only. Hashes do not authenticate approval or establish OS isolation. No temporal execution authorized.'}
    output=Path(output_dir).absolute()
    require(not output.exists() and not output.is_symlink(), 'Choose a fresh output directory')
    require(not output.resolve().is_relative_to(result_dir.resolve()), 'Output overlaps source results')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent,prefix='.temporal-draft-') as temporary:
        stage=Path(temporary)/'bundle';stage.mkdir()
        (stage/'temporal_freeze_draft.json').write_text(json.dumps(packet,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        require(not output.exists() and not output.is_symlink(), 'Destination appeared')
        os.rename(stage,output)
    return packet


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    draft=sub.add_parser('prepare-freeze',help='Verify development artifacts and draft approval packet; no test reads')
    draft.add_argument('--result-dir',type=Path,required=True)
    draft.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args(argv)
    prepare_freeze(args.result_dir,args.output_dir)
    print('Draft freeze packet prepared. No temporal predictions, labels or scores generated.')


if __name__=='__main__':
    main()
