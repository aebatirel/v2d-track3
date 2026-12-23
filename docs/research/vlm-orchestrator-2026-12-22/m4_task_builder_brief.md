# Brief for the sealed task builder (milestone 4), committed verbatim before the agent starts

You are building three NEW simulated tabletop manipulation tasks for a robot-learning study. Another part of the
study will test, later, whether a code-writing model can solve tasks it has never seen. You must therefore work
only inside `/home/user/v2d-track3/sealed/m4_tasks/`, and keep everything you build there.

**Rules**
- Do not read anything under `/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/` except
  `harness4.py`, `run_trials4.py`, `specs3/rack.md` (the task-text format) and `specs3/common.md`. In particular do
  not read any `lib*` folder, `programs3/`, `PLAN.md`, `results/` or `runs/`. You are not told what library the
  model will use, and must not try to find out.
- The simulation kit is at `/home/user/aebatirel/so101-home/v2d_demo` (read-only: never write there). Its tasks
  (`sim/mug.py`, `sim/lid.py`, `sim/pour.py`, `sim/slot.py`, `sim/rack.py`) show the scene, building and scoring
  style; `sim/scene.py` and `sim/tasks_common.py` hold the shared builders (camera, table, robot, rings, cups). You
  may import and reuse anything from the kit.
- Do not commit or push with git. Write files only; the study's main session commits your folder unread.
- Never put secrets anywhere.

**What to build**: three tasks, each a module `/home/user/v2d-track3/sealed/m4_tasks/<name>.py` (lower-case name)
that `harness4.py` can run (read its docstring for the module contract: `sample_scene`, `build`, `finish`,
`FAILURES`, `METRICS`, `SETTLE`, `SKILL`), plus for each:
- `<name>.md`: the task text in the format of `specs3/rack.md` (scene ranges, scoring, failure labels, the
  measurements reported). There is no video for these tasks: say "`sk` is empty" instead of the video section.
- `oracle_<name>.py`: a program that solves the task using the simulator's ground truth (run with
  `run_trials4.py --oracle`), only to show the task is feasible for this arm and gripper. It must reach >= 16/20 on
  the task's dev seeds. It may use the kit's `actions2` library (see its docstrings) with true poses.
- Requirements for the tasks:
  - everyday tabletop manipulation feasible for the SO-101 (5 joints + a parallel gripper, reach about 35 cm),
    seen by the fixed RGB-D camera of the other tasks, with randomised scenes (sizes, positions, physics within
    ranges) and an honest physical success test read only in `finish`;
  - each different from the five kit tasks (mug into a basket with its handle pointing +x; a lid off a pot and back;
    pouring beads from one cup into another; a slotted board onto a slotted board; a plate into a dish rack);
  - varied among themselves; each needs at least two distinct physical steps (for example pick, carry, turn,
    stack, insert, push, pour, open, cover, sort); at least one uses an object kind none of the kit tasks has;
  - plausible failure labels like the kit tasks' (`perception`, `unreachable`, `grasp_miss`, `dropped`, ... and
    task-specific ones), scored by `finish`.
- Seeds: task 1 practice 95000-95002, dev 95100-95119, final 95200-95299; task 2: 96000 / 96100 / 96200; task 3:
  97000 / 97100 / 97200. Make `sample_scene` deterministic from the rng it gets.
- Run each oracle on its 20 dev seeds and write `/home/user/v2d-track3/sealed/m4_tasks/REPORT.md`: the three task
  names and one line each, the exact commands you ran, the oracle results per task (successes / 20 and the failure
  labels), and anything you could not make work. Then `MANIFEST.sha256` (sha256sum of every file you wrote).

When you report back, give ONLY: the three task names, the oracle results, and whether everything is in place. Do
not describe the tasks' contents, objects or steps in your reply.
