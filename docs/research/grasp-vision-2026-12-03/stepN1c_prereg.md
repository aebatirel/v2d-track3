# Pre-registration: depth-ordered mask split for the carried board, CPU check on ep 23 (N1c; written 2026-12-05 about 13:48 UTC)

Context: `results/n1b-20261205/README.md`.
- From frame 158 board 2 is carried over board 1 and stacked on it.
- No detector proposal holds board 2 without board 1.
- Registration in the merged proposal lands on board 1.

Owner, 13:11 UTC: "Do whats neccesary". This check is CPU only ($0). Nothing is rented.

**Written before the depth frames were downloaded.** Already seen:
- the N1b dump;
- `n1b_posthoc.json`: per proposal, the share of each true board's projected surface samples inside it. That share
  counts hidden samples too, so it is not the pixel measure used below.

## Background (literature, focused)
- Multi-object model-based trackers handle mutual occlusion by rendering all tracked objects into one depth buffer and
  ignoring the pixels another object explains:
  - RBOT: Tjaden et al., TPAMI 2019, region-based multiple-object tracking;
  - ICG: Stoiber et al., CVPR 2022, an RGB-D multi-body tracker with occlusion handling;
  - the joint multi-object energy of Schmaltz et al., DAGM 2007.
- FoundationPose pipelines take masks from SAM2 / XMem and re-initialise on loss: GearTrack / SuperPose
  (arXiv 2409.19986), STORM (arXiv 2511.09771), RGBTrack. None reports stacked objects.
- perc2 instead registers each object on its own detector proposal and does no occlusion reasoning between objects.
- **[H]** Removing the pixels that the well-tracked board 1 explains will give a board-2-only mask during the carry.

## Split rule (GT-free; inference outputs only)
- **Lost object:** raw `wooden_piece_1`, the track the hand guard flagged. **Other object:** raw `wooden_piece_2`.
  - Its tracked pose in the N1b grip arm, from `poses_as_tracked.npz`, with the library_v2 tracking mesh.
  - It is board 1, tracked to 3.5 mm (read only to describe it, not to choose anything).
- **Rendering:** render the other object's depth Z1 at mask resolution (1/4: 250 × 400). Splat 100k surface samples
  with a z-buffer, perc2's rectified KR scaled by 1/4. Grow the silhouette by 1 pixel (nearest depth).
- **Measured depth D:** perc2's FoundationStereo cache `depths_fs0.5.npy` (1000 × 1600), sampled at [::4, ::4] as the
  masks are.
- **Split:** for each of raw wp1's dumped proposals, keep pixel p if p is outside the other object's silhouette, or if
  D(p) < Z1(p) − 2 cm (p lies in front of board 1). Drop the other pixels of the silhouette, including those with
  invalid depth.

## Truth (diagnostic, after the split; mocap)
- Splat 100k mocap-mesh surface samples of each true board at its true pose, under the common alignment W of
  `score_n1b.py`, into one z-buffer at 1/4 resolution.
- vis2 = pixels where board 2 is in front; vis1 = pixels where board 1 is in front. The hand is not modelled; its
  pixels count as board 2 where it covers it.
- For a mask m:
  - recall2 = |m ∩ vis2| / |vis2|;
  - contam1 = |m ∩ vis1| / |m|.
- "Isolates board 2" means recall2 ≥ 0.6 and contam1 ≤ 0.2.

## Hypotheses and measures
- **Frames:** the 27 dumped frames 161–239 (the carry over board 1). Frames 149–155 serve as the no-overlap check.
- **H-split (existence):** in ≥ 19 of the 27 frames (70 %), at least one split proposal isolates board 2. If fewer,
  the split cannot hand registration a board-2-only mask, and the GPU follow-up is not proposed.
- **Reference:** the same count for the unsplit proposals. From the N1b post-hoc it should be near 0.
- **Descriptive:**
  - **GT-free choice:** among split proposals that lost ≥ 10 % of their pixels, the one with the largest remaining
    area. Count the frames where it isolates board 2.
  - **No harm at 149–155:** the share of vis2 pixels that the split removes from the proposal covering board 2 best
    (expected < 10 %; board 1 is 16–21 cm away there).
  - **Sanity:** the median D − Z1 over pixels in vis1 and in the rendered silhouette (expected about 0 if the track
    and the depth agree).
- **If H-split holds,** the next step is a GPU run. It registers board 2 on the split masks in frames 158–245 and
  scores them as Q1 did. That run needs a cost estimate and the owner's go-ahead.
