"""Reconcile a future Fernando handoff through strictly metadata-only CSVs.

No handoff is assumed to exist. Unknown columns are rejected from the header
before any data record is decoded. Source files are never modified or adopted.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
COVERAGE = ['Year', 'GEO', 'NAICS', 'actual_quality', 'planned_quality']
CORE = ['target_year', 'predictor_year', 'GEO', 'NAICS', 'target_quality', 'lag_actual_quality', 'core_numeric', 'core_AD']
QUALITY = {'A', 'B', 'C', 'D', 'E', 'F', 'x', '..', '...'}
PRIMARY = {'A', 'B', 'C', 'D'}


def read_safe_csv(path: Path, required: list[str], mapping: dict) -> pd.DataFrame:
    """Read an explicit safe schema, rejecting extra/duplicate header fields.

    Mapping is source-name to canonical-name, explicitly supplied by the handoff.
    No inferred aliases or silent exclusion of suspicious fields is allowed.
    """
    with path.open(encoding='utf-8-sig', newline='') as handle:
        header = next(csv.reader(handle))
    forbidden = {'value', 'target_actual', 'lag_actual', 'prediction', 'residual', 'actual_adoption', 'planned_adoption'}
    if any(name.strip().lower() in forbidden for name in header):
        raise ValueError('Outcome/value column is prohibited even if renamed in a mapping')
    names = [mapping.get(name, name) for name in header]
    if len(set(names)) != len(names) or set(names) != set(required):
        raise ValueError('Unsafe or incomplete CSV header; metadata-only export required')
    if set(mapping) - set(header):
        raise ValueError('Mapping references an absent source column')
    data = pd.read_csv(path, dtype=str, keep_default_na=False).rename(columns=mapping)
    if data.apply(lambda column: column.str.strip().eq('')).any().any():
        raise ValueError('Blank metadata field; do not infer its meaning')
    for column in [c for c in required if c.endswith('year') or c == 'Year']:
        if not data[column].str.fullmatch(r'\d{4}').all():
            raise ValueError('Invalid year metadata')
        data[column] = data[column].astype(int)
    for column in [c for c in required if 'quality' in c]:
        if not data[column].isin(QUALITY).all():
            raise ValueError('Unknown quality code; obtain documented source mapping')
    for column in [c for c in required if c in {'core_numeric', 'core_AD'}]:
        if not data[column].str.lower().isin(['true', 'false']).all():
            raise ValueError('Eligibility must be explicit true/false')
        data[column] = data[column].str.lower().eq('true')
    return data[required]


def differences(left: pd.DataFrame, right: pd.DataFrame, keys: list[str], fields: list[str]) -> dict:
    """Report unmatched keys and field mismatch counts without outcome values."""
    for frame in [left, right]:
        if frame.duplicated(keys).any():
            raise ValueError('Duplicate domain key; reconciliation would be ambiguous')
    joined = left.merge(right, on=keys, how='outer', suffixes=('_local', '_handoff'), indicator=True, validate='one_to_one')
    both = joined[joined._merge.eq('both')]
    return {'local_only_keys': int(joined._merge.eq('left_only').sum()),
            'handoff_only_keys': int(joined._merge.eq('right_only').sum()),
            'matched_keys': len(both),
            'field_mismatches': {field: int(both[field+'_local'].ne(both[field+'_handoff']).sum()) for field in fields}}


def validate_internal(coverage: pd.DataFrame, core: pd.DataFrame) -> None:
    """Check full candidate scope, temporal routing and metadata eligibility.

    Coverage includes every declared geography-industry combination in 3 cycles;
    core includes all candidate pairs, including exclusions, in 2 transitions.
    """
    # Validate identifiers even when this reusable function is called directly.
    for frame, keys in [(coverage, ['GEO', 'NAICS']), (core, ['GEO', 'NAICS'])]:
        if frame[keys].isna().any().any() or frame[keys].astype(str).apply(lambda column: column.str.strip().eq('')).any().any():
            raise ValueError('Blank domain identifier')
    if set(coverage.Year) != {2024, 2025, 2026} or set(core.target_year) != {2025, 2026}:
        raise ValueError('Unexpected cycle scope')
    if not core.predictor_year.eq(core.target_year - 1).all():
        raise ValueError('Invalid temporal lag')
    if coverage.duplicated(['Year','GEO','NAICS']).any() or core.duplicated(['target_year','GEO','NAICS']).any():
        raise ValueError('Duplicate handoff keys')
    grid = {(g,n) for g in coverage.GEO.unique() for n in coverage.NAICS.unique()}
    for year in [2024, 2025, 2026]:
        if set(map(tuple,coverage.loc[coverage.Year.eq(year),['GEO','NAICS']].values)) != grid:
            raise ValueError('Coverage is not a full candidate grid')
    expected = core.core_numeric & core.target_quality.isin(PRIMARY) & core.lag_actual_quality.isin(PRIMARY)
    if not core.core_AD.eq(expected).all():
        raise ValueError('Core A-D flags conflict with metadata rules')
    unavailable = core[['target_quality','lag_actual_quality']].isin({'F','x','..','...'}).any(axis=1)
    if (core.core_numeric & unavailable).any():
        raise ValueError('Numeric flag conflicts with nonpublishable status')
    for target in [2025, 2026]:
        pairs = core[core.target_year.eq(target)]
        for cycle, field in [(target,'target_quality'),(target-1,'lag_actual_quality')]:
            panel = coverage[coverage.Year.eq(cycle)][['GEO','NAICS','actual_quality']]
            comparison = differences(panel, pairs.rename(columns={field:'actual_quality'}), ['GEO','NAICS'], ['actual_quality'])
            if comparison['local_only_keys'] or comparison['handoff_only_keys'] or comparison['field_mismatches']['actual_quality']:
                raise ValueError('Coverage/core keys or quality disagree internally')


def load_local_metadata() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load only the recorded local coverage/status projection and safe pair export.

    The external archive path is resolved by the shared configuration helper.
    This reads no held-out numerical outcome; synthetic tests replace this helper.
    """
    from selection_workflow import SOURCE
    panel = pd.read_csv(SOURCE/'data_cleaned/master_segment_year_panel.csv',
        usecols=COVERAGE, dtype={'NAICS':str}, keep_default_na=False)
    pairs = pd.read_csv(ROOT/'outputs/tables/selection_pairs.csv', usecols=CORE,
        dtype={'NAICS':str}, keep_default_na=False)
    return panel, pairs


