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
import re
import unicodedata
from collections import Counter, defaultdict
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


def normalize_label(value):
    """Normalize Unicode and whitespace for comparison only; retain source text."""
    return ' '.join(unicodedata.normalize('NFC', value).split())


def read_member_definitions(source_root, contract, *, raw_subdir='data/raw'):
    """Read pinned definitions, including protected-year metadata, never outcomes."""
    table=contract['table_id']
    if table not in SOURCE_IDS:
        raise ValueError('Unknown metadata source')
    path=_source_path(source_root,table+'_MetaData.csv',raw_subdir=raw_subdir)
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=contract['metadata_sha256']:
        raise ValueError('Metadata fingerprint mismatch')
    records=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    if len(records)<2 or dict(zip(records[0],records[1])).get('Product Id')!=table:
        raise ValueError('Metadata table identity mismatch')
    dimensions={};members=defaultdict(dict);section=''
    for row in records[2:]:
        if not row:continue
        if row[0]=='Dimension ID':
            if len(row)>1 and row[1]=='Dimension name':section='dimensions'
            elif len(row)>3 and row[3]=='Member ID':section='members'
            else:section=''
            continue
        if not row[0].isdigit():section='';continue
        if section=='dimensions':
            if len(row)<2 or row[0] in dimensions:raise ValueError('Invalid metadata dimension')
            dimensions[row[0]]=row[1]
        elif section=='members':
            if len(row)<5 or not row[3] or row[3] in members[row[0]]:
                raise ValueError('Invalid or duplicate metadata member')
            members[row[0]][row[3]]={'member_id':row[3],'name':row[1],
                'classification_code':row[2],'parent_id':row[4]}
    ordered=sorted(dimensions,key=int)
    if [dimensions[d] for d in ordered]!=contract['dimensions']:
        raise ValueError('Metadata dimensions disagree with the shared contract')
    if any(not members[d] for d in ordered) or set(members)!=set(dimensions):
        raise ValueError('Metadata member dimensions incomplete')
    for d in ordered:
        for m in members[d].values():_parent_context(m,members[d])
    return {'table_id':table,'family':contract['family'],'dimensions':dimensions,
            'members':dict(members),'metadata_sha256':contract['metadata_sha256']}


def _parent_context(member, members):
    """Use ancestor labels to disambiguate repeated names, never global IDs."""
    path=[];seen={member['member_id']};parent=member['parent_id']
    while parent:
        if parent in seen or parent not in members:raise ValueError('Invalid metadata hierarchy')
        seen.add(parent);item=members[parent]
        path.append(normalize_label(item['name']));parent=item['parent_id']
    return tuple(reversed(path))


