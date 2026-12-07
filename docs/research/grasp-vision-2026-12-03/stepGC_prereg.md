# GC pre-registration: Feix grasp types from OUR fitted hand poses (2026-12-07, 12:37 UTC)

**Owner (2026-12-07):** "based on the hand pose estimations we have can you tro to classify them:
https://www.eng.yale.edu/grablab/pubs/Feix_THMS2016.pdf"
Frozen with `scripts/gc_classify.py` and `scripts/gc_score.py` before the classifier's output is compared with any
label. CPU, $0. Public episodes only; no ground truth is read.

## What is classified
- The 47 holds of GL (`results/gl-20261207/idmap.json`): 39 data B (E2E episodes), 8 dev.
- Input per hold: the fitted hand A of every matched frame of the hold. That is the MANO hand that the pressure map fits
  to WiLoR / HACO and the stereo depth, placed on OUR tracked mesh: 778 vertices, 21 joints, and each vertex's signed
  distance to OUR surface, all in OUR object frame.
  - It comes from a rerun of `pressure_map.py` with `--hand_dump` (commit 41dc3dd6), with the flags of the runs G2
    read: `--gt none --no-anchor`.
  - The dump changes no other output. Check: the rerun's per-frame records must match the original E2E and dev
    pressure-map files. Any mismatch is reported, and a mismatched hold is flagged.

## The rules (`scripts/gc_classify.py`)
These are Feix's own factors, read from the hand geometry (docstring for the details):
- **Contact parts:** palm (wrist and thumb-CMC vertices), thumb, and each finger (with proximal / distal segments).
  Contact = within 10 mm (as the pressure map), with at least 3 vertices.
- **Push direction per part:** the mean outward hand-surface normal. Two parts are **opposed** at ≥ 110° (October's
  rule).
- **Opposition type:**
  - palm: the palm and at least 2 digits opposed to it → power;
  - side: the thumb is opposed to the index only, on the index's radial side → intermediate;
  - pad: the thumb is opposed to at least 1 finger → precision, or power if the opposed fingers also touch with their
    proximal segments;
  - none → other.
- **Thumb:** functional, with Feix's own wording. Abducted if it opposes the palm or a finger outside side opposition;
  adducted otherwise.
  - Decided before scoring, after one unlabelled smoke-test hold (H13): the metacarpal-angle rule (35°) called that
    whole power wrap adducted (13–21°).
  - The angle is still reported, but not used.
- **Per hold:** the majority coarse class over its frames, and the majority 17-cell prototype within that class.
- **Cells the rules can output:** 3, 5, 7, 9, 12, 14, 16, 18, 22, 28, 31. The other cells (17, 19, 20, 21, 23, 25)
  cannot be produced.

## Reference
GL's blinded model labels (`results/gl-20261207/gl_score.json`):
- coarse4 per pass;
- the consensus where both passes agree (41 holds);
- Feix types, opposition and thumb.

These are model labels from images, not ground truth. The pass-to-pass κ was 0.80, which is a ceiling for agreement,
not a measure of accuracy.

## Hypotheses (`scripts/gc_score.py`)
Both tests use the classified holds whose two passes agree. Either verdict is INVALID if fewer than 20 such holds remain.
- **H-GC1:** κ between the classifier's coarse4 and the consensus coarse4 is ≥ 0.40 → not falsified; < 0.40 → falsified.
- **H-GC2:** the same test for power vs not power, also at κ ≥ 0.40.
- **Reference points (already measured, not tests):**
  - Hands23 vs consensus, κ 0.50 (GL);
  - majority class, κ 0;
  - the pressure map's palm share as power flag, AUROC 0.484 (H-G2c, falsified).

## Descriptive (no verdict)
- the confusion matrix;
- κ against each pass;
- bootstrap 95 % CIs;
- the clear-view subset;
- 17-cell agreement with each pass, against the pass-to-pass cell agreement on the same holds as the ceiling;
- opposition and thumb agreement where the passes agree;
- Hands23 against the classifier;
- the classifier's type distribution;
- contact threshold at 6 and 14 mm (classifier rerun with `--contact_mm`);
- coverage (holds with a hand dump).

## Disclosure
- The analyst has seen GL's aggregate label distribution (precision 19, power 16, intermediate 2, other 4) and the
  per-object summary. The analyst also saw the GL post-hoc result: palm contact presence AUROC 0.556 overall, 0.905
  on 10 clear holds.
- The rules come from Feix's definitions and October's opposition rule. No threshold was set from labels.
- Smoke-test outputs, with no label looked at: H07, H12, H13, H30, H43.

## What would change what we do
- **H-GC1 not falsified:** the fitted hand carries grasp type. Use the classifier's class and cell as the grasp-type
  seed (G4) and in the embodiment-neutral spec (G3), instead of the palm share.
- **H-GC1 falsified, H-GC2 not falsified:** keep only the power / not-power flag.
- **Both falsified:** the fitted hand's contacts do not carry grasp type at this accuracy. Grasp type would have to come
  from images (Hands23 or a VLM), or the fit must improve first. The test on true hands (HOGraspNet, when its access
  arrives) would then separate rule failure from fit failure.
