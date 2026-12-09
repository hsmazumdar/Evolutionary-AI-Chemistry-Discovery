"""AMENDMENT_V06-R1, analysis R2 (exploratory): pooled large-data training, leave-group-out.
Groups: V06 system i (MANIFEST order) -> group i mod 5. For group g the training pool = ICSD-observed reduced formulas of
mp_inorganic_all.csv.gz (carbon-free, 2-4 elements, <= 30 atoms in the reduced formula) minus every formula whose element
set lies within any system of g; the target's split training positives are added (held-out positives are never pooled).
Unlabelled = uniform sample, size ratio x |P|, from the union of the target's unlabelled candidates (all candidates minus
training positives, as V06) and the unlabelled candidates (candidates minus observed positives) of the non-group systems.
Arms: PU-RF, Magpie-GB PU (PU bagging with out-of-bag target scoring as V06 pu_generic, 10 bags), Roost-style,
SynthNN-style (PU training as V06 train_net), TPOOL-MP (template counts of the same pool), TPOOL (V06, recomputed).
Tuning (per group, no test data): validation targets = the first 8 non-group V06 systems in MANIFEST order, split A0,
removed from the tuning pool and from the unlabelled universe exactly like test systems; score = mean held-out recall@100
over the 8 validation systems. Grids: RF trees {100,300} x max_depth {None,10}; GB max_iter {100,150,300} x max_depth
{None,3}; nets as R1.3 (steps {1.5k,3k,6k,10k,20k} read off a 20k run, then width, lr, U:P ratio one at a time at 1.5k
steps, then the best combination). Test: every system x splits A0-A4 (seed = split index, as V06) with the group's
selected settings. Writes new files only under OUT; never touches experiments_v06/. Resumable (one part file per job).
Usage: python analyses/r2_pooled.py OUT [phase=all] [nproc=3]      (R2_SMOKE=1 for a reduced smoke test)"""
import os, sys, json, time, glob, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r1_nets as N
import numpy as np, pandas as pd, torch
from collections import Counter
from multiprocessing import Pool
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
R = N.R; core = R.core
OUT = sys.argv[1]; PHASE = sys.argv[2] if len(sys.argv) > 2 else "all"; NP = int(sys.argv[3]) if len(sys.argv) > 3 else 3
SMOKE = os.environ.get("R2_SMOKE") == "1"
MP = "<WORKDIR>/data/mp_inorganic_all.csv.gz"; MP_SHA = "20b221933a314aeee1113b789985e055db7a744b373c3d9c63bd62d00988f7c3"
STUDY = R.STUDY; GROUP = {s: i % 5 for i, s in enumerate(STUDY)}; GSYS = {g: [s for s in STUDY if GROUP[s] == g] for g in range(5)}
VAL = {g: [s for s in STUDY if GROUP[s] != g][:8] for g in range(5)}
BAGS, RATIO_TREE = 10, 5
STEP_GRID = [1500, 3000, 6000, 10000, 20000]; DEF_STEPS = 1500
RF_G = [dict(trees=t, depth=d) for t in (100, 300) for d in (None, 10)]; RF_DEF = dict(trees=100, depth=None)
GB_G = [dict(trees=t, depth=d) for t in (100, 150, 300) for d in (None, 3)]; GB_DEF = dict(trees=150, depth=None)
NETS = {"Roost-style": dict(make=lambda H: R.Roost(H), H=32, Hg=[32, 64, 128]), "SynthNN-style": dict(make=lambda H: R.SynthNN(H), H=64, Hg=[64, 128, 256])}
LR_G, RATIO_G = [1e-3, 3e-3, 1e-2], [1, 5, 20]
GROUPS = range(5); SPLITS = 5
if SMOKE:
    GROUPS = [0]; VAL = {0: VAL[0][:2]}; GSYS = {0: GSYS[0][:2]}; SPLITS = 1; BAGS = 2; STEP_GRID = [250, 500, 1000]; DEF_STEPS = 250
    RF_G = [RF_DEF, dict(trees=100, depth=10)]; GB_G = [GB_DEF, dict(trees=100, depth=3)]
