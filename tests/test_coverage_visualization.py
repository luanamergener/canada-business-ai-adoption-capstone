"""Coverage semantics, provenance guards and final-size figure-export checks."""
from copy import deepcopy
from contextlib import contextmanager
import csv
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from src import coverage_visualization as coverage


def fixture_collector(family='planned',year='2024'):
    n=11 if family=='reasons' else 10 if family=='changes' else 2
    yes='Yes, business '+('used' if family=='actual' else 'plans to use')+' AI'
    members={
        '1':{str(k):{'member_id':str(k),'name':name,'classification_code':'','parent_id':''}
             for k,name in enumerate(coverage.quality.GEO_CODES,1)},
        '2':{str(k):{'member_id':str(k),'name':'Industry '+i,
                    'classification_code':'['+i+']','parent_id':''}
             for k,i in enumerate(coverage.INDUSTRIES,1)},
        '3':{str(k):{'member_id':str(k),'name':yes if k==1 and family in ('actual','planned')
                    else 'Response '+str(k),'classification_code':'','parent_id':''}
             for k in range(1,n+1)}}
    return coverage.CoverageCollector({'family':family,'reference_years':[year],
        'table_id':family+'_'+year},{'dimensions':{'1':'Geography',
            '2':'Business characteristics','3':'Response'},'members':members})


def source_row(collector,*,value='0',flag='A',response='1'):
    return {'REF_DATE':collector.year,'COORDINATE':'1.1.'+response,
        'GEO':collector.metadata['members']['1']['1']['name'],
        'Business characteristics':'Industry 11 [11]',
        'Response':collector.metadata['members']['3'][response]['name'],
        'VALUE':value,'STATUS':flag,'TERMINATED':'','UOM':'Percent'}


def all_cells():
    collectors=[fixture_collector(f,y) for f in coverage.FAMILIES for y in coverage.YEARS]
    for collector in collectors:
        collector.observe(source_row(collector))
    return coverage.build_coverage_cells(collectors)


@contextmanager
def fixture_sources():
    """Synthetic, permitted sources for output-lifecycle tests, without raw IO."""
    ids={'actual':('33100825','33101004'),'planned':('33100878','33101045'),
         'reasons':('33100879','33101046'),'changes':('33100881','33101048')}
    registry={};metadata={};rows={}
    for family in coverage.FAMILIES:
        for index,year in enumerate(coverage.YEARS):
            table=ids[family][index];collector=fixture_collector(family,year)
            collector.contract['table_id']=table
            collector.contract.update(csv_sha256='synthetic',metadata_sha256='synthetic')
            registry[table]=collector.contract;metadata[table]=collector.metadata
            rows[table]=[source_row(collector)]
    class Reader:
        fieldnames=[]
        def __init__(self,table):self.table=table
        def __iter__(self):return iter(rows[self.table])
    @contextmanager
    def loader(table,**kwargs):yield Reader(table)
    def audit(reader,columns,contract):
        return {'status':'PASSED_STRUCTURAL','row_count':sum(1 for _ in reader)}
    ref={y:{'candidate_keys':208,'source_rows':1,'numeric_available':1,
            'published_zeros':1,'quality_flags':{'A':1}} for y in coverage.YEARS}
    with patch.object(coverage.audit,'source_registry',return_value=registry), \
         patch.object(coverage.audit,'read_member_definitions',side_effect=lambda root,c:metadata[c['table_id']]), \
         patch.object(coverage.audit,'load_table',side_effect=loader), \
         patch.object(coverage.audit,'audit_source_rows',side_effect=audit), \
         patch.object(coverage,'read_reference',return_value=ref):
        yield


