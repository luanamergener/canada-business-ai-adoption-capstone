"""Regression tests for future metadata handoffs; all fixtures are synthetic.

Run from the repository root with `python src/test_integration_contract.py`.
These tests verify rejection boundaries, not Fernando's unpublished results.
No real data source is read, and no handoff file is changed or adopted.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from reconcile_handoff import COVERAGE, CORE, read_safe_csv, validate_internal


class MetadataContractTests(unittest.TestCase):
    """Protect join scope, denominators and holdout boundaries during integration."""

    def setUp(self):
        """Build a fictional two-region grid with two industries in three cycles."""
        self.coverage = pd.DataFrame([
            dict(Year=year, GEO=geo, NAICS=industry, actual_quality='A', planned_quality='B')
            for year in (2024, 2025, 2026) for geo in ('EXAMPLE_A', 'EXAMPLE_B')
            for industry in ('11', '21')])
        self.core = pd.DataFrame([
            dict(target_year=year, predictor_year=year-1, GEO=geo, NAICS=industry,
                 target_quality='A', lag_actual_quality='A', core_numeric=True, core_AD=True)
            for year in (2025, 2026) for geo in ('EXAMPLE_A', 'EXAMPLE_B')
            for industry in ('11', '21')])

    def test_complete_grid(self):
        """A fully populated fictional grid must pass without fixed 13-by-16 counts."""
        validate_internal(self.coverage, self.core)

    def test_missing_candidate(self):
        """Excluding an unavailable candidate from the export must not shrink its denominator."""
        with self.assertRaises(ValueError):
            validate_internal(self.coverage.iloc[1:], self.core)

    def test_missing_transition_pair(self):
        """Retained-only or incomplete transition exports must fail the full-grid join."""
        with self.assertRaises(ValueError):
            validate_internal(self.coverage, self.core.iloc[1:])

    def test_orphan_domain(self):
        """A core-only domain must remain visible as a join failure."""
        altered = self.core.copy(); altered.loc[0, 'GEO'] = 'EXAMPLE_ORPHAN'
        with self.assertRaises(ValueError):
            validate_internal(self.coverage, altered)

    def test_blank_key(self):
        """Whitespace identifiers must fail even when both tables use the same blank."""
        with self.assertRaises(ValueError):
            validate_internal(self.coverage.assign(GEO=' '), self.core.assign(GEO=' '))

    def test_e_quality_not_primary(self):
        """Numeric E may remain documented while being excluded from primary A-D."""
        coverage = self.coverage.assign(actual_quality='E')
        core = self.core.assign(target_quality='E', lag_actual_quality='E', core_AD=False)
        validate_internal(coverage, core)
        with self.assertRaises(ValueError):
            validate_internal(coverage, core.assign(core_AD=True))

    def test_safe_header_rejected_before_records(self):
        """Unknown, duplicate and outcome headers must fail before pandas parses records."""
        with tempfile.TemporaryDirectory(prefix='damo-contract-') as temporary:
            path = Path(temporary) / 'synthetic.csv'
            for extra in ('target_actual', 'VALUE', 'unrecognized_field', 'GEO'):
                with self.subTest(extra=extra):
                    path.write_text(','.join(CORE+[extra])+'\nUNREAD_SYNTHETIC_SENTINEL\n')
                    with patch.object(pd, 'read_csv', side_effect=AssertionError('Row parsing attempted')):
                        with self.assertRaises(ValueError):
                            read_safe_csv(path, CORE, {})

    def test_explicit_mapping(self):
        """Declared aliases may map to the safe schema; no alias is guessed."""
        with tempfile.TemporaryDirectory(prefix='damo-contract-') as temporary:
            path=Path(temporary)/'synthetic.csv'
            self.coverage.rename(columns={'GEO':'Region'}).to_csv(path,index=False)
            result=read_safe_csv(path,COVERAGE,{'Region':'GEO'})
            self.assertEqual(len(result),12)
            with self.assertRaises(ValueError):
                read_safe_csv(path,COVERAGE,{})

    def test_quality_boolean_and_whitespace(self):
        """Unknown status, nonboolean flags and blank identifiers need explicit review."""
        with tempfile.TemporaryDirectory(prefix='damo-contract-') as temporary:
            path=Path(temporary)/'synthetic.csv'
            for column,value in (('target_quality','Z'),('core_numeric','unknown'),('GEO',' ')):
                with self.subTest(column=column):
                    self.core.assign(**{column:value}).to_csv(path,index=False)
                    with self.assertRaises(ValueError):
                        read_safe_csv(path,CORE,{})


if __name__ == '__main__':
    # Persist a compact real test result, without treating synthetic cases as a handoff.
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(MetadataContractTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    destination=Path(__file__).resolve().parents[1]/'outputs/validation/us03_us04/integration_contract_tests.json'
    destination.write_text(json.dumps({'tests_run':result.testsRun,'failures':len(result.failures),
        'errors':len(result.errors),'successful':result.wasSuccessful(),
        'fixtures':'Synthetic only; no team handoff validated'},indent=2)+'\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
