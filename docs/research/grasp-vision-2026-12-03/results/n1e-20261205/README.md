# N1e: hand-triggered recovery inside perc2 tracks the carried board on ep 23, but the pre-registered tests fail (2026-12-05, GPU $1.87)

- Pre-registration: `../../stepN1e_prereg.md`, written about 15:42 UTC, before the code ran on a GPU. Scorer
  `scripts/score_n1e.py`, committed (b1531565) and tested on a stand-in before any output existed.
- Code: `pipeline/perc2.py` env `HAND_RECOVER=1` (off by default), `pipeline/stack_split.py`, `pipeline/hand_guard.py`.
  Pipeline commit 696629c; the two retries ran job commits 98eab1d and 3e47e62 with `pipeline/` unchanged.
- Owner, about 15:39 UTC: "Go ahead" with the integration, the ep 23 re-track and the no-harm pass, about $1–2.

## Verdicts (`score_n1e.json`)

| | Result | Verdict |
|---|---|---|
| H-rec1: physical board 2 tracked by the path metric | ADD-S median 16.7 mm (≤ 20, passes); centroid > 20 mm in **25.2 %** of frames (bar 10 %) | **falsified** |
| H-rec2: board 1 within 2 mm of the off arm | 3.50 vs 3.50 mm | not falsified |
| H-rec3: on the 16 other public episodes no separation fires and every pose stays within 1 mm of step 3 | **0 of 16 fire**; 9 episodes move > 1 mm without a separation | **falsified** |

Without recovery (N1 off arm), board 2 scored 16.1 mm and 84 %.

## What happened on ep 23 (descriptive, pre-registered)
- **The trigger and the recovery pass worked as built.**
  - Raw wooden_piece_1 (physical board 2) left the right hand at frame 149 (held at 146), as in N1b.
  - The pass ran frames 147–248: 579 registrations in 1,177 s (about 12 s per frame on the RTX PRO 6000 WS).
  - 100 candidates were accepted in **94 frames, 149 to 242, with no gap**, so nothing was interpolated.
  - Accepted candidates: hand distance 0.2–1.8 cm; wrist displacement from the hold grip 2.1–6.4 cm; 3.0–21.8 cm from
    board 1.
  - Rejections, by first failing test: 244 implausible (table test), 71 hand distance, 6 too close to board 1, 158
    wrist. The rejected wrist displacements start at 11.3 cm, so the 10 cm bar has a 6.4–11.3 cm gap here (N1d:
    6.0–10.1).
- **Common alignment (as `score_n1b.py`):** board 2 is near (≤ 20 mm) in **94.9 % of frames 146–244** (median
  5.3 mm), against **0 %** (median 182 mm) without recovery. Over the whole episode the near share is 98.2 % (off arm
  69.2 %). Only frames 145–148 and 243–244 are over 20 mm.
- **GT-free video fit:** raw wooden_piece_1 0.951 (p10 0.706), against 0.763 (p10 0.175) without recovery. Board 1
  unchanged.
- **New reference** `refs/perc2hgrec/ep23` (mkref v2c, after identity_fix): `qa_ref` passes with no reasons, wrist p95
  11.1 / 19.2 mm (left / right).

## Why H-rec1 fails (post hoc; `scripts/n1e_posthoc_segments.py`, `posthoc_segments.json`)
Physical board 2 under the pre-registered alignment (least squares over all frames):

| Frames | | ADD-S median | Centroid median | Centroid > 20 mm |
|---|---|---|---|---|
| 0–144 | before the hold (identical to the off arm) | 16.8 mm | 15.2 mm | 14 / 145 |
| 145–148 | fast lift, before the first accepted frame | 98 mm | 104 mm | 4 / 4 |
| **149–242** | **recovered carry** | **13.0 mm** | **13.2 mm** | **0 / 94** |
| 243–244 | release | 87 mm | 189 mm | 2 / 2 |
| 245–324 | base track after the release | 46 mm | 22 mm | 62 / 80 |

