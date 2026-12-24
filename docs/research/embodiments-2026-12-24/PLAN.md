# Other robots: does the action library carry over? (plan, 2026-12-24, fixed before any robot code)

Owner's request: "in another sesh you can start working on other embodiements as well". Simulation on CPU only, $0.
First robot: a UR5e (6 joints) with a Robotiq 2F-85 (two fingers that both move). Tags: [M] measured, [H] hypothesis,
[L] literature (search summaries read, papers not read in full unless said).

## Hypotheses and what would falsify them
- **H1 (main).** The reference programs `programs5/*.py` run **unchanged** on the UR5e and reach >= 18/20 on each
  development task tried. Falsified per task: a program edit, or < 18/20 on the gate seeds -> "not portable", with why.
- **H2.** `lib5/__init__.py` itself needs no code change, only robot constants set from outside (a "profile").
  Falsified by any task that passes only with a changed library function; each change is recorded.
- **H3 (control).** The SO-101 through the same new path gives the same trials as the stock harness (same seeds: same
  outcome and metrics). Falsified by any difference.
- **H4.** What fails on the UR5e fails from the gripper's shape (thicker fingers, wider pads), not from the arm's
  reach. Falsified if `unreachable` is the most common label.

## Set-up
- Same scenes, camera, calibration error, scoring and time limit (60 s) as the SO-101 gates. Only the robot is
  swapped (the kit's `base_spec` and `start_sim` are replaced in memory; the kit is not edited).
- The library's origin is a *work frame*. The SO-101's base axis is at that origin; the UR5e's base stands behind it at
  x = -0.40 m, because the scenes lie 12-30 cm from the origin, too close to a UR5e base. This is a choice, and a
  favourable one: a badly placed base is not tested.
- Models: MuJoCo Menagerie feadf76d, `universal_robots_ur5e` (BSD-3-Clause) and `robotiq_2f85` (BSD-2-Clause; licence
  files read). Downloaded by `robot_descriptions`, not copied into git.
- Idealised, as a real UR controller does it: gravity compensation and velocity feedforward. Menagerie's servo alone
  lags by kd/kp = 0.2 s.

## Tasks, seeds, metrics
Eight development tasks; one simple task first (mug, tower), then all. T = pour 0, lid 1, slot 2, mug 3, rack 4,
tower 5, drawer 6, sorter 7.
- Calibration (free to look at and iterate on): 7T000-7T099.
- Gate: 7T500-7T519, 20 scenes, run once per frozen layer. If a fix follows a gate, the next gate uses the next block
  (7T520-...); every try is kept and reported.
- The seeds in `run_vlm.py` are not used.
- Metrics: successes with Wilson 95 % interval, failure labels, each task's own metrics, simulated time.
- Caution: with n = 20, 18/20 has the interval 0.70-0.97. The threshold is the project's gate, not proof of 90 %.

## Prior work [L]
- Mirage (arXiv 2402.19249): policies moved between a Franka and a UR5 with a 2F-85, zero-shot, small loss reported;
  it also had to handle a 90 deg difference in the gripper frame. Shadow (2503.00774) reports better results.
- RealDexUMI (2606.06033): policies output hand-frame motion, each arm does its own IK; same checkpoints on three arms.
  KITE (2606.22113): splits robot-agnostic interaction from a robot-specific kinematic decoder.
- MoveIt Grasps: robot specifics live in a per-robot file of gripper geometry, not in the grasp code. CRAFTSMAN /
  ADAMANT (2209.06888): robot-independent task descriptions.
- Common pattern: the hand's pose is the interface and the robot below it is data plus a controller. Our `Robot` calls
  have that shape, but the TCP is defined on the SO-101's *fixed* jaw, which a two-finger gripper does not have.
- Found no prior library of code skills tested unmodified across grippers; the search was short, so this is weak.

## Steps
1. `CONTRACT.md`: the robot calls with units and guarantees. 2. `AUDIT.md`: SO-101 assumptions with file and line.
3. `embodiments/`: harness with `--robot so101|ur5e`, the UR5e layer (its core plays timed joint or tool paths that may
start and end moving, for library v6). 4. Calibrate, freeze, gate. 5. `results/README.md`.
