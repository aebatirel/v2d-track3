# VLM orchestrator over our action library: plan (protocol v3, fixed 2026-12-22 before any model run)

**Owner's direction (2026-12-22).** No VLA or world-action model. A vision-language model (video-capable ones too)
is the orchestrator: it watches the human demo video and writes a *generalized policy*, a program that only calls our
action library. The library does all motion, force and checks. The program must work on every randomised scene of
the task, not on one.

**Correction, 2026-12-24 (cost and tier of every Gemini API run in milestones 1-5).** These documents call the runs
"free tier, $0". That was an assumption, never checked. The full 429 message on 2026-12-24 names the quota
`GenerateContentPaidTierInputTokensPerModelPerMinute-PaidTier2` (16,000 input tokens per minute): the key belongs to
a project on Paid Tier 2. Google's pricing page (read 2026-12-24) lists Gemma 4 as "Free of charge" on the free tier
and "Not available" on the paid tier, so no paid price is published, and nothing we can read from here says whether
these calls are billed. Read "$0" as "no published price; not confirmed on the bill". Only the project's billing
page can settle it.

## Measured starting point (so101-viz `v2d_demo/llm_test`, 2026-12-09, read before this plan)

Text-only models wrote programs on library v2 (`actions2/API_v2.md`), from a written task spec plus the video's
numbers (`skill_<task>.json`), with a test-then-submit loop (protocol v2b):

| task | Gemma 4 31B, final /100 | reference program, final /100 |
|---|---|---|
| mug (held out from v2) | 0 (100 unreachable) | 99 |
| pour | 0 (100 unreachable) | 100 |
| lid | 0 (100 crash) | 100 |
| slot | 18 | 100 |

Other models (Gemma 4 26B A4B, Qwen 4 35B A3B local, Nemotron 3.5 VL) under v1: 0-12/100, except Qwen 4 on lid
(50/100). The v2 README's reading: most failures were **planning** (later poses unreachable with the chosen grasp)
and the **program's own perception** (point-cloud geometry written by the model), not crashes; practice passes on 3
scenes did not carry over to 20 development scenes.

## Hypothesis behind v3

The models failed at the layer where they had to do geometry. Raise the library's level so that geometry is the
library's job:

1. **Typed parts** (`see`): the library classifies what the camera sees into generic kinds (`tray`, `cup` with its
   rim and any `handle`, `lid` with its `knob`, `board`, `block`) with their measurements. The program chooses parts
   by kind and relation, not by writing point-cloud code.
2. **Sequence-aware moves** (`pick_for` + `put`): the program states where the part must go (a `Place`, built by
   `place_in`, `place_at`, ...) and any orientation goal (`turn_for`); the library searches the grasp (side, height,
   azimuth, jaws clear of handles) so that *every* later pose of that plan is reachable with the same grasp, retries
   from the other side, and puts the part down with checks.
3. **Contracts.** Every v3 function documents what it needs, what it does, when it ends, how it is checked and its
   failure labels (the "contract" from the 2026-12-22 discussion).

The orchestrator's job is then what a person integrating a task does: which part is which, the order of steps, the
relations and orientation goals, and which of the video's numbers to use. That is where a VLM watching the video
should help.

## Milestone 1 (this plan): mug, one task end to end

- **Task:** the kit's `mug` scene (`sim/mug.py`): a mug into a fixed basket, upright, handle to +x. The video is
  public episode 11 (Cup_Stack, a person puts a cup into another cup), the source of `skill_mug.json`.
- **Not a held-out test.** I designed v3 after reading the v2 mug reference program (`programs/v2/mug.py`), so mug is
  a development task for v3. Held-out tasks come in milestone 2 (below).
- **Gate before any model run:** my own v3 mug program (`programs3/mug.py`, short, library calls only) must succeed
  on >= 18 of the 20 development seeds. If v3 cannot express the task in a short program, the library is wrong and
  is fixed first. The library is then frozen (commit recorded) for the model runs.
- **Conditions** (one variable at a time):
  - **C1 text:** v3 API + the written task spec (`specs3/mug.md`, the v2 spec with its API references updated) +
    `sk`. Isolates the library change against v2b's 0/100.
  - **C2 video:** v3 API + a goal-only spec (`specs3/mug_goal.md`: the goal, the scene facts and the scoring, but
    not what the person in the video does) + `sk` + frames sampled from episode 11's head-camera video. Tests whether
    the video can replace the written description of the demonstration.
- **Model:** `gemini/gemma-4-31b-it` (open weights, runs on a local GPU; Gemini API free tier, $0), the same model
  and route as the v2b baseline. Paid models (Gemini Flash / Pro, Gemini Robotics-ER) only after the owner's
  go-ahead with a cost estimate.
- **Protocol:** v2b unchanged except the library, the specs and (C2) the frames: compact context, 10 tests on 3
  practice scenes, 5 submissions on 20 development scenes, 15 replies, the best submission scored once on 100 final
  scenes; feedback from the program's own logs and the robot's sensors only (`diagnostics=False`).
- **Seeds (new, never used for anything else):** mug practice 93000-93002, development 93100-93119, final
  93200-93299. My gate program uses the development seeds only; the final seeds are run once per scored program.
- **Frames (C2):** 16 frames evenly spaced over episode 11 of `observation.images.ego_cam_a`
  (huggingface.co/datasets/nvidia/video_to_data_challenge, track_3/public, CC-BY-4.0), 640 px wide JPEG, sent as
  images in the first message (and in every compact request). Not committed (regenerable); their sha256 are.
  No parquet is read; no mocap; no ground truth reaches the model.

### Amendment 1 (2026-12-22, after the gate, before any model run): three conditions

- C2's `sk` keeps the video's numbers, but its spec drops the sentence saying what the person does, and `sk` loses
  its `task_in_video` field (it names the task). That leaves C1 and C2 differing only in prose against frames.
- **C3 video only:** goal-only spec + frames, no `sk` (the spec says `sk` is not used). Tests whether the VLM can be
  the extractor too, with the library's defaults standing in for the measured numbers.
