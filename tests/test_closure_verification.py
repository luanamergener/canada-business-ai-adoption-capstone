"""Saved-development verification and fail-closed input regression tests."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src import closure_verification as c
from src import main as shared
from src import predictive_modeling as modeling
from src import temporal_evaluation as temporal


class ComparisonTests(unittest.TestCase):
    def test_numeric_roundoff_is_separate_from_key_or_text_drift(self):
        a=[{'id':'one','value':'1.0','sample':'primary'}]
        b=[{'id':'one','value':'1.00000000000001','sample':'primary'}]
        self.assertEqual(c.compare_rows(a,b,['id'],['value'])['differences'],0)
        for field,value in [('id','other'),('sample','sensitivity'),('value','1.01')]:
            altered=[dict(b[0],**{field:value})]
            with self.assertRaises(ValueError):c.compare_rows(a,altered,['id'],['value'])

    def test_duplicate_and_missing_rows_fail(self):
        a=[{'id':'one','value':'1'}]
        for b in [[],a+a]:
            with self.assertRaises(ValueError):c.compare_rows(a,b,['id'])

    def test_undefined_numeric_values_are_explicit(self):
        a=[{'id':'one','value':''}]
        self.assertEqual(c.compare_rows(a,a,['id'],['value'])['rows'],1)
        with self.assertRaises(ValueError):c.compare_rows(a,[{'id':'one','value':'0'}],['id'],['value'])

    def test_preservation_rejects_protected_path_before_read(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);contract=root/'contract.json'
            contract.write_text(json.dumps({'schema':'technical-closure-preservation-v1',
                'preserved_sha256':{'data/raw/2026.csv':'0'*64}}))
            with self.assertRaisesRegex(ValueError,'Non-development'):c.preserved_files(root,contract)

    def test_changed_preserved_bytes_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);path=root/'data/processed/fixture.csv';path.parent.mkdir(parents=True)
            path.write_bytes(b'invented');contract=root/'contract.json'
            contract.write_text(json.dumps({'schema':'technical-closure-preservation-v1',
                'preserved_sha256':{'data/processed/fixture.csv':hashlib.sha256(b'invented').hexdigest()}}))
            self.assertEqual(len(c.preserved_files(root,contract)),1)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Preserved bytes'):c.preserved_files(root,contract)


class IntegrationTests(unittest.TestCase):
    def test_saved_integration_never_fits_or_calls_temporal_computation(self):
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(modeling,'run_predictive_modeling',side_effect=AssertionError('Refit forbidden')), \
             patch.object(modeling,'fit_linear_handoff',side_effect=AssertionError('Refit forbidden')), \
             patch.object(modeling,'evaluate_candidate',side_effect=AssertionError('Refit forbidden')), \
             patch.object(temporal,'predict_frozen',side_effect=AssertionError('Temporal execution forbidden')), \
             patch.object(temporal,'score_predictions',side_effect=AssertionError('Temporal execution forbidden')):
            output=Path(temporary)/'verification'
            report=c.verify_closure(output)
            self.assertEqual(report['status'],'PASSED_SAFE_TECHNICAL_VERIFICATION')
            self.assertFalse(report['new_project_data_model_fitting'])
            self.assertFalse(report['execution_authorization_created'])
            self.assertEqual(report['historical_reconciliation']['matched_primary'],156)
            self.assertEqual(report['historical_reconciliation']['matched_sensitivity'],193)
            self.assertEqual(report['visualization_panel_rows'],416)
            self.assertTrue((output/'integration_manifest.json').is_file())

    def test_existing_destination_and_temporal_arguments_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError,'fresh'):c.verify_closure(temporary)
            with patch('sys.stderr'), self.assertRaises(SystemExit):
                shared.main(['verify-closure','--output-dir',temporary,'--labels','never-read'])

    def test_stale_temporal_candidate_is_rejected_without_execution(self):
        original=c.sha
        changed={}
        def simulated_code_change(raw):
            digest=original(raw)
            module=(c.ROOT/'src/core_model_data.py').read_bytes()
            if raw==module:
                changed['checked']=True
                return '0'*64
            return digest
        with patch.object(c,'sha',side_effect=simulated_code_change):
            with self.assertRaisesRegex(ValueError,'implementation pins'):c.verify_temporal_candidate()
        self.assertTrue(changed['checked'])


if __name__=='__main__':unittest.main()
