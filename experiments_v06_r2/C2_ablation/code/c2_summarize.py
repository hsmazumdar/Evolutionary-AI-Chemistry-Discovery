"""Summarise C2 ablation parts: arm table (mean over 80 systems per split, then mean +- sd over splits A0-A4),
exact check of recomputed TPOOL/C1 vs frozen metrics_e1.csv, and paired system-cluster bootstrap contrasts (exploratory)."""
import sys, glob, os, json, numpy as np, pandas as pd
from scipy.stats import wilcoxon
PARTS, E1, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
A = pd.concat(pd.read_csv(f) for f in sorted(glob.glob(os.path.join(PARTS, "c2_*.csv")))); M = pd.read_csv(E1)
C1 = "C1 ablation: TPOOL + charge-neutral first [domain knowledge]"
ks = ["recall@10", "recall@100", "recall@500", "recall@1000", "MRR"]
# 1. equivalence check
chk = A[A.method.isin(["TPOOL", C1])].merge(M[M.method.isin(["TPOOL", C1])], on=["system", "split", "method", "subset"], suffixes=("", "_e1"))
dmax = max(float(np.nanmax(np.abs(chk[k] - chk[k + "_e1"]))) for k in ks)
lines = [f"Equivalence check vs experiments_v06/results/metrics_e1.csv: {len(chk)} rows (TPOOL, C1 x 80 systems x 5 splits x 2 subsets), max |diff| over {ks} = {dmax:.2e}"]
# 2. arm table
order = ["TPOOL", C1] + sorted(m for m in A.method.unique() if m.startswith("C2"))
rows = []
for sub in ["all", "novel"]:
    for m in order:
        d = A[(A.method == m) & (A.subset == sub)]
        per = d.groupby("split")[ks].mean()                       # mean over systems, per split
        p02 = per.loc[["A0", "A1", "A2"]]
        r = dict(subset=sub, method=m)
        sm = d.groupby("system")[ks].mean().mean()                # manuscript aggregation: mean over systems of 5-split means
        for k in ks: r[k + "_mean"] = sm[k]; r[k + "_sd"] = per[k].std(ddof=1); r[k + "_mean_A0-A2"] = p02[k].mean(); r[k + "_sd_A0-A2"] = p02[k].std(ddof=1)
        rows.append(r)
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "c2_arm_table.csv"), index=False)
# 3. paired contrasts, unit = system (mean of 5 splits), 10,000 system-cluster bootstrap resamples
rng = np.random.default_rng(20261126); B = 10000
def sysmean(m, sub, k): return A[(A.method == m) & (A.subset == sub)].groupby("system")[k].mean()
con = []
pairs = [("C2a Hautier substitution max P [domain knowledge]", "TPOOL"), ("C2b TPOOL, ties broken by substitution P [domain knowledge]", "TPOOL"),
         ("C2c substitution-weighted pooled template count [domain knowledge]", "TPOOL"), ("C2d substitution-reachable first, ordered by TPOOL [domain knowledge]", "TPOOL"),
         ("C2d substitution-reachable first, ordered by TPOOL [domain knowledge]", C1)]
for a, b in pairs:
    for sub, k in [("all", "recall@100"), ("all", "recall@500"), ("novel", "recall@100"), ("novel", "recall@500")]:
        x, y = sysmean(a, sub, k), sysmean(b, sub, k); d = (x - y).dropna(); v = d.values
        bs = np.array([v[rng.integers(0, len(v), len(v))].mean() for _ in range(B)])
        try: p = wilcoxon(v[v != 0]).pvalue if (v != 0).sum() > 0 else 1.0
        except ValueError: p = np.nan
        con.append(dict(contrast=f"{a.split(' [')[0]} - {b.split(' [')[0]}", subset=sub, metric=k, n=len(v), mean_diff=v.mean(), ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5),
                        wins=int((v > 1e-12).sum()), losses=int((v < -1e-12).sum()), ties=int((np.abs(v) <= 1e-12).sum()), wilcoxon_p_two_sided_uncorrected=p))
Cn = pd.DataFrame(con); Cn.to_csv(os.path.join(OUT, "c2_contrasts.csv"), index=False)
# 4. coverage
a = A[(A.subset == "all") & (A.method == "TPOOL")]
cov = dict(test_positives_reachable_by_substitution_mean=float(a.test_ionic_with_source.mean()), reachable_candidates_per_system_median=float(a.groupby("system").n_cand_reachable.mean().median()),
           neutral_candidates_per_system_median=float(a.groupby("system").n_cand_neutral.mean().median()), candidates_per_system=41369,
           systems_with_zero_reachable_test=int((a.groupby("system").test_ionic_with_source.mean() == 0).sum()))
json.dump(dict(check=lines[0], coverage=cov), open(os.path.join(OUT, "c2_checks.json"), "w"), indent=1)
# 5. markdown
f = lambda r, k: f"{r[k+'_mean']:.3f} ± {r[k+'_sd']:.3f}"
md = ["# C2 substitution ablation (R2.2), V06 E1 protocol, 80 systems x splits A0-A4", "", lines[0], "", "Coverage: " + json.dumps(cov), "",
      "Mean = mean over the 80 systems of each system's 5-split mean (same aggregation as manuscript Table 2); ± = sd across the 5 per-split means (splits A0-A4 = seeds 0-4). c2_arm_table.csv also has the seeds 0-2 (A0-A2) subset.", "",
      "| Arm | R@10 | R@100 | R@500 | R@1000 | Novel R@100 | Novel R@500 |", "|---|---|---|---|---|---|---|"]
for m in order:
    ra = T[(T.method == m) & (T.subset == "all")].iloc[0]; rv = T[(T.method == m) & (T.subset == "novel")].iloc[0]
    md.append(f"| {m} | {f(ra,'recall@10')} | {f(ra,'recall@100')} | {f(ra,'recall@500')} | {f(ra,'recall@1000')} | {f(rv,'recall@100')} | {f(rv,'recall@500')} |")
md += ["", "Paired contrasts (unit = system, mean of 5 splits; 95% system-cluster bootstrap CI, 10,000 resamples; Wilcoxon two-sided, uncorrected, exploratory):", "",
       "| Contrast | Subset | Metric | Mean diff | 95% CI | W/L/T | p |", "|---|---|---|---|---|---|---|"]
for _, r in Cn.iterrows():
    md.append(f"| {r.contrast} | {r.subset} | {r.metric} | {r.mean_diff:+.3f} | [{r.ci_lo:+.3f}, {r.ci_hi:+.3f}] | {r.wins}/{r.losses}/{r.ties} | {r.wilcoxon_p_two_sided_uncorrected:.2g} |")
open(os.path.join(OUT, "C2_SUMMARY.md"), "w").write("\n".join(md) + "\n"); print("\n".join(md))
