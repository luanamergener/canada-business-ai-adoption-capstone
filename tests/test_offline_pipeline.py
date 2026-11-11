"""Offline execution order, frozen predictions, private-label boundary and real export integration.

Integration uses accepted 2024/2025 inputs and INVENTED 2026 outcomes. It is not
an independent validation of the team's real 2026 outcome values.
"""
import copy
import hashlib
import io
import json
import math
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from src import pipeline as p
from src import main as entry


class PipelineBoundaryTests(unittest.TestCase):
    def test_offline_guard_blocks_connections_and_restores_functions(self):
        before=socket.create_connection
        with p.offline():
            with self.assertRaisesRegex(RuntimeError,'network access'):
                socket.create_connection(('example.invalid',443))
            with self.assertRaisesRegex(RuntimeError,'network access'):
                socket.getaddrinfo('example.invalid',443)
        self.assertIs(socket.create_connection,before)

    def test_bad_modes_and_unknown_options_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'config.json'
            for value in [{'mode':'silent-skip'},{'schema':'wrong'},{'retune_using_2026':True},
                          {'render_figures':'yes'},{'data_mode':'download'}]:
                path.write_text(json.dumps(value))
                with self.subTest(value=value),self.assertRaises(ValueError):p.configuration(path)

    def test_private_zip_selects_exact_schema_without_extracting(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'private.zip'
            raw=b'transition_id,geography_code,industry_code,target_year,observed_percent\ncore:10:11:2025:2026,10,11,2026,12.0\n'
            with zipfile.ZipFile(path,'w') as archive:
                archive.writestr('readme.txt','Invented test fixture')
                archive.writestr('nested/scoring.csv',raw)
            data,digest=p.read_private_labels(path)
            self.assertEqual(len(data),1)
            self.assertEqual(digest,p.sha(path))
            self.assertEqual(list(Path(directory).iterdir()),[path])
            with zipfile.ZipFile(path,'w') as archive:archive.writestr('../scoring.csv',raw)
            with self.assertRaisesRegex(ValueError,'Unsafe'):p.read_private_labels(path)

    def test_ambiguous_zip_and_wrong_csv_schema_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'private.zip'
            raw=b'transition_id,geography_code,industry_code,target_year,observed_percent\ncore:10:11:2025:2026,10,11,2026,12.0\n'
            with zipfile.ZipFile(path,'w') as archive:
                archive.writestr('a.csv',raw);archive.writestr('b.csv',raw)
            with self.assertRaisesRegex(ValueError,'exactly one'):p.read_private_labels(path)
            path=Path(directory)/'bad.csv';path.write_text('id,outcome\na,SECRET_VALUE\n')
            with self.assertRaisesRegex(ValueError,'five scoring columns'):p.read_private_labels(path)

    def test_existing_entry_commands_are_still_available(self):
        with patch.object(entry,'synthetic_demo',return_value={'status':'OK','mode':'SYNTHETIC','output_dir':'unused'}):
            self.assertEqual(entry.main(['synthetic-demo','--output-dir','unused']),0)
        with patch.object(p,'run',return_value={'status':'PREFLIGHT_PASSED','mode':'full','output_dir':'unused'}) as runner:
            self.assertEqual(entry.main(['run','--check']),0)
            self.assertTrue(runner.call_args.kwargs['check_only'])


SEEDS=all((p.ROOT/path).is_file() for path in [
    *p.INPUTS.values(),p.PACKAGE+'/package_manifest.json',p.PACKAGE+'/temporal_test_features.csv',
    'outputs/tables/tableau_dashboard_provisional.csv',
    'outputs/model_results/temporal_2026/temporal_predictions.csv',
    *['outputs/tables/'+n for n in p.CONTEXT_TABLES]])


@unittest.skipUnless(SEEDS,'Complete accepted data/context cache omitted from this checkout')
class OfflineIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        if any((q/'.git').exists() for q in (cls.root,*cls.root.parents)):
            cls.tmp.cleanup()
            raise unittest.SkipTest('Set TEMP/TMP to a directory outside Git before running private-boundary fixtures')
        cls.labels=cls.root/'INVENTED_LABELS_ONLY.csv'
        features=p.rows(p.ROOT/p.PACKAGE/'temporal_test_features.csv')
        p.write_csv(cls.labels,[{'transition_id':r['transition_id'],'geography_code':r['geography_code'],
            'industry_code':r['industry_code'],'target_year':'2026',
            'observed_percent':r['prior_q2_adoption_percent']} for r in features])
        cls.cfg=dict(p.DEFAULTS,private_labels=str(cls.labels),output_parent=str(cls.root/'runs'),render_figures=False)
        cls.before={str(q):p.sha(q) for base in ('outputs','data/processed') for q in (p.ROOT/base).rglob('*') if q.is_file()}
        cls.events=[];cls.labels_seen=False
        real_reader=p.read_private_labels
        real_freeze=p.frozen_predictions
        from src import predictive_modeling as model
        original_factory=model.build_candidate_pipeline
        def pipeline_factory(*args,**kwargs):
            if cls.labels_seen:raise AssertionError('A model was built after seeing 2026 outcomes')
            return original_factory(*args,**kwargs)
        def freeze(*args):
            result=real_freeze(*args)
            cls.events.append('predictions_frozen');cls.frozen_path=result[0]
            cls.prediction_hash=result[1]['prediction_sha256']
            return result
        def read_labels(path):
            if cls.events!=['predictions_frozen']:raise AssertionError('Private labels opened before predictions froze')
            if p.sha(cls.frozen_path)!=cls.prediction_hash:raise AssertionError('Unbound predictions')
            cls.labels_seen=True;cls.events.append('private_labels_opened')
            return real_reader(path)
        with patch.object(p,'read_private_labels',side_effect=read_labels), \
             patch.object(p,'frozen_predictions',side_effect=freeze), \
             patch.object(model,'build_candidate_pipeline',side_effect=pipeline_factory):
            cls.report=p.run(cls.cfg)
        cls.output=Path(cls.report['output_dir'])

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_all_stages_finish_in_order_and_predictions_precede_labels(self):
        self.assertEqual(self.report['status'],'COMPLETED_FULL_REPRODUCTION')
        self.assertTrue(all(r['status']=='COMPLETED' for r in self.report['stages']))
        self.assertEqual(self.events,['predictions_frozen','private_labels_opened'])
        self.assertFalse(self.report['model_selection_used_2026'])

    def test_original_results_and_inputs_are_not_overwritten(self):
        self.assertEqual({name:p.sha(name) for name in self.before},self.before)
        self.assertFalse(self.labels.is_relative_to(self.output))

    def test_2026_predictions_reproduce_saved_numeric_results(self):
        expected={(r['transition_id'],r['model']):r for r in p.rows(p.ROOT/'outputs/model_results/temporal_2026/temporal_predictions.csv')}
        actual=p.rows(self.output/'tables/temporal_predictions.csv')
        self.assertEqual(len(actual),438)
        self.assertEqual({(r['transition_id'],r['model']) for r in actual},set(expected))
        for r in actual:
            self.assertTrue(math.isclose(float(r['predicted_percent']),float(expected[r['transition_id'],r['model']]['predicted_percent']),rel_tol=1e-10,abs_tol=1e-9))
            self.assertNotIn('observed_percent',r)

    def test_nested_fit_and_annual_samples_match_the_research_question(self):
        metrics=p.rows(self.output/'tables/o1_4_nested_model_metrics.csv')
        self.assertEqual(len(metrics),8)
        full=next(r for r in metrics if r['sample']=='primary_AD' and r['model']=='M3')
        self.assertAlmostEqual(float(full['r2']),.646539,places=5)
        annual=p.rows(self.output/'tables/provisional_descriptive_year_primary_AD.csv')
        self.assertEqual({r['Year']:int(r['eligible_n']) for r in annual},{'2024':194,'2025':167})

    def test_scoring_writes_only_aggregates_and_invented_persistence_is_exact(self):
        data=p.rows(self.output/'tables/temporal_metrics.csv')
        row=next(r for r in data if r['dimension']=='pooled' and r['model']=='persistence')
        self.assertEqual(float(row['mae_pp']),0)
        receipt=json.loads((self.output/'validation/scoring_receipt.json').read_bytes())
        self.assertTrue(receipt['labels_opened_after_prediction_freeze'])
        self.assertFalse(receipt['row_level_outcomes_exported'])
        for file in self.output.rglob('*.csv'):
            if file.name in ('temporal_predictions.csv','temporal_metrics.csv','temporal_baseline_comparisons.csv'):
                self.assertNotIn('observed_percent',p.rows(file)[0])

    def test_context_reuse_is_explicit_and_run_manifest_binds_exports(self):
        lineage=json.loads((self.output/'validation/export_lineage.json').read_bytes())
        self.assertTrue(all(r['status']=='REUSED_CACHED_CONTEXT' for r in lineage['context']))
        report=json.loads((self.output/'validation/pipeline_manifest.json').read_bytes())
        for name,digest in report['files_sha256'].items():self.assertEqual(p.sha(self.output/name),digest)

    def test_read_only_preflight_does_not_open_outcomes_or_create_run(self):
        cfg=dict(self.cfg,output_parent=str(self.root/'not-created'))
        with patch.object(p,'read_private_labels',side_effect=AssertionError('Outcomes opened')):
            result=p.run(cfg,check_only=True)
        self.assertEqual(result['status'],'PREFLIGHT_PASSED')
        self.assertFalse((self.root/'not-created').exists())

    def test_predict_only_cannot_silently_score(self):
        cfg=dict(self.cfg,mode='predict-only',private_labels=None)
        with patch.object(p,'read_private_labels',side_effect=AssertionError('Outcomes opened')):
            result=p.preflight(cfg)
        self.assertIsNone(result['label_path'])

    def test_preflight_rejects_missing_private_labels_and_source_overlap(self):
        with self.assertRaisesRegex(ValueError,'needs the private'):
            p.preflight(dict(self.cfg,private_labels=None))
        with self.assertRaisesRegex(ValueError,'separate run parent'):
            p.preflight(dict(self.cfg,output_parent='outputs/model_results/another-run'))

    def test_raw_adapter_rebuild_must_match_the_accepted_release(self):
        from contextlib import contextmanager
        import pandas as pd
        from src import data_audit as audit
        from src import build_development_panel as builder
        cfg=dict(self.cfg,data_mode='raw',source_root=str(self.root))
        plan=p.preflight(cfg)
        panel=pd.read_csv(plan['inputs']['panel_path'],dtype={'GEO':str,'NAICS':str})
        lineage=pd.read_csv(plan['inputs']['lineage_path'],dtype=str,keep_default_na=False)
        @contextmanager
        def fake_source(*args,**kwargs):yield iter([{'fixture':'invented source stand-in'}])
        with tempfile.TemporaryDirectory() as directory:
            stage=Path(directory);(stage/'tables').mkdir();(stage/'validation').mkdir()
            with patch.object(audit,'load_table',side_effect=fake_source) as load, \
                 patch.object(audit,'audit_source_rows',return_value={'status':'PASSED_STRUCTURAL'}), \
                 patch.object(builder,'assemble',return_value=(panel,lineage,[])):
                p.prepare_data(plan,cfg,stage)
            self.assertEqual([call.args[0] for call in load.call_args_list],['33100825','33101004'])
            receipt=json.loads((stage/'validation/preparation.json').read_bytes())
            self.assertTrue(receipt['raw_sources_rebuilt'])

    def test_corrupt_frozen_predictions_stop_before_private_outcomes(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'predictions.csv';path.write_bytes(b'changed')
            with patch.object(p,'read_private_labels',side_effect=AssertionError('Private outcomes opened')):
                with self.assertRaisesRegex(ValueError,'changed after freezing'):
                    p.score_frozen(path,{'prediction_sha256':'0'*64},self.labels,Path(directory))

if __name__=='__main__':unittest.main()
