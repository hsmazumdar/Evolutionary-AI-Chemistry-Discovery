# Amendment V06-R1: exploratory robustness analyses after peer review

Date: 19 Nov 2026 (IST). Author: Himanshu S. Mazumdar. Code developed with AI assistance.
Base: branch `research-v06`, commit 60814e4 (results release research-v06-results-ec11ae5 unchanged).

## 0. Status and scope
- Written **after** the V06 confirmatory results (H6.1-H6.5) were public and **before** any analysis below is run.
- Every analysis here is **exploratory / robustness**. None is a confirmatory test. The original H6.1-H6.5 outcomes,
  numbers, metrics and outputs in `experiments_v06/results/` are not changed, re-run or re-labelled.
- No result below will be described as "supported" or "confirmed". Wilcoxon p-values are reported descriptively only
  (no Holm family, no success rule); effect sizes are reported as mean paired differences with 95% CIs.
- Code for these analyses lives in `analyses/` and writes new files only; it never overwrites `experiments_v06/`.
- **Disclosure of prior inspection** (feasibility checks on 19 Nov 2026, seed-0 split only):
  (i) 61 of 1,417 held-out positives (44 ternary/quaternary) had templates absent from the target training positives
  and from all pooled sources; (ii) on 40 of the 80 systems, 5.2% of TPOOL's top-100 and 27.9% of held-out positives
  were charge-neutral under pymatgen common oxidation states; (iii) single-model training times. No other outcome
  was examined. These checks informed only the feasibility of the plan, not its definitions.

