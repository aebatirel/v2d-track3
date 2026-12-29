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

## Amendment 1 (2026-12-24, after gate 1, before any new task exists): unseen tasks
Owner: "Try an unseen task". Gate 1 used the tasks the layer was tuned on. Two tasks rather than one, because one says
little.
- **H5.** A program written and gated on the SO-101 alone runs unchanged on the UR5e at >= 18/20, with stock lib5 and
  the layer frozen as in gate 1 (`ur5e.py` sha 8c3151e448a6b041). Falsified per task by < 18/20.
- **Who builds them:** a separate agent, on the SO-101 only (brief: `unseen_task_brief.md`). It is told not to read this folder or
  `sealed/m5_tasks/`. I do not see tasks or programs until they are committed with an SO-101 gate of >= 18/20.
- **Run:** once, 20 scenes per task that the builder never used (79500-79519 and 79600-79619), UR5e and SO-101 on the
  same scenes. No layer, library or program change between the builder's commit and this run. Diagnosis comes after, and any fix
  needs new scenes.
- If the SO-101 itself scores < 18/20 on those scenes, the task is reported but does not count for or against H5.
- **Prediction:** both pass if they grip parts by their sides; a thin-edge pinch would fail, as in rack.

## Amendment 2 (2026-12-24, before any code): smooth motion on the UR5e
Asked for by the parent session, which relays the owner as saying "Add smooth motion first" (before fixing rack). The unseen-task test
(amendment 1) keeps `ur5e.py` frozen, so this goes into a subclass in a new file, `embodiments/ur5e_smooth.py`. The idea and
much of the logic are the parent's `smooth6.py` (2638adee): queued moves that overlap, looks taken while folding
away, short holds ended by the encoders. lib5 and the programs stay unchanged.

Paired scenes, stop-and-go UR5e against smooth UR5e, the 7 portable tasks, 20 scenes each, seeds 7T600-7T619, run once
after development on 7T080-7T099. Rack is run too (74600-74619, stock and changed library) and reported apart.
- **H6.** Median time per scene falls by >= 25 % (falsified below 10 %).
- **H7.** Time standing still falls by >= 50 % (falsified below 25 %).
- **H8.** Success over the 7 tasks is at most 5 points lower in total and no task is under 18/20 (else falsified).
Also reported: stops, peak commanded joint speed and acceleration, against the UR5e's own limits.
Time, still and stop definitions as the parent's (`run_trials6.py`): from the program's start to its end; still = the
pinch point slower than 1 cm/s for 0.12 s or more. Looking and planning cost no simulated time.

## Amendment 3 (2026-12-24, fixed before gate 2): the rack, and everything again on the changed layer
Changes since the smooth comparison: base at (-0.22, 0.133) instead of (-0.30, 0) (away from the wrist singularity);
orientation turned along a line instead of in its first tick; library change 2 in `lib_changed/` (the rack gap is chosen where the
hand clears the rack). Grasp check `SQUEEZE` 8 mm (since the unseen tasks). Because the base moved, all tasks are gated again.
- **H9.** Rack with the unchanged program and the changed library: >= 18/20 on the smooth UR5e.
- **H10.** The other seven tasks stay >= 18/20 each, stock lib5.
- **H11.** `bridge` >= 18/20 with the corrected grasp check, stock lib5. `ring_stacker` is run too.
- Run once, smooth UR5e: seeds 7T620-7T639; bridge 79620-79639; ring_stacker 79520-79539. Also rack 74620-74639 with the
  stock library, with the stop-and-go UR5e, and with the SO-101 (changed library). The kit's own solver setting everywhere.

## Amendment 4 (2026-12-25, before any of these tasks exists): four more unseen tasks
Owner: "More unseen tasks". Same rules as amendment 1, now for the robot frozen in gate 2.
- Two separate builders, two tasks each, on the SO-101 only, committed before any UR5e run (`unseen_task_brief_2.md`).
  One task of each pair must need more than gripping a part by its sides and setting it down.
