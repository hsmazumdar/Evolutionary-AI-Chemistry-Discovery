"""AMENDMENT_V06-R1, analysis R1.3 (exploratory): training sufficiency of the Roost-style and SynthNN-style PU networks.
Phases (run in order by `all`):
  check   : equivalence check of the memory-light pipeline (r1_nets) vs frozen V06: default nets with the V06 seed must
            reproduce experiments_v06/results/metrics_e1.csv recall@100 (4 systems x 5 splits).
  inner   : 16-system subset (every 5th system in MANIFEST order), splits A0-A4 (= A1-A5), network seeds 0-2.
            Family-grouped inner fold 1 (first of the V06 3 folds; training positives only). Default setting trained to
            20,000 steps, PU loss and inner-validation recall@100 every 250 steps (curve; steps grid read off it exactly).
            One-factor-at-a-time: width, lr, U:P ratio at the V06 default steps (1,500).
  combo   : best value of each factor (inner recall@100 only) combined; trained on the subset if not already evaluated.
            Selected setting = highest inner recall@100 among all evaluated settings (ties: default, then fewer steps).
  heldout : default and selected setting, all 80 systems x 5 splits x seeds 0-2, trained on the full split training
            positives; held-out recall@k (tie-fair, as V06).
Writes new files only under OUT; never touches experiments_v06/. Resumable (one part file per job).
Usage: python analyses/r1_3_training.py OUT [phase=all] [nproc=4]     (R1_SMOKE=1 for a reduced smoke test)"""
import os, sys, json, time, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r1_nets as N
import numpy as np, pandas as pd, torch
from multiprocessing import Pool
R = N.R
OUT = sys.argv[1]; PHASE = sys.argv[2] if len(sys.argv) > 2 else "all"; NP = int(sys.argv[3]) if len(sys.argv) > 3 else 4
SMOKE = os.environ.get("R1_SMOKE") == "1"
SUB = R.STUDY[::5]; ALL = R.STUDY; SEEDS = [0, 1, 2]
MAXSTEPS, EVERY, DEF_STEPS = 20000, 250, 1500
STEP_GRID = [1500, 3000, 6000, 10000, 20000]
NETS = {"Roost-style": dict(make=R.Roost, H=32, Hg=[32, 64, 128], pooled=False, v06="B2 Roost-style PU"),
        "SynthNN-style": dict(make=R.SynthNN, H=64, Hg=[64, 128, 256], pooled=True, v06="SynthNN-style pooled")}
LR_G, RATIO_G = [1e-3, 3e-3, 1e-2], [1, 5, 20]
if SMOKE:
    SUB = R.STUDY[:2]; ALL = R.STUDY[:2]; SEEDS = [0, 1]; MAXSTEPS, DEF_STEPS = 1000, 250; STEP_GRID = [250, 500, 1000]
def default(net): return dict(H=NETS[net]["H"], lr=3e-3, ratio=5, steps=DEF_STEPS)
def cname(c): return f"H{c['H']}_lr{c['lr']:g}_r{c['ratio']}_s{c['steps']}"
M0 = pd.read_csv(os.path.join(N.ROOT, "experiments_v06", "results", "metrics_e1.csv")); M0 = M0[M0.subset == "all"]

def prep(s, sid, tr, te):
    """Data exactly as V06 job(): pooled extra uses rng(split seed) and excludes held-out keys."""
    c = N.C(); pos = N.pos_of(s); seed = int(sid[1:]); trc, tec = pos.cand_idx.values[tr], pos.cand_idx.values[te]
    tk = set(pos.key.values[te]); return pos, seed, trc, tec, N.idx_of(s), c["FR"], N.pooled_extra(s, tk, np.random.default_rng(seed))

