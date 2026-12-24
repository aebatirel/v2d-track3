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
