# Articulated hand fit on the fresh public split (2026-12-04, pre-registered)

Test fixed in `../../fit_prereg.md` (commit 4faaf70), before any fresh-split run.
- Fit: `scripts/hand_fit.py`. Scorer: `scripts/score_fit.py`. Both are byte-identical to 4faaf70.
- Frozen setting: `{"w2d": 4.0, "tcap_mm": 30}`, chosen on dev episodes 18 / 24 / 39 by the rule logged at 20:33 UTC.
- Owner, 2026-12-04: the challenge is over; the aim is a better pipeline.

## Inputs and cost

**References:** GPU run `20261204-refsfresh-4b37922`, box 64131240, RTX 4090 NL at $0.482/h.
- mkref, variant perc2mc, for public episodes 0, 11, 13, 22, 23, 26 and 40–45. Built from the tracks and MediaPipe hands
  of `20261025-g1-022fece`; nothing was perceived again.
- 12 / 12 built. `qa_ref` was clean for 11 of them. Episode 42 has one flag ("right wrist step 11.3 cm > 10") and is
  kept, as the pre-registration requires.
- The input stage needed three hand fixes on the box. The store's `hf download --include` stalled, and single
  connections ran at 13–117 KB/s. The fixes are `scripts/box/fastpull*_refsfresh.sh`, and every depth file was
  sha256-checked.
- **Cost: $0.77 measured** (Vast credit $8.566 → $7.796). The box destroyed itself at 21:24 UTC.

**Other inputs:**
- WiLoR / HACO: `20261204-gcpP1mano2-717e879`.
- Scoring: CPU here, 21:11–21:30 UTC (19 min), run per episode as references arrived (`scripts/fresh_run.sh`), then pooled with
  the scorer's own `summarise()` / `verdict()` (`scripts/merge_fresh.py`).

## Pre-registered result (12 episodes, 33 holds, 22 registered, 1340 lifted frames)

| measure | translation-only T | articulated fit A | MediaPipe contacts |
|---|---|---|---|
| (a) LP feasibility, prox10, all lifted frames | 0.916 | **0.946** (+0.030) | 0.733 |
| (b) plausible grasp on the true surface (registered holds, 2328 frames) | 0.565 | **0.872** (+0.307) | — |
| of which: thumb + finger opposition within 10 mm | 0.814 | 0.931 | — |
| of which: penetration > 10 mm into the true object | 0.281 | 0.060 | — |
| (c) image error to MediaPipe keypoints, median over holds | 51.9 px | **18.5 px** | — |

**H-fit: FALSIFIED on (a).** The physics gain is +0.030, below the +0.05 fixed in advance. (b) and (c) pass by wide
margins.

**H-prox: NOT FALSIFIED.** Proximity contacts on the fitted hand are LP-feasible in 0.946 of lifted frames, against
0.733 for our MediaPipe contacts.

Secondary (no verdict):

| | T | A | MediaPipe |
|---|---|---|---|
| thumb share, hold median (prox10) | 0.922 | 0.994 | 0.603 |
| prox10 vertices within 10 mm of the true surface | 0.811 | 0.789 | — |
| gate10: feasibility / within 10 mm / thumb | 0.906 / 0.854 / 0.839 | 0.924 / 0.826 / 0.981 | — |

## Reading (after the verdict; changes nothing)

1. **The fit fixes the hand–object geometry.**
   - Translation-only hands sink more than 10 mm into the true object in 28 % of frames; the fit in 6 %.
   - Thumb–finger opposition on the true surface rises from 0.81 to 0.93.
   - The fitted hand agrees with the image 3 times better (52 → 18 px).
   - All of this holds on episodes that played no part in building the fit.
2. **Little physics headroom against translation-only on these objects.**
   - The white pot gives 856 of the 1340 lifted frames, and translation-only is already feasible in 0.95 of them.
   - Overall the fit made 53 lifted frames feasible that were not, and lost 13.
   - On dev, translation-only was 0.774 and the fit 0.935. The +0.05 margin was met there, not here.
3. **The MANO hand's proximity contacts beat MediaPipe's contacts on the physics, with or without the fit:** T 0.916,
   A 0.946, MediaPipe 0.733. This is the second split where that holds (step 1 test: prox10 0.880 vs 0.750). The
   exception is the water pitcher (episode 22): MediaPipe is feasible in 53 of 57 frames, T in 7, A in 11. The
   fitted hand's contacts do not support the pitcher.
4. **Object tracking fails on 4 of the 12 fresh episodes:** 0, 11, 13 and 23, with registration residuals of 58–284 mm
   (11 of 33 holds).
   - Those holds are out of (b) but in (a), whose contacts are made on our wrong surface.
   - One fit is clearly wrong there: the 16-frame lid hold of episode 0 ends 164 px from the keypoints. Its lid track
     is 177 mm off.
   - For the pipeline, object tracking on these episodes is a bigger problem than the hand.
5. **Frames without stereo depth:** the fit moved the hand > 50 mm in up to 29 % of a hold's frames (episode 22
   pitcher; 42 and 43 pots). It is the intended correction of monocular depth, and it is unchecked.

## What it means for the pipeline

- **Use the fitted MANO hand for contacts, not MediaPipe's contact slots.** This is H-prox, now on two splits, plus the
  geometry gains above.
  - The pitcher handle is the known exception to check first.
  - Grounded by: physics, the true object surface, the image. **Not** by any hand ground truth (Track 3 has none).
- **The next test is downstream:** does a reference built from fitted-hand contacts give a better robot reference?
  Check `qa_ref` and `contact_retarget` statistics on these 12 episodes first, then simulation, before any training
  spend.
- **Object tracking** failed on 4 of 12 fresh episodes. Any contact method inherits that.

## Files

- `fit_fresh_summary.json`: pooled summary, verdict, per-hold records.
- `dev_summary.json`: the four dev settings, summaries and per-hold records.
- `logs/`: per-episode scorer logs and input lists.
- Per-frame records (LP rows) and per-episode outputs: HF store `runs/cpu-20261204-fit-fresh-4faaf70/`.
- No MANO vertices are stored anywhere in git.

## Reproduce

```bash
PY=python BOX=WILOR_HACO_DIR GT=T3_PUBLIC MESHES=MESH_ROOT \
  bash docs/research/grasp-vision-2026-12-03/scripts/fresh_run.sh WORKDIR 0 11 13 22 23 26 40 41 42 43 44 45
python docs/research/grasp-vision-2026-12-03/scripts/merge_fresh.py fit_fresh_summary.json WORKDIR/fit_fresh_ep*.json
```

## Correction (2026-12-04 21:47 UTC, after the verdict)

Item 4 of the reading is wrong in part. A check with the mesh frame factored out (`../trackdiag-20261204/README.md`)
shows that **3 episodes failed, not 4**: episode 0's lid, both cups of episode 11, and the boards of episode 23. That
is 8 holds, not 11.
- The **episode 0 pot** was tracked correctly. The scorer's single shared world alignment was dragged off by the wrong
  lid track.
- The **episode 13 cup** was tracked correctly too. Its track is turned 117° about the cup's own axis.

Those 3 holds left only the (b) pool. (a), and with it both verdicts, is unchanged. Where frame 0 is right, the path
error is 2.6–4.5 mm median.
