"""Summarise R1.2: pooled recall over all globally-unseen positives (ratio of sums), system-cluster bootstrap 95% CI
(10,000 resamples, seed 20261021), per-system means for systems with >= 3 unseen positives, arity counts, and descriptive
contrasts vs TPOOL and vs BLEND (pooled difference with bootstrap CI; Wilcoxon on per-system recall, descriptive only).
Usage: python r1_2_summarize.py OUTDIR"""
import sys, os, numpy as np, pandas as pd
from scipy.stats import wilcoxon
O = sys.argv[1]; D = pd.read_csv(os.path.join(O, "r1_2_unseen_per_split.csv"))
cnt = D.drop_duplicates(["system", "split"])[["system", "split", "n_test", "n_unseen", "n_unseen_bin", "n_unseen_ter", "n_unseen_quat", "n_unseen_strictpool"]]
C = dict(n_test=int(cnt.n_test.sum()), n_unseen=int(cnt.n_unseen.sum()), binary=int(cnt.n_unseen_bin.sum()), ternary=int(cnt.n_unseen_ter.sum()),
         quaternary=int(cnt.n_unseen_quat.sum()), n_unseen_strict_pool=int(cnt.n_unseen_strictpool.sum()),
         systems_with_any=int((cnt.groupby("system").n_unseen.sum() > 0).sum()), systems_with_ge3=int((cnt.groupby("system").n_unseen.sum() >= 3).sum()),
         splits_with_any=int((cnt.n_unseen > 0).sum()), n_systems=cnt.system.nunique(), n_splits=len(cnt))
pd.Series(C).to_csv(os.path.join(O, "r1_2_counts.csv"), header=["value"])
D = D[D.method.notna()]
KS = [100, 500, 1000]
G = D.groupby(["system", "method"])[["n_unseen"] + [f"hits@{k}" for k in KS] + [f"hits@{k}_{a}" for k in KS for a in ("bin", "ter", "quat")]].sum().reset_index()
G = G.merge(cnt.groupby("system")[["n_unseen_bin", "n_unseen_ter", "n_unseen_quat"]].sum().reset_index(), on="system")
systems = sorted(G.system.unique()); rng = np.random.default_rng(20261021); B = rng.integers(0, len(systems), (10000, len(systems)))
def arr(m, col): return G[G.method == m].set_index("system").reindex(systems)[col].values.astype(float)
def boot_ratio(h, n): return np.percentile(h[B].sum(1) / n[B].sum(1), [2.5, 97.5])
rows = []
for m in G.method.unique():
    n = arr(m, "n_unseen"); r = dict(method=m, n_unseen=int(n.sum()))
    for k in KS:
        h = arr(m, f"hits@{k}"); r[f"pooled_recall@{k}"] = h.sum() / n.sum(); r[f"lo@{k}"], r[f"hi@{k}"] = boot_ratio(h, n)
        sel = n >= 3; r[f"persys_mean_recall@{k}(n>=3)"] = np.mean(h[sel] / n[sel])
        for a, col in (("ter+quat", None),):
            nt = arr(m, "n_unseen_ter") + arr(m, "n_unseen_quat"); ht = arr(m, f"hits@{k}_ter") + arr(m, f"hits@{k}_quat")
            r[f"pooled_recall@{k}_terquat"] = ht.sum() / nt.sum()
        nb = arr(m, "n_unseen_bin"); r[f"pooled_recall@{k}_bin"] = arr(m, f"hits@{k}_bin").sum() / max(nb.sum(), 1)
    rows.append(r)
T = pd.DataFrame(rows).sort_values("pooled_recall@500", ascending=False); T.to_csv(os.path.join(O, "r1_2_summary.csv"), index=False)
W = []
for ref in ["TPOOL", "BLEND (RF + TPOOL)"]:
    for m in G.method.unique():
        if m == ref: continue
        n = arr(m, "n_unseen")
        for k in (100, 500):
            h1, h0 = arr(m, f"hits@{k}"), arr(ref, f"hits@{k}"); diff = h1.sum() / n.sum() - h0.sum() / n.sum()
            bd = (h1[B].sum(1) - h0[B].sum(1)) / n[B].sum(1); sel = n > 0; d = h1[sel] / n[sel] - h0[sel] / n[sel]
            p = wilcoxon(d, zero_method="pratt").pvalue if (d != 0).any() else np.nan
            W.append(dict(contrast=f"{m} - {ref}", k=k, pooled_diff=diff, lo=np.percentile(bd, 2.5), hi=np.percentile(bd, 97.5),
                          sys_wins=int((d > 0).sum()), sys_losses=int((d < 0).sum()), sys_ties=int((d == 0).sum()), p_two_sided_descriptive=p))
pd.DataFrame(W).to_csv(os.path.join(O, "r1_2_contrasts.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(pd.Series(C).to_string()); print(T[["method", "n_unseen", "pooled_recall@100", "lo@100", "hi@100", "pooled_recall@500", "lo@500", "hi@500", "pooled_recall@1000", "pooled_recall@500_terquat", "pooled_recall@500_bin", "persys_mean_recall@500(n>=3)"]].round(3).to_string(index=False))
print(pd.DataFrame(W).round(4).to_string(index=False))
