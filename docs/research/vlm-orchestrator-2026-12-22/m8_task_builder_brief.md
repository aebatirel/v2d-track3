# Brief for the sealed task builder (milestone 8), committed verbatim before the agent starts

You are building four NEW simulated tabletop manipulation tasks for a robot-learning study. Another part of the
study will test, later, whether a code-writing model can solve tasks it has never seen. You must therefore work
only inside `/home/user/v2d-track3/sealed/m8_tasks/`, and keep everything you build there.

**Rules**
- Do not read anything under `/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/` except
  `harness4.py`, `run_trials4.py`, `specs3/rack.md` (the task-text format) and `specs3/common.md`. In particular do
  not read any `lib*` folder, `programs*/`, `specs4/`, `specs5/`, `specs6/`, `probes/`, `PLAN.md`, `results/` or `runs/`, nor the repository's
  `STATUS.md`, `docs/work-log.md` or its git history. The repository's `CLAUDE.md` says to start with `STATUS.md` and to update the log: **not for this job**,
  because they describe the library. You are not told what library the model will use, and must not try to find out.
- You may read the earlier sealed tasks in `/home/user/v2d-track3/sealed/m4_tasks/` (`tower.py`, `drawer.py`, `sorter.py`) and
  `/home/user/v2d-track3/sealed/m5_tasks/` (`toybox.py`, `bridge.py`, `stove.py`, `corner.py`), their `.md` texts and oracles, for the module
  contract and style. They are no longer held out.
- This machine has 4 CPUs and other runs share it: use at most 2 worker processes at a time, and `OMP_NUM_THREADS=1`, `MUJOCO_GL=egl`,
  `PYTHONDONTWRITEBYTECODE=1`.
- The simulation kit is at `/home/user/aebatirel/so101-home/v2d_demo` (read-only: never write there). Its tasks
  (`sim/mug.py`, `sim/lid.py`, `sim/pour.py`, `sim/slot.py`, `sim/rack.py`) show the scene, building and scoring
  style; `sim/scene.py` and `sim/tasks_common.py` hold the shared builders (camera, table, robot, rings, cups). You
  may import and reuse anything from the kit.
- Do not commit or push with git. Write files only; the study's main session commits your folder unread.
- Never put secrets anywhere.

**The twelve existing tasks and their step kinds** (your tasks must be different tasks):
mug into a basket with its handle pointing +x (placing with an orientation); a lid off a pot by its knob and back
(lifting a lid by its knob, covering); pouring beads from one cup into another (pouring by tilting); a slotted
board onto a slotted board (inserting a thin edge into a slot); a plate into a dish rack (standing a flat round part
on its edge in a gap); three square blocks stacked by size (stacking); a drawer pulled open by its knob, a marker put
in, the drawer pushed closed (pulling and pushing a slide by its knob, placing inside); a cube and a cylinder put
through their own holes of a shape-sorter lid (putting a shape through a matching hole); a toy put into a lidded square box and the lid put back lined
up (covering with an orientation); two blocks set up as pillars and a plank laid across them (laying a part across two others); a pot set on a burner
and a stove knob turned to a mark (turning a knob to an angle); a wide box pushed into the corner of a fence and a block put on it (pushing against walls).

**What to build**: four tasks, each a module `/home/user/v2d-track3/sealed/m8_tasks/<name>.py` (lower-case name)
that `harness4.py` can run (read its docstring for the module contract: `sample_scene`, `build`, `finish`,
`FAILURES`, `METRICS`, `SETTLE`, `SKILL`), plus for each:
- `<name>.md`: the task text in the format of `specs3/rack.md` (scene ranges, scoring, failure labels, the
  measurements reported). There is no video for these tasks: say "`sk` is empty" instead of the video section.
- `oracle_<name>.py`: a program that solves the task using the simulator's ground truth (run with
  `run_trials4.py --oracle`), only to show the task is feasible for this arm and gripper. It must reach >= 16/20 on
  the task's dev seeds. It may use the kit's `actions2` library (see its docstrings) with true poses.
- Tasks 1 and 2 are **near**: every physical step is one of the step kinds above, but with new objects, a new
  goal or a new combination of steps; not one existing task with only its sizes or layout changed.
- Tasks 3 and 4 are **far**: at least one physical step of a kind none of the twelve has (for example a hinged lid or door turned about its hinge, a ring hung
  on a hook, a lever flipped, a lying part stood upright, a part swept into a tray; or another of your choice). Different from each other.
- For all four: everyday tabletop manipulation feasible for the SO-101 (5 joints + a parallel gripper, reach about
  35 cm), seen by the fixed RGB-D camera of the other tasks, with randomised scenes (sizes, positions, physics
  within ranges) and an honest physical success test read only in `finish`; each needs at least two distinct
  physical steps; plausible failure labels like the kit tasks' (`perception`, `unreachable`, `grasp_miss`,
  `dropped`, ... and task-specific ones), scored by `finish`.
- Check each scorer with a few deliberately wrong programs (for example doing nothing, or one step wrong) on a few
  dev seeds, and keep them in `scratch/`.
- Seeds: task 1 practice 88000-88002, dev 88100-88119, final 88200-88299; task 2: 89000 / 89100 / 89200; task 3:
  84000 / 84100 / 84200; task 4: 85000 / 85100 / 85200. Make `sample_scene` deterministic from the rng it gets.
  Never run the final seeds.
- Run each oracle on its 20 dev seeds and write `/home/user/v2d-track3/sealed/m8_tasks/REPORT.md`: the four task
  names, one line each, each task's label (near or far) with one line of why, the exact commands you ran, the
  oracle results per task (successes / 20 and the failure labels), the wrong-program checks, and anything you could
  not make work. Then `MANIFEST.sha256` (sha256sum of every file you wrote).

When you report back, give ONLY: the four task names with their labels (near or far), the oracle results, and
whether everything is in place. Do not describe the tasks' contents, objects or steps in your reply.
