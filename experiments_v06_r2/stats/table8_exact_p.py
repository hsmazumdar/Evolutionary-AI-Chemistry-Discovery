import pandas as pd, glob, numpy as np, scipy
from scipy.stats import wilcoxon, rankdata
from collections import defaultdict
A=pd.concat(pd.read_csv(f) for f in sorted(glob.glob('../C2_ablation/results/parts/c2_*.csv')))
C1='C1 ablation: TPOOL + charge-neutral first [domain knowledge]'
def sysmean(m, sub, k): return A[(A.method == m) & (A.subset == sub)].groupby('system')[k].mean()
arms={x.split()[0]:x for x in A.method.unique()}
rows=[]
for a,b in [('C2a','TPOOL'),('C2b','TPOOL'),('C2c','TPOOL'),('C2d','TPOOL'),('C2d','C1')]:
  for sub,k in [('all','recall@100'),('all','recall@500'),('novel','recall@100'),('novel','recall@500')]:
    v=(sysmean(arms[a],sub,k)-sysmean(arms[b] if b in arms else C1,sub,k)).dropna().values
    nz=v[v!=0]; n=len(nz)
    r2=[int(round(x*2)) for x in rankdata(np.abs(nz))]   # doubled average ranks -> integers
    cnt=defaultdict(int); cnt[0]=1
    for ri in r2:
      new=defaultdict(int)
      for s,c in cnt.items(): new[s]+=c; new[s+ri]+=c
      cnt=new
    W=sum(ri for ri,d in zip(r2,nz) if d>0); mean=sum(r2)/2
    le=sum(c for s,c in cnt.items() if abs(s-mean)>=abs(W-mean)-1e-9)
    p_enum=le/2**n
    rows.append(dict(contrast=f'{a} - {b}',subset=sub,metric=k,n_systems=len(v),nonzero=n,zeros=len(v)-n,
      pos=int((nz>0).sum()),neg=int((nz<0).sum()),
      p_reported_auto=wilcoxon(nz).pvalue,p_exact_enum=p_enum,exact_fraction=f'{le}/2^{n}'))
R=pd.DataFrame(rows); pd.set_option('display.width',250)
print(R.to_string(index=False))
R.to_csv('../table8_pvalues_exact.csv',index=False)
