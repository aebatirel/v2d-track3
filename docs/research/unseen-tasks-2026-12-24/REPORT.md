# Report: two new tasks with reference programs (2026-12-24)

CPU only, no model calls. Runs: `run_trials4.py --workers 4`, `MUJOCO_GL=egl`, defaults (60 s simulated, 180 s wall).

## Gates (every gate run; bar 18/20)

| task | seeds | success | failures | output |
|---|---|---|---|---|
| `ring_stacker` | 78500-78519 | **19/20** | 78511 `not_threaded` | `gate_ring_stacker_78500/` |
| `bridge` | 78600-78619 | **20/20** | none | `gate_bridge_78600/` |

Each task was gated once. The task modules and programs were not changed after the gates started (`gate_code.sha256`,
checked afterwards). Idle program: 0/5 on both (seeds 78000-78004, 78100-78104; `idle_*/`).

The gate failure (78511): the look at the second ring in the jaws returned 24 points where the library needs 25, so
the ring was lowered without being centred and landed on the peg's tip. Development seed 78022 failed the same way.
It is a known weakness and was left in.

## Development (outputs in `dev/`)

Task parameters and programs both changed between rounds, so the counts are not comparable as one series.

| round | `ring_stacker` | `bridge` |
|---|---|---|
| 1 | 0/8 (78000-) | 0/8 (78100-) |
| 2 | 3/8 (78000-) | 4/8 (78100-) |
| 3 | 5/8 (78000-) | 8/12 (78100-) |
| 4 | 8/12 (78000-) | 13/14 (78100-) |
| 5 | 11/14 (78000-) | not run |
| 6 | 14/16 (78000-) | 11/16 (78100-) |
| 7 | 27/28 (78000-) | 26/28 (78100-) |
| 8 | 31/32 (78028-) | 29/32 (78128-) |
| 9 (the gated code) | 31/32 (78060-) | 30/32 (78160-) |

Round 9 is the best development estimate of the gated code: 97 % and 94 %. The bridge gate's 20/20 is on the lucky
side of that.

### Errors in the task modules, fixed
- ring_stacker: too many contacts crashed the simulator (rings now rest on four feet); the peg reached below the
  table, so the stand rocked.
- bridge: the bodies' centre of mass was unset, which threw the parts about.

### Task parameters eased during development
These changes made the tasks easier for this arm and library; the success rules' tolerances were never changed.
- ring_stacker: rings from 56-64 / 42-48 mm to 48-54 / 36-41 mm across (the grasp check rejected wide rings); ring
  height from 16-20 to 18-21 mm; hole clearance from 4.5-5.5 to 5.5-6.5 mm; peg tip from 50-58 to 52-58 mm.
- bridge: free table between plank and pillars from 3.5 to 5.5 cm; plank length from 125-140 to 132-145 mm, width from
  26-32 to 25-30 mm, thickness from 14-18 to 20-24 mm (the grasp check rejected thin planks).

### Tried in the programs and dropped
- ring_stacker: lowering without looking at the held ring, stiff or compliant (it often landed on the peg's tip);
  gripping 8 mm or 3 mm above the ring's bottom (5 mm is used).
- bridge: placing the moved pillar only square to the arm's reach (the hand hit the other pillar or the plank);
  looking at the held plank with a higher grip (more grasp misses).

No task idea was built and then replaced.

## Notes on validity
- To diagnose failures I read parts of the library's source (`lib5/__init__.py`: `put`, `lower`'s callers, the held
  look, `pick_for`'s grip height; `actions2/skills.py`: `grasp_z`), beyond the documented API. The programs call only
  documented functions and fields, but the values for `pads_above` and the use of `look` on a `place_at` place were
  informed by that reading.
- Both programs were written after reading the eight existing reference programs, as the brief asks.
- Neither program reads ground truth. Development used the scorer's labels and measurements, and for ring_stacker
  the true poses over time on seeds 78003 and 78005-78007.
