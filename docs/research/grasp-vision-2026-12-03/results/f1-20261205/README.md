# F1: a Franka parallel gripper placed where the human pressed (2026-12-05, CPU, $0)

- **Owner, about 22:30 UTC:** "can we use a simpler embodiment like franka and try to pick from the closest place that
  would create the most similar pressure. Since its a simple franka arm it would be easy to grab".
- **Pre-registration:** `../../stepF1_prereg.md` (676fd964, 22:41), written before any gripper grasp was selected or
  simulated, plus three amendments. Each amendment was committed before the run it governs. Two of them came after
  seeing earlier runs; see "Amendments and earlier runs".
- **Code:**
  - `pipeline/franka_grasp.py` (verdict run at 154ffe21; logging-only rerun at 6fdbf674 reproduced every number);
  - scene export `pipeline/franka_scene_export.py`;
  - runner `scripts/f1_run.sh`;
  - post-hoc `scripts/f1_pivot.py`, `scripts/f1_contacts.py`;
  - gripper check `scripts/f1_unit_box.py`.
- **Simulator:** standalone MuJoCo 3.8.1 on CPU, with FlashCHORD's own scene. That means the same collision hulls,
  mass, inertia, friction, contact softness, table, solver options and 10 ms physics step.
  - The gripper is MuJoCo Menagerie's Franka hand: fingers coupled as on the real hand, held by a stiff arm (a weld to
    a moving target).
- **Measure, as in CPU1–CPU3:**
  - 8 copies per hold: 1 exact, 7 with the grasp pose jittered by 5 mm / 5 mrad in the object frame;
  - ADD AUC (1–9 cm) of the simulated objects against OUR reference, frame 0 to the end, averaged over the episode's
    objects;
  - per copy, "lift" (highest rise in the hold ≥ half of our reference's) and "on path" (lift and hold-median ADD
    ≤ 5 cm).

## The three gripper grasps per hold
- **G0, the literature mapping:** jaw centre between the human thumb and index contact points, closing along them,
  approach from our reference wrist. No checks.
- **G1, the owner's idea:** among gripper grasps that collide with nothing and can hold the pressure map's load at
  ≤ 35 N, the one **closest to the human's opposition pair**. The pair is the thumb against the force-weighted other
  fingers.
- **G2, physics only:** the grasp that needs the least squeeze.

| Hold | Distance to the human pair: G0 / G1 / G2 | Squeeze used: G0 / G1 / G2 | Human thumb force | Grasps kept / tried |
|---|---|---|---|---|
| ep39 pan | 8.0 / 4.7 / 7.8 cm | 10 / 26.5 / 10 N | 14.7 N | 32 / 3636 |
| ep18 pan | 7.5 / 2.6 / 8.5 cm | 10 / 37.7 / 10 N | 12.4 N | 49 / 3636 |
| ep18 sweeper | 7.4 / 4.9 / 5.3 cm | 10 / 10 / 10 N | 6.3 N | 316 / 3204 |

- On the pans, about 99 % of the candidate poses are rejected because the gripper (hand or fingers) collides with the
  pan or the table, at the grasp pose or 10 cm back.
- G0 collides by 14–25 mm (it is not checked). On the ep39 pan its palm is stopped 13 mm short, and the jaws close on
  air.
- The load check found F_min = 0 for G2 (all holds) and G0 (pans; 0.6 N on the sweeper).
  - Some contacts can carry the static load sideways through the stiff arm, so the squeeze rule's floor of 10 N
    applies.

## Verdicts (10 ms, as FlashCHORD; 8-copy mean, worst-2 in brackets)
| Hold | Floor (no hands) | G0 thumb–index | **G1 closest to the human** | G2 physics only | Sharpa, GPU-searched | Sharpa, CPU-searched | Sharpa, copied |
|---|---|---|---|---|---|---|---|
| ep39 pan | 0.176 | 0.175 (0.175) | **0.244** (0.179) | 0.195 (0.169) | **0.787** | 0.167 | 0.171 |
| ep18 pan (hold 0) | 0.619 | 0.369 (0.360) | **0.741** (0.656) | 0.635 (0.567) | 0.397 | 0.658 | 0.127 |
| ep18 sweeper (hold 1) | 0.619 | 0.393 (0.373) | **0.633** (0.378) | 0.482 (0.338) | 0.455 | 0.603 | 0.134 |

