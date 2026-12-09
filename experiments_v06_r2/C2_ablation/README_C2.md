# C2 substitution-probability ablation (exploratory analysis C2), run 26 Nov 2026

Run: office PC, <WORKDIR>\C2_ablation_office, 30 workers,
26 Nov 2026 09:23:19-09:23:30 IST (10 s wall). pymatgen 2026.9.24. Independent re-run on the Linux box (pymatgen 2026.10.24, 8 workers)
gave identical part files (max |diff| = 0 over all 4,800 rows).

## What C2 is
V06 deviation log (21 Oct 2026 22:40 IST): "C2 (Hautier-style substitution ablation) deferred. It needs
oxidation-state species mapping, which isn't implemented yet." ESM PREREG_V06 s6 lists "C1/C2 ablations" as secondary/exploratory;
C2 = "Hautier-style ionic substitution probability model". The pre-registration names no C2 variant; the four arms below
were defined before this run.

## Design (exploratory, labelled domain knowledge, never a confirmatory test - same status as C1)
- Protocol identical to V06 E1/E4: 80 V06 systems, frozen protocol-A 60/40 splits A0-A4 (seeds 0-4; Table 2 averages all 5),
  ~41,369 candidates/system, training positives removed, tie-fair expected recall (metrics() copied verbatim from run_v06.py),
  novel-only subset as in run_v06. Arms are deterministic: no model seed beyond the split seed.
- Sources = exactly TPOOL's sources (target training positives + observed multi-element formulas of the other 79 systems, minus any
  formula identical to a target test formula).
- Species = every charge-neutral assignment of pymatgen common oxidation states (same rule as C1).
- P(c|k) = pymatgen SubstitutionProbability.cond_prob_list (Hautier et al. 2011 lambda table, alpha = -5) between a candidate c and a
  source k with the same stoichiometric template, positions aligned by coefficient, max over permutations of equal coefficients and over
  oxidation-state assignments. Non-neutral candidates/sources have no ionic species, P = 0. 12 species missing from the lambda table
  (As-3, Cl+1, Ge-4, H-1, I+1, I+3, P-3, Sb-3, Si-4, Sn-4, Te-2, Te+2) use alpha and the median marginal.
