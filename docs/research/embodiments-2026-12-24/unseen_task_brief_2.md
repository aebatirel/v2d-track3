# Brief 2: two new tasks with reference programs (SO-101, simulation)

Build two tabletop manipulation tasks for the simulated SO-101 arm, and one reference program for each on library v5.
Work only in the folder named in your instructions (create it). CPU only, no model API calls,
no installs, no commits or pushes.

Read:
- `docs/research/vlm-orchestrator-2026-12-22/harness4.py` (its docstring is the task module contract), `run_trials4.py`,
  `lib5/API_v5.md`, `programs5/*.py`;
- `sealed/m4_tasks/tower.py`, `drawer.py`, `sorter.py` as examples of the contract;
- the kit, read-only: `/home/user/aebatirel/so101-home/v2d_demo` (`sim/scene.py`, `sim/tasks_common.py`).

Do NOT read or list `sealed/m5_tasks/`, `docs/research/embodiments-2026-12-24/`, other `docs/research/unseen-tasks*` folders, or the specs5, runs or results folders
of the vlm-orchestrator work, STATUS.md or docs/work-log.md. Change nothing outside your folder.

The tasks:
- everyday manipulation from the theme in your instructions, clearly different from the existing ten (mug into basket, lid off and on, slot assembly, pour,
  plate into rack, tower of blocks, drawer, shape sorter, ring stacker, plank bridge) and from each other; no renamed variant;
- at least one of your two tasks must need more than gripping a part by its sides and setting it down (for example pushing, sliding,
  tilting, turning, an edge or handle grip, or working around another part);
- each needs at least two steps that depend on each other or a real placement constraint; success is checked from the
  final physical state with tolerances that a sloppy result fails, and doing nothing must fail;
- randomise poses, sizes, masses and friction, with the same camera calibration error as the example tasks;
- parts at most 7.5 cm across where they are gripped; no parts or features under 3 mm;
- choose them for being natural and doable with the documented library, not to show off or to avoid any library feature.

Each program (`<task>_prog.py`, `from lib5 import *`, `run(r, sk)`) uses only the documented API, never ground truth.
Develop only on the development seeds in your instructions. When satisfied, gate each task ONCE on the 20 gate seeds given there.
Bar: 18/20. If a gate fails, fix and gate again on the next 20 seeds after it; keep and report every gate. Never use seeds
79000-79999. If a task cannot reach the bar, replace the task and say so.

Use `run_trials4.py --task <module> --program <prog> --n .. --seed0 .. --workers 2 --out <dir>` with MUJOCO_GL=egl. Another builder shares the machine (4 cores): never
use more than 2 workers in total. Keep commands under two minutes each (background longer ones). Also check that an idle program scores 0 on 5 scenes.

Deliver in the folder: `<task>.py` (its file name must not be the name of a kit task module), `<task>_prog.py`, `<task>.md` (what the task is, success rule, randomisation), the gate
outputs, `gate_code.sha256` (checksums taken before the gates), and `REPORT.md` (every gate with its count, what you tried and dropped). In your final message do not describe the
tasks: give only the file names, the seeds used, and the gate counts.
