# CPU3: a load-based robot grasp (2026-12-05, CPU, $0)

- **Owner, about 21:24 UTC:** "ok try the load-based grasp then".
- **Pre-registration:** `../../stepCPU3_prereg.md` (e7d20919, time fix 253b4109), written before any load grasp was
  built or simulated.
- **Code:**
  - `pipeline/load_grasp.py`;
  - runner `scripts/cpu3_run.sh` (run at 253b4109, 21:27–21:36);
  - full-window rescore `scripts/cpu3_detail.sh` with `GE_DETAIL=1` in `tools/grasp_evolve.py` (ed540131,
    21:40–21:56).
- **Measure:** 8-copy sim_vs_ref against OUR reference on CPU, frame 0 to the end. The floor is 0.176 (ep39) and
  0.619 (ep18).

## Measurement error found and corrected
- **What happened:** CPU3's runner (like CPU2's, CPU2b's and A3's) read the episode length with the system python,
  which has no pyarrow.
  - The length came out empty, so the rescores scored frame 0 to hold end + 20 instead of to the end.
  - Windows: 0–312 instead of 0–318 on ep39; 0–207 / 0–343 instead of 0–352 on ep18.
- **Found by:** re-running the same rescore with per-copy diagnostics. CPU1's arms (hard-coded lengths) reproduced
  exactly; the others did not.
- **Fixed** in 0fa5f7a5. Every affected arm was rescored on the pre-registered full window
  (`fullwindow_scores.json`, `rescore_fullwindow_run.log`).
- **The verdicts below use the full window.** The original short-window numbers are kept in `run.log`.
- **Other studies:** in CPU2, only H-P1 on the ep18 pan changes (it no longer holds). The CPU2 and CPU2b READMEs carry
  the corrected tables.

## Verdicts (8-copy mean, worst-2 in brackets; full window)
| Hold | A0 copied | A6 load grasp | A7 load grasp + force design | H-L1 (A6 ≥ A0 + 0.05) | H-L3 (A7 ≥ A6 + 0.05) |
|---|---|---|---|---|---|
| ep39 pan (right) | 0.171 (0.159) | 0.149 (0.140) | 0.170 (0.136) | **falsified** | **falsified** (+0.021) |
| ep18 pan (left) | 0.127 (0.082) | 0.150 (0.070) | 0.234 (0.128) | **falsified** (+0.022) | holds (+0.084) |
| ep18 sweeper (right) | 0.134 (0.121) | 0.145 (0.116) | 0.231 (0.169) | **falsified** (+0.011) | holds (+0.086) |

The short window gave the same verdict pattern: H-L1 falsified on all three holds, and H-L3 falsified on ep39 and
holding on ep18 (+0.0505 and +0.085).

- **H-L2 (A6's exact copy lifts the ep39 pan by ≥ 13.5 cm): holds.**
  - The highest rise is 32.7 cm; our reference's is 26.9 cm (`diag_zero_replays.txt`; the zero replays were not
    affected by the window error).
  - Post-hoc check (`hold_track.txt`): the pan stays in the hand for the whole hold.
    - The palm-to-pan distance is steady at 13.4–15.1 cm.
    - The pan's height follows our reference's up-down profile; on every lifted frame it is at least half the
      reference's rise.
  - **But only the exact copy lifts it.** The 7 jittered copies (5 mm / 5 mrad) leave it on the table, with a highest
    rise of 2.2 cm or less (`fullwindow_scores.json`).
  - **And the carried pan is 9.8 cm (median) from our reference's pan pose, while the wrist tracks to 1.7 cm**
    (`slip.txt`).
    - It drifts 3.1 cm in the palm after lift-off, so most of the offset is set at pick-up.
    - The GPU-searched grasp: 1.4 cm and 1.0 cm.
    - Hence an AUC (1–9 cm) no better than copying.
