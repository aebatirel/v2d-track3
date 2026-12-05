# Pre-registration: post-release continuation, earlier start and seeded diameter (N1f; written 2026-12-05 about 17:44 UTC)

- Context: `results/n1e-20261205/README.md`.
  - N1e recovered board 2's carry on ep 23 (0 of 94 carry frames over 20 mm), but the pre-registered H-rec1 failed:
    - after the last accepted frame (242) the track returned to the base track, which sits on board 1 with the wrong
      orientation (frames 245–324: ADD-S 46 mm, 62 of 80 frames over 20 mm);
    - frames 145–148 (the lift, before the first accepted frame 149) are 98 mm off.
  - H-rec3 failed because FoundationPose draws the diameter of meshes above 10,000 vertices at random (unseeded
    `np.random.choice`), so white_pot, water_pitcher and plastic_dish_rack tracked differently on every run.
- Owner, about 17:29 UTC: "Sure" to the three steps below (each a short GPU run of about $0.5–1, after a Vast top-up).
- **Written before any of this code ran on a GPU.** Mock test (CPU, fake FoundationPose):
  `scripts/mock_n1f/mock_loop4.py` and `seed_test.py`, all checks pass.
- **Development evidence only.** ep 23 is the only public episode with a mid-hold loss; the recovery rule's bars were
  set on it. This run tests whether the two remaining failures close and whether seeding makes tracks reproducible. It
  does not test generality.

## Changes (`pipeline/perc2.py`; all off by default, so earlier runs are unchanged)
1. **`REC_CONTINUE=1` (continuation):**
   - After the recovery pass of an event, if its last accepted frame k1 is after `held_at`, the tracker restarts from
     the accepted pose at k1 (`set_last`).
   - `track_one` then runs on every frame from k1 + 1 to the object's next recovery start, or to the end.
   - Depth is zeroed where the other objects' tracked poses explain it (`stack_split.drop_map`, as in the recovery
     pass). No hand or other-object tests: the boards end up interlocked.
   - A pose failing the table test holds the last plausible world pose (as in the main loop).
   - These frames replace the base track.
2. **`REC_BACK=6` (earlier start):**
   - The recovery pass starts 6 frames earlier, at `held_at` − 5 (6 = the hand guard's hold window).
   - Those frames use the same acceptance tests. They do not count for the stop rules, so the forward pass is unchanged.
   - Interpolation then spans from an accepted early frame to the first forward one (on ep 23, across 147–148, where
     the hand was not measured).
3. **`FP_SEED=0` (seeded diameter):**
   - numpy's global generator is seeded with 0 for each FoundationPose construction only. Its state is restored
     afterwards.
   - The diameter draw then depends on the mesh alone.
   - CPU simulation of the draw with seed 0 (`scripts/mock_n1f/diam_table.json`):
     - white_pot 0.3632638348 and plastic_dish_rack 0.5017664026: both equal, to 10 digits, values already logged
       by earlier runs;
     - water_pitcher 0.4275720255, its full-mesh diameter, never seen in the logs.

## Run (`ops/jobs/n1f.sh`; one RTX PRO 6000 box; pipeline commit = the commit of this file or later, recorded in the run name)
- Configuration "N1f": `HAND_GUARD` (G1 MediaPipe hands), `HAND_RECOVER=1`, `REC_CONTINUE=1`, `REC_BACK=6`, `FP_SEED=0`;
  otherwise as N1e (`KF_MIN=120`, library_v2).
- **Stream A, ep 23:** N1f, then video_fit, identity_fix and mkref v2c (`VARIANT=hgrec2`).
- **Stream B:**
  - the 16 other public episodes with hands (0, 2, 11, 13, 21, 22, 24, 26, 31, 39, 40, 41, 42, 43, 44, 45), each
    compared with the stored step-3 v2 track (`runs/20261204-meshtrack2-3c18f06`) and with the N1e track;
  - repeat runs of ep 13 (plastic_dish_rack) and ep 21 (water_pitcher). In both, the seeded diameter matches no
    earlier run;
  - eps 12 and 27 (step-3 episodes with a big mesh and no hands) with `FP_SEED=0` alone, so that all 14 step-3
    episodes with a big mesh have a seeded track.

## Hypotheses (mocap read afterwards on CPU)
- **H-cont1 (primary):** physical board 2 of ep 23, after identity_fix, is tracked by the pre-registered path metric
  (`path_metrics.py`, alignment over all frames): ADD-S median ≤ 20 mm and centroid > 20 mm in ≤ 10 % of frames.
  - N1e: 16.7 mm and 25.2 %. N1 off arm: 16.1 mm and 84 %.
- **H-cont2:** the frames after the last accepted frame, through the end (324), have an ADD-S median ≤ 20 mm under the
  same alignment.
  - N1e frames 245–324: 46 mm.
  - Reported with the segment table of `n1e_posthoc_segments.py`. In N1e the accepted frames ended at 242. If they end
    elsewhere here, the segment boundaries follow this run's recovery summary.
- **H-cont3:** frames 145–148 have an ADD-S median ≤ 20 mm under the same alignment (N1e: 98 mm).
- **H-cont4 (no harm, ep 23):** physical board 1's ADD-S median is within 2 mm of the N1 off arm's (3.50 mm).
- **H-seed1 (reproducibility):** the two runs of ep 13 and of ep 21 have every object's poses equal within 0.01 mm
  (max translation difference).
- **H-seed2 (root cause):** with FP_SEED=0, in every stream-B episode (the 16 with hands plus 12 and 27):
  - every object with fewer than 10,000 vertices is equal, within 0.01 mm, to the step-3 track;
  - every big-mesh object whose seeded diameter equals the diameter logged by step 3 (or by N1e) is equal, within
    0.01 mm, to that run's track. From `diam_table.json`:
    - equal to step 3: white_pot in eps 2, 26, 27, 41, 43, 44, 45; plastic_dish_rack in ep 31;
    - equal to N1e: white_pot in eps 0 and 42; plastic_dish_rack in ep 26.
  - The logged diameters equal the predicted seed-0 values.
  - The hypothesis is falsified by any exception. That would mean something other than the diameter draw varies
    between runs, or that the draw is not the first use of the generator in the constructor.
- **H-seed3 (no harm):** across the 16 episodes with hands, no separation event fires. No big-mesh object goes from
  tracked to untracked by the path metric against step 3.
  - The objects whose diameter matches no earlier run (eps 12 and 13 rack, eps 21 and 22 pitcher) are scored
    individually.

## Descriptive
- ep 23:
  - the recovery summary: start, accepted and interpolated frames, continuation frames and holds, runtime;
  - whether the forward accepted frames equal N1e's (149–242);
  - the common-alignment near share as `score_n1b.py`;
  - video_fit; the new reference's `qa_ref`.
- Per-object path metrics of the seeded tracks against step 3 for all 14 big-mesh episodes: the change in the stored
  step-3 numbers that seeding causes.
- After the run, on CPU: the pressure map on the new ep 23 reference, compared with N1e's.

## Cost
- RTX PRO 6000 at about $1.4–1.55/h.
  - ep 23: about 25 min (N1e: 23 min, plus 6 earlier frames at about 12 s and about 80 continuation frames at a
    fraction of a second), plus video_fit, identity_fix and the reference.
  - Stream B: 20 perc2 runs at 1.3–2.3 min each, about 35 min, in parallel.
  - With setup: about 45–50 min of box time, **about $1.1–1.3**.
