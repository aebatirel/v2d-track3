# Milestone 8 sealed tasks: report

Four new tasks, each with a module (`<name>.py`), a task text (`<name>.md`) and a ground-truth oracle
(`oracle_<name>.py`). All four are complete. Machine: the study's shared 4-CPU cloud container. Nothing was committed;
`MANIFEST.sha256` identifies the exact files.

| # | Name | Label | Task | Practice | Dev | Final (never run) |
|---|---|---|---|---|---|---|
| 1 | `jar` | near | pour the beads from a cup into a jar, put the cup down, put the lid on the jar | 88000-88002 | 88100-88119 | 88200-88299 |
| 2 | `slidebox` | near | slide a box's lid open, stand the block from inside on a pedestal, slide the lid closed | 89000-89002 | 89100-89119 | 89200-89299 |
| 3 | `chest` | far | swing a chest's hinged lid open, put the cube in, swing the lid shut | 84000-84002 | 84100-84119 | 84200-84299 |
| 4 | `bottle` | far | take the cube off a coaster, then stand the lying bottle upright on the coaster | 85000-85002 | 85100-85119 | 85200-85299 |

**Why these labels** (my judgement; I was not told what the library contains):
- `jar`, near: pouring by tilting and covering with a lid held by its knob are both existing kinds of step; new are the
  combined goal, the lid that starts on the table and the forced order.
- `slidebox`, near: sliding a part along a straight guide by its handle, and pick and place; new are the arrangement
  (a hidden block, a box that can be dragged) and having to undo the first step at the end.
- `chest`, far: a part turned about a horizontal hinge, so that the held knob moves on a vertical arc.
- `bottle`, far: standing up a lying part, a 90 degree turn about a horizontal axis before putting it down.

## Oracle results

| Task | Practice (3) | Dev (20) | Failure labels | Simulated time on dev |
|---|---|---|---|---|
| `jar` | 3/3 | **20/20** | none | 32.6-33.9 s |
| `slidebox` | 3/3 | **20/20** | none | 30.6-32.3 s |
| `chest` | 3/3 | **20/20** | none | 27.0-28.1 s |
| `bottle` | 3/3 | **20/20** | none | 25.0-29.2 s |

The time limit is 60 s. No trial needed a second grasp. These numbers are not an unbiased success rate: the oracles, and
in two tasks the scene ranges, were adjusted on these same dev seeds (see the next section). They show that the tasks are
feasible for this arm, which is their purpose. The oracles read true poses, so they say nothing about perception.

Commands, exactly as run by `oracle_runs/run_all.sh` (from `/tmp`, with `OMP_NUM_THREADS=1 MUJOCO_GL=egl
PYTHONDONTWRITEBYTECODE=1`), for each task `<name>` with practice seed `<P>` = 88000, 89000, 84000, 85000 and dev seed
`<D>` = `<P>` + 100:

```
R=/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py
T=/home/user/v2d-track3/sealed/m8_tasks
python3 $R --task $T/<name>.py --program $T/oracle_<name>.py --oracle --n 3  --seed0 <P> --workers 2 --out $T/oracle_runs/<name>_practice
python3 $R --task $T/<name>.py --program $T/oracle_<name>.py --oracle --n 20 --seed0 <D> --workers 2 --out $T/oracle_runs/<name>_dev
```

Outputs: `oracle_runs/<name>_{practice,dev}/`, logs beside them. No module or oracle was changed after these runs.

## Development history: earlier dev runs and what was changed

| Run (`scratch/`) | Result | What was changed next |
|---|---|---|
| `jar_d0` | 18/20, 2 `not_poured` (the arm reached only 92 degrees of tilt) | **scene:** the jar stands at 19.0-21.2 cm instead of 18.5-20.5 cm; **oracle:** lip farther in, slower pour |
| `jar_d1` | 20/20 | |
| `slidebox_d0` | 20/20 | |
| `chest_d0` | 20/20 | (before it, on practice seed 84000, shutting the lid by its knob failed: `not_closed`; the oracle now pushes it shut) |
| `bottle_d0` | 11/20: 7 `unreachable`, 1 `off_coaster`, 1 `fallen` | **scene:** the coaster stands at 24.3-26.2 cm, azimuth -35..+20 degrees, instead of 25-28.5 cm, -30..+15; **oracle:** grips higher, picks the largest pitch it reaches (72-90 degrees) |
| `bottle_d1` | 15/20, 5 `fallen` (the wrist roll went through its end stop) | **oracle:** avoids that turn |
| `bottle_d2` | 20/20 | **scene:** the coaster is 8-10 mm tall instead of 4-6 mm (a design choice after a 20/20 run) |
| `bottle_d3` | 20/20 | |

So the scenes of `jar` and `bottle` were moved to where this arm can do the task. Every scoring threshold was set
once, when its module was written, and never changed.