class CoverageSemanticsTests(unittest.TestCase):
    def test_zero_is_available_and_distinct_from_absence(self):
        c=fixture_collector();c.observe(source_row(c))
        adoption,_=coverage.build_coverage_cells([c])
        self.assertEqual(len(adoption),208)
        self.assertTrue(adoption[0]['published_zero'])
        self.assertEqual(adoption[0]['coverage_class'],'AD')
        self.assertEqual(adoption[1]['coverage_class'],'X')
        self.assertFalse(adoption[1]['numeric_available'])

    def test_E_is_numeric_but_not_AD(self):
        c=fixture_collector();c.observe(source_row(c,value='2',flag='E'))
        rows,_=coverage.build_coverage_cells([c])
        self.assertTrue(rows[0]['numeric_available'])
        self.assertEqual(rows[0]['coverage_class'],'E')

    def test_F_is_present_and_not_numeric(self):
        c=fixture_collector();c.observe(source_row(c,value='',flag='F'))
        rows,_=coverage.build_coverage_cells([c])
        self.assertTrue(rows[0]['source_row_present'])
        self.assertFalse(rows[0]['numeric_available'])
        self.assertEqual(rows[0]['coverage_class'],'F')

    def test_literal_unavailable_without_flag_is_still_unavailable(self):
        c=fixture_collector();c.observe(source_row(c,value='..',flag=''))
        rows,_=coverage.build_coverage_cells([c])
        self.assertEqual(rows[0]['coverage_class'],'..')
        self.assertEqual(rows[0]['source_quality_flag'],'')

    def test_duplicate_category_rejected(self):
        c=fixture_collector('reasons');row=source_row(c);c.observe(row)
        with self.assertRaisesRegex(ValueError,'Duplicate'):c.observe(row)

    def test_other_response_not_in_overall_yes_scope(self):
        c=fixture_collector();c.observe(source_row(c,response='2'))
        self.assertFalse(c.records)

    def test_wrong_year_rejected_before_scope(self):
        c=fixture_collector();row=source_row(c);row['REF_DATE']='2026'
        with self.assertRaisesRegex(ValueError,'year'):c.observe(row)

    def test_coordinate_label_mismatch_rejected(self):
        c=fixture_collector();row=source_row(c);row['GEO']='Ontario'
        with self.assertRaisesRegex(ValueError,'disagree'):c.observe(row)

    def test_conditional_missingness_is_segment_times_category(self):
        c=fixture_collector('reasons');c.observe(source_row(c))
        _,rows=coverage.build_coverage_cells([c]);r=rows[0]
        self.assertEqual(r['defined_response_categories'],11)
        self.assertEqual(r['observed_category_rows'],1)
        self.assertEqual(r['missing_category_rows'],10)
        self.assertEqual(r['numeric_categories'],1)
        self.assertFalse(r['numeric_complete_profile'])
        self.assertEqual(r['population_role'],'non_planners')

    def test_changes_have_their_own_population_and_denominator(self):
        c=fixture_collector('changes');_,rows=coverage.build_coverage_cells([c])
        self.assertEqual(rows[0]['population_role'],'AI_planners')
        self.assertEqual(rows[0]['denominator_rows'],10)
        self.assertEqual(rows[0]['missing_category_rows'],10)

    def test_annual_numeric_and_AD_completeness_remain_distinct(self):
        c=fixture_collector('changes')
        for k in range(1,11):c.observe(source_row(c,response=str(k),flag='E'))
        _,rows=coverage.build_coverage_cells([c])
        self.assertTrue(rows[0]['numeric_complete_profile'])
        self.assertFalse(rows[0]['AD_complete_profile'])
        self.assertEqual(rows[0]['E_categories'],10)

    def test_summary_denominators_and_scope_partitions(self):
        adoption,profiles=all_cells();rows=coverage.summarize_coverage(adoption,profiles)
        self.assertEqual(len(rows),240)
        for family,n in [('actual',1),('planned',1),('reasons',11),('changes',10)]:
            groups=[r for r in rows if r['family']==family and r['year']=='2024']
            overall=next(r for r in groups if r['grouping_level']=='overall')
            self.assertEqual(overall['denominator_estimate_rows'],208*n)
            for level,denom in [('geography',16),('industry',13)]:
                part=[r for r in groups if r['grouping_level']==level]
                self.assertTrue(all(r['denominator_segments']==denom for r in part))
                self.assertEqual(sum(r['missing_estimate_rows'] for r in part),overall['missing_estimate_rows'])
                self.assertEqual(sum(r['numeric_estimate_rows'] for r in part),overall['numeric_estimate_rows'])

    def test_duplicate_or_incomplete_segment_grid_rejected(self):
        adoption,profiles=all_cells();adoption[1]=deepcopy(adoption[0])
        with self.assertRaisesRegex(ValueError,'208 unique'):coverage.summarize_coverage(adoption,profiles)

    def test_numeric_without_grade_requires_review(self):
        adoption,profiles=all_cells();adoption[0]['coverage_class']='U'
        with self.assertRaisesRegex(ValueError,'without A-E'):coverage.summarize_coverage(adoption,profiles)

    def test_no_source_rates_in_scoped_exports(self):
        c=fixture_collector();c.observe(source_row(c,value='7.3'))
        adoption,profiles=coverage.build_coverage_cells([c])
        self.assertNotIn('7.3',json.dumps(adoption+profiles))
        self.assertNotIn('VALUE',adoption[0])


