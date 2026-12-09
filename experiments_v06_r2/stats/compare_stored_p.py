import pandas as pd, glob, numpy as np
from scipy.stats import wilcoxon
A=pd.concat(pd.read_csv(f) for f in sorted(glob.glob('../C2_ablation/results/parts/c2_*.csv')))
Cn=pd.read_csv('../C2_ablation/results/c2_contrasts.csv')
arms={x.split()[0]:x for x in A.method.unique()}
C1=[x for x in A.method.unique() if x.startswith('C1')][0]
def sysmean(m, sub, k): return A[(A.method == m) & (A.subset == sub)].groupby('system')[k].mean()
for _,row in Cn.iterrows():
  a,b=[s.strip() for s in row.contrast.split(' - ')]
  am=arms[a.split()[0]]; bm=C1 if b.startswith('C1') else 'TPOOL'
  v=(sysmean(am,row.subset,row.metric)-sysmean(bm,row.subset,row.metric)).dropna().values
  nz=v[v!=0]
  p1=wilcoxon(nz).pvalue
  print(f"{a.split()[0]+' - '+b.split()[0]:10s} {row.subset:5s} {row.metric:11s} stored={row.wilcoxon_p_two_sided_uncorrected:.4e}  recomputed={p1:.4e}  match={np.isclose(p1,row.wilcoxon_p_two_sided_uncorrected,rtol=1e-6)}  stored_meandiff={row.mean_diff:+.5f} recomp={v.mean():+.5f}")