- Frames: 12 instead of 16, so every compact request stays under Gemma's 16k input tokens per minute (v2b's
  quota); checked with countTokens before the runs.

### Predictions (falsifiable)

- **H1 (library level):** under C1, Gemma 4 31B's final score is >= 50/100 (v2b: 0/100). Falsified if < 20/100.
- **H2 (video):** C2's final score is within 15 points of C1's. Falsified if C2 < C1 - 15. One repetition each, so
  only large effects count; a second repetition is run if the two differ by 10-20 points.
- **H3 (video only):** C3's final score is >= 50/100. Falsified if < 20/100.
- Either way the runs report: final score with a Wilson 95 % interval, failure labels, tokens, model time and cost.

## Milestone 2 (after milestone 1): held-out tasks

- Library v3 extended with lid (dev task, reference read): set aside, put back on a rim, follow a video path,
  keep above a region. Then frozen.
- Held out: **pour** and **slot**. I do not read their reference programs (`programs/pour.py`,
  `programs/slot.py`, `programs/v2/{pour,slot}.py`) or v2 specs before v3 is frozen; I read their specs only
  afterwards, to write their v3 specs. A task the frozen library cannot express is a measured failure of the
  library, not something to fix by editing it.
- Same conditions, models and protocol; new seeds 90xxx (pour), 91xxx (lid), 92xxx (slot).

## Files

`lib3/` (library v3 on top of `actions2`, imported read-only from so101-viz), `lib3/API_v3.md`, `programs3/`,
`specs3/`, `get_frames.py`, `run_vlm.py` (the runner: so101-viz `llm_test/run_llm2.py`'s loop, with v3 seeds, the
v3 static check and image parts), `runs/` (every prompt, response, program, check, trial and feedback, as v2).

## Milestone 2 (fixed 2026-12-22, after milestone 1's results, before any milestone-2 run)

Milestone 1 showed the task-level library lets Gemma 4 31B write a working mug program (97-98/100), but the
programs never used the video, and mug was not held out. Milestone 2 tests both.

### Library v3.1 (grown on lid only, then frozen)

