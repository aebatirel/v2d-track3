# Review of Roman's points on the audit page (meeting of 18 Dec 2026)

This folder answers the technical points Roman raised while scrolling the audit page, the live version
1797340519-0582. The page itself is unchanged, and the artifact had no comment threads on 19 Dec. All of this ran
on CPU in a cloud session and cost $0. The kit code used is so101-viz commit 86b9dcc (read-only), plus the export
branch `claude/plate-real-export-2026-12-15`. Tags: [M] measured here, [H] hypothesis, [L] from the literature.

## 1. "Jumps, not smooth, quite sharp"

The video shows the cursor on **Figure 15**: Appendix A's joint-command stream, which was run on the simulated rig for
episode 11's cup. It was not on a real-arm chart.

- [M] Most of what looks sharp is short, fast rest-to-rest moves on a 36 s axis. Examples are the descent and creep
  (7.6–10.5 s, up to 16 °/s) and the set-down and let-go (26.7–28.3 s, up to 26 °/s), with planned stops between
  pieces. The largest change between two 30 Hz commands is 0.9–1.5° per joint.
- [M] There is also one real snap. In the 100 Hz plan, at the join from the joint move to the straight move above the
  cup, two joints step about 0.9° in one 10 ms sample from rest. The hand moves 1.85 mm and turns 0.02°. This happens
  in 10 of 12 pick-and-place seeds, with steps of 0.53–2.09° (`scan_snaps.py`). The brim-grasp plate plans
  (seeds 23000–23005) have none.
- [M] Cause, tested. `q_above` is an IK solution for a point above the cup. On the 5-DoF arm it trades up to 2 mm
  of position for orientation. The next `line()` then starts from where the hand actually is, because `move_joints`
  clears `p_target`. Its first IK tick re-balances that trade, and that is the snap. The planner already fixes the
  same class of jump for tracked moves (`start_point`, 0.15°). This is Roman's "functions not clicking together".
- [M] Fix test (`fix_test.py`, monkeypatch only, no kit file changed): after a `move_joints` to an IK solution, set
  `p_target` to that solution's target. Over seeds 1–12, the largest speed change in one sample during the approach
  falls from 53–209 °/s to 1–27 °/s. All 12 still succeed, and the placement error moves by at most 0.2 mm. The
  remaining 15–27 °/s changes have not been traced.
- Low-pass filtering the commands would hide the snap. It would also shift the timing near contact and obstacles, so
  fixing the join is better. A filter stays useful as a final guard.

## 2. "Motion accumulation": the robot leaves something pending at the end

The cursor was on **Figure 17** (the plate) around the hover and the insert.

- [M] The robot does not turn the plate late: in the simulated brim grasp it is 90 % turned by 15 % of the carry. What
  is left for the end is planned:
  - a hover stop (0.55 s doubled);
  - on the real arm, an operator pause (1.4–15.5 s);
  - a slow insert at half the human descent speed, then halved again by speed 0.5.
