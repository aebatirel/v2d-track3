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
