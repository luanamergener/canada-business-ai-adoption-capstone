"""Synthetic integrity regressions for accepted-parent manifest selection."""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import validate_week2_release as v

class ParentAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.validation=self.root/'validation';self.validation.mkdir()
        (self.root/'owned.txt').write_text('synthetic original')
        with (self.validation/'week1_base_manifest.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['path','sha256'],lineterminator='\n');w.writeheader();w.writerow({'path':'owned.txt','sha256':v.digest(self.root/'owned.txt')})

    def accepted(self):
        historical=self.validation/'week1_base_manifest.csv'
        (self.validation/'accepted_week1_manifest.csv').write_bytes(historical.read_bytes())
        (self.validation/'accepted_week1_version.json').write_text(json.dumps({'historical_manifest':historical.name,'historical_manifest_sha256':v.digest(historical),'accepted_manifest_sha256':v.digest(self.validation/'accepted_week1_manifest.csv')}))

    def test_legacy_manifest_is_checked_without_mutation(self):
        before=v.digest(self.validation/'week1_base_manifest.csv')
        self.assertEqual(len(v.verify_inherited_parent(self.root,self.validation)),1)
        self.assertEqual(before,v.digest(self.validation/'week1_base_manifest.csv'))

    def test_accepted_parent_preserves_historical_record(self):
        self.accepted();self.assertEqual(len(v.verify_inherited_parent(self.root,self.validation)),1)

    def test_changed_owned_bytes_fail(self):
        self.accepted();(self.root/'owned.txt').write_text('changed')
        with self.assertRaises(ValueError):v.verify_inherited_parent(self.root,self.validation)

    def test_changed_accepted_manifest_fails(self):
        self.accepted();p=self.validation/'accepted_week1_manifest.csv';p.write_text(p.read_text()+'\n')
        with self.assertRaises(ValueError):v.verify_inherited_parent(self.root,self.validation)

    def test_changed_historical_manifest_fails(self):
        self.accepted();p=self.validation/'week1_base_manifest.csv';p.write_text(p.read_text()+'\n')
        with self.assertRaises(ValueError):v.verify_inherited_parent(self.root,self.validation)

    def test_partial_accepted_record_fails(self):
        self.accepted();(self.validation/'accepted_week1_version.json').unlink()
        with self.assertRaises(ValueError):v.verify_inherited_parent(self.root,self.validation)

    def test_duplicate_inventory_fails(self):
        p=self.validation/'week1_base_manifest.csv'
        lines=p.read_text().splitlines();p.write_text('\n'.join(lines+[lines[1]])+'\n')
        with self.assertRaises(ValueError):v.verify_inherited_parent(self.root,self.validation)

    def test_traversal_path_rejected_before_hashing(self):
        p=self.validation/'week1_base_manifest.csv'
        p.write_text('path,sha256\n../outside.txt,'+'0'*64+'\n')
        with self.assertRaises(ValueError):v.verify_inherited_parent(self.root,self.validation)

    def test_symlink_member_rejected_before_hashing(self):
        p=self.root/'owned.txt';p.unlink();p.symlink_to(self.validation/'week1_base_manifest.csv')
        with self.assertRaises(ValueError):v.verify_inherited_parent(self.root,self.validation)

    def test_version_cannot_redirect_historical_read(self):
        self.accepted();p=self.validation/'accepted_week1_version.json'
        record=json.loads(p.read_text());record['historical_manifest']='../outside.txt';p.write_text(json.dumps(record))
        with self.assertRaises(ValueError):v.verify_inherited_parent(self.root,self.validation)

if __name__=='__main__':unittest.main(verbosity=2)
