# Pre-registration: a Franka parallel gripper at the pressure map's opposition place (F1; written 2026-12-05 about 22:41 UTC)

- **Owner, about 22:30 UTC:** "can we use a simpler embodiment like franka and try to pick from the closest place that
  would create the most similar pressure. Since its a simple franka arm it would be easy to grab".
- **Written before any gripper grasp was selected or simulated.**
  - **Seen so far:** the simulator's object and table geometry (exported), the Franka hand model, and our reference's
    pick-up onset frames (first frame the object moves > 5 mm or 3°: ep39 pan 47; ep18 pan 17; ep18 sweeper 35).
- **Why this test** (CPU3, `results/cpu3-20261205/`): the Sharpa hand fails at pick-up, not at holding.
  - Its fingers are soft position springs (kp 1.7 N·m/rad). The simulator's contacts are points with sliding friction
    only.
  - A parallel gripper is stiff, closes with a set force (Franka: 70 N continuous), and its pads are several boxes,
    so each pad touches at several points.

## Literature (focused)
- **Human hand → parallel gripper** is usually mapped by the thumb and index tips.
  - The jaw centre is the midpoint of the two tips, the closing axis is the line between them, and the approach runs
    from the wrist to the midpoint.
  - Sources: R+X (arXiv 2407.12957), HumanEgo (arXiv 2605.24934), Phantom as described in Real2Sem2Real
    (arXiv 2610.28880).
- **Opposition space / virtual fingers** (Iberall, Bingham and Arbib, 1986): the thumb opposes the other fingers as
  one virtual finger. A parallel jaw is two virtual fingers.
- **ContactGrasp** (Brahmbhatt et al., IROS 2019) synthesises grasps from contact maps for multi-finger hands by
  sampling and ranking. Here we do the same with a two-jaw gripper and add a load check.

## Setup (CPU, GT-free)
- **Simulator:** standalone MuJoCo 3.8.1, CPU. It is not FlashCHORD, but it uses FlashCHORD's own scene export
  (`pipeline/franka_scene_export.py`):
  - the objects' collision hulls (CoACD, the same cache), 0.3 kg mass, COM and inertia;
  - friction (1, 0.005, 0.0001) with condim 3;
  - the table cylinder and the ground plane.
- **Solver options as FlashCHORD's:** timestep 2 ms, implicitfast, pyramidal cone, impratio 20, 100 iterations.
- **Hand:** the MuJoCo Menagerie Franka hand (`franka_emika_panda/hand.xml`, Apache-2.0, commit 526cc497), floating.
  - It is welded to a mocap target with solref (0.01, 1): a stiff arm.
  - Each finger is driven separately: a force (motor) while closing and holding, a position servo (kp 1000 N/m) while
    opening.
  - On ep18 there are two hands, one per hold.
