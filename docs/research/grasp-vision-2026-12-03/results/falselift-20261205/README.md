# Step B result: a ground-truth-free false-motion detector from per-frame mask IoU (2026-12-05)

Pre-registration: `../../stepB_prereg.md` (written about 07:29 UTC, before any mask existed). Owner, about 07:10 UTC:
"Okay go ahead with all". Masks: step C (`../masked-fit-20261205/`).

## The detector
- Per frame k: IoU_k between the rendered track and the SAM2 mask (`masked_fit.py`, every frame).
- Ratio r_k = IoU_k / the track's median IoU. A frame is flagged when r_k < τ.
- τ is chosen on episode 11 only; bad frame = ADD-S or centroid error > 20 mm.

## Verdicts

| | Measured | Verdict |
|---|---|---|
| Development, ep 11 (both cups, 272 frames, 25 bad) | τ = **0.50** (grid 0.50–0.95), TPR 0.88, FPR 0.028, AUROC 0.92 | (sets τ) |
| Test validity | 4912 frames of 19 episodes, 38 bad. 10 of 48 bad frames dropped for invalid masks (21 % ≤ 25 %). | valid |
| **H-fl1:** test AUROC of (1 − r_k) ≥ 0.80 | **0.838** | **not falsified** |
| **H-fl2:** at τ = 0.50, recall ≥ 0.50 and false flags ≤ 0.10 | recall **0.00**, false flags 0.027 | **falsified** |

**In short:**
- The IoU ratio does rank bad frames above good ones in new episodes.
- The episode 11 threshold catches only gross events like that false lift: the blue cup's ratio falls to 0.22–0.37
  in frames 60–90.
- The test's bad frames are milder: ratios 0.62–1.02, median 0.84. A good frame's 5th percentile is 0.79.

## Descriptive (no verdict)
- **Test TPR / FPR over the τ grid** (`posthoc_b.json`, `scripts/fl_posthoc.py`; not used for any verdict):

  | τ | 0.65 | 0.70 | 0.75 | 0.80 | 0.85 | 0.90 | 0.95 |
  |---|---|---|---|---|---|---|---|
  | TPR | 0.08 | 0.21 | 0.29 | 0.40 | 0.55 | 0.66 | 0.76 |
  | FPR | 0.034 | 0.038 | 0.044 | 0.051 | 0.085 | 0.116 | 0.207 |

  - τ = 0.85 would meet H-fl2's bars on this test set. That choice is made on the test data, so it needs new
    episodes to confirm it.
- **The test's bad frames come from 6 tracks; the clustering makes the effective n small:**
  - ep 13 blue cup: 15 frames, r 0.62–1.00;
  - ep 40 dust pan: 11 frames, a run 109–120, r 0.65–0.84;
  - ep 27 pot: 4 frames, r ≈ 1.0, invisible;
  - ep 2 pot: 3, r ≈ 0.98;
  - ep 21 pitcher: 3;
  - ep 22 pitcher: 2.
- **Gate on step 1's pressure map** (fresh split, G1 tracks, τ = 0.50):
  - 105 of 1459 lifted frames flagged: 29 of the 254 bad ones and 76 good ones.
  - 78 of the flags are on ep 0's pot, whose mask is invalid.
  - Agreement with the true object goes from 0.979 to 0.982; ρ from 0.927 to 0.925.
- **Gate on step 2's references (ep 0 and 11, v2 tracks):**
  - The ep 11 blue cup's false lift is caught: all 23 flags there are bad frames. Overall 24 of the 27 bad lifted
    frames are flagged. ep 11 is the development episode, so this is in-sample.
  - It also flags 93 good frames, all on ep 0's pot and lid, whose masks are invalid. Agreement goes from 0.941 to
    0.937 and ρ from 0.937 to 0.832.
  - Unusable unless the mask is valid, and validity is known here only through mocap.

## What this means for the pipeline
- The IoU-drop flag works for gross false motion (centimetres, the ep 11 type) **when the mask is good**. It does not
  catch the few-millimetre to 2 cm glitches in other episodes at that threshold.
- It cannot be switched on blind: a bad mask prompt (ep 0 pot / lid) floods it with false flags. A GT-free mask
  quality gate is needed first. One possible signal: the mask area jumping, or the frame-0 prompt score below about
  0.3. This is [H], untested.
- Not adopted into the pressure map for now; the H-pm result (0.98) does not change with it.

## Run record
- CPU here, 08:23–09:29 UTC (commit 9881dad scorers; `score_fl.py` JSON serialisation fix in this commit, no change
  in logic):
  - `masked_fit.py tracks_v2.json MASKS CALIB masked_v2_s1.json 1` (20 v2 tracks of step 3, every frame);
  - `masked_fit.py tracks_g1.json MASKS CALIB masked_g1p_s1.json 1` (12 G1 tracks of step 1);
  - `score_fl.py masked_v2_s1.json ../pathcheck-20261205/paths.json ../masked-fit-20261205/check.json score_b.json
    --pm fresh masked_g1p_s1.json step1_fresh_g1 <pm/fresh/ep*.json> --pm ref2 masked_v2_s1.json meshtrack_v2
    <pm/ref2/ep0.json ep11.json>`.
  - The pressure-map inputs are the per-frame files of step 1 (fresh split) and step 2 (ep 0 / 11). They were in
    scratch `$G/pm/fresh` and `$G/pm/ref2`; the step 2 ones are also in HF store
    `runs/cpu-20261205-pm-ref2-a9dda7f/`.
- Cost $0 (CPU). The masks are step C's ($0.35).
- Files: `score_b.json`, `posthoc_b.json`, `masked_v2_s1.json`, `masked_g1p_s1.json` (per-frame IoUs).
