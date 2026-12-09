import pandas as pd, numpy as np, glob, scipy
from scipy.stats import wilcoxon
print('scipy', scipy.__version__)
# ---- Table 8 recompute, Pratt
A=pd.concat(pd.read_csv(f) for f in sorted(glob.glob('parts/c2_*.csv')))
A['arm']=A.method.str.split().str[0]
old=dict(zip([('C2a','TPOOL','all',100),('C2a','TPOOL','all',500),('C2a','TPOOL','novel',100),('C2a','TPOOL','novel',500),
 ('C2b','TPOOL','all',100),('C2b','TPOOL','all',500),('C2b','TPOOL','novel',100),('C2b','TPOOL','novel',500),
 ('C2c','TPOOL','all',100),('C2c','TPOOL','all',500),('C2c','TPOOL','novel',100),('C2c','TPOOL','novel',500),
 ('C2d','TPOOL','all',100),('C2d','TPOOL','all',500),('C2d','TPOOL','novel',100),('C2d','TPOOL','novel',500),
 ('C2d','C1','all',100),('C2d','C1','all',500),('C2d','C1','novel',100),('C2d','C1','novel',500)],
 ['8.1e-12','7.8e-15','3.5e-14','0.054','3.9e-9','0.011','1.4e-7','0.091','7.3e-12','7.8e-15','3.5e-14','0.054','3.5e-5','0.006','6.3e-14','2.5e-8','2.8e-6','1.9e-13','0.130','0.000']))
rows=[]
def sm(a,sub,k): return A[(A.arm==a)&(A.subset==sub)].groupby('system')[f'recall@{k}'].mean()
for key,o in old.items():
    a,b,sub,k=key
    v=(sm(a,sub,k)-sm(b,sub,k)).values
    p=wilcoxon(v,zero_method='pratt',alternative='two-sided',method='approx',correction=False).pvalue
    rows.append(dict(contrast=f'{a} - {b}',subset=sub,k=k,old=o,new=p,zeros=int((v==0).sum()),wins=int((v>1e-12).sum()),losses=int((v<-1e-12).sum()),mean=v.mean()))
T8=pd.DataFrame(rows); print(T8.to_string()); T8.to_csv('table8_pratt.csv',index=False)
# ---- Table 7 extra columns
ks=['recall@10','recall@100','recall@500','MRR']
out={}
for sub in ['all','novel']:
    B=A[A.subset==sub]
    m=B.groupby(['arm','system'])[ks].mean().groupby('arm').mean()
    s=B.groupby(['arm','split'])[ks].mean().groupby('arm').std(ddof=1)
    out[sub]=(m,s)
for arm in ['TPOOL','C1','C2a','C2b','C2c','C2d']:
    ma,sa=out['all']; mn,sn=out['novel']
    print(arm, ' | '.join(f'{ma.loc[arm,k]:.3f} ± {sa.loc[arm,k]:.3f}' for k in ks), ' || novel', ' | '.join(f'{mn.loc[arm,k]:.3f} ± {sn.loc[arm,k]:.3f}' for k in ['recall@10','recall@100','recall@500']))
# ---- R2 contrasts
R=pd.read_csv('src/r2_test_per_split_merged.csv')
R['arm']=R.method.map(lambda s: 'TPOOL' if s.startswith('TPOOL (V06') else ('TPOOL-MP' if s=='TPOOL-MP' else s.split(' [')[0]))
rng=np.random.default_rng(20261021)
def contrast(a,b,col):
    x=R[R.arm==a].groupby('system')[col].mean(); y=R[R.arm==b].groupby('system')[col].mean()
    d=(x-y).dropna().values
    bs=d[rng.integers(0,len(d),(10000,len(d)))].mean(1)
    p=wilcoxon(d,zero_method='pratt',method='approx',correction=False).pvalue
    return f'{a} - {b} {col}: n={len(d)} diff={d.mean():+.3f} [{np.percentile(bs,2.5):+.3f}, {np.percentile(bs,97.5):+.3f}] W/L/T {(d>1e-12).sum()}/{(d<-1e-12).sum()}/{(np.abs(d)<=1e-12).sum()} p={p:.2g}'
for a,b in [('Magpie-GB PU','TPOOL'),('Magpie-GB PU','TPOOL-MP'),('TPOOL-MP','TPOOL'),('PU-RF','TPOOL')]:
    for col in ['recall@100','recall@500','novel_recall@500']:
        print(contrast(a,b,col))
for a in R.arm.unique():
    print(a, 'novel@500 mean', R[R.arm==a].groupby('system')['novel_recall@500'].mean().mean().round(3), 'unseen@1000', R[R.arm==a]['unseen_hits@1000'].sum(), 'n_unseen', R[R.arm==a]['n_unseen'].sum())
