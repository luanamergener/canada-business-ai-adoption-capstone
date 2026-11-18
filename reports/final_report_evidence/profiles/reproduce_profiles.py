"""Reproduce the unweighted Q3 2025 non-planner barrier profiles. Run next to 33101046.csv."""
from pathlib import Path
from itertools import combinations
import json
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score,adjusted_rand_score
from threadpoolctl import threadpool_limits
base=Path(__file__).parent
geo=['Newfoundland and Labrador','Prince Edward Island','Nova Scotia','New Brunswick','Quebec','Ontario','Manitoba','Saskatchewan','Alberta','British Columbia','Yukon','Northwest Territories','Nunavut']
naics=['11','21','23','31-33','41','44-45','48-49','51','52','53','54','56','62','71','72','81']
features={'Artificial intelligence (AI) is too expensive':'Cost','Lack of skilled workforce':'Skills','Lack of knowledge on the capabilities of artificial intelligence (AI)':'Knowledge','Concerns about privacy or security':'Privacy/security'}
d=pd.read_csv(base/'33101046.csv',encoding='utf-8-sig');reason=d.columns[4]
d['industry']=d['Business characteristics'].str.extract(r'\[([^\]]+)\]$')[0]
d=d[d.GEO.isin(geo)&d.industry.isin(naics)&d[reason].isin(features)&(d.REF_DATE==2025)].copy()
d['feature']=d[reason].map(features);idx=['GEO','industry']; cols=list(features.values())
assert len(d)==208*4 and not d.duplicated(idx+['feature']).any()
def matrix(flags):
 return d.assign(rate=d.VALUE.where(d.STATUS.isin(list(flags)))).pivot(index=idx,columns='feature',values='rate')[cols].dropna()
def fit(df,k,seed):
 z=StandardScaler().fit_transform(df)
 m=KMeans(n_clusters=k,n_init=10,random_state=seed,algorithm='lloyd').fit(z)
 return m.labels_,silhouette_score(z,m.labels_)
with threadpool_limits(limits=1):
 ad=matrix('ABCD');ae=matrix('ABCDE')
 assert len(ad)==150 and len(ae)==188
 summary=[]
 for k in range(2,6):
  runs=[fit(ad,k,s) for s in range(10)]
  stability=min(adjusted_rand_score(a[0],b[0]) for a,b in combinations(runs,2))
  summary.append({'k':k,'silhouette_seed0':runs[0][1],'minimum_ARI_across_seeds':stability})
 ad_labels,sc=fit(ad,2,0);ae_labels,_=fit(ae,2,0)
 ari=adjusted_rand_score(ad_labels,pd.Series(ae_labels,index=ae.index).loc[ad.index])
 centres=ad.groupby(ad_labels).mean();order=centres.mean(axis=1).sort_values().index
 out=centres.loc[order].copy();out.insert(0,'segments',[int(np.sum(ad_labels==c)) for c in order]);out.index=['Lower average barriers','Higher average barriers']
 out.to_csv(base/'barrier_centroids.csv',index_label='profile');pd.DataFrame(summary).to_csv(base/'cluster_diagnostics.csv',index=False)
 result={'A-D profiles':len(ad),'A-E profiles':len(ae),'k2_silhouette':float(sc),'ARI_sensitivity_on_shared_150':float(ari),'seeds':list(range(10)),'n_init':10}
 (base/'cluster_results.json').write_text(json.dumps(result,indent=2)+'\n')
 print(out,summary,result)

# Composition on the same 150 complete primary profiles used for the centroids.
composition = ad.index.to_frame(index=False)
composition["higher"] = ad_labels == order[-1]
counts = []
for dimension in ("GEO", "industry"):
    group = composition.groupby(dimension)["higher"].agg(["count", "sum"])
    for member, row in group.iterrows():
        counts.append({"dimension": dimension, "member": member,
                       "eligible_profiles": int(row["count"]),
                       "higher_barrier_profiles": int(row["sum"])})
pd.DataFrame(counts).to_csv(base / "cluster_composition.csv", index=False)