- **Reference:** OUR reference (`ref_gl_ilc.parquet` of CPU2's copied arm) for the objects' path, and its grasp lock
  report for the hold phases (hand, object, end).

## Grasp candidates and selection (`pipeline/franka_grasp.py`)
- **Antipodal candidates:**
  - surface points sampled on the object's hulls (outer surface only), each with its outward normal n;
  - closing axis a = −n; the jaw width is where the ray along a leaves the object, 5–70 mm;
  - the exit normal is within 25° of a;
  - 12 approach directions around a.
- **Kept only if:**
  - the hand at the grasp pose, jaws open to width + 10 mm, penetrates neither the object nor the table/ground by
    more than 0.5 mm;
  - and the pre-grasp pose (10 cm back along the approach) does not either.
- **Load check:**
  - The jaws are closed onto the object 1 mm deep, and MuJoCo's pad–object contacts are used.
  - LP: the smallest per-pad squeeze F_min such that the contacts resist the pressure map's load on up to 12 lifted
    frames. The load is W = m Rᵀ(a − g) through the COM, as in CPU3, with 4-edge pyramids at μ 1.
  - Both pads press with the same normal force F.
- **Squeeze:** F_g = clip(2 × F_min, 10, 70) N, or 70 N if no feasible F exists.
- **The human's opposition pair**, from the pressure map's targets (`pm_targets_ep<N>.json`, CPU2):
  - VF1 = the thumb point;
  - VF2 = the force-weighted mean of the index, middle, ring and pinky points;
  - centre c_h = (VF1 + VF2) / 2; axis a_h = VF2 − VF1.
- **Distance of a candidate to the human:** D = |c − c_h| + 0.05 m × angle(a, ±a_h) (radians).
- **Arms:**
  - **G0, thumb–index mapping** (the literature convention): jaw centre at the midpoint of the thumb and index
    points, axis along them, approach from our reference wrist at the grasp frame. No collision or load check.
  - **G1, the owner's idea:** the candidate with the smallest D among those kept with F_min ≤ 35 N (so F_g ≤ 70 N).
  - **G2, physics only** (descriptive): the kept candidate with the smallest F_min. Ties go to smaller D.

## Motion (open loop, no feedback)
- **Grasp frame g** = the onset − 1 (46, 16, 34). The grasp pose is fixed in the object frame at our reference's
  object pose at g.
- **Before g:**
  - the pre-grasp pose until g − 28;
  - the approach to the grasp pose (jaws open) from g − 28 to g − 8, starting no earlier than frame 0;
  - the squeeze ramps from 0 to F_g over g − 8 … g.
- **From g to the hold end:** hand = our reference object pose × the grasp pose.
- **After the end:** the jaws open over 8 frames, then the hand retreats 10 cm along the approach over 20 frames.

## Measurement (the same as CPU1–CPU3)
- sim_vs_ref: the kit-style ADD AUC (1–9 cm, 500 points on a 5 cm sphere) of the simulated objects against OUR
  reference, frame 0 to the end, averaged over objects.
- **8 copies per hold:** 1 exact and 7 with Gaussian noise on the grasp pose in the object frame (0.005 m, 0.005 rad
  per axis; seed 1). On ep18 the other hold stays exact.
- **Per copy:** lift (highest rise in the hold ≥ half of our reference's) and on path (lift and hold-median ADD
  ≤ 5 cm), as in CPU3's post-hoc table.

## Hypotheses
- **H-F0 (the standalone scene matches FlashCHORD's floor; validity check):** with no hands, the objects' AUC is
  0.176 ± 0.01 on ep39 and 0.619 ± 0.01 on ep18.
  - If it fails, H-F2 is not tested; the rest is reported.
- **H-F1 (the gripper at the human's place carries):** G1 is on path in ≥ 6 of 8 copies on every hold.
- **H-F2 (it beats the best open-loop Sharpa grasp):** G1's 8-copy mean ≥ the October GPU-searched Sharpa grasp's
  on every hold (0.787 / 0.397 / 0.455; CPU1, full window).
  - This compares two simulators that share the objects, contacts and solver options.
- **H-F3 (the physics check matters):** G1 ≥ G0 + 0.05 on every hold.
- **Descriptive:**
  - G2 against G1 (does staying close to the human cost anything?);
  - D and F_g of each arm, against the human's thumb force;
  - per-copy lift and on-path counts;
  - wrist and object errors.

## What the outcomes mean
- **H-F1 holds:** a stiff, force-controlled gripper placed where the human pressed carries these objects open loop.
  Then the pressure map does transfer to a simple embodiment: where to squeeze, and how hard.
  - Next: more public episodes, then a full 7-DoF arm (reach and IK).
- **H-F1 fails while G2 carries:** the human's place is not where a two-jaw gripper can hold these objects. The load,
  not the location, transfers.
- **Both fail:** pick-up without feedback fails even for a stiff gripper; next is a closed loop.

## Cost
- CPU here: $0.
- No rental.

## Amendment 1 (2026-12-05 about 22:50 UTC, before any gripper grasp was selected or simulated)
Found while matching the simulator's settings. Nothing has been simulated yet.
- **Timestep:** FlashCHORD steps the physics at 1 / (20 fps × 5 substeps) = **10 ms** (`envs/base.py` passes
  `sim_dt` to every solver step, which overwrites the model's 2 ms default). The "2 ms" above was that unused default.
  - **Primary run at 10 ms**, as FlashCHORD. The weld's 0.01 s time constant is then raised by MuJoCo to 2 × 10 ms.
  - **The same protocol at 2 ms** is reported as a sensitivity check. Verdicts use 10 ms.
- **Contact softness per geom, as FlashCHORD's model:** objects, table and gripper solref (0.02, 1.5811); ground plane
  (0.02, 1.0); solimp (0.9, 0.95, 0.001, 0.5, 2) everywhere; no noslip; CCD 35 iterations.
- **Implementation details not fixed above:**
  - The gripper bodies have gravity compensation (an arm holds them).
  - The mocap target is interpolated linearly across each frame's substeps.
  - The opening servo has kv 20 N·s/m (about critical for the finger's 0.115 kg with armature).
  - **Jaw width** = the gap between the innermost finger faces (the four small pad boxes) = 2q, 0–80 mm.
  - **Jaw contacts for the LP** = all contacts of the finger bodies' geoms (pads and finger mesh) with the object.
  - **Candidates:** 800 surface points per object (seed 0). A point is "outer" unless it is more than 0.5 mm inside
    another hull of the same object.
  - **G0's jaw width** = the thumb–index distance (opened by 10 mm). Its squeeze uses the same rule as G1 and G2, from
    its own F_min (70 N if no feasible F).
  - The gripper sits at the pre-grasp pose from frame 0.
  - The penetration check is against the held object, the table and the ground, as written. Contact with the other
    ep18 object is reported, not used.

## Amendment 2 (2026-12-05 about 22:56 UTC): couple the fingers as on the real Franka hand
- **What was found.** The first run (9f5ca00d, 22:52, 10 ms) found **no load-feasible candidate on any hold**
  (0 of 32 kept on the ep39 pan, 0 of 49 on the ep18 pan, 0 of 316 on the ep18 sweeper).
  - Cause: with two fingers each pushed by the same force and **not coupled**, the net force along the closing axis
    is always zero. So no load with a component along that axis can be held (until a finger hits its joint limit).
    The LP was right; the design was wrong.
  - A synthetic check confirms the LP itself: two 4-point pads, load perpendicular to the axis, gives F = 1.47 N at
    the COM and 29.4 N with the COM 10 cm away, as expected at μ 1.
  - The real Franka hand, and Menagerie's model, couple the fingers (a joint equality).
- **Seen before this amendment:** that run also rolled out G0 (the only arm it could select), at 70 N:
  ep39 pan 0.175 (the floor; the jaws close on air because the palm hits the pan 13 mm short of the grasp pose);
  ep18 0.354 / 0.375. These are kept in scratch (`f1/v0_independent_fingers/`) and in the results as "v0".
  - Nothing was tuned on them. The change below follows from the hardware and the LP.
- **Change:**
  - The fingers are coupled by Menagerie's joint equality (q_L = q_R; solref 0.005 1, solimp 0.95 0.99 0.001).
  - Each finger's actuator still pushes with F, so the jaws squeeze with F on average. The coupling carries the
    difference, as in the real hand.
  - **LP:** the sum of the two fingers' contact forces along their closing directions = 2F (was: each = F). Both
    fingers must touch.
- Everything else as pre-registered and in amendment 1. The whole protocol is rerun, G0 included.

## Amendment 3 (2026-12-05 about 23:00 UTC): the fingers must not pass through each other
- **What was found** in the run after amendment 2 (3c3475f0, 22:56, 10 ms; all arms rolled out): when the jaws close
  on nothing (a miss, or after the object slips out), the fingers run past their closed limit and through each other.
  - They then rest **crossed**, at q = −25 mm (a "jaw width" of −51 mm).
  - Cause, from the solver's constraint rows: MuJoCo's default joint-limit softness lets a fast-closing finger
    overshoot by 11–46 mm at 10–70 N. The two fingers' pads then collide from the wrong side and hold them crossed.
  - The real jaws stop at zero width.
- **Seen before this amendment** (kept as "v1" in scratch, `f1/v1_fingers_cross/`, and in the results):
  - 10 ms: G0 / G1 / G2 = 0.175 / 0.246 / 0.187 (ep39 pan), 0.369 / 0.687 / 0.575 (ep18 pan), 0.388 / 0.604 / 0.509
    (ep18 sweeper).
  - Partial 2 ms run (ep39 complete, ep18 G0 only).
  - The crossing happens after a miss or a slip, so it is not what decides these numbers. But it is not physical, and
    crossed fingers could push the objects. Nothing was tuned on these numbers.
- **Change:**
  - A stiff closing limit (joint solimplimit 0.99 0.999 0.001). It rests at −0.3 to −0.7 mm when closing on nothing at
    10–70 N.
  - No contact between the two fingers of one gripper.
  - `F1_FINGER_FIX=0` reproduces v1.
- **Validity check of the gripper itself** (`scripts/f1_unit_box.py`, before the rerun): a 0.3 kg, 30 mm box is
  gripped, lifted 20 cm, held, then tilted 90°.
  - At 10 ms it slips at most 2.3 mm at 5–70 N.
  - At 2 ms it drops at 5 N, slips 14 mm at 10 N, and slips at most 3.5 mm at 30–70 N.
- The whole protocol is rerun at both timesteps. Verdicts use this run (v2).
