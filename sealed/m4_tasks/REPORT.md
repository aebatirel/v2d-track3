# Milestone 4 sealed tasks: report

Written 2026-12-23 by the sealed-task subagent. Machine: this cloud session's container (4 CPUs, CPU rendering
with `MUJOCO_GL=egl`), MuJoCo 4.2.0, numpy 2.5.3. Code version: the files in this folder as listed in
`MANIFEST.sha256`. Per the brief, nothing was committed. The main session commits the folder.

## The three tasks

| Task | Module, text, oracle | Seeds (practice / dev / final) | One line |
|---|---|---|---|
| `tower` | `tower.py`, `tower.md`, `oracle_tower.py` | 95000-95002 / 95100-95119 / 95200-95299 | Stack three square blocks of different widths into one tower, widest at the bottom and narrowest on top, centred, standing on its own. |
| `drawer` | `drawer.py`, `drawer.md`, `oracle_drawer.py` | 96000-96002 / 96100-96119 / 96200-96299 | Pull a cabinet's drawer open by its knob, put a marker lying on the table into it (it fits only across), and push the drawer closed without dragging the free-standing cabinet. |
| `sorter` | `sorter.py`, `sorter.md`, `oracle_sorter.py` | 97000-97002 / 97100-97119 / 97200-97299 | Put a cube and a cylinder into a shape-sorter box through the lid hole of each one's own shape; the cube must be turned to line up with its square hole (2 mm clearance per side). |

Each module follows the harness4 contract: `sample_scene(rng, cal_err=None)` (deterministic from `rng`; all 300
seeds of each task's range 95000-95299 / 96000-96299 / 97000-97299 sample without error), `build(s)`,
`finish(rb, d, truth, s, log, result, recorder)`, `FAILURES`, `METRICS`, `SETTLE = 0.3` and `SKILL = {}`. Only
`finish()` reads the simulator's object state. It first holds the arm still for a while (1 s for tower, 0.5 s for
the others) so that the physical result must hold up on its own, and records `sim_time_s` before that hold.
New object kinds: square blocks of graded sizes; an articulated cabinet with a drawer on a slide joint (a child
body: end stops, dry friction, damping) and a knob; a marker; a shape-sorter box with a round (20-gon) and a
square hole with bevels; a cube and a cylinder. Visuals are the collision geoms (no mesh tools were available).

## Exact commands of the reported runs

All of them were run from `/tmp` (any working directory works):

```
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m4_tasks/tower.py --program /home/user/v2d-track3/sealed/m4_tasks/oracle_tower.py --oracle --n 3 --seed0 95000 --workers 2 --out /home/user/v2d-track3/sealed/m4_tasks/oracle_runs/tower_practice
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m4_tasks/tower.py --program /home/user/v2d-track3/sealed/m4_tasks/oracle_tower.py --oracle --n 20 --seed0 95100 --workers 2 --out /home/user/v2d-track3/sealed/m4_tasks/oracle_runs/tower_dev
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m4_tasks/drawer.py --program /home/user/v2d-track3/sealed/m4_tasks/oracle_drawer.py --oracle --n 3 --seed0 96000 --workers 2 --out /home/user/v2d-track3/sealed/m4_tasks/oracle_runs/drawer_practice
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m4_tasks/drawer.py --program /home/user/v2d-track3/sealed/m4_tasks/oracle_drawer.py --oracle --n 20 --seed0 96100 --workers 2 --out /home/user/v2d-track3/sealed/m4_tasks/oracle_runs/drawer_dev
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m4_tasks/sorter.py --program /home/user/v2d-track3/sealed/m4_tasks/oracle_sorter.py --oracle --n 3 --seed0 97000 --workers 2 --out /home/user/v2d-track3/sealed/m4_tasks/oracle_runs/sorter_practice
MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py --task /home/user/v2d-track3/sealed/m4_tasks/sorter.py --program /home/user/v2d-track3/sealed/m4_tasks/oracle_sorter.py --oracle --n 20 --seed0 97100 --workers 2 --out /home/user/v2d-track3/sealed/m4_tasks/oracle_runs/sorter_dev
```

## Oracle results (measured, final code)

| Task | Dev seeds | Successes | Failure labels | Sim time per scene (min / median / max) | Wall time, 20 scenes, 2 workers |
|---|---|---|---|---|---|
| tower | 95100-95119 | **20/20** (Wilson 95%: 0.84-1.00) | none | 25.9 / 26.9 / 28.9 s | 13.3 s |
| drawer | 96100-96119 | **20/20** (0.84-1.00) | none | 30.4 / 31.0 / 31.6 s | 9.7 s |
| sorter | 97100-97119 | **20/20** (0.84-1.00) | none | 28.7 / 30.3 / 30.9 s | 14.4 s |

Practice seeds: 3/3 for each task (`oracle_runs/<task>_practice`). The final seeds (95200+, 96200+, 97200+) were
never run.

The oracles read true poses through `truth` and use the kit's `actions2` skills (`plan_grasp`, `pick`, `carry`,
`move_object`, `lower`, `let_go`, `check_holding`). They show that the tasks can be done with this arm, gripper and
reach. They do not show what success rate a camera-based program can reach.

## Scorer checks with deliberately wrong programs (measured, final task code, 6 dev seeds each)

These are the programs in `scratch/neg/`. Each reuses the oracle's steps with one deliberate error. Every one
was scored with the intended label:

