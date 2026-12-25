# Builder B: two tasks (desk, workshop and packing), 2026-12-25

Files: `toolcaddy.py`, `toolcaddy_prog.py`, `toolcaddy.md`; `driverstand.py`, `driverstand_prog.py`, `driverstand.md`;
`idle_prog.py`; gate outputs in `gate_*/` and `gate_*.log`; idle runs in `idle_*/`; `gate_code.sha256` (taken before the
gates, checked unchanged after them). All runs: `run_trials4.py`, MUJOCO_GL=egl, 2 workers, default limits.

## Gates (every gate run)

| Task | Seeds | Result | Failures |
|---|---|---|---|
| toolcaddy | 78900-78919 | **20/20** | none |
| driverstand | 78950-78969 | **19/20** | 78956 `grasp_miss` |

Each task was gated once; both reached the bar of 18/20. No second gate was run. The task and program files have not
been changed since. The idle program scores 0/5 on both (seeds 78360-78364, 78430-78434).

## Development (seeds 78360-78429 and 78430-78499 only)

The task module of toolcaddy was changed during development as well as its program, so its earlier counts are not on
the same scenes as the later ones, and the final task was tuned until this program could do it.

toolcaddy, in order: 4/8, 9/16, 18/24 (2 of the failures: no scene found by the sampler), 30/40, 22/30 (a repeat with
more measurements printed), 33/40, 40/40, 27/30, 38/38 and 31/32, last version 32/32 (78398-78429) and 38/38
(78360-78397).
- Program faults fixed: the hand swept over the handle bar when swinging out from the folded arm; it grazed the bar when
  leaving; the tin caught a post on the way in; skewed grasps of the bar; the caddy read as a `rack` in some looks.
- Task changes: tin made clearly longer than wide; caddy and shelf nearer the base (at 21 cm the hand could not stay
  upright at bar height); more room between the parts; bar and shelf made lower (the arm could not rise straight off
  the bar over the shelf and dragged the caddy 10-20 mm); wider azimuth ranges, so that the sampler finds a scene.

driverstand: 8/8, 60/62, 67/70, last version 70/70 (all 70 development seeds). The stand's distance (23.2-25.8 cm) was set
from a reachability scan before the first program run; the task was not changed after that.
- Program faults fixed: the turn left the shaft leaning 4 deg sideways; sideways corrections did not take effect until
  the hand was allowed to turn a little with them (`w_rot=0.03`).

No task was dropped.

## Things to know

- During development, scratch scripts read the simulator's true poses and contacts to find causes. The programs do not:
  they use only `see`, `r.look`, the encoders and the sizes given in the task descriptions.
- `driverstand_prog.py` uses the calibrated camera's nominal xy position (0.22, -0.30), which the kit defines but
  `API_v5.md` does not state. Both programs set the first joint (pan) of the documented `HOME` vector to turn the arm
  while folded. Everything else is documented in `API_v5.md`, `API_v2.md` or `API.md`.
- The library's source was read as well as its documentation.
- Both tasks' ranges were chosen so that the library and the arm can do them; a failure of another program is then
  unlikely to be the arm's reach, but these are not samples of arbitrary tasks.
- The toolcaddy program is long (166 lines): the direct way with `pick_for` and `put` alone did not work reliably.
- A process listing on the shared machine showed the other builder's module name once, after both tasks here were
  chosen and written. Nothing else of that work was seen.