def compare_member_definitions(left, right, dimension):
    """Return auditable correspondences; wording candidates require human review.

    Match unique classification codes first, then unique names within ancestor
    context. Unmatched same-ID pairs are review candidates when classification
    codes do not conflict; an unconfirmed parent relationship is flagged as a
    separate correspondence review rather than assumed equivalent.
    This prevents insertion-induced ID shifts being called wording changes.
    """
    a=left['members'][dimension];b=right['members'][dimension]
    remaining_a=set(a);remaining_b=set(b);pairs=[]

    def match_unique(key, method):
        index_a=defaultdict(list);index_b=defaultdict(list)
        for k in remaining_a:
            value=key(a[k],a)
            if value is not None:index_a[value].append(k)
        for k in remaining_b:
            value=key(b[k],b)
            if value is not None:index_b[value].append(k)
        for value in sorted(index_a.keys() & index_b.keys(),key=repr):
            if len(index_a[value])==len(index_b[value])==1:
                x,y=index_a[value][0],index_b[value][0]
                pairs.append((x,y,method));remaining_a.remove(x);remaining_b.remove(y)

    match_unique(lambda m,ms:m['classification_code'] or None,'unique_classification_code')
    match_unique(lambda m,ms:(normalize_label(m['name']),_parent_context(m,ms)),
                 'unique_name_and_parent_context')
    # Parents generally precede descendants. Iterate to a fixed point so a
    # parent wording candidate can support (not certify) child candidates.
    changed=True
    while changed:
        changed=False;mapping={x:y for x,y,_ in pairs}
        for key in sorted(remaining_a & remaining_b,key=lambda x:(len(_parent_context(a[x],a)),int(x))):
            x,y=a[key],b[key]
            codes_ok=(not x['classification_code'] and not y['classification_code']) or (
                bool(x['classification_code']) and x['classification_code']==y['classification_code'])
            parents_ok=(not x['parent_id'] and not y['parent_id']) or (
                x['parent_id'] in mapping and mapping[x['parent_id']]==y['parent_id'])
            # Repeated identical labels are not resolved using IDs alone.
            names_unique=all(sum(normalize_label(z['name'])==normalize_label(m['name'])
                and _parent_context(z,ms)==_parent_context(m,ms) for z in ms.values())==1
                for m,ms in ((x,a),(y,b)))
            if codes_ok and names_unique:
                pairs.append((key,key,'same_id_wording_candidate' if parents_ok
                              else 'same_id_hierarchy_candidate'))
                remaining_a.remove(key);remaining_b.remove(key);changed=True
    pairs.extend((x,None,'unmatched_definition') for x in sorted(remaining_a,key=int))
    pairs.extend((None,y,'unmatched_definition') for y in sorted(remaining_b,key=int))
    result=[]
    for x,y,method in pairs:
        p=a[x] if x is not None else {};q=b[y] if y is not None else {}
        if x is None:kind='category_added';review='REQUIRES_REVIEW'
        elif y is None:kind='category_removed';review='REQUIRES_REVIEW'
        elif method=='same_id_hierarchy_candidate':
            kind='correspondence_review_required';review='REQUIRES_REVIEW'
        elif normalize_label(p['name'])!=normalize_label(q['name']):
            kind='wording_change_candidate';review='REQUIRES_REVIEW'
        elif x!=y:kind='member_id_changed';review='STRUCTURAL_MATCH'
        elif p['name']!=q['name']:kind='formatting_only';review='STRUCTURAL_MATCH'
        else:kind='unchanged';review='STRUCTURAL_MATCH'
        result.append({'family':left['family'],'left_table':left['table_id'],
            'right_table':right['table_id'],'dimension_id':dimension,
            'left_dimension':left['dimensions'][dimension],'right_dimension':right['dimensions'][dimension],
            'left_member_id':x or '','right_member_id':y or '',
            'left_label':p.get('name',''),'right_label':q.get('name',''),
            'left_classification_code':p.get('classification_code',''),
            'right_classification_code':q.get('classification_code',''),
            'left_parent_id':p.get('parent_id',''),'right_parent_id':q.get('parent_id',''),
            'hierarchy_review_required':method=='same_id_hierarchy_candidate',
            'member_id_changed':bool(x is not None and y is not None and x!=y),
            'formatting_changed':bool(x is not None and y is not None and p['name']!=q['name']
                and normalize_label(p['name'])==normalize_label(q['name'])),
            'change_type':kind,'matching_method':method,'review_status':review,
            'evidence_source':'metadata_definition',
            'interpretation':'Definition correspondence only; no automatic harmonization or population equivalence'})
    return sorted(result,key=lambda r:(int(r['left_member_id'] or 10**9),int(r['right_member_id'] or 10**9)))


def _scope_classification(family, year, geography, characteristic, response, yes_ids):
    period='in_study_period' if year in ('2024','2025') else 'outside_study_period'
    geo=('in_scope' if normalize_label(geography['name']) in GEOGRAPHIES else
         'combined_geography_review' if normalize_label(geography['name'])=='Northwest Territories including Nunavut'
         else 'outside_scope')
    survey=family in ('actual','planned','reasons','changes')
    if survey:
        code=characteristic['classification_code'].strip('[]')
        industry='in_scope' if code in INDUSTRIES else 'outside_industry_scope'
        response_role=('overall_yes' if response['member_id'] in yes_ids else 'other_response') if family in ('actual','planned') else 'conditional_profile_category'
    else:industry='mapping_pending';response_role='context_dimension'
    if period=='outside_study_period':status='outside_scope';reason='reference_year_outside_2024_2025'
    elif geo=='combined_geography_review':status='needs_review';reason='combined_NWT_and_Nunavut_geography'
    elif geo=='outside_scope':status='outside_scope';reason='geography_outside_13_PT'
    elif not survey:status='mapping_pending';reason='context_industry_mapping_and_grain_reserved_for_Week_2'
    elif industry!='in_scope':status='outside_scope';reason='not_one_of_16_CSBC_industries'
    elif response_role=='other_response':status='outside_scope';reason='not_the_overall_yes_adoption_measure'
    else:status='in_scope';reason='conditional_population_preserved' if family in ('reasons','changes') else 'overall_adoption_rate'
    return period,geo,industry,response_role,status,reason


