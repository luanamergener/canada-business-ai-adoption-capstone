"""Synthetic source-shaped full-grid tests; no raw data loaded."""
import json,os,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import build_development_panel as b
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=os.environ.get('DAMO_PANEL_SHARED_SRC')
        if not path:raise unittest.SkipTest('Explicit reviewed shared code directory required')
        cls.audit,cls.t=b.shared_modules(path,json.loads((b.ROOT/'config/development_panel_build.json').read_text()))
    def fixture(self):
        rows={};reg={}
        for year,table in [(2024,'33100825'),(2025,'33101004')]:
            rows[year]=[];reg[table]=dict(csv_sha256='a'*64,denominator='SYNTHETIC',source_url='https://example.invalid')
            for geo,label in self.t.GEOGRAPHIES.items():
                for ind in self.t.INDUSTRIES:
                    rows[year].append(dict(REF_DATE=str(year),GEO=label,DGUID='2021A0002'+geo,**{'Business characteristics':'Fixture ['+ind+']',self.t.MEASURE:self.t.YES_RESPONSE},UOM='Percent',SCALAR_FACTOR='units',SCALAR_ID='0',VALUE='0',STATUS='A',COORDINATE='fixture'))
        return rows,reg
    def test_grid_zeros_composite_codes(self):
        rows,reg=self.fixture();p,l,_=b.assemble(rows,audit_registry=reg,transition=self.t)
        self.assertEqual(len(p),416);self.assertEqual(len(l),416);self.assertTrue(p.actual_use_pct.eq(0).all());self.assertIn('31-33',set(p.NAICS))
    def test_unpublished_not_imputed(self):
        rows,reg=self.fixture();rows[2024][0].update(VALUE='..',STATUS='F');p,l,_=b.assemble(rows,audit_registry=reg,transition=self.t)
        self.assertEqual(len(p),416);self.assertTrue(p.actual_use_pct.isna().iloc[0]);self.assertEqual(l.original_nonnumeric_symbol.iloc[0],'..')
    def test_absence_not_invented(self):
        rows,reg=self.fixture();rows[2024].pop()
        with self.assertRaises(ValueError):b.assemble(rows,audit_registry=reg,transition=self.t)
    def test_duplicate_rejected(self):
        rows,reg=self.fixture();rows[2024].append(rows[2024][0])
        with self.assertRaises(ValueError):b.assemble(rows,audit_registry=reg,transition=self.t)
    def test_protected_year_rejected(self):
        rows,reg=self.fixture();rows[2024][0].update(REF_DATE='2026',VALUE='UNPARSED')
        with self.assertRaises(ValueError):b.assemble(rows,audit_registry=reg,transition=self.t)
    def test_bad_identity_or_scalar(self):
        for change in [dict(DGUID='wrong'),dict(SCALAR_ID='3')]:
            rows,reg=self.fixture();rows[2024][0].update(change)
            with self.assertRaises(ValueError):b.assemble(rows,audit_registry=reg,transition=self.t)