| Program | Labels |
|---|---|
| tower: noop | 6 × `not_stacked` (levels 1) |
| tower: narrowest onto the widest, then the middle one on top (`tower_wrong`) | 6 × `wrong_order` |
| tower: middle block 13 mm off centre (`tower_offset`) | 6 × `off_centre` (off_mid 12.8-14.7 mm) |
| tower: only the middle block stacked (`tower_half`) | 6 × `not_stacked` (levels 2) |
| drawer: noop | 6 × `not_placed` |
| drawer: marker in, drawer left open (`drawer_noclose`) | 6 × `not_closed` |
| drawer: marker put in lengthwise, then closed (`drawer_lengthwise`) | 5 × `dropped` (pushed out onto the table), 1 × `cabinet_moved` |
| drawer: pull 3 cm past the end stop (`drawer_yank`) | 5 × `cabinet_moved` (25-42 mm), 1 × `unreachable` (returned by the program) |
| sorter: noop | 6 × `not_inserted` |
| sorter: each piece over the other's hole (`sorter_swap`) | 6 × `stuck` (neither piece passes) |
| sorter: cube over the round hole, turned 45 degrees (`sorter_cube_round`) | 6 × `stuck` |
| sorter: cylinder right, cube turned 20 degrees off its hole (`sorter_noturn`) | 6 × `stuck` (cylinder in, cube on the lid) |

The three noop runs all wrote to `scratch/neg/out_noop`, so only the sorter's output is still there. The other
outputs are in `scratch/neg/out_<program>`.

## Development history (what failed and what changed)

All development used the practice and dev seeds only.
- tower, first dev run: 18/20. Seeds 95101 and 95103 failed because the joint-space move from the folded arm to the
  next pre-grasp, and the fold after a release, swept the gripper low over the tower and knocked the middle block
  off. The fix was in the oracle: it now goes to the pre-grasp's xy at 8.8 cm height first, and backs away 6 cm
  towards the base before folding. In the scene, the free table between blocks went from 3.5 to 4.5 cm. In the
  scorer, an upside-down block now counts as flat (blocks are symmetric), and a moved block that ends upside down
  is labelled `toppled` (it fell over) rather than `dropped`. After this, 20/20.
- drawer: the drawer's inertia failed to compile on seed 96002 and was replaced by the box formula. A knob grasp
  missed because the pre-grasp was inside the cabinet top; the pre-grasp is now above the cabinet. On 4 dev seeds
  the cabinet was dragged 15-30 cm by the opening moving jaw, which hooked the cabinet top's front edge. Now the
  oracle lets go with a smaller opening and lifts 5.5 cm, and places the marker with room on the moving jaw's
  side. Result: 20/20. The marker's length was then tied to the drawer's run (run + 0.6-1.2 cm) and the cabinet's
  width to the marker (+3.1-4.1 cm). That keeps "does not go in lengthwise" true in every scene. The final code
  scored 20/20 again.
- sorter: first dev run 19/20. Seed 97101's cube grasp slipped, and the retry's joint-space approach shoved the box
  16 cm. The oracle now comes in from above and opens 12 mm wider. The pieces' spacing went to at least 6 cm from
  the box and 9 cm apart, and their range widened to 12-21 cm and azimuths -70 to +40 degrees (otherwise one seed
  in 300 had no valid scene). One intermediate run crashed on seed 97104 with "no scene" before that widening. After
  this, 20/20.
- Older run outputs, from earlier code versions, are kept in `scratch/<task>_p0`, `_d0` ... `_d3` as the record of
  these iterations. They are not results of the final code.

## Not working, limits, caveats

- Nothing is known to be broken. The oracles pass on all dev seeds with the final code.
- Not tested: whether the library the study's model will use can perceive these objects. That covers the
  articulated cabinet and knob, the marker lying on its side, the holes in the lid, and graded square blocks. I
  was told not to find out what the library is. I looked at start and end renders from the fixed camera, made with
  the final code (`scratch/render.py`): tower 95101, drawer 96001 and sorter 97001 (the images are in the session
  scratchpad, not kept). All objects are in clear view at the start. The end frames show the finished tower, the
  closed drawer (the marker hidden inside it) and both pieces inside the box.
- The finished tower's top is at most about 8 cm high, because the SO-101 holds its gripper vertical only up to a
  TCP height of about 10 cm (reach maps from `scratch/reach*.py`). Taller towers would not be feasible top-down.
- Each oracle uses 26-32 s of the 60 s simulated-time budget, so a camera-based program has room for one or two
  retries, but not many.
- The scorer judges after a still hold (1 s or 0.5 s), not over a longer time. The drawer's success does not
  require the marker to keep any particular orientation, only to be inside the tray. The sorter allows the box to
  be moved over the table; only tipping it over (more than 20 degrees) fails.
- Following the brief, I did not read `STATUS.md`, so as not to learn about the library. I did not update
  `docs/work-log.md`, and I did not commit or push. Nothing outside this folder was written, except scratch images
  in the session's scratchpad.

## Files

- `tower.py`, `drawer.py`, `sorter.py`: the task modules. `tower.md`, `drawer.md`, `sorter.md`: the task texts
  (format of `specs3/rack.md`; "`sk` is empty"). `oracle_tower.py`, `oracle_drawer.py`, `oracle_sorter.py`:
  the ground-truth oracles.
- `oracle_runs/<task>_practice`, `oracle_runs/<task>_dev`: `summary.json` and `trials.jsonl` of the reported runs.
- `scratch/`: development and debugging scripts (reach maps, renders, contact tracer, scene-sampling test), the
  deliberately wrong programs (`scratch/neg/`) and older run outputs.
- `MANIFEST.sha256`: sha256 of every file in this folder except itself.
