# Milestone 5 sealed tasks: report

Written 2026-12-24 by the sealed-task subagent. Machine: this cloud session's container (4 CPUs, CPU rendering
with `MUJOCO_GL=egl`), MuJoCo 4.2.0, numpy 2.5.3. Code version: the files in this folder as listed in
`MANIFEST.sha256`. Per the brief, nothing was committed. The main session commits the folder.

## The four tasks

| Task | Label | Module, text, oracle | Seeds (practice / dev / final) | One line |
|---|---|---|---|---|
| `toybox` | near | `toybox.py`, `toybox.md`, `oracle_toybox.py` | 98000-98002 / 98100-98119 / 98200-98299 | Take a square lid off a toy box by its knob, put a toy block into the box, and put the lid back on lined up so it seats, without dragging the box. |
| `bridge` | near | `bridge.py`, `bridge.md`, `oracle_bridge.py` | 99000-99002 / 99100-99119 / 99200-99299 | Move one of two pillars so that a plank can span them with a clear gap of at least 4 cm, then lay the plank across both pillar tops. |
| `stove` | far | `stove.py`, `stove.md`, `oracle_stove.py` | 86000-86002 / 86100-86119 / 86200-86299 | Put a pot onto the burner of a fixed toy stove and turn the stove's rotary knob until its pointer faces a red mark. |
| `corner` | far | `corner.py`, `corner.md`, `oracle_corner.py` | 87000-87002 / 87100-87119 / 87200-87299 | Push a box too wide to grasp over the table into the corner of a fixed L-shaped fence, flush with both walls, then put a small box on top of it. |

Why each label:
- `toybox`, near: every step is an existing kind. Lifting a lid by its knob and putting it back is the pot-lid step.
  The block goes into a container, like the marker into the drawer. Seating a square lid at the right turn is
  placing with an orientation, like the mug. New are the objects (a square box with a skirted square lid) and the
  goal.
- `bridge`, near: every step is an existing kind. Moving a pillar to a chosen spot is placing with orientation;
  laying the plank onto the two pillar tops is stacking. New are the objects, the goal (the result must span a
  gap) and the combination.
- `stove`, far: turning a rotary knob on a hinge to a target angle (grasping a grip bar and rotating the wrist
  about the knob's axis) is a new kind of step. The eight known steps have slides, lids and tilting, but no
  rotary control. The other step (putting a pot onto a burner) is an existing kind.
- `corner`, far: pushing an object that cannot be grasped across the table, against two walls, is a new kind of
  step. It is non-prehensile and the object's slide must be controlled. The other step (one box onto another) is
  existing stacking. It differs from `stove`: there the new step is a hinge rotation of a grasped part; here it is
  pushing a free object without grasping.

Each module follows the harness4 contract: `sample_scene(rng, cal_err=None)`, `build(s)`,
`finish(rb, d, truth, s, log, result, recorder)`, `FAILURES`, `METRICS`, `SETTLE = 0.3` and `SKILL = {}`.
`sample_scene` is deterministic from `rng`: the same seed gave the same scene twice on 20 dev seeds of each task.
All 300 seeds of each task's range sample without error (`scratch/sampletest.py`; sampling only, the final seeds
were never run). Only `finish()` reads the simulator's object state. It first holds the arm still (0.5 s, or 1 s
for `bridge`) so that the physical result must hold up on its own, and records `sim_time_s` before that hold.
All objects are within the SO-101's reach (about 12-22 cm from the base for parts to be picked, at most 22.5 cm for
the corner box's final centre) and in the fixed camera's view. The task texts follow `specs3/rack.md`, with
"`sk` is empty" in place of the video section.

## Exact commands of the reported runs

All of them were run from `/tmp` (scripts `oracle_runs/run_all.sh`, then `oracle_runs/run_two.sh` for the re-run of
toybox and corner after the last colour change, see below):

