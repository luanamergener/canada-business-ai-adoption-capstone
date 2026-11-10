"""File adapters exercised with invented features, coefficients and labels only."""
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from src import temporal_handoff as h
from src import temporal_evaluation as t
from test_temporal_evaluation import coefficients


class FileHandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.result=self.root/'development';self.result.mkdir()
        self.feature=self.root/'features.csv';self.panel=self.root/'panel.csv';self.package=self.root/'package.json'
        pairs=[(g,i) for g in t.GEO for i in t.INDUSTRY]
        self.rows=[dict(transition_id=f'core:{g}:{i}:2025:2026',geography_code=g,industry_code=i,
                       predictor_year='2025',target_year='2026',prior_q2_adoption_percent=str(k%20))
                   for k,(g,i) in enumerate(pairs[:146])]
        self.feature.write_bytes(h.csv_bytes(self.rows,h.TEST_FIELDS))
        panel=[dict(GEO=r['geography_code'],NAICS=r['industry_code'],Year='2025',
                    actual_use_pct=r['prior_q2_adoption_percent'],actual_quality='A',actual_value_state='numeric') for r in self.rows]
        self.panel.write_bytes(h.csv_bytes(panel))
        self.package.write_bytes(h.json_bytes({'schema_version':1,'features':['geography_code','industry_code','prior_q2_adoption_percent'],
                                            'files':{'temporal_test_features.csv':t.sha(self.feature.read_bytes())}}))
        self.coefs=coefficients();(self.result/'linear_coefficients.csv').write_bytes(h.csv_bytes(self.coefs))
        residuals=[dict(sample='primary_AD',transition_id=f'core:{g}:{i}:2024:2025',geography_code=g,industry_code=i,
                        observed_percent='5') for g,i in pairs[:156]]
        (self.result/'linear_residuals.csv').write_bytes(h.csv_bytes(residuals))
        (self.result/'manifest.json').write_bytes(h.json_bytes({'input_sha256':{'panel':{'sha256':t.sha(self.panel.read_bytes())}}}))
        (self.result/'model_configuration.json').write_bytes(h.json_bytes({'test_fixture_only':True}))
        self.sources={name:t.sha((self.result/name).read_bytes()) for name in
                      ['manifest.json','model_configuration.json','linear_coefficients.csv','linear_residuals.csv']}
        self.output=self.root/'prepared'
        with patch.object(t,'prepare_freeze',return_value={'source_sha256':self.sources}):
            h.prepare(result_dir=self.result,feature_path=self.feature,package_manifest=self.package,
                      panel_path=self.panel,output_dir=self.output)
        self.freeze=self.output/'temporal_bound_freeze.json'
        self.pred_record=self.root/'prediction_record.json';self.score_record=self.root/'scoring_record.json'
        self.pred_out=self.root/'predictions';self.labels=self.root/'invented_labels.csv'
        self.receipt=self.root/'reviewer-fixed-receipt.json'
        self.record=json.loads((self.output/'execution_record_TEMPLATE.json').read_bytes())
        self.record.update(status='APPROVED_FOR_THIS_EXECUTION',phase='PREDICT_ONLY',
                           member_approval_links={m:'TEST_ONLY_NOT_REAL_APPROVAL' for m in h.MEMBERS},
                           readiness_signoff_reference='TEST_ONLY',custodian_test_eligibility_reference='TEST_ONLY',
                           runtime_identity={'host':h.platform.node(),'user':h.getpass.getuser()})
        self.pred_record.write_bytes(h.json_bytes(self.record))
    def predict(self):
        return h.predict(record_path=self.pred_record,record_sha256=t.sha(self.pred_record.read_bytes()),
                         freeze_path=self.freeze,feature_path=self.feature,result_dir=self.result,output_dir=self.pred_out)
    def score_setup(self):
        self.predict();lab=[dict(transition_id=r['transition_id'],geography_code=r['geography_code'],industry_code=r['industry_code'],
                                target_year='2026',observed_percent='5') for r in self.rows]
        self.labels.write_bytes(h.csv_bytes(lab))
        record={**self.record,'phase':'SCORE_ONCE','prediction_sha256':t.sha((self.pred_out/'temporal_predictions.csv').read_bytes()),
                'label_sha256':t.sha(self.labels.read_bytes()),'scoring_receipt_path':str(self.receipt)}
        self.score_record.write_bytes(h.json_bytes(record))
    def score(self,out=None):
        return h.score(record_path=self.score_record,record_sha256=t.sha(self.score_record.read_bytes()),freeze_path=self.freeze,
                       prediction_path=self.pred_out/'temporal_predictions.csv',label_path=self.labels,
                       receipt_path=self.receipt,output_dir=out or self.root/'scored')
    def test_bound_draft_has_exact_features_and_ids_but_no_approval(self):
        packet=json.loads(self.freeze.read_bytes())
        self.assertEqual(packet['feature_sha256'],t.sha(self.feature.read_bytes()))
        self.assertEqual(len(packet['expected_ids']),146)
        self.assertFalse(packet['outcomes_accessed']);self.assertFalse(packet['predictions_generated'])
        self.assertTrue(all(v is None for v in packet['member_approval_links'].values()))
    def test_missing_approval_stops_before_feature_read(self):
        self.pred_record.write_bytes((self.output/'execution_record_TEMPLATE.json').read_bytes())
        with patch.object(h,'csv_rows',side_effect=AssertionError('No feature reads')):
            with self.assertRaisesRegex(ValueError,'approval'):self.predict()
    def test_wrong_approval_digest_rejected(self):
        with self.assertRaisesRegex(ValueError,'Hash mismatch'):
            h.authorize(self.pred_record,'0'*64,self.freeze,'PREDICT_ONLY')
    def test_missing_member_and_wrong_runtime_rejected(self):
        for edit in ['member','runtime']:
            record=json.loads(self.pred_record.read_bytes())
            if edit=='member':record['member_approval_links'][h.MEMBERS[0]]=None
            else:record['runtime_identity']['user']='not-the-user'
            self.pred_record.write_bytes(h.json_bytes(record))
            with self.assertRaises(ValueError):self.predict()
    def test_prediction_csv_438_rows_and_source_files_unchanged(self):
        before={p:p.read_bytes() for p in self.result.iterdir()}
        manifest=self.predict()
        self.assertEqual(manifest['rows'],438);self.assertFalse(manifest['outcomes_accessed'])
        self.assertEqual(len(h.csv_rows((self.pred_out/'temporal_predictions.csv').read_bytes())),438)
        for p,raw in before.items():self.assertEqual(p.read_bytes(),raw)
    def test_feature_and_coefficient_tampering_rejected(self):
        raw=self.feature.read_bytes();self.feature.write_bytes(raw+b'\n')
        with self.assertRaisesRegex(ValueError,'Hash mismatch'):self.predict()
        self.feature.write_bytes(raw)
        p=self.result/'linear_coefficients.csv';p.write_bytes(p.read_bytes()+b'\n')
        with self.assertRaisesRegex(ValueError,'Hash mismatch'):self.predict()
    def test_frozen_implementation_tampering_rejected(self):
        packet=json.loads(self.freeze.read_bytes());packet['implementation_sha256']['temporal_handoff.py']='0'*64
        self.freeze.write_bytes(h.json_bytes(packet));self.record['freeze_sha256']=t.sha(self.freeze.read_bytes())
        self.pred_record.write_bytes(h.json_bytes(self.record))
        with self.assertRaisesRegex(ValueError,'Implementation'):self.predict()
    def test_score_publishes_private_aggregates_without_row_labels(self):
        self.score_setup();result=self.score()
        self.assertEqual(result['n'],146);self.assertFalse(result['row_level_outcomes_exported'])
        files={p.name for p in (self.root/'scored').iterdir()}
        self.assertEqual(files,{'temporal_metrics_PRIVATE.csv','temporal_baseline_comparisons_PRIVATE.csv','temporal_evaluation_manifest_PRIVATE.json'})
        self.assertEqual(json.loads(self.receipt.read_bytes())['status'],'COMPLETED')
    def test_repeat_scoring_refused_even_with_different_output(self):
        self.score_setup();self.score()
        with self.assertRaises(FileExistsError):self.score(self.root/'another-output')
    def test_fixed_receipt_path_enforced(self):
        self.score_setup();self.receipt=self.root/'different-receipt.json'
        with self.assertRaisesRegex(ValueError,'fixed custodian'):self.score()
        self.assertFalse(self.receipt.exists())
    def test_wrong_label_hash_consumes_attempt_and_does_not_publish(self):
        self.score_setup();self.labels.write_bytes(self.labels.read_bytes()+b'\n')
        with self.assertRaisesRegex(ValueError,'Hash mismatch'):self.score()
        self.assertEqual(json.loads(self.receipt.read_bytes())['status'],'ATTEMPT_STARTED')
        self.assertFalse((self.root/'scored').exists())
    def test_scoring_denied_before_label_read_on_wrong_phase(self):
        self.score_setup();r=json.loads(self.score_record.read_bytes());r['phase']='PREDICT_ONLY'
        self.score_record.write_bytes(h.json_bytes(r));self.labels.unlink()
        with self.assertRaisesRegex(ValueError,'approval'):self.score()
        self.assertFalse(self.receipt.exists())
    def test_changed_2025_endpoint_rejected_in_preparation(self):
        panel=h.csv_rows(self.panel.read_bytes());panel[0]['actual_use_pct']='99';self.panel.write_bytes(h.csv_bytes(panel))
        with patch.object(t,'prepare_freeze',return_value={'source_sha256':self.sources}):
            with self.assertRaisesRegex(ValueError,'Panel differs'):
                h.prepare(result_dir=self.result,feature_path=self.feature,package_manifest=self.package,
                          panel_path=self.panel,output_dir=self.root/'bad-draft')
    def test_fresh_destination_required(self):
        self.predict()
        with self.assertRaisesRegex(ValueError,'fresh'):self.predict()

    def test_complete_runtime_modules_are_pinned(self):
        self.assertEqual(set(h.implementation_hashes()),
                         {'temporal_handoff.py','temporal_evaluation.py','core_model_data.py','__init__.py'})
        packet=json.loads(self.freeze.read_bytes())
        packet['implementation_sha256']['core_model_data.py']='0'*64
        self.freeze.write_bytes(h.json_bytes(packet));self.record['freeze_sha256']=t.sha(self.freeze.read_bytes())
        self.pred_record.write_bytes(h.json_bytes(self.record))
        with self.assertRaisesRegex(ValueError,'Implementation'):self.predict()

    def test_predictions_use_the_verified_bytes_without_reopening(self):
        original=h.read_exact
        def mutate_after_verification(path,expected):
            raw=original(path,expected)
            if Path(path).name=='linear_coefficients.csv':
                rows=h.csv_rows(raw)
                for row in rows:
                    if row['term']=='intercept':row['estimate']='99'
                Path(path).write_bytes(h.csv_bytes(rows))
            return raw
        with patch.object(h,'read_exact',side_effect=mutate_after_verification):self.predict()
        rows=h.csv_rows((self.pred_out/'temporal_predictions.csv').read_bytes())
        self.assertEqual(float(rows[0]['predicted_percent']),-2)

    def test_nonfinite_prediction_stops_before_receipt_or_label_access(self):
        self.score_setup()
        path=self.pred_out/'temporal_predictions.csv';rows=h.csv_rows(path.read_bytes())
        rows[0]['predicted_percent']='nan';path.write_bytes(h.csv_bytes(rows,h.PREDICTION_FIELDS))
        record=json.loads(self.score_record.read_bytes());record['prediction_sha256']=t.sha(path.read_bytes())
        self.score_record.write_bytes(h.json_bytes(record));self.labels.unlink()
        with self.assertRaisesRegex(ValueError,'Invalid prediction/tolerance'):self.score()
        self.assertFalse(self.receipt.exists())

    def test_private_label_path_inside_checkout_is_rejected_before_open(self):
        self.score_setup();self.labels=h.ROOT/'never-opened-test-labels.csv'
        with self.assertRaisesRegex(ValueError,'Private labels'):self.score()
        self.assertFalse(self.receipt.exists())

    def test_unexpected_frozen_source_path_is_rejected(self):
        packet=json.loads(self.freeze.read_bytes())
        packet['source_sha256']['../unexpected.csv']='0'*64
        self.freeze.write_bytes(h.json_bytes(packet));self.record['freeze_sha256']=t.sha(self.freeze.read_bytes())
        self.pred_record.write_bytes(h.json_bytes(self.record))
        with self.assertRaisesRegex(ValueError,'file inventory'):self.predict()

if __name__=='__main__':unittest.main()
