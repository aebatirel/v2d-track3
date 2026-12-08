# N1f: post-release continuation, earlier recovery start and a seeded FoundationPose diameter (2026-12-05, GPU $1.20)

- **Result:** all seven pre-registered hypotheses (`../../stepN1f_prereg.md`) are **not falsified**.
  - **Physical board 2 of ep 23 is now tracked over the whole episode:** ADD-S median 3.3 mm, centroid more than 20 mm
    off in 0.6 % of frames.
    - N1e: 16.7 mm and 25.2 %.
    - No recovery: 16.1 mm and 84 %.
  - **`FP_SEED=0` makes perc2 repeatable:** two repeats are bit-identical (0.0 mm).
  - **No harm elsewhere:** on the other 18 public episodes, nothing triggered. Every object equals its predicted twin
    exactly (0.0 mm), and no object went from tracked to untracked.
- **Caveat:** this is development evidence. The rule was built on ep 23, the only public episode where a held object is
  lost. The held-out, GT-free check on the 20 eval episodes is N1g (`../../stepN1g_prereg.md`).

## Run record
- **Code:** commit `54eb9c4e` (`pipeline/perc2.py`: `REC_CONTINUE`, `REC_BACK`, `FP_SEED`; all off by default). Job:
  `ops/jobs/n1f.sh`.
- **Command:**
  ```
  ops/vast.sh V2D_COMMIT=54eb9c4… SETUP=none DISK=80 create 58492825 20261205-n1f-54eb9c4 'bash ops/jobs/n1f.sh'
  ```
- **Machine:** box 64279869, RTX PRO 6000 WS, British Columbia, $1.346/h. Offer 48618648 was gone at create.
- **Timeline:**
  - 18:32 UTC: created; host check passed (0.29 s / 0.10 s); env restored in 354 s.
  - 19:17: job done (41 min); the box destroyed itself at 19:18.
- **Outputs:** HF store `runs/20261205-n1f-54eb9c4/`:
  - `results/n1f/ep<N>/` (poses, logs, `track_guard.json`, `noharm.json`) and `results/n1f/rep/ep{13,21}/`;
  - references `refs/perc2hgrec2/ep23/`.
- **Cost:** credit 10.631 → 9.430, so **$1.20** (estimate $1.1–1.3).
- **Scoring** (CPU here; reads mocap after inference):
  ```
  scripts/score_n1f.py N1F_RUN N1_RUN N1E_TREE STEP3_TREE GT SCANS scripts/mock_n1f/diam_table.json OUT
  ```
  Output: `score_n1f.json` (this folder).

## Verdicts
| Hypothesis | Test | Measured | Verdict |
|---|---|---|---|
| H-cont1 (primary) | board 2 tracked (ADD-S median ≤ 20 mm and centroid > 20 mm in ≤ 10 % of frames) | 3.3 mm, 0.6 % | not falsified |
| H-cont2 | after the last accepted frame (243–324), ADD-S ≤ 20 mm | 2.8 mm (N1e 46.4 mm) | not falsified |
| H-cont3 | frames 145–148, ADD-S ≤ 20 mm | 15.1 mm (N1e 97.8 mm) | not falsified |
| H-cont4 | board 1 within 2 mm of the off arm | 3.5 vs 3.5 mm | not falsified |
| H-seed1 | repeats of eps 13 and 21 within 0.01 mm | 0.0 mm for all four objects | not falsified |
| H-seed2 | every object equals its predicted twin; logged diameters equal the seed-0 predictions | all equal (0.0 mm); all diameters as predicted | not falsified |
| H-seed3 | no separation on the no-harm episodes; no big-mesh object goes from tracked to untracked | none; none | not falsified |

## Ep 23, board 2: ADD-S median per segment (mm)
| Frames | N1f | N1e | no recovery |
|---|---|---|---|
| 0–144 (before the loss) | 3.4 | 16.8 | 15.7 |
| 145–148 (the loss) | 15.1 | 97.8 | 143.8 |
| 149–242 (carried) | 3.7 | 13.0 | 50.7 |
| 243–324 (after release) | 2.8 | 46.4 | 15.2 |

- **Recovery event:**
  - The separation fired at frame 149 (right hand, held since frame 146).
  - Recovery started at frame 141 (`REC_BACK=6`). Frames 141–144 were accepted, and the forward accepted frames
    149–242 are identical to N1e's. In all, 98 frames were accepted and 4 interpolated, using 612 registrations in
    1346 s.
  - The continuation tracked frames 243–324 in 5.3 s, with no implausible pose held.
- **Frames 0–144 score better too** (16.8 → 3.4 mm), although the poses of frames 0–140 are unchanged. The path metric
  fits one alignment per object over all frames, and N1e's wrong segments had pulled that alignment off. With the whole
  path right, the alignment fits.
- **Common alignment** (score_n1b style): 99.4 % of frames are near (off arm 69.2 %).

## No-harm and seed checks (18 episodes; max pose difference)
- **Small meshes** (≤ 10k vertices) are identical to step 3 (0.0 mm). FoundationPose draws no random sample for these.
- **Big meshes** (white pot, pitcher, rack) carry a seeded diameter now. Each equals its twin exactly:
  - Equal to step 3: pot in eps 2, 41, 43, 44, 45; rack in ep 31.
  - Equal to N1e: pot in eps 0 and 42; rack in ep 26 (step 3 drew another diameter).
  - With no twin, against step 3: rack in ep 13 1.09 mm, pitcher in ep 21 1.34 mm, pitcher in ep 22 0.61 mm, rack in
    ep 12 0.93 mm, rack in ep 27 1.06 mm. The path metric is unchanged within 0.1 mm.
- **Repeats:** eps 13 and 21 run twice each are bit-identical. Before `FP_SEED`, a rerun moved big-mesh tracks by up to
  about 5 mm (N1e vs step 3: 4.9 mm on ep 43).
- No episode logged a separation.

## Configuration for N1g (rule fixed in `stepN1g_prereg.md` before these results)
- `REC_CONTINUE=1` is kept: H-cont2 and H-cont4 were not falsified.
- `REC_BACK=6` is kept: H-cont3 and H-cont4 were not falsified.
- `FP_SEED=0` is kept: H-seed1 was not falsified.
