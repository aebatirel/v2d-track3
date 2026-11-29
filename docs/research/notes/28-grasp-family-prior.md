# 28 — Grasp type from the video, force prediction and hand placement: a "family prior, physics decides" design (2026-11-29)

Owner asked: "How can we understand the grasp type from the video or the hand position like the taxonomy and try to
predict where it adds force and place the manipulator according to that". The goal of 29 Nov applies: a better,
cheaper pipeline.

Labels: [M] measured, [D] diagnostic with ground truth (public only), [L] literature, [I] inference, [H] hypothesis
with its falsifier. Nothing was run for this note. It builds on `docs/research/approaches-2026-10-25/approach3-grasp-taxonomy.md`
(the 25 Oct study), notes 23 and 24, and the work log of 23–25 Oct.

## 1. What we already measured
- **Fine types from our 3-D hand do not work** [M, approach3 §2]. A rule classifier after Feix's opposition
  definitions was run on 44 holds.
  - It never found pad or side opposition.
  - Opposition ≥ 110° shows in at least half the frames of only 5 of 40 holds, and in 16 % of frames on the ep12 cup,
    a grasp that certainly opposes.
  - The perceived thumb touches the object in only 3–36 % of the frames of 9 of the 14 thin-object holds.
  - 2 cm of hand noise flips half the per-hold labels.
  - Root cause [I]: MediaPipe joints lifted with stereo are off by ±1–2 cm, while the features that define the type
    are 0.8–2.7 cm thick. The thumb, the most occluded digit, drops out first.
- **Even people disagree:** trained raters reach Cohen's κ 0.54 on egocentric video [L, Bullock 2015]. Image models
  reach 20 % across scenes (GUN-71) and 59 % in the real world (Cai 2017) [L].
- **A correct type is not enough** [M]. On ep39 the key pinch the successful RL policy used, as a seed: 0.243 at zero
  action, 0.373 after search. The copied human grasp plus search: 0.877.
- **Minimal-force design is too light** [M, 24 Oct]. The force LP with minimal squeezes gave 0.309 on eval 3, against
  0.658 for the uniform 0.4 rad squeeze. In this simulator, preload matters more than force economy.
- **Constructed types plus robust selection can win** [M, P1 25 Oct]. ep24 board 1, worst-25 % score over 8 jittered
  copies: short-end clamp 0.475, human copy 0.321. The GPU A/B after the fine-tune (≈ $8–12) was never run.
- **The robot cannot copy every human type** [M, `grip_types.py`]. The Sharpa thumb tip reaches about 15 cm along the
  hand while the fingertips sit at 19–20 cm. The thumb can only oppose the proximal phalanges, so a human tip-to-tip
  pinch has no direct robot version.
- **Literature agrees on who decides** [L]. Dexonomy (RSS 2025) picks the type by simulated success, not by what the
  human did; its real-world failures were "unsuitable grasp types", mostly lateral. Stival 2019: object shape positions
  the fingers more than power-vs-precision does.

## 2. Design: read a coarse family, compute forces from physics, let simulation choose
**A. Read the grasp family, not the fine type.** Six robot-realisable families:

| family | human examples (Feix) | robot version |
|---|---|---|
| wrap | power wraps #1–4 | `wrap_grasp.py` |
| opposed pinch | pad #8–9, tripod #14 | thumb against the proximal and middle phalanges, not the fingertips |
| lateral / key | #16 | thumb pad on the side of the index |
| hook | #18, through a ring or under a handle | no thumb |
| platform / clamp | #22 parallel extension, palm or fingers under | `grip_types.py` |
| push / drag | non-prehensile | no closure, contact only |

Signals, the reliable ones first:
1. **Object part under the hand,** from our mesh (reliable): handle or rod (long, narrow), rim or edge, flat plate,
   ring or loop, bowl or knob. Local thickness and curvature where the human knuckles project.
2. **Palm contact and approach** (reliable enough): palm share was 0.87–0.98 on the pot-handle holds [M]. The
   approach direction and the hand aperture come from the wrist pose relative to the object. A 1–2 cm error does not
   change them.
3. **Object motion** (reliable, events within 1 frame of mocap [D]): lift, slide, tilt or pour. It separates grasping
   from pushing and gives the load direction.
4. **An image reader on the colour camera at grasp onset** (new, untested). Either a Hands23-style detector (hand
   contact state and grasp type from 2-D images; little lateral training data [L]) or a VLM asked for the family and
   for where the thumb sits (top, under, side). It reads pixels, so the ±1–2 cm 3-D joint error does not apply.

Output: a probability over the six families, never a hard label.