PREP = os.path.join(OUT, "pool_prep.pkl")
M0 = pd.read_csv(os.path.join(N.ROOT, "experiments_v06", "results", "metrics_e1.csv")); M0 = M0[M0.subset == "all"]
tpl = R.tpl

# ---------------- pool preparation ----------------
def int_formula(c):
    m = min(c.values())
    for mult in range(1, 31):
        v = {e: c[e] / m * mult for e in c}
        if all(abs(x - round(x)) < 1e-3 for x in v.values()): return {e: int(round(x)) for e, x in v.items()}
    return None
def prep():
    import hashlib
    assert hashlib.sha256(open(MP, "rb").read()).hexdigest() == MP_SHA, "mp hash mismatch -> STOP"
    mp = pd.read_csv(MP, usecols=["composition_reduced", "experimentally_observed", "nelements", "elements"])
    o = mp[mp.experimentally_observed.astype(str) == "True"].copy()
    o["key"] = [json.dumps({k: round(v / sum(c.values()), 6) for k, v in sorted(c.items())}) for c in map(json.loads, o.composition_reduced)]
    o = o.drop_duplicates("key"); o = o[(o.nelements >= 2) & (o.nelements <= 4) & ~o.elements.str.split().apply(lambda e: "C" in e)]
    rows = []
    for k, c in zip(o.key, o.composition_reduced):
        f = int_formula(json.loads(c))
        if f is None or sum(f.values()) > 30: continue
        els = sorted(f); rows.append((k, els, [f[e] for e in els]))
    ELS = sorted({e for _, els, _ in rows for e in els} | {e for s in STUDY for e in s.split("-")})
    VI = {e: i for i, e in enumerate(ELS)}; n = len(rows)
    E = np.zeros((n, 4), np.int16); Cn = np.zeros((n, 4), np.int16)
    for i, (_, els, cnt) in enumerate(rows): E[i, :len(els)] = [VI[e] for e in els]; Cn[i, :len(cnt)] = cnt
    elsets = [frozenset(els) for _, els, _ in rows]
    within = np.array([[es <= frozenset(s.split("-")) for s in STUDY] for es in elsets], bool)     # pool formula x V06 system
    tpls = [tuple(sorted(c for c in cnt if c)) for _, _, cnt in rows]
    pickle.dump(dict(ELS=ELS, keys=[r[0] for r in rows], E=E, Cn=Cn, within=within, tpls=tpls), open(PREP, "wb"))
    print("pool formulas", n, "elements", len(ELS), "arity", Counter(int((c > 0).sum()) for c in Cn), flush=True)

_P = None
def P():
    global _P
    if _P is None:
        _P = pickle.load(open(PREP, "rb")); R.VOC[:] = _P["ELS"]; R.VI.clear(); R.VI.update({e: i for i, e in enumerate(_P["ELS"])})   # extended vocabulary
        from matminer.utils.data import MagpieData
        from pymatgen.core import Element
        md = MagpieData(); _P["MAG"] = np.array([[md.get_elemental_property(Element(e), p) for p in R.MPROPS] for e in _P["ELS"]], float)
        from evochem.features import ATTRS
        _P["EVO"] = np.array([[core.EL.loc[e, col] / sc for col, (_, sc) in ATTRS.items()] for e in _P["ELS"]], float)
    return _P
def sys_rows(s, idx):
    """element-index / count arrays for candidates idx of V06 system s (global ELS indexing)."""
    T = N.C()["T"]; ei = np.array([P()["ELS"].index(e) for e in sorted(s.split("-"))], np.int16)
    return np.repeat(ei[None], len(idx), 0), T[idx].astype(np.int16)

