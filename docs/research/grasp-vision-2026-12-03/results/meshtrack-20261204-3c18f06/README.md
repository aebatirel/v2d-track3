# Steps 2 + 3 result: does the mesh decide the object's path? (2026-12-05; GPU run, CPU scoring)

- **Pre-registration:** `../../step3_prereg.md`, written about 22:15 UTC on 4 Dec before any run. It has two dated
  notes: 22:45 (PRO 6000 box; v5mix reuses v2 where its meshes are identical) and about 23:30 (obb on 5 episodes;
  H-mt2 counts only arms whose meshes differ). Both notes came before any path error was computed.
- **Run:**
  - `ops/jobs/meshtrack.sh` at commit **3c18f06**, run `20261204-meshtrack2-3c18f06`;
  - Vast box 64148986, RTX PRO 6000 Max-Q (96 GB), Australia, $1.170/h;
  - started 22:45 UTC, job done 01:14 UTC (145 min), then the box destroyed itself (0 instances at 01:16);
  - **cost ≈ $3.16** (Vast credit 7.517 → 4.360), plus $0.25 for the failed RTX 4090 box (64145216) earlier.
- **Scoring:** this session's CPU, 50 s, mocap and public scans read here only:
  - `scripts/score_meshtrack.py <store run>/results/meshtrack <T3 public> <scan root> score.json` at 64d4ab8;
  - `scripts/meshtrack_posthoc.py score.json posthoc.json` and `scripts/meshtrack_centre_check.py <same inputs>
    centre_check.json`: descriptive, **not pre-registered**, written after the verdicts.
- **Outputs:**
  - here: `score.json` (per-track path error and fit score, summary, verdicts), `posthoc.json`, `pairs.txt` (table);
  - HF store `runs/20261204-meshtrack2-3c18f06/`: tracks (poses.npz, video_fit.json, log.txt), job and reference logs,
    references `refs/perc2mc/ep{0,11}/`.
- **Tracks:** 45 runs.
  - v2 on all 20 episodes;
  - v5mix re-tracked on the 11 episodes that have a v5 object; the 9 others reuse v2 (`SAME_AS_V2`);
  - obb on episodes 0, 12, 18, 21 and 31; the other 15 obb runs were stopped at start by the gate (rc 143).
  - Every started run exited with rc 0.

## Verdicts (pre-registered)

| hypothesis | needed | result | verdict |
|---|---|---|---|
| **H-mt1**: within our reconstructions, shape does not decide the path | v5mix − v2 median path error within ±1.0 mm on the six v5 objects, and v5mix no more untracked pairs | **+0.29 mm** (3.70 vs 3.41; median of paired differences +0.05 mm), 18 pairs; untracked 0 vs 0 | **not falsified** |
| H-mt1 sensitivity check: is the path insensitive even to a box? | obb within 1 mm of v2 with no more untracked pairs | obb: **8 of 10 untracked**; the 2 tracked ones are 12.8 mm worse | **no**: the path *is* sensitive to gross shape, so H-mt1's pass is informative |
| **H-mt2**: the GT-free fit-to-video score picks a good mesh | the highest-scoring arm within max(1 mm, 20 %) of the best arm in ≥ 80 % of pairs | **15 / 18 = 0.833**; among v2 and v5mix only 16 / 18 = 0.889 | **not falsified**, but see below |

## Per arm (descriptive)

| arm | tracks | untracked (> 20 mm) | path error of tracked, median / p90 | fit-to-video, median | GPU time per episode |
|---|---|---|---|---|---|
| v2 (library_v2) | 33 (20 episodes) | 2: episode 23's two boards (42.2, 27.3 mm) | 3.44 / 4.63 mm | 0.826 | 110 s (20 runs, 2196 s) |
| v5mix | 33 (11 re-tracked) | the same 2 (reused v2) | 3.70 / 6.03 mm | 0.815 | 90 s (11 runs, 990 s) |
| obb (box control) | 10 (5 episodes) | 8 | 15.6 / 15.9 mm (2 tracks) | 0.345 | 436 s (5 runs, 2180 s; episode 0 881 s) |

