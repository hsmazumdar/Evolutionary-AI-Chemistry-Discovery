"""R1.3 final merge + paper tables (27 Nov 2026).
Merge rule: split v17 (v16 until 27 Nov 13:40 IST) (MD5 checked). Each held-out system's 10 part files (A0-A4 x Roost-style/SynthNN-style) are taken ONLY
from the parts folder of the host v17 assigns it to (i9: live R1_3_i9\\results\\r1_3\\parts; others: R1_3_collected\\<host>\\parts).
Every row's `host` column must equal that host (same check as r1_3_training.load()). Set-aside folders are never read; parts for
the same system found at other hosts are listed as 'ignored' only. Inner parts likewise come only from each inner system's host.
Then runs the project's own analyses\\r1_3_summarize.py on the merged work folder and writes paper tables.
Usage: python r1_3_final.py [--expect-md5 MD5]"""
import sys, os, glob, json, hashlib, shutil, subprocess, datetime
import numpy as np, pandas as pd
R = r"<WORKDIR>"
C = os.path.join(R, "R1_3_collected"); I9 = os.path.join(R, "R1_3_i9"); OUT = os.path.join(R, "R1_3_final"); WORK = os.path.join(OUT, "work")
EXPECT = sys.argv[sys.argv.index("--expect-md5") + 1].lower() if "--expect-md5" in sys.argv else "fc625d164240f1fd93b13a135a4352e2"
SPLITF = os.path.join(I9, "r1_3_split.json"); md5 = hashlib.md5(open(SPLITF, "rb").read()).hexdigest()
if md5 != EXPECT: sys.exit(f"split MD5 {md5} != expected {EXPECT}; refusing to merge")
SPL = json.load(open(SPLITF)); NETS = ["Roost-style", "SynthNN-style"]; SPLITS = ["A0", "A1", "A2", "A3", "A4"]
PDIR = {h: os.path.join(C, h, "parts") for h in ["i7win10", "i7win11b", "vivo", "office"]}; PDIR["i9"] = os.path.join(I9, "results", "r1_3", "parts")
if os.path.exists(WORK): shutil.rmtree(WORK)
os.makedirs(os.path.join(WORK, "parts")); now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")
# ---------- held-out completeness + merge ----------
comp, frames = [], []
for s, h in SPL["heldout"].items():
    for sp in SPLITS:
        for net in NETS:
            nm = f"heldout__{s}__{sp}__{net}.csv"; f = os.path.join(PDIR[h], nm); st, nrow, note = "missing", 0, ""
            if os.path.exists(f) and os.path.getsize(f) > 5:
                x = pd.read_csv(f); nrow = len(x)
                if "host" not in x.columns or (x.host != h).any(): st, note = "bad_host", str(sorted(set(x.get("host", pd.Series(["<none>"])))))
                elif nrow != 6 or sorted(set(x.setting)) != ["default", "selected"] or sorted(set(x.nseed)) != [0, 1, 2]: st, note = "bad_rows", f"rows={nrow}"
                else: st = "ok"; frames.append(x)
            others = [o for o, d in PDIR.items() if o != h and os.path.exists(os.path.join(d, nm))]
            comp.append(dict(system=s, split=sp, net=net, assigned_host=h, status=st, rows=nrow, note=note, ignored_copies_at=";".join(others),
                             mtime=datetime.datetime.fromtimestamp(os.path.getmtime(f)).strftime("%Y-%m-%d %H:%M") if os.path.exists(f) else ""))
CP = pd.DataFrame(comp); CP.to_csv(os.path.join(OUT, "r1_3_completeness.csv"), index=False)
nok = int((CP.status == "ok").sum()); FINAL = nok == len(CP) == 800
TAG = "FINAL" if FINAL else f"PARTIAL ({nok}/800 jobs) - NOT FOR THE PAPER"
H = pd.concat(frames, ignore_index=True); H.to_csv(os.path.join(WORK, "r1_3_heldout_per_split.csv"), index=False)
H.to_csv(os.path.join(OUT, "r1_3_heldout_per_split_merged.csv"), index=False)
# ---------- inner parts (only from the inner host) + selection/grid ----------
ninner = 0
for s, h in SPL["inner"].items():
    for f in glob.glob(os.path.join(PDIR[h], f"inner__{s}__*.csv")):
        shutil.copy2(f, os.path.join(WORK, "parts")); ninner += 1
