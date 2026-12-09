# R2 pooled large-data training: test results (FINAL)

Generated 2026-11-27 10:34 IST. Test parts 2000/2000 present; re-merge rows 2400 vs r2_test_per_split.csv rows 2400 (match). TPOOL recomputed vs V06 frozen recall@100: max |diff| = 0.00e+00.
System-unit: mean over A0-A4 within system, then mean (SD across systems) over 80 systems; 95% CI = system-cluster bootstrap (10,000).

## Table R2-A. Held-out test, all 80 systems

| Method | R@10 | R@50 | R@100 [95% CI] | R@500 [95% CI] | R@1000 | MRR | novel R@500 | strict-unseen hits @100/@500/@1000 (of N) |
|---|---|---|---|---|---|---|---|---|
| TPOOL (V06 recomputed) | 0.157 ± 0.052 | 0.343 ± 0.080 | 0.441 [0.422, 0.461] | 0.709 [0.688, 0.730] | 0.794 ± 0.083 | 0.057 ± 0.019 | 0.520 | 0 / 0 / 0 (of 339) |
| TPOOL-MP (pooled MP templates) | 0.019 ± 0.023 | 0.243 ± 0.084 | 0.386 [0.366, 0.407] | 0.606 [0.583, 0.630] | 0.703 ± 0.108 | 0.016 ± 0.012 | 0.552 | 0 / 0 / 20 (of 339) |
| Magpie-GB pooled | 0.171 ± 0.079 | 0.376 ± 0.100 | 0.454 [0.432, 0.477] | 0.658 [0.635, 0.681] | 0.760 ± 0.089 | 0.074 ± 0.032 | 0.655 | 17 / 83 / 136 (of 339) |
| PU-RF pooled | 0.020 ± 0.036 | 0.053 ± 0.051 | 0.094 [0.080, 0.108] | 0.322 [0.296, 0.348] | 0.486 ± 0.132 | 0.014 ± 0.021 | 0.315 | 55 / 128 / 170 (of 339) |
| SynthNN-style pooled | 0.012 ± 0.014 | 0.040 ± 0.032 | 0.065 [0.056, 0.075] | 0.196 [0.178, 0.214] | 0.294 ± 0.110 | 0.007 ± 0.006 | 0.184 | 23 / 75 / 112 (of 339) |
| Roost-style pooled | 0.011 ± 0.019 | 0.036 ± 0.044 | 0.059 [0.047, 0.071] | 0.218 [0.199, 0.238] | 0.359 ± 0.117 | 0.006 ± 0.007 | 0.106 | 7 / 46 / 103 (of 339) |

## Table R2-B. Paired difference vs TPOOL (arm minus TPOOL, system unit)

| Method | Metric | Diff [95% CI] | systems arm better / TPOOL better / tie |
|---|---|---|---|
| TPOOL-MP (pooled MP templates) | recall@100 | -0.055 [-0.072, -0.037] | 21 / 57 / 2 |
| TPOOL-MP (pooled MP templates) | recall@500 | -0.103 [-0.117, -0.089] | 2 / 76 / 2 |
| Magpie-GB pooled | recall@100 | +0.012 [-0.011, +0.036] | 40 / 37 / 3 |
| Magpie-GB pooled | recall@500 | -0.051 [-0.075, -0.027] | 28 / 50 / 2 |
| PU-RF pooled | recall@100 | -0.348 [-0.373, -0.320] | 1 / 79 / 0 |
| PU-RF pooled | recall@500 | -0.387 [-0.423, -0.351] | 1 / 79 / 0 |
| SynthNN-style pooled | recall@100 | -0.376 [-0.399, -0.353] | 0 / 80 / 0 |
| SynthNN-style pooled | recall@500 | -0.513 [-0.545, -0.479] | 0 / 80 / 0 |
| Roost-style pooled | recall@100 | -0.383 [-0.408, -0.357] | 0 / 80 / 0 |
| Roost-style pooled | recall@500 | -0.491 [-0.521, -0.460] | 0 / 80 / 0 |

## Reference: V06 frozen results (metrics_e1.csv, subset all, system unit)

| V06 method | R@100 | R@500 |
|---|---|---|
| BLEND (RF + TPOOL) | 0.474 | 0.737 |
| B3a BLEND (Magpie-GB + TPOOL) | 0.472 | 0.741 |
| B3b BLEND (Roost + TPOOL) | 0.458 | 0.731 |
| TPOOL | 0.441 | 0.709 |
| TPOOL strict-leakage | 0.441 | 0.710 |
| template target-only | 0.391 | 0.637 |
| C1 ablation: TPOOL + charge-neutral first [domain knowledge] | 0.284 | 0.458 |
| B1 Magpie-GB PU | 0.114 | 0.356 |
| PU-RF | 0.111 | 0.337 |
| BEST-LEARNED (inner-selected) | 0.101 | 0.282 |
| B2 Roost-style PU | 0.082 | 0.284 |
| SynthNN-style pooled | 0.082 | 0.194 |
| random | 0.002 | 0.014 |
