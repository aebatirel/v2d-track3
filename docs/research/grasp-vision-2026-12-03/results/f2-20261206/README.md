# F2: torsional pads, settled-contact grasp choice and a closed loop for the Franka gripper (2026-12-06, CPU, $0)

- **Owner, about 07:05 UTC:** "You can do all". This covers the three follow-ups that F1 proposed.
- **Pre-registration:** `../../stepF2_prereg.md` (caba0e63, 07:10). It was written before any F2 code.
  - Addendum 1 (07:22) adds a post-hoc probe. It was committed before the probe ran.
- **Code:**
  - `pipeline/franka_grasp.py`: factorial at fef8dc49; probe flag `--F_fixed` at cf0dce35.
  - Runner `scripts/f2_run.sh`; table and verdicts `scripts/f2_collect.py`.
  - Post-hoc: `scripts/f1_pivot.py`, `scripts/f2_slipframe.py`.
- **Simulator and measure:** exactly as F1 (`../f1-20261205/README.md`).
  - Standalone MuJoCo 3.8.1 with FlashCHORD's scene, settings and 10 ms step.
  - Franka hand with coupled fingers.
  - 8 copies per hold: 1 exact, 7 jittered by 5 mm / 5 mrad.
  - ADD AUC averaged over the episode's objects. "On path" = lift, and hold-median ADD ≤ 5 cm.
- **Baseline reproduced:** T0S0C0 reproduces F1 v2 to the last digit.

## The three factors
| Factor | 0 (= F1) | 1 |
|---|---|---|
| **T**, pads | point contacts with sliding friction only (condim 3, as FlashCHORD) | condim 4 on the gripper's finger and pad geoms: torsional friction 0.005 m, the scene's own coefficient. The settled-contact load check also gets torsion edges. |
| **S**, grasp choice | load check with the jaws forced 1 mm into the object | load check on the contacts after a 0.5 s, 20 N squeeze in the simulator (settled contacts). G1 and G2 are chosen on it, and the squeeze is 2 × its F_min, between 10 and 70 N. |
| **C**, loop | open loop: the gripper follows our reference object path × the grasp | while holding, each frame moves the gripper by the error between the simulated and the reference object pose (≤ 5 cm, ≤ 30°) |

- The arms are unchanged:
  - G0: thumb–index mapping;
  - G1: the collision-free grasp closest to the human's opposition pair whose load check needs ≤ 35 N;
  - G2: the grasp with the least squeeze.

## Results at 10 ms (G1; 8-copy mean, worst-2 in brackets, then on path out of 8)
| Condition | ep39 pan | ep18 pan | ep18 sweeper |
|---|---|---|---|
| T0S0C0 = F1 | 0.244 (0.179), 0 | 0.741 (0.656), 1 | 0.633 (0.378), 6 |
| T1S0C0, pads | 0.246 (0.173), 0 | 0.638 (0.582), 2 | 0.490 (0.347), 4 |
| T0S1C0, settled choice | 0.282 (0.165), 1 | 0.666 (0.522), 0 | 0.557 (0.369), 5 |
| T0S0C1, loop | 0.309 (0.179), 0 | 0.744 (0.685), 2 | 0.643 (0.406), 5 |
| T1S1C0 | 0.441 (0.184), **3** | 0.707 (0.609), 2 | 0.628 (0.414), 6 |
| T1S0C1 | 0.317 (0.173), 0 | 0.743 (0.563), 2 | 0.563 (0.352), 3 |
| T0S1C1 | 0.335 (0.164), 1 | 0.743 (0.618), 2 | 0.618 (0.397), 5 |
| T1S1C1, all three | **0.569** (0.184), **4** | 0.639 (0.425), 2 | 0.578 (0.344), 4 |
| *probe P1: T1, F1's grasp at 57 N* | 0.440 (0.186), 3 | 0.739 (0.620), 2 | 0.686 (0.498), 7 |
| *probe P2: T0, F1's grasp at 57 N* | 0.476 (0.179), 4 | **0.779** (0.731), 2 | **0.745** (0.612), **7** |

