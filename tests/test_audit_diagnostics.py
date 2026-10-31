"""Label correspondence, evidence and scope regressions; no protected observations."""
import copy
import csv
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import data_audit as a


def member(key,name,code='',parent=''):
    return dict(member_id=str(key),name=name,classification_code=code,parent_id=str(parent))


def definitions(items,table='left'):
    return dict(table_id=table,family='planned',dimensions={'2':'Business characteristics'},
                members={'2':{m['member_id']:m for m in items}})


class CorrespondenceTests(unittest.TestCase):
    def compare(self,p,q):return a.compare_member_definitions(definitions(p),definitions(q,'right'),'2')

    def test_space_only_preserves_original_labels(self):
        p=[member(1,'Example  label ')];q=[member(1,'Example label')]
        r=self.compare(p,q)[0]
        self.assertEqual(r['change_type'],'formatting_only')
        self.assertEqual(r['left_label'],'Example  label ')

    def test_same_id_wording_is_not_approved_equivalence(self):
        r=self.compare([member(1,'Old wording')],[member(1,'New wording')])[0]
        self.assertEqual((r['change_type'],r['review_status']),('wording_change_candidate','REQUIRES_REVIEW'))

    def test_insertion_shifts_ids_without_false_wording_changes(self):
        p=[member(1,'All'),member(42,'Old terminology',parent=1),
           member(43,'Existing ownership',parent=1),member(44,'Exported services',parent=1)]
        q=[member(1,'All'),member(42,'Updated terminology',parent=1),member(43,'Age 65 or older',parent=1),
           member(44,'Existing ownership',parent=1),member(45,'Exported services',parent=1)]
        rows=self.compare(p,q);counts=a.Counter(r['change_type'] for r in rows)
        self.assertEqual(counts,{'unchanged':1,'wording_change_candidate':1,'member_id_changed':2,'category_added':1})
        added=next(r for r in rows if r['change_type']=='category_added')
        self.assertEqual(added['right_member_id'],'43')

    def test_classification_conflict_does_not_use_reused_id(self):
        rows=self.compare([member(1,'Agriculture','[11]')],[member(1,'Manufacturing','[31-33]')])
        self.assertEqual({r['change_type'] for r in rows},{'category_added','category_removed'})

    def test_unique_code_with_new_text_still_needs_review(self):
        r=self.compare([member(1,'Old label','[11]')],[member(7,'Revised label','[11]')])[0]
        self.assertEqual(r['matching_method'],'unique_classification_code')
        self.assertEqual(r['review_status'],'REQUIRES_REVIEW')

    def test_duplicate_names_are_not_paired_by_id(self):
        p=[member(1,'Repeated'),member(2,'Repeated')]
        rows=self.compare(p,p)
        self.assertTrue(all(r['review_status']=='REQUIRES_REVIEW' for r in rows))
        self.assertEqual(len(rows),4)

    def test_repeated_names_can_match_distinct_parent_contexts(self):
        p=[member(1,'Parent A'),member(2,'Parent B'),member(3,'Repeated',parent=1),member(4,'Repeated',parent=2)]
        rows=self.compare(p,p)
        self.assertEqual(len(rows),4)
        self.assertTrue(all(r['change_type']=='unchanged' for r in rows))

    def test_removed_definition_is_explicit(self):
        rows=self.compare([member(1,'Keep'),member(2,'Removed')],[member(1,'Keep')])
        self.assertEqual(next(r for r in rows if r['left_member_id']=='2')['change_type'],'category_removed')

    def test_new_parent_relationship_is_reviewed_without_false_additions(self):
        p=[member(1,'Yes'),member(2,'Old type label')]
        q=[member(1,'Yes'),member(2,'New type label',parent=1)]
        rows=self.compare(p,q)
        item=next(r for r in rows if r['left_member_id']=='2')
        self.assertEqual(item['change_type'],'correspondence_review_required')
        self.assertTrue(item['hierarchy_review_required'])
        self.assertEqual(item['review_status'],'REQUIRES_REVIEW')
        self.assertEqual(len(rows),2)

    def test_header_whitespace_and_evidence(self):
        p=dict(table_id='p',family='reasons',columns=['REF_DATE','Reasons '])
        q=dict(table_id='q',family='reasons',columns=['REF_DATE','Reasons'])
        r=a.compare_source_headers(p,q,{'p','q'})[1]
        self.assertEqual((r['change_type'],r['evidence_source']),('formatting_only','observed_headers'))
        self.assertEqual(a.compare_source_headers(p,q,{'p'})[1]['evidence_source'],'declared_schema_contracts')

    def test_protected_table_headers_are_metadata_definitions_only(self):
        p=dict(table_id='p',family='reasons',dimensions=['Geography','Reasons '])
        q=dict(table_id='q',family='reasons',dimensions=['Geography','Reasons'])
        r=a.compare_source_headers(p,q,{'p'})[1]
        self.assertEqual(r['evidence_source'],'metadata_dimension_names')
        self.assertFalse(r['left_header_observed']);self.assertFalse(r['right_header_observed'])


