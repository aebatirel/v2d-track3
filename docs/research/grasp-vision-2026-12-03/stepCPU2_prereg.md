# Pre-registration: robot fingertips on the pressure map's contact points, and a squeeze from the needed force (CPU2; written 2026-12-05 about 20:30 UTC)

- **Owner, about 20:16 UTC:** "okay try these again then: (a) move the robot fingertips onto the pressure map's
  contact points. This needs new code that places the robot fingertips at given points, which isn't built. (b) set each
  finger's squeeze from the force it needs. That was tried in October without gain."
- **Written before any CPU2 grasp was simulated.**
- **CPU results already seen:**
  - the CPU1 rescores (work log 20:08–20:12): ep39 copied 0.170, gpu-searched 0.787; ep18 copied 0.189 / 0.125,
    gpu-searched 0.397 / 0.455 (8-copy means);
  - the CPU1 ep39 search's progress: best 0.15 after 17 generations;
  - a CPU rebuild of the ep39 copied arm with grasp lock + wrist ILC (`tools/cpu_glock_zero.sh`, 20:22): zero-action
    replay 0.229, floor 0.176. Its grasp lock log says the snapped thumb never closed onto the pan (`thumb: null`,
    4 fingers on, gap 5.3 mm).
- **No pressure-map target, IK pose or squeeze has been looked at yet.**

## What is new
- **`pipeline/pm_targets.py`** (any Python with numpy/scipy). Per grasp-lock hold (carrying hand, object, hold_from to
  end):
  - **Frames:** the pressure map's lifted frames inside the hold. The pressure map's placement-A contacts are dumped by
    `pressure_map.py --dump`. They come from our fitted hand on OUR mesh (library_v2). "Lifted" is from OUR reference.
  - **Contacts:** the carrying hand's labels only. Per frame, the pressure map's friction LP (`frame_physics`) is solved
    again with those contacts alone.
  - **Required load:** from OUR reference trajectory. Mass and COM come from the simulator's object URDF: 0.3 kg
    placeholder, COM from the uniform-surface estimate, the same as the pressure map's.
  - **Per label:**
    - target = the medoid of its contact points over the frames (object frame);
    - inward normal = the mean over points within 1 cm of the medoid;
    - mean share of the LP's normal force over feasible frames.
  - **Selected labels:** mean share ≥ 0.05. If no frame is feasible with one hand, labels present on at least half of
    the frames.
  - **Force per selected label:** max(4 N, 2 × mass × p90 over feasible frames of Fmin × share), with Fmin the LP's
    minimum total normal force per kg at μ 0.5.
    - μ is 1 at frames where μ 0.5 is infeasible.
    - Why μ 0.5: the simulator's μ is 1 in a pyramidal cone, which is μ/√2 ≈ 0.71 in its worst direction. 0.5 is
      the LP value below that.
    - Safety factor 2 and minimum 4 N are October's best force-design setting (work log 2026-10-23). They are not
      tuned here.
- **`pipeline/pressure_grasp.py`** (FlashCHORD venv, CPU). It writes `grasp_lock.py --templates` JSON.
  - **(a) IK:** solves the wrist pose in the object frame (6) and the 22 finger joints so that, per selected label, the
    closest collision sample of its robot link touches the target point.
    - Links: finger → that finger's distal link (DP); palm → the palm link.
    - Constraints: no hand sample more than 1 mm inside the object's collision hulls, and none below the support plane
      on hold frames where the object is near it.
    - Small regularisers.
    - Two starts: OUR reference hand at the grasp frame, and the same hand moved rigidly (Kabsch) onto the targets.
    - Solver: Levenberg-Marquardt, 60 iterations. The lower final cost wins.
  - **(b) Squeeze:** per finger target, dq = Jᵀ (F × inward normal) / kp at the IK posture.
    - J: the touching sample's Jacobian over the finger joints. F: the label's force. kp: the simulator's finger
      stiffness.
    - Fingers without a target get no squeeze.
    - Clipped to joint limits.
- Settings are fixed above. Nothing is tuned on the CPU2 scores below.

## Arms (ep39 and ep18; CPU; GT-free; all built from the same input reference)
- **Common build:** every arm is built from `refs/sf/ep<N>/.../ref_sf.parquet` with the recipe's grasp lock arguments:
  `--single_hand 1 --mcp_first 1 --close 10 --palm_clear -0.001 --wrap_where_held 1 --snap 1 --approach_cm 15
  --onset_anchor 1`.
  - Then wrist ILC, 4 iterations on CPU (`tools/cpu_glock_zero.sh`).
  - The rescore is CPU1's 8-copy protocol on the arm's `ref_gl_ilc.parquet`: `--rescore 8 --theta_zero --pop 8
    --jitter 0.005 --from0 --f1 <last frame> --all_objects --seed 1`.