- **The carry is recovered:** 0 of 94 carry frames are over 20 mm; without recovery, all 94 are.
- **Two things fail the test:**
  - After the release, the track goes back to the base track. There board 2 sits on board 1 with the wrong
    orientation: ADD-S 54 mm under the alignment below, the same in both arms.
  - Six outlier frames (145–148, 243–244) and those post-release frames pull the least-squares alignment, which
    raises even the pre-hold error from 3 to 15 mm.
- **Fitted on frames 0–144 only** (chosen after seeing the data, so not a verdict):
  - recovered carry 6.7 / 8.6 mm;
  - the whole track 6.3 mm, 3.4 % over 20 mm, which would count as tracked;
  - the post-release ADD-S stays at 54 mm.

## Why H-rec3 fails (post hoc; `scripts/n1e_posthoc_diam.py`, `posthoc_diam.json`)
- **No separation fired on any of the 16 episodes**, ep 24 (the other stacking episode) included. The recovery code
  therefore never ran there.
- **The differences come from FoundationPose, not from recovery.**
  - FoundationPose's `reset_object` picks the object diameter from `np.random.choice` of 10,000 vertices when a mesh has
    more. perc2 never seeds numpy's global RNG.
  - The diameter sets the voxel size and the model points, so these objects track slightly differently on every run.
  - Library meshes above 10,000 vertices: white_pot (11,859), water_pitcher (15,914), plastic_dish_rack (16,438).
  - Simulated 200 draws for white_pot: step 3's diameter (0.36308 m) comes up 10 % of the time, the full diameter
    (0.36326 m) 79 %.
- **The check holds on all 26 objects of the 16 episodes.**
  - Every object that moved is one whose diameter differs from step 3's log: 0.6–4.9 mm, 9 episodes over 1 mm.
  - Every other object is bit-identical (0.000 mm). That includes three large meshes that drew step 3's diameter again:
    the ep 22 pitcher and the ep 26 and ep 45 pots.
  - The largest move is the ep 43 pot: 4.9 mm, 13 frames over 1 mm.
- **This predates recovery.** Earlier reruns matched step 3 exactly only because those episodes had boards, which have
  fewer than 10,000 vertices.

## Pressure map on the new ep 23 reference (descriptive, pre-registered; `pressure_map_ep23.json`)
- Run on CPU here, comparing `pressure_map.py` (anchor on) with the N3 run on the step-3 track.

| | Old (step-3 track) | New (N1e) |
|---|---|---|
| Board 2's right-hand hold | split: 125–147 and 171–245 | **one hold, 125–245** (120 matched frames) |
| Board 2 carry (149–242): contacts within 10 mm of the true surface, median | **0 %** | **17 %** |
| Lifted frames on tracked holds | 293 | 317 |
| Feasibility agreement with truth | 0.881 | 0.902 |
| Spearman of Fmin (ours vs truth-side), pooled | 0.915 | **0.359** |
| … excluding board 2's carry | 0.839 | 0.776 |
| … board 2's carry only | **−0.115** (70 pairs) | **0.43** (94 pairs) |
| Board 2 carry, Fmin median: ours / truth-side | – | 39.7 / 156.5 N/kg |

- **The hold is now continuous through the carry, and the contacts are on the board.**
- **Force ranking within the carry improved** (−0.12 → 0.43). The old pooled 0.915 hid a negative correlation there.
- **The pooled Spearman falls (0.915 → 0.36), and the episode's step-1 H-pm check now reads "falsified".** The new carry
  frames bring a level offset.
  - The truth-side force carries our contacts into the mocap pose, and only 17 % of them land within 10 mm of the true
    surface. The truth-side Fmin then comes out high (median 156 N/kg).
  - A pose error of about 7–13 mm is enough to track the board but not enough for contact-level force.
- An earlier hypothesis, that per-frame registration jitter inflates our wrench, is not supported: our carry Fmin
  (39.7 N/kg) is in line with board 1's (42.7).
- Per-frame records: HF store `runs/cpu-20261205-n1e-pm-65be930/`.

## What this means for the pipeline
- **First recovery of a carried object that was lost under a stack.**
  - Board 2's carry goes from lost (0 % near) to within 20 mm in every recovered frame.
  - The new reference passes QA.
  - Development evidence on one episode. The wrist bar was set on this episode.
