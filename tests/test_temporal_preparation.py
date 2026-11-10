"""Official metadata, saved development and invented-outcome preparation tests.

No network request or real 2026 outcome is used. Fictional custody records and
ZIP files exist only in disposable test directories and confer no real approval.
"""
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from src import temporal_preparation as p
from src import temporal_evaluation as evaluation
from src import core_runtime as runtime
from src import core_isolation_check as isolation
from src import temporal_handoff as handoff


REFERENCE=p.ROOT/'data/reference/temporal_preparation/official_metadata'
ARCHIVED=p.ROOT/'docs/temporal_review/evidence/temporal_id_mapping_METADATA_ONLY.csv'


class PreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=(REFERENCE/'cube_metadata.json').read_bytes()
        cls.official=p.metadata_contract(cls.raw)
        cls.records,cls.inputs=p.accepted_records()
        cls.metadata=p.csv_rows(ARCHIVED.read_bytes())

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def discover(self):
        def fake(url,payload=None):
            if payload is not None:return self.raw
            pid=url.split('/')[-2]
            return p.json_bytes({'status':'SUCCESS','object':p.BASE+f'/n1/tbl/csv/{pid}-eng.zip'})
        p.acquire_metadata(self.root/'metadata',fake)
        return self.root/'metadata'

    def authorization(self,metadata_dir):
        # Explicit fiction for the mocked synthetic-source tests only.
        record={'schema':'temporal-source-preparation-authorization-v1','status':'APPROVED_FOR_THIS_PREPARATION',
                'phase':'TRUSTED_SOURCE_PREPARATION','table_id':'33101167','synthetic_fixture':True,
                'runtime_identity':{'host':p.platform.node(),'user':p.getpass.getuser()},
                'custodian':'SYNTHETIC_TEST_CUSTODIAN','custody_acceptance_reference':'https://example.invalid/TEST_ONLY',
                'source_access_authorization_reference':'https://example.invalid/TEST_ONLY',
                'metadata_manifest_sha256':p.digest((metadata_dir/'acquisition_manifest.json').read_bytes()),
                'prediction_authorized':False,'scoring_authorized':False}
        path=self.root/'FICTIONAL_TEST_AUTHORIZATION.json';path.write_bytes(p.json_bytes(record))
        return path,p.digest(path.read_bytes())

    def invented_zip(self,modify=None):
        archived={(r['geography_code'],r['industry_code']):r for r in self.metadata}
        rows=[];obj=self.official['33101167']
        for g,label in p.coverage.GEOGRAPHIES.items():
            for i,industry in p.coverage.INDUSTRIES.items():
                flag=archived.get((g,i),{}).get('target_quality_flag','A')
                row={'REF_DATE':'2026','GEO':label,'DGUID':f'2021A0002{g}',
                     'Business characteristics':f'{industry} [{i}]',p.coverage.MEASURE:p.coverage.RESPONSE,
                     'UOM':'Percent','SCALAR_FACTOR':'units','SCALAR_ID':'0',
                     'VALUE':'' if flag in {'F','..'} else '7','STATUS':flag,
                     'COORDINATE':f"{obj['geographies'][g]['memberId']}.{obj['industries'][i]['memberId']}.1"}
                rows.append(row)
        if modify:modify(rows)
        meta=[['title'],['Synthetic second quarter of 2026']]
        meta += [['1',v,f'[{k}]','','1'] for k,v in p.coverage.GEOGRAPHIES.items()]
        meta += [['2',v,f'[{k}]','','1'] for k,v in p.coverage.INDUSTRIES.items()]
        text=io.StringIO();__import__('csv').writer(text,lineterminator='\n').writerows(meta)
        output=io.BytesIO()
        with zipfile.ZipFile(output,'w') as z:
            z.writestr('33101167.csv',p.csv_bytes(rows,tuple(rows[0])))
            z.writestr('33101167_MetaData.csv',text.getvalue().encode())
        return output.getvalue()

    def private_source(self,modify=None):
        metadata=self.discover();auth,h=self.authorization(metadata)
        p.acquire_private_source(metadata,self.root/'private-source',authorization=auth,authorization_sha256=h,
                                 transport=lambda url:self.invented_zip(modify))
        return metadata,auth,h

    def test_official_metadata_contract_is_actual_q2_and_three_cycles(self):
        self.assertEqual(set(self.official),set(p.TABLES.values()))
        obj=self.official['33101167']
        self.assertIn('April 1 to May 6, 2026',obj['collection_note'])
        self.assertEqual(obj['release_time'],'2026-05-27T08:30')
        self.assertEqual((len(obj['geographies']),len(obj['industries']),obj['unit_code']),(13,16,239))

    def test_planned_use_or_wrong_quarter_rejected(self):
        x=json.loads(self.raw);x[-1]['object']['cubeTitleEn']='Planned use, third quarter of 2026'
        with self.assertRaisesRegex(ValueError,'construct'):p.metadata_contract(p.json_bytes(x))

    def test_wrong_product_reference_year_and_unit_rejected(self):
        for field,value in [('productId','33101207'),('cubeStartDate','2025-01-01')]:
            x=json.loads(self.raw);x[-1]['object'][field]=value
            with self.assertRaises(ValueError):p.metadata_contract(p.json_bytes(x))
        x=json.loads(self.raw);x[-1]['object']['dimension'][2]['member'][0]['memberUomCode']=1
        with self.assertRaisesRegex(ValueError,'percent'):p.metadata_contract(p.json_bytes(x))

    def test_duplicate_official_members_rejected(self):
        x=json.loads(self.raw);d=x[-1]['object']['dimension'][0];d['member'].append(copy.deepcopy(d['member'][1]))
        with self.assertRaisesRegex(ValueError,'Duplicate'):p.metadata_contract(p.json_bytes(x))

    def test_metadata_acquisition_fetches_no_outcome_zip(self):
        calls=[]
        def fake(url,payload=None):
            calls.append(url)
            if payload is not None:return self.raw
            pid=url.split('/')[-2];return p.json_bytes({'status':'SUCCESS','object':p.BASE+f'/n1/tbl/csv/{pid}-eng.zip'})
        result=p.acquire_metadata(self.root/'metadata',fake)
        self.assertFalse(result['outcome_sources_downloaded'])
        self.assertEqual(len(calls),4);self.assertTrue(all(not x.endswith('.zip') for x in calls))
        p.load_metadata(self.root/'metadata')

    def test_unofficial_redirect_or_download_locator_rejected(self):
        for url in ('http://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata',
                    'https://example.invalid/n1/tbl/csv/33101167-eng.zip',
                    p.WDS+'getDataFromVectorsAndLatestNPeriods'):
            with self.assertRaises(ValueError):p.official_url(url)
        with self.assertRaises(ValueError):p.OfficialRedirect().redirect_request(None,None,302,'',{},'https://example.invalid')
        with self.assertRaisesRegex(ValueError,'locator'):
            p.acquire_metadata(self.root/'invalid',lambda url,payload=None:self.raw if payload else p.json_bytes({'status':'SUCCESS','object':'https://example.invalid'}))
        self.assertFalse((self.root/'invalid').exists())

    def test_metadata_tampering_fails(self):
        metadata=self.discover();(metadata/'cube_metadata.json').write_bytes(self.raw+b' ')
        with self.assertRaisesRegex(ValueError,'hash'):p.load_metadata(metadata)

    def test_metadata_without_success_never_publishes(self):
        with self.assertRaises(ValueError):p.acquire_metadata(self.root/'bad',lambda *a:p.json_bytes([]))
        self.assertFalse((self.root/'bad').exists())

    def test_head_probe_never_reads_observation_body(self):
        class Response:
            status=200
            headers={'Content-Type':'application/zip','Content-Length':'123'}
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def geturl(self):return p.BASE+'/n1/tbl/csv/33101167-eng.zip'
            def read(self,*args):raise AssertionError('Outcome body must not be read')
        with patch.object(p.urllib.request,'build_opener') as opener:
            opener.return_value.open.return_value=Response()
            result=p.inspect_download_headers(p.BASE+'/n1/tbl/csv/33101167-eng.zip')
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(request.get_method(),'HEAD')
        self.assertFalse(result['observation_body_requested'])

    def test_no_preparation_authorization_stops_before_network_or_inputs(self):
        with patch.object(p,'fetch',side_effect=AssertionError('No network')),patch.object(p,'load_metadata',side_effect=AssertionError('No metadata')):
            with self.assertRaisesRegex(ValueError,'record required'):
                p.acquire_private_source('missing',self.root/'private')
            with self.assertRaisesRegex(ValueError,'record required'):
                p.prepare_private_outcomes('missing','missing',self.root/'public',self.root/'labels')

    def test_wrong_authorization_phase_runtime_or_scope_rejected(self):
        metadata=self.discover();auth,h=self.authorization(metadata)
        original=json.loads(auth.read_bytes())
        for field,value in [('phase','SCORE_ONCE'),('runtime_identity',{'host':'fictional','user':'other'}),('scoring_authorized',True)]:
            record={**original,field:value};auth.write_bytes(p.json_bytes(record))
            with self.assertRaises(ValueError):p.authorize_preparation(auth,p.digest(auth.read_bytes()))

    def test_authorization_version_mismatch_stops_before_download(self):
        metadata=self.discover();auth,h=self.authorization(metadata)
        record=json.loads(auth.read_bytes());record['metadata_manifest_sha256']='0'*64;auth.write_bytes(p.json_bytes(record))
        with self.assertRaisesRegex(ValueError,'version'):
            p.acquire_private_source(metadata,self.root/'private',authorization=auth,authorization_sha256=p.digest(auth.read_bytes()),
                                     transport=lambda *a:(_ for _ in ()).throw(AssertionError('No download')))

    def test_private_outputs_cannot_be_inside_git_or_public_metadata(self):
        with self.assertRaisesRegex(ValueError,'Git'):p.outside_git(p.ROOT/'outputs/private')
        metadata=self.discover();auth,h=self.authorization(metadata)
        with self.assertRaisesRegex(ValueError,'overlaps'):
            p.acquire_private_source(metadata,metadata/'private',authorization=auth,authorization_sha256=h)

    def test_accepted_input_validation_is_no_fit_and_exact(self):
        self.assertEqual(len(self.records),416);self.assertEqual(len(self.inputs),3)
        self.assertEqual(len(p.core.make_transitions(self.records)['development']),156)

    def test_archived_counts_are_computed_not_imposed(self):
        features,mapping,excluded,counts=p.reconcile_metadata(self.records,self.metadata,self.official['33101167'])
        self.assertEqual((counts['eligible_2025'],counts['retained'],counts['excluded_from_eligible_2025']),(167,146,21))
        self.assertEqual(counts['exclusion_quality_counts'],{'E':11,'F':10})
        self.assertEqual(len(features),len({r['transition_id'] for r in features}))
        self.assertTrue(all(tuple(r)==p.model.TEST_FIELDS for r in features))

    def test_valid_count_drift_is_reported_instead_of_forced(self):
        metadata=copy.deepcopy(self.metadata)
        row=next(r for r in metadata if r['target_quality_flag']=='E');row['target_quality_flag']='A'
        result=p.reconcile_metadata(self.records,metadata,self.official['33101167'])[-1]
        self.assertEqual((result['retained'],result['excluded_from_eligible_2025'],result['expected_prediction_rows']),(147,20,441))

    def test_metadata_duplicates_missing_ids_and_outcome_columns_rejected(self):
        cases=[self.metadata+[copy.deepcopy(self.metadata[0])],self.metadata[1:],
               [{**r,'target_q2_adoption_percent':'TEST_ONLY'} for r in self.metadata]]
        for rows in cases:
            with self.assertRaises(ValueError):p.reconcile_metadata(self.records,rows,self.official['33101167'])

    def test_metadata_coordinate_dguid_direction_and_flag_contradictions_rejected(self):
        for field,value in [('target_source_coordinate','wrong'),('target_source_dguid','wrong'),('target_year','2025'),
                            ('target_numeric_available','False'),('transition_id','wrong')]:
            rows=copy.deepcopy(self.metadata);rows[0][field]=value
            with self.assertRaises(ValueError):p.reconcile_metadata(self.records,rows,self.official['33101167'])

    def test_combined_industry_and_geo_label_normalization(self):
        self.assertEqual(p.normalized_code('31–33',p.coverage.INDUSTRIES),'31-33')
        self.assertEqual(p.normalized_code('Ontario',p.coverage.GEOGRAPHIES),'35')
        self.assertEqual(p.normalized_code('Manufacturing [31-33]',p.coverage.INDUSTRIES),'31-33')
        with self.assertRaises(ValueError):p.normalized_code('Canada',p.coverage.GEOGRAPHIES)

    def test_target_free_bundle_is_deterministic_and_existing_loader_accepts_it(self):
        metadata=self.discover()
        with patch.object(evaluation,'predict_frozen',side_effect=AssertionError('No predictions')),patch.object(evaluation,'score_predictions',side_effect=AssertionError('No scoring')):
            for name in ('first','second'):
                result=p.prepare_inputs(metadata,ARCHIVED,p.digest(ARCHIVED.read_bytes()),self.root/name)
                self.assertTrue(result['frozen_adapter_compatible']);self.assertFalse(result['outcomes_read'])
        first=self.root/'first';second=self.root/'second'
        self.assertEqual({str(x.relative_to(first)):x.read_bytes() for x in first.rglob('*') if x.is_file()},
                         {str(x.relative_to(second)):x.read_bytes() for x in second.rglob('*') if x.is_file()})
        loaded=p.model.load_model_package(first/'model_package')
        self.assertEqual(len(loaded['temporal_test_features.csv']),146)

    def test_changed_cohort_keeps_candidate_but_blocks_fixed_adapter(self):
        metadata=self.discover();rows=copy.deepcopy(self.metadata)
        next(r for r in rows if r['target_quality_flag']=='E')['target_quality_flag']='A'
        raw=p.csv_bytes(rows,tuple(rows[0]));path=self.root/'changed.csv';path.write_bytes(raw)
        result=p.prepare_inputs(metadata,path,p.digest(raw),self.root/'changed-output')
        self.assertFalse(result['frozen_adapter_compatible']);self.assertFalse(result['historical_counts_match'])
        self.assertEqual(len(result['ids_added']),1)

    def transfer_inputs(self):
        metadata=self.discover()
        p.prepare_inputs(metadata,ARCHIVED,p.digest(ARCHIVED.read_bytes()),self.root/'public')
        package=self.root/'public/model_package'
        result=p.ROOT/'outputs/model_results/development'
        handoff.prepare(result_dir=result,feature_path=package/'temporal_test_features.csv',
                        package_manifest=package/'package_manifest.json',
                        panel_path=p.ROOT/'data/processed/cleaned_analytical_dataset.csv',output_dir=self.root/'draft')
        return package,result,self.root/'draft/temporal_bound_freeze.json'

    def test_temporal_transfer_is_complete_but_not_authorized_or_isolated(self):
        package,result,freeze=self.transfer_inputs()
        with patch.object(evaluation,'predict_frozen',side_effect=AssertionError('No predictions')):
            info=runtime.export_temporal_runtime(package,result,freeze,self.root/'transfer')
        self.assertEqual(info['files'],15);self.assertFalse(info['execution_authorized'])
        self.assertTrue(isolation.runtime_integrity(self.root/'transfer',info['runtime_manifest_sha256']))
        with patch.object(isolation,'probe_file',side_effect=AssertionError('No file probes')),patch.object(isolation,'probe_network',side_effect=AssertionError('No network probes')):
            evidence=isolation.run_checks(self.root/'transfer',runtime.policy_template())
        self.assertEqual(evidence['status'],'NOT_VERIFIED')
        # The existing execution guard must reject a draft before opening features.
        record=self.root/'draft/execution_record_TEMPLATE.json'
        with self.assertRaisesRegex(ValueError,'execution approval'):
            handoff.predict(record_path=record,record_sha256=p.digest(record.read_bytes()),freeze_path=freeze,
                            feature_path=self.root/'DOES_NOT_EXIST',result_dir=result,output_dir=self.root/'prediction')
        self.assertFalse((self.root/'prediction').exists())

    def test_transfer_v1_backward_compatibility_and_v2_extra_or_modified_files_rejected(self):
        package,result,freeze=self.transfer_inputs()
        runtime.export_runtime(package,self.root/'v1')
        self.assertTrue(isolation.runtime_integrity(self.root/'v1'))
        runtime.export_temporal_runtime(package,result,freeze,self.root/'v2')
        extra=self.root/'v2/unauthorized.json';extra.write_text('{}')
        self.assertFalse(isolation.runtime_integrity(self.root/'v2'));extra.unlink()
        (self.root/'v2/frozen_model/linear_coefficients.csv').write_text('MODIFIED_SYNTHETIC_TEST')
        self.assertFalse(isolation.runtime_integrity(self.root/'v2'))

    def test_temporal_transfer_rejects_wrong_frozen_membership_and_package(self):
        package,result,freeze=self.transfer_inputs()
        original=json.loads(freeze.read_bytes())
        for key,value in [('expected_ids',[]),('package_manifest_sha256','0'*64),('feature_sha256','0'*64)]:
            freeze.write_bytes(p.json_bytes({**original,key:value}))
            with self.assertRaises(ValueError):runtime.export_temporal_runtime(package,result,freeze,self.root/'rejected')
            self.assertFalse((self.root/'rejected').exists())

    def test_synthetic_official_zip_end_to_end_uses_existing_transition_oracle(self):
        metadata,auth,h=self.private_source()
        with patch.object(evaluation,'predict_frozen',side_effect=AssertionError('No predictions')),patch.object(evaluation,'score_predictions',side_effect=AssertionError('No scoring')):
            result=p.prepare_private_outcomes(metadata,self.root/'private-source',self.root/'public',self.root/'private-labels',
                                              authorization=auth,authorization_sha256=h)
        self.assertEqual(result['counts']['retained'],146)
        private=json.loads((self.root/'private-labels/private_outcome_manifest.json').read_bytes())
        self.assertEqual(private['label_rows'],146);self.assertFalse(private['prediction_or_scoring_performed'])
        labels=p.csv_rows((self.root/'private-labels'/private['label_file']).read_bytes())
        self.assertEqual(tuple(labels[0]),p.SCORING_LABEL_FIELDS)
        # Invented predictions and outcomes only: verify the existing scorer's
        # label interface without running its real-data execution adapter.
        one=labels[0]
        synthetic=[{'transition_id':one['transition_id'],'geography_code':one['geography_code'],
                    'industry_code':one['industry_code'],'predictor_year':'2025','target_year':'2026',
                    'prior_q2_adoption_percent':'1','sample':'primary_AD','model':model,
                    'predicted_percent':'7','prediction_below_zero':False,'prediction_above_100':False,
                    'range_tolerance_pp':1e-10} for model in evaluation.MODELS]
        scores=evaluation.score_predictions(synthetic,[one],[one['transition_id']])
        self.assertTrue(all(r['n']==1 and r['mae_pp']==0 for r in scores['metrics']))
        public=json.loads((self.root/'public/preparation_manifest.json').read_bytes())
        self.assertTrue(public['outcomes_read_in_separate_source_preparation'])
        self.assertNotIn('label_sha256',public)

    def test_private_validation_rejects_duplicates_units_nonfinite_and_sanitizes_errors(self):
        mutations=[lambda rows:rows.append(dict(rows[0])),lambda rows:rows[0].update(UOM='Number'),
                   lambda rows:rows[0].update(VALUE='SECRET_INVALID_TEST_VALUE')]
        for number,change in enumerate(mutations):
            metadata,auth,h=self.private_source(change)
            with self.assertRaisesRegex(ValueError,'Private official source validation failed') as raised:
                p.prepare_private_outcomes(metadata,self.root/'private-source',self.root/f'public{number}',self.root/f'labels{number}',
                                          authorization=auth,authorization_sha256=h)
            self.assertNotIn('SECRET',str(raised.exception));self.assertFalse((self.root/f'public{number}').exists())
            # Each next synthetic acquisition uses a new isolated test directory.
            if number<2:
                self.tmp.cleanup();self.setUp()

    def test_fresh_destinations_and_safe_zip_paths_enforced(self):
        with self.assertRaises(ValueError):p.publish(self.root,{'test.json':b'{}'})
        with self.assertRaises(ValueError):p.publish(self.root/'new',{'../escape':b'bad'})

    def test_missing_measure_rows_do_not_silently_become_a_zero_sample(self):
        metadata,auth,h=self.private_source(lambda rows:[r.update({p.coverage.MEASURE:'WRONG_TEST_MEASURE'}) for r in rows])
        with self.assertRaisesRegex(ValueError,'Private official source validation failed'):
            p.prepare_private_outcomes(metadata,self.root/'private-source',self.root/'public',self.root/'labels',
                                      authorization=auth,authorization_sha256=h)

    def test_malicious_zip_members_are_never_extracted(self):
        metadata=self.discover();auth,h=self.authorization(metadata)
        output=io.BytesIO()
        with zipfile.ZipFile(output,'w') as z:z.writestr('../escape.csv','SYNTHETIC')
        p.acquire_private_source(metadata,self.root/'private-source',authorization=auth,authorization_sha256=h,transport=lambda url:output.getvalue())
        with self.assertRaisesRegex(ValueError,'Private official source validation failed'):
            p.prepare_private_outcomes(metadata,self.root/'private-source',self.root/'public',self.root/'labels',
                                      authorization=auth,authorization_sha256=h)
        self.assertFalse((self.root/'escape.csv').exists())


if __name__=='__main__':
    unittest.main()