# ---------------- features (vectorised, padded representation) ----------------
def feat_evo(E, Cn):
    """== evochem.features.featurize (use_oxidation=False) for compositions with all present-element attributes defined;
    absent (zero-count) slots never contribute (evochem would propagate NaN attributes of absent system elements)."""
    A = P()["EVO"][E]; F = Cn / Cn.sum(1, keepdims=True); pr = Cn > 0; cols = []
    for j in range(A.shape[2]):
        v = A[:, :, j]; m = np.where(pr, F * v, 0).sum(1); dev = np.where(pr, F * np.abs(v - m[:, None]), 0).sum(1)
        cols += [m, dev, np.where(pr, v, -np.inf).max(1) - np.where(pr, v, np.inf).min(1)]
    cols.append(pr.sum(1).astype(float)); return np.column_stack(cols)
def feat_mag(E, Cn):
    """== run_v06.magpie_X (same columns) for the padded representation."""
    Pm = P()["MAG"][E]; F = Cn / Cn.sum(1, keepdims=True); pr = Cn > 0
    mean = np.where(pr[:, :, None], F[:, :, None] * Pm, 0).sum(1); dev = np.where(pr[:, :, None], F[:, :, None] * np.abs(Pm - mean[:, None, :]), 0).sum(1)
    big = np.where(pr[:, :, None], Pm, np.nan)
    with np.errstate(all="ignore"): mn, mx = np.nanmin(big, 1), np.nanmax(big, 1)
    return np.hstack([mean, dev, mn, mx, mx - mn, pr.sum(1, keepdims=True), np.sort(F, 1)])
FEAT = {"PU-RF": feat_evo, "Magpie-GB PU": feat_mag}

# ---------------- training sets ----------------
_UNL = {}
def unl_of(s):
    if s not in _UNL: _UNL[s] = np.setdiff1d(np.arange(N.C()["N"]), N.pos_of(s).cand_idx.values)
    return _UNL[s]
class Universe:
    """union of target unlabelled candidates and non-group (non-excluded) systems' unlabelled candidates."""
    def __init__(s, target, trc, sources):
        s.segs = [(target, np.setdiff1d(np.arange(N.C()["N"]), trc))] + [(o, unl_of(o)) for o in sources]
        s.off = np.cumsum([0] + [len(x) for _, x in s.segs]); s.n = int(s.off[-1])
    def rows(s, u):
        u = np.sort(u); E, C = [], []; tgt = None
        for i, (o, idx) in enumerate(s.segs):
            sel = u[(u >= s.off[i]) & (u < s.off[i + 1])] - s.off[i]
            if i == 0: tgt = idx[sel]
            if len(sel): e, c = sys_rows(o, idx[sel]); E.append(e); C.append(c)
        return np.vstack(E), np.vstack(C), tgt                      # tgt = target candidate indices in the sample (for OOB)
def training_set(target, sid, tr, te, excluded_systems):
    """pool (minus formulas within any excluded system) + target training positives; universe of unlabelled sources."""
    p = P(); pos = N.pos_of(target); trc, tec = pos.cand_idx.values[tr], pos.cand_idx.values[te]
    ex = [STUDY.index(x) for x in excluded_systems]; keep = ~p["within"][:, ex].any(1)
    Et, Ct = sys_rows(target, trc); EP = np.vstack([p["E"][keep], Et]); CP = np.vstack([p["Cn"][keep], Ct])
    U = Universe(target, trc, [o for o in STUDY if o not in excluded_systems])
    return dict(pos=pos, trc=trc, tec=tec, EP=EP, CP=CP, U=U, keep=keep)

def pu_bag(arm, cfg, D, ET, CT, seed):
    """V06 pu_generic logic: per bag all positives + ratio*|P| sampled unlabelled; out-of-bag scoring of target candidates."""
    rng = np.random.default_rng(seed); f = FEAT[arm]; XP = f(D["EP"], D["CP"]); XT = f(ET, CT); s = np.zeros(len(XT)); n = np.zeros(len(XT))
    for b in range(BAGS):
        ub = rng.choice(D["U"].n, min(D["U"].n, RATIO_TREE * len(XP)), replace=False); EU, CU, tgt = D["U"].rows(ub)
        X = np.vstack([XP, f(EU, CU)]); y = np.r_[np.ones(len(XP)), np.zeros(len(EU))]; rs = (seed * 100 + b) % 2**32
        clf = (RandomForestClassifier(cfg["trees"], min_samples_leaf=1, max_depth=cfg["depth"], n_jobs=1, random_state=rs) if arm == "PU-RF" else
               HistGradientBoostingClassifier(max_iter=cfg["trees"], learning_rate=0.1, max_depth=cfg["depth"], early_stopping=False, random_state=rs)).fit(X, y)
        oob = np.ones(len(XT), bool); oob[tgt] = False; s[oob] += clf.predict_proba(XT[oob])[:, 1]; n[oob] += 1
    return s / np.maximum(n, 1)