- **H-L0 (on ep39, load_grasp's evaluation scores the GPU-searched grasp highest): falsified**
  (`load_grasp_summary.txt`).
  - Scores: GPU −2.54, copied −2.72, A2 +1.15, A4 +0.03.
  - The load margin α itself is at its cap (3) on all 12 lifted frames for both the GPU grasp and A2. A2 does not
    carry.
  - The GPU grasp loses on the below-support term: its mid-hold wrist, placed on the near-table frames, is 41 mm under
    the support.
  - So the static margin cannot tell a grasp that carries from one that does not.

## Lift and carry per copy (post-hoc, descriptive)
"Lift" means the highest rise in the hold is ≥ half of our reference's. "On path" means lift plus a hold-median ADD
≤ 5 cm. Counts are out of 8 copies.

| Arm | ep39 pan lift / on path | ep18 pan | ep18 sweeper |
|---|---|---|---|
| A0 copied | 0 / 0 | 1 / 0 | 1 / 0 |
| A1 contact IK | 0 / 0 | 2 / 0 | 1 / 0 |
| A2 contact IK + force | 0 / 0 | 0 / 0 | 0 / 0 |
| A4 copied wrist + points | 0 / 0 | 0 / 0 | 0 / 0 |
| A5 + pressures | 1 / 0 | 2 / 0 | 0 / 0 |
| **A6 load grasp** | 1 / 0 | **4 / 0** | 2 / 0 |
| A7 load grasp + force design | 1 / 0 | 4 / 0 | 1 / 0 |
| A3 (CPU search from A2) | – | 0 / 0 | 0 / 0 |
| GPU-searched (October, no RL) | **8 / 8** | **7 / 3** | 4 / 3 |
| CPU-searched (CPU1) | 3 / 0 | 0 / 0 | **7 / 7** |

- **No grasp built from the pressure map carries an object along our reference path in any copy.**
- **A6 lifts more often than the other pressure-map grasps** (ep18 pan 4 of 8; ep39 only the exact copy). But it holds
  the object in a different pose from the one planned.
- **Only the simulator-searched grasps carry on path:** the GPU search on the ep39 pan (8/8) and the CPU search on the
  ep18 sweeper (7/8).

## What the load grasp looks like (`load_grasp_summary.txt`, `contacts_vs_targets.txt`)
- **The search reaches the score's cap (α ≥ 2 on every lifted frame) on all three holds**, with finger wraps around
  the handle. α is at the LP's cap of 3 on ep39 and the ep18 pan, and 2.6–3 on the sweeper.
  - ep39: PP and MP of all four fingers, plus the thumb tip;
  - ep18 pan: index and pinky;
  - ep18 sweeper: four fingers and the thumb tip.
- **None of the chosen grasps uses the palm.** The palm term is allowed but was not needed to reach the cap.
- **Winning seed:** ep39 started from our reference hand (wrist re-placed by the search). Both ep18 holds started from
  CPU2's contact IK.
- **The load is small:** 2.4–3.5 N per frame (0.3 kg). The finger torque limits allow α ≥ 3 for many grasps.
  - So the cap is reached easily and the search stops discriminating.
  - What fails in the simulator is not static load capacity but the pick-up: the closing fingers push the object and
    it settles elsewhere, or not at all.
- **In the built references the fingers are not where load_grasp closed them.**
  - The uniform 0.4 rad squeeze, wrap-where-held and wrist ILC change the posture.
  - ep39 A6 at mid-hold: thumb pressed 7 mm in, palm 7 mm off, ring and pinky 8–14 mm off, index and middle 26–35 mm
    off.

## What this means
- **[H] falsified as pre-registered:** "a grasp chosen for the load it can resist carries where location matching does
  not." A6 lifts more often than copying, but carries on path in no copy and does not beat copying on the score.
- **Four ways of turning the pressure map into a robot grasp have now been tested on ep39 and ep18** (fingertip
  locations, forces, both with the copied wrist, and the load). **None carries an object along the path.**
  - The grasps that do carry came from a search **in the simulator** with jittered copies (October GPU, CPU1 CPU).
  - So what matters is how the pick-up plays out dynamically, which a static contact or load model does not capture.
- **Not tested here; next candidates (hypotheses):**
  1. **[H] Robust simulator search seeded from the load grasp.** Seed CPU1's search with A6 on ep39 (as A3 was
     seeded with A2 on ep18). It finds a carrying grasp faster than from the copied grasp.
     - Falsify: CPU1 protocol from A6, 8-copy mean ≤ CPU1 cpu-searched + 0.05.
     - Caution: A3 did not beat CPU1's own search on ep18.
  2. **[H] Closed loop.** A PD correction of the wrist toward the reference object path (CPU1's open item) keeps a
     lifted object on path.
     - Falsify: it does not raise the 8-copy mean by more than 0.05 over the searched arm.

## Files
- `fullwindow_scores.json`: per arm and hold (full window): copies, mean, worst-2, exact, and per copy the highest
  rise, hold-median ADD and height error. Includes A0–A5, A3, GPU and CPU1 for comparison.
- `run.log`: the pre-registered run, with the short-window rescores (superseded).
- `rescore_fullwindow_run.log`: the full-window rescores.
- `load_grasp_summary.txt`: solver starts, bests and evaluations (objective, α, links in contact). No poses.
- `diag_zero_replays.txt`, `hold_track.txt`, `slip.txt`, `contacts_vs_targets.txt`: exact-copy diagnostics.
- Templates (`tpl_ep*.json`) are derived from our MANO-based reference and stay in scratch, not git.

## Run record
- **Machine:** this container, 4 vCPU, 1 thread per job, CPU only. Cost $0.
- **Pre-registered run** (21:27–21:36):
  ```
  cpu3_run.sh $G/cpu2 $G/cpu2b $OCT $G/cpu3 39   # and ... 18, in parallel
  ```
  - load_grasp: 38 s (ep39), 75 s (ep18, two holds).
  - Arm builds: 116–153 s. Rescores: 28–38 s per hold.
- **Full-window rescore** (21:40–21:46 and 21:52–21:56):
  ```
  cpu3_detail.sh $G $OCT $G/cpu3/detail <EP> "<NAME=REF:GL ...>"
  ```
  - Reproducibility check: the same rescore gave identical numbers in 3 concurrent runs (1 and 4 threads) and with the
    253b4109 version of `grasp_evolve.py`.
- **Post-hoc diagnostics:**
  - `scripts/cpu3_hold_track.py`, `scripts/cpu3_slip.py` on the arms' exact-copy zero replays;
  - CPU1's GPU / CPU arms replayed with `tools/trace_rollout.py zero` (21:30–21:32).
