# Results: the action library on a UR5e with a Robotiq 2F-85 (simulation, 2026-12-24)

**Seven of the eight reference programs run unchanged on the UR5e, with the library unchanged, 20/20 each. The
eighth, rack, is not portable: 4/20, and 16/20 after one library fix (the bar is 18/20).**

Gate 1: seeds 7T500-7T519, never used before, run once. Layer frozen at d29e127 (`embodiments/ur5e.py` sha
8c3151e448a6b041), lib5 sha d64998767d8fd5b9. Command: `bash embodiments/gate.sh 500 results/gate1`, then
`python3 embodiments/table.py results/gate1`. This container (4 CPU cores), $0, no model calls. All numbers [M].

| task | UR5e | failures | sim s | SO-101, same scenes | failures | sim s |
|---|---|---|---|---|---|---|
| mug | 20/20 [0.84, 1.00] | | 14.7 | 20/20 [0.84, 1.00] | | 14.7 |
| tower | 20/20 [0.84, 1.00] | | 25.1 | 19/20 [0.76, 0.99] | grasp_miss 1 | 25.0 |
| lid | 20/20 [0.84, 1.00] | | 25.6 | 20/20 [0.84, 1.00] | | 25.7 |
| slot | 20/20 [0.84, 1.00] | | 20.5 | 20/20 [0.84, 1.00] | | 20.4 |
| pour | 20/20 [0.84, 1.00] | | 21.1 | 20/20 [0.84, 1.00] | | 21.1 |
| drawer | 20/20 [0.84, 1.00] | | 35.5 | 19/20 [0.76, 0.99] | cabinet_moved 1 | 38.4 |
| sorter | 20/20 [0.84, 1.00] | | 29.3 | 20/20 [0.84, 1.00] | | 29.2 |
| **rack** | **4/20** [0.08, 0.42] | dropped 9, not_in_slot 7 | 23.7 | 20/20 [0.84, 1.00] | | 22.6 |
| rack, library change 1 | 16/20 [0.58, 0.92] | not_in_slot 2, dropped 1, shared_slot 1 | 26.6 | 20/20 [0.84, 1.00] | | 22.6 |

Brackets: Wilson 95 %. 20/20 only says the true rate is probably above 0.84. The one-scene differences between the
robots on tower and drawer mean nothing at n = 20.

## Hypotheses
- **H1** (programs unchanged, >= 18/20): holds on 7 tasks; **falsified on rack**.
- **H2** (lib5 needs no code change): holds on the same 7; **falsified on rack**.
- **H3** (the control is unchanged): holds. 40/40 SO-101 trials (5 per task) have identical records, event log
  included, in the parent's runner and in this one.
- **H4** (failures come from the gripper, not from reach): not falsified. `unreachable` never occurred. Rack's causes
  are the arm's bulk in the camera view and the hold on a thin brim.

## Why rack fails
1. *Library assumption.* `GapPlace.insert` (lib5:2029) takes its "rack without the plate" picture while the hand stands
   over the table. The UR5e hides part of the rack in it; that part later passes for the held plate and corrupts the
   lean and height corrections. Change 1 (6 lines, `lib_changed/`) adds the last look from home.
2. *Grip, open.* In all four remaining failures the plate turns in the jaws during the carry (upright at pick-up,
   57-73 deg when it arrives; 80-90 deg is normal). Why it turns is not established. More pad friction did not help
   earlier: on calibration it dropped more plates (8/20 against 15/20).

## What had to change
- Programs: nothing. Library: nothing for 7 tasks; change 1 for rack.
- Robot constants set from outside: pad size, home pose, gap table, joint-vector size, TCP offset (AUDIT.md, A).
- Robot layer: about 500 lines. The parts that took measurement to get right:
  - TCP on a finger that moves, and pads kept level by the *measured* gap (rack 15 -> 19/20 on calibration);
  - which of the arm's postures to use: wrist above a pitched tool (pour 0/5 -> 5/5), forearm on the side away from the
    camera (the held board became visible in slot);
  - a home pose outside the camera's view; a force-guarded descent with a small search.
- **Main lesson:** the hand-pose interface carried over; the *rest of the arm* did not. Neither the library nor its
  contract mentioned what the arm's body hides or hits. CONTRACT.md now does.

## Limits of this result
- The layer was tuned on these same eight tasks (calibration seeds 7T000-7T079). The gate scenes were new, the tasks
  were not, so this does not show that a *new* task would carry over.
- Deviations from PLAN.md: base at x = -0.30 instead of -0.40 m (the better wrist posture has a shorter reach).
- The base position is chosen to suit the scenes. Gravity compensation is ideal, the wrist force sensor has no noise,
  self-collision and joint speed limits were not checked. Nothing here says how a real UR5e would do.
- Same object sizes as for the SO-101 (2-8 cm), so the UR5e's longer reach and wider opening were not used.
- Speed is not compared: the library sets the same durations for both robots.

## Other robots (hypotheses, nothing run)
| robot | expectation | test that would falsify it |
|---|---|---|
| Franka (7 joints, two-finger hand) | the same 7 tasks carry over with a new layer; the spare joint is one more posture to choose | the gate below 18/20 on any of the 7 |
| suction cup | does **not** carry over: a grasp is two pads and a width throughout (`plan_grasp`, `Held`, `check_holding`). Needs its own grasp and holding check; places may stay | mug or tower passing with a layer only |
| human-like hand | carries over only when used as a two-finger pinch, giving up the rest | tower >= 18/20 with thumb and index as the two pads would confirm it |

## Next
1. Rack: find out why the plate turns, fix it, gate 2 on 74520-74539.
2. Carry change 1 and the arm-body rules of CONTRACT.md into library v6; `play_tool` and `play_joints` already take
   timed paths that do not stop (join measured at 0.13-0.15 m/s on a 0.15 m/s path).
3. A held-out task on the UR5e, which this gate did not cover.

# Unseen tasks (amendment 1, 2026-12-24)

**Half carried over: `ring_stacker` 20/20, `bridge` 16/20 (bar 18/20). H5 is falsified on `bridge`.**

Two tasks and programs written by a separate agent on the SO-101 only and committed (52bcf2f) before any UR5e run; layer
and lib5 as in gate 1; run once, on scenes the builder never used. `results/unseen1/`. [M]

| task | seeds | UR5e | failures | SO-101, same scenes | failures |
|---|---|---|---|---|---|
| ring_stacker (two rings on a peg) | 79500-79519 | 20/20 [0.84, 1.00] | | 19/20 [0.76, 0.99] | grasp_miss 1 |
| bridge (move a pillar, lay a plank on both) | 79600-79619 | **16/20** [0.58, 0.92] | grasp_miss 3, off_line 1 | 18/20 [0.70, 0.97] | off_line 2 |

- My prediction (side grips carry over) was wrong for `bridge`.
- **Why:** the three grasp misses were good grips judged as misses. The camera read the plank up to 3 mm too wide; the
  layer's check, copied from the SO-101, calls a gap more than 2.5 mm under the seen width a miss. The SO-101's jaw
  sensor over-reads by a few mm, which hides the camera's error. This is a fault of the robot layer, not of the
  library or the program. The fourth failure (79614) also fails on the SO-101.
- **Fixed afterwards** (`SQUEEZE` 8 mm for this gripper): the three scenes pass. That is a check on known scenes, not a
  new result; a second run on fresh scenes (79620-79639) is still to be done.
- Limits: the builder eased object sizes for the SO-101 and the library (its REPORT.md lists the changes), and read
  parts of the library's source. One of the tasks happens to share the name `bridge` with a sealed milestone 5 task;
  the builder was told not to read those and neither it nor I compared them.
- With 20 scenes the difference 16 against 18 is not significant by itself; the diagnosed cause is what matters.

# Smooth motion on the UR5e (amendment 2, 2026-12-24)

**On the seven portable tasks the smooth robot is as reliable and about a third faster: 140/140 before and after, 32 %
less time per scene, 54 % less time standing still. H6, H7 and H8 hold.**

