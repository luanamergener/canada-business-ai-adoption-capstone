"""Independent development profile; integrated dependencies are explicit."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from src import closure_verification as c
from src import main as shared
from src import predictive_modeling as modeling


class DevelopmentClosureTests(unittest.TestCase):
    def test_default_profile_never_fits_and_declares_deferred_dependencies(self):
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(modeling,'run_predictive_modeling',side_effect=AssertionError('Refit forbidden')), \
             patch.object(modeling,'fit_linear_handoff',side_effect=AssertionError('Refit forbidden')), \
             patch.object(modeling,'evaluate_candidate',side_effect=AssertionError('Refit forbidden')):
            result=c.verify_closure(Path(temporary)/'review')
        self.assertEqual(result['profile'],'development')
        self.assertFalse(result['new_project_data_model_fitting'])
        self.assertFalse(result['workstream_closed'])
        self.assertIn('PR27 O1.4',result['deferred_to_integrated_profile'])

    def test_integrated_dependencies_cannot_be_implicitly_skipped(self):
        with patch.object(c,'ROOT',Path('missing-test-only-root')):
            with self.assertRaisesRegex(ValueError,'no implicit skip'):c.require_integrated_dependencies()

    def test_protected_path_is_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);contract=root/'contract.json'
            contract.write_text(json.dumps({'schema':'technical-closure-preservation-v1',
                'preserved_sha256':{'data/raw/2026.csv':'0'*64}}))
            with self.assertRaisesRegex(ValueError,'Non-development'):c.preserved_files(root,contract)

    def test_modified_preserved_bytes_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);path=root/'data/processed/invented.csv';path.parent.mkdir(parents=True)
            path.write_bytes(b'invented');contract=root/'contract.json'
            contract.write_text(json.dumps({'schema':'technical-closure-preservation-v1',
                'preserved_sha256':{'data/processed/invented.csv':hashlib.sha256(b'invented').hexdigest()}}))
            self.assertEqual(len(c.preserved_files(root,contract)),1)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Preserved bytes'):c.preserved_files(root,contract)

    def test_existing_destination_and_outcome_arguments_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError,'fresh'):c.verify_closure(temporary)
            with patch('sys.stderr'),self.assertRaises(SystemExit):
                shared.main(['verify-closure','--output-dir',temporary,'--labels','never-read'])


if __name__=='__main__':unittest.main()
