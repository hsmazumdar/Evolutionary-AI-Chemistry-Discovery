import pandas as pd, glob, numpy as np
from scipy.stats import wilcoxon
A=pd.concat(pd.read_csv(f) for f in sorted(glob.glob('../C2_ablation/results/parts/c2_*.csv')))
def sm(m, sub, k):
    d=A[(A.method.str.startswith(m)) & (A.subset == sub)]
    return d.groupby('system')[k].mean()
for a,b,sub,k,stored in [('C2b','TPOOL','all','recall@500',0.011310918455200006),('C2d','TPOOL','all','recall@500',0.005953072019797604),('C2d','C1','all','recall@100',2.808382986645113e-06)]:
    v=(sm(a,sub,k)-sm(b,sub,k)).dropna().values
    out=[]
    for tol in [0,1e-15,1e-12,1e-9,1e-6,1e-4,1e-3]:
        nz=v[np.abs(v)>tol]
        out.append(f'tol={tol:g}: n={len(nz)} p={wilcoxon(nz).pvalue:.4e}')
    print(a,b,sub,k,'stored',stored); print('   '+'\n   '.join(out))
    s=np.sort(np.abs(v)); print('   smallest |diffs|:',np.array2string(s[:12],precision=6))
