"""Invented inputs only; no real temporal features or outcomes are opened."""
import copy
import contextlib
import io
import unittest
from src import temporal_evaluation as t


def coefficients():
    rows=[]
    for term,codes,ref in [('geography_code',t.GEO,'10'),('industry_code',t.INDUSTRY,'11')]:
        rows += [dict(sample='primary_AD',term=term,code=c,estimate='0',n_fit='156',
                      status='reference_coding' if c==ref else 'estimated') for c in codes]
    rows += [dict(sample='primary_AD',term=term,code='',estimate=v,n_fit='156',status='estimated')
             for term,v in [('intercept','-2'),('prior_q2_adoption_percent','0.5')]]
    return rows


def features():
    return [dict(transition_id=f'core:{g}:11:2025:2026',geography_code=g,industry_code='11',
                 predictor_year='2025',target_year='2026',prior_q2_adoption_percent=v)
            for g,v in [('10','0'),('11','20')]]


def labels():
    return [dict(transition_id=r['transition_id'],geography_code=r['geography_code'],industry_code='11',
                 target_year='2026',observed_percent=v) for r,v in zip(features(),['0','10'])]


class TemporalTests(unittest.TestCase):
    def setUp(self):
        self.f=features(); self.ids=[r['transition_id'] for r in self.f]; self.c=coefficients()
    def predict(self):return t.predict_frozen(self.f,self.c,5,self.ids)
    def test_prediction_math_no_clipping_no_mutation(self):
        before=copy.deepcopy((self.f,self.c));p=self.predict()
        self.assertEqual([r['predicted_percent'] for r in p],[-2,0,5,8,20,5])
        self.assertTrue(p[0]['prediction_below_zero']);self.assertEqual((self.f,self.c),before)
    def test_metric_arithmetic_and_gain_direction(self):
        result=t.score_predictions(self.predict(),labels(),self.ids)
        pooled={r['model']:r for r in result['metrics'] if r['dimension']=='pooled'}
        self.assertEqual(pooled['linear']['mae_pp'],2);self.assertEqual(pooled['linear']['rmse_pp'],2)
        self.assertAlmostEqual(pooled['linear']['r2'],.84)
        self.assertEqual(pooled['persistence']['mae_pp'],5)
        self.assertAlmostEqual(pooled['persistence']['rmse_pp'],50**.5)
        self.assertEqual(result['baseline_comparisons'][0]['mae_gain_pp'],3)
    def test_missing_duplicate_labels_rejected(self):
        for lab in [labels()[:1],labels()+labels()[:1]]:
            with self.assertRaises(ValueError):t.score_predictions(self.predict(),lab,self.ids)
    def test_bad_label_year_key_and_value_rejected(self):
        for key,val in [('target_year','2025'),('geography_code','12'),('observed_percent','nan')]:
            lab=labels();lab[0][key]=val
            with self.assertRaises(ValueError):t.score_predictions(self.predict(),lab,self.ids)
    def test_missing_duplicate_predictions_rejected(self):
        p=self.predict()
        for pred in [p[:-1],p+p[:1]]:
            with self.assertRaises(ValueError):t.score_predictions(pred,labels(),self.ids)
    def test_outcome_column_in_features_rejected(self):
        self.f[0]['observed_percent']='1'
        with self.assertRaises(ValueError):self.predict()
    def test_feature_membership_mismatch_rejected(self):
        with self.assertRaises(ValueError):t.predict_frozen(self.f,self.c,5,self.ids[:1])
    def test_invalid_coefficient_source_rejected(self):
        for key,val in [('n_fit','193'),('status','estimated'),('estimate','nan')]:
            c=coefficients();c[0][key]=val
            with self.assertRaises(ValueError):t.predict_frozen(self.f,c,5,self.ids)
        with self.assertRaises(ValueError):t.predict_frozen(self.f,self.c[:-1],5,self.ids)
    def test_constant_and_single_group_r2_undefined(self):
        lab=labels()
        for r in lab:r['observed_percent']='0'
        result=t.score_predictions(self.predict(),lab,self.ids)
        self.assertTrue(all(r['r2'] is None for r in result['metrics']))
    def test_range_flag_and_nonfinite_prediction_rejected(self):
        p=self.predict();p[0]['prediction_below_zero']=False
        with self.assertRaises(ValueError):t.score_predictions(p,labels(),self.ids)
        p=self.predict();p[0]['predicted_percent']=float('nan')
        with self.assertRaises(ValueError):t.score_predictions(p,labels(),self.ids)
    def test_csv_boolean_flags(self):
        p=self.predict()
        for r in p:
            for k in ['prediction_below_zero','prediction_above_100']:r[k]=str(r[k])
        result=t.score_predictions(p,labels(),self.ids)
        self.assertEqual(result['metrics'][0]['below_zero_count'],1)
    def test_near_zero_tolerance_without_clipping(self):
        self.c[-2]['estimate']='-1e-12';p=self.predict()
        self.assertLess(p[0]['predicted_percent'],0);self.assertFalse(p[0]['prediction_below_zero'])
    def test_training_mean_development_only(self):
        rows=[dict(sample='primary_AD',transition_id=f'core:g{i}:11:2024:2025',geography_code=f'g{i}',
                   industry_code='11',observed_percent='7') for i in range(156)]
        self.assertEqual(t.training_mean(rows),7)
        rows[0]['transition_id']='core:g0:11:2025:2026'
        with self.assertRaises(ValueError):t.training_mean(rows)
    def test_no_real_scoring_cli(self):
        with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):t.main(['score'])

if __name__=='__main__':unittest.main()
