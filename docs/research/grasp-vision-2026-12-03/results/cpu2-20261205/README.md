# CPU2: robot fingertips on the pressure map's contact points (a), and a squeeze from the needed force (b) (2026-12-05, CPU, $0)

- **Pre-registration:** `../../stepCPU2_prereg.md`, commit e3030e21, before any CPU2 arm.
  - Amendment e5a342f7 (IK in 6 rounds), from IK residuals only, before any arm was simulated.
- **Code:**
  - `pipeline/pm_targets.py`;
  - `pipeline/pressure_grasp.py`;
  - `scripts/cpu2_run.sh` (arms + rescores, runs at e5a342f7 and c187db2b; the difference is a help string);
  - `scripts/cpu2_a3.sh`.
- **Diagnostics** (descriptive, GT-free): `scripts/cpu2_diag.py`, `scripts/cpu2_contacts.py`.
- **Measure:** sim_vs_ref (the kit's ADD AUC of the simulated objects against OUR reference), frame 0 to the end.
  - 8 copies (1 exact, 7 jittered 0.005 m / rad), CPU (FlashCHORD, `EMB=sharpa_hands_mid DEV=cpu`).
  - The floor (objects never move) is 0.176 on ep39 and 0.619 on ep18.
- **Files here:**
  - `scores.json`: copies, means, worst-2, IK residuals, forces;
  - `run.log`;
  - `diag_zero_replays.txt`;
  - `contacts_vs_targets.txt`.
  - Targets and templates are MANO-derived. They stay out of git (scratch only).

## Correction (2026-12-05 about 21:57 UTC): the rescores below used the wrong window
- **Cause:** `cpu2_run.sh` and `cpu2_a3.sh` read the episode length with the system python, which has no pyarrow.
  `--f1` became −1, so every rescore here scored frame 0 to hold end + 20, not frame 0 to the end as pre-registered.
  - Windows: 0–312 instead of 0–318 on ep39; 0–207 / 0–343 instead of 0–352 on ep18.
- Found and fixed in CPU3 (0fa5f7a5; see `../cpu3-20261205/README.md`). All arms were rescored on the full window
  (`../cpu3-20261205/fullwindow_scores.json`).
- **Corrected verdicts (8-copy mean, worst-2 in brackets, full window):**

  | Hold | A0 copied | A1 IK + 0.4 | A2 IK + force | H-P1 (A1 ≥ A0 + 0.05) | H-P2 (A2 ≥ A1 + 0.05) |
  |---|---|---|---|---|---|
  | ep39 pan | 0.171 (0.159) | 0.161 (0.156) | 0.170 (0.163) | **falsified** | **falsified** |
  | ep18 pan | 0.127 (0.082) | 0.174 (0.113) | 0.330 (0.198) | **falsified** (+0.046; was "holds at the bar") | holds (+0.156) |
  | ep18 sweeper | 0.134 (0.121) | 0.174 (0.137) | 0.295 (0.219) | **falsified** (+0.040) | holds (+0.121) |

- **H-P1 is now falsified on all three holds.** H-P2's verdicts are unchanged.
- **H-P3 is falsified on both ep18 holds** (with either window).
  - A3 (CPU1's search from A2) scores 0.538 (0.356) / 0.523 (0.377).
  - CPU1's search from the copied grasp scores 0.658 / 0.603.
  - On the short window A3 was 0.438 / 0.526.
  - A3 lifts neither object in any copy. Its score comes from leaving them near rest, below the ep18 floor (0.619).
- **The arms' exact-copy zero replays and the sections on what happens in the simulator are unaffected.**

## Verdicts as first reported (short window, superseded by the correction above)
| Episode, hold | A0 copied | A1 contact IK + uniform 0.4 | A2 contact IK + force squeeze | H-P1 (A1 ≥ A0 + 0.05) | H-P2 (A2 ≥ A1 + 0.05) |
|---|---|---|---|---|---|
| ep39 pan (right) | 0.174 (w2 0.162) | 0.164 (0.159) | 0.173 (0.166) | **falsified** | **falsified** |
| ep18 pan (left) | 0.203 (0.139) | 0.253 (0.189) | 0.341 (0.300) | holds (+0.0503, at the bar) | not falsified (+0.088) |
| ep18 sweeper (right) | 0.137 (0.123) | 0.177 (0.140) | 0.297 (0.225) | **falsified** (+0.040) | not falsified (+0.120) |

- **H-P1 (contact IK places a better grasp) is falsified**, on 2 of 3 holds.
- **H-P2 (force squeeze adds to IK) holds on the two ep18 holds and fails on ep39.** The prediction was that it would
  be falsified everywhere.
  - **But the ep18 gain is not a better grasp** (next section).
- **Validity check passed:** the CPU-rebuilt A0 on ep39 scores 0.174, against CPU1's copied 0.170 (October GPU build).
- **H-P3 (contact grasp as a search seed):** the A3 condition was met on ep18 only (A2 > A0 + 0.05 on both holds).
  Its CPU search is running and will be added here.

## What happens in the simulator (exact-copy zero replays, `diag_zero_replays.txt`)
- **No arm carries anything.**
  - **ep39 pan:** our reference lifts it 26.9 cm.
    - The simulated pan rises at most 10.0 cm (A0), 2.7 cm (A1) and 8.2 cm (A2), then is lost.
    - The median ADD during the hold is 16–21 cm.
  - **ep18 sweeper:** it never rises (−3.5 to +0.6 cm, against 8.4 cm).
  - **ep18 pan:**
    - A0 lifts it 8.9 cm (reference 16.3) but leaves it far off the path (pan AUC 0.125).
    - A2 lifts it 1.7 cm and leaves it near where it rests, so pan AUC is 0.624, about the floor.
- **So A2's ep18 gain is less disturbance, not a better grasp.** Every arm is below the ep18 floor (0.619).

## Where the robot fingers touch, against the human contacts (`contacts_vs_targets.txt`; grasp frame and mid-hold)
- **IK (A1/A2) does put the fingertips on the human contact points.**
  - At the IK pose: 1–13 mm from the targets, 1.6–3.2 mm penetration.
  - In the built ep39 A2 reference: thumb 3–6 mm, ring 2–9 mm, middle 6–10 mm, pressed 3–7 mm in. The palm is
    14–19 mm off the surface.
- **The grasps that do work for this robot do not touch where the human did.** These are the October GPU-searched
  grasps (recipe without RL; 8-copy CPU mean 0.787 on ep39, 0.40 / 0.45 on ep18).
  - **ep39:** index, middle and pinky are 71–111 mm from the human contacts; thumb and index are 29–42 mm off the pan.
    The pan is held by the **palm** (touching), ring and pinky.
  - **ep18:** 16–86 mm from the human contacts. The pan is held by thumb, ring and the palm.
- **The copied grasp barely touches the pan on ep39.** At the grasp frame no fingertip is within 7.6 mm, and the thumb
  is 44 mm away (grasp lock's snap logged `thumb: null`).
- **The force squeeze (b) breaks its own linear model on large forces.**
  - Jᵀf / kp asks for up to 0.89 rad on some joints, 5–8 joints are clipped at limits, and some joints are told to
    extend.
  - On the ep18 pan the thumb's target swings 48 mm off the object (CMC abduction −0.66 rad).
  - Forces are 5–18 N per finger (the pan needs 31–43 N/kg at μ 1, p50–p90, mass 0.3 kg).

## What this means
- **For this robot hand, the human's contact locations are not a working grasp on their own.**
  - The human holds these long, light tools with fingertip forces in the 5–18 N range, which the Sharpa fingers
    (kp ≈ 1.7 N·m/rad) do not produce under PD position control.
  - The grasps that work in this simulator lean on the palm.
- **The pressure map still says what the robot must achieve:** the net wrench per frame (Fmin and its direction).
  - [H] A grasp chosen for the **wrench** it can resist (the robot's own contacts, including the palm, scored by the
    same friction LP as the pressure map) carries where location matching does not.
  - Falsify: on ep39, the IK with a palm-contact term plus an LP feasibility term (robot contacts must resist the
    pressure map's per-frame load at μ 0.5) does not raise the 8-copy mean by more than 0.05 over A0. Its own
    pre-registration comes first.
- **(b) as built is not usable at these force levels.** The squeeze needs a nonlinear solve (target posture
  where the PD torque at the contact equals the force), not Jᵀf / kp.

## Run record
- **Machine:** this cloud container, 4 vCPU, CPU only. Cost $0.
- **Pressure-map dumps** (20:19–20:46, `OMP_NUM_THREADS=2`):
  ```
  pressure_map.py --box $BOX --split inputs.json --eps 39,18 --gt $GT --scans $SCANS --lib meshes/library_v2 --out pm_dev.json --dump pm_dump
  ```
  Ground truth is read only by its diagnostic section, after the inference side.
- **A0 builds:**
  ```
  tools/cpu_glock_zero.sh <ref_sf.parquet> arms/ep<N>_copied "<recipe grasp lock args>"
  ```
  ep39 at 20:20 (code cd7d8ed5), ep18 at 20:30 (e3030e21).
- **Arms and rescores:**
  ```
  cpu2_run.sh $G/cpu2 $G/cpu2/pm_dump 18     # then 39
  ```
  ep18 20:35–20:46; ep39 20:46–20:53.
  - Per arm: grasp lock about 1 min, ILC 1 min, replay 20 s.
  - Rescore 25–37 s per hold (8 worlds, 1 thread).
  - IK 19–56 s per template.
- **A3 ep18:**
  ```
  cpu2_a3.sh arms/ep18_ikforce 18 a3_ep18     # OMP 2, from 20:51
  ```
