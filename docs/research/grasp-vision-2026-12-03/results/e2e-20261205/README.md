# End-to-end pressure map on the newest tracks (2026-12-05)

Pre-registration: `../../stepE2E_prereg.md` (about 10:20 UTC, before the GPU run). Owner, about 10:19 UTC: "go ahead
with the GPU run".

## What changed against step 1

| | Step 1 (`../pm-fresh-20261204-a9dda7f/`) | This run |
|---|---|---|
| object tracks | G1 tracks of 25 Oct | step 3 v2 tracks (perc2 defaults of 4 Dec: on-table rule, gated re-proposal, TRACK_GUARD) |
| board identity | as tracked | `pipeline/identity_fix.py` before mkref (ep 23 renamed; ep 24 unchanged) |
| references | mkref mc on the G1 tracks | mkref v2c (same settings) on the tracks above; ep 0 / 11 from step 2 |
| hands, WiLoR / HACO, meshes, pressure map | — | unchanged (same camera trajectory as the G1 tracks, bit for bit) |

## Verdicts (fresh split, 12 episodes)

| | Bar | Step 1 | **This run** | Verdict |
|---|---|---|---|---|
| **H-e2e1:** holds on tracked objects (step 1's label: path error ≤ 20 mm) | ≥ 0.85 | 25 / 33 = 0.76 | **36 / 36 = 1.00** | **not falsified** |
| **H-e2e2:** feasibility agreement with the true object | ≥ 0.95 | 0.979 (1177 frames) | **0.960** (1556 frames) | **not falsified** |
| **H-e2e2:** Spearman ρ of grip force (Fmin) | ≥ 0.80 | 0.927 | **0.930** | |

**In short:** the pipeline now produces a pressure map for every hold of the 12 episodes. It is compared with the true
object on 32 % more frames than step 1 (1556 against 1177), with the same force ranking and nearly the same
feasibility agreement.

## Descriptive
- **Stricter label** (step A: ADD-S ≤ 20 mm **and** centroid > 20 mm in ≤ 10 % of frames; `e2e_breakdown.json`):
  - 31 of 36 holds are on tracked objects (0.86).
  - Two objects fail the stricter label; neither is a new failure:
    - the ep 11 blue cup: 2 holds, the stacking false lift of step 2;
    - the ep 23 board 2: 3 holds, the misplaced board. The fix renames the boards but cannot move a misplaced track.
  - On the 31 holds: **agreement 0.981, ρ 0.934, 1449 frames**. That is step 1's accuracy on 23 % more frames.
  - Where the drop to 0.960 comes from: 62 of the 1556 frames disagree. 35 of them are on ep 23's misplaced board
    (107 frames, agreement 0.673). The other 27 are on the white pot: ep 0 10 of 84, ep 41 6 of 193, ep 42 11 of 130.
- **Dev ep 24** (`e2e_score.json`, `dev24`):
  - on the step 3 v2 track (boards 3.4 / 4.5 mm): agreement **0.994**, ρ **0.864**, 337 frames;
  - on the 24 Oct track, repaired by renaming (16.6 / 5.3 mm; `../idfix-20261205/`): 0.81 and −0.32.
  - So the [H] from item 2 is supported: the poor dev agreement came from the 16.6 mm track error.
- **Per episode** (agreement / ρ / frames):

  | ep | 0 | 11 | 13 | 22 | 23 | 26 | 40 | 41 | 42 | 43 | 44 | 45 |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|
  | agreement | 0.91 | 1.00 | 1.00 | 1.00 | 0.88 | 1.00 | 1.00 | 0.97 | 0.92 | 1.00 | 1.00 | 1.00 |
  | ρ | 0.81 | 0.83 | 0.86 | 0.46 | 0.92 | 0.77 | 0.56 | 0.95 | 0.70 | 0.83 | 0.42 | 0.97 |
  | frames | 106 | 64 | 73 | 99 | 293 | 28 | 156 | 193 | 130 | 193 | 90 | 131 |

- **Per object** (`summary.json`, lifted frames on tracked objects; force is the minimum total normal grip force per
  kg of object at μ = 1):

  | Object | Frames | Feasible at μ 1 | N/kg median / p90 | Largest load shares | Agreement with true object |
  |---|---|---|---|---|---|
  | white pot | 879 | 0.99 | 21.9 / 42.8 | r index 0.18, l index 0.14, r thumb 0.13 | 0.97 |
  | wooden piece 1 | 186 | 1.00 | 42.7 / 61.8 | l thumb 0.34, l index 0.29, l ring 0.22 | 1.00 |
  | blue cup | 177 | 1.00 | 8.8 / 17.1 | l thumb 0.30, l middle 0.14, l pinky 0.11 | 1.00 |
  | dust pan | 157 | 1.00 | 18.7 / 27.2 | l index 0.26, r index 0.24, r thumb 0.22 | 1.00 |
  | wooden piece 2 (misplaced, ep 23) | 107 | 1.00 | 10.8 / 36.4 | r palm 0.38, r pinky 0.13 | 0.67 |
  | beige cup | 64 | 1.00 | 10.2 / 12.3 | r ring 0.20, r middle 0.17, l thumb 0.13 | 1.00 |
  | water pitcher | 31 | **0.32** | 26.6 / 43.7 | r thumb 0.60, r palm 0.31 | 1.00 |
  | pot lid | 24 | 1.00 | 6.9 / 7.6 | r thumb 0.51, r middle 0.26 | 1.00 |

  - The boards appear for the first time; in step 1 all their holds were untracked.
  - The water pitcher is still the weak object: thumb and palm on the handle only.

## What this means for the pipeline
- The production pipeline for "where to put pressure" is now:
  1. perc2 tracks with the 4 Dec defaults;
  2. the board identity fix;
  3. mkref;
  4. the articulated hand fit;
  5. the pressure map.
  It covers every hold of the 12 fresh episodes, and 86 % even under the strict label.
- **Remaining errors, both known:**
  - ep 11 stacking false lift: a gross event. The mask IoU-drop flag of step B catches it when the mask is good. The
    flag is not adopted, because bad masks flood it.
  - ep 23 misplaced board: a tracking error after renaming.
- **Known weak object:** the water pitcher handle grasp (hand fit, not tracking).

## Run record
- **GPU:** box 64224685, RTX 4090 NL (offer 38381411, $0.464/h), run `20261205-refsv2-7a819df`, commit 7a819df,
  `ops/vast.sh SETUP=none DISK=100 create … 'bash ops/jobs/refs_v2.sh'`.
  - 10:21–10:51 UTC: env 206 s; inputs 8 min; 11 / 11 references in 1–6 min each; self-destroyed.
  - qa_ref is clean except ep 42 ("right wrist step 12.3 cm > 10"; kept, as for its earlier reference).
  - **Cost $0.38** by credit difference (4.011 → 3.633). The stated estimate was $0.8–1.5.
- **CPU here:** `scripts/e2e_run.sh` (363230e) per episode, as the references landed: 10:23–11:23 UTC, 3 at a time.
  - `pressure_map.py` at e9eb53e, inference as step 1, `--scan_fit`.
  - Eps 0 / 11 reproduce step 2's numbers exactly (170 frames, 0.941, ρ 0.937; `../meshtrack-20261204-3c18f06/`).
  - Then `e2e_score.py` (0a8c001, committed before most episodes finished) and `merge_pm.py`.
- **Files here:**
  - `summary.json` (merge_pm, scalars and per hold);
  - `e2e_score.json` (verdicts, step 1 baseline, dev 24);
  - `e2e_breakdown.json` (per episode, stricter label).
- **HF store:**
  - per-episode outputs with per-frame records: `runs/cpu-20261205-e2e-0a8c001/` (store commit cda55be4);
  - references and board-fixed poses: `runs/20261205-refsv2-7a819df/`.
  - Contact dumps were not written.
