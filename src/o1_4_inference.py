"""Exploratory covariance assessment of accepted 2024–2025 O1.4 specifications.

Temporary diagnostic least-squares fits do not replace frozen predictive models.
No protected temporal input, survey weight or invented sampling variance is used.
"""
from __future__ import annotations
from collections import Counter
from decimal import Decimal
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import numpy as np
from scipy import stats

from . import o1_4_evidence as evidence
from . import o1_4_nested_models as nested
from . import predictive_modeling as core
from . import temporal_preparation as preparation
from .output_layout import output_path

ROOT=Path(__file__).resolve().parents[1]
TOL=1e-8
WARNING='B_EXPLORATORY_ONLY_NOT_SURVEY_OR_POPULATION_INFERENCE'


def require(condition,message):
    if not condition:raise ValueError(message)


def agree(a,b,label):
    require(np.allclose(a,b,rtol=TOL,atol=TOL),label)


def design(rows):
    require(len({r['transition_id'] for r in rows})==len(rows),'Duplicate domain IDs')
    require(all(r['transition_id']==f"core:{r['geography_code']}:{r['industry_code']}:2024:2025" for r in rows),'Development direction/key differs')
    geos=sorted({r['geography_code'] for r in rows});industries=sorted({r['industry_code'] for r in rows})
    require(geos[0]=='10' and industries[0]=='11','Reference coding differs')
    terms=[('intercept',''),(evidence.PRIOR,'')]+[('geography_code',g) for g in geos[1:]]+[('industry_code',i) for i in industries[1:]]
    x=np.asarray([[1,float(r[evidence.PRIOR])]+[float(r['geography_code']==g) for g in geos[1:]]+
                  [float(r['industry_code']==i) for i in industries[1:]] for r in rows])
    y=np.asarray([float(r['next_q2_adoption_percent']) for r in rows])
    require(np.isfinite(x).all() and np.isfinite(y).all() and ((0<=y)&(y<=100)).all() and ((0<=x[:,1])&(x[:,1]<=100)).all(),'Invalid development numbers')
    return x,y,terms


def fit(x,y):
    n,p=x.shape
    require(n>p and np.linalg.matrix_rank(x)==p,'Singular or exhausted diagnostic design')
    q,r=np.linalg.qr(x,mode='reduced');inverse_r=np.linalg.solve(r,np.eye(p))
    beta=np.linalg.solve(r,q.T@y);fitted=x@beta;resid=y-fitted
    sse=float(resid@resid);sst=float((y-y.mean())@(y-y.mean()));df=n-p
    require(sse>0 and sst>0,'Exact fit/constant response has no supported uncertainty calculation')
    bread=inverse_r@inverse_r.T;h=np.sum(q*q,axis=1)
    conventional=(sse/df)*bread
    hc3=None
    if np.all(1-h>1e-10):
        scores=x*(resid/(1-h))[:,None]
        hc3=bread@(scores.T@scores)@bread
    return dict(x=x,y=y,beta=beta,fitted=fitted,resid=resid,sse=sse,sst=sst,r2=1-sse/sst,n=n,p=p,df=df,
                bread=bread,h=h,conventional=conventional,HC3=hc3)


def partial_f(reduced,full):
    require(reduced['n']==full['n'] and np.array_equal(reduced['y'],full['y']),'Nested observations/responses differ')
    require(np.linalg.matrix_rank(np.column_stack((full['x'],reduced['x'])))==full['p'],'Models are not genuinely nested')
    q=full['p']-reduced['p'];require(q>0 and reduced['sse']>=full['sse']-TOL,'Invalid nested SSE/rank')
    statistic=max(0,(reduced['sse']-full['sse'])/q)/(full['sse']/full['df'])
    return statistic,float(stats.f.sf(statistic,q,full['df'])),q


