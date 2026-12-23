# VLM orchestrator over our action library: plan (protocol v3, fixed 2026-12-22 before any model run)

**Owner's direction (2026-12-22).** No VLA or world-action model. A vision-language model (video-capable ones too)
is the orchestrator: it watches the human demo video and writes a *generalized policy*, a program that only calls our
action library. The library does all motion, force and checks. The program must work on every randomised scene of
the task, not on one.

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
- Seeds: held-out task k (1-3) practice 9k000+k·1000... set in the brief: task 1 95000/95100/95200, task 2
  96000/96100/96200, task 3 97000/97100/97200 (practice 3, dev 20, final 100).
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
