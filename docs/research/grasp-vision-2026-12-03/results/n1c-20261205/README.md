# N1c: depth-ordered mask split for the carried board, CPU check on ep 23 (2026-12-05, $0)

- Pre-registration: `../../stepN1c_prereg.md`, commit 66381cf, written before the depth frames were downloaded.
- Code: `scripts/n1c_split.py`. The split uses only inference outputs: the tracked raw `wooden_piece_2`, its library_v2
  mesh, perc2's KR and the FoundationStereo depth cache. Scoring reads mocap afterwards.
- Inputs:
  - the N1b dump (`runs/20261205-handguard23b-b44538e/`);
  - perc2's depth cache `cache/depth/public/ep23/depths_fs0.5.npy`, 34 frames fetched by HTTP range request and
    sampled at [::4, ::4].

## Pre-registered result (`n1c_split.json`)

| | Result |
|---|---|
| H-split: a split proposal isolates board 2 (recall2 ≥ 0.6, contam1 ≤ 0.2) in ≥ 19 of the 27 carry frames | 27 of 27: **not falsified** |
| Reference: the same with the unsplit proposals | **25 of 27** |
| GT-free choice (the largest split proposal that lost ≥ 10 %) isolates board 2 | 21 of 27 |
| No harm at 149–155: share of board 2's visible pixels the split removes | 0.0–0.4 % |
| Sanity: median measured − rendered depth on board 1 | +4 mm |

- **The test passes, but it does not discriminate.** The unsplit proposals already pass it in 25 of 27 frames.
- In pixels, board 1 makes up only 14–23 % of the "merged" proposals of the N1b post-hoc, because board 2, carried in
  front, hides most of board 1.
- The N1b post-hoc counted projected surface samples, hidden ones included. That made the proposals look fully
  merged; the pixel measure shows they are mostly board 2.
- The split removes that share: board 1 falls to 0–3 % of the pixels of every merged proposal. The proposal covering
  board 2 best keeps 69–95 % of board 2's visible pixels.
- **So the premise of N1c, that the mask is what sends registration to board 1, does not hold. See below.**

## Post hoc: FoundationPose uses the mask only for the initial translation (`n1c_init_posthoc.json`)
- **FoundationPose's `register`** (estimater.py, NVlabs/FoundationPose main, read 13:50 UTC) uses `ob_mask` in two
  places:
  - the initial translation: the mask's bounding-box centre, back-projected at the median depth inside the mask;
  - a gate of ≥ 4 valid pixels.
- The refiner and the scorer receive the full-frame RGB and depth (after erosion and bilateral filtering). perc2 passes
  the full depth.
- **For the 24 merged proposals of the carry** (the split removes 10–50 % of their pixels), the initial translation,
  as FoundationPose computes it, is:
  - unsplit: median 34 mm from board 2's true centroid, 95 mm from board 1's. It is nearer board 2 in 21 of 24;
  - split: 28 mm and 107 mm.
- **The registered pose that comes out:** median 106 mm from board 2 and 10 mm from board 1. It is nearer board 2 in
  0 of 24.
- **So registration starts near the carried board, and refinement moves it onto the board below.** The mask is not
  the cause, and a mask-only split cannot fix it.

## What this means
- **Drop the depth-ordered mask split as a mask-only change.** It barely moves the initial translation (34 → 28 mm).
- **The open problem is FoundationPose's refinement seeing the whole frame.** Next to a hand-occluded board held at an
  angle, a fully visible flat board lies in the refiner's crop. The refiner settles on that board in every carry frame
  here.
- **[H] Masked-depth registration.** Zero the depth outside the split mask before `register`, so the refiner and the
  scorer cannot see board 1's geometry. Board 1 still shows in the gray image.
  - Falsification (GPU): register the dumped proposals of the 27 carry frames from their split masks, with masked
    depth. The hypothesis fails if fewer than half of these frames get a candidate within 20 mm of board 2.
  - Known risk: masked depth makes the board's edges look like depth discontinuities. FoundationPose was trained on
    full-frame depth.
  - Its use in perc2 would also need the acceptance fixes listed in `../n1b-20261205/README.md` (all proposals at the
    trigger, dense re-detection after it, an end to the hand-lost state).
- **Cost of the GPU check:** one RTX PRO 6000 box for about 15–20 min, about $0.35–0.45. It is not rented: it waits for
  the owner's go-ahead.

## Run record
- CPU here, 13:48–13:52 UTC, $0.
- Depth frames fetched 13:48, 34 frames.
- Commands (the scratch paths stand for the downloaded N1 / N1b run directories and the T3 data):
  - `python scripts/n1c_split.py N1_RUN N1B_RUN DATA_ROOT meshes/library_v2 depth_q.npz n1c_split.json`;
  - `python scripts/n1c_split.py --posthoc-init N1_RUN N1B_RUN DATA_ROOT meshes/library_v2 depth_q.npz
    n1c_init_posthoc.json`.
- The full per-proposal rows are in the HF store: `runs/20261205-handguard23b-b44538e/posthoc/n1c_*_full.json`.
