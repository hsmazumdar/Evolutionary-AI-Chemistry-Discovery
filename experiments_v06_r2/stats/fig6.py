import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Patch
plt.rcParams.update({'font.family':'serif','font.serif':['Nimbus Roman','Liberation Serif','DejaVu Serif'],'font.size':11})
R=pd.read_csv('src/r2_test_per_split_merged.csv')
R['arm']=R.method.map(lambda s: 'TPOOL' if s.startswith('TPOOL (V06') else ('TPOOL-MP' if s=='TPOOL-MP' else s.split(' [')[0]))
arms=['TPOOL','TPOOL-MP','Magpie-GB PU','PU-RF']; labels=['TPOOL','TPOOL-MP','Magpie-GB\npooled','PU-RF\npooled']
rng=np.random.default_rng(20261021)
def ms(a,col):
    x=R[R.arm==a].groupby('system')[col].mean().dropna().values
    b=x[rng.integers(0,len(x),(10000,len(x)))].mean(1); return x.mean(),np.percentile(b,2.5),np.percentile(b,97.5)
fig,(ax1,ax2)=plt.subplots(2,1,figsize=(5.82,4.88),dpi=300,gridspec_kw={'hspace':0.55})
x=np.arange(len(arms)); w=0.36
for j,(col,c,lab) in enumerate([('recall@100','#0072B2','Recall@100'),('recall@500','#E69F00','Recall@500')]):
    v=[ms(a,col) for a in arms]; m=np.array([t[0] for t in v]); lo=m-np.array([t[1] for t in v]); hi=np.array([t[2] for t in v])-m
    ax1.bar(x+(j-0.5)*w,m,w,color=c,label=lab,yerr=[lo,hi],capsize=3,error_kw={'lw':1})
ax1.set_xticks(x); ax1.set_xticklabels(labels,fontsize=9); ax1.set_ylabel('Recall'); ax1.set_ylim(0,0.85); ax1.legend(frameon=False,fontsize=9)
ax1.spines[['top','right']].set_visible(False); ax1.text(-0.1,1.02,'a',transform=ax1.transAxes,fontweight='bold',fontsize=13)
cols=['#0072B2','#56B4E9','#E69F00','#009E73']
v=[ms(a,'novel_recall@500') for a in arms]; m=np.array([t[0] for t in v]); lo=m-np.array([t[1] for t in v]); hi=np.array([t[2] for t in v])-m
ax2.bar(x-w/2,m,w,color=cols,yerr=[lo,hi],capsize=3,error_kw={'lw':1})
ax2.set_ylabel('Novel-only recall@500'); ax2.set_ylim(0,0.85)
ax3=ax2.twinx(); hits=[R[R.arm==a]['unseen_hits@1000'].sum() for a in arms]
ax3.bar(x+w/2,hits,w,color=cols,alpha=0.45,hatch='//',edgecolor='0.3')
ax3.set_ylabel('Unseen positives in top 1,000',fontsize=9); ax3.set_ylim(0,220)
ax2.set_xticks(x); ax2.set_xticklabels(labels,fontsize=9)
ax2.spines[['top']].set_visible(False); ax3.spines[['top']].set_visible(False)
ax2.legend(handles=[Patch(color='#0072B2',label='Novel-only recall@500'),Patch(facecolor='#9ecae1',hatch='//',edgecolor='0.3',label='Globally unseen hits @1,000 (of 339)')],frameon=False,fontsize=8,loc='upper left')
ax2.text(-0.1,1.02,'b',transform=ax2.transAxes,fontweight='bold',fontsize=13)
for f in ['out/Fig6_R2rev.png','out/Fig6_R2rev.tif','out/Fig6_R2rev.pdf']:
    fig.savefig(f,dpi=300,bbox_inches='tight')
print('hits',hits)
