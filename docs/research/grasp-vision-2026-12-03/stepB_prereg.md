# Pre-registration: a ground-truth-free detector of false object motion (step B; written 2026-12-05 about 07:29 UTC, before any mask exists)

Owner, 2026-12-05 about 07:10 UTC: "Okay go ahead with all". Step B: "detect stacked objects without mocap, so the
pressure map isn't fed false lifts".

**The case.**
- In episode 11 the beige cup is set into the blue cup.
- Our blue-cup track then rises 25–47 mm, while in mocap the blue cup never moves more than 1.3 mm.
- The pressure map computed 35 frames of a lift that never happened (`results/meshtrack-20261204-3c18f06/README.md`
  §4–5).

## Development on episode 11 only (done before this note; mocap read for diagnosis)
1. **Inter-object surface penetration** (literature: SporeAgent, Ren et al. 2017; `lit-paths-plausibility-masks.md`
   §2): the share of one object's surface points more than 2 mm inside the other.
   - **Rejected on development:** a true stack penetrates as much as the false lift.
   - Our meshes at the true relative poses: 0.05–0.16 inside during the true stack (frames 66–132). Even the public
     scans at the mocap poses read 0.24, so the meshes behave as filled volumes.
   - Our track during the false lift: 0.13–0.27. Not separable.
2. **The object moving relative to the hand holding it** (step 4's hand frame, and the palm centre):
   - **Rejected on development:** the correctly tracked beige cup drifts 35–48 mm from its holding hand.
   - The falsely lifted blue cup drifts 30–44 mm.
   - Hold assignment is itself confused by the false lift: the right hand "holds" the raised blue cup with little
     drift.
3. **Kept: visual evidence.**
   - The SAM2 mask of the blue cup (step C, `stepC_prereg.md`) should stay where the cup really is, while our raised
     render moves up.
   - So the per-frame IoU between the rendered silhouette and the mask should drop.
   - The threshold is set on episode 11 and tested on the other episodes below.

## Detector (no ground truth)
- Track: the production track (v2 arm of step 3; for the step-1 pressure-map holds, the G1 tracks that step 1 used).
- Per frame k and object o: IoU_k from `scripts/masked_fit.py` (step 1: every frame); the ratio
  r_k = IoU_k / median over the track's frames of IoU.
- A ratio rather than raw IoU, because objects differ in how well SAM2 and our mesh agree. The rack is a wire shape.
- **Flag** frame k of o if r_k < τ.
- **τ is chosen on episode 11 only** (both cups, v2 track), from the grid 0.50, 0.55, …, 0.95, as the value that
  maximises TPR − FPR for bad frames. Ties go to the smaller τ.
- **Bad frame** (ground-truth side, `path_metrics.py`): ADD-S or centroid error > 20 mm.

## Test (every other step-3 episode: 19 episodes, v2 tracks; mocap read only for scoring)
- Frames of every v2 track that is tracked by the ADD-S label, so identity failures such as episode 23's boards are
  out.
- **INVALID** if fewer than 20 bad frames, or if a frame's object has an invalid mask under step C's validity rule.
  Such frames are dropped; the test is INVALID if that removes more than 25 % of bad frames.
- **H-fl1:** frame-level AUROC of (1 − r_k) for bad frames ≥ **0.80**.
- **H-fl2:** with episode 11's τ, both must hold:
  - recall of bad frames ≥ **0.50**;
  - share of good frames flagged ≤ **0.10**.

## Reported without a verdict
- Applied to the pressure map, dropping flagged frames from the lifted frames:
  - step 1's fresh split, on the G1 tracks: H-pm agreement and ρ before and after;
  - step 2's episodes 0 and 11: whether the blue cup's false-lift frames are removed.
- Episode 11 itself (development), with its τ and TPR / FPR.

## Known limits
- Most bad frames outside episode 11 are short glitches of 1–15 frames. The test is mainly about whether visual drops
  coincide with them.
- Hands lower the IoU in held frames, so false flags may cluster in holds. The FPR is also reported on lifted frames
  only.
- A swap that SAM2 also makes (same-looking objects) cannot be caught.
