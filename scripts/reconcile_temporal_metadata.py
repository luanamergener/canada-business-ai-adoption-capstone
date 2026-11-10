"""Reconcile archived metadata only; never open a 2026 outcome source or labels."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
from itertools import product

FIELDS=('transition_id','geography_code','industry_code','predictor_year','target_year',
        'predictor_row_present','target_row_present','predictor_numeric_available','target_numeric_available',
        'predictor_quality_flag','target_quality_flag','eligible_primary','eligible_sensitivity','exclusion_reason',
        'predictor_source_table','predictor_source_coordinate','predictor_source_dguid',
        'target_source_table','target_source_coordinate','target_source_dguid')
FEATURES=('transition_id','geography_code','industry_code','predictor_year','target_year','prior_q2_adoption_percent')
GEO=('10','11','12','13','24','35','46','47','48','59','60','61','62')
IND=('11','21','23','31-33','41','44-45','48-49','51','52','53','54','56','62','71','72','81')
PRIMARY={'A','B','C','D'}


def check(ok,message):
    if not ok:raise ValueError(message)


def digest(b):return hashlib.sha256(b).hexdigest()


def boolean(value):
    check(value in ('True','False'),'Invalid metadata Boolean')
    return value=='True'


def pinned(root,name,expected):
    path=root/name
    check(path.is_file() and not path.is_symlink(),'Missing or symlink metadata input')
    raw=path.read_bytes()
    check(digest(raw)==expected,'Metadata/package hash mismatch: '+name)
    return raw


def read_csv(raw,fields):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8')))
    check(tuple(reader.fieldnames or ())==fields,'Unexpected schema; outcome columns are forbidden')
    return list(reader)


def validate(audit,features):
    """Recompute primary eligibility using metadata and compare exact memberships."""
    keys=set();selected=[]
    expected={(g,i,a,b) for g,i,(a,b) in product(GEO,IND,(('2024','2025'),('2025','2026')))}
    for r in audit:
        check(set(r)==set(FIELDS) and None not in r.values(),'Malformed metadata row')
        key=tuple(r[k] for k in ('geography_code','industry_code','predictor_year','target_year'))
        check(key in expected and key not in keys,'Unexpected or duplicate metadata key');keys.add(key)
        g,i,a,b=key
        check(r['transition_id']==f'core:{g}:{i}:{a}:{b}','Metadata ID mapping differs')
        states={}
        for prefix in ('predictor','target'):
            present=boolean(r[prefix+'_row_present']);numeric=boolean(r[prefix+'_numeric_available'])
            flag=r[prefix+'_quality_flag']
            check(not numeric or present,'Numeric metadata without row presence')
            states[prefix]=present and numeric and flag in PRIMARY
            check(not (present and numeric and flag=='F'),'F flag conflicts with numeric metadata')
        p,t=states['predictor'],states['target']
        reason='' if p and t else 'predictor_only_ineligible' if not p and t else 'target_only_ineligible' if p and not t else 'both_ineligible'
        check(boolean(r['eligible_primary'])==(p and t) and r['exclusion_reason']==reason,'Recorded eligibility/reason differs')
        if (a,b)==('2025','2026'):
            check(r['target_source_table']=='33101167' and r['predictor_source_table']=='33101004','Unexpected source table mapping')
            selected.append((r,p,t))
    check(keys==expected,'Incomplete 416-row metadata universe')
    actual={};feature_keys=set()
    for r in features:
        check(set(r)==set(FEATURES) and None not in r.values(),'Malformed target-free row')
        key=(r['geography_code'],r['industry_code'])
        check(key in set(product(GEO,IND)) and key not in feature_keys,'Unexpected or duplicate feature key');feature_keys.add(key)
        check((r['predictor_year'],r['target_year'])==('2025','2026'),'Wrong target-free year direction')
        identifier=f"core:{key[0]}:{key[1]}:2025:2026"
        check(r['transition_id']==identifier and identifier not in actual,'Feature ID differs');actual[identifier]=r
    retained={r['transition_id'] for r,p,t in selected if p and t}
    check(set(actual)==retained,'Target-free IDs do not equal metadata-eligible IDs')
    exclusions=[];mapping=[]
    for r,p,t in selected:
        if not p:continue
        if t:detail='Retained: numeric A-D at both endpoints'
        elif not boolean(r['target_row_present']):detail='2026 source row absent'
        elif r['target_quality_flag']=='F':detail='2026 F: too unreliable to publish; no numeric estimate'
        elif r['target_quality_flag']=='E':detail='2026 E: numeric caution-quality estimate outside primary A-D rule'
        elif not boolean(r['target_numeric_available']):detail='2026 numeric estimate unavailable'
        else:detail='2026 flag outside primary A-D rule'
        out={**r,'in_target_free_package':r['transition_id'] in actual,'metadata_explanation':detail}
        mapping.append(out)
        if not t:exclusions.append(out)
    counts={'all_candidate_domains':len(selected),'eligible_2025_predictor_domains':len(mapping),
            'retained_primary_pairs':len(retained),'excluded_from_eligible_2025':len(exclusions),
            'already_ineligible_2025':len(selected)-len(mapping)}
    check(counts=={'all_candidate_domains':208,'eligible_2025_predictor_domains':167,'retained_primary_pairs':146,
                  'excluded_from_eligible_2025':21,'already_ineligible_2025':41},'Counts changed: investigate; do not force membership')
    return counts,sorted(mapping,key=lambda r:r['transition_id']),sorted(exclusions,key=lambda r:r['transition_id'])


def write_csv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)


def run(root,output):
    root=Path(root);core=root/'outputs/model_results/core_handoff'
    # Explicit metadata-only files; no raw directories, coverage data or labels.
    manifest_raw=(core/'core_manifest.json').read_bytes();manifest=json.loads(manifest_raw)
    audit_raw=pinned(core,'transition_eligibility.csv',manifest['output_hashes']['transition_eligibility.csv'])
    package_raw=pinned(core,'model_package/package_manifest.json',manifest['output_hashes']['model_package/package_manifest.json'])
    package=json.loads(package_raw)
    feature_raw=pinned(core,'model_package/temporal_test_features.csv',package['files']['temporal_test_features.csv'])
    check(digest(feature_raw)==manifest['output_hashes']['model_package/temporal_test_features.csv'],'Core and package disagree')
    counts,mapping,excluded=validate(read_csv(audit_raw,FIELDS),read_csv(feature_raw,FEATURES))
    out=Path(output);check(not out.exists() and not out.is_symlink(),'Choose a fresh report directory');out.mkdir(parents=True)
    write_csv(out/'temporal_id_mapping_METADATA_ONLY.csv',mapping)
    write_csv(out/'temporal_21_exclusions_METADATA_ONLY.csv',excluded)
    summary={'status':'ARCHIVED_METADATA_RECONCILED_CUSTODIAN_CONFIRMATION_PENDING',**counts,
             'excluded_2026_flags':dict(sorted(Counter(r['target_quality_flag'] for r in excluded).items())),
             'retained_2026_flags':dict(sorted(Counter(r['target_quality_flag'] for r in mapping if r['in_target_free_package']).items())),
             'exact_146_id_mapping':'MATCH','raw_2026_sources_read':False,'private_labels_read':False,
             'outcome_values_exported':False,'custodian_confirmation_established':False,'operational_readiness_established':False,
             'input_sha256':{'core_manifest.json':digest(manifest_raw),'transition_eligibility.csv':digest(audit_raw),
                             'package_manifest.json':digest(package_raw),'temporal_test_features.csv':digest(feature_raw)},
             'script_sha256':digest(Path(__file__).read_bytes()),
             'limitations':'Checks metadata against co-located historical manifests; not independent source authentication or confirmation of current private label bytes.',
             'output_sha256':{p.name:digest(p.read_bytes()) for p in out.iterdir() if p.is_file()}}
    (out/'temporal_metadata_reconciliation.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=Path('.'))
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=run(args.root,args.output)
    print('Metadata-only reconciliation passed:', result['eligible_2025_predictor_domains'], '=', result['retained_primary_pairs'], 'retained +', result['excluded_from_eligible_2025'], 'excluded; flags:', result['excluded_2026_flags'])
    print('Current private-label mapping and operational readiness remain to be confirmed.')