```
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m5_tasks/toybox.py --program /home/user/v2d-track3/sealed/m5_tasks/oracle_toybox.py --oracle --n 3 --seed0 98000 --workers 3 --out /home/user/v2d-track3/sealed/m5_tasks/oracle_runs/toybox_practice
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m5_tasks/toybox.py --program /home/user/v2d-track3/sealed/m5_tasks/oracle_toybox.py --oracle --n 20 --seed0 98100 --workers 4 --out /home/user/v2d-track3/sealed/m5_tasks/oracle_runs/toybox_dev
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m5_tasks/bridge.py --program /home/user/v2d-track3/sealed/m5_tasks/oracle_bridge.py --oracle --n 3 --seed0 99000 --workers 3 --out /home/user/v2d-track3/sealed/m5_tasks/oracle_runs/bridge_practice
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m5_tasks/bridge.py --program /home/user/v2d-track3/sealed/m5_tasks/oracle_bridge.py --oracle --n 20 --seed0 99100 --workers 4 --out /home/user/v2d-track3/sealed/m5_tasks/oracle_runs/bridge_dev
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m5_tasks/stove.py --program /home/user/v2d-track3/sealed/m5_tasks/oracle_stove.py --oracle --n 3 --seed0 86000 --workers 3 --out /home/user/v2d-track3/sealed/m5_tasks/oracle_runs/stove_practice
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m5_tasks/stove.py --program /home/user/v2d-track3/sealed/m5_tasks/oracle_stove.py --oracle --n 20 --seed0 86100 --workers 4 --out /home/user/v2d-track3/sealed/m5_tasks/oracle_runs/stove_dev
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m5_tasks/corner.py --program /home/user/v2d-track3/sealed/m5_tasks/oracle_corner.py --oracle --n 3 --seed0 87000 --workers 3 --out /home/user/v2d-track3/sealed/m5_tasks/oracle_runs/corner_practice
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m5_tasks/corner.py --program /home/user/v2d-track3/sealed/m5_tasks/oracle_corner.py --oracle --n 20 --seed0 87100 --workers 4 --out /home/user/v2d-track3/sealed/m5_tasks/oracle_runs/corner_dev
```

Scorer checks: `scratch/neg/run_neg.sh` (from `/tmp`). It runs the same `run_trials4.py --oracle` command with
`--n 5 --seed0 <first dev seed> --workers 4` for `scratch/noop.py` and each `scratch/neg/<task>_*.py`, writing
`scratch/neg/out_<task>_<program>`.

## Oracle results (measured, final code)

| Task | Dev seeds | Successes | Failure labels | Sim time per scene (min / median / max) |
|---|---|---|---|---|
| toybox | 98100-98119 | **20/20** (Wilson 95%: 0.84-1.00) | none | 35.7 / 36.1 / 36.9 s |
| bridge | 99100-99119 | **20/20** (0.84-1.00) | none | 25.0 / 26.1 / 28.1 s |
| stove | 86100-86119 | **20/20** (0.84-1.00) | none | 23.4 / 24.1 / 25.3 s |
| corner | 87100-87119 | **20/20** (0.84-1.00) | none | 24.1 / 26.9 / 36.7 s |

Practice seeds: 3/3 for each task (`oracle_runs/<task>_practice`). The final seeds (98200+, 99200+, 86200+,
87200+) were never run.

The oracles read true poses through `truth` and use the kit's `actions2` skills (`plan_grasp`, `pick`, `carry`,
`move_object`, `lower`, `let_go`). The stove oracle turns the knob by grasping its bar and rotating the held knob
about its axis with `move_object`. `actions2` has no pushing skill, so the corner oracle builds its pushes from the
robot wrapper's motion calls (`reach`, `move_joints`, `move_line`, `jaw`). Between pushes it re-reads the box's
true pose and pushes again, at most 6 times. The oracles show that the tasks can be done with this arm, gripper
and reach. They do not show what success rate a camera-based program can reach.

## Scorer checks with deliberately wrong programs (measured, final task code, the first 5 dev seeds each)

These are the programs in `scratch/neg/` (plus `scratch/noop.py`). Each reuses the oracle's steps with one
deliberate error.

