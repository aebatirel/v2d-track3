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
