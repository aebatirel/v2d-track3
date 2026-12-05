# Step C result: a masked fit-to-video score (2026-12-05)

Pre-registration: `../../stepC_prereg.md` (written about 07:22 UTC, before any mask existed). Owner, about 07:10 UTC:
"Okay go ahead with all".

## Verdicts

| Hypothesis | Pre-registered test | Measured | Verdict |
|---|---|---|---|
| H-mask1 | masked score prefers v2 over v5mix for the blue cup in **both** ep 13 and ep 22 | ep 13: v2 0.736 vs v5mix 0.782; ep 22: v2 0.736 vs v5mix 0.766. Both masks valid. | **falsified** |
| H-mask2 | H-mt2's rule with masked_iou: hit rate ≥ 0.80 **and** ≥ 7 hits where the choice matters | 14 pairs (4 of 18 left out for invalid masks, 22 % ≤ 25 %). Hit rate 0.857, but only 5 hits where the choice matters (of 7). | **falsified** |
| H-mask3 | AUROC of (1 − masked_iou) for untracked tracks ≥ 0.90 (76 tracks, centroid-aware label) | 0.748; video_fit on the same tracks and label: 0.928 | **falsified** |

**In short:** the masked score does not beat step 3's unmasked fit-to-video score, either at choosing a mesh or at
flagging failures.

**Other rules under the same H-mask2 rule** (no verdict):

| Score, pairs | Hit rate | Hits where the choice matters |
|---|---|---|
| video_fit, same 14 pairs | 0.786 | 4 of 7 |
| masked × video_fit (combined) | 0.857 | 5 of 7 |
| masked_iou, v2 vs v5mix only | 0.857 | 0 of 2 (the two blue-cup pairs) |
| masked_iou, centroid-aware labels | 0.923 | 5 of 6 |

The only pair where the masked score does better than video_fit is the ep 31 rack. It picks v2 where video_fit picked
the box (obb).

## Descriptive
- **Spearman ρ, masked-score difference vs path-error difference (v5mix − v2), 18 pairs:** 0.026 (p 0.92).
  Step 3's unmasked score had −0.21. Neither tracks path error.
- **ρ, masked_iou vs path error, all 76 tracks:** −0.07.
- **Median masked_iou by arm:** v2 0.63, v5mix 0.56, obb 0.00. The box mesh is clearly rejected, as video_fit also
  did.

## Mask validity (ground-truth side, `check.json`)
21 of 33 (episode, object) masks are valid, meaning the median IoU with the mocap-pose render is ≥ 0.5.

| Valid (median IoU) | Invalid (median IoU) |
|---|---|
| blue cup ep 12, 13, 21, 22 (0.65–0.81); beige cup ep 11 (0.56) | blue cup ep 11 (0.36): the beige cup nests inside it from about frame 60 |
| water pitcher ep 21, 22 (0.86, 0.90) | pot lid ep 0, 2 (0.00): the lid box covers the whole pot area (Grounding DINO score 0.09–0.14) |
| dish rack ep 12, 13, 26, 27, 31 (0.59–0.77) | pot ep 0 (0.22) |
| pot ep 2, 26, 27, 41–45 (0.59–0.80) | sweeper and dust pan ep 18 (0.00): oversized dust-pan box (0.23) |
| dust pan ep 39, 40 (0.81) | sweeper ep 31 (0.00): box at the image edge (0.25) |
| | wooden pieces 1 and 2, ep 23 and 24 (0.00–0.21): boxes oversized or swapped |

- The library_v2 pot has a long handle (mesh 362 mm). The prompt box covers only the body, so SAM2 leaves the handle
  out. This caps the pot's IoU for every arm alike.

## Why it failed (post-hoc, not pre-registered)
- **The mask prompts cause most of the H-mask3 failure.** `posthoc_c.json`, `scripts/masked_posthoc.py`:
  - All 16 correctly tracked objects with masked_iou < 0.3 have an invalid mask: the ep 0 / 2 lid, ep 18, ep 24 and
    ep 31.
  - Restricted to the 49 tracks with a valid mask (6 untracked), AUROC is 0.81 for the masked score vs 0.94 for
    video_fit. The masked score is still worse.
- **Untracked tracks the masked score rates highly:**
  - the box mesh of the rack (ep 12: 0.61, 16 mm; ep 31: 0.55, 45 mm). The rack is a wire shape, and a box covers
    its silhouette;
  - v5mix's ep 13 blue cup (0.78, 12.6 mm);
  - ep 23 wooden piece 2 (invalid mask).
- **Blue cup, H-mask1** (`scripts/masked_depth_split.py`, `scripts/masked_area_split.py`):
  - The v5mix cup is narrower on one side than library_v2 (84 vs 95 mm). Its render spills less outside the mask in
    ep 13 and 22, and covers less of it in ep 12 and 21. The IoU differences are 0.03–0.08 either way.
  - Split of v5mix's extra centroid error into the camera's depth axis and the image plane (median, v5mix − v2):
    - ep 13: +3.1 mm depth, +3.2 mm image plane;
    - ep 22: +4.6 mm depth, +2.7 mm image plane.
  - About half of the extra error is along the line of sight, which a single silhouette barely sees. The image-plane
    part, about 3 mm (≈ 4 px here), is within the IoU noise from hand occlusion and mask edges: 2000–3000 px of the
    render fall outside the mask, out of about 14 000.
  - [H] A single-view silhouette cannot rank two meshes whose tracks differ by a few millimetres, mostly in depth.
    The test that would falsify this: the same score with masks from a second view with a clearly different line of
    sight. This rig has none: cameras a, b and c are all head-mounted and look the same way.

## What this means for the pipeline
- Keep video_fit (step 3) as the gross-failure flag; the masked score adds nothing there.
- For choosing between two good meshes, neither image score works; the path error needs ground truth or a depth-aware
  check. The step 3 decision stands: library_v2.
- The masks are still useful where they are valid. Step B uses their per-frame IoU to look for false lifts, where the
  error is centimetres, not millimetres.
- If masks are used again, the frame-0 prompt needs fixing first:
  - prompt with the tracked object's render box instead of text, which needs no ground truth;
  - or re-prompt when the mask area jumps.

## Run record
- **GPU:** box 64208202, RTX 5090 (California, $0.646/h), run `20261205-maskvid2-b960688`, commit b960688,
  `bash ops/jobs/maskvid.sh`.
  - About 08:02–08:13 UTC; the env restored in 95 s; 20 episodes at 14–39 s each, all rc=0; self-destroyed.
  - Masks: HF store `runs/20261205-maskvid2-b960688/results/masks/ep*/` (73 MB).
  - An earlier box, 64203730, hung at the Docker pull for 36 min and was destroyed for $0.009.
- **Cost:** $0.34 by credit difference (4.352 → 4.011), against about $0.13 of GPU time. The rest is probably the
  offer's bandwidth charge (estimate). Total about $0.35, under the "$1–2" stated.
- **CPU here** (scorers committed in 9881dad before any mask existed; run 08:23–09:17 UTC):
  - `masked_fit.py tracks_c.json MASKS CALIB masked_c.json 3`: the 36 step-3 track files (v2 20, v5mix 11, obb 5);
  - `mask_check.py MASKS <v2 tracks> GT SCANS meshes/library_v2 CALIB check.json 3`;
  - `score_masked.py masked_c.json ../meshtrack-20261204-3c18f06/score.json ../pathcheck-20261205/paths.json
    check.json score_c.json`.
- **Files:** `masked_c.json` (per object: masked_iou, p10, frames, per-frame IoU), `check.json`, `score_c.json`,
  `posthoc_c.json`.
