"""Official-source preparation outside the isolated prediction/scoring runtime.

Metadata discovery and archived-eligibility preparation never read 2026 values.
Private acquisition/preparation requires an externally approved custody record;
its digest is integrity evidence, not authentication of a human decision.
Existing frozen prediction/scoring adapters and model artifacts are unchanged.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import getpass
import hashlib
import io
import csv
import json
from pathlib import Path
import platform
import tempfile
import os
import urllib.request
from urllib.parse import urlparse
import zipfile

from . import core_model_data as model
from . import core_transitions as core
from . import coverage_matrix as coverage
from . import temporal_handoff as handoff

ROOT = Path(__file__).resolve().parents[1]
TABLES = {2024: '33100825', 2025: '33101004', 2026: '33101167'}
BASE = 'https://www150.statcan.gc.ca'
WDS = BASE + '/t1/wds/rest/'
MAX_BYTES = 64 * 1024 * 1024
META_FIELDS = ('geography_code','industry_code','target_row_present',
               'target_numeric_available','target_quality_flag','target_source_table',
               'target_source_coordinate','target_source_dguid')
SCORING_LABEL_FIELDS=('transition_id','geography_code','industry_code','target_year','observed_percent')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)+'\n').encode()


def csv_bytes(rows, fields):
    stream=io.StringIO(newline='')
    writer=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n')
    writer.writeheader();writer.writerows(rows)
    return stream.getvalue().encode()


def csv_rows(raw):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    require(reader.fieldnames is not None and len(reader.fieldnames)==len(set(reader.fieldnames)), 'Duplicate/missing CSV headers')
    rows=list(reader)
    require(all(None not in r and None not in r.values() for r in rows),'Malformed CSV row')
    return rows


def checked(path, expected):
    path=Path(path)
    require(path.is_file() and not path.is_symlink(),'Expected a regular pinned input')
    raw=path.read_bytes()
    require(digest(raw)==expected,'Input hash mismatch')
    return raw


def outside_git(path):
    path=Path(path).absolute()
    require(not path.is_symlink(),'Symlink destination is forbidden')
    path=path.resolve()
    require(not any((p/'.git').exists() for p in (path,*path.parents)), 'Private/preparation destination must be outside every Git worktree')
    return path


def publish(path, files):
    """Publish a fresh, possibly nested preparation bundle atomically."""
    path=outside_git(path)
    require(not path.exists(),'Use a fresh output destination')
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent,prefix='.temporal-preparation-') as temp:
        stage=Path(temp)/'bundle';stage.mkdir()
        for relative,raw in files.items():
            name=Path(relative)
            require(not name.is_absolute() and '..' not in name.parts,'Unsafe bundle member')
            dest=stage/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        require(not path.exists() and not path.is_symlink(),'Destination appeared during preparation')
        os.rename(stage,path)


def official_url(url):
    p=urlparse(url)
    require(p.scheme=='https' and p.netloc=='www150.statcan.gc.ca' and not p.query and not p.fragment,
            'Only fixed official HTTPS source URLs are permitted')
    allowed={urlparse(WDS+'getCubeMetadata').path}
    allowed|={urlparse(WDS+'getFullTableDownloadCSV/'+p+'/en').path for p in TABLES.values()}
    allowed|={f'/n1/tbl/csv/{p}-eng.zip' for p in TABLES.values()}
    require(p.path in allowed,'Unapproved official endpoint')


class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        official_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def fetch(url, payload=None):
    official_url(url)
    request=urllib.request.Request(url,data=payload,headers={'Accept':'application/json','Content-Type':'application/json'},
                                   method='POST' if payload is not None else 'GET')
    with urllib.request.build_opener(OfficialRedirect()).open(request,timeout=30) as response:
        official_url(response.geturl())
        raw=response.read(MAX_BYTES+1)
        require(len(raw)<=MAX_BYTES,'Official response exceeds the reviewed size limit')
        return raw


def inspect_download_headers(url):
    """Check official source availability without requesting an observation body."""
    official_url(url)
    request=urllib.request.Request(url,method='HEAD')
    with urllib.request.build_opener(OfficialRedirect()).open(request,timeout=30) as response:
        official_url(response.geturl())
        require(response.status==200,'Official source is not available')
        return {'http_status':response.status,'content_type':response.headers.get('Content-Type'),
                'content_length':response.headers.get('Content-Length'),'last_modified':response.headers.get('Last-Modified'),
                'etag':response.headers.get('ETag'),'method':'HEAD','observation_body_requested':False}


def metadata_contract(raw):
    """Validate the three official metadata objects, never observation values."""
    response=json.loads(raw)
    require(isinstance(response,list) and len(response)==3,'Expected three WDS metadata responses')
    objects={}
    for item in response:
        require(item.get('status')=='SUCCESS','WDS metadata did not succeed')
        obj=item['object'];pid=str(obj['productId'])
        require(pid in TABLES.values() and pid not in objects,'Unexpected/duplicate product ID')
        year=next(y for y,p in TABLES.items() if p==pid)
        title=obj['cubeTitleEn']
        require(f'over the last 12 months, second quarter of {year}' in title,'Actual-use Q2 construct/year differs')
        require(obj['cubeStartDate']==obj['cubeEndDate']==f'{year}-01-01','Reference-year metadata differs')
        dims={d['dimensionNameEn']:d for d in obj['dimension']}
        require(set(dims)=={'Geography','Business characteristics',coverage.MEASURE},'Official dimension contract differs')
        geo_members=[m for m in dims['Geography']['member'] if str(m.get('classificationCode')) in coverage.GEOGRAPHIES]
        industry_members=[m for m in dims['Business characteristics']['member'] if str(m.get('classificationCode')) in coverage.INDUSTRIES and m.get('parentMemberId')==1]
        geos={str(m['classificationCode']):m for m in geo_members}
        industries={str(m['classificationCode']):m for m in industry_members}
        require(len(geo_members)==len(geos) and len(industry_members)==len(industries),'Duplicate official classification member')
        require(len(geos)==13 and set(geos)==set(coverage.GEOGRAPHIES),'Official geography universe differs')
        require(len(industries)==16 and set(industries)==set(coverage.INDUSTRIES),'Official NAICS universe differs')
        require(all(m['memberNameEn']==coverage.GEOGRAPHIES[c] for c,m in geos.items()),'Official geography labels changed')
        require(all(m['memberNameEn']==coverage.INDUSTRIES[c] for c,m in industries.items()),'Official NAICS labels changed')
        yes=[m for m in dims[coverage.MEASURE]['member'] if m['memberNameEn']==coverage.RESPONSE]
        require(len(yes)==1 and yes[0]['memberUomCode']==239,'Overall Yes/percent member differs')
        collection=[f['footnotesEn'] for f in obj.get('footnote',[]) if 'collection from' in f.get('footnotesEn','')]
        require(len(collection)==1,'Missing/unresolved collection-period footnote')
        objects[pid]={'year':year,'title':title,'release_time':obj['releaseTime'],
                      'reference_start':obj['cubeStartDate'],'reference_end':obj['cubeEndDate'],
                      'reference_date_is_publication_date':False,'collection_note':collection[0],
                      'geographies':geos,'industries':industries,'yes_member_id':yes[0]['memberId'],
                      'unit_code':239,'issue_date':obj.get('issueDate'),'corrections':obj.get('correction',[])}
    classifications={tuple(sorted({m.get('classificationTypeCode') for m in x['industries'].values()})) for x in objects.values()}
    require(len(classifications)==1,'NAICS classification changed across cycles')
    return objects


def acquire_metadata(output_dir, transport=fetch, *, probe_downloads=False):
    body=json.dumps([{'productId':int(p)} for p in TABLES.values()]).encode()
    raw=transport(WDS+'getCubeMetadata',body)
    contract=metadata_contract(raw)
    files={'cube_metadata.json':raw};downloads={};headers={}
    for pid in TABLES.values():
        locator=transport(WDS+'getFullTableDownloadCSV/'+pid+'/en')
        value=json.loads(locator)
        require(value.get('status')=='SUCCESS' and value.get('object')==BASE+f'/n1/tbl/csv/{pid}-eng.zip','Official download locator differs')
        downloads[pid]=value['object'];files[pid+'_download_locator.json']=locator
        if probe_downloads:headers[pid]=inspect_download_headers(value['object'])
    manifest={'schema':'official-temporal-metadata-v1','retrieved_utc':datetime.now(timezone.utc).isoformat(),
              'request_url':WDS+'getCubeMetadata','request_body':json.loads(body),'tables':contract,
              'download_urls':downloads,'files_sha256':{p:digest(b) for p,b in files.items()},
              'download_headers':headers,
              'outcome_sources_downloaded':False,'outcome_values_read':False,
              'note':'WDS January reference dates are cycle labels, not historical availability dates. Collection notes define the rolling observation periods.'}
    files['acquisition_manifest.json']=json_bytes(manifest)
    publish(output_dir,files)
    return manifest


def load_metadata(directory):
    root=Path(directory);manifest=json.loads((root/'acquisition_manifest.json').read_bytes())
    require(manifest['schema']=='official-temporal-metadata-v1','Unknown official metadata manifest')
    raw=checked(root/'cube_metadata.json',manifest['files_sha256']['cube_metadata.json'])
    contract=metadata_contract(raw)
    require(contract==manifest['tables'],'Metadata summary differs from recorded response')
    for pid in TABLES.values():
        locator=json.loads(checked(root/(pid+'_download_locator.json'),manifest['files_sha256'][pid+'_download_locator.json']))
        expected=BASE+f'/n1/tbl/csv/{pid}-eng.zip'
        require(locator=={'status':'SUCCESS','object':expected} and manifest['download_urls'][pid]==expected,
                'Recorded official download locator differs')
    return manifest,contract


def authorize_preparation(path, expected_hash):
    """Must precede network access to the outcome ZIP or local outcome reads."""
    require(path is not None and expected_hash is not None,'Externally approved source-preparation custody record required')
    outside_git(path)
    record=json.loads(checked(path,expected_hash))
    require(record.get('schema')=='temporal-source-preparation-authorization-v1' and
            record.get('status')=='APPROVED_FOR_THIS_PREPARATION' and
            record.get('phase')=='TRUSTED_SOURCE_PREPARATION' and record.get('table_id')==TABLES[2026],
            'No applicable official-source preparation authorization')
    require(record.get('runtime_identity')=={'host':platform.node(),'user':getpass.getuser()},'Preparation runtime identity differs')
    for name in ('custodian','custody_acceptance_reference','source_access_authorization_reference'):
        require(isinstance(record.get(name),str) and record[name].strip(),'Missing externally verified custody/access reference')
    require(record.get('prediction_authorized') is False and record.get('scoring_authorized') is False,
            'Preparation record must not imply prediction/scoring authority')
    require(isinstance(record.get('metadata_manifest_sha256'),str) and len(record['metadata_manifest_sha256'])==64,
            'Source preparation must pin the official metadata manifest')
    return record


def acquire_private_source(metadata_dir, output_dir, *, authorization=None, authorization_sha256=None, transport=fetch):
    record=authorize_preparation(authorization,authorization_sha256)
    destination=outside_git(output_dir);metadata_path=Path(metadata_dir).resolve()
    require(not destination.is_relative_to(metadata_path) and not metadata_path.is_relative_to(destination),
            'Private source destination overlaps public metadata')
    require(digest((metadata_path/'acquisition_manifest.json').read_bytes())==record['metadata_manifest_sha256'],
            'Authorization metadata version differs')
    manifest,_=load_metadata(metadata_dir)
    url=manifest['download_urls'][TABLES[2026]]
    require(url==BASE+'/n1/tbl/csv/33101167-eng.zip','Unexpected protected download URL')
    raw=transport(url)
    # Keep original source bytes; no extraction, values or label rows are exposed.
    info={'schema':'official-temporal-private-source-v1','table_id':TABLES[2026],
          'source_url':url,'retrieved_utc':datetime.now(timezone.utc).isoformat(),
          'zip_file':'33101167-eng.zip','zip_sha256':digest(raw),
          'metadata_manifest_sha256':digest((Path(metadata_dir)/'acquisition_manifest.json').read_bytes()),
          'authorization_sha256':authorization_sha256,'outcome_zip_downloaded':True,
          'prediction_or_scoring_performed':False}
    publish(output_dir,{'33101167-eng.zip':raw,'private_source_manifest.json':json_bytes(info)})
    return info


def accepted_records(root=ROOT):
    """Read exactly the accepted panel/lineage; preserve the frozen export bytes."""
    root=Path(root);contract=json.loads((root/'config/technical_closure_sources.json').read_bytes())
    names=('cleaned_analytical_dataset.csv','cleaned_analytical_dataset_lineage.csv','cleaned_analytical_dataset_manifest.json')
    raw={name:checked(root/'data/processed'/name,contract['preserved_sha256']['data/processed/'+name]) for name in names}
    acceptance=json.loads(raw[names[2]])
    require(acceptance['status']=='ACCEPTED' and acceptance['dataset_frozen'] is True,'Development panel is not accepted/frozen')
    panel=csv_rows(raw[names[0]]);lineage=csv_rows(raw[names[1]])
    require(len(panel)==len(lineage)==416,'Accepted panel/lineage row count differs')
    keyed={(r['GEO'],r['NAICS'],r['Year']):r for r in lineage}
    require(len(keyed)==416,'Duplicate lineage keys')
    records=[];keys=set()
    for row in panel:
        key=row['GEO'],row['NAICS'],row['Year']
        require(key not in keys and key in keyed and row['Year'] in {'2024','2025'},'Accepted key/year mismatch')
        keys.add(key);source=keyed[key]
        require(source['source_unit']=='Percent' and source['source_scalar']=='0','Accepted unit/scalar differs')
        require(source['source_table_id']==TABLES[int(row['Year'])],'Accepted source table differs')
        require(row['source_row_present']=='True','Accepted source row presence differs')
        value=row['actual_use_pct'] if row['actual_value_state']=='numeric' else ''
        flag=row['actual_quality']
        flag='..' if not value and flag=='' else flag
        coverage.classify(value,flag)
        records.append(dict(geography_code=row['GEO'],industry_code=row['NAICS'],survey_year=int(row['Year']),
                            value=value,status=flag,source_table=source['source_table_id'],
                            source_coordinate=source['source_coordinate'],source_dguid=source['source_dguid']))
    return records,{name:digest(data) for name,data in raw.items()}


def normalized_code(value, labels):
    text=' '.join(str(value).strip().split()).replace('\u2013','-').replace('\u2014','-')
    if text in labels:return text
    for code,label in labels.items():
        if text.casefold() in {label.casefold(),f'{label} [{code}]'.casefold()}:
            return code
    raise ValueError('Unknown canonical geography/industry code')


def boolean(value):
    require(value in ('True','False',True,False),'Invalid metadata Boolean')
    return value is True or value=='True'


def reconcile_metadata(records, metadata, official):
    """Reconcile quality metadata without outcome values or fixed sample counts."""
    prior={(r['geography_code'],r['industry_code']):r for r in records if r['survey_year']==2025}
    require(set(prior)=={(g,i) for g in coverage.GEOGRAPHIES for i in coverage.INDUSTRIES},'Incomplete accepted 2025 universe')
    eligible={k for k,r in prior.items() if coverage.classify(r['value'],r['status'])[2]}
    indexed={}
    for row in metadata:
        require(set(META_FIELDS)<=set(row),'Missing target metadata fields')
        require(not any('value' in k.lower() or 'percent' in k.lower() or k.lower() in {'outcome','target'} for k in row),
                'Outcome/numeric columns are forbidden in metadata-only input')
        g=normalized_code(row['geography_code'],coverage.GEOGRAPHIES)
        i=normalized_code(row['industry_code'],coverage.INDUSTRIES);key=g,i
        require(key not in indexed,'Duplicate normalized metadata key')
        if 'transition_id' in row:require(row['transition_id']==f'core:{g}:{i}:2025:2026','Metadata transition ID differs')
        for field,year in (('predictor_year','2025'),('target_year','2026')):
            if field in row:require(str(row[field])==year,'Metadata temporal direction differs')
        present=boolean(row['target_row_present']);numeric=boolean(row['target_numeric_available']);flag=row['target_quality_flag']
        require(not numeric or present,'Numeric metadata without source row')
        require((not present and not flag and not numeric) or (present and flag in {'A','B','C','D','E','F','..'}),'Invalid target presence/quality')
        require(numeric==(flag in {'A','B','C','D','E'}),'Inconsistent numeric/quality metadata')
        require(row['target_source_table'] in ({TABLES[2026]} if present else {'',TABLES[2026]}),'Target table differs')
        if present:
            coordinate=f"{official['geographies'][g]['memberId']}.{official['industries'][i]['memberId']}.{official['yes_member_id']}"
            require(row['target_source_coordinate']==coordinate,'Official target coordinate differs')
            require(row['target_source_dguid']==f"{official['geographies'][g]['vintage']}A0002{g}",'Official target DGUID differs')
        indexed[key]=(row,present and numeric and flag in {'A','B','C','D'})
    require(eligible<=set(indexed),'Missing metadata for eligible 2025 predictors')
    features=[];exclusions=[];mapping=[]
    for key in sorted(eligible):
        row,keep=indexed[key];p=prior[key]
        base=dict(transition_id=f'core:{key[0]}:{key[1]}:2025:2026',geography_code=key[0],industry_code=key[1],predictor_year='2025',target_year='2026')
        mapping.append({**base,'target_quality_flag':row['target_quality_flag'],'retained_primary':keep,
                        'target_numeric_available':boolean(row['target_numeric_available'])})
        if keep:features.append({**base,'prior_q2_adoption_percent':p['value']})
        else:exclusions.append({**base,'target_quality_flag':row['target_quality_flag'],
                                'reason':'target_quality_outside_AD' if row['target_quality_flag']=='E' else 'target_numeric_unavailable_or_row_absent'})
    model.validate_rows(features,model.TEST_FIELDS,(2025,2026))
    counts={'candidate_domains':len(prior),'eligible_2025':len(eligible),'retained':len(features),
            'excluded_from_eligible_2025':len(exclusions),'already_ineligible_2025':len(prior)-len(eligible),
            'metadata_domains_observed':len(indexed),'exclusion_quality_counts':dict(sorted(Counter(r['target_quality_flag'] for r in exclusions).items())),
            'expected_prediction_rows':3*len(features)}
    return features,mapping,exclusions,counts


def prepare_inputs(metadata_dir, target_metadata_path, target_metadata_sha256, output_dir, *, root=ROOT, evidence_kind='ARCHIVED_METADATA_ONLY'):
    _,official=load_metadata(metadata_dir)
    records,input_hashes=accepted_records(root)
    raw=checked(target_metadata_path,target_metadata_sha256)
    features,mapping,exclusions,counts=reconcile_metadata(records,csv_rows(raw),official[TABLES[2026]])
    # Reuse the existing development constructor with no 2026 records supplied.
    development=core.make_transitions(records)['development']
    model.validate_rows(development,model.DEVELOPMENT_FIELDS,(2024,2025),156)
    files={'model_package/development.csv':csv_bytes(development,model.DEVELOPMENT_FIELDS),
           'model_package/temporal_test_features.csv':csv_bytes(features,model.TEST_FIELDS),
           'eligibility_mapping.csv':csv_bytes(mapping,tuple(mapping[0]) if mapping else ('transition_id',)),
           'exclusions.csv':csv_bytes(exclusions,tuple(exclusions[0]) if exclusions else ('transition_id',))}
    package={'schema_version':1,'features':list(model.FEATURES),
             'files':{name:digest(files['model_package/'+name]) for name in model.FILES},'isolation_verified':False}
    files['model_package/package_manifest.json']=json_bytes(package)
    old=json.loads((Path(root)/'outputs/validation/technical_closure/temporal_candidate/temporal_bound_freeze.json').read_bytes())
    current={r['transition_id'] for r in features};expected=set(old['expected_ids'])
    same=current==expected
    report={'schema':'official-temporal-preparation-v1','mode':'TARGET_FREE_PREPARATION_NO_PREDICTION',
            'eligibility_evidence_kind':evidence_kind,'counts':counts,'accepted_input_sha256':input_hashes,
            'metadata_input_sha256':digest(raw),'official_metadata_sha256':digest((Path(metadata_dir)/'cube_metadata.json').read_bytes()),
            'historical_expectation':{'eligible_2025':167,'retained':146,'excluded':21,'prediction_rows':438},
            'historical_counts_match':counts['eligible_2025']==167 and counts['retained']==146 and counts['excluded_from_eligible_2025']==21,
            'frozen_cohort_ids_match':same,'ids_added':sorted(current-expected),'ids_removed':sorted(expected-current),
            'frozen_adapter_compatible':same and len(features)==model.FILES['temporal_test_features.csv'][1],
            'outcomes_read':False,'predictions_or_scores_generated':False,'custody_attestation_created':False,
            'outcomes_read_in_separate_source_preparation':evidence_kind=='AUTHORIZED_OFFICIAL_SOURCE_METADATA',
            'freeze_or_execution_authorization_created':False,
            'limitation':'Archived metadata is not independent authentication of current private outcome bytes. Any count/ID drift requires review before the fixed frozen adapter can execute.',
            'output_sha256':{p:digest(b) for p,b in files.items()}}
    files['preparation_manifest.json']=json_bytes(report)
    publish(output_dir,files)
    if report['frozen_adapter_compatible']:model.load_model_package(Path(output_dir)/'model_package')
    return report


def prepare_private_outcomes(metadata_dir, private_source_dir, public_dir, private_dir, *, root=ROOT, authorization=None, authorization_sha256=None):
    record=authorize_preparation(authorization,authorization_sha256)
    source=outside_git(private_source_dir);outside_git(private_dir);outside_git(public_dir)
    core.validate_destinations(source,public_dir,private_dir)
    require(not Path(public_dir).exists() and not Path(private_dir).exists(),'Use fresh public/private destinations')
    metadata_path=Path(metadata_dir).resolve()
    require(all(not Path(p).resolve().is_relative_to(metadata_path) and not metadata_path.is_relative_to(Path(p).resolve())
                for p in (source,public_dir,private_dir)),'Private/public preparation overlaps metadata inputs')
    require(digest((metadata_path/'acquisition_manifest.json').read_bytes())==record['metadata_manifest_sha256'],
            'Authorization metadata version differs')
    meta_manifest,official=load_metadata(metadata_dir)
    sm=json.loads((source/'private_source_manifest.json').read_bytes())
    require(sm['schema']=='official-temporal-private-source-v1' and sm['table_id']==TABLES[2026] and
            sm['metadata_manifest_sha256']==digest((Path(metadata_dir)/'acquisition_manifest.json').read_bytes()),'Private source/metadata binding differs')
    archive=checked(source/'33101167-eng.zip',sm['zip_sha256'])
    records,input_hashes=accepted_records(root)
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            require(len(z.namelist())==2 and set(z.namelist())=={'33101167.csv','33101167_MetaData.csv'},'Unexpected official ZIP members')
            require(all(i.file_size<=MAX_BYTES for i in z.infolist()),'Oversized uncompressed source')
            csv_raw=z.read('33101167.csv');metadata_raw=z.read('33101167_MetaData.csv')
        coverage.metadata_dimensions(metadata_raw.decode('utf-8-sig'),2026)
        selected=coverage.select_observations(csv_rows(csv_raw),2026)
        require(bool(selected),'No observations match the official overall-use target')
        observations=[]
        for (g,i,year),r in selected.items():
            require(r['SCALAR_ID']=='0' and r['DGUID']==f"{official[TABLES[2026]]['geographies'][g]['vintage']}A0002{g}",'Private source unit/identity mismatch')
            observations.append(dict(geography_code=g,industry_code=i,survey_year=year,value=r['VALUE'],status=r['STATUS'],
                                     source_table=TABLES[2026],source_coordinate=r['COORDINATE'],source_dguid=r['DGUID']))
        combined=records+observations
        bundle=core.make_transitions(combined)
        reconciliation=core.validate_transitions(bundle,combined,strict_snapshot=False)
    except (ValueError,KeyError,UnicodeError,zipfile.BadZipFile):
        raise ValueError('Private official source validation failed; inspect source privately under custody') from None
    target=[r for r in bundle['audit'] if r['target_year']=='2026']
    # Reuse the same target-free builder; only metadata leaves this custodian phase.
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'eligibility.csv';raw=csv_bytes(target,core.AUDIT_FIELDS);path.write_bytes(raw)
        public=prepare_inputs(metadata_dir,path,digest(raw),public_dir,root=root,evidence_kind='AUTHORIZED_OFFICIAL_SOURCE_METADATA')
    core_labels=csv_bytes(bundle['restricted_labels'],core.LABEL_FIELDS)
    scoring_labels=[{k:r[k] for k in SCORING_LABEL_FIELDS if k!='observed_percent'} |
                    {'observed_percent':r['target_q2_adoption_percent']} for r in bundle['restricted_labels']]
    labels=csv_bytes(scoring_labels,SCORING_LABEL_FIELDS)
    archived=json.loads((Path(root)/'docs/temporal_review/source_confirmation/source_reconciliation.json').read_bytes())
    private={'schema':'official-temporal-outcomes-v1','label_rows':len(bundle['restricted_labels']),
             'label_file':'temporal_observed_labels.csv','label_sha256':digest(labels),
             'core_label_file':'core_test_labels.csv','core_label_sha256':digest(core_labels),'raw_csv_sha256':digest(csv_raw),
             'raw_metadata_sha256':digest(metadata_raw),'source_zip_sha256':digest(archive),
             'archived_source_csv_sha256':archived['source_csv_sha256'],
             'archived_source_csv_matches':digest(csv_raw)==archived['source_csv_sha256'],
             'source_version_note':'A changed source hash is reported, never used to overwrite accepted historical artifacts. Custodian must review revisions and cohort drift before execution.',
             'accepted_input_sha256':input_hashes,'authorization_sha256':authorization_sha256,
             'reconciliation':reconciliation,'outcomes_read_for_preparation':True,
             'prediction_or_scoring_performed':False,'feature_sha256':public['output_sha256']['model_package/temporal_test_features.csv']}
    publish(private_dir,{'core_test_labels.csv':core_labels,'temporal_observed_labels.csv':labels,
                         'private_outcome_manifest.json':json_bytes(private)})
    return {'status':'PRIVATE_PREPARATION_COMPLETED_NOT_EXECUTION_AUTHORIZATION','counts':public['counts'],
            'outcomes_read_for_preparation':True,'prediction_or_scoring_performed':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    discover=commands.add_parser('acquire-metadata');discover.add_argument('--output-dir',type=Path,required=True)
    discover.add_argument('--probe-downloads',action='store_true',help='HEAD availability checks; no observation body requested')
    inputs=commands.add_parser('prepare-inputs')
    for name in ('metadata-dir','target-metadata-path','output-dir'):inputs.add_argument('--'+name,type=Path,required=True)
    inputs.add_argument('--target-metadata-sha256',required=True)
    acquire=commands.add_parser('acquire-private-source')
    private=commands.add_parser('prepare-private-outcomes')
    for cmd in (acquire,private):
        cmd.add_argument('--metadata-dir',type=Path,required=True)
        cmd.add_argument('--authorization',type=Path,required=True)
        cmd.add_argument('--authorization-sha256',required=True)
    acquire.add_argument('--output-dir',type=Path,required=True)
    for name in ('private-source-dir','public-dir','private-dir'):private.add_argument('--'+name,type=Path,required=True)
    args=vars(parser.parse_args(argv));command=args.pop('command')
    action={'acquire-metadata':acquire_metadata,'prepare-inputs':prepare_inputs,
            'acquire-private-source':acquire_private_source,'prepare-private-outcomes':prepare_private_outcomes}[command]
    try:
        result=action(**args)
    except (ValueError,PermissionError,OSError,KeyError) as error:
        print(json.dumps({'status':'FAILED_OR_BLOCKED','error':str(error)}));return 1
    # Private preparation returns only safe aggregate status/counts to the console.
    print(json.dumps({'status':'COMPLETED_PREPARATION_NOT_EXECUTION','command':command,
                      'counts':result.get('counts'),'outcome_sources_downloaded':result.get('outcome_zip_downloaded',False),
                      'outcomes_read':result.get('outcomes_read_for_preparation',False)}))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