def summarize_source_scope(rows, columns, contract, metadata):
    """Count source rows and member presence without exporting observed values."""
    if tuple(columns)!=tuple(contract['columns']):raise ValueError('Scope input schema mismatch')
    dims=sorted(metadata['dimensions'],key=int)
    if len(dims)!=3:raise ValueError('Expected reviewed three-dimensional sources')
    members=metadata['members'];family=contract['family']
    yes_ids=set()
    if family in ('actual','planned'):
        yes_ids={k for k,m in members[dims[2]].items()
                 if normalize_label(m['name']).startswith('Yes, business '+('used' if family=='actual' else 'plans to use'))}
        if len(yes_ids)!=1:raise ValueError('Overall Yes category is ambiguous')
    counts=Counter();presence={d:Counter() for d in dims};n=0
    for row in rows:
        if set(row)!=set(columns) or any(row[c] is None for c in columns):raise ValueError('Malformed scope record')
        year=row['REF_DATE'][:4]
        if year not in contract['reference_years'] or int(year)>2025:raise ValueError('Unexpected/protected scope year')
        coordinate=row['COORDINATE'].split('.')
        if len(coordinate)!=len(dims):raise ValueError('Unexpected source coordinate width')
        selected=[]
        for dim,member_id in zip(dims,coordinate):
            if member_id not in members[dim]:raise ValueError('Coordinate member absent from same-table metadata')
            m=members[dim][member_id]
            column='GEO' if dim==dims[0] else metadata['dimensions'][dim]
            candidates={normalize_label(m['name'])}
            if m['classification_code']:candidates.add(normalize_label(m['name']+' '+m['classification_code']))
            if normalize_label(row[column]) not in candidates:raise ValueError('Same-table coordinate/label mismatch')
            presence[dim][member_id]+=1;selected.append(m)
        key=(year,)+_scope_classification(family,year,*selected,yes_ids)
        counts[key]+=1;n+=1
    summaries=[]
    for key,count in sorted(counts.items()):
        year,period,geo,industry,response,status,reason=key
        summaries.append({'table_id':contract['table_id'],'family':family,'year':year,
            'period_status':period,'geography_status':geo,'industry_status':industry,
            'response_role':response,'scope_status':status,'reason':reason,'row_count':count,
            'evidence_source':'observations_pre2026','raw_status':'ASSESSED',
            'interpretation':'Source-row counts, not businesses, valid estimates or population coverage'})
    if sum(r['row_count'] for r in summaries)!=n:raise ValueError('Scope counts do not reconcile')
    return summaries,presence,n


def _comparison_pairs(contracts):
    groups=defaultdict(list)
    for c in contracts:
        if len(c['reference_years'])==1:groups[c['family']].append((c['reference_years'][0],c['table_id']))
    for family,group in sorted(groups.items()):
        ordered=sorted(group)
        for (_,left),(_,right) in zip(ordered,ordered[1:]):yield family,left,right


