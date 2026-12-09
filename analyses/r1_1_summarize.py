"""Summarise R1.1 per-split output: system means, group means with system-cluster bootstrap 95% CIs (10,000, seed 20261021),
descriptive Wilcoxon (TPOOL vs each learned arm, validfrac_top100_smact). Usage: python r1_1_summarize.py OUTDIR"""
import sys, os, numpy as np, pandas as pd
from scipy.stats import wilcoxon
O = sys.argv[1]; D = pd.read_csv(os.path.join(O, "r1_1_validity_per_split.csv"))
cols = [c for c in D.columns if c.startswith(("validfrac", "frecall", "pos_pass"))] + ["recall100_recomputed"]
S = D.groupby(["system", "group", "method"])[cols].mean().reset_index()
rng = np.random.default_rng(20261021)
def ci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2: return (np.nan, np.nan)
    b = x[rng.integers(0, len(x), (10000, len(x)))].mean(1); return tuple(np.percentile(b, [2.5, 97.5]))
rows = []
for g, Sg in list(S.groupby("group")) + [("all", S)]:
    for m, Sm in Sg.groupby("method"):
        r = dict(group=g, method=m, n_systems=len(Sm))
        for c in cols:
            r[c] = Sm[c].mean()
            if c in ("validfrac_top100_smact", "validfrac_top100_cb", "frecall@100_smact_all", "frecall@100_cb_all", "pos_pass_smact", "pos_pass_cb"):
                lo, hi = ci(Sm[c]); r[c + "_lo"], r[c + "_hi"] = lo, hi
        rows.append(r)
T = pd.DataFrame(rows); T.to_csv(os.path.join(O, "r1_1_summary.csv"), index=False)
W = []
for g, Sg in list(S.groupby("group")) + [("all", S)]:
    P = Sg.pivot(index="system", columns="method", values="validfrac_top100_smact")
    for m in ["PU-RF", "B1 Magpie-GB PU", "B2 Roost-style PU", "SynthNN-style pooled", "BLEND (RF + TPOOL)"]:
        d = P[m] - P["TPOOL"]; p = wilcoxon(d, zero_method="pratt").pvalue if (d != 0).any() else np.nan
        lo, hi = ci(d); W.append(dict(group=g, contrast=f"{m} - TPOOL", metric="validfrac_top100_smact", mean_diff=d.mean(), lo=lo, hi=hi, p_two_sided_descriptive=p, n=len(d)))
pd.DataFrame(W).to_csv(os.path.join(O, "r1_1_contrasts.csv"), index=False)
show = ["group", "method", "n_systems", "pos_pass_smact", "pos_pass_cb", "validfrac_top100_smact", "validfrac_unlab_top100_smact", "validfrac_top100_cb", "recall100_recomputed", "frecall@100_smact_all", "frecall@100_cb_all", "frecall@100_smact_validpos"]
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(T[show].round(3).to_string(index=False)); print(pd.DataFrame(W).round(4).to_string(index=False))
