"""Fictional source fixtures only; no project observations or fitting."""
from contextlib import contextmanager
from pathlib import Path
import sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from panel_handoff import adapt_source_rows,load_development_rows,write_provisional_bundle
COLS={k:k for k in ['year','geography','industry','value','quality','unit','scalar','coordinate','dguid']}
RULES=dict(numeric=('A','E'),quality_unpublished=('F',),confidentiality_suppressed=('x',),unavailable=('..',),not_applicable=('...',),structurally_absent=('',))
def rows():
    c=dict(year='2024',geography='Example',unit='Percent',scalar='0',coordinate='fictional',dguid='fictional',response='yes')
    return [dict(c,industry='One',value='0',quality='A'),dict(c,industry='Two',value='..',quality='F')]
def config():
    return dict(year=2024,source_table='33100825',source_sha256='a'*64,population_id='SYNTHETIC',columns=COLS,geography_mapping={'Example':'E'},industry_mapping={'One':'1','Two':'2'},response_filter=('response','yes'),state_for_token={('..','F'):('quality_unpublished','F')},numeric_quality=('A','E'),expected_unit='Percent',expected_scalar='0')
def opts():return dict(geography_keys=('E',),industry_keys=('1','2'),years=(2024,),state_quality_rules=RULES)
class Tests(unittest.TestCase):
    def test_known_answer(self):
        p,l=adapt_source_rows(rows(),**config());self.assertEqual(p.actual_use_pct.iloc[0],0);self.assertEqual(l.original_nonnumeric_symbol.iloc[1],'..')
    def test_period_units(self):
        for k,v in [('year','2026'),('unit','Number'),('scalar','3')]:
            r=rows();r[0][k]=v
            with self.assertRaises(ValueError):adapt_source_rows(r,**config())
    def test_duplicate_unknown(self):
        for r in [rows()+rows()[:1],[dict(rows()[0],value='0s')],[dict(rows()[0],geography='Unknown')]]:
            with self.assertRaises(ValueError):adapt_source_rows(r,**config())
    def test_protected_no_io(self):
        class Denied:
            def load_table(self,*a,**k):raise AssertionError('Loader called')
        with self.assertRaises(ValueError):load_development_rows(2026,audit=Denied(),source_root='/unused',registry={})
    def test_exact_audit_request(self):
        calls=[]
        class Audit:
            @contextmanager
            def load_table(self,table,**kw):calls.append((table,kw['raw_subdir']));yield iter(rows())
        reg={'33100825':dict(family='actual',reference_years=['2024'],access='pre2026_observations',csv_sha256='a'*64)}
        load_development_rows(2024,audit=Audit(),source_root='/unused',registry=reg);self.assertEqual(calls,[('33100825','data/raw')])
    def test_repeatable_bundle_no_overwrite(self):
        p,l=adapt_source_rows(rows(),**config())
        with tempfile.TemporaryDirectory(dir='/private/tmp') as t:
            def run(n):return write_provisional_bundle(p,l,destination=Path(t)/n,validation_options=opts(),retained_quality=('A',),provenance={'scope':'synthetic'})
            self.assertEqual(run('a'),run('b'))
            with self.assertRaises(ValueError):run('a')
    def test_bad_lineage_no_output(self):
        p,l=adapt_source_rows(rows(),**config())
        with tempfile.TemporaryDirectory(dir='/private/tmp') as t:
            dest=Path(t)/'new'
            with self.assertRaises(ValueError):write_provisional_bundle(p,l.iloc[:1],destination=dest,validation_options=opts(),retained_quality=('A',),provenance={'scope':'synthetic'})
            self.assertFalse(dest.exists())
    def test_accepted_path_rejected(self):
        p,l=adapt_source_rows(rows(),**config())
        with tempfile.TemporaryDirectory(dir='/private/tmp') as t:
            with self.assertRaises(ValueError):write_provisional_bundle(p,l,destination=Path(t)/'processed'/'bundle',validation_options=opts(),retained_quality=('A',),provenance={'scope':'synthetic'})

class ProvenanceBoundaryTests(unittest.TestCase):
    def test_invalid_fingerprint_and_contract_rejected(self):
        for changes in [dict(source_sha256='z'*64),dict(response_filter='yes'),
                        dict(geography_mapping={'Example':''}),dict(state_for_token={('..','F'):'invalid'})]:
            with self.assertRaises(ValueError):adapt_source_rows(rows(),**dict(config(),**changes))
    def test_lineage_missing_fields_and_year_identity_rejected(self):
        p,l=adapt_source_rows(rows(),**config())
        for invalid in [l.drop(columns=['source_sha256']),l.assign(Year=2025),l.assign(source_sha256='z'*64)]:
            with tempfile.TemporaryDirectory(dir='/private/tmp') as t:
                dest=Path(t)/'new'
                with self.assertRaises(ValueError):write_provisional_bundle(p,invalid,destination=dest,validation_options=opts(),retained_quality=('A',),provenance={'scope':'synthetic'})
                self.assertFalse(dest.exists())
    def test_manifest_fingerprints_all_implementation_components(self):
        p,l=adapt_source_rows(rows(),**config())
        with tempfile.TemporaryDirectory(dir='/private/tmp') as t:
            m=write_provisional_bundle(p,l,destination=Path(t)/'new',validation_options=opts(),retained_quality=('A',),provenance={'scope':'synthetic'})
            self.assertEqual(set(m['code_sha256']),{'panel_handoff.py','data_preprocessing.py','data_validation.py'})
            self.assertEqual(m['provenance_verification'],'Caller-supplied; not independently authenticated')
            self.assertIn('python',m['execution_environment'])