- Read for this: lid's v2 spec (`llm_test/specs_v2/lid.md`), `skill_lid.json` field names, `programs/v2/lid.py`
  (read in milestone 1), the v2 library's own code. **Not read** until v3.1 is frozen: anything about pour and slot
  (specs, reference programs v1/v2, `sim/pour.py`, `sim/slot.py`, their skill files' contents). Only the episode
  numbers of their skill files were read (pour: 21, slot: 24).
- Additions, all generic: a circularity test so round rims (pots up to 7.5 cm radius) are cups and square baskets
  stay trays; `place_aside` (a free reachable spot beside a part); `place_on` (on top of a cup's rim or a part's top,
  with how deep the held part reaches below its reference point, e.g. a lid's skirt); `put(..., compliant=,
  search_axis=)` exposing v2's compliant and searching descents (insertion); knob-held parts hang, so `pick_for`
  does not judge them by the tracking error. No tilting/pouring skill is added: v2's `tilt_pose` stays the only
  tool for that, so pour also measures what happens when the library lacks the action.
- **Gates before freezing:** my v3.1 lid program >= 18/20 on lid dev seeds 91100-91119, and the milestone-1 mug
  program still >= 18/20 on mug dev seeds 93100-93119 (no regression).

### Tasks and conditions

- Tasks: **lid** (dev task for v3.1, video = public episode 2), **pour** and **slot** (held out; videos = episodes
  21 and 24, the sources of their skill files).
- **T (text):** the v2 written spec (API references updated) + `sk`, as C1.
- **V (video defines the goal):** the spec keeps the scene facts (what the parts are, sizes, physics, camera) and any
  required checkpoint, but not the goal, the scoring rules, the failure labels or the video's numbers. It says:
  "do with these parts what the person in the video does with theirs". 12 frames of the episode (cam a). No `sk`.
  Feedback hides the scorer: a failed scene reads "did not end as in the demonstration" (or the label the program
  itself returned), with no scorer measurements; the trace of the program's own logs is kept.
- Model: Gemma 4 31B (free tier), protocol as milestone 1. One repetition.
- Seeds (new): pour 90000/90100/90200, lid 91000/91100/91200, slot 92000/92100/92200 (practice / dev / final).

### Predictions (falsifiable)

- **H4 (held out, text):** under T, pour and slot each score >= 50/100 final. Falsified per task if < 20/100.
  (v2b, same model: pour 0, slot 18.) My expectation, stated before running: slot may pass; pour is likely to fail,
  because v3.1 has no tilting skill.
- **H5 (video defines the goal):** under V, lid scores >= 50/100 (falsified if < 20), and on each task V is within 20
  points of T (falsified if V < T - 20).

## Milestone 3 (fixed 2026-12-23, after milestone 2's results, before any milestone-3 code or run)

The owner chose to fix the library gaps milestone 2 found. Evidence (results/README.md, milestone 2) and a short
review:
- Code as Policies (Liang et al. 2022, arXiv 2209.07753): what a model can write is bounded by the perception and
  control primitives it is given. Pour had no tilt action; slot had no way to turn a part except by a cup handle.
- Olausson et al., "Is Self-Repair a Silver Bullet for Code Generation?" (ICLR 2024, arXiv 2306.09896): repair is
  bottlenecked by feedback quality. v3.1 reported a bad orientation request as `'perception'` (all 100 of slot V's
  final failures), which points the repair the wrong way.
- Anthropic, "Writing effective tools for agents" (2025): design interfaces for the agent, with specific, actionable
  errors and consistent structures. v3.1's `see` trace printed board fields flat while the objects nested them in
  dicts; the programs wrote `b.board.slot`, `b.gap`, `hasattr`, `getattr`.

### Library v3.2 (grown on pour and slot, which become dev tasks; then frozen)

- Read for this: pour's and slot's v2 reference programs (`programs/v2/{pour,slot}.py`) and the v2 library's own
  code. Pour and slot are therefore **no longer held out**.
- Changes, each tied to an observed failure: (1) every `Part` has the same flat attributes (None where they do not
  apply) and its sub-records read both as `part.board['slot']` and `part.board.slot`; (2) orientation goals by a
  part's long axis (`orient=('axis', az)`), with `across(part)`; (3) an impossible request raises an error that
  says what is wrong and what to do instead, never a misleading label; (4) a pouring skill (`pour_into`); (5) an
  insertion place for a slotted part onto a slotted board. Nothing specific to plates or racks.
- **Gates before freezing** (dev seeds): my v3.2 programs for slot (92100-92119) and pour (90100-90119) >= 18/20
  each; mug (93100-93119) and lid (91100-91119) still >= 18/20.

### Held-out task: rack (plate into a dish rack; kit `sim/rack.py`, `rack_lib`)

- Partly exposed, stated in advance: on 2026-12-15 (the audit) I read 25 lines of `sim/rack.py` (`plate_state`) and
  a grep line of `programs/v2/rack.py`, and the audit's appendix walked through the plate-carrying example. I have
  not read rack's scene parameters, scoring, or reference program; I read them only after v3.2 is frozen, to write
  its task description (T: the scene, the scoring and the `sk` fields, in the v2 specs' format).
- Seeds: rack practice 94000-94002, dev 94100-94119, final 94200-94299.

### Runs and predictions

- Gemma 4 31B (free tier), condition T only, one repetition each, protocol as before: rack (held out), pour and
  slot (now dev tasks, to see whether the fixes reach the model).
- **H6:** on v3.2, pour and slot each >= 50/100 final; falsified per task below 20.
- **H7 (main):** rack >= 50/100 final; falsified below 20.

## Milestone 4 (fixed 2026-12-23, after milestone 3's results, before any milestone-4 code or run)

The owner chose "build generic primitives". Evidence (results/README.md, milestones 1-3): the model succeeds when
the library has a skill for every hard step (mug, lid, pour, slot: 90-100/100) and fails when one step has none
(rack: perception of a plate and a rack, a grasp across a thin brim, turning the held part about a horizontal axis
to stand it on its edge). Adding one task's skills at a time is a treadmill: each held-out task so far needed a new
kind of primitive. Review:
- Code as Policies (Liang et al. 2022, arXiv 2209.07753): primitives bound what the model can write.
- CaP-X (Fu et al., ICML 2026, arXiv 2603.22435): coding agents score higher with hand-made high-level skills and
  lower as the abstractions are removed; multi-turn feedback and synthesised skills narrow the gap. So generic
  primitives can cost the model accuracy on tasks a task skill covers: they must stay at the level of "one
  geometric act", not joint commands.
- DreamCoder (Ellis et al., PLDI 2021) and LILO (Grand et al., ICLR 2024, arXiv 2310.19791): a library grows by
  abstracting what recurs across solved programs, and documentation of each abstraction is what lets a model use
  it. Here the solved programs are the five v2 reference programs plus my v3 programs.
- ReKep (Huang et al., CoRL 2024, arXiv 2409.01652): a task-independent interface of keypoints and constraints
  that a model composes per task. Taken here only as the idea that the generic layer is geometry (points, axes,
  edges, gaps), not object names.

### Library v4 (grown on all five dev tasks; then frozen)

Kept: all of v3.2 (mug, lid, slot, pour programs keep working). Added, each a pattern that recurs in the reference
programs, each named with the dev programs that use it:
1. **Seeing without the robot:** drop the robot's own points (its base's keep-out box and the folded arm) before
   segmenting (rack: the plate merged with the robot in the first look).
2. **Geometric queries on any part:** outline circle (centre, radius, circularity); thin walls along an axis and
   the gaps between them (rack's fins; a slot in a board's top edge); a part's thin edges. Two new kinds named by
   that geometry: `disc` (a flat round part: plate, saucer) and `rack` (a row of parallel thin walls on a base).
3. **Edge pinch:** grasp across a thin wall or brim at a chosen point (fixed pad on one side, moving pad on the
   other; the owner's rim grasp, home/rimgrasp.py, as v2's rack applies it to a plate's brim). Rack; a board's top
   edge (slot).
4. **Reorient the held part:** turn it about a horizontal axis through a pivot by an angle, along a timed profile,
   with a reachability search (pour: tilt about the lip and back; rack: stand the plate on its edge).
5. **Look at the held part:** measure the held part's points below the jaws (lowest point, lean, offset) to correct
   before a descent (rack's hanging plate; slot's second look).
6. **Lower a thin held part into a gap** between walls, compliant, searching along the gap (slot; rack).
7. **Every public function checks its arguments** and says what to pass (the three M3 cases: an azimuth given as a
   vector, iterating a Part, calling a GraspPlan).
- **Gates before freezing** (dev seeds, my programs on v4): mug 93100-93119, lid 91100-91119, slot 92100-92119,
  pour 90100-90119 (written on primitive 4, not `pour_into`), rack 94100-94119 (on primitives 1-6, no rack-only
  skill) >= 18/20 each. Rack is a dev task now: its v2 reference program may be read and its constants borrowed.

### Held-out tasks: three new tasks built sealed

- No held-out task is left in the kit (all five are dev tasks). Three new tasks are built by a separate agent with
  a fresh context, from a brief that says nothing about library v4 (`m4_task_builder_brief.md`, committed with this
  plan). It writes each task's simulation, scoring, task text (the format of `specs3/rack.md`) and a ground-truth
  oracle that shows the task is feasible for the arm (>= 16/20; the oracle reads the simulator and is used for
  nothing else). Its files go to `/sealed/m4_tasks/` at the repo root and are committed unread, with a hash
  manifest, before v4 is frozen; I read them only after the freeze.
- Disclosed limits: the builder is another instance of the same model, and the brief names the object kinds the
  kit can build; tasks may share object kinds with the dev tasks (that is the point of composition). I review each
  task text after the freeze only for errors of fact against its code, and record any change.
- Seeds (practice / dev / final first seed; 3, 20 and 100 scenes): task 1 95000/95100/95200, task 2
  96000/96100/96200, task 3 97000/97100/97200.
- New tasks run through `harness4.py` / `run_trials4.py` (the kit's robot, simulation start and program loader,
  imported read-only; scoring by the task's own `finish`), checked first for parity on the kit's rack task.

### Runs and predictions

- Gemma 4 31B (free tier), condition T (task text; the task's `sk` if it has one, else `{}`), protocol v3, one
  repetition each: the three held-out tasks on v4; the same three on v3.2 (control); rack on v4.
- **H8 (main):** on v4, the mean final score over the three held-out tasks >= 50/100; falsified below 20.
- **H9 (attribution):** v4 minus v3.2 on the held-out tasks >= 30 points (mean); falsified below 10.
- **H10 (can the model compose the primitives):** rack on v4 >= 50/100; falsified below 20. If H10 fails while my
  rack program passes its gate, the primitives are too low-level for this model (CaP-X's finding), not missing.
- Cost: $0 (Gemini API free tier; CPU in this container). The task builder agent costs Claude usage only.

## Milestone 5 (fixed 2026-12-23, after milestone 4's results, before any milestone-5 code or run)

The owner chose "plan milestone 5" after milestone 4. Evidence (results/README.md, "Milestone 4"):
- v4's generic primitives carried over inside the family they were made from (rack: v3.2 0/100, v4 69, the model's
  program with one unit fixed 95, my program 98) but not to three new kinds of task (held-out mean v4 1.0, v3.2 12.7;
  each tower program scores the same on either library: 3/3, 38/40).
- Interface traps cost as much as missing skills: clearances passed in metres where the doc asks for diameters (rack,
  28 of 100); a part from an earlier look in `find(exclude=...)`, which compares by identity (drawer, 91-92 of 100 in
  both conditions); refusals that do not say why (`unreachable` in all 28 rack losses; `later_unreachable` in all 100
  sorter/v4 scenes); 27 replies (21 TESTs, 6 SUBMITs) crashed on every scene, 12 of them on errors checkable against
  the library's signatures before running (undefined names 3, unknown keywords 4, wrong argument counts 3, robot
  methods that do not exist 2); most of the rest mixed xy and xyz or tested an array's truth value.
- One session per cell is too few (tower/v4: 2/3 on practice five times in rep1, 0/3 nine times in rep2).

Review:
- SWE-agent (Yang et al., NeurIPS 2024, arXiv 2405.15793): the agent-computer interface changes success as much
  as the model; a linter that refuses a broken edit and shows the error, the attempted edit and the original was
  the single most important component in their ablation; feedback should be informative and concise; guardrails
  stop errors from propagating.
- Hsieh et al. 2023 (arXiv 2308.00675): documentation of each tool alone gives zero-shot tool use on par with
  demonstrations. So units and usual ranges belong in each signature's doc, and the same words in the error.
- Karayiannidis et al. (ICRA 2013, "Model-free robot manipulation of doors and drawers by means of fixed-grasps";
  T-RO 2016): open drawers and doors without a kinematic model by compliant motion along a direction re-estimated
  online from the measured motion. Basis of a generic "slide along a joint" primitive.
- DreamCoder and LILO (as in milestone 4): abstractions are as wide as the tasks they are mined from; milestone 4
  agrees. So the held-out set separates near tasks (step kinds the dev tasks cover) from far ones (a step kind none
  covers). CaP-X (as in milestone 4): keep each primitive at one geometric act.

### Library v5 (grown on all eight dev tasks; then frozen)

Kept: all of v4 (its five gate programs keep working). Added, each named with the milestone-4 failure it answers:

Interface (every task):
1. **Units and ranges** on every unit-like argument (clearances in part diameters, heights and lifts in m, speeds
   in m/s, waits in s, angles in rad): outside its documented range, a ValueError that names the argument, its unit,
   its usual range, the value given and the likely slip ("enter_clear is in part diameters, usually 0.2-1.5; got
   0.106: did you multiply by the diameter?"). Each signature in the doc states the unit. (rack)
2. **Parts keep their identity across looks:** `see()` matches each part to the previous look's by footprint
   overlap and keeps its id; `find(exclude=...)`, `near=`, `==` and `in` accept parts from an earlier look.
   (drawer, both conditions)
3. **Every refusal says why:** `unreachable` / `later_unreachable` come with the pose that failed (grasp, lift,
   carry, place, turn), its IK error and the constraint (reach, keep_above, table), in the trace and in the reason
   string. The failure label stays the same, so scoring is unchanged. (rack, sorter)
4. **Pre-run check** (in the runner, for both conditions of this milestone, each against its own library):
   undefined names, calls to library functions with unknown keywords or the wrong number of positional arguments,
   `r.<name>` not in the robot API. Reported as the static check is now (the program is not run; costs a reply, not
   a TEST or SUBMIT), each with the signature it should match. (12 of milestone 4's 27 all-crash replies)

New primitives (geometric, from tower, drawer and sorter, now dev tasks):
5. **Openings in a part's top surface** (`openings(part)`): enclosed empty regions among its top points, each with
   centre, shape (round, square, other, by outline fit), size and yaw. (sorter)
6. **Face-square grasps and yaw targets for box-like parts of any size:** jaws square to the faces (from the
   outline's minimum-area rectangle), and a target yaw for a held part modulo its symmetry (a cube to a square
   hole). (tower: drops; sorter: the cube)
7. **Features on a part's side:** protrusions (knob, handle) with position, size and the face's normal. (drawer)
8. **`slide`:** pull or push a grasped feature along a line, compliant, its direction re-estimated from the
   measured motion, stopping on travel or resistance, with a look before and after that reports how far the base
   moved. (drawer)
- **Gates before freezing** (my programs on v5, dev seeds, >= 18/20 each): mug, lid, slot, pour, rack (seeds as in
  milestone 4) and tower 95100-95119, drawer 96100-96119, sorter 97100-97119. tower, drawer and sorter are dev tasks
  now: their code, oracles and milestone-4 runs may be read and their constants borrowed.

### Held-out tasks: four new tasks built sealed, two near and two far

- Built as in milestone 4 by a separate agent with a fresh context, from `m5_task_builder_brief.md` (committed with
  this plan), which says nothing about any library. The brief lists the eight dev tasks' step kinds (placing with
  an orientation, lifting a lid by its knob and covering, pouring by tilting, inserting a thin edge into a slot,
  standing a flat round part on its edge in a gap, stacking, pulling and pushing a slide by its knob, putting a
  shape through a matching hole). **Near** tasks (1 and 2): every step is one of these kinds, with new objects or a
  new combination, not one dev task with new sizes. **Far** tasks (3 and 4): at least one step of a kind none of
  them has. The builder labels each task with one line of why; after the freeze I check only the label against
  this definition and facts against the code, and record any change.
- Committed unread to `/sealed/m5_tasks/` with a hash manifest before v5 is frozen; read only after the freeze.
- Seeds (practice / dev / final; 3, 20 and 100 scenes): near 1 98000/98100/98200, near 2 99000/99100/99200, far 1
  86000/86100/86200, far 2 87000/87100/87200 (unused anywhere in the repo or the kit).

### Runs and predictions

- Gemma 4 31B (free tier), condition T (task text; sk `{}` on the new tasks; rack's sk as before), protocol v3 plus
  the pre-run check, **3 sessions per cell**: the four held-out tasks on v5 and on v4 (control, frozen a72a16a8),
  3 x 4 x 2 = 24 sessions, and rack on v5 x 3. 27 sessions, 4 at a time, queued round-robin over (task,
  condition) so that quota trouble spreads over cells. The driver skips finished sessions, so it can resume.
- A cell's score is the mean over its 3 sessions of each session's final (its best submission once on the 100
  final scenes). Also reported: per-session Wilson intervals, the spread, and the selected final (the session with
  the best dev score, a rule one could deploy).
- **H11 (near transfer, main):** on v5, the near tasks' mean >= 50/100; falsified below 20.
- **H12 (attribution):** v5 minus v4 on the near tasks >= 30 points; falsified below 10.
- **H13 (the library bounds the model):** on v5, the far tasks' mean < 20; falsified at >= 35 (the model would
  then be composing skills the library lacks).
- **H14 (interface):** rack on v5, the median of 3 sessions >= 90 (milestone 4 on v4: 69; my program 98); falsified
  below 75.
- Measured, not predicted: per condition, how often milestone 4's trap classes recur (v5 logs each argument check
  that fires; the pre-run check's catches per reply; refusals by their stated reason).
- Time and cost: milestone 4 ran at about one model request a minute (the free tier's per-minute token quota and
  the runner's 62 s queue); 27 sessions of up to 15 replies are about 400 requests, roughly 7 hours unattended in
  this container. $0 API, no rental; Claude usage for the builder agent and for me. A paid Gemini tier would lift
  the quota, at a cost to estimate and approve first.
- A container restart kills the driver: partial sessions are kept with `ABORTED.md`, re-run as the next rep, and
  the driver resumes the rest of the queue.

### Order of work

1. This plan and the brief committed before any code.
2. The builder agent starts; I build v5 meanwhile (`lib5/`, `lib5/API_v5.md`, `programs5/` for the eight dev
   tasks) and the pre-run check.
3. The sealed folder committed unread when the builder reports.
4. Gates on all eight dev tasks; freeze v5 at the commit that adds the v5 gates to results/README.md.
5. After the freeze: read the sealed tasks, check texts and labels, add seeds and conditions to the runner,
   plumbing check, countTokens; then the 27 sessions, their finals, and the report on H11-H14.

## Milestone 6: smooth motion, library v6 (owner's request, 2026-12-24)

Owner: "Why are you moving home between every stop, also we need a more continuous and smooth motion, let's have the
library support that", inspiration: AsyncRUA (arXiv 2612.35234, project page `?task=bowl`). Other robots are a separate
session (`claude/embodiments-ur5e`).

**Measured on two filmed v5 runs.** Bridge seed 99200: 43.2 s, 29 stops, standing still 14.7 s (34 %), at home 4.5 s.
Rack seed 94200: 22.5 s, 13 stops, still 9.0 s (40 %). (Stop: gripper body slower than 1 cm/s for 0.12 s or more.)

**Why.** (1) `let_go` always folds the arm home: the only camera is fixed and the arm would hide parts, and the
library removes the arm from the picture only in that pose. (2) Every kit move is a minimum-jerk move from rest to
rest. (3) Fixed waits (0.2-0.4 s) after most steps.

**What we take from AsyncRUA** (its code is MIT; nothing is copied): switch to the next target before the present one
is reached, if the corner allows it; take the next picture while moving. Not needed: its speculative decoding, which
hides a model's thinking time; our programs do not call a model while they run.

**Design** (`smooth6.py`, a robot with the same calls; lib5, the kit and the programs unchanged):
- Moves are queued. The next move's displacement is added to the end of the present one, so that they overlap (sum of
  minimum-jerk moves: position, speed and acceleration stay continuous). The overlap is the longest one with
  max over time of min(distance left on the first, distance done on the second) <= a blend radius.
- Anything that measures or touches (gap, tracking error, compliant descent, grasp closing, jaw opening) first lets the
  queue run out. Holds of up to 0.5 s become "until settled, by the encoders, at most that long".
- `home` is only queued. `look` runs the queue until the arm hides nothing of the work area, takes the picture there
  while moving, and removes the arm's points at its measured pose. The next move blends in from there.

**Hypotheses.** Paired scenes, same programs (`programs5/`), old robot against new, 8 development tasks.
- H15: median time per scene falls by >= 25 % (falsified below 10 %).
- H16: time standing still falls by >= 50 % (falsified below 25 %).
- H17: success is not worse: total over the 8 tasks at most 5 points lower, no task under 18/20 (falsified otherwise).
Also reported: stops, visits home, peak joint speed and acceleration (a real SO-101 must be able to follow them).
Development uses the gate seeds; the claim is then checked once on fresh seeds (each task's block + 300 to + 319).
Limits known now: simulation only; looking and planning cost no simulated time, on a real arm they do.
Cost: this container, no model calls, no rental.

## Milestone 7: library v6 and a fairer runner (owner's go-ahead 2026-12-25; fixed before any milestone-7 code or run)
Question: how much of milestone 5's failures on new tasks is the library and the runner, and how much is the model?
The four milestone-5 tasks (toybox, bridge, stove, corner) stop being held out: from here they are development tasks. Library v5, the runs and
the final scenes (+200..299) stay as they are.

### What the evidence says (milestone 5, results/README.md)
| measured | change |
|---|---|
| 75 of 358 replies refused over a misplaced ACTION line, with "name 'TEST' is not defined" | the runner reads the line wherever it stands; every refusal says what to change |
| 138 of 199 "perception" failures: parts put down touching are seen as one | the library remembers the outline of every part it has seen or put down and splits a merged blob by it; what it cannot split it reports |
| `place_aside(clear_r=0.02)` measured from the spot's centre while the part reaches 6 cm | free space is measured from the outline of the part in the hand, against every part of the last look, with no argument needed |
| `place_at` onto an occupied spot is carried out | refused before the grasp, naming the part in the way and the nearest free spot |
| the stove is one "tray"; burner, knob and mark cannot be named | parts on a surface: height and colour steps on a part's top become parts of their own (`on` = the surface), each part has a colour |
| no way to turn a knob or push | `turn` (grasp a knob, turn it to an angle or until its pointer faces a part) and `push` (closed jaw, to a distance or against walls) |
| the UR5e session's three rack changes (its lib_changed/) | taken over: background of the last look from home, the farthest gap where the hand clears the rack, corrected angle reached along the line |
| smooth motion never ran under the model's runner | smooth6.py becomes the runner's robot (option), checked on Gemma's programs |

### Plate into the rack: hold it under the rim (owner's request, 2026-12-25)
The present grip pinches the brim from above (jaws closing across the brim); the 6 failures of 300 rack finals were all drops. Proposed: one
finger under the brim, the other on top, so weight rests on a finger and not on friction. Unknown: whether the finger fits under the brim
(9.5-15.5 mm above the table) and whether the 5-joint arm, whose gripper always points along the vertical plane through its base, gets there.
Order: (a) geometry probe on 100 sampled scenes, model only; (b) if there is a way, also by first dragging the plate outwards, write it as a
second grip of `place_in_gap`; (c) both grips on the same 100 scenes, as sampled and under stress (friction 0.25-0.40, 60-120 g), measuring slip in
the jaws, swing, drops and success; (d) `pick_for` scores every candidate grip by its margin against slipping and swinging, takes the safest by
default and logs the reason in words the model reads.

### Hypotheses
- **H18, the library can:** my own programs on v6 with the smooth robot reach >= 18/20 on fresh scenes on each of the four tasks. Falsified for a
  task below 15/20.
- **H19, the fixes alone help:** the six toybox and bridge programs Gemma submitted on v5, unchanged, on 100 new scenes each: mean on v6 minus
  mean on v5 (same scenes, same robot) >= 10 points. Falsified below 3.
- **H20, nothing breaks:** Gemma's three rack programs on v6 with the smooth robot: median >= 95 of 100 (falsified below 90); my eight reference
  programs: each >= 18/20 (falsified below 17).
- **H21, the runner:** all 75 refused replies pass the new check up to their own errors, and no reply accepted before gets another verdict. Falsified by
  one counter-example.
- **H22, under the rim:** reachable with >= 1 mm to spare in >= 80 % of the sampled scenes (falsified below 50 %, dragging included); and under stress it
  succeeds >= 10 points more often than the pinch (falsified at <= 0).
- **H23, the model with v6 on new held-out tasks:** planned separately; needs new sealed tasks and Gemma calls, so the owner's go-ahead.

### Scenes
Seed blocks as before (toybox 98000, bridge 99000, stove 86000, corner 87000, others in STATUS). Development +100..139; fresh check, once after the freeze,
+320..339; swap test (H19, H20 rack) +400..499; plate grips: development 94500..94539, comparison 94600..94699. Never used here: +200..299.

### Review (2026-12-25; search results and abstracts read, not the full papers)
- Touching parts: UOIS-Net (arXiv 2007.08073) separates unseen objects in one RGB-D picture with a trained network; DSR-Net (arXiv 2011.01968) keeps
  objects in memory across actions. Here the library knows what it put where, so memory needs no network. **Hypothesis**; falsified if own programs
  still lose parts after placing them touching.
- Pushing: survey arXiv 1905.05138 (Mason; Lynch and Mason: a push with two or more contacts keeps the part fixed to the pusher). The closed pads
  give a 2.8 cm wide flat contact; against a wall the box lines itself up. Corrections come from looking again after each push.
- Feedback to a model that writes robot code: RoboCritics (arXiv 2603.06842) and RoboInspector (arXiv 2508.21378) report better programs when
  checks say what is wrong in structured form. Supports refusals that name the part in the way and a free spot.
- Plates: commercial washware grippers hold the rim from both faces (EP3970592B1). No open-source under-the-rim skill for a small 5-joint arm found.
- Grip quality: gravity torque grows with distance from the centre of mass; friction and torsion limits of a soft finger bound it. The score uses that.

### Cost
CPU only in this container; no model calls, nothing rented. H23 would use about as many tokens as milestone 5 (7.5M; price unconfirmed).

## Milestone 8: does the model solve new tasks with library v6.1? (H23; owner's go-ahead 2026-12-25; fixed before any milestone-8 code or run)
Question: milestone 5's near tasks scored 0 (toybox) and 17 (bridge) of 100 and the far ones 0. Milestone 7 fixed the library and the runner on those
tasks, so they can no longer answer whether the model gets further on a task nobody tuned for. That needs four new tasks.

### Step 0: library v6.1 (`lib61/`; v6 stays frozen as it is), no model calls
| known fault (results/README.md, milestone 7) | wanted |
|---|---|
| a part that lands off its place and touches another is cut along the wrong outline, then dropped without a word | it is found where it lies; points left over are never dropped silently |
| `push` can come in at working height when the pose above is out of reach | it comes down from above, at a lower height if need be, or refuses |
| a refusal at the carry height does not say to carry lower | it does, with the height that would work |
| `look_held` takes the middle of the points it sees; the hand covers one side (reported by the UR5e session, 6-12 mm) | measured on this arm first; then the known outline of the part is fitted, not the middle of the points |
| the dish rack is not recognised in ~2 of 100 scenes | found, if the fix does not touch other kinds |
| the v6 document (41,300 characters) leaves less room for traces: one request may hold ~63,000 | the v6.1 document is no longer than v5's (34,700) plus 10 % |
- Development scenes only (+100..139). **H27:** Gemma's toybox programs rep2 and rep4 (the two that lost the lid) end with the lid lost in <= 2 of 40 development scenes each
  (counted on v6 first). Gate: the 12 programs on +100..119, each >= 19/20, total >= 236/240; then the freeze, then once fresh scenes +340..359, each >= 18/20.

### The new tasks
Two near, two far, built by a separate agent with a fresh context from `m8_task_builder_brief.md` (committed with this plan; it says nothing about the library and forbids the files that
do). Change from the proposal: the builder works **while** I fix v6.1, as in milestone 5, not after the freeze. It never sees the library, I do not open
its folder, and it is committed unread with a hash manifest; after the freeze I check texts and labels against the code before any model run.
Seeds (practice / dev / final; 3, 20, 100 scenes): near 1 88000/88100/88200, near 2 89000/89100/89200, far 1 84000/84100/84200, far 2 85000/85100/85200.
**Changed 2026-12-25, before the freeze and before any model run:** the finals use +300..399 for all four tasks instead of +200..299. The builder had called the scene sampler (no
simulation, nothing viewed, output only "no failures") over the old final seeds of three tasks while checking it. New seeds cost nothing.

### Sessions
Gemma 4 31B, task text only, protocol v3 (10 TESTs, 5 SUBMITs, at most 15 replies, best SUBMIT once on 100 final scenes). `text_v61`: library v6.1, smooth robot, tolerant
reading. Control `text_v5r`: library v5, with the same robot, the same reading and the same common text, so that the difference is the library and its document.
4 tasks x 2 conditions x 3 sessions = 24, queued round-robin, at most 4 at a time. A cell's score is the mean of its 3 finals.
- **H24 (near):** v6.1 mean of the two near tasks >= 50 of 100; falsified below 20 (milestone 5 on v5: 8).
- **H25 (the library matters):** v6.1 minus v5r on the near tasks >= 20 points; falsified below 5.
- **H26 (far):** v6.1 mean of the far tasks >= 20; falsified at 0. A far task may need a step v6.1 does not have either.
- My own programs on the new tasks are written only **after** the 24 sessions, to tell what the library cannot do from what the model did not do.
- The four unseen tasks of the UR5e session stay unopened; they may serve as extras later, not here.

### Cost
About 7-8 million tokens (estimate: milestone 5 used 7.5M for 27 sessions). The key is on a paid tier and no price for this model was found, so the price is unconfirmed; the
owner knows this and said go. No rental; CPU in this container. If the API starts refusing for billing reasons, the driver stops and I report.

## Milestone 9: can the model move a part along its path? (owner's go-ahead 2026-12-26; fixed before any milestone-9 code or run)
Question: in milestone 8 Gemma scored 0 of 100 on slidebox, chest and bottle in all 18 sessions, while my own programs on the same library score 83, 96 and 96. No program of Gemma's used
`r.follow` or `tilt_pose`. Is the missing piece an **example** of how to build such a motion, or a **ready step** that does it?

### Review (2026-12-26; read in the papers' own text unless marked)
- CaP-X (Fu et al., ICML 2026, arXiv 2603.22435; read before for milestone 4, now for its tiers S3 and S4): the same low-level calls with and without usage examples in the document. "Almost all
  models benefited" from the examples; hand-made high-level steps still score higher.
- Chen et al. 2025 (arXiv 2503.15231): with documents of less common libraries, example code helps most, more than descriptions and parameter lists; examples that do not cover the use mislead.
  Against it: Patel et al., NAACL 2024 (arXiv 2311.09635): strong models learn a new library as well from descriptions as from demonstrations.
- Xia et al., ICRA 2024 (arXiv 2311.02847): a language model writing waypoints manages parts on a straight track, and gets much worse on hinges; it needs the joint described (axis, place) and a
  path made from it. Their test is small (a few trials per cell).
- One description covers hinge, drawer and knob: a motion about or along an axis (screw). ScrewNet (arXiv 2008.10518), Pettinger et al., RA-L 2022 (10.1109/LRA.2022.3181732, abstract only: 90 trials,
  robust to about 10 cm and 0.35 rad of error), RelAfford6D (arXiv 2606.27036, abstract only). Task Space Regions (Berenson et al., IJRR 2011): plan the arm for the whole constrained way, not pose by pose.
- What none of these gives: the grasp chosen for the whole way on a 5-axis arm that cannot hold any orientation. My three programs of milestone 8 do that by search; that is what gets generalised.

### Library v7 (`lib7/`; v6.1 stays frozen), one code base, two documents
| part | `text_v7x` "examples alone" | `text_v7` "examples + step" |
|---|---|---|
| the faults of v6.1 found in milestone 8 (`put` over tall things, ways that hit what stands there, `r.move_line` losing its way, reserved note names, cube on a coaster seen as a knob, lying bottle cut in two) | yes | yes |
| calls the model gets wrong are accepted or answered (a `Place` or (x, y) for a point, `Scene.all(exclude=)`, `r.lift(dz)`, `r.let_go`, `place_in(hover=)`) | yes | yes |
| hidden arguments of `plan_grasp` (`check`, `clear`, `open_extra`, `first_ok`) documented | yes | yes |
| worked examples of the low level: a cup tilted by hand (`plan_grasp(check=)`, `tilt_pose`, `r.follow`), a drawer pulled by hand | yes | yes |
| **the general step:** move a part that is bound to a hinge or a track along its path, there or back, grasp and tilt searched for the whole way; and set a long part up on its end | **no** (the names do not exist) | **yes**, with an example |
- The examples come from the old development tasks (pour, drawer), are run on their scenes before the freeze, and name none of the three test tasks.
- Gate: the 12 older programs on +100..119, each >= 19/20 and total >= 236/240; my v7 programs for the three tasks, using the step, >= 18/20 each on +100..119; then the freeze; then once fresh: the
  12 on +360..379 (each >= 18/20), the three on +500..519.

### Sessions
Gemma 4 31B, protocol of milestone 8 (10 TESTs, 5 SUBMITs, at most 15 replies, best SUBMIT once on 100 final scenes), slidebox, chest, bottle x 2 conditions x 3 sessions = **18**.
Practice +0..2 and development +100..119 as in milestone 8; **finals +400..499, never used**. A cell's score is the mean of its 3 finals.
- **H28 (the step):** `text_v7` mean over the three tasks >= 30 of 100; falsified if all nine sessions stay at 0.
- **H29 (examples alone):** at least one of the nine `text_v7x` sessions >= 20 of 100; falsified if all nine stay at 0.
- **H30 (the step is what matters):** `text_v7` minus `text_v7x` >= 20 points; falsified below 5.
- **H31 (wrong calls):** programs that run and hit a program error in at least one scene: <= 10 % over both conditions (milestone 8: 56 of 243, 23 %); falsified at >= 20 %.
- Also counted: how many programs use `r.follow`, `tilt_pose` or the new step (milestone 8: 0 of 270).
- **What this cannot show:** v7 is built from my own solutions of these three tasks. A success here says the model can use such a step when it fits, not that it will get further on a task nobody tuned
  for. That needs new sealed tasks (a later milestone). A failure here is informative as it stands.
- Cost: about 6-7M tokens (milestone 8: 0.35M per unsolved session), price unconfirmed; no rental. The owner knows this and said go.

---

## Retry option: keep working until the job is done (2026-12-27, asked for by the owner; written before the code)

**Asked for:** "when failed we need a retry mechanism like a continous work we need to make this as an option". Until now a program stops at the first failure and the scene is lost.

**Evidence [M], milestone 9, Gemma's programs with the step, 900 final scenes, 110 failures:**
- 62 reported by the robot itself (mostly `unreachable`: 26 x placing the cube, 11 x closing the box); 46 silent (the program ends, the job is not done: 25 x cube beside the chest, 10 x lid not quite shut,
  8 x block off centre); 2 program errors. A retry that only listens to error reports would miss 4 in 10.
- Time is there: the median failure ends after 9-18 s of the 60 s.

**Literature (abstracts read; not the full papers):** RoboRepair (arXiv 2410.18893): recover from the current state of the world and avoid repeating steps that were done; behaviour trees (Colledanchise and Ögren,
arXiv 1709.00084) and the unified framework of 2503.15202: check an action's condition, act only if it does not hold, check again; DoReMi (2307.00329): watch for execution drifting from the plan and recover at once.

**Design.** Off by default: `tries=1` is today's behaviour, to the bit. Everything it knows comes from the camera and the arm's own sensors.
1. **Jobs** (`work(r, jobs, tries=...)`), for new programs: each job says how it looks when it is done and what to do. The robot looks, does the first job that is not done, looks again, and goes on until all are done,
   the tries are used up or the time is over. A job that comes undone is done again.
2. **Resume** (`--retry N` of the runner), for programs as they are, Gemma's included: after a failure the arm puts down what it holds, folds away and looks. The program runs again, but every action that was
   completed is answered from the record instead of done a second time; from the point of failure on it is live. A goal check (camera) at the end catches the silent failures.
3. A second try must differ from the first (new look, another grasp), or it fails the same way.
4. It gives up honestly: the label of the last failure and how many tries were made.

**Hypotheses.** Development scenes +600..699, fresh scenes +700..799 once at the end (slidebox 89000, chest 84000, bottle 85000). Same scenes with the option off and on. Time limit 180 s of simulated time when on.
- **H32:** on Gemma's six programs for slidebox and chest (milestone 9, unchanged), resume at `--retry 3` removes at least half of the failures (600 fresh scenes). Falsified: less than a quarter.
- **H33, no harm:** at most 1 % of the scenes solved with the option off are lost with it on. Falsified: 3 % or more.
- **H34:** my three programs written as jobs, tries 4: at least 97 of 100 each. Falsified: any below 93.
- The goal checks for the resume test are written by me from the task text. That Gemma can write them, or jobs, is **not** tested here; it needs model runs and the owner's go-ahead.

**Note, 2026-12-27 08:09 UTC, before any fresh scene was run.** The development scenes showed that part of the failures are library faults that no retry can cure (closing the lid at the edge of the reach,
chest and lid mixed up in a second look, the same slipping grasp chosen again). They are corrected in library **v7.1** (`v71/lib7`); v7 stays frozen. So the measurement on the fresh scenes (+700..799,
once) has four arms for Gemma's six programs: v7 off, v7 with `--retry 3`, v7.1 off, v7.1 with `--retry 3`. H32 and H33 are judged **within the same library**, on v7.1 (the version the option ships with);
v7 is reported beside it, so that what the retry does and what the library fixes do are not mixed up. H34 (my programs as jobs) on v7.1.
Gates before the freeze: my 15 programs with the option off on v7.1, scenes +100..119, each at least 18 of 20.
The v7 baseline on the development scenes was stopped after four of the six sets (slidebox 88, 77, 86; chest gemma1 79; chest gemma2 32 of the first 43) to free the machine; the fresh scenes run all arms in full.