- **[H] The remaining failure is after the release.**
  - The tracker restarts from the base track, which still sits on board 1.
  - Fix: continue `track_one` from the last recovered pose, on depth split against the other objects' poses as in the
    recovery pass.
  - Falsification: frames 245–324 of ep 23 reach ADD-S median ≤ 20 mm under the pre-registered alignment, and board
    2 then passes H-rec1.
- **[H] Close the grasp gap.**
  - The trigger fires at 149, but the track is already off from 145.
  - Start the pass a few frames before `held_at`, or back-fill by interpolating from the last good frame.
- **[H] Seed FoundationPose's diameter draw** (e.g. `np.random.seed(0)` before estimator creation, or pass the exact
  diameter).
  - This makes white_pot, water_pitcher and plastic_dish_rack reproducible.
  - It changes those objects' tracks, so step-3 numbers would need a re-run.
  - Falsification: two runs of one such episode differ by more than 0.01 mm.
- **Runtime:** the recovery pass costs about 12 s per frame of hold (all proposals of every frame are registered).
  The 16 no-harm episodes cost nothing extra, since the trigger stayed silent.

## Run record
- **Run 1, `20261205-handrecover-696629c`:** box 64260709, RTX PRO 6000 Max-Q, Finland, offer 64246847, $1.43/h.
  - Command: `ops/vast.sh V2D_COMMIT=696629c… SETUP=none DISK=80 create 64246847 20261205-handrecover-696629c 'bash
    ops/jobs/handrecover.sh'`.
  - Created 15:45 UTC. No-harm eps 0, 2 and 11 finished; their outputs are used here.
  - At 15:55, during ep 23's recovery pass (frame 165), FoundationPose raised `CUDA error: unspecified launch failure`.
    Then `nvidia-smi` found no device, and every later episode failed at CUDA initialisation.
  - Self-destroyed about 16:00. **$0.38.**
- **Run 2, `20261205-handrecover2-98eab1d`:** box 64262519, Germany, offer 44105437, $1.015/h.
  - The host ran about 100× slow on CPU: 158 s to read ep 23's frames and 655 s to load the cached depth (1.5 s and
    1.8 s on run 1); a 2000² numpy matmul did not finish in 70 s.
  - Destroyed by hand at 16:34 with no episode finished. **$0.57.**
- **Run 3, `20261205-handrecover3-3e47e62`:** box 64266538, RTX PRO 6000 WS, Czechia, offer 58647077, $1.539/h.
  - Command: `NOHARM="13 21 22 24 26 31 39 40 41 42 43 44 45" bash ops/jobs/handrecover.sh`.
  - The job adds a slow-host check: 0.29 / 0.17 s here.
  - Created 16:35; job 16:38–17:07:
    - 13 no-harm eps at 78–136 s each;
    - ep 23 1,356 s;
    - video_fit, identity_fix and the reference (2 min).
  - rc 0; self-destroyed 17:08. **$0.92.**
- **Total $1.87** by credit difference (2.509 → 0.631). Estimate $1.2–1.7; two failed hosts cost $0.95.
- **HF store:**
  - `runs/20261205-handrecover-696629c/results/handrecover/ep{0,2,11}/`;
  - `runs/20261205-handrecover3-3e47e62/results/handrecover/ep*/` (poses, logs, `recover_log.json` with per-candidate
    poses) and `refs/perc2hgrec/ep23/`.
- **Scoring here (CPU):**
  - The two runs' outputs are merged into one `results/handrecover/` tree (symlinks).
  - `python scripts/score_n1e.py MERGED N1_RUN T3_PUBLIC SCANS score_n1e.json`, with N1_RUN =
    `runs/20261205-handguard-5f8209b` (off arm).
  - Post hoc: `n1e_posthoc_diam.py MERGED STEP3_RUN posthoc_diam.json` (STEP3_RUN = `runs/20261204-meshtrack2-3c18f06`)
    and `n1e_posthoc_segments.py NEW_POSES OFF_POSES T3_PUBLIC SCANS posthoc_segments.json`.
- Files here: `noharm_all.json` (per-episode comparison with step 3), `recover_log_ep23.json` (per-candidate records
  without poses), `ep23_*.json` (track guard, identity fix, video fit, qa_ref).
