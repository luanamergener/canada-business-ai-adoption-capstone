"""Audit one pinned development export and inventory documented source roles.

No directory scans, mixed-year loads, source reconstruction or model fitting.
Only the pinned development export, metadata and explicitly contracted
pre-2026 source files can enter CSV readers. Metadata checks never imply a current raw-data audit.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

DEVELOPMENT = 'data_cleaned/predictive_development_2024_2025.csv'
DEVELOPMENT_SHA256 = 'aa45e26e4bdf5262cbc1f938787758e48eb680312878f28d5259872265bb532b'
COLUMNS = ('target_year','GEO','NAICS','segment_id','predictor_year',
           'target_actual','lag_actual','target_quality','lag_actual_quality',
           'core_numeric','core_AD')
# Full header verified on the same pinned development-only artifact. The older
# W2 loader projected 11 fields; auditing its structure requires all 28 fields.
CSV_COLUMNS = ('target_year','GEO','NAICS','segment_id','target_actual','target_quality',
 'lag_actual','lag_actual_quality','lag_planned','lag_planned_quality','lag_counts',
 'lag_counts_quality','lag_gdp','lag_gdp_quality','lag_productivity','lag_productivity_quality',
 'predictor_year','cutoff','log_business_counts','core_numeric','core_AD','A_numeric','A_AD',
 'B_numeric','B_AD','C_numeric','C_AD','C_temporally_eligible')
KEYS = ('GEO','NAICS','predictor_year','target_year')
SYMBOLS = ('','..','...','x','F')
INDUSTRIES = {'11','21','23','31-33','41','44-45','48-49','51','52','53','54','56','61','62','71','72','81'} - {'61'}
GEOGRAPHIES = {'Newfoundland and Labrador','Prince Edward Island','Nova Scotia',
               'New Brunswick','Quebec','Ontario','Manitoba','Saskatchewan',
               'Alberta','British Columbia','Yukon','Northwest Territories','Nunavut'}


def audit_records(rows, columns, *, keys=KEYS, required=COLUMNS, development=False):
    """Summarize authorized in-memory records without modifying or exporting rows.

    A caller auditing another grain must supply its actual key and requirements.
    This pure function is not a file-access or model-training authorization.
    """
    errors=[]
    if not columns or len(columns)!=len(set(columns)):
        errors.append('Missing or duplicate column headers')
    if set(required)-set(columns):errors.append('Required columns missing')
    if not set(keys)<=set(columns):errors.append('Declared key columns missing')
    if not rows:errors.append('Empty dataset')
    if errors:return {'status':'FAILED','errors':errors,'row_count':len(rows),'column_count':len(columns)}
    if any(set(row)!=set(columns) for row in rows):
        return {'status':'FAILED','errors':['Record width/schema mismatch'],'row_count':len(rows),'column_count':len(columns)}
    key_counts=Counter(tuple(row[k] for k in keys) for row in rows)
    duplicate_keys=sum(n-1 for n in key_counts.values())
    exact_duplicates=len(rows)-len({tuple(row[c] for c in columns) for row in rows})
    blank_keys=sum(any(row[k] is None or str(row[k]).strip()=='' for k in keys) for row in rows)
    if duplicate_keys:errors.append('Duplicate keys at declared grain')
    if blank_keys:errors.append('Blank identifiers at declared grain')
    summary=[]
    for col in columns:
        vals=[row[col] for row in rows];counts=Counter(vals)
        observed=set()
        for value in vals:
            if value is None:observed.add('null')
            elif value in SYMBOLS:observed.add('source_symbol_or_blank')
            else:
                try:number=float(value);observed.add('finite_numeric_token' if math.isfinite(number) else 'nonfinite_token')
                except (ValueError,TypeError):observed.add('text_token')
        summary.append({'column':col,'storage_type':'CSV string; null only in in-memory fixtures',
                        'observed_token_types':sorted(observed),'null_n':counts.get(None,0),
                        'blank_n':sum(v is not None and str(v).strip()=='' for v in vals),
                        'symbols':{symbol:counts.get(symbol,0) for symbol in SYMBOLS if symbol},
                        'numeric_zero_n':sum(_is_zero(v) for v in vals),
                        'missing_or_unpublished_n':sum(v is None or str(v).strip()=='' or v in ('..','...','x','F') for v in vals)})
    if development:
        if any(row['predictor_year']!='2024' or row['target_year']!='2025' for row in rows):
            errors.append('Unexpected development years')
        if any(row['GEO'] not in GEOGRAPHIES or row['NAICS'] not in INDUSTRIES for row in rows):
            errors.append('Unknown geography/industry identifier')
        if any(row['segment_id']!=row['GEO']+'|'+row['NAICS'] for row in rows):
            errors.append('Inconsistent segment identifier')
        for row in rows:
            for value_col,quality_col in [('target_actual','target_quality'),('lag_actual','lag_actual_quality')]:
                q=row[quality_col];value=row[value_col]
                if q not in tuple('ABCDEF')+('x','..','...'):errors.append('Unknown quality class');continue
                numeric=False
                try:num=float(value);numeric=math.isfinite(num) and 0<=num<=100
                except (TypeError,ValueError):pass
                if q in 'ABCDE' and not numeric:errors.append('Published estimate lacks finite percentage')
                if q in ('F','x','..','...') and numeric:errors.append('Unpublished estimate contains numeric outcome')
            for flag in ('core_numeric','core_AD'):
                if not isinstance(row[flag], str) or row[flag].lower() not in ('true','false'):errors.append('Invalid boolean eligibility token')
        # This audit does not recalculate Core selection: that belongs to the
        # existing reviewed construction/classification workflow.
    return {'status':'FAILED' if errors else 'PASSED','errors':sorted(set(errors)),
            'row_count':len(rows),'column_count':len(columns),'grain':list(keys),
            'duplicate_key_excess_rows':duplicate_keys,'exact_duplicate_excess_rows':exact_duplicates,
            'blank_key_rows':blank_keys,'columns':summary,'source_rows_exported':False,
            'unit':'percent_0_100 declared by approved input contract; units not inferable from values alone'}


def _is_zero(value):
    """Count observed numeric zero without converting missing symbols to zero."""
    if value is None or value in SYMBOLS:return False
    try:return math.isfinite(float(value)) and float(value)==0
    except (TypeError,ValueError):return False


def read_development(source_root, *, relative=DEVELOPMENT):
    """Open only the exact pinned, development-only artifact after path checks.

    The source directory is user-supplied. No sibling source is listed or read.
    Hash mismatch fails before CSV parsing; an absent artifact is reported by
    the caller as BLOCKED. This application guard is not OS-level isolation.
    """
    if relative!=DEVELOPMENT:raise ValueError('Only the fixed development artifact is permitted')
    if Path(source_root).is_symlink():raise ValueError("Source root must not be a symlink")
    root=Path(source_root).resolve();path=root/relative
    if any((root/Path(*Path(relative).parts[:i])).is_symlink() for i in range(1,len(Path(relative).parts)+1)):
        raise ValueError('Symlink input prohibited')
    if not path.resolve().is_relative_to(root):raise ValueError('Input escapes authorized root')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=DEVELOPMENT_SHA256:raise ValueError('Development fingerprint mismatch')
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if tuple(reader.fieldnames or ())!=CSV_COLUMNS:raise ValueError('Unexpected development schema')
    return list(reader),reader.fieldnames


SOURCE_IDS = {'33100825','33101004','33101167','33100878','33101045','33101207',
              '33100879','33101046','33101208','33100881','33101048','33101210',
              '33100761','33101014','33101174','36100711','36100713'}


def audit_metadata(source_root, entry, *, raw_subdir='data_raw'):
    """Verify a fixed metadata-only artifact, never the corresponding data CSV.

    The existing W1 catalogue pins metadata bytes and table identity. This
    checks metadata provenance/definitions, not raw numerical completeness.
    Paths are reconstructed from an explicit ID allowlist rather than trusted
    from catalogue text. Category-member codes are not outcome observations.
    """
    table = entry['table_id']
    if table not in SOURCE_IDS:
        raise ValueError('Unknown metadata source ID')
    root = Path(source_root)
    if root.is_symlink():
        raise ValueError('Metadata root must not be a symlink')
    relative = Path(raw_subdir) / (table + '_MetaData.csv')
    path = _source_path(root, table + '_MetaData.csv', raw_subdir=raw_subdir)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Metadata path escapes root')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry['metadata_sha256']:
        raise ValueError('Metadata fingerprint mismatch')
    records = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    if len(records) < 2:
        raise ValueError('Metadata header missing')
    cube = dict(zip(records[0], records[1]))
    if cube.get('Cube Title') != entry['title']:
        raise ValueError('Metadata title disagrees with catalogue')
    dimensions = []
    in_dimensions = False
    for row in records:
        if row and row[0] == 'Dimension ID':
            in_dimensions = len(row) > 1 and row[1] == 'Dimension name'
            continue
        if in_dimensions and row and row[0].isdigit():
            if len(row) < 2:
                raise ValueError('Incomplete metadata dimension')
            dimensions.append(row[1])
    if not dimensions or '; '.join(dimensions) != entry['dimensions']:
        raise ValueError('Metadata dimensions disagree with catalogue')
    return {'status': 'PASSED', 'artifact_role': 'metadata_only',
            'table_id': table, 'sha256': entry['metadata_sha256'],
            'dimension_names': dimensions, 'raw_outcomes_read': False,
            'raw_data_key_status': 'BLOCKED: source response/unit/measure grain requires a reviewed data-schema contract'}


# Hardcoded access boundary: a changed manifest cannot authorize a 2026 source.
PRE2026_IDS = SOURCE_IDS - {'33101167','33101207','33101208','33101210','33101174'}


def _source_path(root, filename, *, raw_subdir='data_raw'):
    """Resolve one explicit source name without enumerating sibling files."""
    if raw_subdir not in ('data_raw','data/raw'):
        raise ValueError('Choose exactly data_raw or data/raw; no fallback search')
    if Path(filename).name!=filename:
        raise ValueError('Source filename must be a basename')
    root=Path(root)
    path=root/raw_subdir/filename
    components=[root/Path(*Path(raw_subdir).parts[:i]) for i in range(1,len(Path(raw_subdir).parts)+1)]
    if root.is_symlink() or any(x.is_symlink() for x in components) or path.is_symlink():
        raise ValueError('Symlink source prohibited')
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Source path escapes root')
    return path


def audit_source_rows(rows, columns, contract):
    """Stream source summaries at the full declared dimension/response grain.

    Retain column-token frequencies and SHA256 row/key fingerprints, not source
    records. Fingerprint-based duplicate counts are structural diagnostics, not
    survey sample sizes. No row values are exported in the returned summaries.
    """
    keys=contract['keys'];errors=[]
    if tuple(columns or ())!=tuple(contract['columns']) or len(set(columns))!=len(columns):
        raise ValueError('Unexpected or duplicate source headers')
    if not keys or not set(keys)<=set(columns):raise ValueError('Invalid source grain')
    counts={col:Counter() for col in columns};seen_keys=set();seen_rows=set()
    n=duplicate_keys=duplicates=blank_keys=bad_width=bad_year=quality_errors=0
    years=set();units=set();scalars=set()
    for row in rows:
        n+=1
        if set(row)!=set(columns) or any(row[c] is None for c in columns):
            bad_width+=1;continue
        # Preserve identifiers as text; never coerce or impute source cells.
        for col in columns:counts[col][row[col]]+=1
        def digest(values):
            return hashlib.sha256(json.dumps(values,ensure_ascii=False,separators=(',',':')).encode()).digest()
        key=digest([row[k] for k in keys]);full=digest([row[c] for c in columns])
        duplicate_keys+=key in seen_keys;duplicates+=full in seen_rows
        seen_keys.add(key);seen_rows.add(full)
        blank_keys+=any(not row[k].strip() for k in keys)
        year=row['REF_DATE'][:4];years.add(year)
        bad_year+=year not in contract['reference_years'] or not year.isdigit() or int(year)>2025
        units.add(row['UOM']);scalars.add(row['SCALAR_FACTOR'])
        if contract['family'] in ('actual','planned','reasons','changes'):
            q=row['STATUS'];value=row['VALUE'];numeric=False
            try:num=float(value);numeric=math.isfinite(num)
            except ValueError:pass
            if q not in ('','A','B','C','D','E','F','x','..','...'):quality_errors+=1
            if q in tuple('ABCDE') and not numeric:quality_errors+=1
            if q in ('F','x','..','...') and numeric:quality_errors+=1
            if numeric and (num<0 or num>100 or row['UOM']!='Percent'):quality_errors+=1
    for count,message in [(not n,'Empty source'),(bad_width,'Malformed source rows'),
                           (duplicate_keys,'Duplicate declared source keys'),(blank_keys,'Blank source keys'),
                           (bad_year,'Unexpected reference years'),(quality_errors,'Survey value/quality/unit inconsistency')]:
        if count:errors.append(message)
    summaries=[]
    for col,counter in counts.items():
        finite=nonfinite=text=zero=0
        for token,count in counter.items():
            if not token.strip() or token in SYMBOLS:continue
            try:
                number=float(token)
                if math.isfinite(number):finite+=count;zero+=(number==0)*count
                else:nonfinite+=count
            except ValueError:text+=count
        summaries.append({'column':col,'storage_type':'CSV text; identifiers preserved',
                         'finite_numeric_tokens_n':finite,'nonfinite_tokens_n':nonfinite,'text_tokens_n':text,
                         'blank_n':sum(v for k,v in counter.items() if not k.strip()),
                         'symbols':{symbol:counter[symbol] for symbol in SYMBOLS if symbol},'numeric_zero_n':zero})
    return {'status':'FAILED' if errors else 'PASSED_STRUCTURAL','errors':errors,'row_count':n,
            'column_count':len(columns),'grain':keys,'reference_years':sorted(years),
            'units':sorted(units),'scalar_factors':sorted(scalars),'duplicate_key_excess_rows':duplicate_keys,
            'exact_duplicate_excess_rows':duplicates,'blank_key_rows':blank_keys,'malformed_rows':bad_width,
            'survey_semantic_error_count':quality_errors,'columns':summaries,'source_rows_exported':False,
            'limits':'Structural/source-token audit; no population completeness, historical vintage, weights or independent acceptance certification'}


DEFAULT_SOURCE_CONTRACT = Path(__file__).resolve().parent/'config'/'data_audit_sources.json'
DEFAULT_AUDIT_OUTPUT = Path('outputs/tables/audit')


def source_registry(contract_path=DEFAULT_SOURCE_CONTRACT):
    """Return a new ID-keyed registry; configuration cannot expand raw access."""
    contracts=json.loads(Path(contract_path).read_text(encoding='utf-8'))['sources']
    ids=[c['table_id'] for c in contracts]
    if set(ids)!=SOURCE_IDS or len(ids)!=len(SOURCE_IDS):
        raise ValueError('Expected exactly 17 unique source contracts')
    for c in contracts:
        expected='pre2026_observations' if c['table_id'] in PRE2026_IDS else 'metadata_only'
        if c.get('access')!=expected:raise ValueError('Registry access role contradicts fixed boundary')
    return {c['table_id']:c for c in contracts}


def _validate_raw_contract(contract):
    """Reject protected requests before opening or hashing any observation file."""
    if contract['table_id'] not in PRE2026_IDS or contract.get('access')!='pre2026_observations':
        raise ValueError('Raw source access outside fixed pre-2026 allowlist')
    if not contract['reference_years'] or any(not y.isdigit() or int(y)>2025 for y in contract['reference_years']):
        raise ValueError('Protected or invalid year contract')


@contextmanager
def load_table(table_id, *, source_root, registry=None, raw_subdir='data/raw'):
    """Yield a verified CSV DictReader within a context manager.

    Use with load_table(...) as reader. Exhaust and validate it before using
    downstream results. Rows remain text and are never imputed. This public
    interface uses the same pinned loader as audit_source; it does not expose
    protected 2026 files. Luana can add label/scope diagnostics to the stream.
    """
    if table_id not in PRE2026_IDS:
        raise ValueError('Protected or unknown raw table request')
    registry=source_registry() if registry is None else registry
    contract=registry[table_id]
    if contract['table_id']!=table_id:raise ValueError('Registry key/ID mismatch')
    _validate_raw_contract(contract)
    path=_source_path(source_root,table_id+'.csv',raw_subdir=raw_subdir)
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=contract['csv_sha256']:
        raise ValueError('CSV fingerprint mismatch')
    # A matching pinned CSV is sufficient for the CSV-only team handoff.
    # Optional ZIP verification is a separate explicit audit_source operation.
    with io.StringIO(raw.decode('utf-8-sig')) as stream:
        reader=csv.DictReader(stream)
        if tuple(reader.fieldnames or ())!=tuple(contract['columns']):
            raise ValueError('Unexpected source schema')
        yield reader


def audit_source(source_root, contract, *, raw_subdir='data_raw', verify_archive=False):
    """Audit the pinned CSV; optionally verify its historical ZIP container.

    CSV-only mode retains mandatory CSV integrity and schema checks. It never
    searches for missing ZIPs or treats a supplied CSV as a different release.
    """
    import zipfile
    _validate_raw_contract(contract)
    table=contract['table_id']
    if verify_archive:
        zip_path=_source_path(source_root,table+'.zip',raw_subdir=raw_subdir)
        archive=zip_path.read_bytes()
        if hashlib.sha256(archive).hexdigest()!=contract['zip_sha256']:
            raise ValueError('Container fingerprint mismatch')
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            if hashlib.sha256(z.read(table+'.csv')).hexdigest()!=contract['csv_sha256']:
                raise ValueError('Archived CSV member fingerprint mismatch')
    with load_table(table,source_root=source_root,registry={table:contract},raw_subdir=raw_subdir) as reader:
        result=audit_source_rows(reader,reader.fieldnames,contract)
    result.update(csv_sha256=contract['csv_sha256'],zip_sha256=contract['zip_sha256'],
                  archive_checked_this_run=verify_archive,
                  historical_hash_artifact='ZIP container, not CSV member')
    return result


def audit_source_contracts(source_root, contracts, *, raw_subdir='data_raw', verify_archive=False):
    """Return explicit per-table scope; never load protected raw tables."""
    results=[]
    ids=[c['table_id'] for c in contracts]
    if set(ids)!=SOURCE_IDS or len(ids)!=len(SOURCE_IDS):raise ValueError('Expected exactly 17 unique source contracts')
    for c in contracts:
        result={'table_id':c['table_id'],'family':c['family'],'status':'BLOCKED',
                'reason':'Protected source: approved custodian-produced coverage export required'}
        if c['table_id'] in PRE2026_IDS:
            if source_root is None:result['reason']='Source root not supplied'
            else:
                try:result.update(audit_source(source_root,c,raw_subdir=raw_subdir,verify_archive=verify_archive));result.pop('reason',None)
                except FileNotFoundError:result['reason']='Fixed source artifact missing'
                except (ValueError,KeyError,UnicodeError,csv.Error):
                    result.update(status='FAILED',reason='Source integrity/schema rejected; no source rows disclosed')
        results.append(result)
    return results


def write_csv(path, rows, fields):
    """Write deterministic UTF-8 summaries with a declared stable schema."""
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows(rows)


def run_data_audit(*, source_root=None, catalogue, output_root=DEFAULT_AUDIT_OUTPUT, source_contracts=None, raw_subdir='data/raw', verify_archive=False):
    """Return status/exit code and write summary-only inventory; never clean data."""
    output=Path(output_root);output.mkdir(parents=True,exist_ok=True)
    with Path(catalogue).open(encoding='utf-8-sig') as f:
        reader=csv.DictReader(f)
        if not {'table_id','family','year','quarter','source_url','denominator'}<=set(reader.fieldnames or []):
            raise ValueError('Invalid existing source catalogue schema')
        catalogue_rows=list(reader)
    ids = [row['table_id'] for row in catalogue_rows]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate source IDs in catalogue')
    inventory=[]
    metadata_results=[]
    for row in catalogue_rows:
        metadata={'status':'BLOCKED','table_id':row['table_id'], 'reason':'Metadata root not supplied'}
        if source_root is not None:
            try:
                metadata=audit_metadata(source_root,row,raw_subdir=raw_subdir)
            except FileNotFoundError:
                metadata={'status':'BLOCKED','table_id':row['table_id'],'reason':'Fixed metadata artifact unavailable'}
            except (ValueError,KeyError,UnicodeError,csv.Error):
                metadata={'status':'FAILED','table_id':row['table_id'],'reason':'Metadata integrity/definition rejected'}
        metadata_results.append(metadata)
        inventory.append({'dataset_id':row['table_id'],'family':row['family'],'period':row['year']+' '+row['quarter'],
                          'role':'source_measure_definition','grain':'Source-specific response/dimension grain; not certified by this audit',
                          'status':'EVIDENCE_ONLY','metadata_status':metadata['status'],'raw_audit_status':'BLOCKED', 'raw_dataset_audited':False,'row_count':'','column_count':'',
                          'provenance':row['source_url'],'limitation':'Metadata check is separate; raw data schema/keys/missingness require safe source-specific evidence'})
    audit={'status':'BLOCKED','reason':'Authorized development artifact not provided; other raw dataset audits unavailable or outside safe scope'}
    if source_root is not None:
        try:
            rows,columns=read_development(source_root)
            audit=audit_records(rows,columns,development=True)
        except FileNotFoundError:audit={'status':'BLOCKED','reason':'Required development artifact missing'}
        except (ValueError,UnicodeError,csv.Error):audit={'status':'FAILED','reason':'Development input integrity/schema rejected; no source rows disclosed'}
    inventory.append({'dataset_id':'development_2024_2025','family':'actual_transition','period':'2024 -> 2025',
                      'role':'development_audit','grain':'GEO x NAICS x predictor_year x target_year','status':audit['status'],
                      'metadata_status':'NOT_APPLICABLE','raw_audit_status':'NOT_APPLICABLE','raw_dataset_audited':False,'row_count':audit.get('row_count',''),'column_count':audit.get('column_count',''),
                      'provenance':'Existing W2 approved schema and frozen development SHA256',
                      'limitation':'Derived development export only; not original-source reproduction or coverage across other populations'})
    source_results=audit_source_contracts(source_root,source_contracts,raw_subdir=raw_subdir,verify_archive=verify_archive) if source_contracts is not None else []
    for item in inventory:
        match=next((x for x in source_results if x['table_id']==item['dataset_id']),None)
        if match is not None:
            item['raw_audit_status']=match['status']
            if match['status']=='PASSED_STRUCTURAL':
                item.update(status='PROVISIONAL_STRUCTURAL',raw_dataset_audited=True,row_count=match['row_count'],column_count=match['column_count'],grain=' x '.join(match['grain']),limitation=match['limits'])
    status='FAILED' if any(x['status']=='FAILED' for x in source_results) or audit['status']=='FAILED' or any(x['status']=='FAILED' for x in metadata_results) else 'INCOMPLETE'
    report={'status':status,'exit_code':1 if status=='FAILED' else 2,'development':audit,
            'source_catalogue_entries':len(catalogue_rows),'metadata_artifacts':metadata_results,'source_audits':source_results,'raw_sources_audited':sum(x['status']=='PASSED_STRUCTURAL' for x in source_results),
            'held_out_outcomes_accessed':False,'models_fitted':False,'independent_acceptance':False,
            'scope':'Pinned development, metadata and optional pre-2026 source audit; protected sources and independent acceptance remain incomplete',
            'module_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    write_csv(output/'dataset_inventory.csv',inventory,list(inventory[0]))
    (output/'audit_summary.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path)
    parser.add_argument('--catalogue',type=Path,default=Path('docs/US-04_source_measurement_catalogue.csv'))
    parser.add_argument('--output-root',type=Path,default=DEFAULT_AUDIT_OUTPUT)
    parser.add_argument('--raw-subdir',choices=('data_raw','data/raw'),default='data/raw')
    parser.add_argument('--verify-archive',action='store_true',help='Require pinned original ZIP containers in the chosen raw directory')
    parser.add_argument('--source-contract',type=Path,default=DEFAULT_SOURCE_CONTRACT,help='Explicit reviewed source contract; protected raw sources remain blocked')
    args=parser.parse_args()
    contracts=list(source_registry(args.source_contract).values())
    report=run_data_audit(source_root=args.source_root,catalogue=args.catalogue,output_root=args.output_root,source_contracts=contracts,raw_subdir=args.raw_subdir,verify_archive=args.verify_archive)
    print(json.dumps({'status':report['status'],'development':report['development']['status'],'exit_code':report['exit_code']}))
    return report['exit_code']

if __name__=='__main__':raise SystemExit(main())
