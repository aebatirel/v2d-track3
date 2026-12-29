# Results

**Correction, 2026-12-24 (cost and tier of every Gemini API run in milestones 1-5).** These documents call the runs
"free tier, $0". That was an assumption, never checked. The full 429 message on 2026-12-24 names the quota
`GenerateContentPaidTierInputTokensPerModelPerMinute-PaidTier2` (16,000 input tokens per minute): the key belongs to
a project on Paid Tier 2. Google's pricing page (read 2026-12-24) lists Gemma 4 as "Free of charge" on the free tier
and "Not available" on the paid tier, so no paid price is published, and nothing we can read from here says whether
these calls are billed. Read "$0" as "no published price; not confirmed on the bill". Only the project's billing
page can settle it.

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

## Milestone 3: library v3.2 grown on pour and slot, tested on held-out rack (2026-12-23)

Plan and hypotheses: PLAN.md "Milestone 3" (1f79326c), fixed before any code. Library v3.2 frozen at a3946f8e
(gates above); rack's task text `specs3/rack.md` written after the freeze (3ae1e9ca). Gemma 4 31B
(`gemini/gemma-4-31b-it`, Gemini API free tier), condition `text_v32` (task text + the video's numbers, as `text`
in milestone 2, on library v3.2), protocol v3, one counted repetition each. Machine: this cloud container (4 CPUs).
Command: `REP=2 ./run_m3.sh` (repo 14b409ab), 05:45-06:37 UTC.

rep1 (05:39 UTC) was aborted at 05:44 by a restart of the session's worker before anything was submitted (rack on
reply 1, pour and slot on reply 2): kept in `runs/text_v32/.../rep1/` with `ABORTED.md`, not scored. The runner now
retries a dropped connection; nothing else changed.

### Final scores (each best submission once on its 100 final scenes) [M]

| task | role | final (Wilson 95%) | final failures | best dev submission | replies (tests, submits) | tokens in / out | model time |
|---|---|---|---|---|---|---|---|
| pour | dev task for v3.2 | **100/100** (96.3-100) | none | reply 2: 20/20 | 2 (1, 1) | 21.7k / 6.2k | 2.9 min |
| slot | dev task for v3.2 | **96/100** (90.2-98.4) | 2 unreachable, 1 perception, 1 not_seated | reply 7: 19/20 | 8 (3, 5) | 84.3k / 27.4k | 12.8 min |
| rack | **held out** | **0/100** (0-3.7) | 100 dropped | reply 15: 0/20 | 15 (10, 4) | 153.5k / 80.7k | 37.8 min |

Cost $0 (free tier). Same model before: milestone 2 on v3.1, pour T 0 and slot T 0; library v2 (v2b loop), pour 0 and
slot 18. Slot's dev submissions: 19, 0 (20 unreachable), 0 (20 unreachable), 19, 12 (8 unreachable); the protocol
scores the best (the later one on ties), reply 7.

### Against the hypotheses

- **H6 holds** (pour and slot each >= 50/100): 100 and 96. But read it for what it is: v3.2's `pour_plan`/`pour_into`
  and `place_in_slot` are the v2 reference programs' methods moved into the library, and the model's programs are
  thin wirings of them (pour: one try). It shows that the model finds and uses a skill once the library has it,
  and that milestone 2's failures were the library's. It is not generalization.
- **H7 falsified** (rack >= 50; falsified if < 20): 0/100. This is the generalization test, and the model did not
  write rack from the library's parts.

### Why rack fails (measured from the traces; the reasons read from the v2 reference after the run)

- **Perception: rack and plate are not kinds v3.2 knows.** The rack is a `block`; the plate is a `tray` (once a
  `cup`), and in the first look of most scenes it merges with the folded arm into one "cup" 8 cm off the plate's
  centre (`skipped_hanging` 0). Program 15's grasp went to that wrong centre.
- **No skill stands a flat part on its edge.** Every v3.2 grasp points down; a plate in a slot needs the gripper tilted
  until it points horizontally (v2's reference: a hook grasp across the brim, tilt 90 degrees about the horizontal
  axis square to the row, measure the hanging plate, correct, lower). The model tried `place_at(..., orient=('axis',
  row_az))` with a hand-built `plan_grasp` on the brim; the carry's targets were out of reach (IK error up to 280
  mm) and the plate stayed on the table in all 100 final scenes (lean 90 degrees, i.e. lying).
- **Errors that still do not explain themselves** (library gaps for the next version): `orient=('axis', vector)`
  crashes inside `turn_to` with a numpy TypeError instead of saying "az is an angle in rad"; iterating a `Part`
  and calling a `GraspPlan` give bare TypeErrors.
