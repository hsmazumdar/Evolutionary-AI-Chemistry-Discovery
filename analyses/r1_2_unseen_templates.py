"""AMENDMENT_V06-R1, analysis R1.2 (exploratory): globally-unseen templates.
A held-out positive is globally unseen if its template is absent from (i) the target system's training positives and
(ii) every pooled source used by TPOOL in that split (other 79 systems after V06 leakage removal, non-strict source).
Rankings are recomputed with the frozen run_v06.py code and seeds exactly as in r1_1_validity.py (w and best-learned from
metrics_e1.csv). Training positives and all other held-out positives are removed from the ranking (as in E4); tie-fair
expected hits are summed per (system, split, method). Writes new files only. Usage: python r1_2_unseen_templates.py OUTDIR [nproc]"""
import os, sys, json, time
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"): os.environ[_v] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "experiments_v06"))
OUT = sys.argv[1]; NP = int(sys.argv[2]) if len(sys.argv) > 2 else 8
sys.argv = [sys.argv[0], "e1"]
import numpy as np, pandas as pd, torch
from multiprocessing import Pool
import run_v06 as R
KS = [100, 500, 1000]
M0 = pd.read_csv(os.path.join(ROOT, "experiments_v06", "results", "metrics_e1.csv")); M0a = M0[M0.subset == "all"]
BL = {"BLEND (RF + TPOOL)": "PU-RF", "B3a BLEND (Magpie-GB + TPOOL)": "B1 Magpie-GB PU", "B3b BLEND (Roost + TPOOL)": "B2 Roost-style PU"}

def hits(score, remove, test, k):
    s = score.astype(float).copy(); s[remove] = -np.inf; st = s[test]; srt = np.sort(s)
    g = len(s) - np.searchsorted(srt, st, "right"); t = np.searchsorted(srt, st, "right") - np.searchsorted(srt, st, "left")
    return np.clip((k - g) / np.maximum(t, 1), 0, 1)

def job(arg):
    torch.set_num_threads(1); T0 = time.time()
    s, (sid, tr, te, drop) = arg; cs, pos, _ = R.space(s); seed = int(sid[1:])
    trc, tec = pos.cand_idx.values[tr], pos.cand_idx.values[te]; tk = set(pos.key.values[te])
    C = R.source_counter(s, tk, False); Cs = R.source_counter(s, tk, True)
    trt = {R.tpl(cs.t[j]) for j in trc}
    uns = np.array([(R.tpl(cs.t[j]) not in trt) and (C.get(R.tpl(cs.t[j]), 0) == 0) for j in tec], bool)
    ar = pos.nelements.values[te]
    base = dict(system=s, split=sid, n_test=len(tec), n_unseen=int(uns.sum()), n_unseen_bin=int((uns & (ar == 2)).sum()),
                n_unseen_ter=int((uns & (ar == 3)).sum()), n_unseen_quat=int((uns & (ar == 4)).sum()),
                n_unseen_strictpool=int(np.sum([(R.tpl(cs.t[j]) not in trt) and (Cs.get(R.tpl(cs.t[j]), 0) == 0) for j in tec])))
    if not uns.any():
        print("done", s, sid, 0, round(time.time() - T0), flush=True); return [dict(base, method=None)]
    Xm = R.magpie_X(cs); IDX, FR = R.comp_tensors(cs); extra = R.pooled_net_extra(s, tk, np.random.default_rng(seed))
    L = R.learned_scores(cs, trc, seed, Xm, IDX, FR, extra); tp = R.core.template_prior(cs, trc, C)
    m = M0a[(M0a.system == s) & (M0a.split == sid)].set_index("method"); rn = R.rn; nm = R.neutral_mask(cs)
    S = {"TPOOL": tp, "template target-only": R.core.template_prior(cs, trc), "random": np.random.default_rng(seed).random(len(cs.t)),
         "TPOOL strict-leakage": R.core.template_prior(cs, trc, Cs),
         "C1 ablation: TPOOL + charge-neutral first [domain knowledge]": rn(tp) + 2.0 * nm}
    for b, a in BL.items(): w = float(m.loc[b, "w"]); S[b] = w * rn(L[a]) + (1 - w) * rn(tp)
    S.update(L); S["BEST-LEARNED (inner-selected)"] = L[m.loc["BEST-LEARNED (inner-selected)", "best_learned"]]
    ut = tec[uns]; rem = np.r_[trc, tec[~uns]].astype(int); rows = []
    for meth, v in S.items():
        r = dict(base, method=meth, recall100_check=R.metrics(v, trc.astype(int), tec)["recall@100"], recall100_v06=float(m.loc[meth, "recall@100"]))
        for k in KS:
            h = hits(v, rem, ut, k); r[f"hits@{k}"] = float(h.sum())
            for a, nmA in ((2, "bin"), (3, "ter"), (4, "quat")): r[f"hits@{k}_{nmA}"] = float(h[ar[uns] == a].sum())
        # TPOOL score value of the unseen positives relative to the k-th best remaining candidate (diagnostic)
        rows.append(r)
    print("done", s, sid, int(uns.sum()), round(time.time() - T0), flush=True); return rows

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); T0 = time.time(); jobs = R.build_jobs()
    if os.environ.get("R1_LIMIT"): jobs = jobs[: int(os.environ["R1_LIMIT"])]
    with Pool(NP) as p: D = pd.DataFrame([r for x in p.imap_unordered(job, jobs, chunksize=1) for r in x])
    D.to_csv(os.path.join(OUT, "r1_2_unseen_per_split.csv"), index=False); print("runtime_s", round(time.time() - T0))