class ReconciliationAndProvenanceTests(unittest.TestCase):
    def test_W1_match_and_same_year_disagreement(self):
        adoption,_=all_cells();adoption=[r for r in adoption if r['family']=='actual']
        ref={y:{'candidate_keys':208,'source_rows':1,'numeric_available':1,
                'published_zeros':1,'quality_flags':{'A':1}} for y in coverage.YEARS}
        result=coverage.reconcile_actual(adoption,ref)
        self.assertEqual(result['2024']['status'],'MATCHED_W1_01')
        ref['2024']['published_zeros']=0
        with self.assertRaisesRegex(ValueError,'2024'):coverage.reconcile_actual(adoption,ref)

    def test_W1_flags_checked_even_if_numeric_totals_agree(self):
        adoption,_=all_cells();adoption=[r for r in adoption if r['family']=='actual']
        ref={y:{'candidate_keys':208,'source_rows':1,'numeric_available':1,
                'published_zeros':1,'quality_flags':{'E':1}} for y in coverage.YEARS}
        with self.assertRaisesRegex(ValueError,'flags'):coverage.reconcile_actual(adoption,ref)

    def test_pinned_reference_includes_only_two_years(self):
        ref=coverage.read_reference(coverage.ROOT/'validation_inputs/w1_01_2024_2025.json')
        self.assertEqual(set(ref),{'2024','2025'})
        self.assertEqual(ref['2024']['numeric_available'],201)
        self.assertEqual(ref['2025']['numeric_available'],199)

    def test_changed_reference_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'reference.json';path.write_text('{}')
            with self.assertRaisesRegex(ValueError,'fingerprint'):coverage.read_reference(path)

    def test_both_module_dependencies_pinned(self):
        result=coverage.validate_dependencies(coverage.ROOT/'dependency_manifest.json')
        self.assertIn('src/data_audit.py',result);self.assertIn('src/data_quality.py',result)

    def test_missing_second_dependency_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'dependencies.json';path.write_text('{}')
            with self.assertRaisesRegex(ValueError,'Both'):coverage.validate_dependencies(path)

    def test_changed_module_dependency_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'dependencies.json'
            path.write_text(json.dumps({'src/data_audit.py':'changed','src/data_quality.py':'changed'}))
            with self.assertRaisesRegex(ValueError,'changed dependency'):coverage.validate_dependencies(path)

    def test_protected_source_rejected_before_source_IO(self):
        contract={'family':'actual','reference_years':['2024']}
        with patch.object(coverage.audit,'source_registry',return_value={'33101167':contract}), \
             patch.object(coverage.audit,'read_member_definitions') as metadata, \
             patch.object(coverage.audit,'load_table') as loader:
            with self.assertRaisesRegex(ValueError,'Protected'):
                coverage.run_coverage_visualization(source_root='/does/not/exist',
                    w1_reference=coverage.ROOT/'validation_inputs/w1_01_2024_2025.json')
            metadata.assert_not_called();loader.assert_not_called()

    def test_changed_visual_standards_stop_before_source_IO(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'standards.md';path.write_text('changed')
            with patch.object(coverage.audit,'load_table') as loader:
                with self.assertRaisesRegex(ValueError,'standards'):
                    coverage.run_coverage_visualization(source_root='/does/not/exist',visual_standards=path)
                loader.assert_not_called()

    def test_task_2_reconciliation_and_mismatch(self):
        adoption,profiles=all_cells();summary=coverage.summarize_coverage(adoption,profiles)
        rows=[{'aggregation_level':'scope_partition','scope_status':'in_scope',
               'family':r['family'],'year':r['year'],'denominator_rows':r['present_estimate_rows'],
               'numeric_available_rows':r['numeric_estimate_rows']}
              for r in summary if r['grouping_level']=='overall']
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'quality.csv';coverage._write_csv(path,rows)
            self.assertEqual(coverage.reconcile_quality(summary,path)['status'],'MATCHED')
            rows[0]['numeric_available_rows']=999;coverage._write_csv(path,rows)
            with self.assertRaisesRegex(ValueError,'Task 2'):coverage.reconcile_quality(summary,path)


class OutputLifecycleTests(unittest.TestCase):
    def test_CLI_reports_output_IO_failure_and_exits_unsuccessfully(self):
        stderr=io.StringIO()
        with patch('sys.argv',['coverage','--source-root','/synthetic']), \
             patch('sys.stderr',stderr), \
             patch.object(coverage,'run_coverage_visualization',side_effect=OSError('publication interrupted')):
            with self.assertRaises(SystemExit) as stop:coverage.main()
        self.assertEqual(stop.exception.code,1)
        self.assertIn('Coverage assessment stopped: publication interrupted',stderr.getvalue())

    def test_render_failure_preserves_previous_complete_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'outputs';tables=root/'tables/coverage_week1'
            tables.mkdir(parents=True)
            (tables/'adoption_coverage_cells.csv').write_text('previous reviewed table\n')
            (tables/'coverage_manifest.json').write_text('{"status":"COMPLETED_PERMITTED_SCOPE"}\n')
            before={p.relative_to(root):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            with fixture_sources(),patch.object(coverage,'render_figures',side_effect=RuntimeError('render failed')):
                with self.assertRaisesRegex(RuntimeError,'render failed'):
                    coverage.run_coverage_visualization(source_root='/synthetic',output_root=root,
                        w1_reference=coverage.ROOT/'validation_inputs/w1_01_2024_2025.json')
            after={p.relative_to(root):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            self.assertEqual(before,after)

    def test_partly_rendered_run_is_not_published(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'outputs'
            def interrupted(a,p,s,images):
                images.mkdir(parents=True)
                (images/'planned_coverage_2024.png').write_bytes(b'partial staged image')
                raise OSError('image export interrupted')
            with fixture_sources(),patch.object(coverage,'render_figures',side_effect=interrupted):
                with self.assertRaisesRegex(OSError,'interrupted'):
                    coverage.run_coverage_visualization(source_root='/synthetic',output_root=root,
                        w1_reference=coverage.ROOT/'validation_inputs/w1_01_2024_2025.json')
            self.assertFalse(root.exists())
            self.assertFalse(list(Path(directory).glob('.coverage_build_*')))

    def test_publication_failure_cannot_leave_an_old_completion_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);stage=root/'stage';destination=root/'outputs'
            marker=Path('tables/coverage_week1/coverage_manifest.json')
            table=Path('tables/coverage_week1/adoption_coverage_cells.csv')
            image=Path('figures/coverage_week1/planned_coverage_2024.png')
            for relative in (marker,table,image):
                (stage/relative).parent.mkdir(parents=True,exist_ok=True)
                (stage/relative).write_text('new result')
                (destination/relative).parent.mkdir(parents=True,exist_ok=True)
                (destination/relative).write_text('old result')
            unrelated=destination/'review_notes.txt';unrelated.write_text('keep this')
            replace=Path.replace
            def fail_table(path,target):
                if path==stage/table:raise OSError('publication interrupted')
                return replace(path,target)
            with patch.object(Path,'replace',autospec=True,side_effect=fail_table):
                with self.assertRaisesRegex(OSError,'publication interrupted'):
                    coverage._publish_outputs(stage,destination)
            self.assertFalse((destination/marker).exists())
            self.assertEqual(unrelated.read_text(),'keep this')

    def test_successful_publication_writes_manifest_last_and_preserves_unrelated_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);stage=root/'stage';destination=root/'outputs'
            marker=Path('tables/coverage_week1/coverage_manifest.json')
            table=Path('tables/coverage_week1/adoption_coverage_cells.csv')
            image=Path('figures/coverage_week1/planned_coverage_2024.png')
            for relative in (marker,table,image):
                (stage/relative).parent.mkdir(parents=True,exist_ok=True)
                (stage/relative).write_text('new result')
            destination.mkdir();unrelated=destination/'review_notes.txt';unrelated.write_text('keep this')
            replace=Path.replace;order=[]
            def observe_replace(path,target):
                if path==stage/marker:
                    self.assertEqual((destination/table).read_text(),'new result')
                    self.assertEqual((destination/image).read_text(),'new result')
                order.append(path.relative_to(stage))
                return replace(path,target)
            with patch.object(Path,'replace',autospec=True,side_effect=observe_replace):
                coverage._publish_outputs(stage,destination)
            self.assertEqual(order[-1],marker)
            self.assertEqual(unrelated.read_text(),'keep this')


@unittest.skipUnless(importlib.util.find_spec('matplotlib'),'Install requirements_coverage.txt for export tests')
class FigureExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import matplotlib
        cls.temp=tempfile.TemporaryDirectory();cls.output=Path(cls.temp.name)
        cls.adoption,cls.profiles=all_cells()
        cls.backend_before=matplotlib.get_backend();cls.rc_before=dict(matplotlib.rcParams)
        cls.figures=coverage.render_figures(cls.adoption,cls.profiles,
            coverage.summarize_coverage(cls.adoption,cls.profiles),cls.output)
        cls.backend_after=matplotlib.get_backend();cls.rc_after=dict(matplotlib.rcParams)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_only_new_heatmaps_and_availability_summary(self):
        self.assertEqual(len(self.figures),7)
        self.assertFalse(any(r['family']=='actual' for r in self.figures))
        self.assertFalse(list(self.output.glob('*.pdf')))

    def test_caller_style_and_backend_remain_unchanged(self):
        self.assertEqual(self.backend_before,self.backend_after)
        self.assertEqual(self.rc_before,self.rc_after)

    def test_caller_style_restored_if_rendering_fails(self):
        import matplotlib
        with matplotlib.rc_context({'font.size':17,'figure.facecolor':'pink'}):
            before=dict(matplotlib.rcParams)
            with patch.object(coverage,'_render_figures',side_effect=ValueError('render failed')):
                with self.assertRaisesRegex(ValueError,'render failed'):
                    coverage.render_figures([],[],[],self.output)
            self.assertEqual(before,dict(matplotlib.rcParams))

    def test_outputs_do_not_depend_on_callers_style(self):
        import matplotlib
        with matplotlib.rc_context({'font.size':17,'figure.facecolor':'pink','axes.facecolor':'black'}):
            records=coverage.render_figures(self.adoption,self.profiles,
                coverage.summarize_coverage(self.adoption,self.profiles),self.output/'styled_caller')
        self.assertEqual([r['output_sha256'] for r in records],[r['output_sha256'] for r in self.figures])

    def test_short_bar_labels_are_dark_and_outside_the_bar(self):
        figure=next(r for r in self.figures if 'bar_values' in r)
        self.assertEqual(figure['bar_values'],[1,1,1,1])
        self.assertEqual(figure['bar_label_placements'],['outside']*4)
        ns={'s':'http://www.w3.org/2000/svg'}
        root=ET.parse(self.output/figure['svg']).getroot()
        labels=[t for t in root.findall('.//s:text',ns) if t.text=='1/208']
        self.assertEqual(len(labels),4)
        self.assertTrue(all('#172a3a' in t.attrib.get('style','') for t in labels))

    def test_accessible_SVG_and_minimum_final_size_type(self):
        ns={'s':'http://www.w3.org/2000/svg'}
        for figure in self.figures:
            root=ET.parse(self.output/figure['svg']).getroot()
            self.assertEqual(root.get('role'),'img')
            self.assertTrue(root.find('s:title',ns).text)
            self.assertTrue(root.find('s:desc',ns).text)
            self.assertGreaterEqual(figure['minimum_text_pt'],8)
            self.assertEqual(figure['width_inches'],6.5)

    def test_PNG_has_300_dpi_at_final_width(self):
        from PIL import Image
        for figure in self.figures:
            with Image.open(self.output/figure['png']) as picture:
                self.assertEqual(picture.width,1950)
                self.assertAlmostEqual(picture.info['dpi'][0],300,delta=.01)

    def test_profile_count_scale_and_category_specific_denominators(self):
        for figure in self.figures:
            if figure['family'] in ('reasons','changes'):
                self.assertEqual(figure['scale'],'sequential_published_category_count')
                self.assertEqual(figure['denominator_categories'],11 if figure['family']=='reasons' else 10)
                self.assertEqual(figure['cell_labels'][0][0],1)
                self.assertEqual(figure['cell_labels'][0][1],'X')

    def test_quality_palette_exactly_matches_guide(self):
        self.assertEqual({k:coverage.COLORS[k] for k in ('AD','E','F','..','X')},
            {'AD':'#b9dfce','E':'#f5d68a','F':'#deb7c7','..':'#d6dde4','X':'#ffffff'})
        for figure in self.figures:
            if figure['family']=='planned':
                self.assertEqual(figure['cell_labels'][0][0],'AD')
                self.assertEqual(figure['cell_labels'][0][1],'X')

    def test_small_text_contrast_over_entire_sequential_palette(self):
        from matplotlib import colormaps
        from matplotlib.colors import to_hex
        for n in (10,11):
            for j in range(n+1):
                color=to_hex(colormaps['Blues'](.15+.75*j/n))
                rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
                lum=sum(w*(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4)
                        for w,c in zip((.2126,.7152,.0722),rgb))
                ratio=1.05/(lum+.05) if coverage._contrast_text(color)=='#ffffff' else (lum+.05)/.05
                self.assertGreaterEqual(ratio,4.5)

    def test_repeated_exports_are_byte_identical(self):
        again=self.output/'again'
        records=coverage.render_figures(self.adoption,self.profiles,
            coverage.summarize_coverage(self.adoption,self.profiles),again)
        self.assertEqual([r['output_sha256'] for r in records],[r['output_sha256'] for r in self.figures])


if __name__=='__main__':unittest.main()