Per (episode, object) pair, all arms: `pairs.txt`.

## What it means

**1. Fine shape does not move the path; gross shape does.**
- v5 meshes are 0.3–0.9 cm (CD-O) from the scans and differ from v2 in shape. As tracking templates they give the
  same path to within 0.3 mm (median), with no new failures.
- A box breaks tracking: 8 of 10 objects are lost, and the 2 kept are about 15 mm off.
- The exception is the **blue cup**. v5 is 3.8 mm worse in episode 13 and 3.9 mm worse in episode 22, so v5mix's p90
  is 6.0 mm against 4.6 mm. In its other three episodes (11, 12 and 21), v5 ranges from 0.5 mm better to 0.04 mm
  worse.

**2. The fit-to-video score catches gross failures, but did not pick between two good meshes.** This is post-hoc,
from `posthoc.json`, not pre-registered:
- **v2 against v5mix:**
  - In 16 of the 18 pairs both meshes are within tolerance of each other, so any pick is a hit.
  - In the only 2 pairs where the choice mattered (blue cup, episodes 13 and 22), the score picked the worse mesh
    both times, by fit margins of 0.025 and 0.012.
  - The fit difference against the path difference: Spearman ρ −0.21 (p 0.41, n 18).
- **The box:** the score ranked obb lowest in 9 of 10 pairs. The exception is the episode 31 rack: there all three
  scores are low (0.50–0.56). The rack is an open wire shape, and the score has no object mask.
- **Over all 76 tracks**, fit against path error: ρ −0.67. Among the 62 tracked v2 / v5mix tracks it is −0.45, partly
  because different objects score differently.
- So the score works as a gross-failure flag, not as a selector among plausible meshes.
- [H] A masked score, which also penalises mesh pixels outside the object's segmentation mask, would rank the two blue
  cup pairs correctly. Falsified if it still prefers v5mix in episodes 13 and 22. Testing needs a mask per frame
  (SAM2 on the box), so it is not run here.

**3. Step 2: references for episodes 0 and 11 on today's tracks.**
- Today's perc2 defaults (TRACK_GUARD, on-table rule) fix the frame-0 failures that the fresh-split references
  inherited from the G1 tracks. ADD-S W+X, G1 → today:
  - episode 0 lid: 52.7 → **2.5 mm**;
  - episode 11 blue cup: 24.6 → **8.7 mm**;
  - episode 11 beige cup: 33.9 → **4.1 mm**.
- Both new references pass `qa_ref` with no reasons:
  - episode 0: wrist p95 23.3 / 10.8 mm (left / right);
  - episode 11: 10.1 / 24.6 mm.
- **Episode 23's boards are now the only tracking failure** among the 20 public episodes.
- **Reproducibility:** on the fresh-split objects that did not change, today's v2 track matches G1 to within 0.2 mm.
  The exception is the episode 13 blue cup, +1.0 mm.

**4. Step 1's pressure map on the new episode 0 and 11 references** (descriptive, separate from step 1's verdicts):
- **Run:** `scripts/pressure_map.py`, unchanged since a9dda7f, on this session's CPU, 01:29–01:39 UTC 5 Dec.
- **Inputs:**
  - the new references and the v2 tracks of this run;
  - the same G1 MediaPipe hands, WiLoR / HACO (`20261204-gcpP1mano2-717e879`) and `meshes/library_v2` as step 1.
- **Outputs:**
  - here: `pm_ep0_ep11_summary.json` (scalars, pooled by `merge_pm.py`);
  - per-frame records and contact dumps (MANO-derived): HF store `runs/cpu-20261205-pm-ref2-a9dda7f/` (store commit
    de733b73).
