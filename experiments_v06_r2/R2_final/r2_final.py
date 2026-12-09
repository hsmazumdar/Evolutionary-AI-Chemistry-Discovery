"""R2 (pooled large-data training) final merge + paper tables (27 Nov 2026).
Checks all 2000 test parts (80 systems x A0-A4 x 5 jobs: PU-RF, Magpie-GB PU, Roost-style, SynthNN-style, templates[TPOOL-MP+TPOOL]),
re-merges them, verifies against r2_test_per_split.csv, and tabulates system-unit means with system-cluster bootstrap CIs and
paired contrasts vs TPOOL. V06 frozen metrics (metrics_e1.csv, subset 'all') are shown for reference.
Usage: python r2_final.py"""
import os, glob, json, datetime, numpy as np, pandas as pd
R = r"<WORKDIR>"; W = os.path.join(R, "R2_i9"); O = os.path.join(W, "results", "r2"); OUT = os.path.join(R, "R2_final")
os.makedirs(OUT, exist_ok=True); now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")
import sys; sys.path.insert(0, os.path.join(W, "rev", "analyses"))
STUDY = None
try:
    os.environ.setdefault("R1_SPACECACHE", os.path.join(W, "spacecache", "spaces_v06.pkl")); import r1_nets as N; STUDY = list(N.R.STUDY); ROOT = N.ROOT
except Exception as e:
    print("r1_nets import failed:", e); ROOT = os.path.join(W, "rev")
ARMS = ["PU-RF", "Magpie-GB PU", "Roost-style", "SynthNN-style", "templates"]
fs = glob.glob(os.path.join(O, "parts", "test__*.csv")); names = {os.path.basename(f)[:-4] for f in fs if os.path.getsize(f) > 5}
systems = STUDY or sorted({n.split("__")[1] for n in names})
exp = [f"test__{s}__A{i}__{a}" for s in systems for i in range(5) for a in ARMS]; miss = [e for e in exp if e not in names]
T = pd.concat([pd.read_csv(os.path.join(O, "parts", e + ".csv")) for e in exp if e in names], ignore_index=True)
T.to_csv(os.path.join(OUT, "r2_test_per_split_merged.csv"), index=False)
ref = pd.read_csv(os.path.join(O, "r2_test_per_split.csv")); same = len(ref) == len(T)
ren = {"TPOOL (V06, recomputed)": "TPOOL (V06 recomputed)", "TPOOL-MP": "TPOOL-MP (pooled MP templates)",
       "PU-RF [R2 pooled-MP]": "PU-RF pooled", "Magpie-GB PU [R2 pooled-MP]": "Magpie-GB pooled", "Roost-style [R2 pooled-MP]": "Roost-style pooled", "SynthNN-style [R2 pooled-MP]": "SynthNN-style pooled"}
