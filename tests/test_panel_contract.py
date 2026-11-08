"""Known-answer and failure-boundary tests using fictional segments only."""
from dataclasses import replace
import sys
from pathlib import Path
import unittest
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from data_preprocessing import PanelContract, prepare_analytical_dataset
from data_validation import validate_analytical_sample


def contract():
    return PanelContract('GEO', 'IND', 'YEAR', 'RATE', 'FLAG', (2024, 2025),
                         (('ExampleEast', 'E'), ('ExampleWest', 'W')),
                         (('ExampleOne', '1'), ('ExampleTwo', '2')),
                         ('A', 'B', 'E', 'F'), ('A', 'B', 'E'), False,
                         'SYNTHETIC-v1', 'FICTIONAL-population', 'percent_0_100')


def fixture():
    return pd.DataFrame([
        ['ExampleEast', 'ExampleOne', 2024, 0., 'A'],
        ['ExampleEast', 'ExampleOne', 2025, 10., 'A'],
        ['ExampleEast', 'ExampleTwo', 2024, 20., 'E'],
        ['ExampleEast', 'ExampleTwo', 2025, None, 'F'],
        ['ExampleWest', 'ExampleOne', 2024, None, 'A'],
        ['ExampleWest', 'ExampleOne', 2025, 30., 'B'],
    ], columns=contract().columns)


class PanelTests(unittest.TestCase):
    def test_known_accounting_distinguishes_absence_quality_missing_and_zero(self):
        r = validate_analytical_sample(fixture(), contract(), retained_quality=('A', 'B'))
        self.assertEqual(r['candidate_segment_years'], 8)
        self.assertEqual(r['observed_segment_years'], 6)
        self.assertEqual(r['counts'], dict(structurally_absent=2, unavailable_estimate=2,
                                          outside_quality_rule=1, retained=3))
        self.assertEqual(r['valid_zero_estimates'], 1)
        self.assertEqual(sum(r['counts'].values()), 8)
        self.assertFalse(r['dataset_frozen'])

    def test_caution_sensitivity_changes_only_quality_retention(self):
        r = validate_analytical_sample(fixture(), contract(), retained_quality=('A', 'B', 'E'))
        self.assertEqual(r['counts']['retained'], 4)
        self.assertEqual(r['counts']['unavailable_estimate'], 2)
        self.assertEqual(r['counts']['structurally_absent'], 2)

    def test_input_preserved_without_imputation_or_row_deletion(self):
        f = fixture(); before = f.copy(deep=True)
        p = prepare_analytical_dataset(f, contract())
        pd.testing.assert_frame_equal(f, before)
        self.assertEqual(len(p), 6)
        self.assertEqual(p.RATE.isna().sum(), 2)

    def test_protected_year_fails_before_estimate_inspection(self):
        class Unreadable:
            def __array__(self, *args, **kwargs):
                raise AssertionError('Estimate inspected before the year guard')
        f = fixture().astype({'RATE': object}); f.at[0, 'YEAR'] = 2026
        f.at[0, 'RATE'] = Unreadable()
        with self.assertRaisesRegex(ValueError, 'protected year'):
            prepare_analytical_dataset(f, contract())

    def test_unknown_or_blank_identifier_fails(self):
        for value in ('Unknown', '', 1):
            f = fixture().astype({'GEO': object})
            f.at[0, 'GEO'] = value
            with self.assertRaises(ValueError): prepare_analytical_dataset(f, contract())

    def test_whitespace_is_not_silently_cleaned(self):
        f = fixture(); f.at[0, 'GEO'] = ' ExampleEast '
        with self.assertRaises(ValueError): prepare_analytical_dataset(f, contract())
        p = prepare_analytical_dataset(f, replace(contract(), strip_identifiers=True))
        self.assertEqual(p.GEO.iloc[0], 'E')

    def test_mapping_collision_does_not_drop_duplicates(self):
        c = replace(contract(), geography_mapping=(('ExampleEast', 'E'), ('ExampleWest', 'E')))
        with self.assertRaisesRegex(ValueError, 'Duplicate harmonized key'):
            prepare_analytical_dataset(fixture(), c)

    def test_duplicate_input_keys_rejected(self):
        f = pd.concat([fixture(), fixture().iloc[[0]]], ignore_index=True)
        with self.assertRaises(ValueError): prepare_analytical_dataset(f, contract())

    def test_schema_extras_and_duplicate_columns_rejected(self):
        f = fixture()
        for altered in (f.assign(prediction=0), pd.concat([f, f[['RATE']]], axis=1)):
            with self.assertRaises(ValueError): prepare_analytical_dataset(altered, contract())

    def test_range_boolean_and_source_tokens_rejected(self):
        for value in (-1, 101, float('inf'), True, 'F'):
            f = fixture().astype({'RATE': object}); f.at[0, 'RATE'] = value
            with self.assertRaises(ValueError): prepare_analytical_dataset(f, contract())

    def test_numeric_suppression_and_unknown_quality_rejected(self):
        for value in ('F', 'Unknown'):
            f = fixture(); f.at[0, 'FLAG'] = value
            with self.assertRaises(ValueError): prepare_analytical_dataset(f, contract())

    def test_contract_has_no_implicit_temporal_or_quality_permission(self):
        for c in (replace(contract(), years=(2026,)), replace(contract(), rate_unit='fraction'),
                  replace(contract(), numeric_quality=('Unknown',)),
                  replace(contract(), geography_mapping=())):
            with self.assertRaises(ValueError): prepare_analytical_dataset(fixture(), c)

    def test_order_invariant_key_provenance_and_contract_sensitive_digest(self):
        first = validate_analytical_sample(fixture(), contract(), retained_quality=('A',))
        second = validate_analytical_sample(fixture().iloc[::-1], contract(), retained_quality=('A',))
        changed = validate_analytical_sample(fixture(), replace(contract(), source_version='SYNTHETIC-v2'), retained_quality=('A',))
        self.assertEqual(first['key_sha256'], second['key_sha256'])
        self.assertNotEqual(first['contract_sha256'], changed['contract_sha256'])
        self.assertNotIn('RATE', first)


if __name__ == '__main__':
    unittest.main(verbosity=2)
