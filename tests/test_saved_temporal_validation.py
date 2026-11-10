"""Mutation tests using invented outcomes only; never real temporal scoring."""
import copy
import unittest

from src import saved_temporal_validation as v
from src import temporal_evaluation as e
from src import temporal_handoff as h


class SavedValidationTests(unittest.TestCase):
    def setUp(self):
        self.features=[];self.rows=[]
        for g,i,x in [('10','11',2),('10','21',4),('11','11',6),('11','21',8)]:
            r=dict(transition_id=f'core:{g}:{i}:2025:2026',geography_code=g,industry_code=i,
                   predictor_year='2025',target_year='2026',prior_q2_adoption_percent=str(x))
            self.features.append(r)
            for m,p in [('linear',1+0.5*x),('persistence',float(x)),('training_mean',6.0)]:
                self.rows.append({**r,'sample':'primary_AD','model':m,'predicted_percent':p,
                                  'prediction_below_zero':False,'prediction_above_100':False,'range_tolerance_pp':1e-10})
        keys=[('intercept',''),('prior_q2_adoption_percent','')]+[('geography_code',g) for g in e.GEO]+[('industry_code',i) for i in e.INDUSTRY]
        self.coef=[dict(sample='primary_AD',term=t,code=c,n_fit='156',
                        status='reference_coding' if (t,c) in {('geography_code','10'),('industry_code','11')} else 'estimated',
                        estimate='1' if t=='intercept' else '0.5' if t=='prior_q2_adoption_percent' else '0') for t,c in keys]
        self.residuals=[dict(sample='primary_AD',transition_id=str(i),observed_percent='6') for i in range(156)]
        self.packet={'expected_ids':[r['transition_id'] for r in self.features],'expected_test_count':4,
                     'development_training_mean_percent':6.0,'range_tolerance_pp':1e-10}
        # Only this synthetic pure function sees these invented values.
        labels=[{k:r[k] for k in ('transition_id','geography_code','industry_code','target_year')} |
                {'observed_percent':str(int(r['prior_q2_adoption_percent'])+1)} for r in self.features]
        scored=e.score_predictions(self.rows,labels,self.packet['expected_ids'])
        self.metrics=h.csv_rows(h.csv_bytes(scored['metrics']),v.METRIC_FIELDS)
        self.gains=h.csv_rows(h.csv_bytes(scored['baseline_comparisons']),v.GAIN_FIELDS)

    def replay(self,rows=None):
        rows=self.rows if rows is None else rows
        return v.validate_predictions(rows,self.features,self.packet,self.coef,self.residuals,h.csv_bytes(rows,h.PREDICTION_FIELDS))

    def test_independent_replay_is_exact_without_execution_adapter(self):
        _,report=self.replay();self.assertTrue(report['byte_identical_replay']);self.assertEqual(report['maximum_absolute_difference'],0)

    def test_missing_duplicate_unexpected_methods_and_nonfinite_rejected(self):
        cases=[self.rows[:-1],self.rows+[copy.deepcopy(self.rows[0])]]
        for field,value in [('model','unprespecified'),('predicted_percent','nan'),('transition_id','wrong'),('range_tolerance_pp',2)]:
            rows=copy.deepcopy(self.rows);rows[0][field]=value;cases.append(rows)
        for rows in cases:
            with self.subTest(case=cases.index(rows)):
                with self.assertRaises(ValueError):self.replay(rows)

    def test_wrong_predictor_or_prediction_detected(self):
        for field,value in [('prior_q2_adoption_percent','3'),('predicted_percent','2.1')]:
            rows=copy.deepcopy(self.rows);rows[0][field]=value
            with self.assertRaises(ValueError):self.replay(rows)

    def test_valid_aggregate_identities_and_baseline_arithmetic(self):
        predictions,_=self.replay();index,report=v.validate_metrics(self.metrics,predictions)
        self.assertFalse(report['label_level_arithmetic_independently_verified'])
        self.assertEqual(len(v.validate_gains(self.gains,index)),2)

    def test_missing_duplicate_wrong_denominator_and_range_totals_rejected(self):
        predictions,_=self.replay();cases=[self.metrics[:-1],self.metrics+[copy.deepcopy(self.metrics[0])]]
        for field,value in [('n','3'),('below_zero_count','1'),('mae_pp','-1'),('rmse_pp','nan'),('r2','1')]:
            rows=copy.deepcopy(self.metrics);rows[0][field]=value;cases.append(rows)
        for rows in cases:
            with self.assertRaises(ValueError):v.validate_metrics(rows,predictions)

    def test_weighted_subgroup_error_not_simple_average_or_sum(self):
        predictions,_=self.replay();rows=copy.deepcopy(self.metrics)
        next(r for r in rows if r['model']=='linear' and r['dimension']=='geography_code')['mae_pp']='2.6'
        with self.assertRaises(ValueError):v.validate_metrics(rows,predictions)

    def test_cross_method_r2_inconsistency_detected(self):
        predictions,_=self.replay();rows=copy.deepcopy(self.metrics);rows[0]['r2']='-100'
        with self.assertRaisesRegex(ValueError,'SST'):v.validate_metrics(rows,predictions)

    def test_baseline_formula_corruption_detected(self):
        predictions,_=self.replay();index,_=v.validate_metrics(self.metrics,predictions)
        for key in ('mae_gain_pp','rmse_gain_pp','mae_relative_gain_pct'):
            rows=copy.deepcopy(self.gains);rows[0][key]='999'
            with self.assertRaises(ValueError):v.validate_gains(rows,index)

    def test_undefined_r2_and_singleton_denominators_supported(self):
        rows=[r for r in self.rows if r['geography_code']=='10' and r['industry_code']=='11']
        feature=self.features[:1];packet={**self.packet,'expected_ids':[feature[0]['transition_id']],'expected_test_count':1}
        predictions,_=v.validate_predictions(rows,feature,packet,self.coef,self.residuals,h.csv_bytes(rows,h.PREDICTION_FIELDS))
        label={k:feature[0][k] for k in ('transition_id','geography_code','industry_code','target_year')} | {'observed_percent':'3'}
        result=e.score_predictions(rows,[label],packet['expected_ids'])
        index,_=v.validate_metrics(h.csv_rows(h.csv_bytes(result['metrics']),v.METRIC_FIELDS),predictions)
        self.assertTrue(all(r['r2'] is None for r in index.values()))


if __name__=='__main__':unittest.main()