T["arm"] = T.method.map(ren).fillna(T.method)
tp = T[T.method == "TPOOL (V06, recomputed)"]; tpool_maxdiff = float((tp["recall@100"] - tp["recall100_v06"]).abs().max())
MET = ["recall@10", "recall@50", "recall@100", "recall@500", "recall@1000", "MRR", "novel_recall@500"]
rng = np.random.default_rng(20261021)
def boot(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; b = x[rng.integers(0, len(x), (10000, len(x)))].mean(1); return np.percentile(b, [2.5, 97.5])
S = T.groupby(["arm", "system"])[MET].mean().reset_index()
U = T.groupby(["arm"])[["unseen_hits@100", "unseen_hits@500", "unseen_hits@1000", "n_unseen", "n_test"]].sum()
order = ["TPOOL (V06 recomputed)", "TPOOL-MP (pooled MP templates)", "Magpie-GB pooled", "PU-RF pooled", "SynthNN-style pooled", "Roost-style pooled"]
rows = []
for a in order:
    d = S[S.arm == a]; r = dict(arm=a, n_systems=d.system.nunique())
    for m in MET: lo, hi = boot(d[m]); r[m + "_mean"] = d[m].mean(); r[m + "_sd"] = d[m].std(ddof=1); r[m + "_lo"] = lo; r[m + "_hi"] = hi
    for k in (100, 500, 1000): r[f"unseen_hits@{k}"] = U.loc[a, f"unseen_hits@{k}"]
    r["n_unseen_total"] = U.loc[a, "n_unseen"]; rows.append(r)
T1 = pd.DataFrame(rows); T1.to_csv(os.path.join(OUT, "table_r2_test_overall.csv"), index=False)
P = S.pivot_table(index="system", columns="arm", values="recall@100"); C = []
for a in order[1:]:
    for m in ("recall@100", "recall@500"):
        p = S.pivot_table(index="system", columns="arm", values=m); dd = p[a] - p["TPOOL (V06 recomputed)"]; lo, hi = boot(dd)
        C.append(dict(arm=a, metric=m, diff_vs_TPOOL=dd.mean(), lo=lo, hi=hi, systems_arm_better=int((dd > 0).sum()), systems_tpool_better=int((dd < 0).sum()), ties=int((dd == 0).sum())))
C = pd.DataFrame(C); C.to_csv(os.path.join(OUT, "table_r2_contrasts_vs_TPOOL.csv"), index=False)
P.to_csv(os.path.join(OUT, "table_r2_per_system_recall100.csv"))
# V06 frozen reference
v06 = None; mf = os.path.join(ROOT, "experiments_v06", "results", "metrics_e1.csv")
if os.path.exists(mf):
    M0 = pd.read_csv(mf); M0 = M0[M0.subset == "all"]; v06 = M0.groupby(["method", "system"])[["recall@100", "recall@500"]].mean().groupby("method").mean().sort_values("recall@100", ascending=False)
    v06.to_csv(os.path.join(OUT, "v06_reference_system_unit.csv"))
SEL = json.load(open(os.path.join(O, "r2_selection_final.json")))
cfgs = pd.DataFrame([dict(group=g, arm=a, selected=json.dumps(v["selected"]), selected_val_recall100=v["selected_val"], default_val_recall100=v["default_val"]) for g, d in SEL.items() for a, v in d.items()])
cfgs.to_csv(os.path.join(OUT, "table_r2_selected_configs.csv"), index=False)
ok = not miss
TAG = "FINAL" if ok else f"PARTIAL ({len(exp)-len(miss)}/2000) - NOT FOR THE PAPER"
md = [f"# R2 pooled large-data training: test results ({TAG})", "", f"Generated {now}. Test parts {len(exp)-len(miss)}/{len(exp)} present; re-merge rows {len(T)} vs r2_test_per_split.csv rows {len(ref)} ({'match' if same else 'MISMATCH'}). "
      f"TPOOL recomputed vs V06 frozen recall@100: max |diff| = {tpool_maxdiff:.2e}.",
      "System-unit: mean over A0-A4 within system, then mean (SD across systems) over 80 systems; 95% CI = system-cluster bootstrap (10,000).", "",
      "## Table R2-A. Held-out test, all 80 systems", "", "| Method | R@10 | R@50 | R@100 [95% CI] | R@500 [95% CI] | R@1000 | MRR | novel R@500 | strict-unseen hits @100/@500/@1000 (of N) |", "|---|---|---|---|---|---|---|---|---|"]
for _, r in T1.iterrows():
    g = lambda m: f"{r[m+'_mean']:.3f} ± {r[m+'_sd']:.3f}"
    md.append(f"| {r.arm} | {g('recall@10')} | {g('recall@50')} | {r['recall@100_mean']:.3f} [{r['recall@100_lo']:.3f}, {r['recall@100_hi']:.3f}] | {r['recall@500_mean']:.3f} [{r['recall@500_lo']:.3f}, {r['recall@500_hi']:.3f}] | {g('recall@1000')} | {g('MRR')} | {r['novel_recall@500_mean']:.3f} | {r['unseen_hits@100']:.0f} / {r['unseen_hits@500']:.0f} / {r['unseen_hits@1000']:.0f} (of {r['n_unseen_total']:.0f}) |")
md += ["", "## Table R2-B. Paired difference vs TPOOL (arm minus TPOOL, system unit)", "", "| Method | Metric | Diff [95% CI] | systems arm better / TPOOL better / tie |", "|---|---|---|---|"]
for _, r in C.iterrows(): md.append(f"| {r.arm} | {r.metric} | {r.diff_vs_TPOOL:+.3f} [{r.lo:+.3f}, {r.hi:+.3f}] | {r.systems_arm_better} / {r.systems_tpool_better} / {r.ties} |")
if v06 is not None:
    md += ["", "## Reference: V06 frozen results (metrics_e1.csv, subset all, system unit)", "", "| V06 method | R@100 | R@500 |", "|---|---|---|"] + [f"| {m} | {r['recall@100']:.3f} | {r['recall@500']:.3f} |" for m, r in v06.iterrows()]
open(os.path.join(OUT, "tables_r2.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
tex = [f"% R2 ({TAG}) {now}", r"\begin{table}[ht]\centering\small", r"\caption{R2: models trained on the pooled Materials Project ICSD-observed formulas (leave-group-out), evaluated on the 80 V06 systems $\times$ 5 splits. System-unit mean $\pm$ SD across systems; 95\% system-cluster bootstrap CIs.}",
       r"\begin{tabular}{lccccc}\hline", r"Method & R@100 [95\% CI] & R@500 [95\% CI] & R@1000 & MRR & novel R@500\\\hline"]
for _, r in T1.iterrows():
    tex.append(f"{r.arm} & {r['recall@100_mean']:.3f} [{r['recall@100_lo']:.3f}, {r['recall@100_hi']:.3f}] & {r['recall@500_mean']:.3f} [{r['recall@500_lo']:.3f}, {r['recall@500_hi']:.3f}] & {r['recall@1000_mean']:.3f} $\\pm$ {r['recall@1000_sd']:.3f} & {r['MRR_mean']:.3f} & {r['novel_recall@500_mean']:.3f}\\\\")
tex += [r"\hline\end{tabular}\end{table}"]; open(os.path.join(OUT, "table_r2_test.tex"), "w", encoding="utf-8").write("\n".join(tex) + "\n")
rep = [f"R2 completeness ({TAG}) {now}", f"expected {len(exp)} test parts; present {len(exp)-len(miss)}; missing {len(miss)}"] + [f"  missing {m}" for m in miss[:50]] + [f"re-merge rows {len(T)} vs r2_test_per_split.csv {len(ref)}", f"TPOOL recompute max|diff| vs V06 {tpool_maxdiff:.3e}"]
open(os.path.join(OUT, "COMPLETENESS.txt"), "w").write("\n".join(rep) + "\n"); print("\n".join(rep)); print("\n".join(md))
