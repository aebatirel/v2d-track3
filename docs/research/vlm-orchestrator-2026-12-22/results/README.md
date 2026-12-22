# Results

## Gate (library v3.0, before any model run)

`gate_mug_dev/`: `programs3/mug.py` on the mug development seeds 93100-93119 (cloud CPU, 4 workers, $0).
Command (from so101-viz `v2d_demo`):

    MUJOCO_GL=egl PYTHONPATH=$PWD:<this folder> python -m sim.run_trials --task mug_lib --n 20 --seed0 93100 \
      --workers 4 --out <this folder>/results/gate_mug_dev --opt 'program="<this folder>/programs3/mug.py"' \
      strict=true time_limit=60 wall_limit=180 diagnostics=false 'api="v2"'

[M] 20/20 succeeded; placement error median 13.1 mm, handle error median 0.7 deg. The gate (>= 18/20) is passed;
the library is frozen as v3.0 at the commit that adds this file.

## Gates for library v3.1 (milestone 2, before any milestone-2 model run)

Library v3.1 adds, grown on lid only: the round-rim test (cups up to 7.5 cm radius; checked before trays and lids),
lid before tray, things that hang above the table (the folded arm) skipped, `place_on`, `place_aside` (spot checked
at the gripper's real set-down and hover heights), `put(compliant=, search_axis=)`, `pick_for(ref_z=)` and
knob-hold defaults. Same command as above with `--task lid_lib --seed0 91100` (program `programs3/lid.py`) and
`--task mug_lib --seed0 93100` (program `programs3/mug.py`, unchanged).

- `gate_lid_dev_v31/`: [M] lid 20/20; seat offset median 1.3 mm (max 2.9), aside error median 2.2 mm (max 5.8).
- `gate_mug_dev_v31/`: [M] mug 20/20 (no regression); placement error median 12.9 mm, handle error median 1.1 deg.

Both gates passed (>= 18/20); the library is frozen as v3.1 at the commit that adds this section. Only now are the
pour and slot specs read.

## Milestone 1: Gemma 4 31B writes the mug program (protocol v3, 2026-12-22)

Gemini API free tier ($0), cloud CPU for the simulation. Library v3.0 (commit 07b87f4b), runner commit 13fe60ac
(final path fixed in b8854659; see below). Commands: `python3 -u run_vlm.py dev --model gemini/gemma-4-31b-it
--task mug --cond <c> --rep 1`, then `run_vlm.py final --run runs/<c>/gemini__gemma-4-31b-it/mug/rep1`.

| condition | model's input | dev session | final (100 fresh scenes) | Wilson 95 % | failures | placement / handle median | tokens in / out | model time |
|---|---|---|---|---|---|---|---|---|
| C1 text | written spec + `sk` | TEST 3/3, SUBMIT 20/20 (2 replies) | **97** | 91.5-99.0 % | handle 1, tipped 1, grasp_miss 1 | 10.8 mm / 1.2 deg | 18.3k / 3.7k | 106 s |
| C2 video + sk | goal-only spec + 12 frames + `sk` | TEST 3/3, SUBMIT 20/20 (2 replies) | **98** | 93.0-99.4 % | grasp_miss 1, tipped 1 | 10.8 mm / 1.3 deg | 24.6k / 5.2k | 147 s |
| C3 video only | goal-only spec + 12 frames | TEST 3/3, SUBMIT 20/20 (2 replies) | **98** | 93.0-99.4 % | grasp_miss 1, tipped 1 | 10.8 mm / 1.3 deg | 21.9k / 3.8k | 111 s |
| for comparison: library v2, protocol v2b (2026-12-09) | written spec + `sk` | best SUBMIT 0/20 | 0 | 0-3.7 % | unreachable 100 | | | |
| for comparison: v2 reference program | | | 99 | | tipped 1 | | | |

Predictions (PLAN.md): H1 (C1 >= 50) holds; H2 (C2 within 15 of C1) holds; H3 (C3 >= 50) holds.

What the numbers do and do not show:
- The task-level library is what changed the result: the same model went from 0/100 (v2) to 97-98/100, with its
  first program, in two replies.
- **The video was not used.** All three programs are the same composition (see, find cup and tray, `place_in`
  with the floor and `orient=('handle', 0.0)`, `pick_for`, `put`, `check_in`); none reads `sk` or anything taken
  from the frames. On this task the goal text plus the library's defaults are enough, so C1-C3 cannot show what a
  VLM gets from a demonstration. C2 and C3 even fail on the same two seeds.
- **Not a generalization test.** I designed v3 after reading the v2 mug reference, and API_v3.md's example (a block
  into a tray) is close to the answer. Held-out tasks are milestone 2.
- One repetition per condition.

Runner bugs, recorded: (1) `final` passed a relative --out, so the trials were written into the kit's folder and the
state showed 0/0; `recover_final.py` moved them back and recorded the scores (the trials ran once, nothing was
re-run; the empty folders left in the kit were removed). (2) My wait-for-the-previous-final loop matched the
seeds entry's "final" key, so the three finals ran at the same time (no scene came near the 180 s wall limit).
