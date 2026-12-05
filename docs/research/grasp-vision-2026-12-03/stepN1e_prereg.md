# Pre-registration: hand-triggered recovery with masked-depth registration inside perc2 (N1e; written 2026-12-05 about 15:42 UTC)

- Context: `results/n1d-20261205/README.md`.
  - Split mask plus masked depth gives a correct candidate in 26 of 27 carry frames of ep 23.
  - A GT-free rule picks it: precision 1.0, recall 0.91 on that episode.
  - It was a per-frame check, not a track.
- Owner, about 15:39 UTC: "Go ahead" with the integration, the ep 23 re-track and the no-harm pass, about $1–2.
- **Written before the code ran on a GPU.**
- **Development evidence only.** ep 23 is the only public episode with a mid-hold loss, and the recovery rule's wrist bar
  was chosen on it after N1b and N1d. This run tests whether the per-frame result becomes a usable track without
  breaking anything. It does not test generality.

## Rule (`pipeline/perc2.py` env `HAND_RECOVER=1`; needs TRACK_GUARD and HAND_GUARD; off by default)
1. **Main tracking loop:** the hand guard only observes (R-sep, `pipeline/hand_guard.py`) and logs separations. The
   track is not changed: no hand-based re-detection, no hand acceptance test.
2. **After all objects are tracked, a recovery pass runs for each separation event** (object n, holding hand h, last
   held frame g, hold grip G). Frame by frame from g + 1:
   - If hand h is measured:
     - detect, and take all of object n's proposals with Si > −10 (others' included; no cap);
     - for each proposal, drop the pixels explained by every other object's tracked pose, by the N1c rule: rendered at
       1/4 resolution from 100k surface samples, silhouette grown 1 px, keep pixels ≥ 2 cm in front. Skip it if fewer
       than 480 pixels remain;
     - register with depth zeroed outside the remaining mask.
   - **Accept** a candidate if all hold:
     - it passes the table test;
     - d(hand h) ≤ 3 cm;
     - its centroid is > 3 cm from every other object's tracked centroid;
     - the wrist, in its object frame, is ≤ 10 cm from the hold grip G.
     - Among accepted candidates, keep the one with the smallest wrist displacement.
   - **Stop** when nothing has been accepted within 30 frames of the separation, or after 6 consecutive frames without
     acceptance once something was accepted.
   - **Output:** the accepted frames replace the track. Frames between two accepted frames are interpolated in the
     world frame (SLERP and linear). All other frames keep the base track.
3. Per-candidate records go to `recover_log.json`.

## Run (`ops/jobs/handrecover.sh`; one RTX PRO 6000 box)
- **ep 23:**
  - perc2 with `HAND_GUARD` (G1 MediaPipe hands) and `HAND_RECOVER=1`;
  - then video_fit, identity_fix, the world-frame check and mkref v2c (`VARIANT=hgrec`).
- **No-harm pass, the 16 other public episodes with hands:** 0, 2, 11, 13, 21, 22, 24, 26, 31, 39, 40, 41, 42, 43,
  44, 45.
  - Same configuration. Each is compared with the stored step-3 v2 track (`runs/20261204-meshtrack2-3c18f06`).
  - Runs in parallel with ep 23 on the same GPU.

## Hypotheses (mocap read afterwards on CPU, as in `score_handguard.py` / `score_n1b.py`)
- **H-rec1 (primary):** physical board 2 of ep 23, after identity_fix, is tracked by the pre-registered path metric
  (`path_metrics.py`): ADD-S median ≤ 20 mm and centroid > 20 mm in ≤ 10 % of frames.
  - Without recovery (N1 off arm): not tracked, 16.1 mm and 84 %.
- **H-rec2 (no harm, ep 23):** physical board 1's ADD-S median is within 2 mm of the off arm's (3.50 mm).
- **H-rec3 (no harm, 16 episodes):** no separation event fires, and every object's poses match the stored step-3 track
  (max translation difference ≤ 1 mm).
  - The verdict fails if an episode fires. Its objects are then scored and reported per object with the path metric.
  - It also fails if any pose differs by more than 1 mm without a separation event.

## Descriptive
- Under the common alignment of `score_n1b.py`: board 2's near share (≤ 20 mm) in frames 146–244 and over the whole
  episode. Off arm: 0 % and 69 %.
- Recovery interval, accepted frames, interpolated frames, runtime, GT-free video_fit.
- After the run, on CPU: the pressure-map hold label of board 2 from the new reference.

## Cost
- RTX PRO 6000 at about $1.4/h. ep 23 takes about 3 min of tracking plus about 100 recovery frames at about 7 s.
  The 16 no-harm episodes take about 2.5 min each, in a parallel stream.
- About 50–70 min in all: **about $1.2–1.7**, within the stated $1–2.
