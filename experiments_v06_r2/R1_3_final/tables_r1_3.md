# R1.3 held-out results (FINAL)

Generated 2026-11-27 15:05 IST. Split v17 MD5 fc625d164240f1fd93b13a135a4352e2. Held-out jobs merged: 800/800 (80 systems with >=1 job; 80 complete). Inner parts: 1280.
System-unit statistics: mean over 5 splits x 3 network seeds within a system, then mean (SD across systems) over systems; 95% CI = system-cluster bootstrap (10,000).

## Table A. Held-out performance, all systems

| Model | Setting | Configuration | n | R@10 | R@50 | R@100 [95% CI] | R@500 | R@1000 | MRR |
|---|---|---|---|---|---|---|---|---|---|
| Roost-style | default | H32 lr0.003 U:P 5 1500 steps | 80 | 0.011 ± 0.013 | 0.046 ± 0.045 | 0.081 [0.068, 0.097] | 0.288 ± 0.108 | 0.442 ± 0.118 | 0.007 ± 0.006 |
| Roost-style | selected | H32 lr0.001 U:P 5 1500 steps | 80 | 0.011 ± 0.011 | 0.046 ± 0.043 | 0.083 [0.070, 0.097] | 0.286 ± 0.111 | 0.428 ± 0.127 | 0.007 ± 0.005 |
| SynthNN-style | default | H64 lr0.003 U:P 5 1500 steps | 80 | 0.022 ± 0.031 | 0.057 ± 0.067 | 0.082 [0.065, 0.100] | 0.192 ± 0.102 | 0.276 ± 0.110 | 0.011 ± 0.012 |
| SynthNN-style | selected | H256 lr0.01 U:P 20 20000 steps | 80 | 0.024 ± 0.029 | 0.084 ± 0.080 | 0.131 [0.110, 0.153] | 0.328 ± 0.115 | 0.474 ± 0.116 | 0.012 ± 0.011 |

V06 registered reference (same systems, V06 seed): Roost-style recall@100 = 0.082; SynthNN-style recall@100 = 0.082

## Table B. Selected minus default (held-out recall@100)

| Model | Mean diff [95% CI] | n | better / worse systems |
|---|---|---|---|
| Roost-style | +0.001 [-0.004, +0.006] | 80 | 40 / 40 |
| SynthNN-style | +0.049 [+0.041, +0.057] | 80 | 75 / 4 |

## Table C. Held-out recall@100 by split (mean ± SD across systems)

| Model | Setting | A0 | A1 | A2 | A3 | A4 |
|---|---|---|---|---|---|---|
| Roost-style | default | 0.085 ± 0.078 (n=80) | 0.080 ± 0.086 (n=80) | 0.081 ± 0.089 (n=80) | 0.082 ± 0.084 (n=80) | 0.079 ± 0.066 (n=80) |
| Roost-style | selected | 0.089 ± 0.084 (n=80) | 0.075 ± 0.077 (n=80) | 0.089 ± 0.083 (n=80) | 0.076 ± 0.073 (n=80) | 0.084 ± 0.071 (n=80) |
| SynthNN-style | default | 0.086 ± 0.094 (n=80) | 0.085 ± 0.097 (n=80) | 0.080 ± 0.087 (n=80) | 0.085 ± 0.084 (n=80) | 0.072 ± 0.068 (n=80) |
| SynthNN-style | selected | 0.135 ± 0.110 (n=80) | 0.134 ± 0.108 (n=80) | 0.132 ± 0.117 (n=80) | 0.134 ± 0.101 (n=80) | 0.117 ± 0.094 (n=80) |
