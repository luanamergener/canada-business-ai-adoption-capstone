"""Historical development evidence only; no model fitting or temporal access."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from src import provenance_reconciliation as c
from src import o1_4_nested_models as nested


class ProvenanceTests(unittest.TestCase):
    def test_numeric_roundoff_is_separate_from_keys_and_labels(self):
        a=[{'id':'one','value':'1.0','sample':'primary'}]
        b=[{'id':'one','value':'1.00000000000001','sample':'primary'}]
        self.assertEqual(c.compare_rows(a,b,['id'],['value'])['differences'],0)
        for field,value in [('id','other'),('sample','sensitivity'),('value','1.01')]:
            with self.assertRaises(ValueError):c.compare_rows(a,[dict(b[0],**{field:value})],['id'],['value'])

    def test_duplicate_and_missing_rows_fail(self):
        a=[{'id':'one','value':'1'}]
        for b in [[],a+a]:
            with self.assertRaises(ValueError):c.compare_rows(a,b,['id'])

    def test_undefined_values_are_not_zero(self):
        a=[{'id':'one','value':''}]
        self.assertEqual(c.compare_rows(a,a,['id'],['value'])['rows'],1)
        with self.assertRaises(ValueError):c.compare_rows(a,[{'id':'one','value':'0'}],['id'],['value'])

    def test_reconciliation_uses_saved_results_without_model_import(self):
        with patch.object(nested,'_load_model_module',side_effect=AssertionError('Model import forbidden')):
            history=c.reconcile_history();metrics=c.verify_nested()
        self.assertEqual(history['candidate_pairs'],208)
        self.assertEqual(history['matched_primary'],156)
        self.assertEqual(history['matched_sensitivity'],193)
        self.assertEqual(metrics['metrics_checked'],8)
        self.assertFalse(metrics['models_fitted'])

    def test_cli_report_preserves_pending_acceptance(self):
        with tempfile.TemporaryDirectory() as temporary:
            report=c.verify_provenance(Path(temporary)/'evidence')
        self.assertEqual(report['status'],'VERIFIED_PENDING_INDEPENDENT_REVIEW')
        self.assertFalse(report['workstream_closed'])
        self.assertFalse(report['execution_authorization_created'])

    def test_existing_destination_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError,'fresh'):c.verify_provenance(temporary)


if __name__=='__main__':unittest.main()