- **A0 copied:** no template. This is a CPU rebuild of the recipe's copied grasp. Its built reference is also the base
  for A0's rescore.
- **A1 contact IK (a):** the template from `pressure_grasp.py --squeeze none`, with `--template_squeeze 0.4`. That is
  the copied arm's uniform squeeze, so only the grasp pose changes.
- **A2 contact IK + force squeeze (a + b):** the template from `pressure_grasp.py --squeeze force`.
- **A3 (only if A1 or A2 beats A0 by more than 0.05 on a hold):** CPU1's search protocol run from the better of A1 and
  A2 (pop 32, robust 4, jitter 0.005, 20 generations), compared with CPU1's cpu-searched arm from copied.

## Hypotheses (per hold; 8-copy mean of sim_vs_ref, frame 0 to the end)
- **H-P1 ((a) places a better grasp):** A1 ≥ A0 + 0.05.
  - Falsified on a hold where A1 < A0 + 0.05.
- **H-P2 ((b) adds to (a)):** A2 ≥ A1 + 0.05.
  - Falsified on a hold where A2 < A1 + 0.05.
  - Prior: October's force design gave no gain over a uniform squeeze. Prediction: **falsified**.
- **H-P3 (the contact grasp is a better search seed):** A3 ≥ CPU1 cpu-searched + 0.05.
  - Tested only if A3 runs.
- **Descriptive:**
  - IK residuals: target distance per label (mm), penetration (mm), below-support (mm), how far the wrist moved from
    our reference (cm / degrees), joints at limits.
  - The squeeze per joint against the uniform 0.4 rad.
  - The worst 25 % of copies (2 of 8). Exact-copy score. CPU seconds.
- **Validity check:** A0 must be within ±0.05 of the copied arm's CPU1 rescore (0.170 on ep39) where the two share an
  input. A0 is a CPU rebuild, while CPU1 used the October GPU-built `ref_before_evolve`. If they differ by more, report
  both and compare A1/A2 with A0 (same build path).

## What the outcomes mean
- **H-P1 holds:** the pressure map's contact locations give a better robot grasp than copying the human hand's joint
  angles. This is the first robot-side use of the pressure map that works. Next: A3, and held-out eval twins under a
  new pre-registration.
- **H-P1 fails:** where the human's fingers touch is not where this robot's fingers need to be, or the IK pose is
  unreachable or unstable in the simulator. The IK residuals and the replay show which.
- **H-P2 fails again:** force-sized squeezes stay too light or too uneven for this simulator, as in October. A
  uniform squeeze remains the default.

## Amendment (2026-12-05 about 20:35 UTC; before any CPU2 arm was simulated)
- **What was looked at:** only IK residuals of `pressure_grasp.py` on the ep18 targets. No simulation of any new arm.
- **Problem:** with one Levenberg-Marquardt run on nearest-sample residuals, the solver stopped after 1–2 s, leaving
  fingertips 7–16 mm from their targets.
- **Change:** 6 rounds × 30 iterations, with the touching samples held fixed within a round and re-picked between
  rounds (`--rounds 6 --iters 30`).
- **ep18 IK after the change** (best start "kabsch" on both holds):
  - **Pan, left hand:** index 6.3, middle 7.5, pinky 0.8, ring 9.5, thumb 2.8 mm. Penetration 1.6 mm. Wrist 9.6 cm /
    38° from our reference hand.
  - **Sweeper, right hand:** index 2.0, middle 12.9, pinky 3.1, ring 3.9, thumb 1.1 mm. Penetration 1.6 mm. Wrist
    6.5 cm / 27°.
- **Expected reason for the remaining misses:** the human contacts on the handles are about 1.5 cm apart, and this
  robot's fingers are wider.
- **Noted for (b):** on the pan, the simulator hull's inward normal at the robot's touching sample differs from the
  pressure map's normal by 44–82° for index, middle and ring.
  - The robot fingertip lands on another face of the thin handle.
  - The squeeze follows the pre-registered rule (the hull normal), so some of those joints extend rather than flex.

## Cost
- CPU in this container: $0.
- No rental.