`embodiments/ur5e_smooth.py`, after the parent's `smooth6.py`; programs and lib5 unchanged. Fresh scenes 7T600-7T619, each
robot once, frozen at b191289. `bash embodiments/gate_smooth.sh 600 results/smooth1`, then `compare_smooth.py`. Both robots
include the grasp-check fix made after the unseen tasks. Film (a development scene, 75080): `results/smooth1/ur5e_tower_before_after.mp4`.
All [M], simulation, $0. Medians; peaks are the largest over the 20 scenes.

| task | success before | after | time s before | after | change | still s before | after | stops before | after | peak rad/s before | after | peak rad/s2 before | after |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mug | 20/20 | 20/20 | 13.8 | 11.2 | -19 % | 4.1 | 2.5 | 9 | 5 | 4.8 | 2.8 | 19 | 19 |
| tower | 20/20 | 20/20 | 24.8 | 15.1 | -39 % | 7.5 | 2.8 | 20 | 7 | 2.7 | 2.7 | 13 | 13 |
| lid | 20/20 | 20/20 | 25.5 | 16.9 | -34 % | 7.7 | 3.3 | 18 | 8 | 1.5 | 1.6 | 5 | 8 |
| slot | 20/20 | 20/20 | 20.2 | 16.3 | -18 % | 9.0 | 6.3 | 11 | 8 | 3.9 | 2.8 | 33 | 34 |
| pour | 20/20 | 20/20 | 20.5 | 17.3 | -15 % | 4.8 | 3.0 | 12 | 10 | 3.7 | 2.8 | 203 | 168 |
| drawer | 20/20 | 20/20 | 35.4 | 23.9 | -32 % | 11.1 | 5.0 | 23 | 12 | 5.1 | 3.2 | 24 | 24 |
| sorter | 20/20 | 20/20 | 28.5 | 18.0 | -38 % | 10.5 | 4.6 | 22 | 11 | 2.0 | 2.0 | 15 | 15 |
| rack | 3/20 | 5/20 | 23.3 | 20.0 | -18 % | 7.1 | 4.3 | 16 | 8 | 121.6 | 3.7 | 12164 | 267 |
| rack_changedlib | 14/20 | 13/20 | 24.4 | 20.6 | -17 % | 7.8 | 5.3 | 16 | 10 | 81.7 | 3.7 | 8171 | 381 |
Seven portable tasks, paired scenes: time -32.2 % (median), standing still -54.0 % (median), success 140 -> 140 of 140

- **H6** (time at least 25 % lower): holds over the seven tasks together, -32 %. Not in each: mug -19, slot -18, pour
  -15 %. Pour's time is mostly set by the pouring itself.
- **H7** (standing still at least 50 % lower): holds, -54 %. **H8** (no worse): holds, 140 -> 140 (Wilson 0.97-1.00).
- **Rack stays unsolved** and smooth motion does not help it: 3 -> 5/20 with the stock library, 14 -> 13/20 with change 1
  (16/20 in gate 1; the difference is within the noise of 20 scenes).
- Peak acceleration did not improve (pour about 170-200 rad/s2). Universal Robots' data sheet search gave no limit to
  compare with.

**Correction to gate 1: joint speed was not checked there, and the stop-and-go robot breaks the limit** (180 deg/s = 3.14
rad/s; figure from a third-party copy of the data sheet). Here it does so in 12 of the 140 scenes of the seven tasks (up
to 5.1 rad/s), and in 37 of 40 rack scenes, with jumps up to 122 rad/s that no arm can make. A real UR5e would slow down or stop there.
The smooth robot exceeds it in 1 of 140 (drawer, 3.2 rad/s: two overlapping moves add up) and in 8 of 40 rack scenes (up to 3.7).

Not measured: the computing time between a picture and the next move. The parent found up to 0.68 s of CPU on the SO-101
against at most 0.47 s of motion still queued, so a real arm may pause there where the simulation does not.

Next: (1) rack: where the joint jumps come from and whether they turn the plate [H]; the smooth robot limits them and is no
better, so they are at most part of the cause. (2) `bridge` again on fresh scenes 79620-79639.

# Gate 2: the rack solved, everything re-run (amendment 3, 2026-12-24)

**All ten tasks now pass on the smooth UR5e with unchanged programs: rack 19/20, `bridge` 20/20, the others 19-20/20. Nine
use the stock library; rack needs two library changes.** H9, H10 and H11 hold.

Fresh scenes, each run once, frozen at 6600bd4 (`ur5e.py` 9e11acf6bef99c6e, `ur5e_smooth.py` 0f5eaeea17ab054f,
`lib_changed` b3b91b14f14fd2a4). `bash embodiments/gate2.sh results/gate2`. The kit's own solver setting. [M], $0.

| task | seeds | smooth UR5e | failures | median time s | peak joint speed rad/s |
|---|---|---|---|---|---|
| mug | 73620- | 20/20 [0.84, 1.00] | | 12.1 | 2.8 |
| tower | 75620- | 20/20 [0.84, 1.00] | | 15.2 | 2.8 |
| lid | 71620- | 19/20 [0.76, 0.99] | not_seated 1 | 17.8 | 2.3 |
| slot | 72620- | 20/20 [0.84, 1.00] | | 16.5 | 2.8 |
| pour | 70620- | 20/20 [0.84, 1.00] | | 18.2 | 2.8 |
| drawer | 76620- | 20/20 [0.84, 1.00] | | 26.3 | 2.8 |
| sorter | 77620- | 20/20 [0.84, 1.00] | | 18.9 | 2.8 |
| bridge (unseen task, corrected grasp check) | 79620- | 20/20 [0.84, 1.00] | | 19.3 | 2.8 |
| ring_stacker (unseen task) | 79520- | 20/20 [0.84, 1.00] | | 20.5 | 2.5 |
| **rack, library changes 1 + 2** | 74620- | **19/20** [0.76, 0.99] | not_in_slot 1 | 16.8 | 2.8 |
| rack, stock library | 74620- | 1/20 [0.01, 0.24] | mostly dropped, not_in_slot | 19.9 | 2.8 |
| rack, changes 1 + 2, stop-and-go UR5e | 74620- | 16/20 [0.58, 0.92] | dropped 2, not_in_slot 1, shared_slot 1 | 21.0 | 3.9 |
| rack, changes 1 + 2, SO-101 | 74620- | 20/20 [0.84, 1.00] | | 21.5 | 77 (commanded) |

No scene of the smooth UR5e went over the joint speed limit. Film (development scene 74040): `results/gate2/ur5e_rack.mp4`.

## What was wrong with the rack
My gate 1 explanation ("the plate turns in the jaws") was mostly a symptom. Causes, each checked on its own:
1. **Arm posture.** With the hand on its side over the plate, the wrist came to 27 cm from the base, next to its singular pose:
   the joints jumped, or the wrist flipped below the hand and stood on the table while the hand was told to go down.
   Fix: base moved 13 cm sideways and 8 cm forward (worst |sin(wrist 2)| 0.04 -> 0.46, largest joint step 0.62 -> 0.06 rad).
2. **The hand did not fit over the rack** (library). The gap was chosen by reach alone; at the far gaps the 2F-85's
   knuckle stood on the near wall and the plate was let go 1 cm too high. Library change 2: choose the farthest gap where
   `hand_points` clears the walls. The SO-101's choices and results are identical with it (10/10 scenes compared).
3. **The library's background picture** (change 1, as before). Still needed: 1/20 without the two changes.
4. **Orientation steps.** The library asks for a corrected angle in one tick; the layer now turns to it along the line.
   The kit's SO-101 does get such steps: up to 77 rad/s commanded, in 20 of 20 rack scenes here.
5. **Simulator creep.** A pinched plate turned 73 deg, 0.2 deg and 0.3 deg in the same scene with 5, 20 and 100 solver
   iterations. The kit's setting (5) was kept for the gate. With 50, four of the five missed UR5e scenes pass (74632, 74636
   twice, 74637; not 74624), so most remaining misses are numerical. Diagnosis on known scenes, not a score.

Tried and falsified on the way: steep plate wall as the cause; more pad friction; opening the fingers less.

## Limits
- The base position is now fitted to these tasks, rack included. Another set of tasks may want another place; a rule or
  a search for it (`rack_kin.py`, `base_scan.py`) would be needed for a new robot.
