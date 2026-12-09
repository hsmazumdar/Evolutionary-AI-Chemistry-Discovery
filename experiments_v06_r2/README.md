# research-v06-r2: exploratory robustness analyses of the V06 confirmatory study

This branch adds, on top of `research-v06` (V06 confirmatory results, release `research-v06-results-ec11ae5`), the code and
outputs of the exploratory analyses run after the V06 confirmatory study. They were specified in the dated protocol amendment
`preregistration/AMENDMENT_V06-R1.md` (19 Nov 2026) before they were run. None of them alters the pre-registered H6.1-H6.5
outcomes; all new p-values are descriptive and uncorrected. Interpretations and deviations, logged at the time, are in
`analyses/DEVIATIONS_R1.md`.

## Script-to-result map (article tables and figures)

| Article item | Analysis | Code | Outputs |
|---|---|---|---|
| Table 3 | Chemical validity of top-ranked candidates (SMACT 4.0.0, charge balance) | `analyses/r1_1_validity.py`, `analyses/r1_1_summarize.py` | `experiments_v06_r2/results/r1_1/` |
| Table 4 | Recall of globally unseen templates | `analyses/r1_2_unseen_templates.py`, `analyses/r1_2_summarize.py` | `experiments_v06_r2/results/r1_2/` |
| Tables 5-6, Fig. 5 | Training sufficiency of the Roost-style and SynthNN-style networks (curves, grid, held-out; V06-seed equivalence check `r1_3_check.csv`) | `analyses/r1_3_training.py`, `analyses/r1_3_summarize.py`, `analyses/r1_nets.py`; final merge `experiments_v06_r2/R1_3_final/r1_3_final.py` | `experiments_v06_r2/results/r1_3/`, `experiments_v06_r2/R1_3_final/` |
| Table 7, Fig. 6 | Training on a large leave-group-out pool (PU-RF, Magpie-GB, TPOOL-MP) | `analyses/r2_pooled.py`; final merge `experiments_v06_r2/R2_final/r2_final.py`; paired contrasts and Pratt p-values `experiments_v06_r2/stats/stats_r2.py`; figure `experiments_v06_r2/stats/fig6.py` | `experiments_v06_r2/R2_final/` |
| Tables 8-9 | Substitution-probability ablation C2 (arms C2a-C2d) | `experiments_v06_r2/C2_ablation/code/c2_ablation.py`, `c2_summarize.py`; exact Pratt p-values `experiments_v06_r2/stats/stats_r2.py` | `experiments_v06_r2/C2_ablation/results/`; Table 9 p-values `experiments_v06_r2/stats/table8_pratt.csv`, `table8_pvalues_exact.csv` (file names use the earlier table number 8) |

Run logs are in `experiments_v06_r2/logs/` and `experiments_v06_r2/C2_ablation/logs/`.

## Notes on running

- The scripts import the frozen V06 code from `experiments_v06/` and the shared V05 code; nothing in `experiments_v06/` is modified.
- Machine-specific working folders have been replaced by `<WORKDIR>` in scripts, logs and notes. Set `R1_SPACECACHE` to a
  writable cache path for `r1_nets.py`. `r2_pooled.py` needs the Materials Project summary dump `mp_inorganic_all.csv.gz`
  (SHA-256 given in the script) from the same release (2025-09-25) used for V06.
- `stats_r2.py` and `fig6.py` read the C2 part files (`parts/c2_*.csv`, i.e. `experiments_v06_r2/C2_ablation/results/parts/`)
  and `src/r2_test_per_split_merged.csv` (i.e. `experiments_v06_r2/R2_final/r2_test_per_split_merged.csv`) relative to the
  working directory.
- Statistics: system-cluster bootstrap 95% percentile intervals (10,000 resamples, seed 20261021); two-sided Wilcoxon
  signed-rank tests with Pratt zero handling, normal approximation with tie correction, no continuity correction.