def part(name): return os.path.join(OUT, "parts", name + ".csv")
def run_parallel(fn, jobs, tag):
    jobs = [j for j in jobs if not os.path.exists(part(j[0]))]; T0 = time.time(); print(tag, "jobs to run", len(jobs), flush=True)
    if not jobs: return
    with Pool(NP, maxtasksperchild=20) as p:
        for i, (name, n) in enumerate(p.imap_unordered(fn, jobs, chunksize=1)):
            print(f"[{tag}] {i + 1}/{len(jobs)} {name} rows={n} t={round(time.time() - T0)}s", flush=True)
def write(name, rows): f = part(name); pd.DataFrame(rows).to_csv(f + ".tmp", index=False); os.replace(f + ".tmp", f); return name, len(rows)

# ---------- check ----------
def job_check(arg):
    torch.set_num_threads(1); name, s, (sid, tr, te) = arg; pos, seed, trc, tec, IDX, FR, ex = prep(s, sid, tr, te)
    Us = N.unl_sample(len(FR), trc, seed); rows = []
    for net, d in NETS.items():
        _, v = N.train_curve(d["make"], IDX, FR, trc, Us, seed, ex if d["pooled"] else None, steps=1500)
        v06 = float(M0[(M0.system == s) & (M0.split == sid) & (M0.method == d["v06"])]["recall@100"].iloc[0])
        rows.append(dict(system=s, split=sid, net=net, recall100_recomputed=R.metrics(v, trc, tec)["recall@100"], recall100_v06=v06))
    return write(name, rows)

# ---------- inner ----------
def inner_data(s, sid, tr, te):
    pos, seed, trc, tec, IDX, FR, ex = prep(s, sid, tr, te)
    fam = pos.formula_anonymous.values[tr]; u = np.array(sorted(set(fam))); np.random.default_rng(seed).shuffle(u)
    held = set(u[0::3]); itr = tr[~np.isin(fam, list(held))]; ite = tr[np.isin(fam, list(held))]
    if len(ite) == 0 or len(itr) < 3: return None
    a, b = pos.cand_idx.values[itr], pos.cand_idx.values[ite]
    return a, b, N.unl_sample(len(FR), a, seed * 10), IDX, FR, ex            # Us as V06 inner fold f=0 (seed*10+f)

def job_inner(arg):
    torch.set_num_threads(1); name, s, (sid, tr, te), net, cfg, curve = arg; T0 = time.time(); D = inner_data(s, sid, tr, te); rows = []
    if D is not None:
        a, b, Us, IDX, FR, ex = D; d = NETS[net]; H = cfg["H"]
        for ns in SEEDS:
            ck = {}; steps = MAXSTEPS if curve else cfg["steps"]
            L, _ = N.train_curve(lambda: d["make"](H), IDX, FR, a, Us, ns, ex if d["pooled"] else None, steps=steps, lr=cfg["lr"], ratio=cfg["ratio"],
                                 checkpoints=range(EVERY, steps + 1, EVERY), on_ckpt=lambda st, v: ck.__setitem__(st, N.recall_k(v, a, b, 100)), log_every=EVERY)
            for st, lo in L: rows.append(dict(system=s, split=sid, net=net, run=name.split("__")[-1], H=H, lr=cfg["lr"], ratio=cfg["ratio"], nseed=ns,
                                              step=st, loss=lo, inner_recall100=ck[st], n_inner_test=len(b)))
    print("done", name, round(time.time() - T0), flush=True); return write(name, rows)

def ofat_runs(net):
    d0 = default(net); runs = [("default", dict(d0), True)]
    for H in NETS[net]["Hg"]:
        if H != d0["H"]: runs.append((f"H{H}", dict(d0, H=H), False))
    for lr in LR_G:
        if lr != d0["lr"]: runs.append((f"lr{lr:g}", dict(d0, lr=lr), False))
    for r in RATIO_G:
        if r != d0["ratio"]: runs.append((f"ratio{r}", dict(d0, ratio=r), False))
    return runs
