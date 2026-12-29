# Library v7.2: what changed against v7.1 (frozen in v71/)

v7.1 plus the changes the Franka needs, made by the embodiments session (`claude/embodiments-ur5e`, `handover/onto-v7.1.patch`, commit 84bcbe93), plus two corrections made here (rows "here"). Use it with `--lib v72` in `run_trials10.py`.
**On the SO-101 and the UR5e nothing changes**: every new step first asks whether the robot offers the call it needs. On those two, v7.1 and v7.2 are the same in every event of every run (SO-101 300 of 300 gate runs, UR5e 70 of 70).

| Change | What | Works when the robot offers |
|---|---|---|
| 4 | `reorient`: elbow first, or one spin in place, so that a 90 deg turn is possible and ends with the wrist high | `postures`, `take_posture` |
| 5 | `move_object`: turn the other way round if that leaves the joints more room | `room` |
| 6 | a pouring cup is gripped so that its rim stays clear of a wide palm | (hand's shape: asked of every robot, changes nothing for a slim one) |
| 7, 8 | plates with short pads: rim hooked deeper; leaned on the rack, then gripped by the flat brim | (pads under 2 cm tall) |
| 9 | plates and cups gripped with 6 N per finger and set down until it is felt; `pick_for(..., force=N)` | `grip_limit`, `push_until` |
| 10 | the second grip on the plate stops when it touches something and tries another angle | `push_until` |
| 11, 13 | the whole hand stays clear of the part's neighbours; a part gripped askew squares up in the jaws. Only together | `postures` |
| 12 | a turn that would end with the wrist low is planned backwards | `plan_turn`, `play_turn` |
| **here** | Change 11 is left out for a part inside an open box, where v7 has a rule of its own (each finger midway between part and wall). With both, the wide hand turned away from the open lid and pushed a finger into the box's wall. Franka, slidebox, 30 new scenes: v7.1 30, patch as delivered 27, v7.2 30 | `postures` |
| **here** | `slide`, `turn` and `move_along` grip with the hand's usual force again. In the patch the 6 N for a dish stayed on: after the pot the Franka held the knob with 6 N instead of 20. In the scenes run it made no difference to the result; that a heavy lid could slip at 6 N is a guess | `grip_limit` |

What each call must do: `CONTRACT.md` on that branch, last section. The Franka's robot layer itself (`twofinger.py`, `panda.py`) is not part of this library; it stays on that branch.

## Measured (simulation, `results/v72/`, how: `v72/check/README.md`)
| | v7.1 | patch as delivered | v7.2 |
|---|---|---|---|
| SO-101, 15 tasks x 20 gate scenes | 300 of 300 | same in every event | **same in every event** |
| SO-101, 15 tasks x 20 scenes never used before | 292 of 300 | same in every event | not run again |
| SO-101, Gemma's six programs with the retry on, 150 scenes | 147 | same in every event | not run again |
| UR5e, 14 tasks x 5 new scenes | 55 of 70 | same in every event | **same in every event** |
| **Franka, 8 tasks x 20 new scenes**, with force noise | **136 of 160** | 159 | **159** |
| of these: rack / pour | 1 / 15 of 20 | 19 / 20 | 19 / 20 |
| hardest push in them | 114 N | 67 N | 70 N |
| Franka, toolcaddy, 10 new scenes | not run | 10 | 10 |
| Franka, tasks never run on it before, 10 scenes each: slidebox / chest / stove / corner / toybox | 9 / 6 / 9 / 10 / 0 | 6 / 7 / 8 / 10 / 0 | 9 / 7 / 8 / 10 / not run |

Know before you use it:
- `force=` does nothing, without a word, on a hand that cannot limit its force (SO-101, UR5e).
- Changes 11 and 13 ask for `postures` where they mean "a hand much wider than its grip". A third arm with a spare joint and a slim hand would get them too.
- **Not repaired, older than the patch:** v7 and v7.1 themselves assume a five-joint arm in one place, folding away around an obstacle (`fold`, `_run_joints` in `core.py`). On the Franka that ends some box-lid scenes with "q must be a joint vector of 8 numbers". The toybox program does not find its parts on the Franka either.
