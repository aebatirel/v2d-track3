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

## Gates for library v3.2 (milestone 3, before any milestone-3 model run)

v3.2 (grown on pour and slot, which are no longer held out): flat `Part` attributes and two-way records; `orient=
('axis', az)` and `across()`; errors that say what to do; `place_in_slot` and `pour_plan`/`pour_into` ported from
the v2 reference programs; `put` rises above the part's top before folding away. Same command as above with
`--task <t>_lib --seed0 <dev seed0>` and `programs3/<t>.py`.

First try (`gate_*_dev_v32_try1/`, kept): slot 17/20, pour 20/20, mug 20/20, lid 20/20. The three slot failures:
one scene where board B had seated but my port returned 'not_seated' from the descent's held-up flag (the v2
reference ignores it), and two where boards took their centre, top, length and axis from the generic blob instead
of the board finder; the v2 reference program succeeded on all three seeds. Fixed both (library, not the gate
program), then ran every gate again on the code that is frozen:

- `gate_slot_dev_v32/`: [M] slot 20/20, slot_err_mm median 0.90 (max 1.00), cross_err_deg median 0.70 (max 2.00)
- `gate_pour_dev_v32/`: [M] pour 20/20, poured_frac median 1.00 (max 1.00), spilled_frac median 0.00 (max 0.00)
- `gate_mug_dev_v32/`: [M] mug 20/20, place_err_mm median 12.95 (max 25.30), handle_err_deg median 1.05 (max 5.50)
- `gate_lid_dev_v32/`: [M] lid 20/20, seat_offset_mm median 1.30 (max 2.80), aside_err_mm median 2.15 (max 5.80)

All four gates passed (>= 18/20); the library is frozen as v3.2 at the commit that adds this section. Only now are
rack's simulation, scoring and reference program read.

## Milestone 2: held-out tasks and the video as the only goal (2026-12-22)

Gemma 4 31B, Gemini API free tier ($0; some calls got HTTP 429 and went through on retry), cloud CPU. Library v3.1
(frozen at 54425afd), runner and specs at c6931a42. Driver `run_m2.sh` (log `runs/m2_driver.log`, 19:35-21:36
UTC): `python3 -u run_vlm.py dev --model gemini/gemma-4-31b-it --task <t> --cond <text|video_goal> --rep 1`, three
at a time, then `run_vlm.py final --run runs/<c>/gemini__gemma-4-31b-it/<t>/rep1` one after another.

| task | condition | best dev submission | final (100 fresh scenes) | Wilson 95 % | final failures | replies (tests / submits) | tokens in / out | model time |
|---|---|---|---|---|---|---|---|---|
| lid (v3.1's dev task) | T text + sk | 17/20 (reply 13) | **90** | 82.6-94.5 % | perception 9, not_seated 1 | 13 (8 / 5) | 137k / 51k | 24 min |
| lid | V video only | 0/20 | **0** | 0-3.7 % | no_handle_detected 86 (returned), unreachable 7, crash 7 | 15 (10 / 4) | 191k / 70k | 34 min |
| slot (held out) | T | 0/20 (one submission, forced) | **0** | 0-3.7 % | unreachable 97, perception 3 | 15 (10 / 1) | 125k / 65k | 31 min |
| slot | V | 0/20 | **0** | 0-3.7 % | perception 100 | 15 (10 / 4) | 178k / 67k | 32 min |
| pour (held out) | T | 0/20 | **0** | 0-3.7 % | spilled 56, not_poured 26, dropped 13, dropped_cup 5 | 15 (10 / 5) | 166k / 81k | 38 min |
| pour | V | 0/20 | **0** | 0-3.7 % | returned a dict as its label 100 (a program bug) | 15 (10 / 5) | 185k / 69k | 32 min |
| for comparison: library v2, protocol v2b (2026-12-09), same model | T | | lid 0 (crash), slot 18, pour 0 | | | | | |

Predictions (PLAN.md, fixed before the runs):
- **H4 falsified** for both held-out tasks: pour 0 and slot 0 under T (falsified below 20). I expected pour to fail
  (no tilting skill in v3.1); slot failing was not expected, and it is worse than v2b's 18.
- **H5 falsified:** lid under V scored 0 (falsified below 20), 90 points below T. On slot and pour V and T are both 0,
  so "V within 20 points of T" holds there only trivially.

What went wrong, from the programs and traces (one repetition each; these are readings, not measured causes):
- **Lid V, the video was understood but over-imitated.** The first program's plan reads "remove the lid, set it
  aside; lift the pot and put it back down; put the lid back on". In the video the person's other hand moves the pot
  (a side effect). Every program kept that step; the pot is wider than the gripper (`too_wide`), so no scene got
  past it, and the hidden judge's feedback ("your program returned 'unreachable'") never told the model the step
  was unnecessary. The final program also required a pot handle (the person's pot has one; the simulated pot has
  none): 86 of 100 final scenes returned `no_handle_detected`.
- **Slot (T and V), the library cannot express the task, and says so badly.** v3.1 has no way to orient a part
  other than by a cup's handle: `place_at(..., orient=('axis', az))` raises inside `turn_to`, and `pick_for` turns
  that error into the label `'perception'` (all 100 of slot V's final failures). Board fields are nested dicts
  (`part.board['slot']`) while the `see` trace prints them flat (`'slot': [...]`); the programs wrote
  `b.board.slot`, `b.gap`, `hasattr(b, 'slot')` and `getattr` (four static-check refusals in slot T). Slot V's
  programs did infer the goal from the frames and the scene facts ("insert board B into board A to form a cross").
- **Pour (T and V), the missing skill.** With no tilt/pour action, the programs built the tilt from `rot` and
  `r.move_line` by hand; T's last submissions spilled (56) or did not pour (26) on the final scenes. V's best
  program returned the dict from `lower()` as its label, so every final scene failed on that.

Caveats: one repetition per cell; lid is v3.1's own dev task; V's prompts are longer (frames) and its feedback says
less than T's, by design.
