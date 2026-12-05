# Pre-registration: the articulated hand fit on the fresh public split (2026-12-04)

Written and committed before any hand fit or score runs on the fresh split. Nothing below may change after the first
fresh-split run without a dated note here and in `docs/work-log.md`.

## What is tested

`scripts/hand_fit.py` (components.md §5, rank 1): an articulated fit of the WiLoR MANO hand to:
- MediaPipe's 2-D keypoints of cam_a;
- our stereo joints;
- our tracked object scan (no penetration, contact pull);
- smoothness on the object during a hold.

It is compared with the translation-only placement of step 1 (stereo wrist offset, then a translation of up to 30 mm
driven by HACO's mask), exactly as `scripts/score_gate.py`.

- Built and tuned only on dev episodes 18, 24 and 39 (work log 2026-12-04, 20:15–20:45 UTC).
- Dev variants tried: v0 defaults, v1 `w2d` 4, v2 v1 + `tcap_mm` 30, v3 v2 + `w3d` 1.0.
- **Frozen setting: `{"w2d": 4.0, "tcap_mm": 30}` (v2) on top of `DEFAULTS` in `hand_fit.py` at this commit**, chosen
  by the rule logged at 20:33 UTC before the v2 / v3 results.
  - v2 and v3 both stay within 0.02 of v1 on feasibility and plausible share.
  - v2 has the higher plausible share: 0.946 against 0.933 for v3.
- The scorer `scripts/score_fit.py` runs with `--cfg` set to exactly this setting.

## Split

Fresh public episodes 0, 11, 13, 22, 23, 26, 40, 41, 42, 43, 44 and 45. None of them was used to form or tune the fit.
- References: run `20261204-refsfresh-4b37922`, variant perc2mc (mkref `--wrist_cost 3.0`, library_v2 assets).
- Object / camera tracks and MediaPipe stereo hands: run `20261025-g1-022fece` (perc2m), as reused by that run.
- WiLoR / HACO: run `20261204-gcpP1mano2-717e879`.
- Every hold of ≥ 15 frames on any object counts, as in step 1.
- An episode whose reference failed to build is left out and named in the results.

## Definitions

As in the `score_fit.py` docstring:
- T = translation-only, A = articulated fit;
- prox10_P = every vertex of placement P within 10 mm of our perceived surface;
- MP = our reference's MediaPipe contact slots;
- registered hold = registration residual ≤ 20 mm.

Ground truth (mocap object poses) is read only by the scorer, after inference.

## Hypotheses and verdicts (`verdict()` in `score_fit.py`)

**H-fit: the articulated fit gives better contacts than translation-only.** Not falsified only if all three hold:
- (a) physics: LP feasibility of prox10_A minus that of prox10_T ≥ +0.05, pooled over the split's lifted frames;
- (b) grasp: the plausible share of A minus that of T ≥ +0.10, pooled over the matched frames of registered holds.
  A frame is plausible when a thumb-region vertex and a vertex of the four fingers' distal segments are within 10 mm
  of the mocap-posed scan, and no vertex is more than 10 mm inside it;
- (c) image guard: the median over holds of A's pixel error to MediaPipe's keypoints is at most 2 px above T's.

**H-prox: proximity contacts on the fitted hand beat our MediaPipe contacts on the physics** (components.md §5,
rank 3). Not falsified only if LP feasibility of prox10_A > that of MP.

**INVALID** (no verdict) if the split has fewer than 100 lifted frames or fewer than 3 registered holds.

## Dev numbers (episodes 18 / 24 / 39; 8 holds, 5 registered, 571 lifted frames)

| setting | feasibility prox10 A (T 0.774, MP 0.813) | plausible A (T 0.628) | thumb A (T 0.666, MP 0.298) | image px A (T 38.2) |
|---|---|---|---|---|
| v0 defaults | 0.926 | 0.890 | 0.894 | 24.1 |
| v1 `w2d` 4 | 0.925 | 0.934 | 0.979 | 15.4 |
| **v2 v1 + `tcap_mm` 30 (frozen)** | **0.935** | **0.946** | **0.971** | **15.5** |
| v3 v2 + `w3d` 1.0 | 0.939 | 0.933 | 0.946 | 15.4 |

On dev, every setting passes both H-fit and H-prox. The dev split shaped the fit, so this is not evidence.

**Fallback frames still move far.** Where our stereo hand has no depth, the start is WiLoR's monocular placement, and
the cap does not apply. There the fit moves the hand by more than 50 mm in 29 % of episode 39's second hold and 14 % of
episode 24's first hold. That is the intended correction of monocular depth (components.md rank 2), but it is
unchecked.

## Changed from the draft in components.md (before any fresh-split result)

The draft rule there was: within-10 mm placement of proximity contacts rises ≥ 0.10 over translation-only, and LP
feasibility rises.

The placement part is replaced by (b). The reason: prox10 vertices lie within 10 mm of our own surface by
construction, so their share within 10 mm of the true surface mostly measures our object tracking. On dev it was 0.82
for T and 0.84–0.85 for A, whatever the fit does. It is still reported, as a secondary number. Criterion (a) is kept,
with a margin of 0.05 so that noise cannot pass it.

## Reported without a verdict

- prox10 placement within 10 mm, and the thumb hold medians of prox10 T / A and MP;
- gate10 T / A;
- per hold: B fallback frames, fit translation, joint change, share of frames moved > 50 mm, run time;
- per episode: holds and lifted frames;
- the dev numbers next to the test numbers.

## Known limits, stated in advance

- **There is no hand ground truth in Track 3.** Every metric judges the hand through the object (true surface,
  physics) or through the 2-D evidence the fit itself uses (c).
  - (b) can be satisfied by pulling the hand onto our surface whenever our tracking is right.
  - (c) guards against pulling it away from the image.
  - A pose that matches both and is still wrong cannot be detected here.
- **Feasibility pools all lifted frames, including holds whose tracking failed.** On those, contacts are made on our
  wrong surface.

## Command

```bash
python docs/research/grasp-vision-2026-12-03/scripts/score_fit.py --box WILOR_HACO_DIR --split fresh.json \
  --gt T3_PUBLIC --meshes MESH_ROOT --out fit_fresh.json --cfg '{"w2d": 4.0, "tcap_mm": 30}'
```

`fresh.json` maps each episode to its reference parquet, `hands.npz` and `poses.npz`, as in step 1.