def reconcile(manifest_path: Path) -> dict:
    """Verify provenance and compare safe handoff metadata to Carlos's baseline.

    Manifest paths are resolved relative to the manifest. A compatible result
    remains pending independent review; this function never changes input config.
    """
    manifest = json.loads(manifest_path.read_text())
    required = ['version', 'source_provenance', 'retention_rule', 'coverage_scope', 'transition_scope', 'coverage', 'core']
    if any(not manifest.get(key) for key in required):
        raise ValueError('Incomplete version/provenance/scope manifest')
    if manifest['coverage_scope'] != 'full_candidate_grid' or manifest['transition_scope'] != 'all_candidate_pairs':
        raise ValueError('Retained-only or unknown scopes cannot establish candidate denominators')
    if manifest['retention_rule'] != 'numeric_both_and_quality_AD_both':
        raise ValueError('Different retention rule requires explicit team review')
    frames = {}; evidence = {}
    for role, schema in [('coverage',COVERAGE),('core',CORE)]:
        spec = manifest[role]; path = (manifest_path.parent / spec['path']).resolve()
        # Inspect safe header before hashing or loading record contents.
        frames[role] = read_safe_csv(path, schema, spec.get('columns',{}))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != spec['sha256']:
            raise ValueError('Handoff hash mismatch: '+role)
        evidence[role] = {'sha256':digest, 'rows':len(frames[role]), 'columns':schema}
    validate_internal(frames['coverage'],frames['core'])
    panel, pairs = load_local_metadata()
    comparisons = {
        'coverage': differences(panel,frames['coverage'],['Year','GEO','NAICS'],['actual_quality','planned_quality']),
        'core': differences(pairs,frames['core'],['target_year','GEO','NAICS'],['predictor_year','target_quality','lag_actual_quality','core_numeric','core_AD'])}
    changed = any(c['local_only_keys'] or c['handoff_only_keys'] or any(c['field_mismatches'].values()) for c in comparisons.values())
    return {'status':'differences_require_review' if changed else 'metadata_reconciled_pending_independent_review',
        'handoff_version':manifest['version'], 'source_provenance':manifest['source_provenance'],
        'manifest_sha256':hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        'handoff_evidence':evidence, 'comparisons':comparisons,
        'numeric_availability':'Inherited flags only; not verified using held-out values',
        'inputs_adopted':False, 'independent_approval':False}


