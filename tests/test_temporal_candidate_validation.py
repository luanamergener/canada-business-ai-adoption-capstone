"""Validate unapproved packet metadata; no feature/outcome or scoring access."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from src import temporal_candidate_validation as c
from src import temporal_evaluation as t


class CandidateTests(unittest.TestCase):
    def test_candidate_is_unapproved_and_never_calls_temporal_computation(self):
        with patch.object(t,'predict_frozen',side_effect=AssertionError('Prediction forbidden')), \
             patch.object(t,'score_predictions',side_effect=AssertionError('Scoring forbidden')):
            result=c.verify_temporal_candidate()
        self.assertEqual(result['status'],'DRAFT_NOT_AUTHORIZED')
        self.assertFalse(result['features_or_outcomes_read'])
        self.assertTrue(result['original_draft_preserved'])

    def test_stale_runtime_pin_fails(self):
        original=c.sha
        module=(c.ROOT/'src/core_model_data.py').read_bytes()
        with patch.object(c,'sha',side_effect=lambda raw:'0'*64 if raw==module else original(raw)):
            with self.assertRaisesRegex(ValueError,'implementation pins'):c.verify_temporal_candidate()

    def test_approval_claim_in_test_fixture_fails_before_source_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);directory=root/'outputs/validation/technical_closure/temporal_candidate'
            directory.mkdir(parents=True)
            # Explicit fictional negative fixture, never a real approval record.
            packet={'status':'DRAFT_NOT_AUTHORIZED','member_approval_links':{'test member':'TEST_ONLY'}}
            (directory/'temporal_bound_freeze.json').write_text(json.dumps(packet))
            with self.assertRaisesRegex(ValueError,'unapproved'):c.verify_temporal_candidate(root)

    def test_missing_packet_fails_without_any_generation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            with self.assertRaises(FileNotFoundError):c.verify_temporal_candidate(root)
            self.assertFalse(list(root.iterdir()))


if __name__=='__main__':unittest.main()