## 1. Fixed inputs (unchanged from V06)
- Systems: the 80 V06 systems (#39-118), `experiments_v06/data/MANIFEST.json`
  (SHA-256 734397d49f4dba45246cfd9d3075dcbe8a5eed12e16441011ab2e41f935ecce1),
  `formulas_v06.csv` (22f616efa14a2be8f383bf078b9120d32fcbf2356a885930f521bb8f2a0f2173).
- Large-data source (R2 only): `mp_inorganic_all.csv.gz`
  (20b221933a314aeee1113b789985e055db7a744b373c3d9c63bd62d00988f7c3, as frozen in PREREG_V06).
- Splits: the V06 E1 protocol-A splits A1-A5 (seeds as in V06), frozen test sets. Candidate space, labels, tie-fair
  expected recall and the removal of training positives are exactly as in V06.
- Bootstrap: system-cluster percentile bootstrap, 10,000 resamples, seed 20261021. Unit = chemical system
  (mean over its five splits) unless stated otherwise.
- Reference arms are recomputed with the frozen V06 code and seeds; for blends the inner-validation weights `w` and the
  inner-selected best learned arm recorded in `metrics_e1.csv` are reused (no new inner validation). A recomputation
  check is required: recomputed recall@100 for every arm must match `metrics_e1.csv` within 1e-9 for deterministic
  arms (templates, random, RF, GB) and is reported for the networks (CPU thread nondeterminism). Any mismatch is logged.

## 2. Analyses

### R1.1 Chemical validity of candidates (candidate rejection)
- **Validity criteria** (applied to every candidate formula):
  - V-SMACT: `smact.screening.smact_validity(formula, use_pauling_test=True, include_alloys=True)`, SMACT 4.0.0,
    default oxidation-state set (charge neutrality over allowed oxidation states plus Pauling electronegativity order;
    all-metal compositions count as valid alloys).
  - V-CB: charge balance only, any combination of pymatgen `common_oxidation_states` summing to zero (the C1 rule).
- **System groups (fixed rule on element identities only):** a system is *ionic* if it contains at least one of
  N, O, F, S, Cl, Se, Br, Te, I; otherwise it is *non-ionic (intermetallic/other)*.
- **Metrics** per method, split and system, for k in {100, 500}:
  (a) valid fraction of the top-k (training positives removed, as in V06);
  (b) valid fraction among top-k candidates that are unlabelled (not a held-out positive);
  (c) fraction of held-out positives passing each criterion (method-independent ceiling);
  (d) filtered recall@k: rank only valid candidates (invalid ones removed), recall over **all** held-out positives
      (invalid positives count as misses), tie-fair;
  (e) filtered recall@k over valid held-out positives only.
  Reported per group and overall; system-cluster bootstrap CIs; descriptive Wilcoxon for TPOOL vs each learned arm on (a).
- **Interpretation limits stated in advance:** unreported compositions are not confirmed negatives; failing V-SMACT or
  V-CB is evidence of implausibility only for ionic chemistry; for non-ionic systems the criteria are weak.
  If the validity analysis cannot separate methods, claims are restricted to "recovery of reported compositions".

### R1.2 Globally-unseen templates
- A held-out positive is *globally unseen* if its template is absent from (i) the target system's training positives
  and (ii) every pooled source used by TPOOL in that split (other 79 systems, after V06 leakage removal).
- Because counts per system are small, recall is pooled across systems: recall@k (k = 100, 500) over all globally-unseen
  positives of all systems and splits (other held-out positives removed from the ranking, as in E4), for every method
  (all V06 arms; R2 arms when available). CI by system-cluster bootstrap of the pooled ratio. Per-system means
  reported only for systems with >= 3 such positives. Counts by arity reported.

### R1.3 Training sufficiency (Roost-style, SynthNN-style)
- Curves: training PU loss and inner-validation recall@100 (family-grouped inner fold 1, training positives only)
  logged every 250 steps up to 20,000 steps.
- Sensitivity grid (one factor at a time around the V06 defaults, then the best combination):
  steps {1.5k, 3k, 6k, 10k, 20k}; width H {32, 64, 128} (Roost) / {64, 128, 256} (SynthNN);
  lr {1e-3, 3e-3, 1e-2}; unlabelled:positive ratio {1, 5, 20}.
- Subset: 16 systems (every 5th system in MANIFEST order), splits A1-A5. Selection of the best setting uses
  inner-validation recall@100 only; held-out recall@100 of the selected setting is then reported for all 80 systems.
- Seeds: 0-2 network seeds per setting; mean and SD reported.

### R2 Pooled large-data training (leave-group-out)
- Groups: the 80 systems in MANIFEST order are assigned round-robin to 5 groups of 16 (system i -> group i mod 5).
- For each group g, the training pool is all ICSD-observed reduced formulas in `mp_inorganic_all.csv.gz`
  (carbon-free, 2-4 elements, <= 30 atoms) **excluding every formula whose element set lies within any system of g**.
  Target-system training positives of the split are added; held-out positives are never in any pool.
- Unlabelled examples: candidates sampled from the candidate spaces of non-group systems (and target unlabelled
  candidates) at the stated ratio.
- Models: PU-RF, Magpie-GB PU, Roost-style, SynthNN-style (tuned). Tuning uses held-out training systems only: for each group, the first 8 non-group V06 systems in MANIFEST order
  are validation targets (removed from that tuning pool exactly like test systems);
  grids as in R1.3 plus RF/GB depth and trees {100, 300}. No test data used for tuning.
- Fairness arm: TPOOL-MP, template counts from the same large pool (same exclusions).
- Optional: the published Roost (aviary) or CrabNet code, if it installs on CPU, trained identically.
- Metrics: recall@{10,100,500,1000}, novel-only recall@500, globally-unseen recall (R1.2), per system and pooled;
  paired differences vs TPOOL and vs TPOOL-MP with system-cluster bootstrap CIs.

### C2 Substitution ablation
- pymatgen `SubstitutionProbability` (default Hautier lambda table). Oxidation states assigned by pymatgen
  `oxi_state_guesses` (most probable); a candidate's score is the maximum substitution probability over
  same-template observed compositions in the pooled sources (V06 leakage removal); unassignable candidates score 0.
  Labelled as domain knowledge; reported like C1.

### Additional robustness (requested in internal review)
- Inner-selection frequency: how often each learned arm was selected as "best learned" (from `metrics_e1.csv`),
  and its test recall when selected.
- Strict-leakage variant (TPOOL strict) substituted for TPOOL in the H6.1-H6.4 contrasts, reported descriptively.
- Shared-element cluster bootstrap: systems linked when they share exactly two elements; connected components are
  resampled instead of systems (10,000 resamples, seed 20261021) for the H6.1-H6.4 contrasts.

## 3. Outputs
New files only, under `analyses/` (code) and the author's revision folder (tables). Any deviation from this
amendment will be logged with a timestamp in `analyses/DEVIATIONS_R1.md` at the time it happens.
