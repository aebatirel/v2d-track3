# N1 / N2: hand-consistency checks for object tracks (2026-12-05, CPU, $0)

Pre-registration: `../../stepHC_prereg.md` (about 11:44 UTC, before any rule ran outside the two development cases).
Owner, about 11:30 UTC: "go ahead".

## What was tested
- `scripts/hand_check.py` (inference only: our track, our MediaPipe hands, our library_v2 meshes, our reference's table
  plane) implements three things:
  - **R-sep:** a held object leaves its hand (tracking loss);
  - **the carry prior:** the hand's motion applied to the last good grip;
  - **R-rise:** a lift its holding hand does not make (false lift).
- `scripts/score_hand_check.py` labels events from mocap afterwards and gives the verdicts.
- **Test set:** 63 object-tracks with a hold, over 17 public episodes and four track sets (v2, v5mix, obb, G1):
  - v5mix tracks identical to v2 are counted once;
  - ep 23 uses the board-fixed tracks, as in production;
  - ep 23 is excluded from the R-sep test and ep 11 from the R-rise test.

## Verdicts (`score_hc.json`)

| | Bar | Result | Verdict |
|---|---|---|---|
| H-sep1: false R-sep detections per held track | ≤ 0.05 | 9 / 63 = 0.14 | **falsified** |
| H-sep2: recall of loss events | ≥ 0.5 | 0 loss events in the test set | descriptive only |
| H-rise1: true-lift frames flagged | ≤ 5 % | 288 / 5424 = 5.3 % | **falsified** |
| H-rise2: false-lift frames flagged | ≥ 0.5 | 7 / 435 | **falsified** |
| H-carry: carry-prior centroid error | median ≤ 30, p90 ≤ 60 mm | 56 / 150 mm (rotation 29°, ADD-S 32 mm; 59 carries, 2440 frames) | **falsified** |

## What the failures are (measured, after the verdicts)
- **R-sep never fired on a correctly tracked object.**
  - All 9 "false" detections are on obb (box-mesh) tracks that were already 83–390 mm off at the last held frame. The wrong track really does
    leave the hand there, but the pre-registered label counts only loss *onsets* after ≥ 10 good frames.
  - **The test set has no other mid-hold loss.** The label even misses the development case: ep 23's board is already
    57 mm off at frame 146, during the fast carry, so the "≥ 10 frames ≤ 20 mm" precondition fails.
  - So R-sep is a clean trigger on good tracks, with 0 alarms on the 55 correctly tracked held objects (median centroid error ≤ 20 mm). Its recall is
    untested.
- **The hand-carry prior is too coarse.**
  - It grows from 42 mm in the first 10 frames to 60–72 mm.
  - On the development case it is as wrong as the lost track: 209 mm against 212 mm.
  - [H] The MediaPipe palm frame's rotation error (median 29°) swings the object around the wrist. A 20 cm board held at
    one end swings by centimetres per degree.
  - This agrees with step 4 (hand-only 24 mm ADD-S). **The hand is good for detecting a loss, not for carrying the
    object.**
- **R-rise:**
  - Its false alarms are real lifts where the object pivots in the hand:
    - ep 39 dust pan: centroid +8.5 cm, palm +3.0 cm (92 frames per set);
    - ep 31 sweeper: about 1.5–2 cm lifts.
  - Its misses are false lifts on tracks that were already lost (obb, ep 23 board 2, ep 24 board 2). There the rule
    abstains (no hand near the wrong track) or the hand moves with it.
  - It does catch the development case: v2 39 / 63 and v5mix 40 / 40 false-lift frames of the ep 11 blue cup.
- **Post-hoc, no verdict** (`posthoc_grasp_point.json`, `scripts/hc_posthoc_grasp_point.py`):
  - Use the rise of the grasped point (the object's surface point nearest the hand at the baseline frame) instead of
    the centroid.
  - The hand / grasp-point rise ratio is 0.02–0.09 for the ep 11 false lift. Every real lift on correctly tracked
    objects is ≥ 0.42 (dust pan 0.60, sweeper 0.42–0.48).
  - A bar of about 0.3 would separate them. It was found on the test data, so it is a hypothesis for new data, not a
    result.

## What this means for the pipeline
- **Nothing is adopted from this step.**
- **For N1 (ep 23 board):** use R-sep as a re-detection trigger inside the tracker, next to TRACK_GUARD. On a trigger,
  re-detect and re-register with FoundationPose, keeping only candidates near the holding hand. The hand-carried pose
  is not a usable replacement. This needs a GPU run (perc2), then mkref; the cost is stated before any rental.
- **For N2 (ep 11 false lift):** no rule passed. The grasp-point variant is the candidate. It needs data not used
  here: new public-style episodes with mocap, or Track 2 episodes, if usable.

## Run record
- CPU here, about 11:46–11:52 UTC (scoring) and 11:53 (post-hoc).
- Commands:
  - `score_hand_check.py inputs_test.json <T3 public> <scans> meshes/library_v2 score_hc.json`;
  - `hc_posthoc_grasp_point.py inputs_test.json score_hc.json posthoc_grasp_point.json`.
- Inputs:
  - v2 / v5mix / obb tracks of `runs/20261204-meshtrack2-3c18f06/results/meshtrack/`;
  - G1 tracks `runs/20261025-g1-022fece/perc2m/`;
  - board-fixed ep 23 copies from `runs/cpu-20261205-idfix-e9eb53e/`;
  - hands `runs/20261025-g1-022fece/refs/perc2m/` (ep 24: `runs/20261024-w1-37cc551/refs/perc2mck/ep24`);
  - table planes from each episode's reference (`table_frame.npz`).
  - Camera trajectories are identical across track sets and hands (max difference 5e-8).
- Cost $0.