def wald(beta,cov,indices):
    sub=cov[np.ix_(indices,indices)]
    if np.linalg.matrix_rank(sub)!=len(indices):return None,None
    statistic=float(beta[indices]@np.linalg.solve(sub,beta[indices]))
    require(statistic>=-TOL,'Invalid joint covariance statistic')
    return max(0,statistic),float(stats.chi2.sf(max(0,statistic),len(indices)))


def holm(values):
    p=np.asarray(values);order=np.argsort(p,kind='stable');result=np.empty(len(p))
    result[order]=np.minimum(1,np.maximum.accumulate((len(p)-np.arange(len(p)))*p[order]))
    return result.tolist()


def diagnostics(f,rows):
    x,e,h,n,p=f['x'],f['resid'],f['h'],f['n'],f['p']
    safe=bool(np.all(1-h>1e-10))
    cooks=(e*e/(p*(f['sse']/f['df'])))*h/(1-h)**2 if safe else None
    centered=x[:,1:]-x[:,1:].mean(axis=0)
    vif=np.diag(f['bread'])[1:]*np.sum(centered*centered,axis=0)
    aux=np.linalg.lstsq(x,e*e,rcond=None)[0];squared=e*e
    denominator=float(np.sum((squared-squared.mean())**2))
    aux_r2=1-float(np.sum((squared-x@aux)**2))/denominator if denominator else None
    group_info={}
    for key in ('geography_code','industry_code'):
        counts=Counter(r[key] for r in rows);scores=[]
        for group in sorted(counts):
            selected=np.array([r[key]==group for r in rows]);scores.append((x[selected]*e[selected,None]).sum(axis=0))
        score=np.asarray(scores)
        group_info[key]={'counts':dict(sorted(counts.items())),'groups':len(counts),
                         'small_support_lt5':[k for k,v in sorted(counts.items()) if v<5],
                         'cluster_score_rank':int(np.linalg.matrix_rank(score,tol=1e-8)),
                         'max_rank_under_residual_orthogonality':len(counts)-1}
    # Analytic leave-one-domain coefficient perturbations; no deletion changes an official fit.
    deleted=f['beta'][1]-((x@f['bread'])[:,1]*e/(1-h)) if safe else None
    scaled=x.copy();scaled[:,1]=(x[:,1]-x[:,1].mean())/x[:,1].std()
    return {'n':n,'parameters':p,'rank':int(np.linalg.matrix_rank(x)),'residual_df':f['df'],
            'condition_original_units':float(np.linalg.cond(x)),'max_vif':float(max(vif)),
            'condition_standardized_prior':float(np.linalg.cond(scaled)),
            'residual_quantiles_pp':np.quantile(e,[0,.25,.5,.75,1]).tolist(),
            'residual_skew':float(stats.skew(e,bias=False)),'residual_excess_kurtosis':float(stats.kurtosis(e,bias=False)),
            'squared_residual_auxiliary_r2':aux_r2,'koenker_LM_descriptive_only':n*aux_r2 if aux_r2 is not None else None,
            'max_leverage':float(max(h)),'leverage_sum':float(sum(h)),'high_leverage_2p_n':int(sum(h>2*p/n)),
            'max_cooks_distance':float(max(cooks)) if safe else None,'high_cook_4_n':int(sum(cooks>4/n)) if safe else None,
            'fitted_below_zero':int(sum(f['fitted'] < -1e-10)),'fitted_above_100':int(sum(f['fitted']>100+1e-10)),
            'group_support_and_dependence':group_info,'HC3_available':f['HC3'] is not None,
            'leave_one_domain_prior_slope_range':[float(min(deleted)),float(max(deleted))] if safe else None,
            'leverage_one_limitation':None if safe else 'HC3, Cook and deletion calculation unavailable at leverage one',
            'leave_one_domain_definition':'Exact deletion identity with same columns; influence sensitivity only, no data-driven exclusions',
            'dependence_note':'Fixed-effect orthogonality and near-zero group residual means do not establish independent errors.'}


