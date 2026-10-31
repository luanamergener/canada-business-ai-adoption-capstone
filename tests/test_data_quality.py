"""Quality semantics, scope denominators and segment-key regressions."""
import copy
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import data_quality as q


def member(key,name,code=''):
    return {'member_id':str(key),'name':name,'classification_code':code,'parent_id':''}


def fixture(family='actual'):
    m={'dimensions':{'1':'Geography','2':'Business characteristics','3':'Response'},
       'members':{'1':{'1':member(1,'Ontario'),'2':member(2,'Canada')},
                  '2':{'1':member(1,'Agriculture, forestry, fishing and hunting','[11]')},
                  '3':{'1':member(1,'Yes, business used AI'),'2':member(2,'Type of AI')}}}
    columns=['REF_DATE','GEO','Business characteristics','Response','COORDINATE','VALUE','STATUS','TERMINATED','UOM']
    c={'table_id':'fixture','family':family,'reference_years':['2024','2025'],'columns':columns}
    row={'REF_DATE':'2024','GEO':'Ontario','Business characteristics':'Agriculture, forestry, fishing and hunting [11]',
         'Response':'Yes, business used AI','COORDINATE':'1.1.1','VALUE':'0','STATUS':'A','TERMINATED':'','UOM':'Percent'}
    return m,c,row


class ValueSemanticsTests(unittest.TestCase):
    def classify(self,value,flag='',terminated='',family='actual',unit='Percent'):
        return q.classify_observation(value,flag,terminated,family,unit)

    def test_blank_without_flag_is_missing_unclassified_not_zero(self):
        r=self.classify('')
        self.assertEqual(r['value_category'],'unclassified_missing')
        self.assertFalse(r['numeric_zero']);self.assertTrue(r['survey_grade_unclassified'])

    def test_e_with_value_is_available(self):
        r=self.classify('20','E')
        self.assertTrue(r['numeric_available']);self.assertEqual(r['flag_category'],'E')

    def test_f_with_value_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'Unpublished survey flag'):
            self.classify('0','F')

    def test_zero_is_published_and_not_missing(self):
        r=self.classify('0.0','A')
        self.assertTrue(r['valid_published_zero']);self.assertEqual(r['value_category'],'numeric_available')

    def test_unreliable_unavailable_and_confidential_are_distinct(self):
        for flag,category in [('F','unreliable_F'),('..','unavailable'),('x','confidential_x'),('...','not_applicable')]:
            self.assertEqual(self.classify('',flag)['value_category'],category)

    def test_context_blank_status_does_not_require_grade(self):
        r=self.classify('0',family='counts',unit='Number')
        self.assertFalse(r['quality_applicable']);self.assertTrue(r['valid_published_zero'])
        self.assertEqual(r['flag_category'],'blank_no_quality_grade')

    def test_context_termination_is_independent_of_availability(self):
        historical=self.classify('5',terminated='t',family='productivity',unit='Jobs')
        active=self.classify('','..',family='productivity',unit='Jobs')
        self.assertTrue(historical['numeric_available']);self.assertTrue(historical['terminated'])
        self.assertFalse(active['numeric_available']);self.assertFalse(active['terminated'])

    def test_context_negative_values_are_not_invalid_percentages(self):
        self.assertTrue(self.classify('-2',family='gdp',unit='Dollars')['numeric_available'])

    def test_context_unavailable_or_suppressed_marker_cannot_have_number(self):
        for family in ('counts','gdp','productivity'):
            for flag in ('..','x','...'):
                with self.subTest(family=family,flag=flag),self.assertRaisesRegex(ValueError,'marker with a numerical value'):
                    self.classify('0',flag,family=family,unit='Number')

    def test_conflicting_value_status_symbols_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'Conflicting VALUE and STATUS'):
            self.classify('..','x',family='gdp',unit='Dollars')

    def test_unknown_context_status_does_not_certify_valid_zero(self):
        r=self.classify('0','unknown_marker',family='gdp',unit='Dollars')
        self.assertTrue(r['numeric_zero']);self.assertFalse(r['valid_published_zero'])
        self.assertEqual(r['flag_category'],'other_source_marker')

    def test_nonfinite_and_invalid_percentages_rejected(self):
        for value in ('nan','inf','101','-1'):
            with self.subTest(value=value),self.assertRaises(ValueError):self.classify(value,'A')