- `bridge` was an unseen task in its first run (16/20, the score that counts as unseen). 20/20 is after a fix made from it.
- Time is not compared with the earlier runs scene by scene; the paired numbers above were with the old base.
- One lid failure (71625, the lid 6.5 mm off its seat) is not diagnosed. Still simulation only.

# Four more unseen tasks (amendment 4, 2026-12-25)

**Three of four carry over at first try: hob 20/20, toolcaddy 20/20, driverstand 19/20; bottle 15/20 does not. H12 (at
least 3 of 4) holds.** Over all six unseen tasks, first runs: 4 of 6 pass, 110/120 scenes on the UR5e against 115/120 on
the SO-101.

Two separate agents built two tasks each on the SO-101 only; committed (df33110, b3db6fc) before the UR5e ran them. Smooth UR5e
exactly as in gate 2, stock lib5, programs unchanged, one run. `embodiments/unseen2.sh`, `results/unseen2/`. [M], $0.

| task | what it needs | seeds | UR5e | failures | time s | SO-101 (kit's robot) | failures | time s |
|---|---|---|---|---|---|---|---|---|
| hob | turn a knob in place; pan on the burner, handle direction | 79700- | 20/20 [0.84, 1.00] | | 22.4 | 20/20 [0.84, 1.00] | | 29.2 |
| toolcaddy | tin past a handle bar; carry the box by its bar | 79740- | 20/20 [0.84, 1.00] | | 20.2 | 19/20 [0.76, 0.99] | grasp_miss 1 | 31.1 |
| driverstand | stand a lying screwdriver up, shaft into a hole | 79760- | 19/20 [0.76, 0.99] | not_in_hole 1 | 15.6 | 19/20 [0.76, 0.99] | knocked 1 | 19.0 |
| **bottle** | stand a lying bottle up in a coaster (5-7 mm of play) | 79720- | **15/20** [0.53, 0.89] | not_upright 4, dropped 1 | 16.2 | 20/20 [0.84, 1.00] | | 19.2 |

Times are not a like-for-like comparison: the UR5e moves smoothly, the SO-101 here stops and goes. No UR5e scene exceeded the
joint speed limit (peak 2.8 rad/s). Film of the first scored scene of the three passing tasks: `results/unseen2/ur5e_unseen_tasks.mp4`.

**Why bottle fails.** Over the coaster the program looks at the held bottle (`look_held`) and corrects its place. `across` is
the middle of the points *seen*; the UR5e's hand hides one side of the bottle, so the middle lies too far to the other
side. In the four `not_upright` scenes the bottle was read 6-12 mm off to that side of where it was (2-5 mm in four
scenes that passed); the "correction" put it on the coaster's rim, and it fell when let go. In 79729 it was 4 mm off,
read as 15 mm, and moved to 12 mm off. The stop-and-go UR5e fails the same four scenes, so it is not the smooth motion.
The fifth (79736) lost the bottle while lifting: it swung in the grip; the stop-and-go UR5e passes that scene. Not
diagnosed further.
- As predicted, the failure is about what the bigger hand hides. It is the library's third assumption of this kind after the rack's
  background picture and the sorter's held look: **a view of the held part is trusted although the hand covers part of it.**
- Fix to try [H]: `look_held` knows the hand's shape (`hand_points`) and can tell which side is covered; use the visible edge plus
  the part's known radius instead of the middle, or report that the side is not measurable. Falsified if bottle stays
  under 18/20 on fresh scenes. Not done here: the 15/20 stands as the unseen score.

Limits: builders tuned sizes to the SO-101 and read parts of the library's source; two programs use the camera's nominal
position, which the API text does not give; hob had one range and one tolerance eased before its gate (its REPORT.md).
Six tasks are still few, and the base position has not been moved for them.

# The bottle fixed (amendment 5, 2026-12-25)

**Bottle now 19/20 and 20/20 on two sets of fresh scenes (was 15/20), program unchanged. H13 and H14 hold.** The unseen
score stays 15/20: the fix was made from those failures.

| run | bottle | driverstand | rack | SO-101 bottle | scenes over the joint limit |
|---|---|---|---|---|---|
| gate 3 (5b18af4), seeds 79800-, 79820-, 74640- | 20/20 [0.84, 1.00] | 18/20 [0.70, 0.97] | 19/20 [0.76, 0.99] | 20/20 [0.84, 1.00] | bottle 10, rack 3 |
| **gate 3b** (c8e88b3), seeds 79840-, 79860-, 74680- | **19/20** [0.76, 0.99] | 19/20 [0.76, 0.99] | 19/20 [0.76, 0.99] | 20/20 [0.84, 1.00] | **none** (peak 3.0 rad/s) |

All with the changed library, each scene run once. Gate 3 met the success bar but my own change broke the speed limit; that was fixed and
the gate repeated on new scenes. Film (scene 79729, failed in the unseen run): `results/gate3b/ur5e_bottle_before_after.mp4`. [M], $0.

Three changes:
1. **Library change 3** (`look_held`): a round held part is placed by fitting a circle of the gripped width, known from the
   measured opening, to whatever stretch of its side is seen. Sideways error 6-12 mm -> about 1 mm in the four failed scenes.
   Parts that do not fit such a circle (the rack's plates: 16 of 16 looks) are handled as before.
2. **Robot layer:** with the hand on its side, rise straight up before folding away. One development bottle had been set down
   correctly and was then knocked over by the arm leaving. Tasks with an upright hand give identical records.
3. **Robot layer, smooth:** overlapping moves stay under 3.0 rad/s *together*.

Left over:
- Bottle 79859: only 58-74 points of the bottle were seen, and the second look was still 6-7 mm off. The circle needs enough of the arc; a
  look that sees this little should probably be refused [H].
- Driverstand: 3 misses in 40, all `not_in_hole`, the screwdriver upside down in the two looked at. Those two fail the same way with the stock
  library. Not diagnosed.
- Bottle 79736 (slips while being lifted) was not looked into.

# Franka Panda (2026-12-26, simulation, CPU, $0; PLAN amendment 6)

**10 of the 14 tasks reach the 18/20 bar on fresh scenes (231/280 scenes), with the programs unchanged and the same changed library as the UR5e.
Both predictions failed: H15 (>= 9 of 14 tasks at first try) by one, H16 (>= 12 of 14 after robot-side fixes) by two.** [M]

- **First try**, nothing debugged on a task (33631a6, `bash embodiments/first_try.sh panda results/panda_first`): 116/140, 8 of 14 tasks at >= 9/10.
  Bottle 8, driverstand 7, mug 7, pour 8, toolcaddy 7, rack 0 of 10.
- **Gate** (29bbe26, `bash embodiments/gate_panda.sh results/panda_gate`, seeds 7T720-7T739 and 79960-79979), after fixes to the robot layer and data only:

| task | success | failures | sim s | peak speed / limit | peak accel. / limit | s over accel. limit |
|---|---|---|---|---|---|---|
| bottle | 8/20 | unreachable 7, not_upright 5 | 15.2 | 0.93 | 1.2 | 0.13 |
| bridge | 19/20 | not_covering 1 | 17.7 | 0.89 | 1.1 | 0.0 |
| drawer | 20/20 |  | 24.2 | 0.88 | 1.0 | 0.0 |
| driverstand | 12/20 | unreachable 4, not_in_hole 4 | 15.1 | 0.95 | 3.6 | 0.0 |
| hob | 19/20 | pan_not_on_burner 1 | 22.0 | 0.89 | 1.0 | 0.0 |
| lid | 19/20 | perception 1 | 15.5 | 0.6 | 1.3 | 0.0 |
| mug | 19/20 | handle 1 | 11.6 | 0.89 | 0.9 | 0.0 |
| pour | 12/20 | not_poured 7, dropped_cup 1 | 21.9 | 0.89 | 0.9 | 0.0 |
| rack | 5/20 | dropped 9, not_in_slot 3, unreachable 3 | 19.5 | 4.33 | 76.3 | 0.0 |
| ring_stacker | 20/20 |  | 17.8 | 0.6 | 1.5 | 0.0 |
| slot | 20/20 |  | 16.5 | 0.89 | 1.5 | 0.0 |
| sorter | 20/20 |  | 16.1 | 0.6 | 2.5 | 0.06 |
| toolcaddy | 18/20 | overhang 2 | 18.0 | 0.89 | 1.0 | 0.0 |
| tower | 20/20 |  | 13.9 | 0.6 | 1.1 | 0.0 |

231/280; 10 of 14 tasks at 90 % or more

1 of 280 scenes over the joint speed limit (seed, times the limit): [(74731, 4.33)]. Accelerations go over the limit briefly where moves overlap.
No SO-101 or UR5e control was run on these scenes; their results on other scenes are above.

## Why the four fail
- **pour**: the fingers are short, and the palm covers the mouth of the tipped cup; the beads pile up against the hand (contacts and pictures). The cup would have to be gripped
  nearer its rim: a library matter. Falsified on the way: tilting too slowly. The first try's 8/10 probably owed something to the cup sliding in soft pads (not traced).
- **rack**: the wide hand hides most of the hanging plate from the camera (often 80-120 points left), the correction is then wrong; some turns are out of reach.
- **bottle, driverstand**: mostly `unreachable`: the arm cannot make the 90 deg turn where the program asks for it (joints 2, 6 and 7 end). Bottle's `not_upright` is not explained.
- The development scenes were kinder than the gate: bottle 7/10 and driverstand 8/10 there, 8/20 and 12/20 here.

## What was changed after the first try (robot side only)
Place search counts every side of finger A and keeps the arm off the camera (base (-0.16, 0.40) -> (0.00, 0.46)); a joint at its end stops and the others
make up for it; slowing down only where acceleration needs it; the pads' contact as the 2F-85's (Menagerie leaves them soft; parts crept out);
grip as a force of at most 20 N per finger; pads told 2 mm shorter; the robot's own body removed from every look.
Mug and toolcaddy went from 7/10 to 19/20 and 18/20.

## The plate, and what the simulation cannot say (owner's question, 2026-12-26)
The simulated plate (about 10 cm, 20-24 g) is rigid: it can slip but **never bend, snap or chip**. No breakage was tested, so a rack success does not show that a
real plastic or porcelain plate survives. Measured: the old grip pressed the rim with a median of 31-37 N per finger (peaks to 67 N) on a few millimetres. Harder was not
better: on six development scenes 8 mm squeeze 0/6, 2 mm 2/6; as a force, 15 N 2/6, 10 N 1/6, 6 N 2/6 (too few to rank). The wedge shape of the rim pushes the plate out. Before a real plate: a force limit
per part, and a test of what the part stands.

# The four failing Franka tasks (2026-12-26, simulation, CPU, $0; PLAN amendment 7)

**Two of the four are fixed: pour 20/20 (was 12) and bottle 19/20 (was 8). Driverstand 17/20 (was 12) misses the 18/20 bar by one; the rack is not solved: 2/20 (was 5).
The Franka passes 12 of 14 tasks (was 10), 254/280 scenes (was 231).** [M] Programs unchanged, library `lib_changed2/` (changes 4-7).
H17 (13 of 14) **failed** twice, by the driverstand. H18 (other robots unharmed) failed at gate 2 and holds at gate 3.

Gate 3 (d3be0df, run once, seeds 7T760-779 and 70900-70919):

| task | success | failures | sim s | peak speed / limit | peak accel. / limit | s over accel. limit |
|---|---|---|---|---|---|---|
| panda-bottle | 19/20 | not_upright 1 | 15.7 | 0.89 | 1.2 | 0.13 |
| panda-bridge | 20/20 |  | 17.8 | 0.72 | 1.2 | 0.0 |
| panda-drawer | 20/20 |  | 24.0 | 0.85 | 1.1 | 0.0 |
| panda-driverstand | 17/20 | not_in_hole 3 | 18.7 | 0.93 | 7.5 | 0.0 |
| panda-hob | 20/20 |  | 21.9 | 0.89 | 1.0 | 0.0 |
| panda-lid | 20/20 |  | 15.5 | 0.6 | 1.3 | 0.0 |
| panda-mug | 18/20 | handle 2 | 12.2 | 0.89 | 0.9 | 0.0 |
| panda-pour | 20/20 |  | 21.9 | 0.89 | 1.0 | 0.0 |
| panda-rack | 2/20 | dropped 7, not_in_slot 7, shared_slot 2, perception 1, unreachable 1 | 20.7 | 3.54 | 65.3 | 0.03 |
| panda-ring_stacker | 20/20 |  | 17.8 | 0.6 | 1.1 | 0.0 |
| panda-slot | 20/20 |  | 16.3 | 0.89 | 2.4 | 0.0 |
| panda-sorter | 19/20 | stuck 1 | 15.8 | 0.6 | 2.8 | 0.08 |
| panda-toolcaddy | 19/20 | overhang 1 | 18.3 | 0.89 | 1.0 | 0.0 |
| panda-tower | 20/20 |  | 14.1 | 0.6 | 1.1 | 0.0 |
| so101-bottle | 20/20 |  | 19.1 | 0 | 0 | 0 |
| so101-driverstand | 20/20 |  | 19.3 | 0 | 0 | 0 |
| so101-pour | 20/20 |  | 21.2 | 0 | 0 | 0 |
| so101-rack | 19/20 | perception 1 | 22.8 | 0 | 0 | 0 |
| ur5e_smooth-bottle | 19/20 | dropped 1 | 16.1 | 0 | 0 | 0 |
| ur5e_smooth-driverstand | 20/20 |  | 15.8 | 0 | 0 | 0 |
| ur5e_smooth-pour | 20/20 |  | 18.4 | 0 | 0 | 0 |
| ur5e_smooth-rack | 18/20 | perception 1, dropped 1 | 17.5 | 0 | 0 | 0 |

Peak columns are measured for the Franka only (0 = not measured). One Franka scene of 280 over the joint speed limit (rack 74762, 3.5 times).

Gate 2 (9deaa38, seeds 7T740-759, 79980-79999; `results/panda_gate2`): Franka 255/280, 12 of 14 (bottle 18, driverstand 16, pour 20, rack 3); **SO-101 pour 1/20**: change 6 made that robot grip too high.
It had counted the jaw beside the cup as being over its mouth. Fixed before gate 3. Without the control runs this would have gone unnoticed.

## What was wrong, and the fix
| cause (measured) | fix |
|---|---|
| pour: 4 mm between palm and cup rim where the beads leave (UR5e 50, SO-101 34) | change 6: grip higher when under 22 mm |
| bottle, driverstand: the wrist is wound to its end before a 90 deg turn; every failed turn traced was possible from another arm position | changes 4, 5: elbow first, the other way round, or one spin in place |
| driverstand: the wrist lies on the table while the driver is let down | change 4: choose the posture that keeps the wrist high |
| bottle: hung up to 30 deg crooked: my pad model had no friction against twisting (the kit's own pads have it) | robot data: twisting friction 0.005 (kit pads 0.01) |

- **Falsified on the way:** the look at a half-hidden bottle misleads (its reading was right); the robot's own removal from the picture hides the blade; three pictures instead of one.
- **Driverstand**, the three misses: the blade is mostly hidden or not aligned; not traced further.
- **Rack**: the program pinches the plate between its rim and a sloping inner wall. By the angle (0.6 rad) that needs a friction above 0.68; the pads have 0.7. The plate creeps out. Grip 8-20 N and hook 2-6 mm: 0-2 of up to 10.
  With friction 1.0 (diagnosis only, not used): 4/8 against 1/8. It needs another grip of the plate, not tuning.
- The gain from the pad model is a change of the simulated robot, not of the library. Whether real Franka pads hold as well is not tested.

# A new plate grip for the rack (2026-12-26, simulation, CPU, $0; PLAN amendment 8)

**The Franka's rack is solved: 19/20 on fresh scenes (2/20 before), the program unchanged. H19 holds.** [M] Library `lib_changed3/`, change 8, used only by hands with short pads; UR5e and SO-101 keep their
grip and get 20/20 each on the same scenes. With gate 3 for the other tasks, the Franka is at 13 of 14 tasks (driverstand 17/20 is the one under the bar; 9/10 here).

How: the old rim pinch only leans the plate against the outside of the rack. The hand lets go, looks, and grips the flat brim through its thickness from the top or an upper side, whichever keeps the
wide hand clear, then lowers the plate into the gap with the hand upright. In the traced successes the second grip mostly reads 2.5 mm, the brim's true thickness.

Gate (d628f6e, run once, `bash embodiments/gate_rack.sh results/panda_rack`; rack 74780-74799, others 70780-, 73780-, 70920-):

| task | success | failures | sim s | peak speed / limit | peak accel. / limit | s over accel. limit |
|---|---|---|---|---|---|---|
| panda-bottle | 10/10 |  | 15.7 | 0.89 | 1.1 | 0.13 |
| panda-driverstand | 9/10 | not_in_hole 1 | 15.7 | 0.89 | 2.4 | 0.0 |
| panda-mug | 8/10 | handle 2 | 11.3 | 0.89 | 1.0 | 0.0 |
| panda-pour | 10/10 |  | 21.5 | 0.89 | 0.9 | 0.0 |
| panda-rack | 19/20 | grasp_miss 1 | 30.6 | 0.89 | 1.9 | 0.0 |
| panda-toolcaddy | 10/10 |  | 18.4 | 0.93 | 0.9 | 0.0 |
| so101-rack | 20/20 |  | 22.6 | 0 | 0 | 0 |
| ur5e_smooth-rack | 20/20 |  | 17.6 | 0 | 0 | 0 |

- **H20 holds for the rack, not fully for the other Franka tasks:** mug 8/10 (asked: 9). Its code is the same as at gate 3 (18/20), so this looks like chance, but it was not traced.
- It takes longer: 30.6 s of simulated time against 17.6 (UR5e) and 22.6 (SO-101).
- The one miss (74796): the fingers did not close on the brim, and the hand pushed the rack with about 200 N.

## Forces on the plate (`plate_force.py`, the same 20 scenes run again; `results/panda_rack/plate_force.txt`)
- Fingers: 20 N most of the time in 17 of 20 scenes; **short peaks of 26-82 N**, on a plate of 15-35 g. Rack or table on the plate: peaks of 10-63 N in the successful scenes, 102 N in the miss.
- The plate is rigid here: it cannot flex, chip or break. Whether a real plastic or porcelain plate stands these peaks is **not tested**. Contact peaks in the simulator also depend on its contact stiffness.
- A gentler first grip leans the plate as well (10 N, 16 of 16, a check with a flaw described in PLAN; not repeated), so a lower force per part is worth building before a real plate.

# A gentle grip for dishes (2026-12-26, simulation, CPU, $0; PLAN amendment 9)

**The Franka now holds plates and cups with 6 N per finger instead of 20, and the rack still passes: 18/20 on fresh scenes, exactly at the bar.** [M] H21 holds, **at the second gate; at the first the rack got 16/20**.
Library `lib_changed4/` (change 9), programs unchanged. `pick_for` tells the hand its force (new robot call `grip_limit`; `force=` overrides it); other parts keep 20 N; robots without the call (UR5e, SO-101 here) are unaffected.

| rack, finger on plate | 20 N grip (74780-74799) | gentle (74820-74839) |
|---|---|---|
| success | 19/20 | 18/20 |
| steady force | 20 N | 6-7 N |
| highest peak in a scene, median of 20 scenes | 48 N | 14 N |
| scenes with a peak over 30 N | 15 of 20 | 2 of 20 (82 and 115 N; 31 and 29 N averaged over 50 ms) |

- Different scenes in the two columns. The short peaks traced come while the plate slides into the gap: contact in the simulator switches on and off within 10 ms.
- First gate (920ebdf, `results/gentle`): rack 16/20; pour 20/20, mug 19/20; the Franka's 11 other tasks 9-10 of 10; UR5e and SO-101 rack and pour 9-10 of 10. Second gate (0d9e85b, `results/gentle2`; only rack code had changed): Franka rack 18/20, UR5e 10/10, SO-101 10/10.
- What it took besides the lower force: set the plate down until it is felt to stand (it had been pressed with 33-65 N), approach the wall until 3 N are felt (`push_until`), and look after a slip before giving up: in all four misses of the first gate the plate already leaned where it should.
- The two misses: the second grip did not catch the brim, and the hand pushed against the rack or the plates in it with 97 and 384 N. **Not solved**: the hand does not yet stop when it hits something there.
- **Still not shown:** that a real plate survives. The simulated one cannot flex, chip or break; 6 N was chosen because the plate holds from 4 N up (12/12), not from a plate's strength. The force signal at the wrist is noise-free here.

# Stop on contact (2026-12-26, simulation, CPU, $0; PLAN amendment 10)

**The hand now stops when it touches the rack: at most 22 N on 20 fresh scenes, against up to 384 N before. Success 19/20.** [M] H22 holds at the first gate (583e058, `results/contact`, seeds 74840-74859). Library `lib_changed5/` (change 10), program unchanged.

| Franka, rack, 20 fresh scenes each | success | robot's hardest push on the rack or the plates in it | scenes over 40 N |
|---|---|---|---|
| 20 N grip (`panda_rack`) | 19/20 | 198 N | 1 |
| gentle, first gate (`gentle`) | 16/20 | 304 N | 2 |
| gentle, second gate (`gentle2`) | 18/20 | 384 N | 2 |
| **stop on contact (`contact`)** | **19/20** | **22 N** | **0** |

- How: the second grip goes in at 2 cm/s, stops when the wrist feels 5 N in any direction, goes back at once, and tries another angle (up to four). The gap in the rack is now chosen together with the angle, and the hand may be up to 30 deg more upright than the plate.
- It touched something in 4 of 20 scenes and still finished in 3 of them; the miss (74843) touched three times. Finger on plate: 6 N steady, median peak 13 N, one scene over 30 N (35 N).
- Slower: 34.5 s of simulated time (30.9 before). Controls: SO-101 10/10, UR5e 9/10; both have no such call and use their old grip.
- The forces come from a second run of the same scenes with the same code: a wrong range in the gate script had skipped them. The success numbers are from the gate run.
- **Only this one approach stops on contact.** Other moves, other tasks and the arm above the wrist do not. The wrist force is noise-free here; a real one needs a higher threshold or filtering, not tested.

# Stop on contact in every task (2026-12-27, simulation, CPU, $0; PLAN amendment 11)

**The Franka's hardest push fell from 254 N to 54 N (50 ms average) over all 14 tasks, with success unchanged: 276/280 with the reflex, 277/280 without it, on the same fresh scenes.** [M] H23 holds at the first gate (e24eaca, `results/yield`, seeds 7T860-879 and 70960-979).
All 14 tasks are at >= 19/20 in this gate. **That is not the reflex's doing**: without it they are too. The driverstand, 17/20 at gate 3, got 19/20 both ways; its code is the same, so part of that is the luck of the scenes.

| task | without: success | worst push (N) | scenes over 40 N | with the reflex: success | worst push (N) | scenes over 40 N |
|---|---|---|---|---|---|---|
| bottle | 19/20 | 27 | 0 | 19/20 | 27 | 0 |
| bridge | 20/20 | 3 | 0 | 20/20 | 3 | 0 |
| drawer | 20/20 | 244 | 12 | 19/20 | 42 | 2 |
| driverstand | 19/20 | 84 | 3 | 19/20 | 16 | 0 |
| hob | 20/20 | 49 | 6 | 20/20 | 54 | 2 |
| lid | 20/20 | 16 | 0 | 20/20 | 16 | 0 |
| mug | 19/20 | 2 | 0 | 20/20 | 2 | 0 |
| pour | 20/20 | 9 | 0 | 20/20 | 9 | 0 |
| rack | 20/20 | 15 | 0 | 20/20 | 11 | 0 |
| ring_stacker | 20/20 | 5 | 0 | 20/20 | 5 | 0 |
| slot | 20/20 | 14 | 0 | 20/20 | 14 | 0 |
| sorter | 20/20 | 33 | 0 | 20/20 | 31 | 0 |
| toolcaddy | 20/20 | 254 | 2 | 19/20 | 50 | 1 |
| tower | 20/20 | 12 | 0 | 20/20 | 12 | 0 |
| **all** | **277/280** | **254** | **23** | **276/280** | **54** | **5** |

Push = net contact force on the robot's moving body, averaged over 50 ms (`push_force.py`). The highest single 10 ms value: 259 N without, 79 N with.

- **How:** one reflex in the robot layer, under every move; no program or library was changed (`lib_changed5/`). Above 15 N at the hand (or 1.5 times the grip's force while squeezing, so 30 N with the firm grip) the arm gives way in its joints, and with nothing held the path waits meanwhile; then it goes on. It is a yield, not an abort.
- **What it costs:** two scenes that had succeeded by force now fail (drawer 76868, 244 N before; toolcaddy 70976, 254 N before); one failure now succeeds (mug 73868). Too few to call a difference.
- Pushes on the stove's knob stay highest (54 N): the hand holds it firmly there, so the limit is higher.
- On practice scenes the worst case, the wrist lying on the table (driverstand), fell from 686 to 54-70 N; it did not occur in this gate.
- **Limits:** Franka only. It relies on the outside torque at each joint, which the simulator gives without noise or delay; a real Franka estimates it. Untested with noise. It limits how hard the robot pushes, not whether it touches.

# Realistic force noise (2026-12-27, simulation, CPU, $0; PLAN amendment 12)

**With the force errors of a real Franka in the model, the 14 tasks still succeed as often as without: 274/280 both ways, on the same fresh scenes. The hardest push stays at 53 N.** [M] H24 holds at the first gate (12598d8, `results/noise1`, seeds 7T880-899 and 70980-999): all 14 tasks >= 18/20; 50 ms push <= 40 N in 271 of 280 (96.8 %), worst 53 N.
**The margin is thin: with errors twice as large the rack fails completely (0/20)**, and at four times most tasks do. Levels 0, 2 and 4 are the same scenes and code (`gate_noise.sh <out> <level>`); nothing was tuned on them.

| task | no noise: success | worst push (N) | realistic: success | worst push (N) | 2x: success | worst push (N) | 4x: success | worst push (N) |
|---|---|---|---|---|---|---|---|---|
| bottle | 20/20 | 30 | 20/20 | 32 | 20/20 | 40 | 15/20 | 73 |
| bridge | 20/20 | 4 | 20/20 | 4 | 19/20 | 4 | 16/20 | 63 |
| drawer | 20/20 | 32 | 20/20 | 44 | 20/20 | 43 | 16/20 | 198 |
| driverstand | 19/20 | 15 | 19/20 | 24 | 17/20 | 26 | 13/20 | 62 |
| hob | 18/20 | 61 | 20/20 | 43 | 19/20 | 46 | 4/20 | 50 |
| lid | 20/20 | 23 | 20/20 | 23 | 20/20 | 23 | 14/20 | 90 |
| mug | 20/20 | 2 | 20/20 | 3 | 20/20 | 16 | 11/20 | 45 |
| pour | 20/20 | 9 | 20/20 | 11 | 15/20 | 23 | 2/20 | 80 |
| rack | 19/20 | 14 | 18/20 | 26 | 0/20 | 12 | 0/20 | 41 |
| ring_stacker | 19/20 | 11 | 19/20 | 18 | 19/20 | 28 | 14/20 | 35 |
| slot | 20/20 | 14 | 19/20 | 32 | 20/20 | 44 | 11/20 | 133 |
| sorter | 20/20 | 12 | 20/20 | 25 | 17/20 | 35 | 12/20 | 35 |
| toolcaddy | 19/20 | 33 | 19/20 | 53 | 19/20 | 55 | 18/20 | 55 |
| tower | 20/20 | 13 | 20/20 | 13 | 20/20 | 13 | 18/20 | 214 |
| **all** | **274/280** | **61** | **274/280** | **53** | **245/280** | **55** | **164/280** | **214** |
| tasks >= 18/20 | 14 | | 14 | | 10 | | 2 | |
| scenes over 40 N | 4 | | 9 | | 11 | | 32 | |

Push = net contact force on the robot's moving body, 50 ms average. Highest single 10 ms value at the realistic level: 75 N.

- **The noise:** outside torque wrong by 0.53 Nm RMS per joint, the size measured on a Franka (0.54 Nm, LETS, arXiv 2610.14889, Table II). In free motion that is a felt force of 3.7 N (median) to 8.3 N (highest) where there is none.
- **It did not work unchanged.** On practice scenes the rack fell to 1/6: its 5 N touch limit fired on the error. Two changes in the robot layer (`twofinger.py`): a touch is now a sudden *change* of force; and after a touch the arm goes on slowly for 0.6 s. Libraries (`lib_changed5/`) and programs are unchanged.
- **Where it breaks at 2x:** rack 0/20 (19 `grasp_miss`), pour 15/20, driverstand 17/20, sorter 17/20. The rack uses the lowest force limit (5 N), so false touches are the likely cause; not traced. The reflex itself still holds the pushes at 2x (55 N) but not at 4x. At 4x, 49 scenes ran out of time.
- One weak spot seen in practice, not in this gate: driverstand, the wrist on the table, 104 N (50 ms), 488 N for one 10 ms step.
- **Limits:** how the 0.54 Nm splits into constant, slow and motion-dependent error, the 20 ms filter and the 10 ms delay are assumptions. The error is the same size for every joint and does not grow with load. Simulation only; nothing here breaks when it is pushed or dropped. The effect of the two changes without noise was not compared on the same scenes; 274/280 against 276/280 at the previous gate is within the luck of the scenes.

# The rack at twice the noise (2026-12-28, simulation, CPU, $0; PLAN amendment 13)

**With force errors twice a real Franka's, the rack now succeeds in 38 of 40 fresh scenes; the previous code gets 0 of 40 on the same scenes. Hardest push 18 N.** [M] Frozen at 109d823, `results/toughen`, rack seeds 74900-939.
**H25 holds for the rack (a, b) and fails for the full set (c):** 12 of 14 tasks at >= 18/20 at realistic noise, 13 were predicted (lid and toolcaddy 17/20). The previous code gives the same 12 of 14 with the same six failing scenes, so the scenes are harder, not the code worse.

| rack, 40 fresh scenes | success | worst push (N) |
|---|---|---|
| no noise | 39/40 | 17 |
| realistic noise | 38/40 | 24 |
| **2x noise** | **38/40** | **18** |
| 2x, previous code (3d05d5b) | 0/40 | 17 |
| 2x, new code, the rack's touch stop off | 39/40 | 22 |

All 14 tasks, 20 fresh scenes each (7T900-919, 70600-619), success and worst push (N):

| task | no noise | | realistic, previous code | | realistic | | 2x | |
|---|---|---|---|---|---|---|---|---|
| bottle | 20/20 | 23 | 20/20 | 23 | 20/20 | 23 | 20/20 | 23 |
| bridge | 18/20 | 2 | 18/20 | 2 | 18/20 | 2 | 18/20 | 2 |
| drawer | 20/20 | 33 | 19/20 | 47 | 20/20 | 45 | 20/20 | 48 |
| driverstand | 20/20 | 20 | 20/20 | 52 | 20/20 | 52 | 20/20 | 52 |
| hob | 17/20 | 62 | 20/20 | 42 | 20/20 | 42 | 20/20 | 44 |
| lid | 17/20 | 26 | 17/20 | 35 | 17/20 | 35 | 17/20 | 35 |
| mug | 20/20 | 3 | 20/20 | 6 | 20/20 | 18 | 20/20 | 5 |
| pour | 20/20 | 9 | 20/20 | 9 | 20/20 | 9 | 20/20 | 11 |
| rack | 19/20 | 14 | 18/20 | 17 | 19/20 | 24 | 19/20 | 16 |
| ring_stacker | 20/20 | 6 | 20/20 | 13 | 20/20 | 12 | 19/20 | 27 |
| slot | 20/20 | 14 | 18/20 | 39 | 18/20 | 54 | 19/20 | 58 |
| sorter | 20/20 | 14 | 20/20 | 25 | 20/20 | 24 | 18/20 | 31 |
| toolcaddy | 18/20 | 29 | 17/20 | 42 | 17/20 | 42 | 16/20 | 50 |
| tower | 20/20 | 6 | 20/20 | 6 | 20/20 | 6 | 20/20 | 6 |
| **all** | **269/280** | **62** | **267/280** | **52** | **269/280** | **54** | **266/280** | **58** |

Push = net contact force on the robot's moving body, 50 ms average. The previous code at 2x scored 245/280 on the earlier gate's scenes (not these).

- **Cause, measured:** without noise the hand goes in freely; at 2x it "felt" a touch after 0.3-16 mm on every one of its four tries. And the general reflex fired on noise in some arm postures: slow retreats, missed grips, once a plate shaken loose by the sudden stop.
- **Changes (robot layer only):** a suspected touch is checked by backing off 3 mm and pressing again, a sudden jump counts at once; the felt force is zeroed in free air at the start of each scene; no force limit may lie below what the arm cannot tell from noise in its posture (reflex 15 to at most 30 N, standing 6 to at most 15 N). Libraries and programs unchanged.
- **The rack's own touch stop did not earn its place here:** with it off, 39/40 and 22 N at 2x. The reflex under every move already limits the push. It is kept because on practice scenes real touches without it reached 60-75 N for 10 ms, before these changes.
- The hob is worse without noise (17/20, `hob_moved`; 18/20 at the previous gate) than with it (20/20). Not explained.
- **Limits:** zeroing removes the constant part of the error, and how large that part is on a real Franka is assumed (about 43 % of the variance here). 4x was not rerun. The check by pressing again is our own idea; no source found. Nothing breaks in this simulation.

# Lid and toolcaddy (2026-12-28, simulation, CPU, $0; PLAN amendment 14)

**Both now work: at the gate lid 40/40 and toolcaddy 40/40 fresh scenes with realistic force noise.** [M] Frozen at 9bb0bdd, `results/selfcal`. H26 (a) holds. **(b) and (c) fail, both on the driverstand:** 16/20 (bar 18), where the wrist comes to lie on the table and pushes up to 142 N (bar 60); the previous code does the same there (17/20, 154 N). Pushes <= 40 N in 310 of 320 scenes (96.9 %).

How much is the fix worth? Fresh scenes, realistic noise, both versions on the same scenes:

| | previous code (67a272c) | new |
|---|---|---|
| toolcaddy, gate (70620-659) | 38/40 | 40/40 |
| toolcaddy, addition (78000-099) | 91/100 | **99/100** |
| lid, gate (71940-979) | 40/40 | 40/40 |
| lid, addition (78000-099) | 100/100 | 100/100 |
| lid, stress test: the 38 of 600 scenes with a camera error >= 6 mm (79000-599) | 33/38 | **37/38** |

The two additions were decided after seeing the gate. The lid's old failure is rare (it needs a large camera error, about 6 % of scenes, and then 1 in 8 failed), so ordinary scenes show no difference, and 33 against 37 is suggestive, not proof (6 scenes differ or fail in all). Three lid failures close together (71916-918) had been bad luck.

All 14 tasks at the gate, success and worst push (N, 50 ms average):

| task | realistic, previous code | | realistic | | 2x noise | |
|---|---|---|---|---|---|---|
| bottle | 20/20 | 31 | 20/20 | 24 | 20/20 | 24 |
| bridge | 19/20 | 2 | 19/20 | 19 | 19/20 | 19 |
| drawer | 19/20 | 43 | 20/20 | 50 | 20/20 | 50 |
| driverstand | 17/20 | 154 | 16/20 | 142 | 16/20 | 150 |
| hob | 20/20 | 42 | 20/20 | 30 | 20/20 | 30 |
| lid | 40/40 | 31 | 40/40 | 31 | 40/40 | 32 |
| mug | 20/20 | 13 | 19/20 | 32 | 18/20 | 43 |
| pour | 20/20 | 9 | 20/20 | 12 | 19/20 | 17 |
| rack | 19/20 | 42 | 20/20 | 29 | 20/20 | 36 |
| ring_stacker | 19/20 | 39 | 19/20 | 23 | 19/20 | 28 |
| slot | 20/20 | 23 | 20/20 | 35 | 20/20 | 33 |
| sorter | 18/20 | 29 | 20/20 | 26 | 18/20 | 30 |
| toolcaddy | 38/40 | 80 | 40/40 | 46 | 40/40 | 50 |
| tower | 20/20 | 37 | 20/20 | 23 | 20/20 | 23 |
| **all** | **309/320** | **154** | **313/320** | **142** | **309/320** | **150** |

- **Lid, cause:** the simulated camera is slightly miscalibrated, differently in each scene; in the failing ones by 6-9 mm. The fingers centre the lid in the hand, but the pot is aimed at where the camera sees it.
  **Fix:** at the first look the robot compares its own body in the depth picture with its known shape and corrects the camera. Error on the table over 80 practice pictures: median 1.1 mm, worst 2.8 mm (before: 2-3.5 and up to 10.4). Known methods: arXiv 2311.01335 (robot base), 2504.20584 (Hydra).
- **Toolcaddy, three causes:** the wide palm landed on the caddy while gripping the tin beside it (now the planner keeps the whole hand clear: library change 11, `lib_changed6/`); the handle bar hung on a fingertip's edge when let go (now the hand sinks up to 4 mm while opening); the opening fingers wedged between the caddy's walls (now they ease back).
- Everything but change 11 is in the robot layer (`twofinger.py`); programs unchanged. Controls with `lib_changed6`: SO-101 lid 9/10, toolcaddy 10/10; UR5e 10/10, 10/10 (they use neither change).
- Settled from last time: the hob's failures without noise come from an instant, unfiltered force signal, which no real sensor gives; with the sensor's filter and almost no noise 20/20.
- **The camera correction can go wrong.** On the 38 hard scenes the error falls from 6.7 to 1.4 mm (median), but four stay above 3 mm, and in one it grew (79514: 8.9 to 10.2 mm), which is the lid scene that still fails. The robot is not warned: the fit's leftover error is higher in two of the four (2.4 and 2.7 mm; at most 2.1 in the good ones), so a check on it would catch some.
- **Limits:** the camera correction is easier here than in reality: the robot's shape and joint angles are exact, and the picture has only random noise. It needs the robot's base in view (it is, in every picture here). Open: driverstand; slot at 2x noise (35/40 on practice scenes, the same without these changes).

# Driverstand (2026-12-28, simulation, CPU, $0; PLAN amendments 15 and 16)

**The driverstand now works: 40/40 fresh scenes, hardest push 25 N (the code of two requests ago, 67a272c, on the same scenes: 33/40, 153 N). All 14 tasks together 319/320, also at twice the realistic noise.** [M] Frozen at 7d4ff45, `results/turn2`, seeds 7T980-999, 78500-539. H28 holds in full: driverstand and bridge 40/40, every task >= 19/20, worst push 53 N, <= 40 N in 317 of 320.
This was the **second** gate. The first (90b3fe9, `results/turn`) failed: driverstand 37/40, bridge 17/20.

| 14 tasks, success and worst push (N, 50 ms average) | realistic noise, 67a272c | | realistic noise | | 2x noise | |
|---|---|---|---|---|---|---|
| bottle | 19/20 | 26 | 20/20 | 23 | 20/20 | 23 |
| bridge | 39/40 | 18 | 40/40 | 20 | 40/40 | 19 |
| drawer | 19/20 | 40 | 20/20 | 53 | 20/20 | 54 |
| driverstand | 33/40 | 153 | 40/40 | 25 | 40/40 | 29 |
| hob | 20/20 | 43 | 20/20 | 28 | 20/20 | 38 |
| lid | 20/20 | 12 | 20/20 | 22 | 20/20 | 20 |
| mug | 20/20 | 9 | 19/20 | 14 | 20/20 | 16 |
| pour | 20/20 | 8 | 20/20 | 11 | 20/20 | 13 |
| rack | 20/20 | 31 | 20/20 | 32 | 20/20 | 47 |
| ring_stacker | 20/20 | 14 | 20/20 | 24 | 20/20 | 24 |
| slot | 16/20 | 53 | 20/20 | 24 | 20/20 | 29 |
| sorter | 19/20 | 23 | 20/20 | 28 | 19/20 | 34 |
| toolcaddy | 18/20 | 47 | 20/20 | 42 | 20/20 | 46 |
| tower | 20/20 | 15 | 20/20 | 19 | 20/20 | 21 |
| **all** | **303/320** | **153** | **319/320** | **53** | **319/320** | **54** |

- **Wrist on the table, the main cause:** the library looks for an elbow position that keeps the wrist high, but its planner pulled the arm back to the usual posture at every step: all ~50 elbows tried gave the same path. Now such a turn is planned backwards, from an end with the wrist high, and driven as planned (change 12). In 100 scenes at gate 1 nothing pushed over 49 N (previous code: 5 scenes over 100 N).
- **Drifting on noise:** letting the blade down, the arm gave way sideways from 0.8 N; realistic noise alone is several N, so it drifted up to 4 mm. Now it ignores what it cannot tell from noise.
- **Blade hidden by the hand:** then the centring is blind. If the blade meets the rim, the arm now searches in both directions, not one.
- **I had broken the bridge one request ago:** change 11 let the plank be gripped 20 deg askew; the jaws squared it up, and it was laid 20 deg off (55 of 60 scenes instead of 60). The gate then showed 19/20 and I did not look closer. Fixed (change 13): 60/60, gate 40/40.
- Controls (`lib_changed8`): SO-101 driverstand 10/10, bridge 10/10; UR5e bridge 10/10, driverstand 8/10, run for run the same as without the changes.
- **Limits:** one mug failed at 1x, one sorter at 2x. ring_stacker's scenes 78500-519 were used once before, for the SO-101. One driverstand scene of gate 1 (70661) cannot be generated by the task itself and counts as a miss there. The noise model, the exact robot shape and the lack of breakage are as before.

# Handover to library v7.1 (2026-12-29, simulation, CPU, $0)

**`handover/HANDOVER.md`: changes 4-13 as a patch onto the main library's present version, v7.1 (not v6, which is two versions old).** [M] Every run of the SO-101 (140) and the UR5e (70) is the same with and without it, event for event. The Franka gets 76/80 instead of 65/80 on the 8 tasks with v7 programs (rack 10/10 instead of 1/10). Checks on 10 scenes per task, no gate.

**Correction to all earlier "hardest push" numbers: they count contacts with the surroundings only. In the mug task the Franka's arm also presses against itself** (link 1 on link 5): 3 of 10 scenes, up to 630 N (`self_touch.py`, `results/handover/self_touch.jsonl`); none in the other 13 tasks, 10 scenes each. Found because v7.1's `put` answers `blocked` there. Not fixed.

# The arm no longer presses against itself (2026-12-29, simulation, CPU, $0; PLAN amendments 17 and 18)

**In 320 fresh scenes at realistic noise and 60 mug scenes at twice that, no contact between the Franka's own links; never nearer than 5 mm.** With the rule off, the same 60 mug scenes: 18 with such contact, up to 448 N. [M] Second gate, 774e2711, `results/selfroom2`, seeds 7T340-359, 78740-759, mug 73380-439.
H30 (a) and (b) hold: mug 59/60, all tasks 316/320, each >= 19/20. **(c) fails: one slot scene (72348) pushes 96 N on the table** (bar 60) with a finger after letting go; the same, to the newton, with the rule off and with the code before it. <= 40 N in 315 of 320.
The first gate (a4ccaf01, `results/selfroom`) failed: 1 of 60 mug scenes still touched, 418 N.

| mug | success | scenes with own links touching | hardest | nearest |
|---|---|---|---|---|
| rule off, 1x noise | 60/60 | 18 | 448 N | - |
| **rule on, 1x** | 59/60 | **0** | 0 | 7.0 mm |
| **rule on, 2x** | 60/60 | **0** | 0 | 5.0 mm |

- **Not only the mug:** `self_stress.py` drives random hand paths close to the base, commands only. Without the rule 59 of 300 straight paths and 37 of 300 joint moves touch; with it 0 of 600 and 0 of 600 (nearest 4.8 mm). The hand misses its line about as often as before: most of those paths cannot be driven.
- **How** (robot layer only, no library or program changed): the inverse kinematics keeps the two nearest own links 10 mm apart and slows down from 20 mm on (a velocity damper, see the tutorial arXiv 2207.01794). If not everything is possible, the order is joint ends, own links, then the hand's place.
  Jumps of the solver and joint moves are checked on the way, and the reflex gives way only as far as there is room. `reach` says no to places without 7 mm.
- **On library v7.1** (handover bench) the mug is 20/20 without contact; it was 8/10, with two `blocked`.
- Of the four misses three are the same without the rule (bottle `unreachable`, hob, rack `perception`); one mug (73432, `handle`) succeeds without it.
- **Limits:** the links' shapes are the simulator's collision shapes. The gripper's fingers against the arm are not in the rule, only measured (no contact seen). When two moves blend into each other the sum is not checked, only measured. A real Franka has its own self-collision guard, which stops the arm; not modelled.

# The slot's push on the table (2026-12-29, simulation, CPU, $0; PLAN amendments 19 and 20)

**The hard pushes are gone; one scene in 300 is lost for it.** 300 fresh slot scenes at realistic noise, the same scenes with the code before (774e2711). [M] Gate H32, a99e63ff, `results/slot300`, seeds 79600-79899. **H32 (b) holds, (a) fails by one scene** ("not lower than before").

| 300 slot scenes | success | worst push, 50 ms | worst, 10 ms | scenes over 40 N |
|---|---|---|---|---|
| before | 299/300 | 187 N | 690 N | 5 |
| **now** | 298/300 | **41 N** | 117 N | 1 (40.9 N, the same before) |

- **Cause 1, the way home** (72348): a move straight in the joints swung the hand 75 mm down, clipped the board and hit the table (382 N for 10 ms). Nobody looked how low such a move goes. Now one that dips low goes round. Random joint moves into the table: 21 of 300 before, 1 of 600 now (`self_stress.py`).
- **Cause 2, over the slot** (72688, found by searching 300 other scenes): a joint is at its end, the solver returned arm positions up to 45 cm off the line, and they were driven with the board in the jaws (449 N). Now such a step is not taken, and another elbow is tried first.
- **All 14 tasks** (gate H31, d5c998d7, 320 fresh scenes, `results/dip`): 319/320, slot 60/60, worst 41 N, no contact between own links; H31 holds in full. That gate says nothing about the fault itself: with the rule off its slot scenes were as good. Cause 2 was fixed after it; since then 140 of 140 runs over all 14 tasks came out exactly as in H31's code, on spent scenes, no gate.
- **The two misses:** 79672 jams with either code. **79891 is my detour's fault:** it arrives sideways level with the board's upper edge and knocks it askew. The old code succeeded there, pushing 187 N.
- **Limits:** the rule knows the table, not the things on it. Nothing breaks in the simulator. The noise model is assumed. A 41 N push for 50 ms is still a push.

# The detour comes from above (2026-12-29, simulation, CPU, $0; PLAN amendment 21)

**Where the arm goes round, the hand now goes straight up, across at a safe height and straight down. The scene lost by the last fix (79891) is solved again.** [M] Gate H33, d369f459, `results/over`, seeds 75400-699 (slot, pour), 7T380-389, 78780-789. H33 (a), (c), (d) hold; **(b) fails: one pour scene pushes 134 N.**

| fresh scenes, realistic noise | success | worst push, 50 ms | scenes with a detour | over 20 mm sideways while low |
|---|---|---|---|---|
| slot | 296/300 | 53 N | 4 | 0 |
| pour | 299/300 | 134 N | 56 | 0 |
| all 14 tasks x 10 | 140/140 | 42 N | 3 | 0 |

- **Against the code before** (a99e63ff) on the 60 slot and pour scenes with a detour: 59 solved by both, the same ones. So in these scenes the change gains nothing and loses nothing; its gain is shown in 79891 (known before) and in the random moves: over 20 mm sideways in 4 of 89 detours, before in 42 of 43 (other random moves).
- **The 134 N is another fault:** in pour 75644 the wrist lies on the table while the cup is turned; the code before does the same (113 N) and fails too. The planner finds no better elbow (`path_again` found nothing). Not fixed.
- The four slot misses (75456, 75481, 75482, 75493) had no detour, so the code is the same there. 296 is lower than the 298 and 300 of 300 seen before: other scenes.
- **Limits:** about 1 in 20 random detours still goes sideways while low (nothing better found). With a part in the hand the way across is not searched. Ordinary joint moves that need no detour also go sideways while low: 18 of 405 by more than 40 mm (`sweeps.py`); no scene known to be lost by it, not changed.
