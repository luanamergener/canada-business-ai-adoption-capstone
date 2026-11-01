"""Build a provisional 416-row actual-use panel; no transition/model work.

Reuse the reviewed source extractor and loader through explicit fingerprinted
shared modules. Only the two 2024/2025 observation files are requested. Sources,
shared modules, and accepted output locations are never modified.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import re
import tempfile
import pandas as pd
if __package__:
    from .panel_handoff import load_development_rows, write_provisional_bundle
    from .data_preprocessing import STATE_COLUMNS
else:
    from panel_handoff import load_development_rows, write_provisional_bundle
    from data_preprocessing import STATE_COLUMNS
ROOT = Path(__file__).resolve().parents[1]
STATE_RULES = dict(numeric=('A','B','C','D','E'),quality_unpublished=('F',),
    confidentiality_suppressed=('x',),unavailable=('..',),not_applicable=('...',),structurally_absent=('',))
CLASS_STATES = {'quality_A_D':'numeric','quality_E':'numeric','unreliable_F':'quality_unpublished',
                'suppressed':'confidentiality_suppressed','unavailable':'unavailable','not_applicable':'not_applicable'}


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def shared_modules(shared_src, config):
    """Check every fixed code/config path before importing executable modules."""
    root = Path(shared_src).absolute()
    expected = config['shared_files_sha256']
    if set(expected) != {'data_audit.py','transition_dataset.py','config/data_audit_sources.json'}:
        raise ValueError('Exact reviewed shared-file allowlist required')
    for name, digest in expected.items():
        p=root/name
        if not p.is_file() or p.is_symlink() or any(x.is_symlink() for x in p.parents) or fingerprint(p)!=digest:
            raise ValueError('Shared dependency fingerprint/path mismatch: '+name)
    modules=[]
    for name in ['data_audit','transition_dataset']:
        spec=importlib.util.spec_from_file_location('panel_shared_'+name,root/(name+'.py'))
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);modules.append(module)
    return tuple(modules)


def assemble(rows_by_year, *, audit_registry, transition):
    """Use reviewed selection/classification; retain all source candidates.

    No A–D filtering or eligibility/lag/change calculation occurs. The reviewed
    extractor requires all 208 candidates; missing source keys fail for review
    instead of silently synthesizing them. This source snapshot needs no grid
    expansion, and structural absence is reported explicitly as zero.
    """
    panel=[];lineage=[];stats=[]
    for year,table in [(2024,'33100825'),(2025,'33101004')]:
        rows=rows_by_year[year]
        selected=transition.extract_actual_records(rows,str(year),table)
        # Index only records within the reviewed source selector. Preserve full
        # original labels for traceability rather than inventing label aliases.
        originals={}
        names={name:code for code,name in transition.GEOGRAPHIES.items()}
        for row in rows:
            if row[transition.MEASURE]!=transition.YES_RESPONSE:continue
            match=re.search(r'\[([0-9-]+)\]$',row['Business characteristics'].strip())
            key=(names.get(row['GEO']),match.group(1) if match else None)
            if key in selected:originals[key]=row
        contract=audit_registry[table]
        for (geo,ind),record in selected.items():
            original=originals[geo,ind];key=dict(GEO=geo,NAICS=ind,Year=year)
            state=CLASS_STATES[record['class']]
            panel.append(dict(**key,actual_use_pct=record['value'],actual_quality=record['flag'],
                actual_value_state=state,source_row_present=True))
            lineage.append(dict(**key,source_table_id=table,source_coordinate=record['source_coordinate'],
                source_dguid=record['source_dguid'],original_geography=original['GEO'],
                original_industry=original['Business characteristics'],original_status=original['STATUS'],
                original_nonnumeric_symbol=original['VALUE'] if state!='numeric' else '',
                source_sha256=contract['csv_sha256'],source_population_id=contract['denominator'],
                source_unit=original['UOM'],source_scalar=original['SCALAR_ID']))
        stats.append(dict(year=year,table_id=table,raw_rows_audited=len(rows),candidate_rows=len(selected),
            source_csv_sha256=contract['csv_sha256'],source_url=contract['source_url']))
    return pd.DataFrame(panel,columns=STATE_COLUMNS),pd.DataFrame(lineage),stats


def build(*, source_root, shared_src, destination):
    """Run one provisional build with explicit pinned input and code provenance."""
    cfg=ROOT/'config/development_panel_build.json';config=json.loads(cfg.read_text())
    audit,transition=shared_modules(shared_src,config)
    registry=audit.source_registry();rows={}
    for year in (2024,2025):
        rows[year]=load_development_rows(year,audit=audit,source_root=source_root,registry=registry)
        entry=registry[config['source_tables'][str(year)]]
        diagnostics=audit.audit_source_rows(rows[year],tuple(rows[year][0]),entry)
        if diagnostics['status']!='PASSED_STRUCTURAL':raise ValueError('Source structural audit failed')
    panel,lineage,stats=assemble(rows,audit_registry=registry,transition=transition)
    options=dict(geography_keys=tuple(transition.GEOGRAPHIES),industry_keys=tuple(transition.INDUSTRIES),
                 years=(2024,2025),state_quality_rules=STATE_RULES)
    provenance=dict(scope='ACTUAL_DEVELOPMENT_ONLY_2024_2025',source_integrity='Verified through reviewed audit.load_table',
        shared_main_commit=config['shared_main_commit'],shared_files_sha256=config['shared_files_sha256'],
        build_configuration_sha256=fingerprint(cfg),builder_sha256=fingerprint(__file__),sources=stats,
        agreement_evidence=config['agreement_evidence'],structurally_absent_rows=0,
        no_transitions_constructed=True,protected_outcomes_accessed=False,
        source_attribution='Adapted from Statistics Canada, Tables 33-10-0825-01 (2024) and 33-10-1004-01 (2025). This does not constitute an endorsement by Statistics Canada of this product.',
        source_terms='https://www.statcan.gc.ca/en/terms-conditions/open-licence',
        limitations='Archived snapshot fingerprints verified; original retrieval vintage not independently authenticated. Provisional, pending independent review and freeze.')
    lineage_contract=dict(dguid_by_geography={g:'2021A0002'+g for g in transition.GEOGRAPHIES},
        unit='Percent',scalar='0',sources_by_year={str(y):dict(table_id=table,
        sha256=registry[table]['csv_sha256'],population=registry[table]['denominator'])
        for y,table in [(2024,'33100825'),(2025,'33101004')]},
        nonnumeric_symbols_by_state={'quality_unpublished':['','..'],
        'confidentiality_suppressed':['','x'],'unavailable':['','..'],
        'not_applicable':['','...'],'structurally_absent':['']})
    return write_provisional_bundle(panel,lineage,destination=destination,validation_options=options,
        retained_quality=('A','B','C','D'),provenance=provenance,lineage_contract=lineage_contract)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-root',required=True,type=Path)
    p.add_argument('--shared-src',required=True,type=Path)
    p.add_argument('--destination',required=True,type=Path)
    args=p.parse_args();m=build(source_root=args.source_root,shared_src=args.shared_src,destination=args.destination)
    print(json.dumps({'status':m['status'],'summary':m['summary'],'output_sha256':m['output_sha256']},indent=2))
if __name__=='__main__':main()