**B. Predict where the force goes, from physics.** Force is not visible in the video.
1. Required object wrench per frame from our object trajectory: `pipeline/task_wrench.py`, m(a − g) plus torque. It
   exists already; on the spoon |F| ≤ 3.4 N [M].
2. The family sets the contact layout: which digit groups push against which across which object dimension (Feix's
   virtual fingers). Wrap: palm plus fingers around the axis. Pinch: thumb against index and middle across the thin
   dimension. Hook: fingers under or through, no thumb. Platform: palm or fingers under.
3. A contact-force LP with friction cones (`pipeline/grasp_force.py`) gives which contacts carry the load and in
   which direction.
4. Turn forces into finger targets through the joint direction Jᵀ n that presses each contact into the object
   (`grip_types.py` does this already). Add a preload floor (the 0.4 rad squeeze level), because minimal forces failed
   [M].
- Physics-based force inference from a video of a known object is published (Ehsani et al., CVPR 2020: contact points
  and forces that, applied in simulation, reproduce the video) [L-abs]. We have the known object and its trajectory.
- Image pressure models (PressureVision 2022) cover flat surfaces only [L-abs]. They are not the route.

**C. Place the hand.**
1. The family template gives contact targets on the object. Their location comes from the human: the knuckles'
   projection along a handle, the side the thumb is on, the approach direction.
2. Solve the wrist pose and the 22 finger joints so robot links sit on those targets without penetrating anything:
   the least-squares solver of `contact_retarget.py`.
3. Close MCP first, then IP, thumb last; approach from 15 cm, open (existing grasp-lock settings).

**D. Let physics decide.** Build the top 2–3 families plus the human copy and run the robust CMA-ES search on each
(`tools/grasp_evolve.py`). Score each by the worst-25 % of jittered copies from frame 0 through the release. The copy
wins ties.
- The prior decides which candidates are built and in which order. A wrong label then costs search time, not a
  dropped object.

## 3. Why this helps the cheaper pipeline [I]
- Today boards and tools fall back to the 250M-step standard learner, because the copied grasp fails there; the
  grasp-lock recipe needs 70M. A grasp that holds at zero action would move those videos to the 70M recipe: about
  70 % less training on them [E].
- A prior that builds 2–3 candidates instead of every type keeps the search cost near today's single-candidate search.
- Expected accuracy gain stays modest: the 25 Oct analysis bounded all grasp fixes at about +0.03–0.05 AUC on the
  eval set, and found the type was the main problem in none of the six grasp-related eval failures [I].

## 4. Experiments, cheapest first, each falsifiable
- **G1, does an image reader see the family? (CPU + VLM calls, ≈ $1).**
  - Data: the owner labels the public holds (≈ 25–30) into the six families from a contact-sheet page, ≈ 30 min.
    Public only: no hand labels on eval episodes.
  - Compare: (a) the 25 Oct rule classifier; (b) the geometry + palm + motion rule (A1–A3); (c) a VLM on
    colour-camera crops at onset (A4).
  - Falsifier: (b) and (c) both below 70 % agreement with the owner's labels, or neither better than (a) by
    ≥ 15 points. If falsified, drop the classifier and keep the type-free portfolio.
  - Note: sending dataset frames (CC BY, no personal data) to the VLM API needs the owner's OK.
- **G2, does the prior reduce search cost? (CPU).**
  - Setup: on the 8 public twins, search the prior-ranked 2–3 candidates plus the copy, against all candidates.
  - Falsifier: the prior's best worst-25 % score is more than 0.03 below the all-candidates best on 2 or more holds.
- **G3, does the force design predict holding? (CPU).**
  - Setup: compare the LP's per-contact force shares with the simulated per-link contact shares. Use relative shares
    only: the simulator's force readout is not calibrated (1,477–2,045 N read for a 2.9 N spoon at rest [M]).
  - Falsifier: Spearman < 0.4 between design match and the worst-25 % score across candidates.
- **G4, the pending portfolio A/B after the fine-tune (≈ $8–12 GPU).**
  - Setup: ep24 boards, portfolio vs copy, 2 seeds each, scored against mocap.
  - Pass rule: the portfolio gains ≥ +0.03, and does so on both seeds.
- **G5, a better hand model (≈ $1–2 GPU).**
  - Setup: HaMeR or WiLoR on the colour camera, against MediaPipe plus stereo. No hand ground truth exists, so judge
    by thumb-contact share on thin objects, penetration, G1 agreement and downstream holding.
  - Falsifier: thumb-contact share on the 14 thin-object holds not higher by ≥ 0.2 on average.
  - Licence: both use MANO (non-commercial research licence). That matters for an Apache-2.0 release.

Nothing in this note was rented or run. G1–G3 are free apart from the VLM calls; G4–G5 need the owner's go-ahead.
