"""Week 1 source-quality summaries for 2024 and 2025.

Use the shared integrity-checked loader, structural audit and Task 1 scope rules.
No audit_summary.json, derived development dataset or 2026 observations are read.
Only aggregate diagnostics and segment availability metadata are exported.

Run: python -B -m src.data_quality --source-root /path/to/source/package
Optional: --transition-reference /path/to/Task4/transition_eligibility_preliminary.csv
Tests: python -B -m unittest discover -s tests -p test_data_quality.py -v
Requires the reviewed Task 1 data_audit.py extensions and shared source registry.
The callable entry point is run_data_quality_summary(source_root=..., output_root=...).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from . import data_audit as audit
else:
    import data_audit as audit

STUDY_YEARS=('2024','2025')
SURVEY_FAMILIES={'actual','planned','reasons','changes'}
GEO_CODES={'Newfoundland and Labrador':'10','Prince Edward Island':'11',
    'Nova Scotia':'12','New Brunswick':'13','Quebec':'24','Ontario':'35',
    'Manitoba':'46','Saskatchewan':'47','Alberta':'48','British Columbia':'59',
    'Yukon':'60','Northwest Territories':'61','Nunavut':'62'}
SURVEY_FLAGS=('A','B','C','D','E','F','x','..','...','')
VALUE_CATEGORIES=('numeric_available','unreliable_F','confidential_x',
                  'unavailable','not_applicable','unclassified_missing')
ROOT=Path(__file__).resolve().parents[1]


def classify_observation(value, flag, terminated, family, unit):
    """Keep availability, quality grading and termination as separate dimensions."""
    value=value.strip();flag=flag.strip();terminated=terminated.strip()
    survey=family in SURVEY_FAMILIES
    if terminated not in ('','t'):
        raise ValueError('Unexpected termination marker; review source semantics')
    try:
        number=float(value)
    except ValueError:
        number=None
    if number is not None and not math.isfinite(number):
        raise ValueError('Nonfinite numerical observation')
    if number is not None and flag in ('x','..','...'):
        raise ValueError('Unavailable or suppressed marker with a numerical value')
    if value in ('F','x','..','...') and flag and value!=flag:
        raise ValueError('Conflicting VALUE and STATUS markers')
    if survey:
        if flag not in SURVEY_FLAGS:raise ValueError('Unknown survey quality flag')
        if unit!='Percent' or (number is not None and not 0<=number<=100):
            raise ValueError('Invalid survey percentage/unit')
        if flag in tuple('ABCDE') and number is None:
            raise ValueError('Published survey grade without a finite estimate')
        if flag in ('F','x','..','...') and number is not None:
            raise ValueError('Unpublished survey flag with a numerical value')
    if number is None and value not in ('','F','x','..','...'):
        raise ValueError('Unrecognized nonnumeric VALUE token')
    if number is not None:category='numeric_available'
    elif survey and flag=='F':category='unreliable_F'
    elif flag=='x' or value=='x':category='confidential_x'
    elif flag=='..' or value=='..':category='unavailable'
    elif flag=='...' or value=='...':category='not_applicable'
    else:category='unclassified_missing'
    if survey:flag_category=flag if flag else 'blank_unclassified'
    else:
        flag_category={'':'blank_no_quality_grade','..':'unavailable_marker',
                       '...':'not_applicable_marker','x':'confidential_marker'}.get(flag,'other_source_marker')
    numeric=number is not None
    zero=numeric and number==0
    valid_zero=zero and (flag in tuple('ABCDE') if survey else flag=='')
    return {'value_category':category,'flag_category':flag_category,
        'numeric_available':numeric,'numeric_zero':zero,'valid_published_zero':valid_zero,
        'terminated':terminated=='t','quality_applicable':survey,
        'survey_grade_unclassified':survey and not flag,
        'literal_x_seen':flag=='x' or value=='x',
        'literal_not_applicable_seen':flag=='...' or value=='...'}


def _scope_metadata(row, metadata, contract):
    """Validate same-table coordinates and use the shared Task 1 scope helper."""
    dims=sorted(metadata['dimensions'],key=int)
    parts=row['COORDINATE'].split('.')
    if len(parts)!=len(dims) or len(dims)!=3:raise ValueError('Unexpected source coordinate shape')
    selected=[]
    for dim,key in zip(dims,parts):
        member=metadata['members'][dim].get(key)
        if member is None:raise ValueError('Coordinate member absent from source metadata')
        column='GEO' if dim==dims[0] else metadata['dimensions'][dim]
        accepted={audit.normalize_label(member['name'])}
        if member['classification_code']:
            accepted.add(audit.normalize_label(member['name']+' '+member['classification_code']))
        if audit.normalize_label(row[column]) not in accepted:
            raise ValueError('Source coordinate and label disagree')
        selected.append(member)
    yes=set()
    family=contract['family']
    if family in ('actual','planned'):
        prefix='Yes, business '+('used' if family=='actual' else 'plans to use')
        yes={k for k,m in metadata['members'][dims[2]].items()
             if audit.normalize_label(m['name']).startswith(prefix)}
        if len(yes)!=1:raise ValueError('Ambiguous overall Yes response')
    classification=audit._scope_classification(family,row['REF_DATE'][:4],*selected,yes)
    return classification,selected


class QualityCollector:
    """Accumulate aggregate counters while the shared structural audit consumes rows."""
    def __init__(self,contract,metadata):
        self.contract=contract;self.metadata=metadata
        self.groups=defaultdict(Counter);self.flags=defaultdict(Counter)
        self.actual_segments={};self.rows_outside_study_years=0

    def observe(self,row):
        if set(row)!=set(self.contract['columns']) or any(v is None for v in row.values()):
            raise ValueError('Malformed observation record')
        year=row['REF_DATE'][:4]
        if year not in self.contract['reference_years'] or int(year)>2025:
            raise ValueError('Unexpected/protected reference year')
        if year not in STUDY_YEARS:
            self.rows_outside_study_years+=1;return
        classification,members=_scope_metadata(row,self.metadata,self.contract)
        scope=classification[4]
        observation=classify_observation(row['VALUE'],row['STATUS'],row['TERMINATED'],
                                         self.contract['family'],row['UOM'])
        for key in ((year,'source_total','all_present_rows'),(year,'scope_partition',scope)):
            counts=self.groups[key];counts['rows']+=1
            counts[observation['value_category']]+=1
            for field in ('numeric_zero','valid_published_zero','terminated',
                          'survey_grade_unclassified','literal_x_seen','literal_not_applicable_seen'):
                counts[field]+=observation[field]
            counts['terminated_numeric']+=observation['terminated'] and observation['numeric_available']
            counts['not_marked_terminated_nonnumeric']+=(not observation['terminated']
                and not observation['numeric_available'])
            self.flags[key][observation['flag_category']]+=1
        if self.contract['family']=='actual' and scope=='in_scope':
            geo,industry,_=members
            key=(GEO_CODES[audit.normalize_label(geo['name'])],industry['classification_code'].strip('[]'),year)
            if key in self.actual_segments:raise ValueError('Duplicate Q2 actual-use segment/year')
            self.actual_segments[key]={'geography':geo['name'],'industry':industry['name'],
                'numeric_available':observation['numeric_available'],'quality_flag':row['STATUS']}


def _percent(numerator,denominator):
    return round(100*numerator/denominator,6) if denominator else ''


def quality_tables(collectors):
    quality=[];flags=[];zeros=[]
    for collector in collectors:
        contract=collector.contract;survey=contract['family'] in SURVEY_FAMILIES
        flag_categories=tuple(f or 'blank_unclassified' for f in SURVEY_FLAGS) if survey else (
            'blank_no_quality_grade','unavailable_marker','not_applicable_marker','confidential_marker','other_source_marker')
        for (year,level,scope),counts in sorted(collector.groups.items()):
            n=counts['rows']
            if sum(counts[k] for k in VALUE_CATEGORIES)!=n:raise ValueError('Availability partition does not reconcile')
            if sum(collector.flags[year,level,scope].values())!=n:raise ValueError('Flag counts do not reconcile')
            if counts['valid_published_zero']>counts['numeric_zero'] or counts['numeric_zero']>counts['numeric_available']:
                raise ValueError('Zero counts inconsistent with available numeric observations')
            common={'table_id':contract['table_id'],'family':contract['family'],'year':year,
                'aggregation_level':level,'scope_status':scope,'assessment_status':'ASSESSED',
                'quality_grades_applicable':survey}
            quality.append({**common,'denominator_rows':n,
                'denominator_basis':'present_source_rows_in_this_year_and_reporting_group',
                **{k+'_rows':counts[k] for k in VALUE_CATEGORIES},
                'numeric_availability_pct':_percent(counts['numeric_available'],n),
                'terminated_rows':counts['terminated'],'terminated_numeric_rows':counts['terminated_numeric'],
                'not_marked_terminated_nonnumeric_rows':counts['not_marked_terminated_nonnumeric'],
                'unclassified_survey_grade_rows':counts['survey_grade_unclassified'],
                'literal_x_seen_rows':counts['literal_x_seen'],
                'literal_not_applicable_seen_rows':counts['literal_not_applicable_seen']})
            for flag in flag_categories:
                count=collector.flags[year,level,scope][flag]
                flags.append({**common,'flag_category':flag,'flag_rows':count,
                    'denominator_rows':n,'denominator_basis':'present_source_rows_in_this_year_and_reporting_group',
                    'flag_pct':_percent(count,n)})
            zeros.append({**common,'numeric_zero_rows':counts['numeric_zero'],
                'valid_published_zero_rows':counts['valid_published_zero'],
                'denominator_rows':counts['numeric_available'],
                'denominator_basis':'finite_numeric_observations_in_this_year_and_reporting_group',
                'present_source_rows':n,'valid_zero_pct_of_numeric':_percent(counts['valid_published_zero'],counts['numeric_available'])})
        for year in {key[0] for key in collector.groups}:
            total=collector.groups[year,'source_total','all_present_rows']['rows']
            partition=sum(v['rows'] for k,v in collector.groups.items() if k[0]==year and k[1]=='scope_partition')
            if total!=partition:raise ValueError('Scope partitions do not sum to source total')
    return quality,flags,zeros


def segment_availability(collectors):
    observations={};industry_labels={}
    for collector in collectors:
        if getattr(collector,'contract',{}).get('family')=='actual':
            metadata=getattr(collector,'metadata',{})
            for member in metadata.get('members',{}).get('2',{}).values():
                code=member['classification_code'].strip('[]')
                if code in audit.INDUSTRIES:
                    if code in industry_labels and audit.normalize_label(industry_labels[code])!=audit.normalize_label(member['name']):
                        raise ValueError('Review changed industry definitions before pairing')
                    industry_labels[code]=member['name']
        for key,value in collector.actual_segments.items():
            if key in observations:raise ValueError('Duplicate actual-use source for a segment/year')
            if key[0] not in GEO_CODES.values() or key[1] not in audit.INDUSTRIES or key[2] not in STUDY_YEARS:
                raise ValueError('Unexpected study-segment key')
            if key[1] in industry_labels and audit.normalize_label(industry_labels[key[1]])!=audit.normalize_label(value['industry']):
                raise ValueError('Industry label disagrees with study definition')
            industry_labels[key[1]]=value['industry']
            observations[key]=value
    rows=[]
    for geography,geo_code in GEO_CODES.items():
        for industry in sorted(audit.INDUSTRIES):
            p=observations.get((geo_code,industry,'2024'))
            q=observations.get((geo_code,industry,'2025'))
            if industry not in industry_labels:raise ValueError('Study industry missing from metadata and observed labels')
            if p and q and audit.normalize_label(p['industry'])!=audit.normalize_label(q['industry']):
                raise ValueError('Review changed industry definitions before pairing')
            p_ok=bool(p and p['numeric_available']);q_ok=bool(q and q['numeric_available'])
            status='both_years' if p_ok and q_ok else '2024_only' if p_ok else '2025_only' if q_ok else 'neither_year'
            rows.append({'transition_id':f'core:{geo_code}:{industry}:2024:2025',
                'geography_code':geo_code,'geography':geography,'industry_code':industry,
                'industry':industry_labels[industry],'predictor_year':'2024','target_year':'2025',
                'predictor_row_present':p is not None,'target_row_present':q is not None,
                'predictor_numeric_available':p_ok,'target_numeric_available':q_ok,
                'availability_status':status,'denominator_rows':2,
                'denominator_basis':'two_expected_Q2_actual_use_endpoints_in_the_declared_study_grid'})
    return rows


def reconcile_transition_table(rows,path):
    """Optional comparison to the Task 4 export, without reading adoption rates."""
    with Path(path).open(encoding='utf-8-sig',newline='') as fh:
        reader=csv.DictReader(fh)
        required={'transition_id','geography_code','industry_code','predictor_year','target_year',
                  'predictor_numeric_available','target_numeric_available','eligible_primary','eligible_sensitivity'}
        if not required<=set(reader.fieldnames or ()):raise ValueError('Transition reference schema incomplete')
        reference={}
        for r in reader:
            key=r['transition_id']
            if key in reference:raise ValueError('Duplicate transition reference key')
            reference[key]={field:r[field] for field in required}
    if set(reference)!={r['transition_id'] for r in rows}:raise ValueError('Transition reference key set differs')
    for r in rows:
        other=reference[r['transition_id']]
        for key in ('geography_code','industry_code','predictor_year','target_year'):
            if r[key]!=other[key]:raise ValueError('Transition reference identifier mismatch')
        for key in ('predictor_numeric_available','target_numeric_available'):
            if other[key] not in ('True','False') or r[key]!=(other[key]=='True'):
                raise ValueError('Transition reference availability mismatch')
        if other['eligible_primary'] not in ('True','False') or other['eligible_sensitivity'] not in ('True','False'):
            raise ValueError('Invalid transition reference eligibility token')
        if other['eligible_primary']=='True' and other['eligible_sensitivity']!='True':
            raise ValueError('Reference primary sample must be a subset of sensitivity sample')
        if (other['eligible_primary']=='True' or other['eligible_sensitivity']=='True') and r['availability_status']!='both_years':
            raise ValueError('Reference eligibility without numeric endpoints')
    return {'status':'MATCHED','comparison_scope':'identifiers_and_endpoint_numeric_availability',
        'eligibility_counts_source':'reference_only_not_recomputed_by_quality_module','pairs':len(rows),
        'primary_pairs_in_reference':sum(r['eligible_primary']=='True' for r in reference.values()),
        'sensitivity_pairs_in_reference':sum(r['eligible_sensitivity']=='True' for r in reference.values()),
        'reference_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def _write_csv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as fh:
        writer=csv.DictWriter(fh,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)


def run_data_quality_summary(*,source_root,output_root=None,transition_reference=None):
    """Run fresh scoped diagnostics through the shared loader; return a manifest."""
    if not all(hasattr(audit,name) for name in ('read_member_definitions','_scope_classification','normalize_label')):
        raise ValueError('The reviewed Task 1 audit extensions are required')
    registry=audit.source_registry();collectors=[];duplicates=[];source_checks=[]
    for table,contract in sorted(registry.items()):
        if table not in audit.PRE2026_IDS:
            source_checks.append({'table_id':table,'family':contract['family'],'status':'NOT_ASSESSED_PROTECTED'})
            continue
        metadata=audit.read_member_definitions(source_root,contract)
        collector=QualityCollector(contract,metadata)
        with audit.load_table(table,source_root=source_root,registry=registry,raw_subdir='data/raw') as reader:
            def observed_rows():
                for row in reader:
                    collector.observe(row)
                    yield row
            result=audit.audit_source_rows(observed_rows(),reader.fieldnames,contract)
        if result['status']!='PASSED_STRUCTURAL':raise ValueError(f'{table}: structural audit rejected source: {result["errors"]}')
        collectors.append(collector)
        duplicates.append({'table_id':table,'family':contract['family'],
            'reference_years':';'.join(result['reference_years']),
            'declared_grain':';'.join(result['grain']),
            'duplicate_key_excess_rows':result['duplicate_key_excess_rows'],
            'exact_duplicate_excess_rows':result['exact_duplicate_excess_rows'],
            'blank_identifier_rows':result['blank_key_rows'],'malformed_rows':result['malformed_rows'],
            'denominator_rows':result['row_count'],'denominator_basis':'all_source_rows_all_reference_years_structural_audit',
            'assessment_status':'ASSESSED'})
        source_checks.append({'table_id':table,'family':contract['family'],'status':'ASSESSED',
            'all_source_rows_audited':result['row_count'],
            'study_year_rows_summarized':sum(c['rows'] for k,c in collector.groups.items() if k[1]=='source_total'),
            'rows_outside_study_years':collector.rows_outside_study_years,
            'csv_sha256':contract['csv_sha256'],'metadata_sha256':contract['metadata_sha256']})
    quality,flags,zeros=quality_tables(collectors)
    segments=segment_availability(collectors)
    paired_counts=dict(sorted(Counter(r['availability_status'] for r in segments).items()))
    reconciliation=reconcile_transition_table(segments,transition_reference) if transition_reference else {'status':'NOT_REQUESTED'}
    output=Path(output_root) if output_root is not None else ROOT/'outputs/tables/data_quality'
    output.mkdir(parents=True,exist_ok=True)
    products={'data_quality_summary.csv':quality,'quality_flag_summary.csv':flags,
        'duplicate_summary.csv':duplicates,'valid_zero_summary.csv':zeros,
        'segment_availability_summary.csv':segments}
    for name,rows in products.items():_write_csv(output/name,rows)
    q2_zeros={r['year']:r['valid_published_zero_rows'] for r in zeros
        if r['family']=='actual' and r['aggregation_level']=='scope_partition' and r['scope_status']=='in_scope'}
    total_x=sum(r['literal_x_seen_rows'] for r in quality if r['aggregation_level']=='source_total')
    total_na=sum(r['literal_not_applicable_seen_rows'] for r in quality if r['aggregation_level']=='source_total')
    findings=(
        '# Week 1 data quality findings\n\n'
        'The 2024–2025 summaries use fresh reads of the 12 permitted sources through the shared loader. '
        'No audit_summary.json or historical derived development file is required. The agreed access policy excludes '
        '2026 observation sources; Q2 actual adoption is reserved for the temporal test. No approved outcome-free '
        '2026 quality export is included in this handoff.\n\n'
        f'Of the 208 Q2 actual-use study segments, {paired_counts.get("both_years",0)} have numeric estimates in both years, '
        f'{paired_counts.get("2024_only",0)} only in 2024, {paired_counts.get("2025_only",0)} only in 2025, and '
        f'{paired_counts.get("neither_year",0)} in neither. Numeric availability is distinct from A–D primary eligibility. '
        f'Published valid zeros in the study scope number {q2_zeros.get("2024",0)} in 2024 and {q2_zeros.get("2025",0)} in 2025.\n\n'
        f'The reporting-period observations contain {total_x} confidential x markers and {total_na} not-applicable (...) markers. '
        'Zero-frequency categories remain explicit. Blank STATUS in context sources means quality grading is not applicable '
        'to that family; unclassified survey grades remain separate. Termination and numeric availability are counted independently.\n\n'
        'GDP/productivity availability summaries cover 2024–2025; duplicate checks retain the full declared source grain '
        'and all source reference years. Scope partitions sum to source totals; do not add those overlapping reporting levels '
        'together. Conditional survey populations remain distinct. Context industry mapping is pending for Week 2. '
        'Counts describe source cells, not businesses or population representativeness.\n')
    if reconciliation['status']=='MATCHED':
        findings+=('\nThe optional Task 4 reference matches all 208 identifiers and endpoint availability; '
            f'its primary/sensitivity samples contain {reconciliation["primary_pairs_in_reference"]}/'
            f'{reconciliation["sensitivity_pairs_in_reference"]} pairs.\n')
    (output/'data_quality_findings.md').write_text(findings,encoding='utf-8')
    manifest={'status':'COMPLETED_PERMITTED_SCOPE','study_years':list(STUDY_YEARS),
        'sources':source_checks,'protected_observation_sources_assessed':0,
        'segment_availability_counts':paired_counts,'q2_valid_zeros':q2_zeros,
        'transition_reconciliation':reconciliation,'source_rows_exported':False,'models_fitted':False,
        'module_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'audit_dependency_sha256':hashlib.sha256(Path(audit.__file__).read_bytes()).hexdigest(),
        'scope_partitions_reconcile':True,
        'outputs':{name:hashlib.sha256((output/name).read_bytes()).hexdigest() for name in list(products)+['data_quality_findings.md']},
        'limitations':['Completion applies to permitted observations only; 2026 quality is not assessed.',
            'Context quality grades are not applicable; context mapping/grain choices remain pending.',
            'Software checks are not independent peer acceptance or OS-level isolation.']}
    (output/'data_quality_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',required=True,type=Path)
    parser.add_argument('--output-root',type=Path,default=ROOT/'outputs/tables/data_quality')
    parser.add_argument('--transition-reference',type=Path,help='Optional Task 4 eligibility CSV for key/availability reconciliation')
    args=parser.parse_args()
    try:
        report=run_data_quality_summary(source_root=args.source_root,output_root=args.output_root,
                                        transition_reference=args.transition_reference)
    except (ValueError,FileNotFoundError,KeyError) as exc:
        parser.exit(1,f'Data-quality assessment stopped: {exc}\n')
    print(json.dumps({'status':report['status'],'segment_availability_counts':report['segment_availability_counts']}))
    return 0


if __name__=='__main__':raise SystemExit(main())
