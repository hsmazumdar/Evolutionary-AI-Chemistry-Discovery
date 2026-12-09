import pandas as pd, glob, numpy as np, scipy
from scipy.stats import wilcoxon
A=pd.concat(pd.read_csv(f) for f in sorted(glob.glob('../C2_ablation/results/parts/c2_*.csv')))
C1='C1 ablation: TPOOL + charge-neutral first [domain knowledge]'
def sysmean(m, sub, k): return A[(A.method == m) & (A.subset == sub)].groupby('system')[k].mean()
arms={x.split()[0]:x for x in A.method.unique()}
for a,b in [('C2b','TPOOL')]:
  for sub,k in [('all','recall@100'),('all','recall@500'),('novel','recall@100'),('novel','recall@500')]:
    v=(sysmean(arms[a],sub,k)-sysmean(b,sub,k)).dropna().values
    res=[]
    for zm in ['wilcox','pratt','zsplit']:
      for meth in ['auto','exact','approx']:
        try: res.append(f'{zm}/{meth}={wilcoxon(v,zero_method=zm,method=meth).pvalue:.4e}')
        except Exception as e: res.append(f'{zm}/{meth}=ERR')
    nz=v[v!=0]
    res.append(f'dropzeros/auto={wilcoxon(nz).pvalue:.4e}')
    print(a,b,sub,k,' '.join(res))
