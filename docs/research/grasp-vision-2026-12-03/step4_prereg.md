# Pre-registration: hand–object locking during holds (step 4; 2026-12-04 about 22:23 UTC, before any fresh-split run)

**Hypothesis, as written in `tracking-physics-ideas.md` D before any data:**
> **[H-lock]** In a stable hold the object pose equals the hand pose times a constant grip transform. Fusing the two
> tracks over the hold (a robust average of the grip transform, then a joint smoother) lowers the object's p90 path
> error in holds by ≥ 20 %, without raising the median.

**Method:** `scripts/hand_lock.py`, whose docstring holds the exact definitions.
- Hand frame from our MediaPipe stereo joints: wrist, index / middle / pinky MCP; frames measured with depth only.
- Robust grip per hold. FUSE = inverse-variance blend of the object track and the hand-locked pose. The variances are
  the high-frequency residuals of each centroid path.
- Arms: LOCK (hand only), SMOOTH (object track smoothed, the "only smoothing" control) and FUSE+SMOOTH.
- Path error per frame is ADD-S after one alignment W and body offset X, fitted on the **unfused** track and held for
  every arm. Evaluated on held frames of tracked objects (own-name path error ≤ 20 mm).

**Split:**
- **Development:** episodes 18, 24 and 39 (`mano/inputs.json` inputs).
- **Test:** the 12 fresh public episodes 0, 11, 13, 22, 23, 26, 40–45, with the step 1 inputs (G1 tracks and hands,
  references `20261204-refsfresh-4b37922`).

**Verdicts (`verdict()`):**
- **H-lock not falsified only if** FUSE lowers the pooled p90 by ≥ 20 % **and** raises the median by ≤ 0.2 mm. The
  0.2 mm tolerance for "not raising" is written now.
- **H-lock-b (stricter, written now):** FUSE+SMOOTH has a p90 at least 0.5 mm below SMOOTH alone. This tests whether
  the hand adds anything beyond smoothing.
- **INVALID** with fewer than 200 held frames on tracked objects.

**Dev result, known before this note (so the test is a confirmation, not a discovery):** 5 holds, 687 frames.

| arm | median (mm) | p90 (mm) |
|---|---|---|
| original track | 3.59 | 6.53 |
| FUSE | 4.77 | 8.49 (+30 %) |
| LOCK | 11.89 | 68.5 |
| SMOOTH | 3.54 | 6.27 (−4 %) |

- The grip transform wanders by a median 24 mm within a hold. Hand-frame noise is 2.9 mm against the object's 1.6 mm,
  and the hand weight is 0.23.
- So on dev H-lock and H-lock-b are both falsified. The likely cause is low-frequency error in the MediaPipe palm
  frame, which the high-frequency weight does not see.
- No change is made after seeing dev: the rule is run on the test split as written.

**Known limits:**
- No episode here loses its object mid-hold, which is the case where locking should help most.
- The hand frame comes from MediaPipe, not from the fitted MANO hand. The fitted hand is pulled to our object, which
  would make the test circular.
