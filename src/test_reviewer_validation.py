"""Regression tests using temporary artificial files and published aggregates only."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import validate_deliverables as v

class ReviewerValidationTests(unittest.TestCase):
    def test_missing_fingerprint_is_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(v.check_file_fingerprint(Path(d)/'absent.txt','0'*64)['status'],'BLOCKED')

    def test_matching_artificial_file_passes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.txt';p.write_bytes(b'artificial fixture')
            self.assertEqual(v.check_file_fingerprint(p,hashlib.sha256(p.read_bytes()).hexdigest())['status'],'PASSED')

    def test_changed_artificial_bytes_fail(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.txt';p.write_bytes(b'changed')
            self.assertEqual(v.check_file_fingerprint(p,'0'*64)['status'],'FAILED')

    def test_existing_directory_does_not_certify_integrity(self):
        with tempfile.TemporaryDirectory() as d, patch.object(Path,'read_bytes',side_effect=AssertionError('Source byte access prohibited')):
            result=v.source_preflight(Path(d))
        self.assertEqual(result['status'],'BLOCKED')
        self.assertTrue(result['archive_directory_available'])
        self.assertEqual(result['verified_fingerprints'],0)

    def test_incomplete_is_non_success(self):
        self.assertEqual(v.overall_status({'a':{'status':'PASSED'},'b':{'status':'BLOCKED'}}),('INCOMPLETE',2))

    def test_failed_check_dominates_blocked(self):
        self.assertEqual(v.overall_status({'a':{'status':'FAILED'},'b':{'status':'BLOCKED'}}),('FAILED',1))

    def test_all_passed_returns_zero(self):
        self.assertEqual(v.overall_status({'a':{'status':'PASSED'}}),('PASSED',0))

    def test_safe_run_continues_independent_checks(self):
        # Substitute only the evidence-binding stage: missing source and a changed
        # historical script must never stop unrelated independent checks.
        with patch.object(v,'independent_checks',return_value={'status':'PASSED'}) as independent, patch.object(v,'notebook_binding',return_value={'status':'BLOCKED'}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(v.validate(),2)
            independent.assert_called_once()

    def test_independent_error_is_failed_not_suppressed(self):
        with patch.object(v,'independent_checks',side_effect=AssertionError('artificial check failure')), patch.object(v,'notebook_binding',return_value={'status':'BLOCKED'}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(v.validate(),1)

if __name__=='__main__':
    unittest.main(verbosity=2)