def load(root):
    contract,tables,diag,manifest,_=nested.load_reference()
    kwargs={'panel_path':root/'data/processed/cleaned_analytical_dataset.csv',
            'lineage_path':root/'data/processed/cleaned_analytical_dataset_lineage.csv',
            'acceptance_manifest':root/'data/processed/cleaned_analytical_dataset_manifest.json',
            'development_csv':root/'data/interim/week3_transitions_provisional_v4/development.csv',
            'sensitivity_csv':root/'data/interim/week3_transitions_provisional_v4/sensitivity_development.csv',
            'transition_pairs_csv':root/'data/interim/week3_transitions_provisional_v4/transition_pairs.csv',
            'transition_manifest':root/'data/reference/week4_modeling/transition_manifest.json',
            'expected_acceptance_sha256':manifest['input_sha256']['acceptance']['sha256']}
    loaded=core.load_accepted_development_inputs(**kwargs)
    require(loaded['evidence']['input_sha256']==manifest['input_sha256'],'Seven accepted input bindings differ')
    return loaded,contract,tables,diag


def load_saved_nested_metrics(root):
    """Read preserved metrics through the explicit layout contract; never fit."""
    path=output_path(root,'outputs/analysis/o1_4_nested_model_metrics.csv')
    return {(r['sample'],r['model']):r for r in preparation.csv_rows(path.read_bytes())}