def cost(net, cfg, curve):
    ms = {"Roost-style": {32: 11, 64: 13, 128: 115}, "SynthNN-style": {64: 1, 128: 1.2, 256: 2.2}}[net][cfg["H"]] * (0.5 + cfg["ratio"] / 10)
    return ms * (MAXSTEPS if curve else cfg["steps"])
def inner_jobs(runs_by_net):
    J = []
    for s in SUB:
        for (sid, tr, te) in N.splits_of(s)[: (1 if SMOKE else 5)]:
            for net, runs in runs_by_net.items():
                for rn_, cfg, curve in runs: J.append((f"inner__{s}__{sid}__{net}__{rn_}", s, (sid, tr, te), net, cfg, curve))
    return sorted(J, key=lambda j: -cost(j[3], j[4], j[5]))

def load(prefix):
    fs = glob.glob(os.path.join(OUT, "parts", prefix + "*.csv")); return pd.concat([pd.read_csv(f) for f in fs if os.path.getsize(f) > 5], ignore_index=True)
def sys_mean(df):
    """system-unit mean: mean over seeds and splits within system, then over systems."""
    g = df.groupby("system")["inner_recall100"].mean(); return float(g.mean()), int(len(g))

def grid_table():
    I = load("inner__"); rows = []
    for net in NETS:
        d0 = default(net); X = I[I.net == net]
        Dc = X[X.run == "default"]
        for st in STEP_GRID: rows.append(dict(net=net, factor="steps", **dict(d0, steps=st), score=sys_mean(Dc[Dc.step == st])[0]))
        for rn_, cfg, _ in ofat_runs(net)[1:]:
            Y = X[(X.run == rn_) & (X.step == cfg["steps"])]; f = "H" if rn_.startswith("H") else "lr" if rn_.startswith("lr") else "ratio"
            rows.append(dict(net=net, factor=f, **cfg, score=sys_mean(Y)[0]))
        C = X[X.run == "combo"]
        if len(C): cf = C.iloc[0]; st = int(C.step.max()); rows.append(dict(net=net, factor="combo", H=int(cf.H), lr=float(cf.lr), ratio=int(cf.ratio), steps=st, score=sys_mean(C[C.step == st])[0]))
    G = pd.DataFrame(rows); G["is_default"] = [all(getattr(r, k) == v for k, v in default(r.net).items()) for r in G.itertuples()]
    return G.drop_duplicates(subset=["net", "H", "lr", "ratio", "steps", "factor"])
def best_of(G, net, factor):
    X = G[(G.net == net) & ((G.factor == factor) | G.is_default)]
    return X.sort_values(["score", "is_default", "steps"], ascending=[False, False, True]).iloc[0]
def combo_cfg(G, net):
    return dict(H=int(best_of(G, net, "H").H), lr=float(best_of(G, net, "lr").lr), ratio=int(best_of(G, net, "ratio").ratio), steps=int(best_of(G, net, "steps").steps))
def evaluated(G, net, cfg): return ((G.net == net) & (G.H == cfg["H"]) & np.isclose(G.lr, cfg["lr"]) & (G.ratio == cfg["ratio"]) & (G.steps == cfg["steps"])).any()

def select():
    G = grid_table(); sel = {}
    for net in NETS:
        X = G[G.net == net].sort_values(["score", "is_default", "steps"], ascending=[False, False, True]); b = X.iloc[0]
        sel[net] = dict(selected=dict(H=int(b.H), lr=float(b.lr), ratio=int(b.ratio), steps=int(b.steps)), selected_inner=float(b.score),
                        default=default(net), default_inner=float(X[X.is_default].score.iloc[0]), combo=combo_cfg(G, net))
    G.to_csv(os.path.join(OUT, "r1_3_grid_inner.csv"), index=False); json.dump(sel, open(os.path.join(OUT, "r1_3_selection.json"), "w"), indent=1)
    print(G.to_string()); print(json.dumps(sel, indent=1)); return sel