- Robot: smooth UR5e (`ur5e.py` 9e11acf6bef99c6e, `ur5e_smooth.py` 0f5eaeea17ab054f), stock lib5, programs unchanged.
- Run once, 20 scenes per task the builders never use, SO-101 (the kit's robot) on the same scenes: builder A 79700-79719 and
  79720-79739, builder B 79740-79759 and 79760-79779.
- **H12.** At least 3 of the 4 tasks reach >= 18/20 on the UR5e. Each task is also reported pass or fail by itself. A task on which the SO-101
  itself is under 18/20 is reported but not counted.
- **Prediction:** plain side grips pass; the risk is in what the bigger hand touches or hides, as in every UR5e failure
  so far.
- The first run is the unseen score, whatever is fixed later.

## Amendment 5 (2026-12-25, before the fix is written): the held look when the hand covers part of the part
Owner: "Fix the bottle". Library change 3 (`lib_changed/`): `look_held` places a round held part by fitting a circle of the
gripped width (from the measured opening) to the points seen low on it, instead of taking the middle of those points. If they
do not fit such a circle it answers as before.
- Development: the bottle builder's development seeds 78280-78359 and the spent scenes 79720-79739.
- **H13.** Bottle on the smooth UR5e with the changed library, program unchanged: >= 18/20 on fresh scenes 79800-79819.
- **H14.** Nothing else that uses it gets worse, same library: UR5e driverstand 79820-79839 and rack 74640-74659 >= 18/20;
  SO-101 bottle 79800-79819 >= 18/20.
- Run once. The unseen score of bottle stays 15/20.
- Found during development, before the run: one bottle (78309) stood correctly and was then knocked over by the arm folding away with
  the hand on its side. The UR5e layer now rises straight up first in that pose (`_rise`). So the robot is no longer the one of
  gate 2; upright-hand tasks give identical records (12 of 12 scenes compared).
- Gate 3 (frozen at 5b18af4): bottle 20/20, driverstand 18/20, rack 19/20, SO-101 bottle 20/20, but 10 bottle and 3 rack scenes went over the
  joint speed limit (3.5 rad/s): the new rise and the swing home overlap and add up. Overlaps are now shortened to stay under
  3.0 rad/s together. H13 and H14 are tested once more on new scenes: bottle 79840-, driverstand 79860-, rack 74680-, with the
  added condition that no scene exceeds 3.14 rad/s. Both runs are reported.

## Amendment 6 (2026-12-26, before any Franka code): a third robot, the Franka Panda
Owner: "Start the Franka". Simulation, CPU, $0. Model: MuJoCo Menagerie `franka_emika_panda` with its hand (Apache-2.0).
- **Method.** `embodiments/twofinger.py`: the UR5e layer made generic (any arm with 6 or more joints and two fingers); the robot becomes a
  data file. Check: the UR5e through it gives the same records as its own layer. The Panda's base position, arm posture
  and home are chosen by a kinematic search that knows no task result (reach over the work area, tool pitched outwards,
  singular poses, joint limits, camera view).
- **Limits** (Franka's libfranka 0.9.2, `rate_limiting.h`): joints 1-4 2.175 rad/s, 5-7 2.61 rad/s; accelerations 15, 7.5, 10, 12.5,
  15, 20, 20 rad/s2. Speeds are kept; accelerations are measured and reported.
- **Library:** `lib_changed/` (changes 1-3) and unchanged programs, all 14 tasks: the eight, and the six unseen ones of the UR5e.
- **First try (the main number).** After checks without any task (kinematics, tracking, an empty look), all 14 tasks run once on
  10 scenes each: 7T700-7T709 for the eight; ring_stacker 79900-, bridge 79910-, hob 79920-, bottle 79930-, toolcaddy 79940-,
  driverstand 79950-. Nothing is debugged on a task before that.
- **H15.** At first try at least 9 of the 14 tasks reach 9/10. **H16.** After fixes to the robot layer or data only (no program,
  no library change), at least 12 of 14 reach >= 18/20 on fresh scenes (7T720-7T739; the six: 79960 onwards, listed when run).
- **Prediction.** The hand is 20 cm wide just 4.5 cm behind the fingertips (UR5e's gripper: about 15 cm of slim fingers). Tasks that reach in beside
  something tall fail: rack first (hand on its side, half of its width reaches below the plate), then toolcaddy, bottle, driverstand.

**Frozen before the first try (2026-12-26).** Data `embodiments/panda.py`, place and posture `embodiments/panda_place.json` (search:
`place.py`, results `results/panda_place_search.json`), checks `check_robot.py panda`. No task has been run on the Panda up to
here. Base beside the table's back left corner (-0.16, 0.40): the only region where all 18 sideways poses are reached (in front
of the table, 4-9 of the 18 fail: joint 6 ends at 3.75 rad). 28 of 648 top-down poses out of reach (the far right corner). Departure from the Menagerie model:
gripper spring 10 kN/m instead of 0.1 (18 N per finger at the usual squeeze; the real hand allows 70 N). One defect found by
the checks and fixed: the pull of the spare joint shook the arm on a line (16 mm lag, torques at their limit); on a
path it is now limited to 0.4 rad/s, starting and ending at zero (lag 1 mm). UR5e through the layer still gives identical records.
Command: `bash embodiments/first_try.sh panda results/panda_first`.

**Frozen before H16 (2026-12-26).** First try: 116/140, 8 of 14 tasks at >= 9/10, so **H15 fell short by one**. Changes since, robot layer and
data only (development on the first try's scenes): place search counts each side of finger A and the camera as an obstacle (base 0.00, 0.46);
a joint at its end stops and the others make up for it; slowing down only where accelerations need it; pads' contact as
the 2F-85's; grip as a force, at most 20 N per finger; pads told 2 mm short; own body removed from every look.
Known limits not fixable there: `pour` (the palm covers the cup's mouth) and `rack` (the hand hides the plate). Expected: about 10 of
14, so H16 (>= 12) will probably fail. Seeds: 7T720-7T739; the six 79960-79979. `bash embodiments/gate_panda.sh results/panda_gate`.

## Amendment 7 (2026-12-26): the four failing Franka tasks, with library changes (owner: "Fix the four tasks")
Written after development on the spent gate scenes (7T720-739, 79960-79979), before the gate. New library copy `lib_changed2/` (changes 1-3 kept); programs unchanged.
- **Change 4** `reorient`: if the arm cannot make the turn, first the elbow goes elsewhere while the hand stays, or the part is spun once in place, level. **Change 5** `move_object`:
  a turn that winds a joint to its end goes the other way round. **Change 6** `pour_plan`: grip high enough that the palm leaves 22 mm above the cup's mouth. **Change 7**: rim hook 5 mm for short pads.
  Three more robot calls in the contract, only for arms with a spare joint: `postures`, `take_posture`, `room` (added to the kit's list of allowed calls in memory).
- **Robot layer:** `reach` tries other elbow positions and avoids joint ends with an empty hand; palm covered with points, not corners only; pads with friction against twisting (0.005, kit pads 0.01).
- **Falsified:** ignoring looks at a mostly hidden part (bottle got worse: the readings were right, the bottle hung crooked); rack by hook depth 2-6 mm or grip 8-20 N.
- **Development:** pour 20/20, bottle 18/20, driverstand 17 of 19, rack 4/20.
- **H17.** On fresh scenes (7T740-759; the six 79980-79999) pour, bottle and driverstand reach >= 18/20 on the Franka; rack does not (expected about 4/20). So 13 of 14 tasks.
  **H18.** UR5e (smooth) and SO-101 with `lib_changed2` keep >= 18/20 on pour, bottle, driverstand, rack.
- Commands: `bash embodiments/gate_panda2.sh results/panda_gate2 panda`, then `... control`.

**After gate 2 (9deaa38).** Franka 12 of 14 (driverstand 16/20, rack 3/20): **H17 failed by one task**. SO-101 pour **1/20: change 6 broke it (H18 failed)**; every other control 18-20/20.
Fixes: change 6 now asks for free height only where the cup pours out, between the fingers (Franka 4 mm, SO-101 34, UR5e 50; it had counted the SO-101's jaw beside the cup); change 4 also moves the elbow
or spins the part if the wrist would end near the table (the Franka's wrist lay on the table while the driver was let down). Falsified: removing the robot from the picture hides the blade; three pictures instead of one.
Development: driverstand 11/11 including the 8 former misses, bottle 19/20, pour 20/20, SO-101 pour 20/20, rack 4/20.
**Gate 3**, once: H17 and H18 as before, seeds 7T760-779, the six unseen tasks 70900-70919. `bash embodiments/gate_panda3.sh results/panda_gate3 panda`, then `... control`.

## Amendment 8 (2026-12-26): a new plate grip for the rack (owner: "Build a new plate grip")
- **Idea (hypothesis).** The rim pinch only has to lean the plate against the outside of the rack's near wall. Then the hand lets go, looks from home, and grips the flat brim through its thickness from above, one finger on
  each face, and lowers the plate into the gap with the hand upright. Flat on flat needs almost no friction, and the hand is above the rack, not on its side in front of the camera.
- **Change 8** (`lib_changed3/`, a copy of `lib_changed2/`), inside `place_in_gap`, only for short pads (half height < 1 cm); the program is unchanged; UR5e and SO-101 keep their grip.
- **Development** on spent rack scenes (74720-74779). Falsified if the plate slips in the second grip (more than 2 mm) or cannot be leaned in at least 18 of 20 scenes.
- **H19.** Franka rack >= 18/20 on 20 fresh scenes (74780-74799), once. **H20.** Rack on UR5e and SO-101 with `lib_changed3` >= 18/20 on the same scenes. The Franka's other tasks: five that share the changed file, 10 scenes each, >= 9/10.
- The simulated plate cannot bend or break; forces on it are reported.

**Frozen before the gate.** What changed on the way: rim hook 3.5 mm (5 mm lost the plate in half of the scenes; 10 N instead of 20 leaned it as well), lean 20 deg; back right out before folding home (the hand had knocked the leaning plate
over); the second grip from the top or an upper side, up to 20 deg more upright than the plate, wherever the wide hand is clear; six places for the first turn; up to three tries of the first grip.
Mistake: one comparison read the plate before the queued moves had run ("16 of 16" while most fell later); redone. Development: about 50 of 52 scenes (8 failing scenes re-run after the last change, then 18 of 20 on a mix).
`bash embodiments/gate_rack.sh results/panda_rack`: rack 74780-74799 on the three robots, pour 70780-, mug 73780-, bottle, driverstand, toolcaddy 70920-, then the forces on the same rack scenes.

## Amendment 9 (2026-12-26): a gentle grip for dishes (owner: "Add gentle grip force")
- **Measured first** (rack, `plate_force.py`): the steady 20 N is the cap of the grip; 33-65 N for up to 0.6 s when the plate is pressed onto the table and the rack; up to 82 N for 0.01-0.07 s around the lowering. With the cap at 4, 7, 10 N: 12/12 each.
- **Change 9** (`lib_changed4/`): one more robot call, `grip_limit(newton)` (a Franka hand is told a force); `pick_for` holds plates and cups with GENTLE_N, other parts as before, `force=` overrides it; the leaning plate is set down until contact is felt and is not pushed.
  Only for robots with that call (the Franka). The simulated parts still cannot break: the aim is a lower force, not proof that a real plate survives.
- **H21.** On fresh scenes the Franka keeps rack >= 18/20, and pour and mug >= 18/20, with the steady finger force on the plate <= 8 N in every successful scene and its peak <= 30 N in at least 18 of 20.

**Frozen before the gate.** GENTLE_N 6 N. With it the plate slips less on the way, so the hand turns further (slip allowance 8 deg instead of 12), the plate is set down 12 mm closer and gives way against the wall; the hand rises before folding home after a drop.
Development 74720-74759: 38/40; pour 18/18, mug 19/20 (stopped by a time limit at 38 of 40). Raw peaks over 30 N remain in some scenes, 10 ms long: the simulator's contact flickers while the plate slides into the gap. So the 50 ms average is reported next to the raw peak;
**H21 is judged on the raw peak as written.** `bash embodiments/gate_gentle.sh results/gentle`: rack 74800-819, pour 70800-819, mug 73800-819, the others 7T800-809 and 70930-939.

**First gentle gate (920ebdf): H21 failed**, rack 16/20 (pour 20/20, mug 19/20, all others and the controls 9-10/10). Forces: 6 N steady, raw peak <= 30 N in 17 of 20 scenes. All four misses were called `dropped`, but the plate was already leaning in the right place.
Fixes, rack only: look for the plate after a slip before giving up; carry it clear of the wall, then approach the wall slowly until 3 N are felt (new robot call `push_until`); fingers open wider when the hand is not in line with the brim.
Falsified: a push at the plate's foot to stand it up steeper (31.8 -> 28.7, 32.5 -> 32.6 deg). A position-driven push into the wall was tried and removed (about 100 N on the plate).
Development: 58/60 (74720-74759, 74800-74819); raw peaks over 30 N in 8 of 60. **Second gate**, H21 as before for the rack: `bash embodiments/gate_gentle2.sh results/gentle2`, seeds 74820-74839, once.

**Second gentle gate (0d9e85b):** rack 18/20, steady 6-7 N, raw peak over 30 N in 2 of 20: H21 holds. Open: the hand pushed the rack or the plates in it with 97 and 384 N in the two misses.

## Amendment 10 (2026-12-26): stop on contact (owner: "Stop on contact")
- **Change 10** (`lib_changed5/`): in the second grip the hand goes in by a felt move that stops at a few N in any direction, backs out the way it came, and tries the next best angle; after a miss it backs out before folding home.
- **H22.** On 20 fresh rack scenes (74840-74859), once: success >= 18/20, and the robot's push on the rack or the standing plates (`plate_force.py`, raw 10 ms peak) <= 40 N in at least 19 of 20 and never over 100 N.
- **Frozen before the gate.** Only rack code differs from `lib_changed4/`. Also changed: the gap is chosen together with the grip's angle, the hand may be up to 30 deg more upright than the plate, the way in is felt to its end (5 N, 2 cm/s) and is taken back at once by the last 0.09 s.
  Development 53/54 (74720-737, 74800-817, 74820-837); one of these scenes over 40 N on the rack (69 N). `bash embodiments/gate_contact.sh results/contact`.

**Contact gate (583e058): H22 holds.** Rack 19/20, hardest push 22 N.

## Amendment 11 (2026-12-27): stop on contact in every task (owner: "Add it to all tasks")
- **Measured first** (`push_force.py`: net contact force on the robot and what it holds; spent scenes, 6 per task, `lib_changed5/`): bottle, bridge, lid, mug, pour, rack, ring_stacker, sorter, tower stay under 28 N. Worst peaks: driverstand 690 N (wrist, link 6, on the
  table), slot 219 N (fingertip on the table after letting go), drawer 86, toolcaddy 74, hob 55 N.
- **Method: a reflex in the robot layer**, under every move, no program or library change: the external joint torques (a Franka measures them; here the simulator's, noise-free) give the force at the hand; above YIELD_N the arm's command gives way in the joints until it is back at the limit, and
  returns when the contact ends. It is a yield, not an abort: programs go on. Franka only.
- **H23.** Once, on fresh scenes, all 14 tasks x 20 (rack 74860-, the other kit tasks 7T860-, the six 70960-; driverstand too): (a) no task loses its bar: the 13 at >= 18/20 stay there; (b) the 50 ms average push stays <= 40 N in at least 95 % of the scenes and never exceeds 100 N.
- **Frozen before the gate.** YIELD_N 15 N; while the fingers squeeze something, 1.5 times the grip's force if that is more (with a flat 15 N the arm gave way to its own grip on the stove's knob: hob 1/6). The arm gives way in the joints and, with nothing held, the path waits meanwhile.
  Falsified on the way: a cap on how fast it gives way (bounces longer: 143 -> 420 N) and a slower return (no effect). `push_force.py` now counts only the robot's own body, not the weight of what it holds.
  Development: 192/196 before the last change, then 31/32 on the scenes it touches; worst 50 ms push 70 N (driverstand: the wrist on the table; was 686).
- `bash embodiments/gate_yield.sh results/yield 15` (this decides H23), then the same scenes without the reflex: `... results/yield_off 0`.

**Reflex gate (e24eaca): H23 holds.** 276/280, worst 50 ms push 54 N; without the reflex 277/280 and 254 N.

## Amendment 12 (2026-12-27): realistic force noise (owner: "Test with sensor noise")
- **Sources.** Franka's own external-torque estimate against an independent sensor: RMSE 0.54 Nm per joint in free motion, 0.57 Nm in contact (LETS, arXiv 2610.14889, Table II; 0.71 Nm on another set). Data sheet (Panda): torque noise < 0.055 Nm RMS, relative torque accuracy 0.15 Nm,
  force accuracy 0.8 N. The estimate is low-pass filtered (arXiv 2211.11076 models it as first order); its time constant was not found.
- **Model, level 1**, on the external torque of every joint: a constant error per scene (0.35 Nm), a slow wander (0.35 Nm, 0.5 s), 0.2 Nm against the direction of motion, white noise 0.055 Nm: 0.53 Nm RMS together. **Assumed, not sourced:** how the 0.54 Nm splits up; filter 20 ms; delay 10 ms. Level 2 and 4: all errors times 2 and 4.
  **Everything that uses force gets it** (the reflex, the compliant descent, the felt moves), all computed from these joint torques instead of the exact wrist signal. Camera noise is as in all earlier runs.
- **H24.** Level 1, once, fresh scenes (7T880-899, 70980-999; all 14 tasks x 20): (a) at least 13 of 14 tasks at >= 18/20; (b) 50 ms push <= 40 N in >= 95 % of the scenes, never over 100 N. Levels 2 and 4 are run on the same scenes to see where it breaks; no prediction, and nothing is tuned on them.
- **Development (spent scenes only), before the freeze.** The unchanged reflex layer at level 1: 78/84, but rack 1/6: its 5 N stop fired on the error itself. Changes, all in the robot layer (`twofinger.py`), libraries and programs untouched:
  1. `push_until` stops on a *change* of more than its limit against about 0.3 s earlier, or on 4 times the limit in all. Rack 74720-739: 17/20 with noise, 20/20 without.
  2. After the reflex has fired, the path runs 4 times slower for 0.6 s, because the delayed signal lets each renewed touch hit harder. Worst 50 ms push hob 150 -> 35 N, driverstand 193 -> 154 N; longer and slower (1.0 s, 7 times) was worse.
  3. Falsified: a lower reflex gain (0.2, 0.4 instead of 0.8) is no better.
- After the changes, level 1: 110/112 (14 tasks x 8), worst 50 ms push 104 N (driverstand; one 10 ms peak of 488 N, the wrist on the table, a seen weak spot); level 0: 55/56, worst 33 N. So (b)'s "never over 100 N" is at risk and stays as written.
- **Gate (12598d8): H24 holds.** Level 1: 274/280, 14 of 14 tasks >= 18/20; push <= 40 N in 96.8 %, worst 53 N. Level 0: 274/280. Level 2: 245/280, rack 0/20. Level 4: 164/280.

## Amendment 13 (2026-12-28): the rack at twice the noise (owner: "Toughen the rack")
- **Cause, measured on spent scenes.** With no noise the hand goes the 52 mm in freely; at 2x it "feels" a touch after 0.3-16 mm at every one of its four tries, touching nothing. With the stop off, 18 of 20 succeed at 2x, but a real touch then goes unnoticed (true peaks 15, 60, 75 N in 3 of 20).
  Free motion at 2x: change of the felt force over 0.3 s, highest per approach 7 N (median), up to 27; over 80 ms 4.5 N, up to 17. A real touch rises by about 6 N per mm. The limit is 5 N, so no single limit separates them everywhere.
- **Sources.** Limits that adapt to the model error are the usual answer (survey: Haddadin, De Luca, Albu-Schaeffer 2017); the Lund work uses the fast part of the signal (10-100 Hz). No source was found for confirming a touch by backing off and pressing again: **hypothesis**.
- **Changes (all in `twofinger.py`; libraries and programs unchanged), from spent scenes 74720-739, 74840-859:**
  1. A felt touch is judged by the change over 80 ms. A jump of more than 10 N within two ticks is a touch at once. Any other suspicion is checked: back 3 mm, average, forward to 1 mm past the spot, average, until the difference is clearly small (go on, with a higher limit, at most 15 N) or clearly large (touch).
     First version falsified: it dismissed short real knocks and went in too fast during the check (peaks up to 153 N). Measuring the noise while standing still before going in: no effect, removed.
  2. The felt force is zeroed in free air (0.2-2.0 s of every scene) and the spread left there, per joint, gives the "doubt" of the hand force in each posture.
  3. The reflex starts at max(15 N, 4 x doubt), at most 30 N; the "standing" limit of the compliant descent at max(6 N, 2.5 x doubt), at most 15 N. Before, noise fired the reflex: slow retreats (11 s instead of 4), missed grips, once a plate shaken out of the grip.
- Development after the changes: rack 36/40 at 2x, 37/40 at 1x, 39/40 at 0, worst 50 ms push 35 N; the other 13 tasks 65/65 at 1x, 62/65 at 2x (hob once 148 N at 2x).
- **H25**, once, fresh scenes: rack 74900-939 at 0, 1 and 2: (a) >= 36/40 at each, (b) worst 50 ms push <= 40 N at each; (c) all 14 tasks at level 1 (7T900-919; six unseen tasks 70600-619): at least 13 of 14 at >= 18/20. At 2x, 36/40 in development is right at the bar, so (a) may well fail.
  For comparison, no prediction: the 14 tasks at 2x on the same scenes; rack at 2x with the previous code (3d05d5b) and with the touch stop off. **Limit known now:** zeroing helps because the noise model has a constant part; that share is assumed.
- **Gate (109d823): H25 (a) and (b) hold** (rack 39, 38, 38 of 40 at 0, 1, 2; worst push 24 N), **(c) fails**: 12 of 14 tasks at >= 18/20 (lid 17, toolcaddy 17); previous code on the same scenes also 12 of 14, same six failing scenes. Rack at 2x with the previous code 0/40; with the stop off 39/40.

## Amendment 14 (2026-12-28): lid and toolcaddy (owner: "Fix lid and toolcaddy")
- **Causes, traced on spent scenes** (`seen_true.py`; 71916-918, 70601-610, 70974-990):
  - *Lid:* the scene's camera calibration error is 6-9 mm there (drawn at random per scene, by the kit's design). The fingers pull the lid to the hand's middle, the pot is still aimed at where the camera sees it: the error along the closing direction ends up between lid and pot. First guess (the arm hides the lid at the second look) was wrong.
  - *Toolcaddy, three separate ones:* (1) gripping the tin, the hand's wide palm comes down on the caddy beside it (the planner checks only the jaws); (2) letting go of the caddy, its handle bar still rests on a ledge of a fingertip (groove in the pad) and goes along; (3) opening in the narrow compartment, the fingers press on both walls and lift the caddy.
- **Sources for the camera correction:** the robot's own base as the calibration object (arXiv 2311.01335: 0.93 mm, 0.265 deg), its meshes registered to the depth picture (Hydra, arXiv 2504.20584).
- **Changes.** Robot layer (`twofinger.py`): (a) `SelfCal`: at the first look, a small turn and shift of the camera that bring the seen points of the robot onto its meshes and the table onto z = 0. Table error over 80 spent pictures: median 1.1 mm (2-3.5 before), worst 2.8 (10.4 before).
  (b) `open` sinks up to 4 mm while letting go and comes up again; it stops where 5 N is felt. (c) jaws that are blocked while opening ease back 3 mm. (d) `relax` takes the reflex's give-way into the command instead of adding it twice.
  Library `lib_changed6/`, **change 11**: `pick_for` costs a grasp more the deeper the whole hand would go into what stands next to the part. Programs unchanged.
- Development: lid 40/40, toolcaddy 79/80; all 14 at 1x 181/182, at 2x 136/140. A 2 mm sink was too little; a sink without a force stop pushed up to 126 N. The hob's `hob_moved` without noise comes from an instant, unfiltered force signal: with the sensor's filter and almost no noise 20/20.
  Left alone: slot at 2x 35/40, the same without these changes.
- **H26**, once, fresh scenes, noise 1x: (a) lid (71940-979) and toolcaddy (70620-659) >= 38/40 each; (b) all 14 tasks (7T940-959, 70620-639) at >= 18/20; (c) worst 50 ms push <= 60 N, <= 40 N in >= 95 %. For comparison: the previous code (67a272c) on the same scenes; all 14 at 2x; controls lid and toolcaddy 10 each on the UR5e and the SO-101.
- **Addition, written after seeing the gate at 1x** (lid 40/40, but the previous code 40/40 too: none of those scenes had a large camera error): lid and toolcaddy, 100 more fresh scenes each (seeds 78000-78099), noise 1x, both versions. Reported apart from the gate.
- **Second addition:** a stress test: the 38 lid scenes among seeds 79000-79599 whose drawn camera error on the table is >= 6 mm (`hard_camera.py`), noise 1x, both versions.
- **Gate (9bb0bdd): H26 (a) holds** (lid 40/40, toolcaddy 40/40), **(b) fails** (driverstand 16/20, the other 13 >= 19/20), **(c) fails** (worst 142 N, driverstand; <= 40 N in 96.9 %). Previous code: 309/320, driverstand 17/20, 154 N. Additions: toolcaddy 99/100 (before 91), lid 100/100 (100), lid with a large camera error 37/38 (33). Controls 39/40.

## Amendment 15 (2026-12-28): driverstand (owner: "Fix the driverstand")
- **Cause, measured on spent scenes** (70620-639): in the 16 that work the hand and wrist are 86-96 mm above the table before the driver is let down, in the 4 that fail 10 mm or less, and the way down needs 53 mm: the wrist lies down on the table. Another elbow, 0.44 rad away, would end 88-96 mm high in all four.
  The library looks for such an elbow (change 4), but its planning IK pulls the arm to its usual posture at every step, so all ~50 elbows tried ended in one and the same path (5 mm). My first guess (the arm leaves the planned path at a fork) was wrong: the plan itself ended low.
- **Change 12** (`lib_changed7/`, `reorient`; robot layer `plan_turn`, `play_turn`): when a turn would end with less than 70 mm under the wrist, plan it backwards: arm positions for the last pose with the wrist high, each traced back to the first pose without the pull; elbow there first, then the planned joint path is driven as it is. Else as before. Program unchanged.
- Development: driverstand 98/100 (worst 50 ms push 34 N), bottle 40/40, rack 20/20, pour 20/20. The two misses: the hand hides the blade from the camera, so the last centring is blind. Left alone.
- **H27**, once, fresh scenes, noise 1x: (a) driverstand >= 38/40 (70660-699); (b) all 14 tasks (7T960-979, 70660-679) >= 18/20; (c) worst 50 ms push <= 60 N, <= 40 N in >= 95 %. For comparison: driverstand 78200-259 as well, with the new and the previous code (3bcbe79), and at 2x.
- **Gate 1 (90b3fe9): H27 (a) fails by one** (driverstand 37/40), **(b) fails** (bridge 17/20 too), **(c) holds** (worst 46 N; <= 40 N in 98.3 %). On 100 driverstand scenes 96 (previous code 94), scenes over 100 N: 0 (previous 5). At 2x 95/100.
  One of the three misses is no robot run at all: the task's scene generator stops on its own assertion (70661), with any code.

## Amendment 16 (2026-12-28): after gate 1
- **Bridge was broken by change 11** (last amendment): on 60 scenes 55 with it, 60 without. To keep the hand clear the plank is gripped 20 deg askew; the jaws square it up, and it is laid 20 deg off. **Change 13** (`lib_changed8/`): that turn counts as done. 60/60.
- **Driverstand, the other misses:** the hand hides the blade, so the last centring is blind; the blade is then 1-3 mm off, which would still fit. But in the compliant descent the arm gives way sideways from 0.8 N, and with realistic noise it drifts up to 4 mm in free air. Now not below 1.5 x doubt (robot layer; the same rule as in amendment 13, overlooked there).
  And the search after a jam only went one way; now also square to it, if the first fails (`SEARCH_2D`, Franka).
- Development: driverstand 79/79 valid scenes, bridge 60/60, slot 39/40 at 1x (37 before), 35/40 at 2x (35); all 14 180/182.
- **H28**, once, fresh scenes (7T980-999; the six unseen tasks 78500-519; driverstand and bridge 78500-539), noise 1x: (a) driverstand and bridge >= 38/40 each; (b) all 14 >= 18/20; (c) as H27 (c). A scene the task's own generator refuses is left out and named. For comparison all 14 with the code of 67a272c (before the last two requests), and at 2x.
- **Gate 2 (7d4ff45): H28 holds in full.** 319/320; driverstand 40/40, bridge 40/40, all tasks >= 19/20; worst push 53 N, <= 40 N in 99 %. At 2x 319/320, 54 N. Code of 67a272c on the same scenes 303/320, driverstand 33/40, 153 N. Controls 38/40, the UR5e's two misses the same without the changes.

## Amendment 17 (2026-12-29): the arm presses against itself (owner: "Fix the self-contact")
- **Measured** (`self_touch.py`, `self_room.py`): only in the mug task, link 1 on link 5, 3 of 10 scenes, up to 630 N. The basket is 27 cm from the arm's base, the elbow is folded to -3.0 of -3.07 rad. 0.05-0.1 rad less leaves 7-19 mm: the spare joint can give that.
  The arm's inverse kinematics did not know its own links; `reach` called such poses reachable.
- **Sources:** the usual form is a velocity damper, an inequality on the distance of the nearest pair inside the inverse kinematics (tutorial arXiv 2207.01794; the original, Faverjon and Tournassoud 1987, was not found online).
- **Change (robot layer, Franka only, `SELF_FREE` 10 mm):** in every step of the inverse kinematics the nearest pair of own links may not come nearer than 10 mm, and slows down from 20 mm on; `reach` answers no if less than 7 mm remain. `push_force.py` now reports contacts between own links and their smallest distance.
  Joint-to-joint moves (`move_joints`) are not checked on the way, only measured.
- Development: mug 20 scenes, no contact; all 14 tasks 167/168 as before, nearest 7.9 mm (mug), 20 mm or more elsewhere.
- **H29**, once, fresh scenes (7T320-339, the six 78720-739; mug also 73340-379), noise 1x: (a) no contact between own links in any scene, and never nearer than 5 mm; (b) mug >= 57/60; every task >= 18/20; (c) push as H27 (c). For comparison: mug, the 60 scenes, with the code of 6857cec5.
- **Gate 1 (a4ccaf01): H29 (a) fails** (1 of 60 mug scenes, 418 N; without the rule 17 of 60, 467 N), **(b) holds** (60/60, all tasks >= 19/20), **(c) fails** (hob 78721, 84 N: the pan is misgripped, the same without the rule). I froze although the v7.1 bench had already shown one contact (461 N); I had not read that line first.

## Amendment 18 (2026-12-29): after gate 1
- **Causes, traced:** (1) with a joint at its end too there are more rules than joints, and the solver gave up the links' room: now joint ends first, then own links, then the hand's place. (2) The solver can jump 1-2 rad between two ticks to another shape of the arm; each end is free, the way between is not, and the slowing-down put a curve through it: now the way is checked and driven step by step.
  (3) Joint moves were not checked: now they are, and go round by a less folded arm. (4) The reflex, fooled by noise, gave way by up to 0.2 rad into the own links: now only as far as there is room.
- **Falsified:** planning such a path again from another elbow (found one in 1 of 64); removed.
- `self_stress.py`: random paths 24-45 cm from the base, no task, commands only. Without the rule 59 of 300 straight paths and 37 of 300 joint moves touch; with it 0 of 600 and 0 of 600, nearest 4.8 mm. The hand misses its line about as often as before (124 of 600 against 54 of 300): most of these paths cannot be driven at all.
- Development: mug 60/60, 59/60, 58/60 at 1x, 2x, 4x, no contact; all tasks 251/252 (one scene its generator refuses).
- **H30**, once, fresh scenes (mug 73380-439, the other seven 7T340-359, the six 78740-759): (a) at 1x and, for the mug, at 2x: no contact between own links, never nearer than 3 mm; (b) mug >= 57/60, every task >= 18/20; (c) worst 50 ms push <= 60 N, <= 40 N in >= 95 %. A scene the task's generator refuses is left out and named. For comparison: the mug's 60 scenes with the rule off.
- **Gate 2 (774e2711): H30 (a) holds** (0 of 320 at 1x, 0 of 60 at 2x; nearest 7.0 and 5.0 mm; rule off 18 of 60, 448 N), **(b) holds** (mug 59/60, all 316/320, each >= 19/20), **(c) fails** (slot 72348, 96 N on the table after letting go; identical without the rule and with 6857cec5; <= 40 N in 98.4 %).

## Amendment 19 (2026-12-29): the slot's push on the table (owner: "Fix the slot push")
- **Cause, traced** (slot 72348): not the letting go but the way home after it. `home` is a move straight in the joints; from an unusual elbow the hand swings 75 mm down on the way, clips the board (42 N) and hits the table (382 N for 10 ms). Such moves are blind: nobody looked how low the hand comes.
- **How common** (`dips.py`, all 14 tasks x 10 scenes): 22 of 814 joint moves dip more than 10 mm, 20 of them higher than 10 cm above the table; low ones: this slot scene and one pour move (16 mm). In `self_stress.py` (random places, no task) 21 of 300 joint moves put the hand into the table.
- **Change (robot layer, Franka, `DIP_LOW` 0.10 m):** a joint move that takes the hand more than 10 mm below its lower end, and below 10 cm, goes round: straight up first; up, across and down; or by an arm less folded. The same search now serves the self-contact rule. If none is found: straight as before, logged (`no_way_round`).
- Development: slot 72348 382 -> 23 N, and the board stays straight (9 s saved); random moves 1 of 600 into the table; all 14 tasks 112/112.
- **Limit known now:** the rule knows the table, not the things on it; it avoids them only by not going lower than the move's ends.
- **H31**, once, fresh scenes (7T360-379, the six 78760-779, slot also 72380-419), noise 1x: (a) worst 50 ms push <= 60 N in every task, <= 40 N in >= 95 %; (b) slot >= 57/60, every task >= 18/20; (c) no contact between own links. A scene the task's generator refuses is left out and named. For comparison: the slot's 60 scenes with the rule off.
- **Addition after the gate:** in the slot's 60 gate scenes the fault did not occur with the rule off either. 300 more fresh scenes (72500-72799) searched with the rule off (`dips.py`): one low swing, 72688. It and 72348 are run both ways.
- **Gate (d5c998d7): H31 holds in full** (319/320, slot 60/60, worst 41 N, no self-contact), but the slot's 60 scenes with the rule off are as good: the fault did not occur in them.

## Amendment 20 (2026-12-29): a second push in the slot task
- The search above found 72688: with either code the board is dropped and a finger pushes on the standing board, 449 N for 10 ms, 90 N over 50 ms. **Cause:** over the slot a joint is at its end; the solver returns arm positions up to 45 cm off the line, and they were driven, the board in the jaws.
- **Change (robot layer, Franka):** a step of a path is not taken if it leaves the hand farther from its line than standing still; if a line cannot be driven to 3 mm, another elbow is tried for all of it first (`path_again`). Also in the compliant descent.
- Development: 72688 succeeds, 38 N; the 300 searched scenes 300/300, worst 38 N; ten scenes of each of the 14 tasks run exactly as at gate H31 (140 of 140 the same outcome and force).
- **H32**, once, slot, 300 fresh scenes (79600-79899), noise 1x, against the code before amendment 19 (774e2711) on the same scenes: (a) success >= 294/300 and not lower than before; (b) no scene over 60 N (50 ms), fewer scenes over 40 N than before, or none in both.
- **Gate (a99e63ff): H32 (a) fails by one scene** (298/300, the old code 299/300), **(b) holds** (worst 41 N against 187 N; over 40 N 1 scene against 5). The one scene lost, 79891, is lost by the detour of amendment 19, traced: it arrives sideways at the height of the board's upper edge (44 mm, board 46 mm) and knocks the board askew. The old code succeeded there while pushing with 187 N.
- Hypothesis, not built: let the detour also end from above. Falsified if 79891 still loses the board, or if 72348 or 72688 push over 60 N again.

## Amendment 21 (2026-12-29): the detour knocks a board (owner: "Fix the detour")
- **Evidence** (`sweeps.py`, sideways way of a hand point below 10 cm from its places at both ends): 95 mm in 79891. Random joint moves (`self_stress.py`): 42 of 43 detours over 20 mm. Up, across, down is the usual practice (MoveIt's approach and retreat).
- **Falsified on the way:** the up-and-down curve as it was, taken first (good in the three slot scenes, but 38 of 43 random detours still over 20 mm); unfolding the arm while crossing; lifting the sagging part of the line point by point (the arm would have to change its shape halfway).
- **Change (robot layer, Franka, `OVER` 0.020 m; only where a detour is taken):** three pieces with a stop between them: straight up until clear of 10 cm, across, straight down. Across is straight in the joints if the hand stays above 10 cm, else searched (RRT-Connect, Kuffner and LaValle 2000; fixed random numbers, under 0.2 s; not with a part in the hand). If that fails: the detour that goes least sideways.
- Development: 79891 succeeds (24 N), 72348 and 72688 stay good; 38 random detours, median 0 mm, 3 over 20 mm; 70 of 70 runs over all tasks identical to gate H31.
- **Slip:** arguments swapped in one development run: scenes 705-840 (rack, pour, lid, slot; 264 runs, 262 good) lie outside the agreed 70000-79999. None is a reserved seed. The tools now refuse such seeds. It showed that pour takes a detour in 7 of 23 scenes.
- **H33**, once, noise 1x, fresh scenes: slot and pour 75400-75699, all 14 tasks 7T380-389 / 78780-789; random moves with seeds 21-24. (a) slot and pour >= 294/300 each, and no scene with a detour lost that a99e63ff solves (run on those scenes only: elsewhere the code is the same); (b) no push over 60 N (50 ms), no contact between own links; (c) at most 5 % of the detours over 20 mm sideways in the tasks, 15 % in the random moves; (d) every task >= 9/10.
- **Gate (d369f459): H33 (a), (c), (d) hold, (b) fails.** Pour 299/300, slot 296/300; on the 60 of these scenes with a detour both codes solve the same 59. 0 of 64 detours over 20 mm in the tasks, 4 of 89 in the random moves. All 14 tasks 140/140; no contact between own links. **(b):** pour 75644, 134 N: the wrist (link 6) on the table while turning the cup; the old code does the same there (113 N).
