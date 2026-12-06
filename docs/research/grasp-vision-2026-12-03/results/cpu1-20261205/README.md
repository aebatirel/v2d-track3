# CPU1: can a CPU-only, no-RL policy replace the GPU recipe? (2026-12-05, CPU, $0)

- **Pre-registration:** `../../stepCPU1_prereg.md` (about 20:06 UTC), written before any of these runs.
- **Runner:** `scripts/cpu1_run.sh`.
  - Run at 063cde58 (20:07–20:29).
  - Resumed for the ep18 search at e50844c2 (20:47–21:28): the first run was stopped by the session's 30-minute
    background limit during the ep18 search.
- **Measure:** 8-copy sim_vs_ref against OUR reference on CPU (1 exact copy, 7 jittered by 0.005 m / rad), frame 0 to
  the end.
  - CPU1 uses hard-coded episode lengths, so it is not affected by the window error found in CPU3
    (`../cpu3-20261205/README.md`).
  - The ep18 numbers reproduced to 4 decimals in CPU3's rerun.
- **Floor** (objects never move): 0.176 (ep39), 0.619 (ep18).

## Verdicts (8-copy mean, worst-2 in brackets)
| Hold | copied | gpu-searched (October, no RL) | cpu-searched (8 × 4 copies, 20 generations) | H-C1 (cpu ≥ gpu − 0.05) |
|---|---|---|---|---|
| ep39 pan | 0.170 (0.163) | 0.787 (0.737) | 0.167 (0.152) | **falsified** |
| ep18 pan (phase 0) | 0.189 (0.105) | 0.397 (0.235) | 0.658 (0.490) | holds |
| ep18 sweeper (phase 1) | 0.125 (0.111) | 0.455 (0.287) | 0.603 (0.446) | holds |

- **H-C1 (a CPU search finds what the GPU search finds): falsified** by ep39.
  - The CPU search never found a carrying grasp there. Its best search fitness (window 22–312, 4 copies) was 0.151, and the
    rescored result (0.167) is no better than the copied grasp (0.170).
- **H-C2 (no RL needed, ≥ 0.95 on every hold): falsified**, as predicted. The best arm reaches 0.787 / 0.658 / 0.603.
  - RL reached 0.999 / 0.992 on the GPU evaluator.
- **The ep18 "holds" needs a caveat.** Both ep18 cpu-searched scores sit around the ep18 floor (0.619):
  - The cpu-searched grasp **leaves the pan on the table** (highest rise ≤ 0.8 cm in all 8 copies).
  - It **carries the sweeper along our reference path in 7 of 8 copies.**
    - Exact copy: rise 8.0 cm against 8.4; the object is 1.2 cm from our reference while lifted.
    - `../cpu3-20261205/fullwindow_scores.json`, `diag_zero_replays.txt`.
  - The gpu-searched grasp does the opposite:
    - it lifts the pan in 7 of 8 copies (on path in 3);
    - it drops the sweeper in the exact copy (lifts it in 4 of 8).
  - So on ep18, each search found one of the two holds, and neither found both.

## What the search costs on CPU (this container, measured)
| Search | Generations | CPU time | Threads |
|---|---|---|---|
| ep39 | 20 | 1031 s | 4, shared with other jobs |
| ep18 phase 0 (resume) | 20 | 869 s | 2 |
| ep18 phase 1 | 20 | 1527 s | 2 |

- Each search runs 8 candidates × 4 jittered copies per generation.
- An 8-copy rescore takes 31–58 s per hold.
- At an assumed $0.04 per vCPU-hour [E], one hold's search costs about $0.02–0.05 (0.5–1.1 vCPU-hours).
  - The GPU search used 64 candidates. Matching it on CPU would take about 8× the time [E].

## What this means
- **On these two episodes, an open-loop grasp search without RL reaches at most 0.79** (ep39, GPU) and 0.60–0.66 (ep18,
  near the floor).
- **The CPU search at 8 candidates is too small for ep39.** On ep18 it found a different, partial solution.
- **[H, open] Closed-loop feedback on the object pose closes most of the gap to RL.** Not yet tested.
  - Falsify: a PD correction of the wrist toward the reference object path, on CPU, does not raise the 8-copy mean by
    more than 0.05 over the searched arm.

## Files
- `run.log`: every search and rescore line (window, best fitness, 8 copies).
- `diag_zero_replays.txt`: exact-copy zero replays of the gpu- and cpu-searched references
  (`scripts/cpu2_diag.py`): AUC, rise, hold ADD.
- The search trees and baked references stay in scratch. They are derived from our MANO-based reference.

## Run record
- **Machine:** this container (4 vCPU), CPU only. Cost $0.
- **Commands:**
  ```
  cpu1_run.sh $G/cpupol $G/cpupol/cpu1                 # 20:07, all stages
  cpu1_run.sh $G/cpupol $G/cpupol/cpu1 search 18       # 20:47 resume, OMP_NUM_THREADS=2
  ```