for fn in ["r1_3_selection.json", "r1_3_grid_inner.csv"]: shutil.copy2(os.path.join(I9, "results", "r1_3", fn), WORK)
SEL = json.load(open(os.path.join(WORK, "r1_3_selection.json")))
# ---------- project summariser ----------
py = sys.executable; summ = os.path.join(I9, "rev", "analyses", "r1_3_summarize.py")
r = subprocess.run([py, summ, WORK], capture_output=True, text=True); open(os.path.join(OUT, "r1_3_summarize_stdout.txt"), "w").write(r.stdout + "\n--- stderr ---\n" + r.stderr)
for fn in ["r1_3_curves.csv", "r1_3_grid_summary.csv", "r1_3_plateau.csv", "r1_3_heldout_summary.csv", "r1_3_heldout_contrasts.csv", "r1_3_curves.png"]:
    if os.path.exists(os.path.join(WORK, fn)): shutil.copy2(os.path.join(WORK, fn), OUT)
# ---------- paper tables ----------
MET = ["recall@10", "recall@50", "recall@100", "recall@500", "recall@1000", "MRR"]
rng = np.random.default_rng(20261021)
def boot(x):
    x = np.asarray(x, float); b = x[rng.integers(0, len(x), (10000, len(x)))].mean(1); return np.percentile(b, [2.5, 97.5])
def cfg(net, lab): c = SEL[net]["selected" if lab == "selected" else "default"]; return f"H{c['H']} lr{c['lr']:g} U:P {c['ratio']} {c['steps']} steps"
sysm = H.groupby(["net", "setting", "system"])[MET + ["recall100_v06_default_v06seed"]].mean().reset_index()   # system unit
T1 = []
for (net, lab), d in sysm.groupby(["net", "setting"]):
    row = dict(net=net, setting=lab, config=cfg(net, lab), n_systems=len(d))
    for m in MET: lo, hi = boot(d[m]); row[m + "_mean"] = d[m].mean(); row[m + "_sd"] = d[m].std(ddof=1); row[m + "_lo"] = lo; row[m + "_hi"] = hi
    row["v06_reference_recall100"] = d.recall100_v06_default_v06seed.mean(); T1.append(row)
T1 = pd.DataFrame(T1); T1.to_csv(os.path.join(OUT, "table_r1_3_heldout_overall.csv"), index=False)
ss = H.groupby(["net", "setting", "split", "system"])[MET].mean().reset_index()
T2 = ss.groupby(["net", "setting", "split"])[MET].agg(["mean", "std", "count"]); T2.columns = [f"{a}_{b}" for a, b in T2.columns]; T2 = T2.reset_index()
T2.to_csv(os.path.join(OUT, "table_r1_3_heldout_by_split.csv"), index=False)
P = sysm.pivot_table(index="system", columns=["net", "setting"], values="recall@100"); P.columns = [f"{a}|{b}" for a, b in P.columns]
P = P.join(pd.Series(SPL["heldout"], name="host")); P.to_csv(os.path.join(OUT, "table_r1_3_heldout_per_system_recall100.csv"))
CT = []
for net in NETS:
    p = sysm[sysm.net == net].pivot_table(index="system", columns="setting", values="recall@100").dropna(); dd = p["selected"] - p["default"]; lo, hi = boot(dd)
    CT.append(dict(net=net, contrast="selected - default, held-out recall@100 (system unit)", mean_diff=dd.mean(), lo=lo, hi=hi, n_systems=len(dd), systems_better=int((dd > 0).sum()), systems_worse=int((dd < 0).sum())))
CT = pd.DataFrame(CT); CT.to_csv(os.path.join(OUT, "table_r1_3_selected_minus_default.csv"), index=False)
f3 = lambda v: f"{v:.3f}"
md = [f"# R1.3 held-out results ({TAG})", "", f"Generated {now}. Split v17 MD5 {md5}. Held-out jobs merged: {nok}/800 "
      f"({CP[CP.status=='ok'].system.nunique()} systems with >=1 job; {int(CP.groupby('system').status.apply(lambda z: (z=='ok').all()).sum())} complete). Inner parts: {ninner}.",
      "System-unit statistics: mean over 5 splits x 3 network seeds within a system, then mean (SD across systems) over systems; 95% CI = system-cluster bootstrap (10,000).", "",
      "## Table A. Held-out performance, all systems", "",
      "| Model | Setting | Configuration | n | R@10 | R@50 | R@100 [95% CI] | R@500 | R@1000 | MRR |", "|---|---|---|---|---|---|---|---|---|---|"]
