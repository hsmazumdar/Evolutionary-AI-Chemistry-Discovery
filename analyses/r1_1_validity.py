"""AMENDMENT_V06-R1, analysis R1.1 (exploratory): chemical validity of ranked candidates.
Recomputes the V06 E1 rankings with the frozen run_v06.py code and seeds (no inner validation: blend weights w and the
inner-selected best learned arm are read from experiments_v06/results/metrics_e1.csv), then scores validity.
Writes new files only (to OUT); never touches experiments_v06/.
Usage: python analyses/r1_1_validity.py OUTDIR [nproc]"""
import os, sys, json, time
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"): os.environ[_v] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "experiments_v06"))
OUT = sys.argv[1]; NP = int(sys.argv[2]) if len(sys.argv) > 2 else 8
sys.argv = [sys.argv[0], "e1"]
import numpy as np, pandas as pd, torch
from multiprocessing import Pool
import run_v06 as R
from smact.screening import smact_validity

ANIONS = {"N", "O", "F", "S", "Cl", "Se", "Br", "Te", "I"}
group = lambda s: "ionic" if set(s.split("-")) & ANIONS else "non-ionic"
KS = [100, 500]
M0 = pd.read_csv(os.path.join(ROOT, "experiments_v06", "results", "metrics_e1.csv"))
M0a = M0[M0.subset == "all"]
BL = {"BLEND (RF + TPOOL)": "PU-RF", "B3a BLEND (Magpie-GB + TPOOL)": "B1 Magpie-GB PU", "B3b BLEND (Roost + TPOOL)": "B2 Roost-style PU"}

def validity_masks(s):
    f = os.path.join(OUT, "cache", f"valid_{s}.npz")
    if os.path.exists(f): z = np.load(f); return z["smact"], z["cb"]
    cs, _, _ = R.space(s); els = sorted(cs.EL)
    fm = lambda t: "".join(f"{e}{int(c)}" for e, c in zip(els, t) if c)
    sm = np.array([bool(smact_validity(fm(t), use_pauling_test=True, include_alloys=True)) for t in cs.t])
    cb = R.neutral_mask(cs); np.savez(f, smact=sm, cb=cb); return sm, cb

def tiefair(s, test, k):
    st = s[test]; srt = np.sort(s); g = len(s) - np.searchsorted(srt, st, "right"); t = np.searchsorted(srt, st, "right") - np.searchsorted(srt, st, "left")
    return np.clip((k - g) / np.maximum(t, 1), 0, 1)

def job(arg):
    torch.set_num_threads(1); T0 = time.time()
    s, (sid, tr, te, drop) = arg; cs, pos, _ = R.space(s); seed = int(sid[1:])
    trc, tec = pos.cand_idx.values[tr], pos.cand_idx.values[te]; remove = trc.astype(int); tk = set(pos.key.values[te])
    C = R.source_counter(s, tk, False); Cs = R.source_counter(s, tk, True)
    Xm = R.magpie_X(cs); IDX, FR = R.comp_tensors(cs); extra = R.pooled_net_extra(s, tk, np.random.default_rng(seed))
    L = R.learned_scores(cs, trc, seed, Xm, IDX, FR, extra); tp = R.core.template_prior(cs, trc, C)
    m = M0a[(M0a.system == s) & (M0a.split == sid)].set_index("method")
    rn = R.rn; nm = R.neutral_mask(cs)
    S = {"TPOOL": tp, "template target-only": R.core.template_prior(cs, trc), "random": np.random.default_rng(seed).random(len(cs.t)),
         "TPOOL strict-leakage": R.core.template_prior(cs, trc, Cs),
         "C1 ablation: TPOOL + charge-neutral first [domain knowledge]": rn(tp) + 2.0 * nm}
    for b, a in BL.items(): w = float(m.loc[b, "w"]); S[b] = w * rn(L[a]) + (1 - w) * rn(tp)
    S.update(L); S["BEST-LEARNED (inner-selected)"] = L[m.loc["BEST-LEARNED (inner-selected)", "best_learned"]]
    sm, cb = validity_masks(s); rows = []
    for meth, v in S.items():
        sc = v.astype(float).copy(); sc[remove] = -np.inf
        chk = R.metrics(v, remove, tec)["recall@100"]
        order = np.argsort(-sc, kind="stable"); lab = np.zeros(len(sc), bool); lab[tec] = True
        r = dict(system=s, group=group(s), split=sid, method=meth, n_test=len(tec), recall100_recomputed=chk,
                 recall100_v06=float(m.loc[meth, "recall@100"]))
        for vn, vm in (("smact", sm), ("cb", cb)):
            r[f"pos_pass_{vn}"] = float(vm[tec].mean())
            fs = sc.copy(); fs[~vm] = -np.inf; vt = tec[vm[tec]]
            for k in KS:
                top = order[:k]; r[f"validfrac_top{k}_{vn}"] = float(vm[top].mean())
                tu = top[~lab[top]]; r[f"validfrac_unlab_top{k}_{vn}"] = float(vm[tu].mean()) if len(tu) else np.nan
                h = tiefair(fs, tec, k); h[~vm[tec]] = 0; r[f"frecall@{k}_{vn}_all"] = float(h.mean())
                r[f"frecall@{k}_{vn}_validpos"] = float(tiefair(fs, vt, k).mean()) if len(vt) else np.nan
        rows.append(r)
    print("done", s, sid, round(time.time() - T0), flush=True); return rows

if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "cache"), exist_ok=True); T0 = time.time()
    with Pool(NP) as p: p.map(validity_masks, R.STUDY)
    print("validity masks", round(time.time() - T0), flush=True)
    jobs = R.build_jobs()
    if os.environ.get("R1_LIMIT"): jobs = jobs[: int(os.environ["R1_LIMIT"])]
    with Pool(NP) as p: D = pd.DataFrame([r for x in p.imap_unordered(job, jobs, chunksize=1) for r in x])
    D.to_csv(os.path.join(OUT, "r1_1_validity_per_split.csv"), index=False); print("runtime_s", round(time.time() - T0))