def compare_source_headers(left, right, observed):
    """Compare declared corresponding fields; distinguish observed from contract evidence."""
    full_schema='columns' in left and 'columns' in right
    left_fields=left['columns'] if full_schema else left['dimensions']
    right_fields=right['columns'] if full_schema else right['dimensions']
    if len(left_fields)!=len(right_fields):raise ValueError('Review changed header count before pairing')
    result=[]
    for position,(a,b) in enumerate(zip(left_fields,right_fields),1):
        kind='unchanged' if a==b else 'formatting_only' if normalize_label(a)==normalize_label(b) else 'wording_change_candidate'
        result.append({'family':left['family'],'left_table':left['table_id'],'right_table':right['table_id'],
            'column_position':position,'position_basis':'CSV_columns' if full_schema else 'metadata_dimensions',
            'left_header':a,'right_header':b,'change_type':kind,
            'review_status':'REQUIRES_REVIEW' if kind=='wording_change_candidate' else 'STRUCTURAL_MATCH',
            'evidence_source':('observed_headers' if left['table_id'] in observed and right['table_id'] in observed
                               else 'declared_schema_contracts') if full_schema else 'metadata_dimension_names',
            'left_header_observed':full_schema and left['table_id'] in observed,
            'right_header_observed':full_schema and right['table_id'] in observed})
    return result


def run_audit_diagnostics(source_root, contracts, *, output_root, raw_subdir='data/raw', source_results):
    """Extend the shared audit with definitions, presence and family-specific scope.

    Raw access remains exactly the original pre-2026 allowlist. The diagnostic
    pass requires a passed structural audit and reuses load_table's pinned read.
    It retains only category labels/member counts, never observation records.
    """
    registry={c['table_id']:c for c in contracts}
    if len(contracts)!=17 or set(registry)!=SOURCE_IDS:raise ValueError('Diagnostics require the full shared registry')
    audits={r['table_id']:r for r in source_results};definitions={};presence={}
    scope=[];sources=[];observed=set();errors=[]
    for table,c in sorted(registry.items()):
        result={'table_id':table,'family':c['family'],'metadata_status':'BLOCKED',
                'observation_status':'BLOCKED','observed_row_count':'','presence_assessed':False}
        if source_root is not None:
            try:
                definitions[table]=read_member_definitions(source_root,c,raw_subdir=raw_subdir)
                result['metadata_status']='PASSED'
            except FileNotFoundError:pass
            except (ValueError,KeyError,UnicodeError,csv.Error):
                result['metadata_status']='FAILED';errors.append(table+': metadata definitions rejected')
        if table in PRE2026_IDS and table in definitions and audits.get(table,{}).get('status')=='PASSED_STRUCTURAL':
            try:
                with load_table(table,source_root=source_root,registry=registry,raw_subdir=raw_subdir) as reader:
                    rows,seen,total=summarize_source_scope(reader,reader.fieldnames,c,definitions[table])
                if total!=audits[table]['row_count']:raise ValueError('Source audit and scope totals differ')
                scope.extend(rows);presence[table]=seen;observed.add(table)
                result.update(observation_status='ASSESSED',observed_row_count=total,presence_assessed=True)
            except (ValueError,KeyError,UnicodeError,csv.Error,FileNotFoundError):
                result['observation_status']='FAILED';errors.append(table+': scope/presence rejected')
        if result['observation_status']!='ASSESSED':
            scope.append({'table_id':table,'family':c['family'],'year':','.join(c['reference_years']),
                'period_status':'not_assessed','geography_status':'not_assessed','industry_status':'not_assessed',
                'response_role':'not_assessed','scope_status':'not_assessed','reason':'protected_source' if table not in PRE2026_IDS else 'verified_observations_unavailable',
                'row_count':'','evidence_source':'metadata_only' if table in definitions else 'none',
                'raw_status':result['observation_status'],'interpretation':'Blank counts are unknown, not zero'})
        sources.append(result)
    drift=[];headers=[]
    for _,left,right in _comparison_pairs(contracts):
        if left in definitions and right in definitions:
            a,b=definitions[left],definitions[right]
            if set(a['dimensions'])!=set(b['dimensions']):
                errors.append(left+'/'+right+': dimension structure needs review');continue
            for dim in sorted(a['dimensions'],key=int):
                drift.extend(compare_member_definitions(a,b,dim))
            headers.extend(compare_source_headers(registry[left],registry[right],observed))
    member_presence=[]
    for table,metadata in sorted(definitions.items()):
        for dim,items in sorted(metadata['members'].items(),key=lambda x:int(x[0])):
            for key,m in sorted(items.items(),key=lambda x:int(x[0])):
                assessed=table in presence;count=presence.get(table,{}).get(dim,{}).get(key,0)
                member_presence.append({'table_id':table,'family':metadata['family'],'dimension_id':dim,
                    'dimension_name':metadata['dimensions'][dim],'member_id':key,'member_label':m['name'],
                    'classification_code':m['classification_code'],'definition_status':'defined_in_metadata',
                    'presence_status':('observed' if count else 'not_observed') if assessed else 'not_assessed',
                    'row_occurrences':count if assessed else '',
                    'evidence_source':'metadata_and_observations' if assessed else 'metadata_only'})
    output=Path(output_root);output.mkdir(parents=True,exist_ok=True)
    products={'label_drift.csv':drift,'header_drift.csv':headers,
              'metadata_member_presence.csv':member_presence,'analytical_scope_summary.csv':scope}
    paths=[]
    for name,records in products.items():
        if records:write_csv(output/name,records,list(records[0]));paths.append(name)
        elif (output/name).exists():
            # Remove only this diagnostic's owned stale export when its current
            # input evidence is unavailable; never leave an older result visible.
            (output/name).unlink()
    complete=len(definitions)==17 and len(observed)==12
    return {'status':'FAILED' if errors else 'COMPLETED_PERMITTED_SCOPE' if complete else 'INCOMPLETE',
        'sources':sources,'errors':errors,'metadata_sources_checked':len(definitions),
        'observation_sources_assessed':len(observed),'protected_observation_sources_assessed':0,
        'label_change_counts':dict(sorted(Counter(r['change_type'] for r in drift).items())),
        'wording_candidates_require_semantic_review':True,'source_rows_exported':False,
        'outputs':paths,'output_sha256':{name:hashlib.sha256((output/name).read_bytes()).hexdigest() for name in paths},
        'limitations':['Within-table coordinates are validated against their own metadata; IDs are not global keys.',
            'Matching labels/IDs does not certify questionnaire or population invariance.',
            'Context industry/grain mapping is reserved for Week 2; protected raw sources remain blocked.',
            'Presence in a file is distinct from numeric availability, quality and sampling coverage.']}