for i_, r_ in T1.iterrows():
    g = lambda m: f"{r_[m+'_mean']:.3f} ± {r_[m+'_sd']:.3f}"
    md.append(f"| {r_.net} | {r_.setting} | {r_.config} | {r_.n_systems} | {g('recall@10')} | {g('recall@50')} | {r_['recall@100_mean']:.3f} [{r_['recall@100_lo']:.3f}, {r_['recall@100_hi']:.3f}] | {g('recall@500')} | {g('recall@1000')} | {g('MRR')} |")
md += ["", "V06 registered reference (same systems, V06 seed): " + "; ".join(f"{r_.net} recall@100 = {r_.v06_reference_recall100:.3f}" for r_ in T1[T1.setting == 'default'].itertuples()), "",
       "## Table B. Selected minus default (held-out recall@100)", "", "| Model | Mean diff [95% CI] | n | better / worse systems |", "|---|---|---|---|"]
for r_ in CT.itertuples(): md.append(f"| {r_.net} | {r_.mean_diff:+.3f} [{r_.lo:+.3f}, {r_.hi:+.3f}] | {r_.n_systems} | {r_.systems_better} / {r_.systems_worse} |")
md += ["", "## Table C. Held-out recall@100 by split (mean ± SD across systems)", "", "| Model | Setting | A0 | A1 | A2 | A3 | A4 |", "|---|---|---|---|---|---|---|"]
for (net, lab), d in T2.groupby(["net", "setting"]):
    d = d.set_index("split"); md.append(f"| {net} | {lab} | " + " | ".join(f"{d.loc[s_, 'recall@100_mean']:.3f} ± {d.loc[s_, 'recall@100_std']:.3f} (n={int(d.loc[s_, 'recall@100_count'])})" if s_ in d.index else "-" for s_ in SPLITS) + " |")
open(os.path.join(OUT, "tables_r1_3.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
tex = [f"% R1.3 held-out ({TAG}); generated {now}; split v17 {md5}", r"\begin{table}[ht]\centering\small", r"\caption{R1.3 training-sufficiency sensitivity: held-out recall on the 80 V06 systems (system-unit mean $\pm$ SD across systems; 95\% system-cluster bootstrap CI for recall@100). Default = V06 registered settings; selected = best inner-validation setting.}",
       r"\begin{tabular}{llcccccc}\hline", r"Model & Setting & $n$ & R@10 & R@100 [95\% CI] & R@500 & R@1000 & MRR\\\hline"]
for i_, r_ in T1.iterrows():
    g = lambda m: f"{r_[m+'_mean']:.3f} $\\pm$ {r_[m+'_sd']:.3f}"
    tex.append(f"{r_.net} & {r_.setting} & {r_.n_systems} & {g('recall@10')} & {r_['recall@100_mean']:.3f} [{r_['recall@100_lo']:.3f}, {r_['recall@100_hi']:.3f}] & {g('recall@500')} & {g('recall@1000')} & {g('MRR')}\\\\")
tex += [r"\hline\end{tabular}\end{table}"]
open(os.path.join(OUT, "table_r1_3_heldout.tex"), "w", encoding="utf-8").write("\n".join(tex) + "\n")
miss = CP[CP.status != "ok"]
rep = [f"R1.3 completeness ({TAG}) {now}", f"split v17 MD5 {md5}", f"expected 800 = 80 systems x 5 splits x 2 nets; ok {nok}; missing {int((CP.status=='missing').sum())}; bad {int(CP.status.str.startswith('bad').sum())}", "",
       "ok jobs by assigned host:", CP[CP.status == "ok"].groupby("assigned_host").size().to_string(), "", "expected by host:", CP.groupby("assigned_host").size().to_string(), "",
       "not ok (system split net host status note):"] + [f"  {r_.system} {r_.split} {r_.net} {r_.assigned_host} {r_.status} {r_.note}" for r_ in miss.itertuples()] + ["",
       f"copies of assigned jobs found at NON-assigned hosts (ignored, never merged): {int((CP.ignored_copies_at != '').sum())}",
       f"summarize.py exit code {r.returncode}"]
open(os.path.join(OUT, "COMPLETENESS.txt"), "w").write("\n".join(rep) + "\n"); print("\n".join(rep[:4])); print("\n".join(md))
