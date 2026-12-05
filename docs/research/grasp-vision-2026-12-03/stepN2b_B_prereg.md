# Pre-registration: occlusion-aware second tracking pass, `MASK_OTHERS` (N2b fix B; written 2026-12-05 about 19:50 UTC)

- **Owner, about 19:40 UTC:** "go ahead". This covers fix A on CPU, then fix B on GPU, within the $10 top-up.
- **Context:** fix A (`results/n2b-20261205/`) fixed the ep 11 blue cup. It failed its no-harm test on ep 18 and is not
  adopted.
- **Written before any GPU run of this code.**

## Evidence
- **The ep 11 blue-cup error is a vertical slide.** While the beige cup is lowered into it, the blue cup's tracker sees
  the beige cup's depth (`stepN2b_prereg.md`).
- **CPU ownership check** (`n2b/ownership_check.py`, ep 11, real depth; frames 60–136, every 4th):
  - Rule: depth-ordered ownership (below), with the blue cup at its frame-60 pose. That pose is a diagnostic assumption
    taken from mocap, which shows the cup does not move.
  - It removes most of the beige cup's measured pixels: at frame 80, 320 of 347 are dropped.
  - It keeps about half of the blue cup's own pixels: at frame 80, 251 of 465 are kept.
  - The plain mask that N1f uses (`stack_split.drop_map`) would drop nearly all of the blue cup's pixels (456 of 465),
    so depth ordering is required.
- **Literature:**
  - FoundationPose tracks objects independently, with no mutual-occlusion model. STORM (arXiv 2511.09771) and
    Point2Pose (arXiv 2604.10415) report its multi-object occlusion problems.
  - ICG (Stoiber et al., CVPR 2022, arXiv 2203.05334) handles occlusion by comparing measured depth with the depth its
    model expects.
  - Here, the expected depths of all objects decide which object owns each pixel.

## Change (`pipeline/perc2.py`, env `MASK_OTHERS=1`, default off; mock-tested in `n2b/mock_mask.py`)
- **Second pass:** after the first tracking pass, before `HAND_RECOVER`, each object is re-tracked from its first-pass
  frame-0 pose.
- **Pixel ownership** at 1/4 resolution, from z-buffers of 100k surface samples per object:
  - A pixel is dropped for object n if another object, at its first-pass pose, renders there nearer than n by more than
    5 mm. n renders at its own previous second-pass pose.
  - A pixel is also dropped if only another object renders there.
  - A pixel is kept when the measured depth lies at least 2 cm in front of that other object.
- **Fallback:** an implausible second-pass pose (table test) is replaced by the first-pass pose if that is plausible.
  Otherwise the last plausible world pose is held.
- **Run:** `ops/jobs/n2b_mask.sh`.
  - Configuration: N1f's (`HAND_GUARD`, `HAND_RECOVER=1`, `REC_CONTINUE=1`, `REC_BACK=6`, `FP_SEED=0`; no-hands
    episodes `FP_SEED=0` alone) plus `MASK_OTHERS=1`.
  - Episodes: the 13 public episodes with more than one object. The pass skips single-object episodes.
  - Ep 23 also gets `identity_fix`, as in N1f.
- **Base:** the stored N1f outputs, same configuration and seed (`runs/20261205-n1f-54eb9c4`). For ep 18, step 3 v2
  (no hands; its meshes are small, so `FP_SEED` does not change them).

## Hypotheses (path metric, `path_metrics.py`; scored by `scripts/score_n2b_B.py` on CPU, mocap read after the run)
- **H-B1 (development, ep 11):**
  - the blue cup becomes tracked (ADD-S median ≤ 20 mm and centroid > 20 mm in ≤ 10 % of frames);
  - the beige cup stays tracked with its ADD-S median within 1.0 mm of the base.
- **H-B2 (no harm; the 12 other episodes, 24 objects, including ep 23's boards):**
  - no object goes from tracked to untracked;
  - no object's ADD-S median gets more than 1.0 mm worse;
  - the mean of the 24 ADD-S medians gets no more than 0.2 mm worse.
  - Falsified by any violation.
- **Descriptive:** runtime of the second pass, mean dropped fraction, fallbacks and holds per object, and per-segment
  errors on ep 11 (frames 0–59, 60–104, 105–136).
- **If H-B1 and H-B2 are not falsified:** a held-out, GT-free eval check follows as a separate batch. It uses the N1g
  configuration plus `MASK_OTHERS=1`, with video_fit on changed frames, under its own pre-registration.

## Cost
- About 50–60 min on one RTX PRO 6000 at about $1.0–1.4/h, so **about $1.0–1.4**. Ep 23's recovery alone takes about
  25 min in stream A; 12 episodes run in stream B.
- Within the owner's $10: credit was $9.41 at 19:28, and N1g (about $1.3) is running.
