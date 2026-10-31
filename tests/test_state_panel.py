"""Synthetic checks of the proposed state-aware interface; no source IO."""
import sys
from pathlib import Path
import unittest
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from data_preprocessing import STATE_COLUMNS, VALUE_STATES, validate_state_panel
from data_validation import validate_state_sample

RULES = dict(numeric=('A','E'),quality_unpublished=('F',),
             confidentiality_suppressed=('x',),unavailable=('..',),
             not_applicable=('...',),structurally_absent=('',))

def fixture():
    return pd.DataFrame([['E','1',2024,0.,'A','numeric',True],
                         ['E','1',2025,None,'F','quality_unpublished',True],
                         ['W','1',2024,None,'','structurally_absent',False]],columns=STATE_COLUMNS)

def options():
    return dict(geography_keys=('E','W'),industry_keys=('1',),years=(2024,2025),state_quality_rules=RULES)

class StateTests(unittest.TestCase):
    def test_accounting(self):
        r=validate_state_sample(fixture(),**options(),retained_quality=('A',))
        self.assertEqual((r['candidate_segment_years'],r['unrepresented_candidates'],r['retained_rows'],r['valid_zero_estimates']),(4,1,1,1))
        self.assertEqual(r['explicit_state_counts']['structurally_absent'],1)
    def test_all_states_preserve_missing_and_presence(self):
        for state in VALUE_STATES-{'numeric'}:
            f=fixture().iloc[[0]].copy();f.actual_use_pct=None;f.actual_value_state=state;f.actual_quality=RULES[state][0];f.source_row_present=state!='structurally_absent'
            validate_state_panel(f,**options())
    def test_presence_conflict(self):
        f=fixture();f.at[2,'source_row_present']=True
        with self.assertRaises(ValueError):validate_state_panel(f,**options())
    def test_suppressed_numeric_rejected(self):
        f=fixture();f.at[1,'actual_use_pct']=10
        with self.assertRaises(ValueError):validate_state_panel(f,**options())
    def test_unknown_state_quality_rejected(self):
        f=fixture();f.at[0,'actual_quality']='F'
        with self.assertRaises(ValueError):validate_state_panel(f,**options())
    def test_year_before_value(self):
        f=fixture().astype({'actual_use_pct':object});f.at[0,'Year']=2026;f.at[0,'actual_use_pct']='UNPARSED'
        with self.assertRaisesRegex(ValueError,'year rejected'):validate_state_panel(f,**options())
    def test_duplicate_and_unknown_key(self):
        for f in [pd.concat([fixture(),fixture().iloc[[0]]]),fixture().assign(GEO='unknown')]:
            with self.assertRaises(ValueError):validate_state_panel(f,**options())
    def test_numeric_missing_range_boolean(self):
        for value in [None,-1,101,True,'0']:
            f=fixture().astype({'actual_use_pct':object});f.at[0,'actual_use_pct']=value
            with self.assertRaises(ValueError):validate_state_panel(f,**options())
    def test_no_mutation(self):
        f=fixture();copy=f.copy(deep=True);validate_state_panel(f,**options());pd.testing.assert_frame_equal(f,copy)