- Arms: C2a = max_k P(c|k) (Hautier model alone); C2b = TPOOL with ties broken by C2a (TPOOL ties are exactly the element
  assignments of one template, which substitution can order); C2c = sum_k P(c|k) (substitution-weighted template count);
  C2d = substitution-reachable candidates first, ordered by TPOOL (the C1 construction with C2's support).
- Reference arms TPOOL and C1 recomputed in the same code: identical to frozen experiments_v06/results/metrics_e1.csv
  (1,600 rows, max |diff| = 0).

## Files
code/c2_ablation.py, code/c2_summarize.py; results/parts/c2_<system>.csv (one per system, checkpointed); results/c2_arm_table.csv;
results/c2_contrasts.csv; results/c2_checks.json; results/C2_SUMMARY.md; results/run_info.json; logs/c2_run_*.log.
Resume/re-run: R1_SPACECACHE=<spaces_v06.pkl> python code/c2_ablation.py <OUT> <NP>  (skips systems whose part exists).
# C2 substitution ablation (R2.2), V06 E1 protocol, 80 systems x splits A0-A4

Equivalence check vs experiments_v06/results/metrics_e1.csv: 1600 rows (TPOOL, C1 x 80 systems x 5 splits x 2 subsets), max |diff| over ['recall@10', 'recall@100', 'recall@500', 'recall@1000', 'MRR'] = 0.00e+00

Coverage: {"test_positives_reachable_by_substitution_mean": 0.2782220532950022, "reachable_candidates_per_system_median": 147.0, "neutral_candidates_per_system_median": 909.5, "candidates_per_system": 41369, "systems_with_zero_reachable_test": 2}

Mean = mean over the 80 systems of each system's 5-split mean (same aggregation as manuscript Table 2); ± = sd across the 5 per-split means (splits A0-A4 = seeds 0-4). c2_arm_table.csv also has the seeds 0-2 (A0-A2) subset.

| Arm | R@10 | R@100 | R@500 | R@1000 | Novel R@100 | Novel R@500 |
|---|---|---|---|---|---|---|
| TPOOL | 0.157 ± 0.010 | 0.441 ± 0.013 | 0.709 ± 0.019 | 0.794 ± 0.011 | 0.110 ± 0.013 | 0.520 ± 0.043 |
| C1 ablation: TPOOL + charge-neutral first [domain knowledge] | 0.164 ± 0.007 | 0.284 ± 0.016 | 0.458 ± 0.014 | 0.588 ± 0.012 | 0.427 ± 0.018 | 0.570 ± 0.016 |
| C2a Hautier substitution max P [domain knowledge] | 0.186 ± 0.010 | 0.273 ± 0.017 | 0.284 ± 0.016 | 0.293 ± 0.016 | 0.429 ± 0.021 | 0.446 ± 0.019 |
| C2b TPOOL, ties broken by substitution P [domain knowledge] | 0.161 ± 0.009 | 0.451 ± 0.014 | 0.710 ± 0.019 | 0.794 ± 0.011 | 0.121 ± 0.015 | 0.522 ± 0.043 |
| C2c substitution-weighted pooled template count [domain knowledge] | 0.193 ± 0.011 | 0.273 ± 0.017 | 0.284 ± 0.016 | 0.293 ± 0.016 | 0.429 ± 0.021 | 0.446 ± 0.019 |
| C2d substitution-reachable first, ordered by TPOOL [domain knowledge] | 0.164 ± 0.007 | 0.368 ± 0.014 | 0.729 ± 0.014 | 0.821 ± 0.007 | 0.422 ± 0.018 | 0.637 ± 0.028 |

Paired contrasts (unit = system, mean of 5 splits; 95% system-cluster bootstrap CI, 10,000 resamples; Wilcoxon two-sided, uncorrected, exploratory):

| Contrast | Subset | Metric | Mean diff | 95% CI | W/L/T | p |
|---|---|---|---|---|---|---|
| C2a Hautier substitution max P - TPOOL | all | recall@100 | -0.169 | [-0.205, -0.134] | 11/68/1 | 8.1e-12 |
| C2a Hautier substitution max P - TPOOL | all | recall@500 | -0.424 | [-0.463, -0.387] | 0/80/0 | 7.8e-15 |
| C2a Hautier substitution max P - TPOOL | novel | recall@100 | +0.320 | [+0.275, +0.365] | 75/5/0 | 3.5e-14 |
| C2a Hautier substitution max P - TPOOL | novel | recall@500 | -0.075 | [-0.138, -0.015] | 35/45/0 | 0.054 |
| C2b TPOOL, ties broken by substitution P - TPOOL | all | recall@100 | +0.009 | [+0.006, +0.013] | 38/11/31 | 3.9e-09 |
| C2b TPOOL, ties broken by substitution P - TPOOL | all | recall@500 | +0.002 | [+0.001, +0.003] | 11/6/63 | 0.011 |
| C2b TPOOL, ties broken by substitution P - TPOOL | novel | recall@100 | +0.011 | [+0.007, +0.016] | 30/7/43 | 1.4e-07 |
| C2b TPOOL, ties broken by substitution P - TPOOL | novel | recall@500 | +0.002 | [+0.000, +0.004] | 8/6/66 | 0.091 |
| C2c substitution-weighted pooled template count - TPOOL | all | recall@100 | -0.169 | [-0.204, -0.134] | 11/68/1 | 7.3e-12 |
| C2c substitution-weighted pooled template count - TPOOL | all | recall@500 | -0.424 | [-0.462, -0.385] | 0/80/0 | 7.8e-15 |
| C2c substitution-weighted pooled template count - TPOOL | novel | recall@100 | +0.320 | [+0.274, +0.365] | 75/5/0 | 3.5e-14 |
| C2c substitution-weighted pooled template count - TPOOL | novel | recall@500 | -0.075 | [-0.138, -0.015] | 35/45/0 | 0.054 |
| C2d substitution-reachable first, ordered by TPOOL - TPOOL | all | recall@100 | -0.074 | [-0.103, -0.044] | 24/54/2 | 3.5e-05 |
| C2d substitution-reachable first, ordered by TPOOL - TPOOL | all | recall@500 | +0.020 | [+0.003, +0.038] | 49/22/9 | 0.006 |
| C2d substitution-reachable first, ordered by TPOOL - TPOOL | novel | recall@100 | +0.312 | [+0.268, +0.355] | 72/5/3 | 6.3e-14 |
| C2d substitution-reachable first, ordered by TPOOL - TPOOL | novel | recall@500 | +0.117 | [+0.083, +0.152] | 56/11/13 | 2.5e-08 |
| C2d substitution-reachable first, ordered by TPOOL - C1 ablation: TPOOL + charge-neutral first | all | recall@100 | +0.084 | [+0.054, +0.116] | 32/5/43 | 2.8e-06 |
| C2d substitution-reachable first, ordered by TPOOL - C1 ablation: TPOOL + charge-neutral first | all | recall@500 | +0.271 | [+0.232, +0.310] | 71/2/7 | 1.9e-13 |
| C2d substitution-reachable first, ordered by TPOOL - C1 ablation: TPOOL + charge-neutral first | novel | recall@100 | -0.006 | [-0.012, +0.000] | 7/9/64 | 0.13 |
| C2d substitution-reachable first, ordered by TPOOL - C1 ablation: TPOOL + charge-neutral first | novel | recall@500 | +0.068 | [+0.035, +0.101] | 44/18/18 | 0.00034 |