**Carried along the path** (on path / lift, out of 8 copies):

| Hold | G0 | G1 | G2 | Sharpa GPU-searched | Sharpa CPU-searched |
|---|---|---|---|---|---|
| ep39 pan | 0 / 0 | 0 / 5 | 0 / 1 | 8 / 8 | 0 / 3 |
| ep18 pan | 0 / 0 | 1 / 1 | 0 / 0 | 3 / 7 | 0 / 0 |
| ep18 sweeper | 0 / 3 | **6 / 8** | 3 / 8 | 3 / 4 | 7 / 7 |

- **H-F0 (the standalone scene matches FlashCHORD's): holds.** The floor is 0.1754 / 0.6184, against 0.176 / 0.619.
  Resting objects drift ≤ 1.3 mm.
- **H-F1 (G1 carries on path in ≥ 6 of 8 copies on every hold): falsified.**
  - It holds on the sweeper (6 / 8).
  - It fails on both pans (0 / 8 and 1 / 8).
- **H-F2 (G1 ≥ the GPU-searched Sharpa grasp on every hold): falsified** by the ep39 pan (0.244 against 0.787).
  - On ep18, G1 is higher than every Sharpa grasp: 0.741 and 0.633, against 0.397 / 0.455 (GPU) and 0.658 / 0.603
    (CPU).
  - **Caveat on the ep18 pan row:** each ep18 score averages both objects, and the other hold stays exact. The pan's
    own AUC under G1 is 0.605, below its own floor (0.649). The row's margin comes from the sweeper, which G1's exact
    copy carries (0.877). The pan is on path in 1 copy.
- **H-F3 (the collision and load checks matter, G1 ≥ G0 + 0.05): holds** on every hold (+0.069, +0.372, +0.240).
- **Sensitivity at a 2 ms step:** the same verdicts.
  - G1 scores 0.298 / 0.686 / 0.618, on path 0 / 4 / 7 of 8.
  - G0 scores 0.175 / 0.371 / 0.377; G2 0.201 / 0.561 / 0.479.
- **G2 vs G1:** the physics-only pick is worse on every hold. Staying close to the human costs nothing here.
  - The least-squeeze grasps lean on contacts that carry the static load sideways, so they depend on the hand's
    orientation staying put.

## Why the pans are not carried (exact copies, post-hoc; `pivot.txt`, `contacts.txt`)
- **ep39 pan, G1:** the gripper closes and lifts it, but the pan then **pivots about the jaw axis** and falls out.
  - Its jaw centre stays within 6–9 mm of the plan up to frame 128.
  - But the pan has turned 34–39° about the closing axis by frames 87–128. By frame 169 the jaws are empty.
  - The pan's centre of mass is 76 mm off the closing axis, so its weight twists it about the jaws.
- **ep18 pan, G1:** held until about frame 44, out of the jaws by frame 73. Its COM is only 11 mm off the axis, yet it
  slips out.
- **ep18 sweeper, G1:** held for the whole hold. It turns 10–20° about the jaw axis and settles into the jaws (the jaw
  closes from 19 to 13 mm).
- **The load check assumed contacts the rollout does not have.**
  - In the check (jaws forced 1 mm into the object), each finger has 4–15 contacts spread over 6–22 mm.
  - In the rollout's first frames after the grasp, each finger has **1–3 contacts, often 1**.
  - Later the ep39 pan reaches 5 on one finger while it pivots, and both pans end with 0–1.
  - The carried sweeper settles at 8–12 per finger.
  - MuJoCo's contacts here are points with sliding friction only (condim 3, as FlashCHORD). One point per side acts as
    a hinge, so nothing resists the twist about the jaw axis.
  - So the check's squeeze (13–19 N at μ 1) is too optimistic for the pans.
- **The same mechanism as the Sharpa hand's failure (hypothesis 3 of 22:28):** point contacts without torsional
  friction cannot hold a long, light tool by its handle unless the contacts are spread out.
  - The human spreads contacts over five fingers and the palm. A 17 mm pad on each side, touching at one point in the
    simulator, does not.
- **Gripper validity** (`unit_box.txt`): the same gripper holds a 0.3 kg, 30 mm box through a 20 cm lift and a 90°
  tilt with ≤ 2.3 mm slip at 5–70 N (10 ms). So the gripper model works; the pans' shape and the point contacts are
  what fail.

## What this means
- **The owner's idea works on one of three holds.** A stiff, force-closing gripper placed close to where the human
  pressed carries the sweeper along our reference path in 6 of 8 copies (7 of 8 at 2 ms) with only 10 N.
  - Of all open-loop grasps tried, only CPU1's Sharpa search did as well on that hold (7 of 8).
  - Here no search in the simulator was needed: the grasp was picked by geometry, the load, and distance to the human.
- **For the pans it is not "easy to grab".** The gripper lifts the ep39 pan in 5 of 8 copies, but the pan twists
  out. In this simulator a two-jaw pinch on a pan handle has too few contact points to resist the twist.
- **Distance to the human helps, collision checks matter.**
  - G1 > G2 on every hold, and G1 > G0 by 0.07–0.37.
  - The literature mapping (G0) collides with the pans and carries nothing.

## Next hypotheses (not run)
1. **[H] Pads with torsional friction hold the pans.**
   - A rubber pad resists twisting at a single contact; MuJoCo models this with condim 4 or 6. Here the pads are
     condim 3, as in FlashCHORD.
   - Falsify: with condim 4 on the gripper pads only (torsional coefficient 0.005 m, already in the scene's friction),
     G1 is on path in ≤ 2 of 8 copies on both pans.
   - Note this leaves FlashCHORD's contact model.
2. **[H] Choosing the grasp with settled contacts picks pan grasps that carry.** Settled contacts come from a short
   squeeze simulation, not from forcing the jaws 1 mm in. The check should also include a twist check about the jaw
   axis.
   - Falsify: the re-selected G1 is not on path in more copies than this G1 on the pans.
3. **[H] Closed loop** (CPU1's open item): correct the arm toward our reference object path while holding.

## Amendments and earlier runs (kept, not used for verdicts)
- **v0** (9f5ca00d, 22:52; `run_v0_*.log`): the fingers were driven independently, as first pre-registered.
  - The load check found **no feasible grasp on any hold**: two equal, opposite finger forces cannot resist any load
    along the closing axis.
  - Only G0 was rolled out: 0.175 / 0.354 / 0.375. → Amendment 2: couple the fingers as on the real hand.
- **v1** (3c3475f0, 22:56; `run_v1_*.log`): coupled fingers, but after a miss the fingers ran through each other and
  stayed crossed at −25 mm.
  - 10 ms: G0 / G1 / G2 = 0.175 / 0.246 / 0.187 (ep39), 0.369 / 0.687 / 0.575 (ep18 pan), 0.388 / 0.604 / 0.509
    (sweeper). → Amendment 3: stiff closing limit, no finger–finger contact.
  - The verdicts would be the same on v1.
- **Amendment 1** (before any simulation): FlashCHORD steps at 10 ms, not the 2 ms first written. That was the model's
  default, which every step overwrites.

## Files
- `scores_dt10_ep*.json` (verdicts) and `scores_dt2_ep*.json` (sensitivity), with:
  - the floor;
  - per hold: candidate counts, load, human thumb force, and per arm the distance, F_min, squeeze, width and
    collisions;
  - per arm and hold: the copies (AUC per object, rise, hold-median ADD, lift, on path, jaw width at mid-hold, hand
    tracking error).
- `run_*.log`: every run's printed lines.
- `pivot.txt`, `contacts.txt`, `unit_box.txt`: post-hoc diagnostics.
- **Kept in scratch, not git:** the grasp poses (`selection.json`) and the human contact targets, which are
  MANO-derived; and the per-frame traces.

## Run record
- **Machine:** this container, 4 vCPU, 1 thread per job. Cost $0.
- **Commands** (`$G` = scratch):
  ```
  f1_run.sh $G 39 0.01 dt10_ep39     # and 18; 0.002 for the 2 ms runs
  ```
- **Code versions:** verdict runs at 154ffe21 (23:00–23:06). Logging-only rerun at 6fdbf674 (23:03), identical
  numbers.
- **Time:** selection 3–9 s per hold. A full episode takes 19 s (ep39) and 76 s (ep18) at 10 ms, and 80 s / 333 s at
  2 ms.
