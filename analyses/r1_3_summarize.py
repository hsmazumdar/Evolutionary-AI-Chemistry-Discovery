"""Summarise R1.3 (exploratory): training curves (default setting, inner fold 1), the one-factor-at-a-time grid on the
16-system subset (inner recall@100, mean and SD over network seeds), and held-out recall@100 of the default and selected
settings on all 80 systems. System-cluster bootstrap 95% CIs (10,000, seed 20261021); Wilcoxon descriptive only.
Usage: python r1_3_summarize.py OUTDIR"""
import sys, os, glob, json, numpy as np, pandas as pd
from scipy.stats import wilcoxon
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
O = sys.argv[1]; rng = np.random.default_rng(20261021)
def ci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2: return (np.nan, np.nan)
    b = x[rng.integers(0, len(x), (10000, len(x)))].mean(1); return tuple(np.percentile(b, [2.5, 97.5]))
I = pd.concat([pd.read_csv(f) for f in glob.glob(os.path.join(O, "parts", "inner__*.csv")) if os.path.getsize(f) > 5], ignore_index=True)
SEL = json.load(open(os.path.join(O, "r1_3_selection.json")))
def seedwise(df, col):          # system-unit mean per seed -> (mean over seeds, SD over seeds)
    v = df.groupby(["nseed", "system"])[col].mean().groupby("nseed").mean(); return v.mean(), v.std(ddof=1), len(df.system.unique())
# curves
C = []
for (net, st), d in I[I.run == "default"].groupby(["net", "step"]):
    m, sd, n = seedwise(d, "inner_recall100"); lm, lsd, _ = seedwise(d, "loss")
    C.append(dict(net=net, step=st, inner_recall100=m, inner_recall100_sd_seeds=sd, loss=lm, loss_sd_seeds=lsd, n_systems=n))
C = pd.DataFrame(C); C.to_csv(os.path.join(O, "r1_3_curves.csv"), index=False)
# grid with seed SDs
G = pd.read_csv(os.path.join(O, "r1_3_grid_inner.csv")); sds = []
for r in G.itertuples():
    X = I[(I.net == r.net) & (I.H == r.H) & np.isclose(I.lr, r.lr) & (I.ratio == r.ratio) & (I.step == r.steps)]
    X = X[X.run == ("default" if r.factor == "steps" else X.run)]
    if r.factor == "combo": X = X[X.run == "combo"]
    elif r.factor != "steps": X = X[X.run != "default"] if not r.is_default else X
    m, sd, n = seedwise(X, "inner_recall100"); sds.append((m, sd, n))
G["inner_recall100_check"], G["sd_seeds"], G["n_systems"] = zip(*sds); G.to_csv(os.path.join(O, "r1_3_grid_summary.csv"), index=False)
# plateau: paired (per system) inner recall at grid steps vs 1,500 on the default curve
P = []
for net, d in I[I.run == "default"].groupby("net"):
    S = d.groupby(["system", "step"]).inner_recall100.mean().unstack()
    st0 = 1500 if 1500 in S.columns else S.columns.min()
    for st in [s for s in (3000, 6000, 10000, 20000) if s in S.columns] + ["max_over_steps"]:
        x = S.max(1) if st == "max_over_steps" else S[st]; dd = x - S[st0]; lo, hi = ci(dd)
        P.append(dict(net=net, contrast=f"inner@{st} - inner@{st0}", mean_diff=dd.mean(), lo=lo, hi=hi, n_systems=len(dd)))
    cm = C[C.net == net].set_index("step").inner_recall100
    P.append(dict(net=net, contrast="curve: step of max mean inner recall", mean_diff=float(cm.idxmax()), lo=float(cm.max()), hi=float(cm.get(st0, np.nan)), n_systems=len(S)))
P = pd.DataFrame(P); P.to_csv(os.path.join(O, "r1_3_plateau.csv"), index=False)
# held-out
Hf = os.path.join(O, "r1_3_heldout_per_split.csv"); HS = None
if os.path.exists(Hf):
    H = pd.read_csv(Hf); rows = []; W = []
    for (net, lab), d in H.groupby(["net", "setting"]):
        m, sd, n = seedwise(d.rename(columns={"recall@100": "r100"}), "r100"); x = d.groupby("system")["recall@100"].mean(); lo, hi = ci(x)
        rows.append(dict(net=net, setting=lab, config=json.dumps(SEL[net]["selected" if lab == "selected" else "default"]), heldout_recall100=x.mean(), lo=lo, hi=hi,
                         sd_seeds=sd, heldout_recall500=d.groupby("system")["recall@500"].mean().mean(), n_systems=n,
                         inner_recall100_subset=SEL[net]["selected_inner" if lab == "selected" else "default_inner"],
                         v06_reference_recall100_v06seed=d.groupby("system").recall100_v06_default_v06seed.mean().mean()))
        if lab == "selected":
            p = H[H.net == net].pivot_table(index="system", columns="setting", values="recall@100", aggfunc="mean"); dd = p["selected"] - p["default"]
            lo, hi = ci(dd); W.append(dict(net=net, contrast="selected - default (held-out recall@100)", mean_diff=dd.mean(), lo=lo, hi=hi,
                                          p_two_sided_descriptive=wilcoxon(dd, zero_method="pratt").pvalue if (dd != 0).any() else np.nan, n=len(dd)))
    for net in SEL:
        if SEL[net]["selected"] == SEL[net]["default"]:
            W.append(dict(net=net, contrast="selected == default (no held-out contrast)", mean_diff=0.0, lo=np.nan, hi=np.nan, p_two_sided_descriptive=np.nan, n=0))
    HS = pd.DataFrame(rows); HS.to_csv(os.path.join(O, "r1_3_heldout_summary.csv"), index=False); pd.DataFrame(W).to_csv(os.path.join(O, "r1_3_heldout_contrasts.csv"), index=False)
# figure
fig, ax = plt.subplots(2, 2, figsize=(10, 6.5), sharex=True)
for i, net in enumerate(["Roost-style", "SynthNN-style"]):
    d = C[C.net == net]
    for j, (col, lab) in enumerate((("loss", "training PU loss (250-step window mean)"), ("inner_recall100", "inner-validation recall@100"))):
        a = ax[j, i]; a.plot(d.step, d[col], color="C0" if j == 0 else "C1"); a.fill_between(d.step, d[col] - d[col + "_sd_seeds" if j else "loss_sd_seeds"], d[col] + d[col + "_sd_seeds" if j else "loss_sd_seeds"], alpha=0.25, color="C0" if j == 0 else "C1")
        a.axvline(1500, ls="--", color="grey", lw=1); a.set_ylabel(lab, fontsize=8); a.grid(alpha=0.3)
        if j == 0: a.set_title(f"{net} (V06 default; 16 systems x 5 splits x 3 seeds)", fontsize=9)
        if j == 1: a.set_xlabel("training step"); a.set_xscale("log")
fig.text(0.5, 0.005, "Dashed line: V06 default (1,500 steps). Band: +/- 1 SD across network seeds of the system-mean.", ha="center", fontsize=8)
fig.tight_layout(rect=(0, 0.02, 1, 1)); fig.savefig(os.path.join(O, "r1_3_curves.png"), dpi=200)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(G.round(4).to_string(index=False)); print(P.round(4).to_string(index=False))
if HS is not None: print(HS.round(4).to_string(index=False)); print(pd.DataFrame(W).round(4).to_string(index=False))
print(json.dumps(SEL, indent=1))