def net_scores(net, cfg, D, ET, CT, seed, checkpoints):
    """V06 train_net logic on pool positives + one unlabelled sample (ratio*|P|); returns {step: target scores}."""
    rng = np.random.default_rng(seed); ub = rng.choice(D["U"].n, min(D["U"].n, cfg["ratio"] * len(D["EP"])), replace=False); EU, CU, _ = D["U"].rows(ub)
    E = np.vstack([ET, D["EP"], EU]).astype(np.int64); C = np.vstack([CT, D["CP"], CU]).astype(float)
    IDX = torch.from_numpy(E); FR = torch.tensor(C / C.sum(1, keepdims=True), dtype=torch.float32); nT, nP = len(ET), len(D["EP"])
    out = {}
    N.train_curve(lambda: NETS[net]["make"](cfg["H"]), IDX, FR, np.arange(nT, nT + nP), np.arange(nT + nP, len(E)), seed, None, steps=max(checkpoints),
                  lr=cfg["lr"], ratio=cfg["ratio"], checkpoints=checkpoints, on_ckpt=lambda st, v: out.__setitem__(st, v), n_score=nT)
    return out

# ---------------- metrics ----------------
def hits(score, remove, test, k):
    s = score.astype(float).copy(); s[remove] = -np.inf; st = s[test]; srt = np.sort(s)
    g = len(s) - np.searchsorted(srt, st, "right"); t = np.searchsorted(srt, st, "right") - np.searchsorted(srt, st, "left")
    return np.clip((k - g) / np.maximum(t, 1), 0, 1)
def tpool_counter(target, tk):
    """== run_v06.source_counter(target, tk, strict=False) from the compact cache."""
    T = N.C()["T"]; C = Counter()
    for o in STUDY:
        if o == target: continue
        op = N.pos_of(o); keep = ~op.key.isin(tk).values; C.update(tpl(T[j]) for j in op.cand_idx.values[keep])
    return C
def tprior(trc, C):
    """== core.template_prior on the shared candidate list."""
    T = N.C()["T"]; Cc = Counter(tpl(T[j]) for j in trc); Cc.update(C)
    return np.array([Cc.get(tpl(t), 0) for t in T], float) - 1e-3 * T.sum(1)
def eval_rows(base, scores, D, tr, te):
    pos, trc, tec = D["pos"], D["trc"], D["tec"]; T = N.C()["T"]; tk = set(pos.key.values[te]); C = tpool_counter(base["system"], tk)
    trset = {(frozenset(json.loads(c)), tpl(T[j])) for c, j in zip(pos.composition.values[tr], trc)}
    nov = np.array([a >= 3 and (frozenset(json.loads(c)), tpl(T[j])) not in trset for a, c, j in zip(pos.nelements.values[te], pos.composition.values[te], tec)], bool)
    trt = {tpl(T[j]) for j in trc}; uns = np.array([(tpl(T[j]) not in trt) and C.get(tpl(T[j]), 0) == 0 for j in tec], bool)
    rows = []
    for m, v in scores.items():
        r = dict(base, method=m, n_test=len(tec), n_novel=int(nov.sum()), n_unseen=int(uns.sum()))
        r.update({k: x for k, x in R.metrics(v, trc, tec).items() if k.startswith("recall@") or k == "MRR"})
        r["novel_recall@500"] = R.metrics(v, np.r_[trc, tec[~nov]].astype(int), tec[nov])["recall@500"] if nov.any() else np.nan
        for k in (100, 500, 1000): r[f"unseen_hits@{k}"] = float(hits(v, np.r_[trc, tec[~uns]].astype(int), tec[uns], k).sum()) if uns.any() else 0.0
        rows.append(r)
    return rows, C