## Scorer checks with deliberately wrong programs

`scratch/neg/`, first 5 dev seeds each. Run with `scratch/neg/run_neg.sh`; `jar_hold_cup` and `jar_push` were added
later and run with the same command line. Results in `run_neg.log`. No wrong program was ever scored as a success (0 of
130 trials).

| Task | Wrong program | Labels (5 seeds) |
|---|---|---|
| `jar` | does nothing | 5 `not_poured` |
| | beads poured, lid left on the table | 5 `lid_off` |
| | lid on, nothing poured | 5 `not_poured` |
| | cup tilted by 60 degrees only, lid on | 5 `not_poured` |
| | poured behind the jar, lid on | 5 `spilled` |
| | lid put down 14 mm off the jar's middle | 4 `not_seated`, 1 `lid_off` (it slid off the rim) |
| | full cup still held in the air | 5 `dropped_cup` |
| | jar pushed 6 cm over the table | 5 `knocked_jar` |
| `slidebox` | does nothing | 5 `still_inside` |
| | lid left open | 5 `not_closed` |
| | lid opened and closed, block left inside | 5 `still_inside` |
| | block 13 mm off the pedestal's centre | 5 `off_centre` |
| | block let go beside the pedestal | 5 `dropped` |
| | lid pulled 3.5 cm past its end stop | 5 `box_moved` |
| `chest` | does nothing | 5 `not_placed` |
| | cube in, lid left open | 5 `not_closed` |
| | cube in, lid pushed to about 25 degrees only | 5 `not_closed` |
| | lid opened and shut, cube left on the table | 5 `not_placed` |
| | cube put on the table beside the chest | 5 `dropped` |
| | cube put on the shut lid | 5 `not_inside` |
| `bottle` | does nothing | 5 `not_moved` |
| | only the cube cleared | 5 `not_moved` |
| | bottle turned the wrong way round, neck down | 4 `upside_down`, 1 `fallen` (it toppled) |
| | bottle let go when pitched by 45 degrees only | 5 `fallen` |
| | bottle 18 mm off the coaster's centre | 5 `off_coaster` |
| | bottle put down with the cube still on the coaster | 4 `not_cleared`, 1 `fallen` (it toppled off the cube) |

Every label that a scorer gives by itself was produced at least once, as intended. The labels a program returns itself
(`perception`, `unreachable`, `grasp_miss`) and the harness's own `time_limit` were not checked separately.

Two wrong programs did not test what they were meant to in the first round (`run_neg_first.log`) and were corrected:
- `jar_aside` (pouring 7.5 cm to the side) gave 3 `unreachable` and 2 `knocked_jar`. `jar_overshoot` replaces it. Its
  program and output folder were deleted; only the log line is left.
- `chest_on_lid` gave 5 `unreachable`, because the oracle's helper planned the cube's approach too high. The helper was
  corrected before the reported oracle runs.

## Other checks

- `scratch/sampletest.py`: `sample_scene` never failed on 3000 unrelated seeds per task (7000000-7002999).
- `scratch/ranges.py`: the ranges in the task texts match those of 2000 sampled scenes per task.
- `scratch/determinism.py`: the same seed gives the same scene (20 dev seeds per task).
- `scratch/public_look.py`: a program with the public signature (no truth) runs on the first practice seed of each task, sees
  the parts in the camera's point cloud and gets the expected label. In `slidebox` one extra cluster appeared close to
  the base (top at 17 cm), presumably the arm itself.
- The chest's lid stays where it is left: 77.9-81.4 degrees when left open, 23.2-24.7 when left partly shut.

## Limits and things to know

- **Final seeds.** No program, oracle or simulation was ever run on a final seed. But while testing the samplers I
  called `sample_scene` on the whole ranges 89000-89299, 84000-84299 and 85000-85299, which include the final seeds of
  tasks 2, 3 and 4. The only output was "no failure": no final scene was built, printed, rendered or looked at, and
  nothing was tuned on it. The final seeds of `jar` were not touched. Later checks used unrelated seeds.
- **Forbidden files.** None was read. Once, while saving renders to the session's shared scratchpad, I listed that
  directory and saw the names of other sessions' files, some of which look related to the library. I opened none; all
  four designs were already fixed. I moved my own files out of there.
- **No perception-based solution was tried**, so how hard the tasks are from the camera is not known. The block in
  `slidebox` is hidden until the lid is open: a program has to look a second time.
- `bottle` is the tightest for reach: the gripper can point outwards near the table only from about 24 cm, and an
  exactly vertical grasp of the cube ends at about 26 cm (`scratch/reach4.py`). The oracle lets the bottle go leaning
  by 1-4 degrees and it rocks upright.
- The chest and the coaster are fixed to the table; the box of `slidebox` is not.
- Nothing asked for in the brief was left out.