- [M] Real arm, side pinch, runs 5–8 (`real_arm_tracking.py`; numbers from the export's `numbers.csv`):
  - peak 0.78–0.90 D;
  - 90 % turned up at 33–38 % of the carry;
  - hover 0.75–0.86 D;
  - carry 28–32 s at half speed.
- [M] The outcome hinged on the release height:
  - runs 5 and 6 opened with the plate's lowest point about 7 mm above the floor guess, and the plate fell;
  - runs 7 and 8 seated it 4 mm below the floor guess, and it stayed in the slot, leaning.

  Path shape did not decide the outcome.
- [H] Blending hover into insert with `flow()`, already in the kit and not used by the plate plans, would remove the
  stops. Experiment: run `plate_sim` with blended carry → hover → insert over 100 seeds, and compare success, time,
  plate lean and rack contacts. The risks are plate swing at the slot and a diagonal descent clipping a fin.

## 3. Real-arm tracking (what the trajectory looked like there)

- [M] Logs are at 6 Hz. The commanded vs measured TCP error has a median of about 1 mm. It reaches 20–22 mm only in
  the fast approach and return moves (correlation with commanded speed 0.88–0.92), which is servo lag. Between grasp
  and release it stays at 4.7 mm or less.
- The measured TCP uses the model's forward kinematics, so calibration error is invisible here. The 13 Dec failures
  were the grasp (brim missed 3 of 3), one wrong grip threshold, and release height.
- [M] The offline re-plans show no snap of the approach kind. Their largest speed changes per sample (0.05–0.09 m/s)
  come from an alternating 0 / 0.8 mm row pattern, which is probably the resampling. That was not checked further.

## 4. Dynamical systems (Billard, EPFL): cross-check

- [L] SEDS fits a motion as a time-invariant nonlinear DS (a GMM) with constraints that make it globally
  asymptotically stable at the target, so it reaches the goal from any start. LPV-DS fits more complex shapes the same
  way. Both papers are below. Catching objects in flight (Kim, Shukla, Billard 2014) used such models on a KUKA arm.
  Evaluating a fitted DS is a few matrix products per tick, so it is cheap on CPU.
- [H] It fits as the **representation of a primitive** in our library: carry, hover, insert. Today a primitive is a
  few numbers driving fixed min-jerk segments. A DS would adapt to a new start and to a target that moves mid-motion,
  such as a re-detected slot.
- Caveats:
  - Reactivity needs live state feedback. Our runs plan once, then play.
  - Multi-step tasks need DS sequencing, and the joins are exactly where our one snap lives.
  - Contact phases (grasp, seat) need force or impedance. The SO-101 offers only position and load readings.
  - "One way to fall" means a unique flow from each state. It is not a guarantee that the motion is right: a DS
    converges precisely to a wrong target when perception or calibration is off. Our measured failures were of that
    kind (a hover 8 mm off, grasp misses, release height).
- [H] Experiment: fit an LPV-DS to the V2D carry tracks, run it closed-loop in `plate_sim` and `test_in_sim` against
  the current planner over the same seeds, with start perturbations and a slot moved mid-carry. Measure success, jerk
  and time.

## 5. Other points

- **k-NN vs transformers** [L]: VINN (Pari et al. 2021) showed nearest-neighbour action retrieval on good visual
  features competes with learned policies. MCNN (Sridhar et al. 2024) mixes memory look-up with a network. I could not
  identify the exact paper Roman meant. Retrieval suits us: few demos, CPU, and a library that is already
  retrieval-like (skill files).
- **Smoothing VLA chunks** [L]: the likely candidate is Physical Intelligence's real-time chunking (2025). It found
  naive averaging (temporal ensembling) gives smooth but poor actions, and treats chunk joins as inpainting. That is
  the same lesson as section 1: fix the join, and don't only filter.
- **Kalman / online calibration** [H]: a Kalman or recursive least-squares estimator of joint offsets and backlash
  from camera-observed hand positions would catch drift between calibrations. Experiment: log camera-observed TCP vs
  forward kinematics over a session, fit offsets online, and check whether the predicted hover error falls below 2 mm.

## Reproduce

```bash
python scan_snaps.py <so101-viz>/v2d_demo
```

```bash
python fix_test.py <so101-viz>/v2d_demo base
```

```bash
python fix_test.py <so101-viz>/v2d_demo fix
```

```bash
python real_arm_tracking.py <export folder>
```

Run these in a Python environment with mujoco and numpy. The first three need `MUJOCO_GL=egl`.

## Sources

- Khansari-Zadeh & Billard, Learning Stable Nonlinear Dynamical Systems With Gaussian Mixture Models, IEEE T-RO
  2011: https://infoscience.epfl.ch/record/166322
- Figueroa & Billard, A Physically-Consistent Bayesian Non-Parametric Mixture Model for Dynamical System Learning,
  CoRL 2018: https://proceedings.mlr.press/v87/figueroa18a.html
- Kim, Shukla & Billard, Catching Objects in Flight, IEEE T-RO 30(5) 2014: https://infoscience.epfl.ch/record/198748
- Black, Galliker & Levine, Real-Time Execution of Action Chunking Flow Policies, 2025: https://arxiv.org/abs/2506.07339
- Sridhar et al., Memory-Consistent Neural Networks for Imitation Learning, 2024:
  https://www.seas.upenn.edu/~dineshj/publication/sridhar-2024-memoryconsistent/sridhar-2024-memoryconsistent.pdf
