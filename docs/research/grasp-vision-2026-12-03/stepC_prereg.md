# Pre-registration: a masked fit-to-video score (step C; written 2026-12-05 about 07:45 UTC, before any mask exists)

Owner, 2026-12-05 about 07:10 UTC: "Okay go ahead with all". That covers the GPU run stated at "about $1–2" for this
step.

**Motivation.** Step 3's fit-to-video score (`scripts/video_fit.py`) has no object mask.
- It rejected the box mesh but could not choose between two plausible meshes.
- In the only two pairs where the v2 / v5mix choice mattered (blue cup, episodes 13 and 22), it preferred v5mix, the
  worse mesh (`results/meshtrack-20261204-3c18f06/README.md`).
- The masked score below also penalises a mesh smaller than the object, and object pixels it fails to cover.

## Run
- **Box:** `ops/jobs/maskvid.sh` on one sm_120 GPU (RTX 5090 or RTX PRO 6000), self-destroying.
  - `scripts/mask_video.py` runs on the 20 public episodes of step 3.
  - Object names → Grounding DINO frame-0 box per object on the colour camera a. When several objects compete for a
    box, the combination with the highest summed score and pairwise IoU < 0.5 wins.
  - Then SAM2.1-L video propagation at half resolution (1014 × 760). No re-prompting.
  - No track, mesh or ground truth is used: the masks are the same for every arm.
- **CPU here:** `scripts/masked_fit.py` scores the 45 step-3 tracks (store `runs/20261204-meshtrack2-3c18f06/`) with
  their own arm's meshes, every 3rd frame:
  - all objects of a track are rendered jointly into camera a;
  - the visible silhouette is closed with a 5 × 5 kernel;
  - frame IoU with the SAM2 mask; the object score `masked_iou` is the median over frames.
  - The renderer was checked with stand-in masks made from the v2 track itself: v2 scores 1.0, v5mix 0.66–0.83, obb
    0.0–0.48 (episode 12).

## Mask validity (ground-truth side, after scoring; not used by the score)
- `scripts/mask_check.py` builds a mocap-derived silhouette per frame:
  - the mocap pose, brought into our camera with the v2 track's W and X (`path_metrics.py`) and our own camera
    trajectory;
  - rendered with the same renderer and the library_v2 mesh.
- An (episode, object) **mask is valid** if the median IoU between the SAM2 mask and this silhouette is ≥ 0.5.
- Pairs with an invalid mask are left out of H-mask1 and H-mask2 and counted.
- **INVALID:** more than 25 % of H-mask2's pairs left out, or fewer than 10 pairs left.

## Hypotheses
**H-mask1:** the masked score prefers v2 over v5mix for the blue cup in **both** episode 13 and episode 22.
- Falsified if either pair has masked_iou(v2) ≤ masked_iou(v5mix).
- Only two pairs: an existence check, not a rate.

**H-mask2:** H-mt2's rule (`score_meshtrack.py`) with masked_iou in place of video_fit, over the same pairs, labels
and tolerance as the pre-registered H-mt2 (ADD-S label, 18 pairs). It holds if both:
- the hit rate is ≥ 0.80;
- in the pairs where the choice matters (not every candidate within tolerance), it has at least as many hits as
  video_fit had: 7 of 10.

Also reported, without a verdict, with step A's centroid-aware labels and for v2 vs v5mix only.

**H-mask3:** as a failure flag over the 76 step-3 tracks in `score.json` (v5mix reuse copies included, as before),
the AUROC of (1 − masked_iou) for untracked tracks is **≥ 0.90**. Untracked uses step A's centroid-aware label.
- video_fit's AUROC on the same tracks and label, computed before any mask existed: 0.928 (ADD-S label: 0.965).

## Reported without a verdict
- The combined score masked_iou × video_fit under the H-mask2 rule.
- Spearman ρ between the masked-score difference and the path-error difference (v5mix − v2) on the 18 pairs of the
  v5 objects; step 3's unmasked score had ρ −0.21.
- ρ between masked_iou and path error over all tracks.
- Mask validity per (episode, object), and run time and cost.

## Known limits
- A hand in front of the object lowers the IoU for every arm alike: noise, not bias between arms (literature note
  `lit-paths-plausibility-masks.md` §3).
- Identity: objects with the same text prompt (wooden pieces 1 and 2) can get swapped masks. The validity check
  catches this, and the boards are not in H-mask1 or H-mask2.
- The masks are propagated from frame 0 only, so they can drift; the validity check measures this.
- The mocap-derived silhouette in the validity check carries our camera trajectory's error.
- One run, small n: H-mask1 has 2 pairs and H-mask2 has 18.