def run(output_dir,root=ROOT):
    root=Path(root);loaded,contract,tables,historical=load(root)
    preserved=json.loads((root/'config/technical_closure_sources.json').read_bytes())['preserved_sha256']
    require(all(hashlib.sha256((root/p).read_bytes()).hexdigest()==v for p,v in preserved.items()),'Protected artifact changed')
    old_metrics=load_saved_nested_metrics(root)
    coefficients=[];tests=[];pearson=[];summary={};reconciled=[]
    for sample,key in zip(evidence.SAMPLES,('primary_rows','sensitivity_rows')):
        rows=loaded[key];old={r['transition_id']:r for r in tables['linear_residuals.csv'] if r['sample']==sample}
        require(len(rows)==contract['expected_counts'][sample] and set(old)=={r['transition_id'] for r in rows},'Sample membership differs')
        for r in rows:
            require(Decimal(r[evidence.PRIOR])==Decimal(old[r['transition_id']][evidence.PRIOR]) and
                    Decimal(r['next_q2_adoption_percent'])==Decimal(old[r['transition_id']]['observed_percent']),'Accepted endpoints differ')
        x,y,terms=design(rows);require(x.shape[1]==29,'Full design parameter count differs')
        ref=next(v for v in historical['fits'] if v['sample']==sample)
        require([list(v) for v in terms]==ref['original_unit_terms'],'Historical design term ordering differs')
        source={(r['term'],r['code']):float(r['estimate']) for r in tables['linear_coefficients.csv'] if r['sample']==sample}
        fits={};sample_diag={}
        for model,blocks in nested.MODELS.items():
            columns=[j for j,(t,c) in enumerate(terms) if j==0 or j==1 or (t=='geography_code' and 'geography' in blocks) or (t=='industry_code' and 'industry' in blocks)]
            f=fit(x[:,columns],y);fits[model]=f;subterms=[terms[j] for j in columns]
            old_metric=old_metrics[sample,model]
            require(int(old_metric['rank'])==f['p'] and int(old_metric['residual_df'])==f['df'],'Historical rank/df differs')
            agree(f['sse'],float(old_metric['sse']),'Historical nested SSE differs');agree(f['r2'],float(old_metric['r2']),'Historical nested R2 differs')
            require(hashlib.sha256(json.dumps([r['transition_id'] for r in rows]).encode()).hexdigest()==old_metric['sample_ids_sha256'],'Historical ordered IDs differ')
            require(hashlib.sha256(json.dumps([r['next_q2_adoption_percent'] for r in rows]).encode()).hexdigest()==old_metric['response_sha256'],'Historical ordered response differs')
            if model=='M3':
                agree(f['beta'],[source[t] for t in terms],'Frozen M3 coefficients differ')
                agree(f['fitted'],[float(old[r['transition_id']]['fitted_percent']) for r in rows],'Frozen M3 fitted values differ')
                agree(f['h'],[float(old[r['transition_id']]['leverage']) for r in rows],'Frozen leverage differs')
            reconciled.append({'sample':sample,'model':model,'n':f['n'],'p':f['p'],'sse':f['sse'],'r2':f['r2'],
                               'historical_sse_abs_error':abs(f['sse']-float(old_metric['sse'])),
                               'historical_r2_abs_error':abs(f['r2']-float(old_metric['r2']))})
            if model=='M3':
                reconciled[-1].update(max_coefficient_abs_error=float(max(abs(f['beta']-np.array([source[t] for t in terms])))),
                                      max_fitted_abs_error_pp=float(max(abs(f['fitted']-np.array([float(old[r['transition_id']]['fitted_percent']) for r in rows])))))
            sample_diag[model]=diagnostics(f,rows)
            estimates=[(t,c,np.eye(f['p'])[j],'coefficient') for j,(t,c) in enumerate(subterms)]
            if model=='M3':
                for term,a,b in [('geography_code','35','47'),('industry_code','31-33','62')]:
                    contrast=np.zeros(f['p']);contrast[subterms.index((term,a))]=1;contrast[subterms.index((term,b))]=-1
                    estimates.append((term,a+' minus '+b,contrast,'prespecified_adjusted_contrast'))
            for covariance in ('conventional','HC3'):
                cov=f[covariance]
                if cov is None:continue
                for term,code,vector,role in estimates:
                    estimate=float(vector@f['beta']);variance=float(vector@cov@vector)
                    require(variance>0,'Nonpositive estimated coefficient variance')
                    se=float(np.sqrt(variance));statistic=estimate/se
                    if covariance=='conventional':
                        pvalue=float(2*stats.t.sf(abs(statistic),f['df']));critical=float(stats.t.ppf(.975,f['df']));distribution='Student_t_exact_only_if_iid_normal_homoskedastic'
                    else:
                        pvalue=float(2*stats.norm.sf(abs(statistic)));critical=float(stats.norm.ppf(.975));distribution='Normal_asymptotic_independent_domains_required'
                    coefficients.append({'sample':sample,'model':model,'role':role,'term':term,'code':code,'estimate':estimate,
                                         'n':f['n'],'parameters':f['p'],'units':'pp_2025_per_pp_2024' if term==evidence.PRIOR else 'pp_2025',
                                         'covariance':covariance,'std_error':se,'statistic':statistic,'reference_distribution':distribution,
                                         'statistic_type':'t' if covariance=='conventional' else 'z_asymptotic',
                                         'residual_df':f['df'],'p_value_exploratory':pvalue,'ci95_low_exploratory':estimate-critical*se,
                                         'ci95_high_exploratory':estimate+critical*se,'status':WARNING,
                                         'small_group_support':term in ('geography_code','industry_code') and any(Counter(r[term] for r in rows)[c]<5 for c in code.split(' minus ')),
                                         'multiplicity_family':'intercepts_descriptive_only' if term=='intercept' else 'all_nonintercept_coefficients_and_two_prespecified_contrasts_all_models_samples_covariances',
                                         'holm_p_exploratory':''})
        for name,_,reduced,full in nested.COMPARISONS[:3]:
            small,big=fits[reduced],fits[full];fstat,pvalue,q=partial_f(small,big)
            tests.append({'sample':sample,'comparison':name,'reduced':reduced,'full':full,'test':'conventional_partial_F','statistic':fstat,
                          'numerator_df':q,'denominator_df':big['df'],'p_value_exploratory':pvalue,'status':WARNING,
                          'assumptions':'Identical observations; nested full-rank models; iid normal homoskedastic errors for exact F', 'holm_p_exploratory':''})
            excluded=[j for j,(term,code) in enumerate(terms) if (term=='geography_code' and 'geography' not in nested.MODELS[reduced]) or (term=='industry_code' and 'industry' not in nested.MODELS[reduced])]
            statistic,pvalue=wald(big['beta'],big['HC3'],excluded) if big['HC3'] is not None else (None,None)
            tests.append({'sample':sample,'comparison':name,'reduced':reduced,'full':full,'test':'HC3_joint_Wald_chi2','statistic':statistic,
                          'numerator_df':q,'denominator_df':'','p_value_exploratory':pvalue,'status':WARNING if statistic is not None else 'C_NONESTIMABLE',
                          'assumptions':'Independent domains; asymptotic robust covariance; no finite-sample exactness or survey-design correction','holm_p_exploratory':''})
        corr=stats.pearsonr(x[:,1],y);interval=corr.confidence_interval()
        agree(float(corr.statistic)**2,fits['M0']['r2'],'Pearson squared differs from M0 R2')
        pearson.append({'sample':sample,'n':len(rows),'pearson_r':float(corr.statistic),'p_value_exploratory':float(corr.pvalue),
                        'fisher_ci95_low_exploratory':float(interval.low),'fisher_ci95_high_exploratory':float(interval.high),'status':WARNING,'holm_p_exploratory':''})
        summary[sample]=sample_diag
    for table in (coefficients,tests,pearson):
        selected=[r for r in table if r.get('term')!='intercept' and r['p_value_exploratory'] is not None]
        for row,adjusted in zip(selected,holm([r['p_value_exploratory'] for r in selected])):row['holm_p_exploratory']=adjusted
    primary={r['transition_id'] for r in loaded['primary_rows']};sensitivity={r['transition_id'] for r in loaded['sensitivity_rows']}
    require(primary<sensitivity,'Quality-regime membership relationship differs')
    paired={}
    for row in coefficients:
        if row['model']=='M3' and row['covariance']=='HC3':paired.setdefault((row['term'],row['code'],row['role']),{})[row['sample']]=row
    stability=[]
    for (term,code,role),values in paired.items():
        a,b=values['primary_AD'],values['sensitivity_AE']
        stability.append({'term':term,'code':code,'role':role,'primary_estimate':a['estimate'],'sensitivity_estimate':b['estimate'],
                          'difference_AE_minus_AD':b['estimate']-a['estimate'],
                          'primary_HC3_se':a['std_error'],'sensitivity_HC3_se':b['std_error'],
                          'interpretation':'Different overlapping quality populations; difference is descriptive, not a test of effect change'})
    feasibility=[]
    for name,assumptions in [('Pearson test and Fisher interval','Independent paired normal observations; measurement error and dependence treatment'),
                             ('Conventional coefficient t tests and intervals','Correct conditional mean; iid homoskedastic normal errors; fixed/error-free X for exact reference'),
                             ('HC3 coefficient uncertainty','Independent domains; adequate leverage/support and asymptotic approximation'),
                             ('Conventional partial F','Same sample; exact nesting/rank verified; iid normal homoskedastic errors'),
                             ('HC3 joint Wald','Estimable restriction covariance; independent domains and adequate asymptotic approximation')]:
        feasibility.append({'procedure':name,'classification':'B','required_assumptions':assumptions,
                            'evidence':'Accepted same-sample OLS algebra reconciled; domain survey uncertainty/cross-domain covariance unavailable',
                            'justification':'Reproducible mathematical calculation; no substantive population significance claim warranted'})
    feasibility.extend([{'procedure':'Survey-design population tests and intervals','classification':'C',
                         'required_assumptions':'Actual survey design, weights/replicates or joint domain/year covariance; error-in-variables treatment',
                         'evidence':'Reviewed public sources describe design/SE bands; accepted files lack exact variance/covariance and respondent weights',
                         'justification':'Quality-band intervals cannot identify exact sampling covariance or effective sample sizes'},
                        {'procedure':'Reference-category zero t tests or confidence intervals','classification':'C',
                         'required_assumptions':'A freely estimated parameter rather than a coding identity',
                         'evidence':'GEO10 and industry11 are omitted reference levels with fixed zero contrasts',
                         'justification':'Reference zeros have no coefficient variance; excluded from the inferential coefficient table'},
                        {'procedure':'Automatic one/two-way cluster inference','classification':'C',
                         'required_assumptions':'Justified dependence clusters; adequate independent clusters; estimable restrictions and finite-sample method',
                         'evidence':'Only13 geography and16 industry groups, crossed single domain cells, p=29; one-way covariance rank limited by G-1',
                         'justification':'Not automatically calculated; HC3 also does not correct dependence. Specialized small-cluster method needs separate justification'},
                        {'procedure':'Descriptive quality and influence sensitivity','classification':'A',
                         'required_assumptions':'Correct accepted membership/specifications and deterministic reconciliation; no inferential interpretation',
                         'evidence':'A-D/A-E fits and analytic leave-one-domain perturbations; same coefficients, fits, SSE/R2 as original exports',
                         'justification':'Defensible as descriptive aggregate robustness only; not survey population inference'}])
    diagnostic={'mode':'AUTHORIZED_DIAGNOSTIC_REFIT_OF_EXISTING_OLS_NOT_FROZEN_PREDICTIVE_EXECUTION',
                'numerical_tolerance':{'relative':TOL,'absolute':TOL},'reference_categories':{'geography_code':'10','industry_code':'11'},
                'reconciliation':reconciled,'diagnostics':summary,
                'quality_regime_overlap':{'primary_subset_of_sensitivity':True,'common_domains':len(primary),'additional_AE_domains':len(sensitivity-primary)},
                'M3_quality_sensitivity':stability,
                'multiplicity':{'coefficients':'Holm across240 nonintercept rows, including planned contrasts, models, populations and covariance variants; intercepts unadjusted',
                                'nested':'Holm across12 nested tests; Pearson separately across2 tests',
                                'limitation':'Holm cannot repair invalid marginal p values, dependence/measurement assumptions, or provide simultaneous confidence intervals. All intervals are pointwise.'},
                'survey_inference_established':False,'cross_domain_independence_established':False,'private_2026_outcomes_accessed':False,
                'frozen_models_modified':False,'diagnostic_deletions_applied_to_official_models':False,
                'limitations':['Published values are survey estimates at both endpoints; exact joint sampling covariance unavailable',
                               'Quality inclusion is not random domain sampling; HC3 ignores measurement error and cross-domain dependence',
                               'Small-support categories and bounded outcomes limit conventional linear-model approximation',
                               'Cross-sectional business survey documentation does not prove independent aggregate-domain errors or independent annual estimates']}
    provenance={'source_module_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                'input_sha256':loaded['evidence']['input_sha256'],'preserved_sha256':preserved,
                'dependencies':{n:importlib.metadata.version(n) for n in ('numpy','scipy','scikit-learn')},
                'historical_source_commit':evidence.COMMIT,'unweighted_original_unit_design':True,
                'authority':'Current user explicitly authorizes diagnostic covariance fits of existing accepted2024-2025 specifications; no temporal access, model selection, protocol compliance or independent signoff is asserted'}
    files={'feasibility_matrix.csv':evidence.csv_bytes(feasibility),'model_inference.csv':evidence.csv_bytes(coefficients),
           'nested_tests.csv':evidence.csv_bytes(tests),'pearson.csv':evidence.csv_bytes(pearson),
           'diagnostic_summary.json':(json.dumps(diagnostic,indent=2,sort_keys=True,allow_nan=False)+'\n').encode(),
           'provenance.json':(json.dumps(provenance,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()}
    require(all(hashlib.sha256((root/p).read_bytes()).hexdigest()==v for p,v in preserved.items()),'Protected artifact changed during analysis')
    preparation.publish(output_dir,files)
    return diagnostic


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args();run(args.output_dir);print('Exploratory diagnostic assessment completed; frozen models and temporal results unchanged.')
