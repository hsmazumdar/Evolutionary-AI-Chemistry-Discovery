"""AMENDMENT_V06-R1 shared helpers for R1.3 / R2 (exploratory). Memory-light re-implementation of the V06 network
pipeline: every 4-element V06 candidate space has the same integer composition list cs.t (only the element order
differs), so one global fraction tensor FR plus per-system element indices replace the 80 full CandidateSpace objects
(2.2 GB with features). Equivalence with frozen run_v06.py is checked end-to-end in smoke mode (recall@100 of the V06
default networks with the V06 seed must equal experiments_v06/results/metrics_e1.csv).
Writes new files only; never touches experiments_v06/."""
import os, sys, pickle, time
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"): os.environ[_v] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "experiments_v06"))
_argv = sys.argv; sys.argv = [sys.argv[0], "e1"]
import numpy as np, pandas as pd, torch
import run_v06 as R
sys.argv = _argv
CACHE = os.environ.get("R1_SPACECACHE", "<WORKDIR>/results/_spacecache/spaces_v06.pkl")
POSCOLS = ["key", "cand_idx", "formula_anonymous", "composition", "nelements"]

def build_cache():
    """Run once in its own process: extracts compositions, positives and A-splits from R.space (frozen V06 code)."""
    os.makedirs(os.path.dirname(CACHE), exist_ok=True); T = None; D = {}
    for s in R.STUDY:
        cs, pos, _ = R.space(s); t = np.array(cs.t, np.int16)
        if T is None: T = t
        assert np.array_equal(T, t) and list(cs.EL) == sorted(s.split("-"))
        if len(D) < 2:                                         # tensor equivalence check vs frozen comp_tensors
            I0, F0 = R.comp_tensors(cs); I1, F1 = comp_tensors_from(sorted(cs.EL), T)
            assert torch.equal(I0, I1) and torch.equal(F0, F1)
        D[s] = dict(els=sorted(cs.EL), pos=pos[POSCOLS].copy(), splits=R.splits(s, "A", R.NS))
        R.space.cache_clear()
    pickle.dump(dict(T=T, systems=D), open(CACHE, "wb")); print("cache written", CACHE, len(D), T.shape)

def comp_tensors_from(els, T):
    F = T.astype(float) / T.sum(1, keepdims=True)
    return torch.tensor([R.VI[e] for e in els]).repeat(len(T), 1), torch.tensor(F, dtype=torch.float32)

_C = None
def C():
    global _C
    if _C is None:
        _C = pickle.load(open(CACHE, "rb")); T = _C["T"]; _C["N"] = len(T)
        _C["FR"] = torch.tensor(T.astype(float) / T.sum(1, keepdims=True), dtype=torch.float32)
    return _C
def idx_of(s): c = C(); return torch.tensor([R.VI[e] for e in c["systems"][s]["els"]]).repeat(c["N"], 1)
def pos_of(s): return C()["systems"][s]["pos"]
def splits_of(s): return C()["systems"][s]["splits"]

def pooled_extra(target, exclude_keys, rng, sources=None):
    """== run_v06.pooled_net_extra (same rng call sequence), from the compact cache."""
    c = C(); FR = c["FR"]; N = c["N"]; Pi, Pf, Ui, Uf = [], [], [], []
    for o in (sources if sources is not None else R.STUDY):
        if o == target: continue
        opos = pos_of(o); I = idx_of(o); keep = ~opos.key.isin(exclude_keys).values; pc = opos.cand_idx.values[keep]
        if len(pc): Pi.append(I[pc]); Pf.append(FR[pc])
        uu = np.setdiff1d(np.arange(N), opos.cand_idx.values); uu = rng.choice(uu, min(len(uu), 1000), replace=False); Ui.append(I[uu]); Uf.append(FR[uu])
    return torch.cat(Pi), torch.cat(Pf), torch.cat(Ui), torch.cat(Uf)

def unl_sample(N, pos_c, seed):
    """== the Us draw in run_v06.learned_scores."""
    U = np.setdiff1d(np.arange(N), pos_c); return np.random.default_rng(seed).choice(U, min(len(U), 4000), replace=False)

def score_all(net, IDX, FR):
    with torch.no_grad(): return np.concatenate([net(IDX[i:i + 8192], FR[i:i + 8192]).numpy() for i in range(0, len(IDX), 8192)]).astype(float)

def train_curve(make, IDX, FR, P_rows, U_rows, seed, extra=None, steps=1500, lr=3e-3, ratio=5, checkpoints=(), on_ckpt=None, log_every=250, n_score=None):
    """== run_v06.train_net when lr=3e-3, ratio=5 (bu = ratio*bp, positive weight = ratio). Constant lr and a sequential
    batch rng mean the state at step k of a longer run equals a k-step run, so checkpoints give the steps grid exactly.
    on_ckpt(step, scores) is called at each checkpoint; returns (losses per log window, final scores).
    n_score: score only the first n_score rows of IDX/FR (default: all rows, as V06)."""
    torch.manual_seed(seed); rng = np.random.default_rng(seed); net = make(); opt = torch.optim.Adam(net.parameters(), lr=lr, weight_decay=1e-4)
    Pi, Pf, Ui, Uf = IDX[P_rows], FR[P_rows], IDX[U_rows], FR[U_rows]
    if extra is not None: Pi, Pf, Ui, Uf = torch.cat([Pi, extra[0]]), torch.cat([Pf, extra[1]]), torch.cat([Ui, extra[2]]), torch.cat([Uf, extra[3]])
    bp = min(64, len(Pi)); bu = ratio * bp; y = torch.cat([torch.ones(bp), torch.zeros(bu)]); w = torch.where(y == 1, float(ratio), 1.0)
    ck = set(checkpoints); losses = []; acc = 0.0
    for st in range(1, steps + 1):
        a, b = torch.from_numpy(rng.integers(0, len(Pi), bp)), torch.from_numpy(rng.integers(0, len(Ui), bu))
        loss = (torch.nn.functional.binary_cross_entropy_with_logits(net(torch.cat([Pi[a], Ui[b]]), torch.cat([Pf[a], Uf[b]])), y, reduction="none") * w).mean()
        opt.zero_grad(); loss.backward(); opt.step(); acc += loss.item()
        if st % log_every == 0: losses.append((st, acc / log_every)); acc = 0.0
        if st in ck and on_ckpt is not None: on_ckpt(st, score_all(net, IDX[:n_score], FR[:n_score]))
    return losses, score_all(net, IDX[:n_score], FR[:n_score])

def recall_k(score, remove, test, k=100):
    """tie-fair expected recall@k exactly as run_v06.metrics."""
    s = score.astype(float).copy(); s[remove] = -np.inf; st = s[test]; srt = np.sort(s)
    g = len(s) - np.searchsorted(srt, st, "right"); t = np.searchsorted(srt, st, "right") - np.searchsorted(srt, st, "left")
    return float(np.mean(np.clip((k - g) / t, 0, 1))) if len(test) else np.nan

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "build":
    build_cache()