# ---------- held-out ----------
def job_heldout(arg):
    torch.set_num_threads(1); name, s, (sid, tr, te), net, settings = arg; T0 = time.time()
    pos, seed, trc, tec, IDX, FR, ex = prep(s, sid, tr, te); Us = N.unl_sample(len(FR), trc, seed); d = NETS[net]; rows = []
    v06 = float(M0[(M0.system == s) & (M0.split == sid) & (M0.method == d["v06"])]["recall@100"].iloc[0])
    groups = {}                                                     # settings differing only in steps share one run
    for lab, c in settings.items(): groups.setdefault((c["H"], c["lr"], c["ratio"]), []).append((lab, c["steps"]))
    for (H, lr, ratio), labs in groups.items():
        for ns in SEEDS:
            res = {}
            N.train_curve(lambda: d["make"](H), IDX, FR, trc, Us, ns, ex if d["pooled"] else None, steps=max(x[1] for x in labs), lr=lr, ratio=ratio,
                          checkpoints=[x[1] for x in labs], on_ckpt=lambda st, v: res.__setitem__(st, R.metrics(v, trc, tec)))
            for lab, st in labs:
                m = res[st]; rows.append(dict(system=s, split=sid, net=net, setting=lab, H=H, lr=lr, ratio=ratio, steps=st, nseed=ns, n_test=len(tec),
                                              recall100_v06_default_v06seed=v06, **{k: m[k] for k in m if k.startswith("recall@") or k == "MRR"}))
    print("done", name, round(time.time() - T0), flush=True); return write(name, rows)

if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "parts"), exist_ok=True); T0 = time.time()
    print("R1.3", "SMOKE" if SMOKE else "FULL", PHASE, "NP", NP, "subset", SUB, flush=True)
    if PHASE in ("check", "all"):
        cs_ = R.STUDY[:4] if not SMOKE else R.STUDY[:2]
        run_parallel(job_check, [(f"check__{s}__{sid}", s, (sid, tr, te)) for s in cs_ for (sid, tr, te) in N.splits_of(s)], "check")
        K = load("check__"); K["absdiff"] = (K.recall100_recomputed - K.recall100_v06).abs(); K.to_csv(os.path.join(OUT, "r1_3_check.csv"), index=False)
        print("check max absdiff by net:", K.groupby("net").absdiff.max().to_dict(), "mean v06 recall", K.groupby("net").recall100_v06.mean().to_dict(), flush=True)
    if PHASE in ("inner", "all"):
        run_parallel(job_inner, inner_jobs({n: ofat_runs(n) for n in NETS}), "inner")
    if PHASE in ("combo", "all"):
        G = grid_table(); runs = {}
        for net in NETS:
            c = combo_cfg(G, net); print(net, "combo", c, "already evaluated" if evaluated(G, net, c) else "-> train", flush=True)
            if not evaluated(G, net, c): runs[net] = [("combo", c, False)]
        run_parallel(job_inner, inner_jobs(runs), "combo")
        SEL = select()
    if PHASE in ("heldout", "all"):
        SEL = json.load(open(os.path.join(OUT, "r1_3_selection.json"))); J = []
        for s in ALL:
            for (sid, tr, te) in N.splits_of(s)[: (1 if SMOKE else 5)]:
                for net in NETS:
                    st = {"default": SEL[net]["default"]}
                    if SEL[net]["selected"] != SEL[net]["default"]: st["selected"] = SEL[net]["selected"]
                    J.append((f"heldout__{s}__{sid}__{net}", s, (sid, tr, te), net, st))
        J.sort(key=lambda j: -sum(cost(j[3], c, False) for c in j[4].values()))
        run_parallel(job_heldout, J, "heldout")
        pd.concat([load("heldout__")]).to_csv(os.path.join(OUT, "r1_3_heldout_per_split.csv"), index=False)
    print("runtime_s", round(time.time() - T0), flush=True)