# ---------------- jobs ----------------
def part(name): return os.path.join(OUT, "parts", name + ".csv")
def write(name, rows): f = part(name); pd.DataFrame(rows).to_csv(f + ".tmp", index=False); os.replace(f + ".tmp", f); return name, len(rows)
def slotted(arg):
    """CPU budget: at most NP_SHARED concurrent R2 jobs while the R1.3 run (pid R2_COEXIST_PID) is alive, else NP."""
    import fcntl
    fn, a = arg
    while True:
        pid = int(os.environ.get("R2_COEXIST_PID", "0")); alive = False
        if pid:
            try: os.kill(pid, 0); alive = True
            except OSError: alive = False
        for i in range(int(os.environ.get("R2_NP_SHARED", "3")) if alive else NP):
            fh = open(os.path.join(OUT, "parts", f".slot{i}"), "w")
            try: fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError: fh.close(); continue
            try: return fn(a)
            finally: fcntl.flock(fh, fcntl.LOCK_UN); fh.close()
        time.sleep(30)
def run_parallel(fn, jobs, tag):
    jobs = [j for j in jobs if not os.path.exists(part(j[0]))]; T0 = time.time(); print(tag, "jobs to run", len(jobs), flush=True)
    if not jobs: return
    with Pool(NP, maxtasksperchild=10) as p:
        for i, (name, n) in enumerate(p.imap_unordered(slotted, [(fn, j) for j in jobs], chunksize=1)):
            print(f"[{tag}] {i + 1}/{len(jobs)} {name} rows={n} t={round(time.time() - T0)}s", flush=True)

def net_runs(net, steps=None):
    d0 = dict(H=NETS[net]["H"], lr=3e-3, ratio=5); runs = [("default", d0, STEP_GRID)]
    runs += [(f"H{H}", dict(d0, H=H), [DEF_STEPS]) for H in NETS[net]["Hg"] if H != d0["H"]]
    runs += [(f"lr{lr:g}", dict(d0, lr=lr), [DEF_STEPS]) for lr in LR_G if lr != d0["lr"]]
    runs += [(f"ratio{r}", dict(d0, ratio=r), [DEF_STEPS]) for r in RATIO_G if r != d0["ratio"]]
    return runs
def job_tune(arg):
    """one validation target v of group g, split A0, one arm, a list of configs."""
    torch.set_num_threads(1); name, g, v, arm, runs = arg; T0 = time.time(); sid, tr, te = N.splits_of(v)[0]; seed = 0
    D = training_set(v, sid, tr, te, GSYS[g] + VAL[g]); ET, CT = sys_rows(v, np.arange(N.C()["N"])); rows = []
    for rn_, cfg, steps in runs:
        t1 = time.time()
        if arm in FEAT: res = {None: pu_bag(arm, cfg, D, ET, CT, seed)}
        else: res = net_scores(arm, cfg, D, ET, CT, seed, steps)
        for st, sc in res.items():
            rows.append(dict(group=g, val_system=v, split=sid, arm=arm, run=rn_, **cfg, steps=st, val_recall100=R.metrics(sc, D["trc"], D["tec"])["recall@100"],
                             n_pool_pos=len(D["EP"]), sec=round(time.time() - t1, 1)))
    print("done", name, round(time.time() - T0), flush=True); return write(name, rows)
