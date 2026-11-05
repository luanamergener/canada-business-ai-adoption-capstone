"""Explicit pre-2026 audit-loader adapter and provisional panel bundle writer.

No scientific mappings or source status conversions are selected by default.
This module supplies mechanisms; approval and source-specific configuration are
separate requirements. It is not an OS isolation or training boundary.
"""
from pathlib import Path
import hashlib
import json
import math
import platform
import re
import sys
import shutil
import tempfile
import pandas as pd
if __package__:
    from .data_preprocessing import STATE_COLUMNS, validate_state_panel
else:
    from data_preprocessing import STATE_COLUMNS, validate_state_panel

# Narrow source identity boundary; no 2026 observation source is callable here.
SOURCES = {2024: '33100825', 2025: '33101004'}


def load_development_rows(year, *, audit, source_root, registry):
    """Request one pinned source through the supplied reviewed audit module.

    Registry controls remain the audit loader's responsibility. Check identity,
    period and access before calling it; do not scan the source directory.
    """
    if type(year) is not int or year not in SOURCES:
        raise ValueError('Only 2024/2025 Q2 actual-use source requests permitted')
    table = SOURCES[year]
    contract = registry.get(table, {})
    if contract.get('family') != 'actual' or contract.get('reference_years') != [str(year)] or contract.get('access') != 'pre2026_observations':
        raise ValueError('Registry identity/period/access mismatch')
    if not isinstance(contract.get('csv_sha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', contract['csv_sha256']):
        raise ValueError('Pinned source fingerprint required')
    with audit.load_table(table, source_root=source_root, registry=registry, raw_subdir='data/raw') as reader:
        return list(reader)


def adapt_source_rows(rows, *, year, source_table, source_sha256, population_id,
                      columns, geography_mapping, industry_mapping, response_filter,
                      state_for_token, numeric_quality, expected_unit, expected_scalar):
    """Adapt explicitly scoped source rows, returning panel plus keyed lineage.

    columns maps canonical roles to raw column names. response_filter is an
    exact field/value pair selecting the agreed actual-use response. Token
    rules map (original VALUE, STATUS) to (state, canonical quality). Numerical
    strings use only explicitly supplied numeric quality codes; source tokens
    such as rounded zero require a separately reviewed extension, not coercion.
    Structurally absent grid expansion is deliberately not implemented.
    """
    if type(year) is not int or SOURCES.get(year) != source_table:
        raise ValueError('Unsupported source period/identity')
    required = {'year','geography','industry','value','quality','unit','scalar','coordinate','dguid'}
    if set(columns) != required or len(set(columns.values())) != len(columns):
        raise ValueError('Exact source-column role mapping required')
    if not isinstance(population_id, str) or not population_id.strip() or not isinstance(source_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', source_sha256) or not response_filter or not numeric_quality:
        raise ValueError('Explicit source/population/response/numeric rules required')
    if not isinstance(response_filter, (tuple,list)) or len(response_filter) != 2 or any(not isinstance(x,str) or not x for x in response_filter):
        raise ValueError('Explicit two-string response filter required')
    for mapping in (geography_mapping,industry_mapping):
        if not isinstance(mapping,dict) or not mapping or any(not isinstance(k,str) or not k.strip() or not isinstance(v,str) or not v.strip() for k,v in mapping.items()):
            raise ValueError('Nonblank source-to-canonical string mappings required')
    for token_key, state_rule in state_for_token.items():
        if not isinstance(token_key,tuple) or len(token_key)!=2 or any(not isinstance(x,str) for x in token_key) or not isinstance(state_rule,(tuple,list)) or len(state_rule)!=2 or any(not isinstance(x,str) for x in state_rule):
            raise ValueError('Malformed token/state mapping')
    response_column, response_value = response_filter
    panel, lineage = [], []
    for row in rows:
        if response_column not in row or not set(columns.values()) <= set(row):
            raise ValueError('Source row lacks contracted fields')
        # Period checks precede estimate parsing, including rows outside response.
        if row[columns['year']] != str(year):
            raise ValueError('Unexpected source reference period')
        if row[response_column] != response_value:
            continue
        geo, ind = row[columns['geography']], row[columns['industry']]
        if geo not in geography_mapping or ind not in industry_mapping:
            raise ValueError('Unmapped in-response source identifier')
        if row[columns['unit']] != expected_unit or row[columns['scalar']] != expected_scalar:
            raise ValueError('Source unit/scalar mismatch')
        token, status = row[columns['value']], row[columns['quality']]
        if not isinstance(token, str) or not isinstance(status, str):
            raise ValueError('Original source tokens must remain strings')
        if (token, status) in state_for_token:
            state, quality = state_for_token[token, status]
            if state == 'numeric' or state == 'structurally_absent':
                raise ValueError('Token rules cannot invent numerical or absent source rows')
            value = None
        else:
            if status not in numeric_quality:
                raise ValueError('Unapproved source token/status combination')
            try:
                value = float(token)
            except (ValueError, TypeError):
                raise ValueError('Unapproved source value token') from None
            if not math.isfinite(value) or not 0 <= value <= 100:
                raise ValueError('Source estimate outside percentage range')
            state, quality = 'numeric', status
        key = dict(GEO=geography_mapping[geo], NAICS=industry_mapping[ind], Year=year)
        panel.append(dict(**key, actual_use_pct=value, actual_quality=quality,
                          actual_value_state=state, source_row_present=True))
        lineage.append(dict(**key, source_table_id=source_table,
            source_coordinate=row[columns['coordinate']], source_dguid=row[columns['dguid']],
            original_geography=geo, original_industry=ind, original_status=status,
            original_nonnumeric_symbol=token if state != 'numeric' else '',
            source_sha256=source_sha256, source_population_id=population_id,
            source_unit=expected_unit, source_scalar=expected_scalar))
    frame = pd.DataFrame(panel, columns=STATE_COLUMNS)
    if frame.empty or frame.duplicated(['GEO','NAICS','Year']).any():
        raise ValueError('Empty adapted panel or duplicate mapped keys')
    return frame, pd.DataFrame(lineage)


def validate_lineage_consistency(panel, lineage, contract):
    """Compare source lineage with keyed panel rows under an explicit contract.

    No default DGUID/unit/population assumptions are imposed on generic data.
    Current Q2 builds pass their reviewed contract explicitly; synthetic callers
    must likewise declare their fictional source semantics. No source IO occurs.
    """
    required = {'dguid_by_geography','unit','scalar','sources_by_year','nonnumeric_symbols_by_state'}
    if not isinstance(contract,dict) or set(contract) != required:
        raise ValueError('Explicit complete lineage consistency contract required')
    if not isinstance(contract['dguid_by_geography'],dict) or not isinstance(contract['sources_by_year'],dict):
        raise ValueError('Lineage contract mappings required')
    keys = ['GEO','NAICS','Year']
    linked = panel.merge(lineage,on=keys,how='inner',validate='one_to_one')
    if len(linked)!=len(panel) or len(linked)!=len(lineage):
        raise ValueError('Lineage consistency requires exactly matching keys')
    for row in linked.to_dict('records'):
        if row['original_status']!=row['actual_quality']:
            raise ValueError('Lineage status contradicts linked panel quality')
        if row['source_dguid']!=contract['dguid_by_geography'].get(row['GEO']):
            raise ValueError('Lineage DGUID contradicts canonical geography contract')
        if row['source_unit']!=contract['unit'] or row['source_scalar']!=contract['scalar']:
            raise ValueError('Lineage unit/scalar contradicts declared rate contract')
        source=contract['sources_by_year'].get(str(row['Year']))
        if not isinstance(source,dict) or set(source)!={'table_id','sha256','population'}:
            raise ValueError('Explicit source identity/fingerprint/population contract required')
        if (row['source_table_id'],row['source_sha256'],row['source_population_id'])!=(source['table_id'],source['sha256'],source['population']):
            raise ValueError('Lineage source identity/fingerprint/population mismatch')
        symbol=row['original_nonnumeric_symbol']
        if row['actual_value_state']=='numeric':
            if symbol!='':raise ValueError('Numeric panel row contains nonnumeric lineage symbol')
        elif symbol not in contract['nonnumeric_symbols_by_state'].get(row['actual_value_state'],[]):
            raise ValueError('Lineage symbol contradicts declared nonnumeric state contract')
    return True


def write_provisional_bundle(panel, lineage, *, destination, validation_options,
                             retained_quality, provenance, lineage_contract):
    """Publish a new local directory only after complete validation and hashing.

    Never overwrite a prior bundle or the accepted cleaned-dataset path. Rename
    from a sibling stage is one directory operation; no success marker is left
    at the destination after a pre-rename failure. Filesystem race/security
    isolation is not provided by this workflow safeguard.
    """
    if __package__:
        from .data_validation import validate_state_sample
    else:
        from data_validation import validate_state_sample
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink() or any(p.is_symlink() for p in destination.parents):
        raise ValueError('New nonsymlink destination required')
    if 'processed' in destination.parts or destination.name == 'cleaned_analytical_dataset.csv':
        raise ValueError('Accepted dataset location prohibited for provisional bundle')
    checked = validate_state_panel(panel, **validation_options)
    keys = ['GEO','NAICS','Year']
    required_lineage = set(keys+['source_table_id','source_coordinate','source_dguid',
        'original_geography','original_industry','original_status','original_nonnumeric_symbol',
        'source_sha256','source_population_id','source_unit','source_scalar'])
    if lineage.columns.duplicated().any() or set(lineage.columns) != required_lineage or lineage.duplicated(keys).any():
        raise ValueError('Unique keyed lineage required')
    if not set(lineage.columns) <= set(keys+['source_table_id','source_coordinate','source_dguid',
        'original_geography','original_industry','original_status','original_nonnumeric_symbol',
        'source_sha256','source_population_id','source_unit','source_scalar']):
        raise ValueError('Unexpected lineage columns prohibited')
    if set(map(tuple,checked[keys].to_numpy())) != set(map(tuple,lineage[keys].to_numpy())):
        raise ValueError('Lineage keys must exactly match panel keys')
    for row in lineage.to_dict('records'):
        if type(row['Year']) is not int or SOURCES.get(row['Year']) != row['source_table_id']:
            raise ValueError('Lineage source identity/year mismatch')
        if any(not isinstance(row[k],str) for k in required_lineage-set(['Year'])):
            raise ValueError('Lineage fields must be explicit strings')
        if not re.fullmatch(r'[0-9a-f]{64}',row['source_sha256']) or not row['source_population_id'].strip():
            raise ValueError('Lineage needs a source fingerprint and population')
    validate_lineage_consistency(checked,lineage,lineage_contract)
    if not provenance or not isinstance(provenance, dict):
        raise ValueError('Explicit provenance mapping required')
    summary = validate_state_sample(checked, **validation_options, retained_quality=retained_quality)
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.panel-stage-', dir=destination.parent))
    try:
        checked.sort_values(keys).to_csv(stage/'development_panel.csv',index=False,lineterminator='\n',float_format='%.12g')
        lineage.sort_values(keys).to_csv(stage/'source_lineage.csv',index=False,lineterminator='\n')
        contract = dict(validation_options, retained_quality=list(retained_quality), lineage_contract=lineage_contract)
        manifest = dict(status='PROVISIONAL_NOT_ACCEPTED',dataset_frozen=False,summary=summary,
            schema_version='proposed-development-panel-v1',
            execution_environment=dict(python=sys.version.split()[0],pandas=pd.__version__,platform=platform.system()),
            provenance=provenance,provenance_verification='Caller-supplied; not independently authenticated',configuration=contract,
            configuration_sha256=hashlib.sha256(json.dumps(contract,sort_keys=True).encode()).hexdigest(),
            code_sha256={name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
                         for name in ['panel_handoff.py','data_preprocessing.py','data_validation.py']},
            output_sha256={n:hashlib.sha256((stage/n).read_bytes()).hexdigest()
                           for n in ['development_panel.csv','source_lineage.csv']})
        (stage/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
        if destination.exists():
            raise ValueError('Destination appeared during staging; refusing overwrite')
        stage.rename(destination)
        return manifest
    finally:
        if stage.exists(): shutil.rmtree(stage)
