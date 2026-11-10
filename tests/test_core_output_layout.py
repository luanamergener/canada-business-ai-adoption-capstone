"""Core relocation preserves the usable, target-free handoff and its manifests."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from src import core_transitions as core
from src import core_runtime as runtime
from src import core_model_data as loader
from src import core_isolation_check as isolation

ROOT=Path(__file__).resolve().parents[1]
SAVED=ROOT/'outputs/model_results/core_handoff'
RECORD=ROOT/'data/reference/output_layout/core_migration.json'

@unittest.skipUnless(SAVED.is_dir(), 'Saved core bundle deliberately omitted from restricted CI checkout')
class SavedCoreLayoutTests(unittest.TestCase):
    def test_exact_thirteen_files_preserve_their_hashes(self):
        record=json.loads(RECORD.read_bytes())
        expected={Path(v['new_path']).relative_to(SAVED.relative_to(ROOT)).as_posix() for v in record['files'].values()}
        self.assertEqual(len(expected),13)
        self.assertEqual({p.relative_to(SAVED).as_posix() for p in SAVED.rglob('*') if p.is_file()},expected)
        for item in record['files'].values():
            self.assertEqual(hashlib.sha256((ROOT/item['new_path']).read_bytes()).hexdigest(),item['sha256'])
        self.assertFalse((ROOT/'outputs/core').exists())

    def test_both_model_package_copies_still_validate(self):
        for path in [SAVED/'model_package',SAVED/'runtime_bundle/model_package']:
            rows=loader.load_model_package(path)
            self.assertEqual(len(rows['development.csv']),156)
            self.assertEqual(len(rows['temporal_test_features.csv']),146)

    def test_standalone_runtime_bundle_integrity_still_valid(self):
        self.assertTrue(isolation.runtime_integrity(SAVED/'runtime_bundle'))

    def test_historical_core_manifest_hashes_still_resolve(self):
        manifest=json.loads((SAVED/'core_manifest.json').read_bytes())
        for name,value in manifest['output_hashes'].items():
            self.assertEqual(hashlib.sha256((SAVED/name).read_bytes()).hexdigest(),value)
        record=json.loads(RECORD.read_bytes())
        source=record['original_preparation_source']
        self.assertEqual(manifest['implementation_sha256'],source['sha256'])
        self.assertEqual(hashlib.sha256((ROOT/source['archive']).read_bytes()).hexdigest(),source['sha256'])
        self.assertEqual(manifest['model_loader_sha256'],hashlib.sha256(Path(loader.__file__).read_bytes()).hexdigest())

class CoreRoutingTests(unittest.TestCase):
    def test_default_preparation_destination_without_preparing_data(self):
        args=['core','--source-root','synthetic-unused','--restricted-dir','synthetic-unused']
        with patch.object(sys,'argv',args),patch.object(core,'build',return_value={}) as build:
            core.main()
        self.assertEqual(build.call_args.args[1],Path('outputs/model_results/core_handoff'))

    def test_default_runtime_destinations_without_exporting(self):
        with patch.object(sys,'argv',['runtime']),patch.object(runtime,'export_runtime',return_value={}) as export:
            runtime.main()
        self.assertEqual(export.call_args.args,(Path('outputs/model_results/core_handoff/model_package'),Path('outputs/model_results/core_handoff/runtime_bundle')))

    def test_current_routing_sources_match_receipt(self):
        record=json.loads(RECORD.read_bytes())
        for name,value in record['current_routing_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),value)

if __name__=='__main__':unittest.main()
