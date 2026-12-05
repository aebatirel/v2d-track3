# CPU2b: copy the grasp and also copy the pressure points (2026-12-05, CPU, $0)

- **Owner, about 21:00 UTC:** "maybe we can try to copy the grasp and also try to copy the pressure points".
- **Pre-registration:** `../../stepCPU2b_prereg.md`, commit 579e482e, about 21:01.
  - Amendment f916d98a (about 21:04, IK residuals only, before any simulation): in A5, force only on fingers within
    10 mm of their point.
- **Runner:** `scripts/cpu2b_run.sh` (code f916d98a), 21:05–21:19.
- **Diagnostics:** `scripts/cpu2_diag.py`, `scripts/cpu2_contacts.py`.
- **Measure:** the same as CPU2. 8-copy sim_vs_ref against OUR reference on CPU. The floor is 0.176 (ep39) and 0.619
  (ep18).

## Arms
- **A0 copied:** CPU2's copied arm (grasp lock with the recipe's arguments).
- **A4 copied + pressure points:**
  - the wrist and palm exactly as A0 (our reference hand's pose in the object frame at the grasp frame);
  - the 22 finger joints solved so each finger touches its pressure-map point;
  - uniform squeeze 0.4, as A0.
- **A5 copied + pressure points + pressures:**
  - A4's posture;
  - fingers that reach their point (within 10 mm) get the pressure map's force as a flexion-only squeeze
    (dq = Jᵀf / kp);
  - the other fingers keep 0.4.

## Corrections (2026-12-05 about 21:57 UTC)
- **Window:** like CPU2, `cpu2b_run.sh` read the episode length with the system python (no pyarrow), so the rescores
  below scored frame 0 to hold end + 20, not to the end.
  - Fixed in 0fa5f7a5. Rescored on the full window in `../cpu3-20261205/fullwindow_scores.json`.
  - **Corrected (8-copy mean, worst-2 in brackets):**

    | Hold | A0 copied | A4 copied + points | A5 + pressures | H-Q1 (A4 ≥ A0 + 0.05) | H-Q2 (A5 ≥ A4 + 0.05) |
    |---|---|---|---|---|---|
    | ep39 pan | 0.171 (0.159) | 0.165 (0.163) | 0.164 (0.153) | **falsified** | **falsified** |
    | ep18 pan | 0.127 (0.082) | 0.241 (0.147) | 0.191 (0.140) | holds (+0.114) | **falsified** (−0.050) |
    | ep18 sweeper | 0.134 (0.121) | 0.216 (0.138) | 0.155 (0.134) | holds (+0.082) | **falsified** (−0.061) |

  - The verdicts are unchanged.
- **Carry:** "No arm carries any object" below is wrong by this study's own rule for A0 on the ep18 pan.
  - A0's exact copy rises 8.9 cm, against half of 16.3 = 8.15 cm.
  - Post-hoc (`../cpu3-20261205/hold_track.txt`): the pan sits 3–5 cm up for most of the hold and does not follow our
    reference's profile. Only 1 of 8 copies reaches the bar.
  - The rule (highest rise) is weak. CPU3 adds per-copy counts and an on-path check (hold-median ADD ≤ 5 cm). No CPU2b
    arm is on path in any copy.

## Verdicts as first reported (short window, superseded by the corrections above)
| Episode, hold | A0 copied | A4 copied + points | A5 + pressures | H-Q1 (A4 ≥ A0 + 0.05) | H-Q2 (A5 ≥ A4 + 0.05) |
|---|---|---|---|---|---|
| ep39 pan (right) | 0.174 (0.162) | 0.168 (0.166) | 0.167 (0.156) | **falsified** | **falsified** |
| ep18 pan (left) | 0.203 (0.139) | **0.307** (0.228) | 0.257 (0.204) | holds (+0.104) | **falsified** (−0.050) |
| ep18 sweeper (right) | 0.137 (0.123) | **0.219** (0.142) | 0.157 (0.137) | holds (+0.082) | **falsified** (−0.062) |

- **Pre-registered carry test:** the object rises at least half of our reference's rise. **No arm carries any
  object.**
  - **ep39 pan** (reference rise 26.9 cm): A0 10.0, A4 5.2, A5 6.9 cm.
  - **ep18 pan** (16.3 cm): A0 8.9, A4 2.4, A5 7.4 cm.
  - **ep18 sweeper** (8.4 cm): A0 0.6, A4 1.3, A5 −0.1 cm.
- **A4's ep18 gain is like CPU2's A2 gain:** the objects stay closer to our reference path while not being lifted.
  - Pan median ADD during the hold: 4.5 cm, against 7.7 cm for A0.
  - Pan AUC 0.40, against 0.13 for A0.

## Why copying both still does not hold the object
- **The copied wrist does not copy the human palm contact.** In A0 / A4 the robot palm is 41–44 mm off the ep39 pan
  and 45–83 mm off on ep18.
  - The human palm touches on 63 % of the ep39 lifted frames.
  - The robot hand is shaped differently, so the human wrist pose leaves its palm in the air.
- **With the wrist fixed, not every finger can reach its point.**
  - ep39 pan: only thumb and index reach (2 mm); middle, ring and pinky stay 13–23 mm away.
  - ep18 pan: 5–15 mm.
  - ep18 sweeper: 0.2–5 mm, middle 26 mm.
- **A uniform 0.4 rad squeeze on top of the touching posture curls the fingertips past these thin handles.**
  - In A4's built references, the mid-hold target posture puts the fingertips 17–70 mm from their points and mostly
    off the surface. The squeeze does not press the pads into the handle (`contacts_vs_targets.txt`).
- **The force squeeze (A5) presses the reached fingers in.** For example, the ep39 index is 3–5 mm into the surface at
  the grasp frame and mid-hold.
  - But two or three fingertips cannot hold a 0.3 kg pan by its handle end. That needs 31–43 N/kg at μ 1, a 9–13 N
    net load with a large torque.
  - And A5 scores lower than A4 on ep18.

## Taken together with CPU2
| | ep39 pan | ep18 pan | ep18 sweeper | Carries? |
|---|---|---|---|---|
| A0 copied | 0.174 | 0.203 | 0.137 | no |
| A1 IK, wrist free, uniform | 0.164 | 0.253 | 0.177 | no |
| A2 IK, wrist free, force | 0.173 | 0.341 | 0.297 | no |
| A4 copied wrist + points, uniform | 0.168 | 0.307 | 0.219 | no |
| A5 copied wrist + points + pressures | 0.167 | 0.257 | 0.157 | no |
| October GPU-searched (no RL), CPU rescore | 0.787 | 0.397 | 0.455 | ep39 yes |

- (Correction 21:57: the A0–A5 rows are on the short window; the GPU row is on the full window. Full-window values for
  every row are in `../cpu3-20261205/README.md`.)

- **No way of placing this robot's fingers from the human's contacts (location, force, or both) produces a carry on
  these two episodes.**
- **The only no-RL grasp that carries (ep39 GPU-searched)** holds the pan with the palm plus ring and pinky. Its
  fingers are 7–11 cm from the human contacts.
- [H] The transferable part of the pressure map is the **load** (how much force, in which direction, about which
  point), not the contact layout. A robot grasp should be chosen from the robot's own reachable contacts, palm
  included, for resisting that load.
  - Falsify: the next pre-registered arm, a wrench-feasibility search on CPU, does not beat A0 + 0.05 and does not carry
    on ep39.

## Files
- `scores.json`: copies, means, worst-2, IK residuals, reached fingers, forces.
- `run.log`, `diag_zero_replays.txt`, `contacts_vs_targets.txt`.
- Targets and templates are MANO-derived. They stay in scratch, not git.

## Run record
- **Machine:** this container (4 vCPU), 1 thread per job. Cost $0.
- **Command** (FCD = FlashCHORD from the store's env snapshot):
  ```
  cpu2b_run.sh $G/cpu2 $G/cpu2b "39 18"
  ```
- **Timing:** IK 19–44 s per template, arm builds 2.0–2.5 min, rescores 26–37 s per hold.
