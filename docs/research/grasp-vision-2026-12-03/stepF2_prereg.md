# Pre-registration: three fixes for the Franka gripper's pan failure (F2; written 2026-12-06 about 07:10 UTC)

- **Owner, 2026-12-06 about 07:05 UTC:** "You can do all" (the three next steps of `results/f1-20261205/README.md`).
- **Written before any code for these fixes exists and before any of them was simulated.**
- **Starting point (F1, 10 ms, G1 = the collision-free grasp closest to the human's opposition pair):**
  - 8-copy mean 0.244 / 0.741 / 0.633 (ep39 pan / ep18 pan / ep18 sweeper);
  - on path in 0 / 1 / 6 of 8 copies.
  - The pans pivot about the jaw axis and fall out. In the rollout each jaw touches at 1–3 points with no torsional
    friction (condim 3). The load LP had assumed 4–15 contacts per jaw.

## Three factors (everything else exactly as F1 v2: `stepF1_prereg.md` and amendments 1–3)
- **T, pad friction:**
  - T0: condim 3, as F1 and FlashCHORD.
  - T1: condim 4 on the gripper's finger geoms only (pads and finger mesh), so contacts there resist twisting about
    their normal.
    - The torsional coefficient is the scene's own 0.005 m (already in every geom's friction; condim 3 ignores it).
    - A rubber pad with a 5 mm contact patch at μ 1 is in this range (μ_t ≈ 2/3 μ r ≈ 3 mm) [E].
    - The objects and the table stay condim 3.
- **S, how the load check sees contacts:**
  - S0: as F1. The jaws are forced 1 mm into the object at the grasp pose.
  - S1: **settled contacts.** For each kept candidate, a short simulation:
    - the object starts at our reference pose at the grasp frame, free on the table;
    - the gripper is held at the grasp pose, its jaws open at width + 10 mm;
    - the jaws close with a test force of 20 N per finger, ramped over 0.1 s; 0.5 s are simulated in all.
    - The LP then uses the finger–object contacts at the end (distance < 0.5 mm), in the object's settled frame.
    - Under T1 the LP adds torsional edges (|τ| ≤ 0.005 m × normal force per contact). Under T0 it has none.
    - Both fingers must touch. G1 = the closest to the human with F_min ≤ 35 N. G2 = the least F_min.
    - The squeeze rule is as F1: clip(2 F_min, 10, 70) N.
    - Because a point contact cannot resist twisting under condim 3, this LP also checks twisting about the jaw axis.
- **C, control during the carry:**
  - C0: open loop, as F1. The hand follows our reference object path × the grasp pose.
  - C1: **closed loop on the object pose.**
    - From the grasp frame to the hold end, at each frame the object's simulated pose and the hand's pose give the
      hand's pose in the object frame.
    - The next target places the hand so that the object would land on our reference pose at the next frame.
    - The correction from the open-loop target is clipped to 5 cm and 30°.
    - It is active only while the jaws are open by more than 1 mm (a real gripper reports its width), so a dropped
      object is not chased.
    - The object pose comes from the simulator state. In the real world it would come from the object tracker; noise
      is not modelled [limitation].
- **Arms:** G0, G1 and G2 as in F1 (G0 is the thumb–index mapping, unchanged by S). Each is rolled out under every
  combination of T, S and C: 8 conditions.
  - T0 S0 C0 is F1 v2 and must reproduce it exactly (a check of the code change).

## Hypotheses (10 ms, as FlashCHORD; 8 copies; ep39 pan, ep18 pan, ep18 sweeper)
- **H-T (torsional friction at the pads holds the pans):** T1 S0 C0, G1.
  - Falsified if G1 is on path in ≤ 2 of 8 copies on both pans. This is the bar written in F1's README.
- **H-S (settled-contact selection picks pan grasps that carry):** T0 S1 C0, G1.
  - Falsified if G1's on-path count summed over the two pans is ≤ 1 (F1's G1: 0 + 1).
- **H-C (closed loop):** T0 S0 C1, G1.
  - Falsified if it does not raise the 8-copy mean by more than 0.05 over F1's G1 on every hold (CPU1's bar).
- **H-ALL (all three together carry everything):** T1 S1 C1, G1.
  - Falsified unless it is on path in ≥ 6 of 8 copies on every hold (F1's H-F1 bar).
- **No harm to the sweeper** (descriptive): each condition's G1 on-path count on the sweeper against F1's 6 of 8.
- **Descriptive:**
  - all 8 conditions × 3 arms;
  - for S1, the candidate counts, the settled contact counts per finger and F_min;
  - for C1, the correction sizes and the frames it was active;
  - the 2 ms sensitivity for the four primary conditions.

## Cost
- CPU here, $0. F1 took 20–80 s per episode at 10 ms. S1's settling adds about 0.05 s per candidate [E].

## Addendum 1 (2026-12-06 07:23 UTC): post-hoc probe of the ep39 result, written after the 10 ms factorial
- **Seen:** T1S1C0 and T1S1C1 carry the ep39 pan (3 / 8 and 4 / 8 on path); T1S0C0 (0 / 8) and T0S1C0 (1 / 8) do not.
  T1S1 picks F1's G1 grasp but squeezes 56.8 N instead of 26.5 N.
- **[H] Twist capacity:** with condim-4 pads each finger resists a twist of up to 0.005 m × its squeeze. That is
  0.27 N·m at 26.5 N and 0.57 N·m at 56.8 N, against a load torque of about 0.26 N·m (3.4 N × 76 mm). So pads and the
  higher squeeze are both needed.
- **Probe** (flag `--F_fixed`, which sets every arm's squeeze; S0 selection, C0, 10 ms, both episodes, 8 copies):
  - **P1:** T1, 57 N. Prediction: G1 carries the ep39 pan, on path in ≥ 3 / 8 copies.
  - **P2:** T0, 57 N. Prediction: G1 does not carry the ep39 pan, on path in ≤ 1 / 8 copies.
- **Falsified if** P1 gives ≤ 1 / 8, or P2 gives ≥ 3 / 8 (then the squeeze alone explains it, not the pads).
- ep18 results are descriptive. This is a probe, not a new verdict on H-T / H-S / H-C / H-ALL.