- The rack session spent 10 of its 15 replies on tests (0/3 each) and moved from perception failures (replies 1-7)
  to grasping the plate (reply 8) to `dropped` in the carry (replies 8-15); 3 practice scenes and 15 replies were not
  enough to build the missing perception and reorientation from v2 primitives (v2's reference is 570 lines).

### Reading

Over three milestones the pattern is the same: Gemma 4 31B solves a task in a few replies when the library has a skill
for each of its hard steps (mug, lid, pour, slot: 90-100/100 finals), and fails when one step has no skill (lid V's
goal, M2's slot and pour, now rack), whatever the feedback. This matches Code as Policies' finding that the
primitives bound what the model can write. Growing the library one task at a time is a treadmill: each held-out task
so far has needed a new kind of primitive (reorienting about a horizontal axis, a perception of a new kind of
object). A next step that would test generalization rather than porting (hypothesis, not tested): grow the library
by **generic** primitives (`see` for flat discs and for rows of fins/slots; a tilted grasp, "turn the held part
about a horizontal axis"; self-explaining argument checks everywhere), not task skills, and hold out several tasks at
once; it is falsified if the held-out tasks stay below 20/100.

## Gates for library v4 (milestone 4, before any milestone-4 model run)

Library v4 (`lib4/`, doc `lib4/API_v4.md`) = v3.2 + generic primitives (PLAN.md, milestone 4). My gate programs in
`programs4/`: mug, lid and slot are the v3.2 programs with `from lib4 import *`; pour is written on `reorient`
(pivot at the lip), not `pour_into`; rack is written on `place_in_gap` (edge pinch, `reorient` to stand the plate
up, `look_held`, `r.insert`), with no rack-only skill. Command per task (from so101-viz `v2d_demo`, cloud CPU, 2
workers, $0):

    MUJOCO_GL=egl PYTHONPATH=$PWD:<this folder> python -m sim.run_trials --task <task>_lib --n 20 --seed0 <seed0> \
      --workers 2 --out <this folder>/results/gate_<task>_dev_v4 --opt 'program="<this folder>/programs4/<task>.py"' \
      strict=true time_limit=60 wall_limit=180 diagnostics=false 'api="v2"'

- First try (`gate_*_dev_v4_try1/`): rack 20/20, pour 20/20, slot 20/20, mug 20/20, **lid 9/20** (11
  `not_removed`: after the lid came off, the open pot was read as a 2-gap `rack`, so the program's own check found
  no cup). Fix: a rack's inner walls must be straight across it (their points fill at least half the inside's width;
  measured on dev scenes: racks 0.80-1.00 on rack 94100-94119, open pots 0.15-0.27 on lid 91100-91108). Also removed
  before the final gates: `place_in_gap`'s untested `stand` option.
- `gate_rack_dev_v4_h4/`: rack 20/20 through `harness4.py` (same trials, the new runner); the other kit tasks are
  refused by `harness4` (their `finish()` predates its contract), so the gates use the kit runner.
- Final gates, on the frozen code (each 20/20, Wilson 95 % 83.9-100) [M]:
  - `gate_rack_dev_v4/`: rack 20/20 (seeds 94100-94119; v3.2's model program: 0/100 finals); lean median 14.9 deg
    (max 18.4)
  - `gate_pour_dev_v4/`: pour 20/20, poured_frac median 1.00, spilled_frac median 0.00
  - `gate_slot_dev_v4/`: slot 20/20, cross_err_deg median 0.70 (max 2.00)
  - `gate_lid_dev_v4/`: lid 20/20, seat_offset_mm median 1.30 (max 2.80), aside_err_mm median 2.15 (max 5.80)
  - `gate_mug_dev_v4/`: mug 20/20, place_err_mm median 12.95 (max 25.30), handle_err_deg median 1.05 (max 5.50)
- Probes behind v4 (diagnostic; the true layout was read only to score the probes, never by a program): the folded
  arm's own points (`probes/arm_points.py`, empty table, 12 camera draws; the first mask kept table noise and was
  regenerated without points below 16 mm); v4's rack read on rack 94100-94109 matches the true slot count, pitch
  (≤ 0.5 mm) and row direction (≤ 1.3 deg) on all 10; edge pinch + `reorient` with a plain `place_at` on rack
  94100 and 94103: plate picked by its edge, tilted 29 deg and back, set down flat 4 cm closer.
- The sealed held-out tasks were committed unread at 261e9cf4 (before this freeze). v4 is frozen at the commit that
  adds this section.

## Milestone 4: generic primitives (library v4), three new held-out tasks (2026-12-23)

Plan and hypotheses: PLAN.md "Milestone 4", fixed before any code. Library v4 frozen at a72a16a8 (gates above: rack,
pour, slot, lid, mug 20/20 each). Held-out tasks `tower`, `drawer`, `sorter` built by a separate agent and committed
unread at 261e9cf4 (builder's oracles 20/20 each); their texts read and checked only after the freeze, used unchanged
(`specs4/`). Gemma 4 31B (`gemini/gemma-4-31b-it`, Gemini API free tier), task text only (sk `{}` on the new tasks;
rack's sk as in milestone 3), protocol v3, one counted session per cell. Machine: this cloud container (4 CPUs).

- `./run_m4.sh` (repo 162714f4), 08:03-10:20 UTC: 7 sessions 4 at a time, then the 7 finals (`runs/m4_driver_rep1.log`).
- Two sessions were stopped by the runner on HTTP 429 (the free tier's per-minute token quota; four parallel
  sessions of ~15k-token requests, and retries that bypassed the cross-run queue): tower/text_v4 at reply 6 with no
  submission, sorter/text_v4 at reply 10 (`ABORTED.md` in each; not counted). Fix b485e18b (infrastructure only: a
  429 retry takes a turn in the queue, up to 12 times); the three v3.2 controls started on it. The 4 sessions on the
  old code hit 8-15 429s each; the 5 on the fix 0-3, none stopped. Requests up to 19,026 input tokens succeeded.
- `./run_m4_rep2.sh` (repo 0900d184), 09:06-10:27 UTC: tower and sorter on text_v4 again as rep2, then their
  finals (`runs/m4_rep2_driver.log`). These are the counted sessions.

### Final scores (each best submission once on its 100 final scenes) [M]

| task | library | final (Wilson 95%) | final failures | dev SUBMITs (best) | replies (tests, submits) | tokens in / out | model time |
|---|---|---|---|---|---|---|---|
| tower | v4 (rep2) | **3/100** (1.0-8.5) | 28 perception, 24 dropped, 21 grasp_miss, 20 unreachable, 2 toppled, 2 off_centre | 0, 0, 1, 0, 0 (r13) | 15 (10, 5) | 221.1k / 58.7k | 28.8 min |
| drawer | v4 | **0/100** (0-3.7) | 92 unreachable (91 `too_wide`), 8 perception | 0 x5 (r15) | 15 (10, 5) | 210.8k / 75.5k | 35.3 min |
| sorter | v4 (rep2) | **0/100** (0-3.7) | 100 `cylinder_stuck` (the program's own label) | 0 x5 (r15) | 15 (10, 5) | 226.5k / 77.8k | 36.4 min |
| tower | v3.2 (control) | **38/100** (29.1-47.8) | 43 dropped, 8 perception, 7 off_centre, 2 toppled, 2 unreachable | 3, 1, 2, 2, 1 (r11) | 15 (10, 5) | 183.5k / 71.9k | 33.7 min |
| drawer | v3.2 (control) | **0/100** (0-3.7) | 92 unreachable (all `too_wide`), 8 perception | 0 x5 (r15) | 15 (10, 5) | 158.3k / 75.9k | 35.5 min |
| sorter | v3.2 (control) | **0/100** (0-3.7) | 79 unreachable, 12 perception, 5 stuck, 3 grasp_miss, 1 dropped (8 cylinders in) | 0 x5 (r15) | 15 (10, 5) | 163.7k / 67.6k | 31.6 min |
| rack | v4 (a v4 dev task) | **69/100** (59.4-77.2) | 28 unreachable, 2 not_in_slot, 1 dropped | 17, 16, 0, 15, 17 (r9) | 9 (4, 5) | 134.0k / 37.5k | 17.7 min |

Not counted (stopped by 429): tower/text_v4 rep1, five TESTs at 2/3, no submission (71.2k / 23.0k, 10.9 min);
sorter/text_v4 rep1, 9 replies, one SUBMIT 0/20 (crashes), its final 0/100 crash (scored by the driver, kept as a
record; 122.2k / 44.0k, 22.5 min). Totals, all 9 sessions: 1.49M tokens in, 0.53M out, 252 model-minutes; cost **$0**
(free tier) plus this container's CPU. Per-session details: `results/m4_summary.json` (`python3 m4_summary.py`).

### Against the hypotheses

- **H8 falsified** (v4 mean over the three held-out tasks >= 50; falsified below 20): mean **1.0** (3, 0, 0).
- **H9 falsified** (v4 minus v3.2 >= 30 points; falsified below 10): **-11.7** (v4 1.0, v3.2 12.7). The sign comes
  from tower alone, and the swap below shows it is the programs, not the libraries.
- **H10 holds** (rack on v4 >= 50; falsified below 20): **69/100** (59.4-77.2); milestone 3's model program on v3.2
  got 0/100 on the same scenes. The model composed `place_in_gap` + edge pinch, so the primitives are usable at
  this level; what it lost is in the diagnostics below.

### Diagnostics after the runs (no library change; nothing here feeds back into v4) [M]

- **Determinism:** tower/v3.2's reply-11 program re-scored on its 20 dev seeds: 3/20 again, the same label on
  every seed (`runs/text_v32/.../tower/rep1/diag_dev11_rescore/`). Its 38/100 final against 3/20 on dev is scene
  variance, not noise in the runner (no planning code reads the clock; no M4 trial hit the 180 s wall limit, the
  longest took 106 s).
- **Tower, library swap** (`results/m4_tower_swap/`, 100 final scenes each): the v4 session's program on lib3 3/100
  (labels identical to lib4); the v3.2 session's program on lib4 40/100 (on lib3 38). The library changes tower by
  0-2 points; the 35-point gap is between the two programs. The v4 program first moves the widest block to a free
  spot (three picks instead of two) and grasps every block `at='mid'`.
- **Rack, reference on the final scenes:** my gate program `programs4/rack.py` 98/100 (2 dropped)
  (`results/diag_rack_final_v4_reference/`). One change at a time to the model's reply-9 program:
  slot left to the library (it chose slot 0) 72/100, 28 unreachable; the library's lift (it set 0.03) 71/100,
  28 unreachable; **`enter_clear` and `hover_clear` in part diameters, as the doc says, 95/100** (3 not_in_slot, 2
  dropped). The model wrote `enter_clear = sk[...] * plate_diam`, i.e. metres where the doc asks for diameters, 5x
  too low; every one of the 28 then failed in `reorient` inside `put` with a bare `unreachable`. v4 checks angles and
  vectors but not this range, and the trace does not say why the turn was unreachable.

### Why the held-out tasks fail (from the traces)

- **drawer: the same API trap in both sessions.** After a second `see()`, both programs call
  `find('block', exclude=[cabinet])` with the cabinet of the first look; `exclude` compares parts by identity, so the
  new look's cabinet (the largest block) comes back as the "marker" and `pick_for` refuses it (`too_wide`, 91 and 92
  of 100). The marker is 16 mm across. The v3.2 program had opened the drawer >= 30 mm in 63/100 scenes by then; the
  v4 program in 1/100 (median 0.15 mm).
- **sorter: no reader for holes in a surface.** Both libraries see the sorter box as one `block`. The programs guess
  the holes at the box centre +- a quarter of its length; on v4 every grasp is refused at planning
  (`later_unreachable` at the guessed hole) and the program returns its own label; on v3.2 8 cylinders went in,
  no cube.
- **tower: square blocks drop.** 43 of 100 for the better program. Hypothesis (one scene, ground truth read by a
  probe after the runs): on practice seed 95002 the middle block (33.9 mm, 57 g, friction 0.40, the sampler's lowest)
  is grasped about 40 deg off its faces; the jaws turn it square and it slips on the lift (gap 33.3 -> 27.2 mm).
  v4 chooses face-square jaws only for blocks longer than 8 cm. Falsifier: the same program with face-square jaws
  still drops it on 95002. Not run: it would be tuning on a held-out task.
- **The new primitives were barely used.** No held-out program called `reorient`, `look_held`, `place_in_gap` or
  `drop_robot`; sorter/v4 used `outline_circle` once (to tell the cylinder from the cube). Every held-out object was
  read as a `block`. What the three tasks needed (face-square grasps of small blocks, pulling and pushing a part on a
  slide, holes in a top surface, turning a part to a hole's yaw) is not in v4.

### Reading

v4's primitives are generic within the family they were made from: rack went from 0/100 (v3.2, milestone 3) to 69,
and to 95 with one unit fix, against 98 for my own program. They did not carry over to three new kinds of task
(stacking, an articulated drawer, a shape sorter), where v4 and v3.2 scored the same (1.0 vs 12.7, the difference
being one program). A library grown from five development tasks covers what those tasks need, the same finding as
library learning from tasks (DreamCoder, LILO: abstractions are only as wide as the tasks they are mined from).

Two of the largest losses were API traps, not missing skills: units (rack, 26 points) and identity in `exclude`
(drawer, 91-92% of scenes in both conditions). Each is a few lines and helps every task; v4's argument checks covered
angles but not these. One session per cell is also too few: tower on v4 went 2/3 on practice five times in rep1 and
0/3 nine times in rep2, and the library swap shows a 35-point difference with no library effect.

Next (hypotheses for the owner's choice; drawer, tower and sorter are no longer held out, so a v5 built from them
must be tested on a new sealed set): (1) self-explaining checks for unit-like arguments (clearances in diameters,
speeds, heights), `exclude` and `near` that match parts across looks by overlap, and a reason on every
`unreachable` (which constraint failed); (2) primitives for the new families: holes and openings in a surface,
face-square grasps of small blocks, pull/push along a slide; (3) three sessions per cell. Falsifier for (1): on a new
sealed set, the share of failures that are API traps (wrong units, stale parts, unexplained unreachable) does not
fall below a third of milestone 4's.

## Gates for library v5 (milestone 5, before any milestone-5 model run)

Library v5 (`lib5/`, doc `lib5/API_v5.md`) = v4 + the interface layer (identity across looks, `Why` labels with a
detail, unit and range checks) + primitives grown on the three milestone-4 tasks, now dev tasks: block box fit
(`box`, face-square grasps, `orient=('faces', az)`), stacks split by `see`, `openings` / `fits` /
`place_in_opening` (with a look at the hanging part), `protrusions`, `slide`, approach from above past taller parts.
My gate programs: `programs5/<task>.py` (mug, lid, slot, pour, rack as in v4 on `lib5`; tower, drawer, sorter new).
Command: `bash gates5.sh <suffix>` (kit tasks through `sim.run_trials` from the kit, the other three through
`run_trials4.py`; cloud CPU, 4 workers, $0); it writes the sha256 of `lib5/__init__.py` used.

- First try (`gate_*_dev_v5_try1/`, kept; lib5 at dacce856, sha256 e6b06722...): mug, lid, slot, pour, rack, tower
  20/20, sorter 19/20, **drawer 16/20** (cabinet_moved 3, dropped 1). Causes, measured with truth probes after the
  runs (work log 2026-12-24), and the four library fixes: the pull's direction update followed the stiff arm's own
  motion and turned pulls 7-10 deg off the rail (update off; mean cabinet shift 6.0 -> 3.65 mm on 24 seeds); `put`
  opened to less than the jaws already held (it now opens at least 4 mm wider than the grip); a 9 cm marker read as a
  `tray` (trays must be wider than 4 cm); a square hole read as 'other' at a fill threshold, so the cube was not
  turned and jammed (square/rect from fill > 0.65). After them, on calibration seeds (not gates): drawer 40/40,
  sorter 40/40.
- Final gates, on the frozen code (`gate_*_dev_v5_try2/`, lib5 sha256 d6499876..., `gates_v5_try2_lib5.sha256`) [M]:
  - `gate_mug_dev_v5_try2/`: mug 20/20 (seeds 93100-93119), place_err_mm median 12.95 (max 25.30), handle_err_deg
    median 1.05 (max 5.50)
  - `gate_lid_dev_v5_try2/`: lid 20/20 (91100-91119), seat_offset_mm median 1.30 (max 2.90), aside_err_mm median
    2.15 (max 5.80)
  - `gate_slot_dev_v5_try2/`: slot 20/20 (92100-92119), slot_err_mm median 0.90 (max 1.00), cross_err_deg median
    0.70 (max 2.00)
  - `gate_pour_dev_v5_try2/`: pour 20/20 (90100-90119), poured_frac median 1.00, spilled_frac median 0.00
  - `gate_rack_dev_v5_try2/`: rack 20/20 (94100-94119), lean median 14.9 deg (max 18.4)
  - `gate_tower_dev_v5_try2/`: tower 20/20 (95100-95119), off_mid_mm median 3.3 (max 6.3), off_top_mm median 2.85
    (max 6.2), max tilt 0.1 deg
  - `gate_drawer_dev_v5_try2/`: drawer 19/20 (96100-96119; Wilson 95 % 76.4-99.1), cabinet shift median 2.1 mm
    (max 14.1), turn median 0.85 deg; the failure (96110, cabinet_moved: turned 6.2 deg, limit 5) is the knob
    grasps pushing the cabinet by their detection error (2-4 mm each: the kit's centring close), a known limit
  - `gate_sorter_dev_v5_try2/`: sorter 20/20 (97100-97119), box shift median 0.0 mm (max 0.9)
  Each 20/20 is Wilson 95 % 83.9-100.

All eight gates passed (>= 18/20); the library is frozen as v5 at the commit that adds this section. Only now are the
sealed milestone-5 tasks (`sealed/m5_tasks/`, committed unread at 14316111) read, and their texts written.

## Milestone 5: library v5 on two near and two far held-out tasks (2026-12-24)

**Gemma 4 31B solves the task the library was grown on (rack, 98/100 in all three sessions) and mostly fails on new ones: bridge 23, 7 and
20, toybox 0, 0, 0, stove and corner 0.** H11 and H12 are falsified; H13 and H14 hold, H13 on weak evidence (see "A fault in the runner").

Plan and hypotheses: PLAN.md "Milestone 5". Library v5 frozen at 4da2544f; held-out tasks committed unread at 14316111 before the freeze.
Task text only, protocol v3, 3 counted sessions per cell, best SUBMIT once on 100 final scenes. A session with no scored submission counts 0.
Command: `python3 -u drive_m5.py` (log `runs/m5_driver.log`), 2026-12-24 08:55 to 2026-12-25 00:31 UTC, this container (4 CPUs).
Summary: `python3 m5_summary.py > results/m5_summary.json`. All numbers [M].

| task, library | finals /100 | mean | selected final (best dev score) |
|---|---|---|---|
| toybox v5 | 0, 0, 0 | 0.0 | 0 |
| toybox v4c | 0, 0, 0 | 0.0 | 0 |
| bridge v5 | 23, 7, 20 | 16.7 | 20 |
| bridge v4c | 1, 0, 0 | 0.3 | 0 |
| stove v5 | 0, 0, 0 | 0.0 | 0 |
| stove v4c | 0, 0, 0 | 0.0 | 0 |
| corner v5 | 0, 0, 0 | 0.0 | 0 |
| corner v4c | 0, 1, 0 | 0.3 | 1 |
| rack v5 | 98, 98, 98 | 98.0 | 98 |

### Against the hypotheses
- **H11 falsified** (near mean on v5 >= 50; falsified below 20): **8.3**.
- **H12 falsified** (v5 minus v4 on near >= 30; falsified below 10): **8.2**. All of it is bridge (16.7 against 0.3).
- **H13 holds** (far mean on v5 < 20): **0**. Of the six far sessions on v5 only one got a program scored, so this says little by itself.
- **H14 holds** (rack median on v5 >= 90): **98**. Each session solved it with its first submission, in 2 replies. Milestone 4 on v4: 69. Rack is a
  development task of v5, not a held-out one.

### Every counted session

| session | final (Wilson 95 %) | main failures | dev SUBMITs /20 | replies (tests, submits) | replies lost to the ACTION line | tokens in / out |
|---|---|---|---|---|---|---|
| toybox v5 rep1 | **0/100** (0.0-3.7) | 98 crash, 2 perception | 0, 0, 0, 0, 0 | 15 (10, 5) | 0 | 283k / 72k |
| toybox v5 rep2 | **0/100** (0.0-3.7) | 77 perception, 15 unreachable, 3 box_moved, 3 too_wide ... | 0, 0, 0, 0 | 15 (10, 4) | 0 | 266k / 63k |
| toybox v5 rep4 | **0/100** (0.0-3.7) | 48 unreachable, 41 perception, 9 too_wide, 2 grasp_miss | 0, 0, 0, 0 | 15 (10, 4) | 0 | 256k / 73k |
| toybox v4c rep1 | **0/100** (0.0-3.7) | 88 unreachable, 12 perception | 0, 0, 0, 0 | 15 (10, 4) | 0 | 230k / 60k |
| toybox v4c rep2 | **0/100** (0.0-3.7) | 36 perception, 34 crash, 30 unreachable | 0, 0, 0, 0 | 15 (10, 4) | 0 | 229k / 65k |
| toybox v4c rep4 | **0/100** (0.0-3.7) | 82 unreachable, 18 perception | 0, 0, 0 | 15 (10, 3) | 0 | 215k / 69k |
| bridge v5 rep2 | **23/100** (15.8-32.2) | 25 unreachable, 13 perception, 13 time_limit, 11 toppled ... | 3, 2, 3, 0, 0 | 13 (8, 5) | 0 | 260k / 57k |
| bridge v5 rep3 | **7/100** (3.4-13.7) | 35 perception, 31 time_limit, 10 unreachable, 9 toppled ... | 1, 1, 0, 0, 1 | 11 (6, 5) | 0 | 217k / 51k |
| bridge v5 rep5 | **20/100** (13.3-28.9) | 31 perception, 30 crash, 11 grasp_miss, 5 toppled ... | 3, 2, 2, 2, 0 | 13 (7, 5) | 0 | 263k / 55k |
| bridge v4c rep1 | **1/100** (0.2-5.4) | 30 dropped, 26 grasp_miss, 25 perception, 16 time_limit ... | 0, 0, 0 | 15 (10, 3) | 0 | 224k / 65k |
| bridge v4c rep2 | **0/100** (0.0-3.7) | 66 unreachable, 24 perception, 10 grasp_miss | 0, 0, 0, 0, 0 | 15 (10, 5) | 0 | 237k / 71k |
| bridge v4c rep3 | **0/100** (0.0-3.7) | 53 unreachable, 30 perception, 17 grasp_miss | 0, 0, 0, 0, 0 | 15 (10, 5) | 0 | 248k / 70k |
| stove v5 rep2 | 0 (nothing scored) | - | - | 15 (8, 0) | 6 | 235k / 94k |
| stove v5 rep3 | **0/100** (0.0-3.7) | 100 perception: burner not found | 0, 0 | 15 (10, 2) | 1 | 237k / 89k |
| stove v5 rep4 | 0 (nothing scored) | - | - | 15 (9, 0) | 5 | 237k / 86k |
| stove v4c rep1 | 0 (nothing scored) | - | - | 15 (8, 0) | 5 | 193k / 88k |
| stove v4c rep2 | 0 (nothing scored) | - | - | 15 (8, 0) | 5 | 195k / 83k |
| stove v4c rep3 | 0 (nothing scored) | - | - | 15 (8, 0) | 7 | 194k / 86k |
| corner v5 rep2 | 0 (nothing scored) | - | - | 15 (7, 0) | 8 | 234k / 88k |
| corner v5 rep3 | 0 (nothing scored) | - | - | 15 (4, 0) | 11 | 229k / 100k |
| corner v5 rep4 | 0 (nothing scored) | - | - | 15 (9, 0) | 6 | 250k / 88k |
| corner v4c rep1 | 0 (nothing scored) | - | - | 15 (7, 0) | 7 | 191k / 90k |
| corner v4c rep3 | **1/100** (0.2-5.4) | 77 perception, 12 not_cornered, 5 unreachable, 3 not_pushed ... | 0 | 15 (10, 1) | 3 | 211k / 93k |
| corner v4c rep4 | 0 (nothing scored) | - | - | 15 (3, 0) | 11 | 188k / 92k |
| rack v5 rep1 | **98/100** (93.0-99.4) | 2 dropped | 20 | 2 (1, 1) | 0 | 32k / 5k |
| rack v5 rep2 | **98/100** (93.0-99.4) | 2 dropped | 20 | 2 (1, 1) | 0 | 32k / 6k |
| rack v5 rep3 | **98/100** (93.0-99.4) | 2 dropped | 20 | 2 (1, 1) | 0 | 32k / 7k |

Totals of the counted sessions: 358 replies, 5.62M tokens in, 1.87M out, 885 model-minutes. The key is on a paid tier and there is no published paid
price for Gemma 4, so **the cost is unconfirmed**.

### A fault in the runner: the ACTION line
- Gemma often puts `ACTION: TEST` or `ACTION: SUBMIT` inside the code block. The runner then refuses the program with "name 'TEST' is not defined",
  which does not say what to change, and the model repeats it. **75 of 358 replies** were lost, all in stove and corner (up to 11 of 15 in one session).
- Checked afterwards, not a score: those 75 programs with the line removed, on the 3 practice scenes (`python3 probes/m5_action_line.py`,
  `results/m5_action_line/`): **0 successes in 225 scenes** (131 perception, 54 crash, 17 not_cornered, 13 not_pushed). So they would not have scored,
  but the model lost the feedback it could have learnt from. H13 is not a clean test of the library's limits.

### Why the programs fail (diagnosis on finished finals, `probes/m5_perception.py`)
- **Parts put down touching each other are seen as one.** 199 of the finals' failures on toybox and bridge with v5 are the programs' own `perception`
  label. In 138 of them the last look shows fewer parts than there are. In the samples read, a part had been put against or on another: box and lid
  become a "rack", pillar and plank a "lid". Two features of v5 invite it:
  1. `place_aside(..., clear_r=0.02)`: the distance is measured from the spot's centre, and the lid reaches about 6 cm. All three scored toybox programs passed
     0.02 as if it were a margin. The set-down spot was within 8.2 cm of the block, where the two may touch, in 40 of 100 scenes in both rep2 and rep4.
  2. `place_at` does not check whether something stands there: the bridge programs set pillars down at fixed coordinates, also on the plank.
- **stove:** in rep3 the first look of all 100 scenes returned one cup (the pot) and one tray (the whole stove). Burner, knob and mark are not parts for the library.
- **toybox v5 rep1:** one program error (an id where a Part is expected) crashed 98 of 100 scenes.
- **Reach:** `unreachable` is 88, 30 and 82 of 100 on toybox v4, 48 on toybox v5 rep4, 66 and 53 on bridge v4. Not analysed yet.

### Deviations and limits
- Four requests were shortened to stay under the API's 64,000-character limit (`run_vlm.py`, 04ec53ab).
- Seven sessions were cut off and run again (3 at 10:28 for a runner fix, 4 when the container slept 14:41-21:02 UTC); all kept with `ABORTED.md`, not counted.
- My milestone-6 gates and film ran next door until 14:32 UTC and slowed scoring: the slowest scene took 178 s of the 180 s wall limit. None reached it.
- Whether v5 can do toybox and bridge at all is not shown: the builder's oracles (20/20 each) do not use it, and I have no v5 program for them. So
  these numbers do not separate "the library cannot" from "the model did not".

## Milestone 6: smooth motion (2026-12-24)

**The same eight programs run about 30 % faster with the same reliability: 156/160 on fresh scenes, against 157/160 for
the old stop-and-go robot.** `smooth6.py` replaces only the robot layer; library v5 and the programs are unchanged.

Fresh scenes: seeds base+300 to +319, never used before, each robot run once, `smooth6.py` frozen first (2638adee; hashes in
`results/m6/fresh1.sha256`, checked again after the run). Command: `bash results/m6/fresh.sh`, then
`python3 m6_compare.py fresh1 fresh1`. This container, CPU only, $0, no model calls. All numbers [M], simulation.
Success is old / smooth out of 20; the rest are medians over the fresh scenes, old → smooth. The changes in % are medians
of the scene-by-scene ratios.

| task | dev success | fresh success | time, s | change | still, s | change | stops | home | peak speed, rad/s | peak acc., rad/s² |
|---|---|---|---|---|---|---|---|---|---|---|
| tower | 20 / 20 | 20 / 20 | 24.6 → 15.0 | -39 % | 7.4 → 2.8 | -64 % | 20 → 8 | 3 → 2 | 3.5 → 3.5 | 37 → 38 |
| drawer | 19 / 19 | 18 / 18 | 38.2 → 25.2 | -34 % | 12.9 → 5.4 | -58 % | 23 → 14 | 4 → 2 | 3.7 → 3.7 | 33 → 33 |
| sorter | 20 / 20 | 20 / 20 | 28.2 → 17.2 | -38 % | 10.2 → 4.8 | -54 % | 23 → 11 | 3 → 2 | 3.9 → 3.9 | 43 → 53 |
| rack | 20 / 20 | 20 / 20 | 21.9 → 17.3 | -21 % | 7.1 → 4.7 | -34 % | 13 → 9 | 2 → 2 | 5.0 → 4.0 | 505 → 202 |
| mug | 20 / 20 | 19 / 18 | 13.9 → 10.6 | -23 % | 3.8 → 2.4 | -36 % | 8 → 6 | 2 → 2 | 3.0 → 3.0 | 44 → 48 |
| lid | 20 / 20 | 20 / 20 | 25.8 → 17.0 | -34 % | 7.3 → 3.2 | -57 % | 19 → 8 | 3 → 2 | 3.1 → 3.0 | 113 → 184 |
| slot | 20 / 20 | 20 / 20 | 20.1 → 16.2 | -19 % | 9.4 → 6.8 | -27 % | 14 → 11 | 2 → 2 | 2.7 → 3.0 | 34 → 31 |
| pour | 20 / 20 | 20 / 20 | 20.5 → 16.5 | -20 % | 4.8 → 2.4 | -50 % | 13 → 9 | 2 → 2 | 6.5 → 3.9 | 652 → 226 |
| **total** | **159 / 159** | **157 / 156** | | | | | | | | |

- **H15 holds** (time −25 % or better; falsified above −10 %): median over the 160 scenes −31 %, total time 3854 → 2710 s
  (−30 %). By task −19 to −39 %; rack, mug, slot and pour are each under 25 %.
- **H16 holds, narrowly** (standing still −50 % or better; falsified above −25 %): median −53 %, but total 1255 → 644 s is
  −49 %. Rack, mug and slot save only 27–36 %.
- **H17 holds** (at most 5 lower, no task under 18/20): one lower in total, lowest task 18/20.
- **Paired failures.** Three scenes fail on both robots (drawer 96305, 96309, mug 93314). One fails only on the smooth robot
  (mug 93304): it refused before moving, because the grasp it chose put the tray just out of reach. The two robots' pictures differ
  by 0.1° in the handle's direction there, and they chose different grasps. One scene is no evidence of a real difference.
- **Not softer.** Peak joint speed is about the same. Peak acceleration falls on rack and pour, but rises on sorter and lid. The
  gain is fewer stops and no waiting, not gentler motion.

Limits: simulation only. The scenes are new, the tasks are the ones it was developed on. Computing costs no simulated time; measured on
three scenes (`probes/m6_think_time.py`), it takes 0.00–0.68 s of CPU time from a picture to the next move, while 0–0.47 s of motion is
still queued, so a real arm would sometimes pause for a few tenths of a second. Gemma's programs have not run on it yet.

## Milestone 7: library v6 and a fairer runner (2026-12-25)

**Library v6 solves all four tasks that Gemma's milestone-5 programs mostly failed: my own programs get 79 of 80 fresh scenes. And the fixes help Gemma without
a single new line from it: its six old programs average 35.7 of 100 on v6 against 7.3 on v5, on the same scenes.** The eight older tasks are as good as before (159 of 160).
The idea of holding a plate under its rim does not work in the simulator.

Everything here is simulation, in this container (CPU, $0, no model calls, nothing rented). [M] = measured. Plan and hypotheses: PLAN.md, "Milestone 7", fixed
before the code. Library `lib6/` frozen at 9560596d (md5 of `__init__.py`: 65115a50), robot `smooth6.py` (milestone 6), programs `programs6/`.
toybox, bridge, stove and corner were held out in milestone 5 and are development tasks now: v6 was built on them, so these numbers say what the
library can do, not what a model will do with it on a new task.

### My own programs on v6
Commands: `bash gates7.sh dev3 100` (development scenes +100..119) and, once after the freeze, `bash gates7.sh fresh 320` (scenes +320..339, never used).
Median simulated time of the successful scenes.

| task | development: success | time, s | failures | **fresh: success** | time, s | failures (scene) |
|---|---|---|---|---|---|---|
| toybox | 20/20 | 28.3 | - | 20/20 | 27.9 | - |
| bridge | 20/20 | 18.9 | - | 20/20 | 19.0 | - |
| stove | 20/20 | 16.8 | - | 20/20 | 15.5 | - |
| corner | 20/20 | 21.3 | - | 19/20 | 21.8 | perception (87336) |
| tower | 20/20 | 15.6 | - | 20/20 | 16.1 | - |
| drawer | 20/20 | 26.1 | - | 20/20 | 26.3 | - |
| sorter | 20/20 | 18.8 | - | 20/20 | 18.7 | - |
| rack | 20/20 | 18.1 | - | 20/20 | 18.1 | - |
| mug | 20/20 | 11.5 | - | 20/20 | 11.2 | - |
| lid | 20/20 | 17.5 | - | 20/20 | 17.3 | - |
| slot | 20/20 | 16.3 | - | 20/20 | 16.4 | - |
| pour | 20/20 | 17.2 | - | 19/20 | 16.9 | unreachable (90328) |
| **total** | **240/240** | | | **238/240** | | |

- **H18 holds** (>= 18/20 on fresh scenes on each of the four tasks): 20, 20, 20, 19.
- **H20 holds.** The eight older programs: 159/160 on fresh scenes, none under 19/20 (asked: >= 18 each). Gemma's three rack programs on v6: 98, 98, 98 (asked: median >= 95).
- The two fresh misses: corner 87336 (the hand swept the box aside on its way in, see below) and pour 90328 (the pour was refused as out of reach after the cup
  had been picked up).

### Gemma's old programs, unchanged, on both libraries
`swap7.sh`: the programs Gemma 4 31B submitted in milestone 5, only `lib5` replaced by `lib6` in the import; the same 100 new scenes (+400..499), the
same smooth robot, the time limits of the model runs.

| program | v5 | v6 (95 % interval) | difference | only v6 / only v5 | failures on v5 | failures on v6 |
|---|---|---|---|---|---|---|
| bridge_rep2 | 21/100 | 50/100 (40-60) | 29 | 30 / 1 | 19 unreachable, 18 grasp_miss, 17 perception, 13 toppled, 4 not_spanning, 3 dropped, 3 not_placed, 1 gap_too_small, 1 crash | 24 occupied, 10 unreachable, 9 toppled, 3 dropped, 3 grasp_miss, 1 not_spanning |
| bridge_rep3 | 6/100 | 63/100 (53-72) | 57 | 57 / 0 | 40 perception, 22 grasp_miss, 10 unreachable, 8 toppled, 7 dropped, 7 not_placed | 19 occupied, 10 toppled, 4 grasp_miss, 1 unreachable, 1 perception, 1 not_spanning, 1 too_wide |
| bridge_rep5 | 17/100 | 40/100 (31-50) | 23 | 25 / 2 | 37 perception, 23 crash, 17 grasp_miss, 4 toppled, 2 not_spanning | 48 occupied, 8 toppled, 2 grasp_miss, 1 not_spanning, 1 perception |
| rack_rep1 | not run | 98/100 (93-99) | - | - | - | 2 perception |
| rack_rep2 | not run | 98/100 (93-99) | - | - | - | 2 perception |
| rack_rep3 | not run | 98/100 (93-99) | - | - | - | 2 perception |
| toybox_rep1 | 0/100 | 0/100 (0-4) | 0 | 0 / 0 | 99 crash, 1 perception | 99 crash, 1 perception |
| toybox_rep2 | 0/100 | 61/100 (51-70) | 61 | 61 / 0 | 63 perception, 30 unreachable, 5 box_moved, 2 too_wide | 25 perception, 8 occupied, 2 not_covered, 1 unreachable, 1 grasp_miss, 1 box_moved, 1 too_wide |
| toybox_rep4 | 0/100 | 0/100 (0-4) | 0 | 0 / 0 | 51 perception, 42 unreachable, 5 too_wide, 1 not_placed, 1 dropped | 78 unreachable, 22 perception |

- **H19 holds** (asked: >= 10 points): mean of the six toybox and bridge programs 7.3 -> 35.7, +28.4 points. Of 600 paired scenes 173 succeed only on v6 and 3 only on
  v5. Of the 99 scenes that v6 refused as "occupied", none had succeeded on v5.
- **The gain is uneven.** Four programs gain 23 to 61 points; two stay at 0. toybox rep1 passes a number where a part is wanted (99 crashes). toybox rep4 asks to carry
  the lid 4 cm above the box, higher than the arm reaches there (78 refusals).
- **What still fails on v6 is partly the library.** In about 21 scenes toybox rep2 and rep4 lose the lid: the program forgets the lid's 7 mm skirt when it puts the lid aside, the
  lid slides up against the box, and v6 then cuts the joined shape wrongly and drops the lid's points without a word. Traced against the true poses in one scene
  (`probes/lidgone7.py`, 98406); the others were only seen to end the same way, with the box alone in the last picture.
- Both rack misses (94419, 94422; the rack is not recognised) are the same on v5: an old gap, not a new fault.
- These programs were written against v5's document and never saw v6's refusals. What Gemma does with v6's messages is not tested here.

### The runner reads misplaced ACTION lines (H21)
**H21 holds.** Of 448 stored replies of milestones 1-5, 86 had been refused over a misplaced ACTION line; all 86 are read now and the other 362 keep their
verdict (`python3 reply7.py --audit`). New condition `text_v6`: library v6, smooth robot, this reading, no ACTION line = TEST. Older conditions keep
their code path. The whole loop was run offline with a stand-in for the model (`probes/fake_runner7.py`).

### Holding the plate under its rim (H22, the owner's idea)
**H22 is falsified in the simulator.** A finger needs about 16 mm of free height; 9-15 mm are free under the brim. At 10-15 cm from the base the hand
gets under it in 0 of 100 scenes. Pushing the plate 10 cm outwards first, a fingertip does hook the brim and lifts it, but the simulated jaws stop 3.2 mm
apart and the brim is 2.5 mm thick, so nothing is clamped.
The present grip pinches the brim across and stands the plate up while lifting; the weight then rests on the lower finger: 16/16 sampled plates and
16/16 slippery heavy ones (friction 0.25-0.40, 60-120 g), largest shift in the jaws 2.0 mm. The 6 lost plates of milestone 5 had not slipped: the
library misread the picture of the hanging plate and tilted the hand wrongly. v6 looks again after an impossible reading: no plate dropped in 300 runs
(three programs, the same 100 new scenes).
**What the simulator cannot show:** a plate cracking or bending, worn pads, a real jaw that closes fully. A video of a real plate sliding or snapping decides
whether the rim grip is worth building for the real arm.
**Withdrawn:** `under_rim.json` said a finger fits in 95 of 100 scenes after dragging. It understated the finger's height at the rim by 2-4 mm.
v6 now lists the ways to hold a part, safest first, with a risk and a reason in words (`grips`), and the trace says which was used.

### What was wrong in the library (found while solving the four tasks)
| fault, also in v5 | v6 |
|---|---|
| parts that touch are seen as one | the outline of every part seen or put down is remembered; a part that only moved is not cut |
| a carried part goes straight through a standing neighbour | every known part on the way counts as an obstacle |
| a taken place is accepted | refused, naming the part and the nearest free spot; under 8 mm of room gives a warning in the trace |
| a thin plank reads as a missed grasp and is put down again | squeezed and tested deeper |
| the jaw opens to full width inside a small box and lifts it | it opens as far as there is room |
| a hanging lid or plate is measured up to 7 mm or 70 deg off | measured from its edges; an impossible reading triggers another look |
| knob, burner, mark, fence walls have no name; no turning, no pushing | kinds `knob`, `mark`, `wall`, colours, `turn` (8 of 8 within 2.3 deg), `push` |

### Mistakes of mine in this milestone
- A fix for the dish rack broke the stove (6 of 11 scenes, 20 of 20 before): with a pot on it, it was taken for a rack. The full gate caught it, a smoke test
  would not have. Two full gates were therefore stopped and restarted (`results/m7/aborted/`, `*_dev1`, `*_dev2`).
- `push` is only good for low parts: a 6.2 cm cup was knocked over (0 of 3), so parts over 5.5 cm are refused. To a free point it lands within 6 mm in 10 of
  12 tries on a plate and a small block; one stopped 13 mm short, one overshot by 11 mm. The big box could not be pushed freely from where it stood (0 of 3).
- `push` can sweep the part away on its way in: when the pose above the start point is out of reach, the hand goes there at working height. That is the one corner
  miss on fresh scenes (87336). Known, not fixed: the library is frozen.

### Known faults of the frozen v6 (to fix before the next sealed tasks)
1. A part that lands off its place and touches another can be lost (above). 2. `push` can come in at working height when the pose above is out of reach. 3. A refusal at
the carry height does not say "carry it lower". 4. The dish rack is not recognised in about 2 of 100 scenes.
5. `look_held` gives the middle of the points it sees as the part's middle; where the hand covers one side, that is off. Reported by the UR5e session (library v5, 6-12 mm in
four failed scenes of a bottle task). v6 has the same code, and its limit of 30 mm does not catch it; not measured on v6 yet.

### Limits
Simulation only. v6 was developed on these four tasks and its author wrote the programs, so 79/80 is an upper bound for a model, not a prediction. Looking and
computing cost no simulated time. The next test, Gemma with v6 on new sealed tasks, is proposed in PLAN.md ("Milestone 8") and has not started.

## Milestone 8: four new tasks nobody had tuned for (2026-12-25)

**Gemma 4 31B solves one of the four new tasks (jar: 98-99 of 100) and gets 0 on the other three, with library v6.1 as with v5. The library can do all four: my own
programs on the same frozen v6.1 score 98, 83, 96 and 96 on the same scenes.** Better helpers did not make the model go further on tasks that need a step no helper covers.

Everything here is simulation, in this container (CPU, nothing rented). [M] = measured. Plan and hypotheses: PLAN.md, "Milestone 8", fixed before the code. Library `lib61/`
frozen at 210d75ea; all 28 hashes in `results/m8/freeze.sha256` unchanged after the last run. The tasks were built by a separate agent that never saw the library, and opened only after the freeze.

### Final scores, 100 scenes each [M]
| task | Gemma, v6.1 (3 sessions) | Gemma, v5r (3 sessions) | my program, v6.1 |
|---|---|---|---|
| jar (near 1): pour beads into a jar, put the lid on | 99, 98, 99 | 98, 98, 99 | 98 (93-99) |
| slidebox (near 2): slide a lid open, take the block out, close it | 0, 0, 0 | 0, 0, 0 | 83 (74-89) |
| chest (far 1): open a hinged lid, cube in, shut it | 0, 0, 0 | 0, 0, 0 | 96 (90-98) |
| bottle (far 2): cube off the coaster, stand the bottle on it | 0, 0, 0 | 0, 0, 0 | 96 (90-98) |

`text_v5r` = library v5 with the same robot, the same reading of replies and the same common text, so only the library and its document differ. In brackets: 95 % interval.
**My programs are not a fair rival to Gemma.** I wrote the library, I could test as often as I liked, and I read true positions in separate diagnostics. They show what the library
allows, nothing about how hard the tasks are for a model. They use only camera and sensors, but also arguments that the document hides (below).

### Against the hypotheses
| | asked | measured | verdict |
|---|---|---|---|
| H24 near tasks, v6.1 | mean >= 50; falsified < 20 | 49.3 | **neither**; it is the jar alone (98.7 and 0) |
| H25 v6.1 against v5r, near | >= 20 points; falsified < 5 | 0.2 | **falsified** |
| H26 far tasks, v6.1 | mean >= 20; falsified at 0 | 0 | **falsified** |
| H27 toybox lid lost | <= 2 of 40 scenes, each program | 0 and 0 (v6: 11 and 12) | **holds** (development scenes) |

### Every session
Driver `drive_m8.py`, 10:59 to 18:20 UTC, repo 368c828b, no aborts. 4.95M tokens in, 1.51M out; **the price is unconfirmed**. `?` = that SUBMIT was refused before it ran.

| task | condition | session | replies | tests | dev scores of the SUBMITs | final /100 (95 %) | failures in the final | tokens in + out, k |
|---|---|---|---|---|---|---|---|---|
| jar (near 1) | text_v61 | rep1 | 2 | 1 | 20 | 99 (95-100) | 1 not_seated | 34 + 5 |
| jar (near 1) | text_v61 | rep2 | 2 | 1 | 20 | 98 (93-99) | 2 not_seated | 34 + 5 |
| jar (near 1) | text_v61 | rep3 | 3 | 2 | 20 | 99 (95-100) | 1 not_seated | 50 + 9 |
| jar (near 1) | text_v5r | rep1 | 2 | 1 | 20 | 98 (93-99) | 2 not_seated | 33 + 6 |
| jar (near 1) | text_v5r | rep2 | 2 | 1 | 20 | 98 (93-99) | 2 not_seated | 33 + 5 |
| jar (near 1) | text_v5r | rep3 | 2 | 1 | 20 | 99 (95-100) | 1 not_seated | 32 + 7 |
| slidebox (near 2) | text_v61 | rep1 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 38 perception, 33 unreachable, 29 grasp_miss | 269 + 75 |
| slidebox (near 2) | text_v61 | rep2 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 100 crash | 274 + 75 |
| slidebox (near 2) | text_v61 | rep3 | 15 | 10 | 0, 0, 0, 0 | 0 (0-4) | 100 unreachable | 275 + 70 |
| slidebox (near 2) | text_v5r | rep1 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 99 perception, 1 grasp_miss | 264 + 84 |
| slidebox (near 2) | text_v5r | rep2 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 100 crash | 239 + 91 |
| slidebox (near 2) | text_v5r | rep3 | 15 | 10 | ?, 0, 0 | 0 (0-4) | 100 crash | 239 + 77 |
| chest (far 1) | text_v61 | rep1 | 15 | 10 | 0, 0, 0 | 0 (0-4) | 99 unreachable, 1 grasp_miss | 261 + 72 |
| chest (far 1) | text_v61 | rep2 | 15 | 10 | 0, 0 | 0 (0-4) | 99 unreachable, 1 grasp_miss | 257 + 74 |
| chest (far 1) | text_v61 | rep3 | 15 | 10 | 0, ?, 0, 0 | 0 (0-4) | 95 occupied, 4 unreachable, 1 grasp_miss | 276 + 86 |
| chest (far 1) | text_v5r | rep1 | 15 | 10 | 0, 0, 0, ? | 0 (0-4) | 100 unreachable | 244 + 77 |
| chest (far 1) | text_v5r | rep2 | 15 | 10 | 0, 0, 0, ?, 0 | 0 (0-4) | 100 perception | 239 + 82 |
| chest (far 1) | text_v5r | rep3 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 100 unreachable | 256 + 72 |
| bottle (far 2) | text_v61 | rep1 | 15 | 10 | 0, ?, 0 | 0 (0-4) | 100 unreachable | 274 + 94 |
| bottle (far 2) | text_v61 | rep2 | 15 | 10 | 0, ?, 0, 0 | 0 (0-4) | 86 perception, 14 grasp_miss | 290 + 94 |
| bottle (far 2) | text_v61 | rep3 | 15 | 10 | 0, 0, 0, 0 | 0 (0-4) | 84 crash, 14 grasp_miss, 2 perception | 279 + 95 |
| bottle (far 2) | text_v5r | rep1 | 15 | 10 | 0, 0 | 0 (0-4) | 76 unreachable, 14 grasp_miss, 10 perception | 261 + 84 |
| bottle (far 2) | text_v5r | rep2 | 15 | 10 | 0, 0, ? | 0 (0-4) | 83 perception, 15 grasp_miss, 1 unreachable, 1 crash | 261 + 84 |
| bottle (far 2) | text_v5r | rep3 | 15 | 10 | 0, 0, 0, 0 | 0 (0-4) | 83 unreachable, 14 grasp_miss, 2 perception, 1 too_wide | 272 + 92 |

All six jar sessions fail on the same two scenes, 88339 and 88380 (or on 88339 only), and so does my program.

### Why Gemma stays at 0 [M]
- **No program succeeded even once.** Of the 270 replies for the three unsolved tasks, 27 were refused before running (18 wrong calls, 9 forbidden names such as `locals`) and 243 ran:
  0 successes in 1,800 practice and development scenes.
- **It calls helpers and does not build motions.** All 270 programs use `pick_for` and `put`. None uses `r.follow` or `tilt_pose`, the two calls on which my chest and bottle programs
  rest; 5 use `plan_grasp`. Both calls are in the document, as names in a list, without an example.
- **It asks a helper for what that helper cannot do.** slidebox: `slide` (33 of 90 programs) takes a knob on a side, this one is on top. chest: `reorient` refuses the lid's swing
  (in the session I traced, after about 16 deg). bottle: `reorient` refuses the 90 deg turn at the place where Gemma asks for it; my program does the turn on the way there.
- **Program errors:** 56 of the 243 programs that ran (23 %) hit one in at least one scene, 28 on each library. Frequent: a `Place` or an (x, y) where an (x, y, z) is wanted, and
  `Scene.all(exclude=...)`, which does not exist. The check before the run misses these.
- The pattern over all milestones so far: the tasks the model solves are those where helpers cover every step. That is my reading, not a test.

### My programs (`programs8/`)
Development on scenes +100..119, any number of runs; then committed (fd476008) and run once on the final scenes, `bash gates_new8.sh final 300 "jar slidebox chest bottle" 100 4`.

| task | development runs, successes of 20 | final /100 | median time, s | failures in the final |
|---|---|---|---|---|
| jar | 20 | 98 | 25.4 | 2 not_seated |
| slidebox | 8, 16, 18, 20 | 83 | 23.3 | 8 box_moved, 6 unreachable, 2 not_closed, 1 dropped |
| chest | 3, 8, 5, 0 (my own bug), 7, 12, 12, 19 | 96 | 24.8 | 2 not_closed, 2 dropped |
| bottle | 0, 9, 9, 20 | 96 | 20.3 | 4 unreachable (the cube, before it is moved) |

- **slidebox was tuned to its 20 development scenes**: 20/20 there, 83/100 on new ones. 16 of the 17 failures come while closing the lid, with the block already on its pedestal: 6 times the
  knob cannot be gripped again, 10 times the push shifts the box by 5-10 mm or turns it, or leaves the lid 9 mm open. Not repaired: the finals are used up.

### What the four programs say about library v6.1
| finding | for the next version |
|---|---|
| no helper moves a part along an arc or a line it is bound to (hinge, track); `slide` covers a drawer only | one general step: hold a part, follow its path, with grasp and tilt searched together |
| `reorient` turns where it is asked and refuses if that spot is out of reach | search the way: turn where the arm can, then go there |
| `put` lifts over a tall thing near its path even when that height is out of reach (109 mm asked, hand 36 mm off, only a warning) | lower, go round, or refuse |
| going from the folded pose to a grasp does not avoid tall things: an open lid was hit in 6 of 20 scenes | plan round what stands there |
| `r.move_line` from the folded pose can lose its way (hand about 28 cm off) without a refusal | refuse |
| `plan_grasp` hides `check`, `clear`, `open_extra` and `first_ok` behind "..." in the document; my programs needed them | document them, with an example |
| `s.note(track_mm=...)` crashes, since the log uses that name | rename or refuse clearly |
| a coaster with a cube on it is seen as a `lid` with a knob | tell a knob from a loose block, or say that it may be either |

### Mistakes of mine in this milestone
- Two headings in the work log had guessed times (19:00 and 20:05 UTC instead of 18:32 and 18:42); corrected there.
- On the bottle I first blamed missing free space for 11 refusals and changed that; the result did not move (9 of 20 twice). The log showed the real cause, a carry height out of reach.

### Limits
Simulation only, one model, three sessions per cell, one text prompt without pictures of the scene. The four tasks are development tasks from now on.

## Milestone 9: a step for bound parts, and worked examples (2026-12-26)

**With the new step, Gemma 4 31B solves all three tasks it could not solve before: 85, 79 and 99 of 100 on average (slidebox, chest, bottle; milestone 8: 0). With worked examples alone it
stays at 0 in all nine sessions.** The model did not learn to build motions; the library took over the part it cannot do.

Everything here is simulation, in this container (CPU, nothing rented). [M] = measured. Plan and hypotheses: PLAN.md, "Milestone 9", fixed before the code (c50cdb1f). Library v7
frozen at d4d47376 (`results/m9/freeze.sha256`, `bash freeze9.sh check`). slidebox, chest and bottle are **no longer unseen tasks**: I knew them, and why Gemma failed on them, when I
wrote v7. The final scenes (+400..499) are new. Whether v7 helps on tasks that nobody had in mind needs new sealed tasks.

### What is new in v7
- **Both conditions** (`text_v7x` has only this): the faults of v6.1 fixed; wrong calls that Gemma made often are taken as they were meant or answered with a reason (`lib7/core.py`, `robot9.py`);
  two worked examples in the document, a full cup tilted by hand and a drawer pulled out by hand, taken from older development tasks; a pre-run check that knows field names (`precheck7.py`).
- **`text_v7` only:** the general step. Say the path, `move_along(r, along_track(...))`, `move_along(r, about_hinge(...))`, `place_upright(...)`; the library searches grasp, lean and way out for
  the whole path. With a third example, the same drawer with the step.
- The document of `text_v7` is about 3,300 characters longer (42.5k against 39.2k), so it leaves a little less room for traces in a request.

### My programs on v7 [M]
| task | development +100..119: success | time, s | failures (scene) | fresh: success | time, s | failures (scene) |
|---|---|---|---|---|---|---|
| toybox | 20/20 | 28.9 | - | 20/20 | 29.1 | - |
| bridge | 20/20 | 19.8 | - | 20/20 | 19.5 | - |
| stove | 20/20 | 16.6 | - | 19/20 | 16.2 | perception (86360) |
| corner | 20/20 | 21.6 | - | 19/20 | 22.0 | perception (87371) |
| tower | 20/20 | 15.9 | - | 19/20 | 16.4 | grasp_miss (95367) |
| drawer | 20/20 | 26.1 | - | 20/20 | 26.2 | - |
| sorter | 20/20 | 18.5 | - | 20/20 | 18.1 | - |
| rack | 20/20 | 17.3 | - | 19/20 | 17.2 | perception (94372) |
| mug | 20/20 | 11.2 | - | 20/20 | 11.4 | - |
| lid | 20/20 | 17.7 | - | 20/20 | 17.8 | - |
| slot | 20/20 | 16.0 | - | 20/20 | 16.3 | - |
| pour | 20/20 | 16.6 | - | 19/20 | 16.7 | dropped (90379) |
| slidebox | 20/20 | 24.9 | - | 19/20 | 25.3 | unreachable (89511) |
| chest | 20/20 | 29.3 | - | 18/20 | 29.7 | perception (84504), dropped (84517) |
| bottle | 20/20 | 20.7 | - | 19/20 | 20.6 | unreachable (85510) |
| **the 12 older** | **240/240** | |  | **235/240** | | |

Development scenes: v7 was tuned on them. Fresh scenes (+360..379 for the 12 older tasks, +500..519 for the other three): run once after the freeze, 291 of 300.
Every program passes the bar of 18 of 20 fixed in PLAN.md; chest is exactly on it. Examples in the documents, 20 development scenes each: 20, 18 and 19 of 20.

### Final scores, 100 new scenes each [M]
| task | with the step, `text_v7` (3 sessions) | mean | examples alone, `text_v7x` (3 sessions) | milestone 8, v6.1 and v5r (6 sessions) | my program, v7, fresh scenes |
|---|---|---|---|---|---|
| slidebox | 89, 80, 86 | 85.0 | 0, 0, 0 | 0 | 19 of 20 |
| chest | 88, 80, 70 | 79.3 | 0, 0, 0 | 0 | 18 of 20 |
| bottle | 99, 99, 99 | 99.0 | 0, 0, 0 | 0 | 19 of 20 |

Milestone 8 used other final scenes (+300..399) of the same tasks.

### Against the hypotheses
| | asked | measured | verdict |
|---|---|---|---|
| H28 with the step | mean over the three tasks >= 30; falsified if all nine sessions 0 | 87.8 | **holds** |
| H29 examples alone | at least one session >= 20; falsified if all nine 0 | all 0 | **falsified** |
| H30 step against examples alone | >= 20 points; falsified < 5 | 87.8 | **holds** |
| H31 programs with an error of their own, both conditions | <= 10 %; falsified >= 20 % | 28 of 201, 14 % (step 7 of 70, examples alone 21 of 131; milestone 8: 23 %) | **neither** |

### Every session
Driver `drive_m9.py`, 2026-12-26 20:00:39 to 2026-12-27 01:41:18 UTC, repo a696bdc0, library frozen at d4d47376, no aborts. 4.07M tokens in, 0.97M out; **the price is unconfirmed**. `?` = that SUBMIT was refused before it ran.

| task | condition | session | replies | tests | dev scores of the SUBMITs | final /100 (95 %) | failures in the final | tokens in + out, k |
|---|---|---|---|---|---|---|---|---|
| slidebox | text_v7 | rep1 | 8 | 3 | 16, 16, 16, 0, 0 | 89 (81-94) | 4 unreachable, 2 perception, 2 crash, 2 not_closed, 1 dropped | 155 + 32 |
| slidebox | text_v7 | rep2 | 15 | 10 | 14, 15, ?, 7, 10 | 80 (71-87) | 8 not_closed, 8 off_centre, 1 grasp_miss, 1 box_moved, 1 perception, 1 unreachable | 288 + 64 |
| slidebox | text_v7 | rep3 | 9 | 4 | 17, 0, 0, 17, 15 | 86 (78-91) | 9 unreachable, 3 perception, 1 dropped, 1 too_wide | 177 + 37 |
| slidebox | text_v7x | rep1 | 15 | 10 | 0, 0, 0, ?, 0 | 0 (0-4) | 100 crash | 305 + 68 |
| slidebox | text_v7x | rep2 | 15 | 10 | 0, 0, 0, 0 | 0 (0-4) | 100 crash | 298 + 76 |
| slidebox | text_v7x | rep3 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 53 perception, 36 box_moved, 8 unreachable, 3 not_closed | 308 + 72 |
| chest | text_v7 | rep1 | 10 | 5 | 15, 5, 0, 17, 0 | 88 (80-93) | 6 dropped, 3 unreachable, 2 perception, 1 grasp_miss | 197 + 46 |
| chest | text_v7 | rep2 | 15 | 10 | 8, 14, 8, 11, 13 | 80 (71-87) | 9 unreachable, 7 dropped, 2 occupied, 2 perception: chest not found | 300 + 64 |
| chest | text_v7 | rep3 | 8 | 3 | 9, 14, 7, 14, 14 | 70 (60-78) | 15 dropped, 14 unreachable, 1 not_closed | 162 + 29 |
| chest | text_v7x | rep1 | 15 | 10 | 0, 0, 0, ?, 0 | 0 (0-4) | 50 occupied, 50 grasp_miss | 296 + 73 |
| chest | text_v7x | rep2 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 99 occupied, 1 unreachable | 300 + 74 |
| chest | text_v7x | rep3 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 96 occupied, 3 unreachable, 1 dropped | 287 + 77 |
| bottle | text_v7 | rep1 | 2 | 1 | 20 | 99 (95-100) | 1 perception | 37 + 6 |
| bottle | text_v7 | rep2 | 2 | 1 | 20 | 99 (95-100) | 1 perception | 37 + 6 |
| bottle | text_v7 | rep3 | 2 | 1 | 20 | 99 (95-100) | 1 perception | 37 + 5 |
| bottle | text_v7x | rep1 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 99 crash, 1 perception | 285 + 79 |
| bottle | text_v7x | rep2 | 15 | 10 | 0, 0, 0, 0, 0 | 0 (0-4) | 94 unreachable, 5 occupied, 1 perception | 300 + 78 |
| bottle | text_v7x | rep3 | 15 | 10 | 0, 0, 0, 0 | 0 (0-4) | 98 unreachable, 2 perception | 300 + 82 |

### What made the difference [M]
- **The model uses the step at once.** 65 of 71 programs with it call `move_along`, 6 call `place_upright`. All three bottle sessions took two replies: one test, one submission, 20 of 20.
- **The examples changed how Gemma programs, not the outcome.** With examples alone 84 of 135 programs search a grasp of their own with `plan_grasp` and 62 give it a check of the way, as the examples do; 18 use
  `r.follow`. In milestone 8: 5, 0 and 0 of 270. Still no final scene solved, and 2 of 1,090 practice and development scenes.
- **Where examples alone fail.** chest: the lid is left half open (median 18 to 30 deg in the finals), and the cube's place is then refused as taken. bottle: the 90 deg turn is asked for where
  the bottle was picked up, out of the arm's reach; the refusal says to turn it nearer the base or higher, and in sessions 2 and 3 the final program still fails there (94 and 98 scenes); session 1 ends in
  a program error. slidebox: two sessions end in a program error in every scene.
- **The nearest miss with examples alone:** slidebox, session 3. It solved 2 of 3 practice scenes in one test, and in its final the block stood on the pedestal in 47 of 100 scenes, but no scene was finished.
  In the scene I traced (89112) its own sliding loop stops at the first step, and the hand sweeps the lid open by accident on the way home. My idea that one wrong sign in the closing move was to
  blame is falsified: with the sign corrected 0 of 20, like the original (`results/m9/diag/`).
- **Later submissions are often worse.** slidebox session 1: 16, 16, 16, 0, 0; chest session 1: 15, 5, 0, 17, 0. Keeping the best submission matters.
- Reading [not a test]: the model picks a step and states the path; the search over grasps, leans and reach is what it does not get right by hand, even with a pattern to copy.

Clip (sent to the owner; videos are not kept in git, `probes/film10.py` makes it again): Gemma's programs with the step (session 1) and with examples alone (session 3) in the same three final scenes, each the first
one that the program with the step solved.

### Faults of v7 found in these runs (to fix in the next version)
- **A second look loses the chest.** Right after `move_along` opened the lid, chest and lid are told apart; one more `see(r)` merges them into one tall block in 32 of 100 scenes (each session).
  Gemma's programs look again, mine does not. Solved with the chest still seen: 164 of 192; with the chest lost: 63 of 96. 33 of the 62 chest failures lie in the second group. An association, not yet a test.
- bottle: all three sessions fail on the same single scene, 85493 (perception).
- Candidates from the session on other arms (its reports, not checked here): turn the elbow first or in place, keep the palm off a cup's mouth, a grip force per part, a stop on contact.

### Limits
- **Not a test on unseen tasks.** I wrote the step knowing these three tasks. It is general in form (track, hinge, stand up), but only new sealed tasks can show whether it helps beyond them.
- Simulation only; one model; three sessions per cell. The interval in the table covers the scenes, not the spread between sessions (chest: 70 to 88).
- Requests above the size limit get their traces shortened: 51 requests over 71 replies with the step, 49 over 135 with examples alone. It hit the better condition harder, so it does not explain
  the gap.
- The two conditions differ in the step and in the one example that shows it. They are tested as a package.

## Retry option: keep working until the job is done (2026-12-27)

**It works, but it did less than I had predicted: with library v7.1 it cures 17 of 38 failures and loses one solved scene, 42 % of the failures net (asked: half). Far more came from the faults that
building it uncovered: v7.1 without any retry solves 562 of 600 fresh scenes, v7 445.** Programs written as a list of jobs solve 297 of 300.

Owner's request: "when failed we need a retry mechanism like a continous work we need to make this as an option". How to use it: `RETRY.md`. **Off by default**; with it off, 12 scenes gave records identical to the
old runner. Everything is simulation in this container, nothing rented, no model was called: Gemma's programs are the unchanged ones of milestone 9. [M] = measured. Plan and hypotheses: PLAN.md, "Retry
option". Frozen at e4cc8f71 (`bash freeze10.sh check`); the judging script was committed before any fresh scene was run.

### What was built
- `keep_going.py` (`--retry N`): an unchanged program goes on where it stopped. Steps that still hold are kept, an action that came undone is done again by itself, and it gives up with a reason when the same
  failure repeats.
- `jobs.py`: a new program as a list of jobs, each with a test for "done". `programs_jobs/`: slidebox, chest and bottle written that way.
- `checks/`: goal tests from the camera, **written by hand** from the task text.
- Library v7.1 (`v71/`): seven faults of v7 fixed, listed in `v71/CHANGES.md`. Gates: 300 of 300 (15 known tasks, option off).

### Gemma's six unchanged programs, 100 fresh scenes each (+700..799, run once) [M]
| program | v7, off | v7, retry | v7.1, off | v7.1, retry |
|---|---|---|---|---|
| slidebox gemma1 | 82 | 81 | 93 | 92 |
| slidebox gemma2 | 69 | 82 | 84 | 97 |
| slidebox gemma3 | 79 | 79 | 95 | 95 |
| chest gemma1 | 77 | 83 | 97 | 98 |
| chest gemma2 | 72 | 93 | 97 | 98 |
| chest gemma3 | 66 | 83 | 96 | 98 |
| **all, of 600** | **445** | **501** | **562** | **578** |

Net failures removed by the retry: v7.1 **42 %** (17 cured, 1 lost), v7 36 % (61 cured, 5 lost). Simulated time per scene on v7.1: 30.1 s off, 31.0 s on; the retry did something in 43 of 600 scenes.

### My three programs as jobs, v7.1, up to 3 retries [M]
slidebox 99, chest 98, bottle 100 of 100. A retry was at work in 11 of the 300 scenes and 8 of these were solved. There is no arm without retry, so this does not show what the retry adds.

### Against the hypotheses
| | asked | measured | verdict |
|---|---|---|---|
| H32 cures | at least 50 % of the failures removed on v7.1; falsified below 25 % | 42 % net | **not reached, not falsified** |
| H33 no harm | at most 1 % of the solved scenes lost; falsified from 3 % | 1 of 562 (0.2 %, 95 % interval 0.0 to 1.0 %) | **holds** |
| H34 jobs | at least 97 of 100 each; falsified below 93 | 99, 98, 100 | **holds** |

### What to make of it
- **One program carries the result.** 13 of the 17 cured scenes belong to slidebox gemma2, which puts the block 10 to 14 mm off the middle (allowed: 10); the repair sets it straight. The other five programs go from
  478 to 481 of 500.
- **The poorer the library, the more a retry is worth.** On v7 it cures 61 scenes, 47 of them with the three chest programs, but it does not reach v7.1 without any retry (501 against 562), and it loses 5 of 445
  solved scenes (1.1 %, just above the 1 % asked for on v7.1). Fixing the cause beat trying again; both together are best (578).
- **A retry cures bad luck, not a wrong request.** A cube that slips or a block that lands askew is cured. The 22 failures left come from 11 scenes, and the same scene defeats several programs: the box or the block
  was pushed away (89720, 89795), the camera does not find the block (89728, 89743, 89764), a lid jams (84743).
- **The practice scenes promised too much:** 93 % of the failures removed there, counted against v7 and on scenes I had tuned on.
- **The goal test decides what the robot can notice.** Mine called a lid shut that was 6 mm open (89747, all three programs), and called a block off centre that was 9.4 mm off and counted as solved; repairing it knocked
  it over (89727, the one scene lost).
- **A crash is not retried.** Two scenes end because the program hands an empty search result to the library. To the robot that is a missed look and it could be repeated. That is the clearest gap in `keep_going.py`.

### Limits
- slidebox, chest and bottle are known tasks. The goal tests are mine; whether Gemma can write them, or programs as jobs, is not tested and needs model runs.
- The option allows 180 s per scene, off 60 s. No v7.1 failure with the option off ended at the 60 s limit, so the longer time alone explains none of the cured scenes.
- The fresh scenes +700..799 are used up. The gaps above are not fixed; a next version needs new scenes.
- The clip shows three scenes picked because the retry worked (89770, 89750, 84728).

## Library v7.2: the Franka patch, checked and taken with two corrections (2026-12-29)
**v7.2 = v7.1 + the changes of the embodiments session for the Franka + two corrections made here.** On the SO-101 and the UR5e it is the same as v7.1 in every event of every run compared (300 and 70). On the Franka, 160 new scenes of 8 tasks: v7.1 136, **v7.2 159**, none lost; nearly all of it the plate rack (1 to 19 of 20) and pouring (15 to 20).
- The patch as delivered passed the rule written before the runs, but that rule missed a loss: on the slidebox, a task the other session had never run on the Franka, it solved 33 of 40 where v7.1 solves 39. Its rule for the hand's room outweighed v7's own rule for a part in an open box. Repaired: 39 of 40.
- Second correction: the gentle grip for dishes stayed on for the next knob, drawer or lid. It changed no result here.
- Not repaired, older than the patch: `fold` assumes a five-joint arm and ends some box-lid scenes on the Franka with an error; the toybox program does not find its parts there (0 of 10).
- Table, limits: `v72/CHANGES.md`. How it was run: `v72/check/README.md`. Records: `results/v72/`. The Franka's robot layer is on branch `claude/embodiments-ur5e`; it is not in this folder. Simulation only.
