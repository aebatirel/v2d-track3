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