def tune_jobs(stage, SEL=None):
    J = []
    for g in GROUPS:
        for v in VAL[g]:
            if stage == "grid":
                J.append((f"tune__g{g}__{v}__PU-RF", g, v, "PU-RF", [(f"t{c['trees']}_d{c['depth']}", c, None) for c in RF_G]))
                J.append((f"tune__g{g}__{v}__Magpie-GB PU", g, v, "Magpie-GB PU", [(f"t{c['trees']}_d{c['depth']}", c, None) for c in GB_G]))
                for net in NETS:
                    for r in net_runs(net): J.append((f"tune__g{g}__{v}__{net}__{r[0]}", g, v, net, [r]))
            else:
                for net in NETS:
                    c = SEL[str(g)][net]["combo"]
                    if c is not None: J.append((f"tune__g{g}__{v}__{net}__combo", g, v, net, [("combo", {k: c[k] for k in ("H", "lr", "ratio")}, [c["steps"]])]))
    return sorted(J, key=lambda j: -tune_cost(j[0]))
def tune_cost(name):
    return 4000 if "PU-RF" in name else 2300 if "Roost-style__H128" in name else 800 if "Magpie-GB" in name else 300 if "Roost-style" in name else 30

def load(prefix):
    fs = glob.glob(os.path.join(OUT, "parts", prefix + "*.csv")); return pd.concat([pd.read_csv(f) for f in fs if os.path.getsize(f) > 5], ignore_index=True)
def select(stage):
    T = load("tune__"); T["depth"] = T["depth"] if "depth" in T else np.nan; SEL = {}
    for g in GROUPS:
        SEL[str(g)] = {}; X = T[T.group == g]
        for arm, grid, d0 in (("PU-RF", RF_G, RF_DEF), ("Magpie-GB PU", GB_G, GB_DEF)):
            Y = X[X.arm == arm].copy(); Y["d"] = Y.depth.fillna(-1); sc = Y.groupby(["trees", "d"]).val_recall100.mean().reset_index()
            sc["is_def"] = (sc.trees == d0["trees"]) & (sc.d == -1); b = sc.sort_values(["val_recall100", "is_def", "trees"], ascending=[False, False, True]).iloc[0]
            SEL[str(g)][arm] = dict(selected=dict(trees=int(b.trees), depth=None if b.d == -1 else int(b.d)), selected_val=float(b.val_recall100),
                                    default=d0, default_val=float(sc[sc.is_def].val_recall100.iloc[0]), grid=sc.drop(columns="is_def").to_dict("records"))
        for net in NETS:
            Y = X[X.arm == net]; d0 = dict(H=NETS[net]["H"], lr=3e-3, ratio=5, steps=DEF_STEPS)
            sc = Y.groupby(["run", "H", "lr", "ratio", "steps"]).val_recall100.mean().reset_index()
            sc["is_def"] = (sc.run == "default") & (sc.steps == DEF_STEPS)
            def best(mask): return sc[mask | sc.is_def].sort_values(["val_recall100", "is_def", "steps"], ascending=[False, False, True]).iloc[0]
            combo = dict(H=int(best(sc.run.str.startswith("H")).H), lr=float(best(sc.run.str.startswith("lr")).lr),
                         ratio=int(best(sc.run.str.startswith("ratio")).ratio), steps=int(best(sc.run == "default").steps))
            done = ((sc.H == combo["H"]) & np.isclose(sc.lr, combo["lr"]) & (sc.ratio == combo["ratio"]) & (sc.steps == combo["steps"])).any()
            b = sc.sort_values(["val_recall100", "is_def", "steps"], ascending=[False, False, True]).iloc[0]
            SEL[str(g)][net] = dict(selected=dict(H=int(b.H), lr=float(b.lr), ratio=int(b.ratio), steps=int(b.steps)), selected_val=float(b.val_recall100),
                                    default=d0, default_val=float(sc[sc.is_def].val_recall100.iloc[0]), combo=None if done else combo,
                                    grid=sc.drop(columns="is_def").to_dict("records"))
    json.dump(SEL, open(os.path.join(OUT, f"r2_selection_{stage}.json"), "w"), indent=1); print(json.dumps({g: {a: (v["selected"], round(v["selected_val"], 4), round(v["default_val"], 4)) for a, v in d.items()} for g, d in SEL.items()}), flush=True)
    return SEL

