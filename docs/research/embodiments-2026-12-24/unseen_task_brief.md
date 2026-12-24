# Brief: two new tasks with reference programs (SO-101, simulation)

Build two tabletop manipulation tasks for the simulated SO-101 arm, and one reference program for each on library v5.
Work only in `/home/user/v2d-track3/docs/research/unseen-tasks-2026-12-24/` (create it). CPU only, no model API calls,
no installs, no commits or pushes.

Read:
- `docs/research/vlm-orchestrator-2026-12-22/harness4.py` (its docstring is the task module contract), `run_trials4.py`,
  `lib5/API_v5.md`, `programs5/*.py`;
- `sealed/m4_tasks/tower.py`, `drawer.py`, `sorter.py` as examples of the contract;
- the kit, read-only: `/home/user/aebatirel/so101-home/v2d_demo` (`sim/scene.py`, `sim/tasks_common.py`).

Do NOT read or list `sealed/m5_tasks/`, `docs/research/embodiments-2026-12-24/`, or the specs5, runs or results folders
of the vlm-orchestrator work, STATUS.md or docs/work-log.md. Change nothing outside your folder.

The tasks:
- everyday manipulation, clearly different from the existing eight (mug into basket, lid off and on, slot assembly, pour,
  plate into rack, tower of blocks, drawer, shape sorter) and from each other; not a renamed or trivial variant;
- each needs at least two steps that depend on each other or a real placement constraint; success is checked from the
  final physical state with tolerances that a sloppy result fails, and doing nothing must fail;
- randomise poses, sizes, masses and friction, with the same camera calibration error as the example tasks;
- choose them for being natural and doable with the documented library, not to show off or to avoid any library feature.

Each program (`<task>_prog.py`, `from lib5 import *`, `run(r, sk)`) uses only the documented API, never ground truth.
Develop on seeds 78000-78099 (first task) and 78100-78199 (second). When satisfied, gate each ONCE on 20 fresh scenes:
78500-78519 and 78600-78619. Bar: 18/20. If a gate fails, fix and gate again on the next 20 (78520-, 78620-); keep and
report every gate. Never use seeds 79000-79999. If a task cannot reach the bar, replace the task and say so.

Use `run_trials4.py --task <module> --program <prog> --n .. --seed0 .. --workers 4 --out <dir>` with MUJOCO_GL=egl. Keep
commands under two minutes each (background longer ones). Also check that an idle program scores 0 on 5 scenes.

Deliver in the folder: `<task>.py`, `<task>_prog.py`, `<task>.md` (what the task is, success rule, randomisation), the
gate outputs, and `REPORT.md` (every gate with its count, what you tried and dropped). In your final message do not describe the
tasks: give only the file names, the seeds used, and the gate counts.