| Program | Labels |
|---|---|
| toybox: noop | 5 × `not_placed` |
| toybox: lid off, block in, lid left on the table (`toybox_no_lid`) | 5 × `not_covered` |
| toybox: lid off, block in, lid put back turned 20 degrees (`toybox_lid_turned`) | 5 × `not_covered` (lid 6.5-7.3 mm high on its skirt, yaw error 18.5-21.4 degrees) |
| toybox: lid off and back on, block left on the table (`toybox_no_block`) | 5 × `not_placed` |
| bridge: noop | 5 × `not_placed` |
| bridge: pillar moved, plank left on the table (`bridge_no_plank`) | 5 × `not_placed` |
| bridge: plank laid between the pillars where they stand (`bridge_no_move`) | 4 × `dropped` (it falls to the table), 1 × `unreachable` (returned by the program) |
| bridge: pillars only about 3 cm apart, then the plank (`bridge_narrow`) | 5 × `gap_too_small` (gap 24.9-30.7 mm) |
| stove: noop | 5 × `not_placed` |
| stove: pot on the burner, knob left alone (`stove_pot_only`) | 5 × `not_turned` |
| stove: knob turned to the mark, pot left on the table (`stove_knob_only`) | 5 × `not_placed` |
| stove: pot 22 mm off the burner, knob right (`stove_off_burner`) | 5 × `off_burner` (21.2-22.3 mm) |
| stove: pot right, knob 30 degrees short of the mark (`stove_wrong_angle`) | 5 × `wrong_setting` (30.1-31.0 degrees) |
| corner: noop | 5 × `not_pushed` |
| corner: small box stacked, big box not pushed (`corner_no_push`) | 5 × `not_pushed` |
| corner: pushed into the corner, small box left on the table (`corner_no_stack`) | 5 × `not_placed` |
| corner: pushed against the back wall only, then stacked (`corner_back_only`) | 4 × `not_cornered` (side gap 28-59 mm), **1 success** (seed 87104) |

All labels are the intended ones except one `corner_back_only` scene. That success is real, not a scorer error.
On seed 87104 the box, turned 24 degrees at the start, slid sideways along the back wall while it was pushed
against it and ended in the corner (gaps 0.1 and 0.7 mm, turn 0.0 degrees). The scorer judges only the final
state, as it should.

## Development history (what failed and what changed)

All development used the practice and dev seeds, plus 60 extra seeds 87500-87559 (outside all assigned ranges)
for the corner oracle's robustness. Older outputs are kept in `scratch/` (`<task>_d0`, `_d1` ..., `corner_*`,
`pre_colour/`). They are the record of these iterations, not results of the final code.
- toybox: first dev run (`scratch/toybox_d0`) 16/20, 4 × `unreachable`. The oracle found no spot within reach to
  set the lid down. Its search was rewritten as a grid of spots beside the box's faces. Then 20/20
  (`scratch/toybox_d1`). The oracle's simulated time also went from about 42 s to about 36 s: it no longer folds
  the arm between steps, and it carries with less margin. Later, the knob was made light grey on a dark grey lid
  (it had been the lid's own colour), and the final runs above were repeated after that.
- bridge: two coding slips (a placeholder condition when locating the pillar's top face; a numpy float in the
  results that JSON could not write) were fixed before the first full run. First dev run 20/20
  (`scratch/bridge_d0`).
- stove: first dev run 20/20 (`scratch/stove_d0`). Afterwards the burner was made 3 mm tall instead of 2 mm, and a
  dark grey stove colour was replaced by a mid grey, so that the black burner and dark knob stand out on every
  stove. The final run (20/20) is with that code.
- corner: the hardest to make reliable.
  - First dev run (`scratch/corner_d0`) 19/20. On seed 87110 the box slid sideways during the back-wall pushes, out
    to where the side-wall push's start was out of reach (`unreachable`).
  - Pushing first in the direction where the box's sideways slide goes towards the other wall: 13/20
    (`corner_d1`, 7 × `not_cornered`; repeated short pushes left the box short of the back wall).
  - An explicit box-table contact pair (instead of the box's friction priority) with lower wall friction: 13/20
    (`corner_d2`). Reverted.
  - Side wall lengthened from 0.8 to 1.0 times the box's width (a scene change): back-wall-first 19/20 (87110
    still `unreachable`) and the slide-direction ordering 20/20 (`corner_d3_*`). On the 60 extra seeds,
    back-wall-first scored 58/60 (2 × `unreachable`) and the slide-direction ordering 55/60 (5 × `not_cornered`)
    (`corner_x60_*`).
  - The slide-direction ordering for the first push only, then the larger gap: 17/20 and 46/60 (`corner_b2_*`).
  - Final: back-wall-first, plus a fallback when a push's start is out of reach: the contact point moves along
    the box's face, up to 4 cm either way, nearer the base first. 20/20 on dev and 60/60 on the extra seeds
    (`corner_s_*`). The orderings that did worse are kept as `ORDER = 'benign'` in the oracle
    (`scratch/corner_benign.py`).
  - Finally the walls were made never the big box's colour (a white box against white walls of nearly the same
    height was hard to tell apart in renders). This change does not alter the random draws or any scene's geometry.
    The final runs above were repeated after it.