def run_data_audit(*, source_root=None, catalogue, output_root=DEFAULT_AUDIT_OUTPUT, source_contracts=None, raw_subdir='data/raw', verify_archive=False, include_diagnostics=False):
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
    if include_diagnostics and source_contracts is None:
        source_contracts=list(source_registry().values())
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
    if include_diagnostics:
        report['diagnostics']=run_audit_diagnostics(source_root, source_contracts,
            output_root=output, raw_subdir=raw_subdir, source_results=source_results)
        if report['diagnostics']['status']=='FAILED':
            report.update(status='FAILED',exit_code=1)
        by_id={r['table_id']:r for r in report['diagnostics']['sources']}
        for item in inventory:
            result=by_id.get(item['dataset_id'],{})
            item['metadata_definition_status']=result.get('metadata_status','NOT_APPLICABLE')
            item['scope_diagnostic_status']=result.get('observation_status','NOT_APPLICABLE')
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
    parser.add_argument('--include-diagnostics',action='store_true',help='Add metadata label/header comparisons, member presence and analytical scope summaries')
    parser.add_argument('--source-contract',type=Path,default=DEFAULT_SOURCE_CONTRACT,help='Explicit reviewed source contract; protected raw sources remain blocked')
    args=parser.parse_args()
    contracts=list(source_registry(args.source_contract).values())
    report=run_data_audit(source_root=args.source_root,catalogue=args.catalogue,output_root=args.output_root,source_contracts=contracts,raw_subdir=args.raw_subdir,verify_archive=args.verify_archive,include_diagnostics=args.include_diagnostics)
    print(json.dumps({'status':report['status'],'development':report['development']['status'],'exit_code':report['exit_code']}))
    return report['exit_code']

if __name__=='__main__':raise SystemExit(main())
