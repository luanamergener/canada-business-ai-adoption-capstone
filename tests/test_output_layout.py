"""Layout routing preserves original evidence and never remaps upstream snapshots."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from src import output_layout as layout
from src import o1_4_evidence as evidence

class OutputLayoutTests(unittest.TestCase):
    def test_all_saved_outputs_keep_original_hashes(self):
        import json
        record=json.loads((layout.ROOT/'data/reference/output_layout/analysis_migration.json').read_bytes())
        self.assertEqual(len(record['outputs']),17)
        for old,spec in record['outputs'].items():
            path=layout.output_path(layout.ROOT,old)
            self.assertEqual(path,layout.ROOT/spec['new_path'])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),spec['sha256'])
            self.assertFalse((layout.ROOT/old).exists())

    def test_upstream_reference_paths_are_not_redirected(self):
        old='data/reference/o1_4/pr25-c31b5be/outputs/analysis/example.csv'
        self.assertEqual(layout.output_path(Path('/any-root'),old),Path('/any-root')/old)

    def test_historical_processor_hash_is_bound_to_exact_snapshot(self):
        expected=layout.HISTORICAL_PROCESSORS['o1_4_evidence.py'][1]
        self.assertEqual(layout.historical_processor_sha256(evidence.__file__),expected)
        with tempfile.TemporaryDirectory() as directory, patch.object(layout,'ROOT',Path(directory)):
            relative=layout.HISTORICAL_PROCESSORS['o1_4_evidence.py'][0]
            path=Path(directory)/relative;path.parent.mkdir(parents=True)
            path.write_bytes(b'altered')
            with self.assertRaisesRegex(ValueError,'snapshot changed'):
                layout.historical_processor_sha256(evidence.__file__)

    def test_recorded_current_routing_hashes_match_installed_code(self):
        import json
        record=json.loads((layout.ROOT/'data/reference/output_layout/analysis_migration.json').read_bytes())
        for name,value in record['routing_source_sha256'].items():
            self.assertEqual(hashlib.sha256((layout.ROOT/name).read_bytes()).hexdigest(),value)

if __name__=='__main__':unittest.main()
