"""Independent statistical oracles plus read-only accepted-artifact checks."""
from decimal import Decimal
import json
import unittest
import numpy as np
from scipy import stats
from src import o1_4_inference as a


class CalculationTests(unittest.TestCase):
    def setUp(self):
        self.x=np.column_stack((np.ones(30),np.linspace(0,5,30)))
        self.y=2+3*self.x[:,1]+np.sin(np.arange(30))

    def test_simple_ols_matches_scipy_slope_stderr_and_pearson(self):
        f=a.fit(self.x,self.y);reference=stats.linregress(self.x[:,1],self.y)
        self.assertAlmostEqual(f['beta'][1],reference.slope,12)
        self.assertAlmostEqual(np.sqrt(f['conventional'][1,1]),reference.stderr,12)
        self.assertAlmostEqual(f['r2'],stats.pearsonr(self.x[:,1],self.y).statistic**2,12)

    def test_hc3_equals_sum_of_exact_leave_one_observation_perturbations(self):
        f=a.fit(self.x,self.y);differences=[]
        for i in range(30):
            keep=np.arange(30)!=i
            differences.append(a.fit(self.x[keep],self.y[keep])['beta']-f['beta'])
        delta=np.asarray(differences)
        np.testing.assert_allclose(f['HC3'],delta.T@delta,rtol=1e-10,atol=1e-12)

    def test_classical_one_restriction_partial_f_equals_t_squared(self):
        full=a.fit(self.x,self.y);reduced=a.fit(self.x[:,:1],self.y)
        f,p,q=a.partial_f(reduced,full)
        self.assertAlmostEqual(f,full['beta'][1]**2/full['conventional'][1,1],9)
        self.assertAlmostEqual(p,stats.linregress(self.x[:,1],self.y).pvalue,12);self.assertEqual(q,1)

    def test_rejects_mismatched_samples_and_nonnested_designs(self):
        full=a.fit(self.x,self.y)
        with self.assertRaises(ValueError):a.partial_f(a.fit(self.x[:-1,:1],self.y[:-1]),full)
        other=np.column_stack((np.ones(30),np.cos(np.arange(30))))
        with self.assertRaises(ValueError):a.partial_f(a.fit(other,self.y),full)

    def test_rank_exhaustion_and_constant_response_fail_closed(self):
        for x,y in [(np.column_stack((self.x,self.x[:,1])),self.y),(np.eye(3),np.arange(3)),(self.x,np.ones(30))]:
            with self.assertRaises(ValueError):a.fit(x,y)

    def test_holm_known_values_and_order(self):
        np.testing.assert_allclose(a.holm([.04,.001,.03]),[.06,.003,.06])

    def test_hc3_scaling_invariance(self):
        f=a.fit(self.x,self.y);scaled=self.x.copy();scaled[:,1]*=10;g=a.fit(scaled,self.y)
        np.testing.assert_allclose(f['fitted'],g['fitted'],atol=1e-12)
        self.assertAlmostEqual(f['HC3'][1,1],100*g['HC3'][1,1],12)

    def test_joint_wald_nonestimable_covariance_is_not_faked(self):
        self.assertEqual(a.wald(np.ones(2),np.ones((2,2)),[0,1]),(None,None))
        statistic,p=a.wald(np.array([1.,2.]),np.eye(2),[0,1])
        self.assertAlmostEqual(statistic,5);self.assertAlmostEqual(p,stats.chi2.sf(5,2))

    def test_serialization_determinism_of_synthetic_results(self):
        one=a.fit(self.x,self.y);two=a.fit(self.x,self.y)
        np.testing.assert_array_equal(one['beta'],two['beta'])
        self.assertEqual(json.dumps(one['HC3'].tolist()),json.dumps(two['HC3'].tolist()))


class AcceptedArtifactTests(unittest.TestCase):
    def test_readonly_membership_and_original_unit_design_reconciliation(self):
        loaded,contract,tables,diagnostics=a.load(a.ROOT)
        for sample,key in zip(a.evidence.SAMPLES,('primary_rows','sensitivity_rows')):
            rows=loaded[key];x,y,terms=a.design(rows)
            old={r['transition_id']:r for r in tables['linear_residuals.csv'] if r['sample']==sample}
            self.assertEqual(len(rows),contract['expected_counts'][sample]);self.assertEqual(set(old),{r['transition_id'] for r in rows})
            ref=next(d for d in diagnostics['fits'] if d['sample']==sample)
            self.assertEqual([list(t) for t in terms],ref['original_unit_terms'])
            beta={(r['term'],r['code']):float(r['estimate']) for r in tables['linear_coefficients.csv'] if r['sample']==sample}
            fitted=x@np.asarray([beta[t] for t in terms])
            np.testing.assert_allclose(fitted,[float(old[r['transition_id']]['fitted_percent']) for r in rows],atol=a.TOL,rtol=a.TOL)
            for r,target in zip(rows,y):
                self.assertEqual(Decimal(r[a.evidence.PRIOR]),Decimal(old[r['transition_id']][a.evidence.PRIOR]))
                self.assertEqual(float(target),float(old[r['transition_id']]['observed_percent']))

    def test_duplicate_or_reversed_domain_ids_rejected(self):
        r={'transition_id':'core:10:11:2025:2026','geography_code':'10','industry_code':'11',a.evidence.PRIOR:'1','next_q2_adoption_percent':'2'}
        with self.assertRaises(ValueError):a.design([r])
        r['transition_id']='core:10:11:2024:2025'
        with self.assertRaises(ValueError):a.design([r,r])


if __name__=='__main__':unittest.main()