- **Holds:**
  - Step 1 on the old inputs: 6 holds, of which only the episode 0 pot was tracked (85 lifted frames).
  - Now: **7 holds, all tracked, 208 lifted frames.** The episode 0 lid holds moved to the right hand (frames 49–103 and
    232–278), and the episode 11 holds carry the right cup names.
- **Agreement with the same contacts on the true object:** feasibility 0.941 over 170 frames, Spearman ρ(Fmin) 0.937.
  On the old inputs (the pot alone) it was 0.881 and 0.62.
- **Per object** (lifted frames; every frame feasible at μ 1):

  | object | frames | minimum grip force, N per kg (median / p90) | main load shares |
  |---|---|---|---|
  | pot (episode 0) | 85 | 38.9 / 59.5 | left index 0.55, left thumb 0.32 |
  | lid | 24 | 6.9 / 7.6 | right thumb 0.51, right middle 0.26, right index 0.15 |
  | beige cup | 64 | 10.2 / 12.3 | both hands, across a handover; right ring 0.20, right middle 0.17, left thumb 0.13 |

- **The episode 11 blue cup's 35 "lifted" frames are a false lift. Do not use them.**
  - In mocap the blue cup never rises more than 1.3 mm.
  - From frame about 60 the beige cup sits stacked on it: 4–8 mm apart sideways, 31.5 mm higher at rest.
  - Our reference raises the blue cup 25–47 mm from frame 66, so the track slides up into the stack.
  - The true-object check needs a mocap lift as well, so it skipped these frames. The blue cup's numbers (8.7 N/kg;
    left pinky 0.34, left thumb 0.31) describe a lift that did not happen.
  - See 5. The same track counts as "tracked" (ADD-S 8.7 mm).
- **Object-free hand gap on these correctly tracked holds:** 3.8–6.5 mm in episode 0, but **7.9–66.6 mm** in episode
  11. This confirms step 1's reading of H-hd: the object-free hand's placement error is centimetres.

**5. Post-hoc: ADD-S hides a cup sliding along its own axis.** This check is not pre-registered: the centroid error per
frame after the same W and X, from `scripts/meshtrack_centre_check.py` and `centre_check.json`.
- **Most tracks agree** with ADD-S: centroid median 1.5–4.6 mm.
- **Three blue-cup tracks are "tracked" by ADD-S but off by more than 20 mm in 10–31 % of frames:**
  - episode 11 v2: ADD-S 8.7 mm, centroid median 15.9, max 37.0 mm;
  - episode 11 v5mix: 8.6; 14.5, max 48.0 mm;
  - episode 13 v5mix: 12.6; 16.2, max 53.7 mm.
  - Episode 13 v2 is borderline: 15 of 190 frames, max 33.7 mm.
- **The two "tracked" obb tracks are hidden failures too:** episode 12 rack centroid p90 47.9 mm; episode 18 sweeper
  p90 71.7 mm. The box is even worse than ADD-S says.
- **H-mt1's numbers with the centroid instead of ADD-S:** v2 3.11 mm, v5mix 3.18 mm, median paired difference
  +0.02 mm. The conclusion does not change.
- **The blue cup is the weak object.** Its stacking (episode 11) and its turn about its own axis (episode 13, noted on
  4 Dec) are what a symmetric metric cannot see.
- [H] A path metric that adds the centroid error to ADD-S would have flagged all three. Falsify on the next public run:
  a centroid-flagged track whose mocap shows no axial slide.

## Known limits
- 18 pairs for H-mt1 and H-mt2. The obb check rests on 5 episodes, chosen for object coverage before any path error
  was computed.
- One run per arm. October measured GPU nondeterminism at about ±0.002 AUC. The two blue-cup differences (3.8 and 3.9
  mm) are far above that, but they were not repeated.
- The fit-to-video score has no object mask, so it cannot penalise a mesh smaller than the object (pre-registered
  limit).
