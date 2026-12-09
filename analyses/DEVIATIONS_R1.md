# Deviations from AMENDMENT_V06-R1

- 2026-11-19 IST: none for R1.1. Recomputed recall@100 matched metrics_e1.csv exactly (max abs diff 0.0) for all 13 arms, 400 splits, including the networks.
- 2026-11-19 IST, R1.2: additions beyond the amendment, descriptive only: k = 1000 also reported; recall split by arity
  (binary vs ternary+quaternary); count of unseen positives under the strict pooled source (identical: 339). Rankings
  recomputed exactly (max abs recall@100 diff vs metrics_e1.csv = 0.0). No other deviation.
- R1.2 diagnostic: TPOOL/TPOOL-strict/BLEND arms give unseen-template positives a zero template count, i.e. score
  -1e-3 x atoms, below the ~6,200 candidates per system (min 6,198; median 6,233 over 10 systems checked) whose template
  has a non-zero count; hence recall is 0 for any k below ~6,000 by construction.
- 2026-11-23 10:32 IST, R1.3 (logged before the full run; smoke test only so far): interpretations of points the amendment leaves open,
  plus one compute-driven restriction.
  (1) "Inner fold 1" = the first of the three V06 family-grouped inner folds (families shuffled with the split seed,
      held = u[0::3]); inner unlabelled sample as V06 inner fold f=0 (4,000 draws with seed 10 x split index); SynthNN
      pooled extra exactly as V06 (seed = split index, held-out keys excluded).
  (2) Network seeds 0-2 (torch init + minibatch rng) for every setting, default included; V06 used seed = split index.
      The V06 single-seed values are carried as a reference column.
  (3) U:P ratio r means unlabelled batch = r x positive batch, with positive loss weight = r (V06: 5 and 5.0).
  (4) Steps grid: read off the default-setting run to 20,000 steps at the grid steps. This is exact, because lr is
      constant and the batch rng is sequential, so the state at step k equals a k-step run. Width, lr and ratio are
      varied one at a time at the V06 default 1,500 steps, logged every 250 steps. Curves to 20,000 steps are run for
      the default setting only. Roost-style H=128 costs ~115 ms/step on one core, so 20k-step curves for every setting
      would take ~175 CPU-h.
  (5) Aggregation: mean over seeds and splits within a system, then over the 16 systems. The combination (best value per
      factor) is trained on the subset if new. Selected = highest inner recall@100 among all evaluated settings,
      combination included; ties go to the default, then to fewer steps.
  (6) Held-out on all 80 systems x 5 splits x seeds 0-2 for the default and the selected setting, with the V06 training
      data (4,000 target unlabelled, rng = split index; SynthNN pooled extra as V06).
  (7) Implementation: analyses/r1_nets.py re-implements the V06 data path without the 2.2 GB feature-laden candidate
      spaces, because all 80 systems share one composition list. Equivalence check: the V06 default networks with the
      V06 seed reproduce metrics_e1.csv recall@100 exactly (result in results/r1_3/r1_3_check.csv).
- 2026-11-23 10:41 IST, R1.3 equivalence check (full run): recomputed recall@100 of the V06 default Roost-style and SynthNN-style
  (V06 seeds, 4 systems x 5 splits) equals metrics_e1.csv exactly (max abs diff 0.0; mean recall 0.126 / 0.102).
- 2026-11-23 10:41 IST, R2 (logged before the full run, after a smoke test on 2 targets / 2 validation systems): interpretations and
  implementation choices. No reduction of the plan.
  (1) Pool: distinct reduced formulas (V06 key rule) with experimentally_observed = True, 2-4 elements, no carbon,
      integer reduced formula <= 30 atoms. That gives 34,618 formulas over 85 elements; MP SHA-256 is checked at run time.
  (2) One model per target system and split, with the split's training positives added, as written. Seed = split
      index, as in V06; one seed per model.
  (3) Unlabelled: a uniform sample of size ratio x |P| from the union of the target's unlabelled candidates (all
      minus training positives, as V06) and the non-group systems' unlabelled candidates (all minus observed
      positives). RF/GB draw a fresh sample per bag (10 bags) and score target candidates out-of-bag, as V06
      pu_generic. Networks take one sample and use the R1.3 batch rule (3).
  (4) Networks: the element vocabulary is extended from the V06 set to the 85 pool elements. Absent element slots
      carry fraction 0 and are masked, as V06 does for absent elements.
  (5) Features: vectorised evochem featurize and V06 magpie_X. Max abs diff vs the frozen code on 2 systems is
      4e-16 and 5e-13. A NaN element attribute enters only when that element is present; V06 propagated NaN from
      absent system elements, but no checked system has NaN columns.
  (6) Magpie-GB: early_stopping=False, so max_iter = number of trees. sklearn's 'auto' turns early stopping on above
      10,000 samples; V06 bags were smaller than that.
  (7) Grids: RF trees {100,300} x max_depth {None,10}. GB max_iter {100, 150 (V06 default), 300} x max_depth
      {None,3}. The amendment names no depth values. U:P ratio stays 5 for RF/GB; the ratio grid applies to the
      networks as in R1.3. Networks follow R1.3 rules (4)-(5) with network seed 0.
  (8) Tuning uses split A0 of the 8 validation systems (the amendment does not fix the split). Score = mean held-out
      recall@100 over the 8 systems; selection is per group. Ties go to the default, then to the cheaper setting.
  (9) TPOOL-MP = target training templates + template counts of the group's pool (same exclusions). V06 TPOOL is
      recomputed from the compact cache and checked against metrics_e1.csv in every test job (column recall100_v06).
  (10) The optional aviary/CrabNet arm is not run.
  (11) Compute: measured on the box, single core. RF ~60 s per bag at 100 trees; Roost-style ~11 ms/step (H=32).
      Estimates: tuning ~60-85 CPU-h; test ~110 CPU-h typical, ~500 CPU-h worst case (300-tree RF and H=128,
      20k-step Roost both selected). R2 uses 3 workers while R1.3 runs, then 7. The typical-case finish is about 25-26
      Nov and the worst case about 28 Nov, both before 2 Dec, so the full plan is run. If the projected finish slips
      past 2 Dec 12:00 IST, any reduction will be logged here before it is applied.