## Not working, limits, caveats

- Nothing is known to be broken. Every oracle passes all 20 dev seeds and all 3 practice seeds with the final code.
- Not tested: whether the library the study's model will use can perceive these objects. That covers a knob with
  a grip bar and a small mark, a square lid on a square box, a plank and pillars, and low fence walls. I was told
  not to find out what the library is. I looked at start and end renders from the fixed camera during development
  (`scratch/render.py`; images in the session scratchpad, not kept), including stove 86108 and corner 87107 with
  the final code. All objects are in clear view at the start, and the end frames show the finished states.
- toybox's oracle needs about 36 s of the 60 s simulated-time budget, more than the "typical 15-30 s" in
  `specs3/common.md`. That leaves room for about one retry. The other three need 23-37 s.
- corner: no pushing skill exists in the kit's `actions2`, so a program must compose pushes from motion calls. The
  box's slide depends on contact friction (box friction 0.3-0.5, used for all of its contacts). One push never
  sufficed on the dev seeds; the oracle needed 2-5 pushes (mostly 2-3), with true-pose feedback in between. A camera-based program would need
  to re-observe the box between pushes.
- stove: the knob is turned 70-140 degrees in one grasp. The wrist roll range (+-160 degrees) allows that, but a
  program that grasps the bar with an unlucky roll may need to regrasp.
- bridge: the scorer's gap is measured along the plank between the pillars' footprints. It depends on how the
  pillars are turned, so pillars placed "3 cm apart" by centre spacing measured 25-31 mm.
- Following the brief, I did not read `STATUS.md`, so as not to learn about the library. I did not update
  `docs/work-log.md`, and I did not commit or push. Nothing outside this folder was written, except scratch images
  in the session's scratchpad and the shell's background-task output files under `/tmp`. A final `git status` of
  the repository (to confirm that) also listed, by path only, changes made by others in the study's folder
  (under `lib5/`, `programs5/` and `probes/`); I did not open those files, and nothing in these tasks depends on
  them.

## Files

- `toybox.py`, `bridge.py`, `stove.py`, `corner.py`: the task modules. `toybox.md`, `bridge.md`, `stove.md`,
  `corner.md`: the task texts. `oracle_<task>.py`: the ground-truth oracles.
- `oracle_runs/<task>_practice`, `oracle_runs/<task>_dev`: `summary.json` and `trials.jsonl` of the reported runs,
  plus their logs and the two run scripts.
- `scratch/`: development and debugging scripts (renders, reach map, push tracer, scene-sampling test), the
  deliberately wrong programs and their outputs (`scratch/neg/`), and older run outputs.
- `MANIFEST.sha256`: sha256 of every file in this folder except itself.