- **Floors (no hands):** 0.176 / 0.619 / 0.619. Each ep18 score averages both objects, with the other hold's exact copy.
  - Own AUC of the held object, against its own floor (pan 0.649, sweeper 0.588):
    - F1: pan 0.605, sweeper 0.682;
    - T1S1C1: pan 0.593, sweeper 0.600;
    - P2: pan 0.639, sweeper 0.796.
  - The ep18 pan's own AUC is below its floor under G1 in every condition (`table_dt10.txt`).
- G0 does not change: it collides and carries nothing in every condition.
- G2 is worse than G1 everywhere except the ep18 pan below.

## Verdicts (pre-registered, G1, 10 ms)
- **H-T (pads alone carry the pans): falsified.** On path 0 / 8 on the ep39 pan and 2 / 8 on the ep18 pan.
- **H-S (settled choice alone carries the pans): falsified.** 1 + 0 copies on path across both pans; the criterion was ≥ 2.
- **H-C (the loop adds > 0.05 on every hold): falsified.** +0.065 / +0.003 / +0.010.
- **H-ALL (all three, ≥ 6 / 8 on every hold): falsified.** 4 / 2 / 4.
- **Sweeper, no harm (descriptive):** 6 of 8 copies in F1. Six of the seven other conditions lose 1–3 copies.
  - The ep18 rollout runs both holds together, so a pan grasp that drops differently also changes the sweeper.
    Example: T0S1C0 has the same sweeper grasp, squeeze and physics as F1. Yet in its exact copy the sweeper leaves
    the jaws by frame 82, while in F1 it is held. Only the pan grasp's squeeze differs (38.4 vs 37.7 N). [H] The
    dropped pan or the left gripper disturbs it.

## 2 ms sensitivity (four primary conditions; baseline F1 at 2 ms)
| Condition | ep39 pan | ep18 pan | ep18 sweeper |
|---|---|---|---|
| F1 | 0.298, 0 | 0.686, 4 | 0.618, 7 |
| T1S0C0 | 0.272, 0 | 0.663, 4 | 0.631, **8** |
| T0S1C0 | 0.352, 1 | 0.610, 3 | 0.586, **8** |
| T0S0C1 | 0.321, 0 | 0.673, 3 | 0.686, 7 |
| T1S1C1 | **0.589, 5** | 0.649, 3 | 0.545, 4 |

- At 2 ms, H-T and H-S are **not falsified** by their pre-registered criteria: 0 + 4 and 1 + 3 copies on the pans.
  - But F1 itself reaches 0 + 4 at 2 ms, so neither factor adds copies over F1 at this step.
- H-C and H-ALL are falsified at 2 ms as at 10 ms.
- The ep39 gain of T1S1C1 repeats: 5 of 8 at 2 ms, 4 of 8 at 10 ms.

## Why the ep39 pan is now carried: the squeeze, not the pads (addendum 1)
- **The grasp is the same.** T1S1 picks F1's G1 grasp on the ep39 pan: same place and width (16.7 mm).
  - What changes is the squeeze: 56.8 N instead of 26.5 N. The torsion-aware settled check found F_min = 28.4 N on its
    1–2 settled contacts per finger.
  - Without torsion edges, that check rejects this grasp (> 35 N) and picks a neighbour (D 4.96 cm, 37.4 N). That
    neighbour is not carried (T0S1C0, 1 / 8).
- **My post-hoc explanation**, registered before the probe:
  - With pads, the twist capacity would be 0.005 m × squeeze per finger: 0.27 N·m at 26.5 N, 0.57 N·m at 56.8 N.
  - The load torque is about 0.26 N·m. So pads and the higher squeeze would both be needed.
- **The probe falsified it.** F1's grasp at a fixed 57 N carries the ep39 pan without pads (P2: 4 / 8, exact copy
  0.756) as well as with them (P1: 3 / 8).
  - In both exact copies the pan still turns 24–29° about the jaw axis mid-hold, but it stays in the jaws (16 mm
    throughout) and turns back.
- **So F1's failure on this pan was too little squeeze, not missing torsional friction.**
  - F1's squeeze rule used 2 × F_min from a check with the jaws forced 1 mm in, which gave 4–15 contacts per finger.
    That made it optimistic.
  - At 57 N, sliding friction at the 1–3 real contact points, spread over up to about 13 mm, resists the twist.