class ScopeTests(unittest.TestCase):
    def setup_source(self,family='actual'):
        label='Yes, business used AI' if family=='actual' else 'A reason'
        meta=dict(family=family,dimensions={'1':'Geography','2':'Business characteristics','3':'Response'},
            members={'1':{'1':member(1,'Ontario'),'2':member(2,'Canada'),
                '3':member(3,'Northwest Territories including Nunavut')},
                '2':{'1':member(1,'Agriculture','[11]'),'2':member(2,'Other characteristic')},
                '3':{'1':member(1,label),'2':member(2,'Another response')}})
        columns=['REF_DATE','GEO','Business characteristics','Response','COORDINATE','VALUE']
        contract=dict(table_id='fixture',family=family,columns=columns,reference_years=['2024','2025'])
        return meta,columns,contract

    def row(self,meta,coordinate='1.1.1',year='2025'):
        g,i,r=coordinate.split('.');m=meta['members'];item=m['2'][i]
        return dict(REF_DATE=year,GEO=m['1'][g]['name'],
            **{'Business characteristics':item['name']+(' '+item['classification_code'] if item['classification_code'] else ''),
               'Response':m['3'][r]['name'],'COORDINATE':coordinate,'VALUE':'89.123456789'})

    def test_scope_partition_reconciles_and_no_values_exported(self):
        meta,cols,contract=self.setup_source()
        rows=[self.row(meta,c) for c in ['1.1.1','1.1.2','2.1.1','1.2.1']]
        before=copy.deepcopy(rows)
        summary,presence,n=a.summarize_source_scope(rows,cols,contract,meta)
        self.assertEqual(sum(r['row_count'] for r in summary),n)
        self.assertEqual(sum(r['row_count'] for r in summary if r['scope_status']=='in_scope'),1)
        self.assertEqual(n,4);self.assertEqual(rows,before)
        self.assertNotIn('89.123456789',json.dumps(summary))
        self.assertEqual(presence['1']['1'],3)

    def test_conditional_categories_all_remain_in_scope(self):
        for family in ('reasons','changes'):
            meta,cols,c=self.setup_source(family)
            summary,_,_=a.summarize_source_scope([self.row(meta,'1.1.1'),self.row(meta,'1.1.2')],cols,c,meta)
            self.assertEqual(sum(r['row_count'] for r in summary if r['scope_status']=='in_scope'),2)

    def test_context_mapping_pending_and_combined_geography(self):
        meta,cols,c=self.setup_source('productivity')
        summary,_,_=a.summarize_source_scope([self.row(meta,'1.1.1'),self.row(meta,'3.1.1')],cols,c,meta)
        self.assertEqual({r['scope_status'] for r in summary},{'mapping_pending','needs_review'})

    def test_historical_context_year_outside_study_scope(self):
        meta,cols,c=self.setup_source('gdp');c['reference_years']=['2023']
        summary,_,_=a.summarize_source_scope([self.row(meta,year='2023')],cols,c,meta)
        self.assertEqual(summary[0]['reason'],'reference_year_outside_2024_2025')

    def test_coordinate_label_conflict_rejected(self):
        meta,cols,c=self.setup_source();row=self.row(meta);row['GEO']='Canada'
        with self.assertRaisesRegex(ValueError,'coordinate/label mismatch'):
            a.summarize_source_scope([row],cols,c,meta)

    def test_scope_rejects_protected_year(self):
        meta,cols,c=self.setup_source();c['reference_years']=['2026']
        with self.assertRaisesRegex(ValueError,'protected scope year'):
            a.summarize_source_scope([self.row(meta,year='2026')],cols,c,meta)


@unittest.skipUnless(os.environ.get('DAMO_AUDIT_SOURCE_ROOT'),'Explicit source root required')
class RealDefinitionTests(unittest.TestCase):
    def test_q3_insertion_and_q2_terminology_using_metadata_only(self):
        root=Path(os.environ['DAMO_AUDIT_SOURCE_ROOT']);registry=a.source_registry()
        original_read=Path.read_bytes;opened=[]
        def checked_read(path):
            if path.resolve().is_relative_to(root.resolve()):
                self.assertTrue(path.name.endswith('_MetaData.csv'));opened.append(path.name)
            return original_read(path)
        with patch.object(Path,'read_bytes',checked_read):
            for left,right in [('33101045','33101207'),('33101046','33101208'),('33101048','33101210')]:
                p=a.read_member_definitions(root,registry[left]);q=a.read_member_definitions(root,registry[right])
                rows=a.compare_member_definitions(p,q,'2');counts=a.Counter(r['change_type'] for r in rows)
                self.assertEqual(counts['member_id_changed'],25)
                self.assertEqual(counts['wording_change_candidate'],1)
                self.assertEqual(counts['category_added'],1)
            p=a.read_member_definitions(root,registry['33101004']);q=a.read_member_definitions(root,registry['33101167'])
            counts=a.Counter(r['change_type'] for r in a.compare_member_definitions(p,q,'2'))
            self.assertEqual(counts['wording_change_candidate'],1)
            self.assertEqual(counts['member_id_changed'],0)
        self.assertEqual(len(opened),8)


class DiagnosticIntegrationTests(unittest.TestCase):
    def test_missing_evidence_removes_only_stale_owned_diagnostics(self):
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)
            for name in ('label_drift.csv','header_drift.csv','metadata_member_presence.csv'):
                (output/name).write_text('stale result')
            (output/'unrelated.txt').write_text('retain')
            report=a.run_audit_diagnostics(None,list(a.source_registry().values()),
                output_root=output,source_results=[])
            self.assertEqual(report['status'],'INCOMPLETE')
            self.assertEqual(report['outputs'],['analytical_scope_summary.csv'])
            self.assertFalse((output/'label_drift.csv').exists())
            self.assertEqual((output/'unrelated.txt').read_text(),'retain')


if __name__=='__main__':unittest.main()