def self_test() -> dict:
    """Exercise realistic failure boundaries with synthetic metadata only.

    Temporary fixtures are clearly fictional and are deleted automatically.
    These tests never write or imply a real Fernando reconciliation result.
    """
    import tempfile
    from unittest.mock import patch
    passed = []
    coverage = pd.DataFrame([{'Year':year,'GEO':'SYNTHETIC','NAICS':'11','actual_quality':'A','planned_quality':'B'} for year in [2024,2025,2026]])
    core = pd.DataFrame([{'target_year':year,'predictor_year':year-1,'GEO':'SYNTHETIC','NAICS':'11','target_quality':'A','lag_actual_quality':'A','core_numeric':True,'core_AD':True} for year in [2025,2026]])
    validate_internal(coverage,core); passed.append('valid metadata scope and internal joins')
    for name, altered in [('duplicate keys',pd.concat([core,core.iloc[[0]]])),
            ('wrong lag',core.assign(predictor_year=2020)),
            ('false-negative A-D',core.assign(core_AD=False)),
            ('numeric suppressed pair',core.assign(target_quality='F',core_AD=False)),
            ('coverage-quality mismatch',core.assign(lag_actual_quality='B'))]:
        try:
            validate_internal(coverage,altered)
        except ValueError:
            passed.append(name+' rejected')
        else:
            raise AssertionError('Invalid synthetic case accepted: '+name)
    with tempfile.TemporaryDirectory(prefix='carlos-handoff-test-') as temporary:
        folder=Path(temporary); cov=folder/'coverage.csv'; pairs=folder/'core.csv'
        coverage.to_csv(cov,index=False);core.to_csv(pairs,index=False)
        data=read_safe_csv(cov,COVERAGE,{})
        assert len(data)==3;passed.append('safe CSV schema accepted')
        unsafe=folder/'unsafe.csv'
        unsafe.write_text(','.join(CORE+['target_actual'])+'\nSYNTHETIC_UNREAD_SENTINEL\n')
        # Prove header rejection occurs before pandas decodes any data record.
        with patch.object(pd,'read_csv',side_effect=AssertionError('Row read attempted')):
            try:
                read_safe_csv(unsafe,CORE,{})
            except ValueError:
                passed.append('outcome column rejected before row parsing')
            else:
                raise AssertionError('Unsafe header accepted')
        manifest={'version':'SYNTHETIC_TEST_ONLY','source_provenance':'Fictional metadata fixture, not Fernando data',
            'retention_rule':'numeric_both_and_quality_AD_both','coverage_scope':'full_candidate_grid','transition_scope':'all_candidate_pairs',
            'coverage':{'path':'coverage.csv','sha256':hashlib.sha256(cov.read_bytes()).hexdigest()},
            'core':{'path':'core.csv','sha256':hashlib.sha256(pairs.read_bytes()).hexdigest()}}
        path=folder/'manifest.json';path.write_text(json.dumps(manifest))
        # Keep the complete self-test independent of original archive availability.
        with patch(__name__+'.load_local_metadata', return_value=(
                coverage.assign(GEO='SYNTHETIC_BASELINE'), core.assign(GEO='SYNTHETIC_BASELINE'))):
            result=reconcile(path)
        assert result['status']=='differences_require_review' and not result['inputs_adopted']
        passed.append('end-to-end synthetic mismatch surfaced without adoption')
        manifest['core']['sha256']='0'*64;path.write_text(json.dumps(manifest))
        try:
            reconcile(path)
        except ValueError:
            passed.append('checksum mismatch rejected')
        else:
            raise AssertionError('Invalid checksum accepted')
    return {'passed':len(passed),'checks':passed,'fixtures':'Synthetic metadata only; no real Fernando deliverable processed'}


def main() -> None:
    """Write one report; absent handoff is explicitly pending, never simulated."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--self-test',action='store_true')
    args = parser.parse_args()
    if args.self_test:
        print(json.dumps(self_test(),indent=2)); return
    if args.manifest is None:
        report = {'status':'pending_real_handoff', 'real_handoff_processed':False,
            'required':'Versioned coverage/core metadata-only exports and manifest; see README',
            'inputs_adopted':False, 'independent_approval':False}
    else:
        try:
            report = reconcile(args.manifest)
        except (ValueError, KeyError, OSError, StopIteration) as error:
            report = {'status':'blocked_invalid_handoff', 'reason':str(error), 'inputs_adopted':False}
    (ROOT/'outputs/validation/us03_us04/fernando_reconciliation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if report['status'] in {'blocked_invalid_handoff','differences_require_review'}:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