class SummaryTests(unittest.TestCase):
    def test_scope_reconciliation_denominators_and_absent_flag_categories(self):
        m,c,row=fixture();collector=q.QualityCollector(c,m)
        original=copy.deepcopy(row);collector.observe(row)
        outside={**row,'GEO':'Canada','COORDINATE':'2.1.1','VALUE':'','STATUS':'..'}
        collector.observe(outside)
        quality,flags,zeros=q.quality_tables([collector])
        total=next(r for r in quality if r['aggregation_level']=='source_total')
        partition=[r for r in quality if r['aggregation_level']=='scope_partition']
        self.assertEqual(total['denominator_rows'],sum(r['denominator_rows'] for r in partition))
        self.assertEqual(total['numeric_availability_pct'],50)
        self.assertEqual(total['not_marked_terminated_nonnumeric_rows'],1)
        self.assertTrue(all(r['denominator_basis'] for r in quality+flags+zeros))
        f=next(r for r in flags if r['aggregation_level']=='source_total' and r['flag_category']=='x')
        self.assertEqual((f['flag_rows'],f['flag_pct']),(0,0))
        self.assertEqual(row,original)
        self.assertNotIn('VALUE',total)

    def test_empty_numeric_denominator_has_blank_percentage(self):
        m,c,row=fixture();collector=q.QualityCollector(c,m)
        collector.observe({**row,'VALUE':'','STATUS':'F'})
        _,_,zeros=q.quality_tables([collector])
        self.assertTrue(all(r['denominator_rows']==0 and r['valid_zero_pct_of_numeric']=='' for r in zeros))

    def test_context_historical_years_are_excluded_from_quality_summaries(self):
        m,c,row=fixture('gdp');c['reference_years']=['2023','2024','2025']
        collector=q.QualityCollector(c,m);collector.observe({**row,'REF_DATE':'2023'})
        self.assertEqual(collector.rows_outside_study_years,1);self.assertFalse(collector.groups)

    def test_2026_is_rejected(self):
        m,c,row=fixture();collector=q.QualityCollector(c,m)
        with self.assertRaisesRegex(ValueError,'protected reference year'):
            collector.observe({**row,'REF_DATE':'2026'})

    def test_duplicate_actual_segment_is_rejected(self):
        m,c,row=fixture();collector=q.QualityCollector(c,m);collector.observe(row)
        with self.assertRaisesRegex(ValueError,'Duplicate Q2'):collector.observe(row)

    def test_segment_table_keys_and_availability_categories(self):
        class Collector:
            actual_segments={}
        p=Collector();p.actual_segments={}
        for name,g in q.GEO_CODES.items():
            for i in q.audit.INDUSTRIES:
                for year in q.STUDY_YEARS:
                    p.actual_segments[g,i,year]={'geography':name,'industry':'Industry '+i,'numeric_available':True,'quality_flag':'A'}
        p.actual_segments['10','11','2024']['numeric_available']=False
        p.actual_segments['11','11','2025']['numeric_available']=False
        for year in q.STUDY_YEARS:p.actual_segments['12','11',year]['numeric_available']=False
        rows=q.segment_availability([p]);counts=q.Counter(r['availability_status'] for r in rows)
        self.assertEqual((len(rows),len({r['transition_id'] for r in rows})),(208,208))
        self.assertEqual(counts,{'both_years':205,'2025_only':1,'2024_only':1,'neither_year':1})
        r=next(r for r in rows if r['geography_code']=='10' and r['industry_code']=='11')
        self.assertEqual(r['transition_id'],'core:10:11:2024:2025')
        self.assertEqual(r['denominator_rows'],2)

    def test_transition_reference_does_not_accept_different_keys(self):
        fields=['transition_id','geography_code','industry_code','predictor_year','target_year',
                'predictor_numeric_available','target_numeric_available','eligible_primary','eligible_sensitivity']
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reference.csv'
            with p.open('w',newline='') as fh:
                w=csv.DictWriter(fh,fieldnames=fields);w.writeheader()
            with self.assertRaisesRegex(ValueError,'key set differs'):
                q.reconcile_transition_table([{'transition_id':'core:10:11:2024:2025'}],p)

    def test_transition_reference_availability_conflict_is_rejected(self):
        row=dict(transition_id='core:10:11:2024:2025',geography_code='10',industry_code='11',
            predictor_year='2024',target_year='2025',predictor_numeric_available=True,
            target_numeric_available=False,availability_status='2024_only')
        other={**row,'predictor_numeric_available':'True','target_numeric_available':'True',
               'eligible_primary':'True','eligible_sensitivity':'True'}
        other.pop('availability_status')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reference.csv'
            with p.open('w',newline='') as fh:
                w=csv.DictWriter(fh,fieldnames=list(other));w.writeheader();w.writerow(other)
            with self.assertRaisesRegex(ValueError,'availability mismatch'):
                q.reconcile_transition_table([row],p)

    def segment_fixture(self):
        class C:pass
        c=C();c.contract={'family':'actual'};c.actual_segments={}
        c.metadata={'members':{'2':{i:member(i,'Industry '+i,'['+i+']') for i in q.audit.INDUSTRIES}}}
        for name,g in q.GEO_CODES.items():
            for i in q.audit.INDUSTRIES:
                for y in q.STUDY_YEARS:
                    c.actual_segments[g,i,y]={'geography':name,'industry':'Industry '+i,
                                             'numeric_available':True,'quality_flag':'A'}
        return c

    def test_absent_endpoint_records_still_report_declared_study_grid(self):
        c=self.segment_fixture()
        for g in q.GEO_CODES.values():
            for y in q.STUDY_YEARS:del c.actual_segments[g,'11',y]
        rows=q.segment_availability([c])
        self.assertEqual(len(rows),208)
        absent=[r for r in rows if r['industry_code']=='11']
        self.assertEqual(len(absent),13)
        self.assertTrue(all(r['availability_status']=='neither_year' for r in absent))
        self.assertTrue(all(not r['predictor_row_present'] and not r['target_row_present'] for r in absent))
        self.assertTrue(all('expected' in r['denominator_basis'] for r in absent))

    def test_absent_record_is_distinct_from_present_record_without_number(self):
        c=self.segment_fixture();del c.actual_segments['10','11','2024']
        row=next(r for r in q.segment_availability([c]) if r['geography_code']=='10' and r['industry_code']=='11')
        self.assertEqual(row['availability_status'],'2025_only')
        self.assertFalse(row['predictor_row_present']);self.assertTrue(row['target_row_present'])

    def test_reference_primary_must_be_subset_of_sensitivity(self):
        row=dict(transition_id='core:10:11:2024:2025',geography_code='10',industry_code='11',
            predictor_year='2024',target_year='2025',predictor_numeric_available=True,
            target_numeric_available=True,availability_status='both_years')
        other={k:str(v) for k,v in row.items() if k!='availability_status'}
        other.update(eligible_primary='True',eligible_sensitivity='False')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reference.csv'
            with p.open('w',newline='') as fh:
                w=csv.DictWriter(fh,fieldnames=list(other));w.writeheader();w.writerow(other)
            with self.assertRaisesRegex(ValueError,'primary sample must be a subset'):
                q.reconcile_transition_table([row],p)


if __name__=='__main__':unittest.main()