def job_test(arg):
    torch.set_num_threads(1); name, s, (sid, tr, te), arm, cfg = arg; T0 = time.time(); g = GROUP[s]; seed = int(sid[1:])
    D = training_set(s, sid, tr, te, GSYS[g] if not SMOKE else [x for x in STUDY if GROUP[x] == g]); ET, CT = sys_rows(s, np.arange(N.C()["N"])); base = dict(system=s, group=g, split=sid)
    if arm == "templates":
        p = P(); Cmp = Counter(t for t, k in zip(p["tpls"], D["keep"]) if k)
        tk = set(D["pos"].key.values[te]); C = tpool_counter(s, tk)
        sc = {"TPOOL-MP": tprior(D["trc"], Cmp), "TPOOL (V06, recomputed)": tprior(D["trc"], C)}
    elif arm in FEAT: sc = {arm + " [R2 pooled-MP]": pu_bag(arm, cfg, D, ET, CT, seed)}
    else: sc = {arm + " [R2 pooled-MP]": net_scores(arm, cfg, D, ET, CT, seed, [cfg["steps"]])[cfg["steps"]]}
    rows, _ = eval_rows(base, sc, D, tr, te)
    for r in rows:
        r.update(config=json.dumps(cfg), n_pool_pos=len(D["EP"]), sec=round(time.time() - T0, 1))
        if r["method"].startswith("TPOOL ("): r["recall100_v06"] = float(M0[(M0.system == s) & (M0.split == sid) & (M0.method == "TPOOL")]["recall@100"].iloc[0])
    print("done", name, round(time.time() - T0), flush=True); return write(name, rows)

if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "parts"), exist_ok=True); T0 = time.time(); print("R2", "SMOKE" if SMOKE else "FULL", PHASE, "NP", NP, flush=True)
    if not os.path.exists(PREP): prep()
    if PHASE in ("check", "all"):                                    # feature equivalence vs frozen V06 code on 2 systems
        for s in STUDY[:2]:
            cs, _, _ = R.space(s); i = np.random.default_rng(0).choice(len(cs.t), 3000, replace=False); E, C = sys_rows(s, i)
            a, b = feat_evo(E, C), cs.X[i]; ok = ~np.isnan(b).any(0)
            print("check evo", s, "max|diff| (cols w/o NaN)", float(np.nanmax(np.abs(a[:, ok] - b[:, ok]))), "NaN cols in V06", int((~ok).sum()), flush=True)
            a, b = feat_mag(E, C), R.magpie_X(cs)[i]; ok = ~np.isnan(b).any(0)
            print("check magpie", s, "max|diff|", float(np.nanmax(np.abs(a[:, ok] - b[:, ok]))), "NaN cols in V06", int((~ok).sum()), flush=True)
            R.space.cache_clear()
    if PHASE in ("tune", "all"):
        run_parallel(job_tune, tune_jobs("grid"), "tune-grid"); SEL = select("grid")
        run_parallel(job_tune, tune_jobs("combo", SEL), "tune-combo"); SEL = select("final")
    if PHASE in ("test", "all"):
        SEL = json.load(open(os.path.join(OUT, "r2_selection_final.json"))); J = []
        for g in GROUPS:
            for s in GSYS[g]:
                for (sid, tr, te) in N.splits_of(s)[:SPLITS]:
                    J.append((f"test__{s}__{sid}__templates", s, (sid, tr, te), "templates", None))
                    for arm in ("PU-RF", "Magpie-GB PU", "Roost-style", "SynthNN-style"): J.append((f"test__{s}__{sid}__{arm}", s, (sid, tr, te), arm, SEL[str(g)][arm]["selected"]))
        J.sort(key=lambda j: ["PU-RF", "Roost-style", "Magpie-GB PU", "SynthNN-style", "templates"].index(j[3]))
        run_parallel(job_test, J, "test"); load("test__").to_csv(os.path.join(OUT, "r2_test_per_split.csv"), index=False)
    print("runtime_s", round(time.time() - T0), flush=True)
