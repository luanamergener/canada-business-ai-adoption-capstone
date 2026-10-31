"""Synthetic regressions; no original datasets or protected outcomes are loaded."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import data_audit as a

def fixture():
    return dict(zip(a.COLUMNS,('2025','Ontario','11','Ontario|11','2024','0','5','A','B','True','True')))

class AuditTests(unittest.TestCase):
    def test_valid_zero_and_no_mutation(self):
        rows=[fixture()];original=copy.deepcopy(rows);r=a.audit_records(rows,list(a.COLUMNS),development=True)
        self.assertEqual(r['status'],'PASSED');self.assertEqual(rows,original)
        self.assertEqual(next(c for c in r['columns'] if c['column']=='target_actual')['numeric_zero_n'],1)
    def test_missing_required(self):
        self.assertEqual(a.audit_records([],['GEO'])['status'],'FAILED')
    def test_empty_correct_schema(self):self.assertEqual(a.audit_records([],list(a.COLUMNS))['status'],'FAILED')
    def test_duplicate_keys(self):self.assertEqual(a.audit_records([fixture(),fixture()],list(a.COLUMNS))['duplicate_key_excess_rows'],1)
    def test_response_grain_permits_repeated_segment(self):
        rows=[{'GEO':'Ontario','response':'Yes'},{'GEO':'Ontario','response':'No'}]
        self.assertEqual(a.audit_records(rows,['GEO','response'],keys=('GEO','response'),required=('GEO','response'))['status'],'PASSED')
    def test_blank_key(self):
        r=fixture();r['GEO']=' ';self.assertEqual(a.audit_records([r],list(a.COLUMNS))['status'],'FAILED')
    def test_unknown_codes(self):
        r=fixture();r['NAICS']='000';self.assertEqual(a.audit_records([r],list(a.COLUMNS),development=True)['status'],'FAILED')
    def test_codes_stay_strings(self):
        r={'code':'001'};self.assertEqual(a.audit_records([r],['code'],keys=('code',),required=('code',))['status'],'PASSED');self.assertEqual(r['code'],'001')
    def test_source_symbols_and_null_distinct(self):
        rows=[{'key':str(i),'value':v} for i,v in enumerate(['','..','...','x','F','0',None])]
        r=a.audit_records(rows,['key','value'],keys=('key',),required=('key','value'));c=r['columns'][1]
        self.assertEqual((c['null_n'],c['blank_n'],c['numeric_zero_n']),(1,1,1));self.assertEqual(c['symbols'],{'..':1,'...':1,'x':1,'F':1})
    def test_wrong_year(self):
        r=fixture();r['target_year']='2026';self.assertEqual(a.audit_records([r],list(a.COLUMNS),development=True)['status'],'FAILED')
    def test_f_numeric_rejected(self):
        r=fixture();r['target_quality']='F';self.assertEqual(a.audit_records([r],list(a.COLUMNS),development=True)['status'],'FAILED')
    def test_missing_not_imputed(self):
        r=fixture();r.update(target_actual='',target_quality='F',core_numeric='False',core_AD='False')
        self.assertEqual(a.audit_records([r],list(a.COLUMNS),development=True)['status'],'PASSED');self.assertEqual(r['target_actual'],'')
    def test_out_of_range(self):
        r=fixture();r['target_actual']='101';self.assertEqual(a.audit_records([r],list(a.COLUMNS),development=True)['status'],'FAILED')
    def test_fraction_units_cannot_be_inferred(self):
        r=fixture();r['target_actual']='0.2';x=a.audit_records([r],list(a.COLUMNS),development=True)
        self.assertIn('not inferable',x['unit'])
    def test_duplicate_headers(self):self.assertEqual(a.audit_records([],['GEO','GEO'])['status'],'FAILED')
    def test_disallowed_path_rejected_before_io(self):
        with patch.object(Path,'read_bytes',side_effect=AssertionError('must not read')):
            with self.assertRaises(ValueError):a.read_development('/unused',relative='../2026.csv')
    def test_symlink_input_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'data_cleaned').mkdir();(root/a.DEVELOPMENT).symlink_to(root/'missing')
            with self.assertRaises(ValueError):a.read_development(root)
    def test_wrong_hash_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'data_cleaned').mkdir();(root/a.DEVELOPMENT).write_bytes(b'artificial file')
            with self.assertRaises(ValueError):a.read_development(root)
    def test_complete_synthetic_reader(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'data_cleaned').mkdir();p=root/a.DEVELOPMENT
            with p.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=a.CSV_COLUMNS);w.writeheader();w.writerow({**dict.fromkeys(a.CSV_COLUMNS,''),**fixture()})
            with patch.object(a,'DEVELOPMENT_SHA256',hashlib.sha256(p.read_bytes()).hexdigest()):
                rows,columns=a.read_development(root)
            self.assertEqual(rows[0]['NAICS'],'11');self.assertEqual(len(columns),28)

    def catalogue(self,root):
        p=root/'catalogue.csv'
        with p.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['table_id','family','year','quarter','source_url','denominator']);w.writeheader();w.writerow(dict(table_id='Example',family='actual',year='2024',quarter='Q2',source_url='https://example.invalid',denominator='fixture only'))
        return p
    def test_missing_inputs_return_incomplete_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);r=a.run_data_audit(catalogue=self.catalogue(root),output_root=root/'out')
            self.assertEqual((r['status'],r['exit_code'],r['development']['status']),('INCOMPLETE',2,'BLOCKED'))
    def test_bad_input_hash_returns_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'data_cleaned').mkdir();(root/a.DEVELOPMENT).write_text('artificial')
            r=a.run_data_audit(source_root=root,catalogue=self.catalogue(root),output_root=root/'out')
            self.assertEqual((r['status'],r['exit_code']),('FAILED',1))
    def test_repeat_outputs_are_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);cat=self.catalogue(root);out=root/'out'
            a.run_data_audit(catalogue=cat,output_root=out);before={p.name:p.read_bytes() for p in out.iterdir()}
            a.run_data_audit(catalogue=cat,output_root=out);self.assertEqual(before,{p.name:p.read_bytes() for p in out.iterdir()})

class MetadataTests(unittest.TestCase):
    def metadata(self, root):
        # This fixture contains definitions only, with no observed outcomes.
        folder=root/'data_raw';folder.mkdir()
        p=folder/'33100825_MetaData.csv'
        p.write_text('Cube Title,Other\nSynthetic title,fixture\nDimension ID,Dimension name\n1,Geography\n2,Response\n')
        return {'table_id':'33100825','metadata_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                'title':'Synthetic title','dimensions':'Geography; Response'}
    def test_metadata_definitions_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);entry=self.metadata(root);r=a.audit_metadata(root,entry)
            self.assertEqual(r['status'],'PASSED');self.assertFalse(r['raw_outcomes_read'])
            self.assertTrue(r['raw_data_key_status'].startswith('BLOCKED'))
    def test_unknown_metadata_rejected_before_io(self):
        with patch.object(Path,'read_bytes',side_effect=AssertionError('must not read')):
            with self.assertRaises(ValueError):a.audit_metadata('/unused',{'table_id':'../outcomes'})
    def test_metadata_hash_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);entry=self.metadata(root);entry['metadata_sha256']='incorrect'
            with self.assertRaises(ValueError):a.audit_metadata(root,entry)
    def test_metadata_title_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);entry=self.metadata(root);entry['title']='different'
            with self.assertRaises(ValueError):a.audit_metadata(root,entry)
    def test_metadata_dimensions_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);entry=self.metadata(root);entry['dimensions']='Geography'
            with self.assertRaises(ValueError):a.audit_metadata(root,entry)
    def test_metadata_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);entry=self.metadata(root);p=root/'data_raw'/'33100825_MetaData.csv'
            p.unlink();p.symlink_to(root/'missing')
            with self.assertRaises(ValueError):a.audit_metadata(root,entry)
    def test_null_eligibility_fails_cleanly(self):
        r=fixture();r['core_AD']=None
        self.assertEqual(a.audit_records([r],list(a.COLUMNS),development=True)['status'],'FAILED')

class SourceTests(unittest.TestCase):
    def contract(self):
        return {'table_id':'33100825','family':'actual','access':'pre2026_observations',
                'reference_years':['2024'],'columns':['REF_DATE','GEO','Response','UOM','SCALAR_FACTOR','VALUE','STATUS'],
                'keys':['REF_DATE','GEO','Response','UOM','SCALAR_FACTOR']}
    def row(self,**changes):
        r=dict(REF_DATE='2024',GEO='Ontario',Response='Yes',UOM='Percent',SCALAR_FACTOR='units',VALUE='0',STATUS='A');r.update(changes);return r
    def audit(self,rows):
        c=self.contract();return a.audit_source_rows(iter(rows),c['columns'],c)
    def test_source_response_grain(self):
        r=self.audit([self.row(),self.row(Response='No')]);self.assertEqual(r['status'],'PASSED_STRUCTURAL')
    def test_source_duplicate_key(self):self.assertEqual(self.audit([self.row(),self.row(VALUE='1')])['duplicate_key_excess_rows'],1)
    def test_source_missing_distinct_from_zero(self):
        r=self.audit([self.row(),self.row(Response='No',VALUE='',STATUS='F')]);v=next(c for c in r['columns'] if c['column']=='VALUE')
        self.assertEqual((v['numeric_zero_n'],v['blank_n']),(1,1));self.assertEqual(r['status'],'PASSED_STRUCTURAL')
    def test_source_suppressed_numeric_rejected(self):self.assertEqual(self.audit([self.row(STATUS='F')])['status'],'FAILED')
    def test_source_unexpected_year_rejected(self):self.assertEqual(self.audit([self.row(REF_DATE='2026')])['status'],'FAILED')
    def test_source_nonfinite_rejected(self):self.assertEqual(self.audit([self.row(VALUE='NaN')])['status'],'FAILED')
    def test_source_wrong_unit_rejected(self):self.assertEqual(self.audit([self.row(UOM='Number')])['status'],'FAILED')
    def test_source_malformed_row(self):
        r=self.row();r['VALUE']=None;self.assertEqual(self.audit([r])['malformed_rows'],1)
    def test_source_2026_rejected_before_io(self):
        c=self.contract();c['table_id']='33101167'
        with patch.object(Path,'read_bytes',side_effect=AssertionError('no I/O')):
            with self.assertRaises(ValueError):a.audit_source('/unused',c)
    def test_source_contract_cannot_expand_year_access(self):
        c=self.contract();c['reference_years']=['2026']
        with patch.object(Path,'read_bytes',side_effect=AssertionError('no I/O')):
            with self.assertRaises(ValueError):a.audit_source('/unused',c)
    def test_source_manifest_requires_unique_complete_scope(self):
        with self.assertRaises(ValueError):a.audit_source_contracts(None,[self.contract()])
    def test_source_hash_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'data_raw').mkdir()
            (root/'data_raw/33100825.csv').write_text('fixture');(root/'data_raw/33100825.zip').write_text('fixture')
            c=self.contract();c.update(csv_sha256='wrong',zip_sha256='wrong')
            with self.assertRaises(ValueError):a.audit_source(root,c)

class SharedInterfaceTests(unittest.TestCase):
    def make_source(self, root, layout='data/raw'):
        c=SourceTests().contract();folder=root/layout;folder.mkdir(parents=True)
        path=folder/'33100825.csv'
        with path.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=c['columns']);w.writeheader();w.writerow(SourceTests().row())
        c['csv_sha256']=hashlib.sha256(path.read_bytes()).hexdigest();c['zip_sha256']='ZIP not included in fixture'
        return c
    def test_registry_fixed_seventeen_sources(self):
        r=a.source_registry();self.assertEqual(set(r),a.SOURCE_IDS)
    def test_public_loader_team_layout_without_zip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=self.make_source(root)
            with a.load_table(c['table_id'],source_root=root,registry={c['table_id']:c}) as reader:
                rows=list(reader)
            self.assertEqual(rows[0]['VALUE'],'0');self.assertEqual(rows[0]['GEO'],'Ontario')
    def test_public_loader_archive_layout_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=self.make_source(root,'data_raw')
            with a.load_table(c['table_id'],source_root=root,registry={c['table_id']:c},raw_subdir='data_raw') as reader:
                self.assertEqual(len(list(reader)),1)
    def test_no_silent_layout_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=self.make_source(root,'data_raw')
            with self.assertRaises(FileNotFoundError):
                with a.load_table(c['table_id'],source_root=root,registry={c['table_id']:c}):pass
    def test_layout_traversal_rejected_before_io(self):
        with patch.object(Path,'read_bytes',side_effect=AssertionError('must not read')):
            with self.assertRaises(ValueError):a._source_path('/unused','33100825.csv',raw_subdir='../raw')
    def test_all_protected_ids_rejected_before_registry_or_io(self):
        with patch.object(a,'source_registry',side_effect=AssertionError('must not load registry')):
            for table in a.SOURCE_IDS-a.PRE2026_IDS:
                with self.assertRaises(ValueError):
                    with a.load_table(table,source_root='/unused'):pass
    def test_csv_integrity_still_mandatory_without_zip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=self.make_source(root);c['csv_sha256']='wrong'
            with self.assertRaises(ValueError):
                with a.load_table(c['table_id'],source_root=root,registry={c['table_id']:c}):pass
    def test_schema_integrity_still_mandatory_without_zip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=self.make_source(root);c['columns']=['wrong']
            with self.assertRaises(ValueError):
                with a.load_table(c['table_id'],source_root=root,registry={c['table_id']:c}):pass
    def test_csv_only_audit_reports_archive_not_checked(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=self.make_source(root)
            r=a.audit_source(root,c,raw_subdir='data/raw')
            self.assertEqual(r['status'],'PASSED_STRUCTURAL');self.assertFalse(r['archive_checked_this_run'])
    def test_explicit_archive_verification_needs_archive(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=self.make_source(root)
            with self.assertRaises(FileNotFoundError):a.audit_source(root,c,raw_subdir='data/raw',verify_archive=True)
    def test_registry_cannot_enable_protected_source(self):
        with tempfile.TemporaryDirectory() as d:
            registry=a.source_registry();registry['33101167']['access']='pre2026_observations'
            p=Path(d)/'contract.json';p.write_text(json.dumps({'sources':list(registry.values())}))
            with self.assertRaises(ValueError):a.source_registry(p)
    def test_main_caller_writes_agreed_inventory_and_retains_blocked_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=self.make_source(root);registry=a.source_registry();registry[c['table_id']]=c
            cat=root/'catalogue.csv'
            with cat.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=['table_id','family','year','quarter','source_url','denominator']);w.writeheader()
                for table,contract in registry.items():w.writerow(dict(table_id=table,family=contract['family'],year='2024',quarter='Q2',source_url='https://example.invalid',denominator='synthetic'))
            out=root/a.DEFAULT_AUDIT_OUTPUT
            report=a.run_data_audit(source_root=root,catalogue=cat,source_contracts=list(registry.values()),output_root=out)
            self.assertTrue((out/'dataset_inventory.csv').exists());self.assertEqual(report['status'],'INCOMPLETE')
            self.assertEqual(report['raw_sources_audited'],1)
            self.assertTrue(all(x['status']=='BLOCKED' for x in report['source_audits'] if x['table_id'] not in a.PRE2026_IDS))
    def test_symlink_parent_in_team_layout_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'data').symlink_to(root/'other')
            with self.assertRaises(ValueError):a._source_path(root,'33100825.csv',raw_subdir='data/raw')

if __name__=='__main__':unittest.main(verbosity=2)
