# N1d: masked-depth registration recovers the carried board on ep 23 (2026-12-05, GPU $0.23)

- Pre-registration: `../../stepN1d_prereg.md`, written about 14:01 UTC, before the run. Scorer `scripts/n1d_score.py`,
  written and tested on a fake output before any output existed.
- Code: `scripts/n1d_prep.py` (GT-free split masks), `scripts/n1d_register.py` (box), job `ops/jobs/maskdepth_23.sh`.
  Commit cbd649c.
- Owner, 14:00 UTC: "Go ahead" with the check at about $0.35–0.45.

## Verdicts (`n1d_score.json`)

| | Result | Verdict |
|---|---|---|
| H-md: arm C has a near candidate (≤ 20 mm) in ≥ 14 of the 27 carry frames | **26 of 27** | **not falsified** |
| H-md-ctl: arm A reproduces the dump (median translation difference ≤ 10 mm; near in ≤ 2 carry frames) | 0.8 mm; 0 frames | not falsified (the control is valid) |

Near frames per arm:

| Arm | Mask | Depth | Carry (27) | 149–155 | 242–248 |
|---|---|---|---|---|---|
| A (control) | unsplit | full | 0 | 1 of 3 | 3 |
| B | split | full | 0 | 1 of 3 | 3 |
| C | split | masked | **26** | 3 of 3 | 2 |
| D | unsplit | masked | 3 | 3 of 3 | 3 |

(A and B only cover the merged proposals.)

- **Arm C's best candidate per carry frame is 1.9–8.5 mm from board 2's true centroid** (frame 224: 56 mm, the one
  miss). In the N1b dump the best candidate per carry frame was 27–128 mm.
- **Both parts are needed.**
  - Masked depth with the unsplit mask (D) leaves board 1's pixels in the depth, and the pose still lands on board 1:
    3 of 27.
  - The split with full depth (B) changes nothing: 0 of 27, as N1c predicted.
- The mechanism is the one N1c found. Refinement follows whatever geometry is in the depth image, and board 1 is the
  cleanest geometry there. With only board 2's pixels left in the depth, the pose stays on board 2.
- At 149–155 (no overlap) masked depth does no harm: all three frames stay near.
- Runtime: 0.65 s median per registration on the RTX PRO 6000 Max-Q.

## GT-free selection (descriptive; development episode)
- Over arm C's candidates with a measured hand. d and wrist are replayed with `pipeline/hand_guard.py`; the replay
  matches the values stored online exactly, on 272 candidates.

| Rule | Accepted | Precision | Recall | Carry frames with a near accept | with a far accept |
|---|---|---|---|---|---|
| R0': d ≤ 3 cm | 87 | 0.37 | 0.94 | 26 | 25 |
| R2: R0' and > 3 cm from the tracked other object | 86 | 0.36 | 0.91 | 26 | 25 |
| R3: R2 and wrist ≤ 10 cm | 31 | **1.00** | 0.91 | **26** | **0** |

- R3's accepted poses: median 4.8 mm, at most 15.5 mm.
- Wrist displacement, candidates with d ≤ 3 cm:
  - near: 2.7–6.0 cm (and 20 cm for two set-down candidates, after the hand had let go);
  - far: 10.1–33.6 cm.
- **Caveat:** the 10 cm bar was set after N1b, on this same episode. The gap here is narrow (6.0 against 10.1 cm). It
  is development evidence, not a test.
- The other-object test (R2) removes almost nothing here. The wrong candidates that pass d ≤ 3 cm are not on board 1;
  they sit near the hand in the wrong place, with a wrist displacement of 10–34 cm. The wrist test does the work.

## What this means for the pipeline
- **First fix that recovers the carried board on ep 23**, though only per frame and with a post-hoc acceptance bar.
  The chain is:
  - the hand trigger (R-sep);
  - the depth split with the other object's tracked pose;
  - registration on masked depth;
  - acceptance by hand distance and wrist displacement.
- **Not yet a tracker.** perc2's `track_one` also sees the full depth, so after a correct re-acquisition it can slide
  back onto board 1. That is untested.
- **[H] Integration in perc2, off by default.**
  - At the hand trigger, try all proposals: split masks, masked depth, R3 acceptance.
  - While the hand-lost state lasts, register on masked depth every frame instead of tracking, or track on depth masked
    around the previous pose.
  - End the lost state when the hand lets go, so that TRACK_GUARD can take over.
  - **Falsification:** re-track ep 23 and score physical board 2 with the pre-registered path metric. Tracked = ADD-S
    median ≤ 20 mm and centroid > 20 mm in ≤ 10 % of frames; today it is 16.1 mm and 84 % without the guard.
  - **No harm:** the other 16 public episodes must not change, since the trigger is silent there. Offline it fired on
    0 of 55 good holds.
  - Cost estimate: one box, ep 23 plus a no-harm pass on the public episodes, about $1–2.
- **Generality is open.** ep 23 is the only public episode with a mid-hold loss. The stacked-registration failure may
  affect other stacking episodes too, but this run shows nothing about them.

## Run record
- **Box 64248572:** RTX PRO 6000 Max-Q, France, offer 63044494, $1.415/h. Run `20261205-maskdepth23-cbd649c`,
  commit cbd649c.
  - Command: `ops/vast.sh V2D_COMMIT=cbd649c… SETUP=none DISK=80 create 63044494 20261205-maskdepth23-cbd649c
    'bash ops/jobs/maskdepth_23.sh'`.
  - Created 14:05 UTC; job 14:07:47–14:15:03:
    - env 87 s; data and inputs at 1 min;
    - 465 registrations in 324 s (A 30, B 30, C 193, D 212), rc 0.
  - The box destroyed itself at 14:15.
  - **Cost $0.23** by credit difference (2.743 → 2.509 at 14:16). The estimate was $0.35–0.45.
- **HF store** `runs/20261205-maskdepth23-cbd649c/results/maskdepth/ep23/`: `n1d_poses.npz`, `n1d_masks.npz`, `log.txt`.
- **CPU scoring here:** `python scripts/n1d_score.py N1_RUN N1B_RUN n1d_poses.npz n1d_masks.npz hands.npz DATA_ROOT
  meshes/library_v2 n1d_score.json`. hands.npz is the MediaPipe hands file of `runs/20261025-g1-022fece/refs/perc2m/ep23/`.