- P2 also gives the best ep18 numbers of F2: pan row 0.779 and sweeper row 0.745 (7 / 8).
  - `--F_fixed` sets every grasp to 57 N, so the sweeper is squeezed at 57 N too (10 N in F1); P1 likewise.
  - The pan itself stays at 2 / 8.

## Why the ep18 pan is still not carried (post-hoc, `f2_slipframe.py` on open-loop exact copies)
- This is not the ep39 pivot. In every condition, G1 is the same grasp as in F1:
  - nearly top-down (approach 0.98 down), 19.5 mm wide, 2.6 cm from the human pair;
  - squeezed at 38–68 N.
- During the first 2–3 cm of lift:
  - the pan slides 10–15 mm toward the fingertips;
  - it turns 15–20° about the approach axis, while the twist about the jaw axis stays at 1–8°.
- The pan then hangs at the fingertips with 1–3 contacts per finger. It drops out when the reference lowers it toward
  the table (frames 44–60), and the jaws snap shut.
- A grasp far from the human pair does carry it. Under T0S1C0, G2 is 15.6 cm from the pair, at 15 N, and is on path in
  5 / 8 copies (6 / 8 at 2 ms). The pan's own AUC is 0.82–0.93 in four copies.
  - That arm's sweeper grasp fails, so its row is low.
  - So the pan is graspable by this gripper, but not near where the human held it.

## The loop (C1)
- The loop's correction sits at its 5 cm / 30° limits for most of the hold in most copies. It is chasing an object
  that has already turned in or left the jaws.
- Its gains are small: +0.065 on the ep39 pan, +0.003 / +0.010 on ep18.
- A pose-correcting arm cannot rescue a grasp that has lost the object.

## What this means
- **Squeeze is the lever on the ep39 pan.** F1's squeeze rule (2 × F_min from an idealized contact check)
  underestimated the force needed.
  - The same grasp at 57 N carries the pan in 3–5 of 8 copies. That is within the Franka hand's rated 70 N
    continuous force.
  - With the settled-contact check and pads, the planner chose that force itself.
- **Torsional pads matter only through the planner.** They change which squeeze the torsion-aware check asks for. In
  the physics they make no measurable difference here (P1 ≈ P2).
- **The ep18 pan cannot be held near where the human pressed.** Every grasp there slides out along the fingers. A
  grasp 15 cm away holds it.
  - So for this tool, "closest to the human's pressure" and "holds" conflict for a two-jaw gripper.
- **The loop is not a fix.** It corrects pose while the object is in the jaws. It cannot regrasp.
- Seen across F1 and F2, the most robust result is the sweeper: 6–8 of 8 copies at 10 N.

## Next hypotheses (not run)
1. **[H] A squeeze rule from the settled contacts, or simply the hand's 70 N, carries what F1 could not.**
   - Test it on the three holds plus new episodes, not on these.
   - Falsify: with F = 70 N on G1, on path ≤ F1's count on a fresh hold set.
2. **[H] Let the distance-to-human weight trade against settled holding.**
   - Rank by D, but require that a 0.3 s settled lift in the simulator keeps the object within 5 mm.
   - Falsify: on the ep18 pan, the chosen grasp is on path in ≤ 2 / 8.
   - The risk: this is a search in the simulator, which F1's idea wanted to avoid.

## Files
- `scores_dt10_<cond>_ep*.json`, `scores_dt2_<cond>_ep*.json`, `scores_probe_P{1,2}_ep*.json`: per arm and hold.
  - The candidate counts, the S1 statistics (settled feasible, contacts per finger, settled F_min, moved mm) and per
    copy the AUC, lift, on path, jaw width, and the loop's frames and correction sizes.
- `run_*.log`: every run's printed lines.
- `table_dt10.txt` / `table_dt2.txt` (and `.json`): all arms, both steps, with own AUCs and verdicts.
- `pivot_dt10_G1.txt`, `pivot_probe_G1.txt`: the exact copies' jaw-centre offset and rotation about the jaw axis.
- No grasp poses or MANO-derived arrays are stored here.
