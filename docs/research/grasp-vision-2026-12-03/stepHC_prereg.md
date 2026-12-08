# Pre-registration: hand-consistency checks for object tracks (N1 / N2; written 2026-12-05 about 11:44 UTC)

Owner, about 11:30 UTC: "go ahead" with:
- (1) the misplaced ep 23 board 2;
- (2) the ep 11 stacking false lift.
Both are the remaining track errors of the end-to-end run (`results/e2e-20261205/`).

**Written before any rule below has run on any episode other than the two development cases.**

## What the development cases showed (ground truth read for diagnosis; `docs/work-log.md`, 11:3x–11:5x)
- **Ep 23 board 2 (v2 track after the board fix), the separation case:**
  - Tracked at 2.5 mm until frame 144.
  - Lost at 146–148 during the fastest part of the carry. The track ends up 18 cm from the right hand by frame 149,
    while the true board stays within 0.3–2.4 cm of that hand until about frame 282.
- **Ep 11 blue cup (v2 track), the false-rise case:**
  - The track rises 5.2 cm at frames 62–68 while the beige cup is lowered into it.
  - The left hand, within 0.3–0.7 cm of the blue cup, does not rise (wrist 2.0 → 2.1 cm, palm 7.6 → 7.6 cm above the
    table). Mocap shows the blue cup never moving more than 1.3 mm.
- **Literature:**
  - FoundationPose has no loss detection. Recoverable trackers add a loss detector and re-initialisation: RRTrack
    (arXiv 2607.23669), STORM (2511.09771), OPRA (RA-L 2026).
  - Hand-guided tracking applies the hand's motion to the object while the object estimate is unreliable: KAIST,
    CEUR-WS Vol-4081; ComPose, arXiv 2605.23523.
- **Earlier work this does not repeat:**
  - Step B rejected the object's drift relative to its holding hand over a whole hold (the beige cup drifts 35–48 mm).
  - Step 4 rejected hand locking as a general replacement (hand-only 24 mm median).
  - The rules below are different: a gross separation in ≤ 5 frames, a vertical-only test at lift-off, and the hand
    used only where a check fires.

## Rules (inference only: our track, our MediaPipe hands, our library_v2 meshes, the table plane of our reference)
Code: `scripts/hand_check.py`. Distances are from the 21 measured joints of a hand to 600 surface samples of our mesh
at the tracked pose. Only frames with `measured_<side>` count. Palm = mean of joints 0, 5, 9, 13, 17.

**R-sep (a held object leaves its hand: tracking loss):**
- Hand h holds object o at measured frame g if:
  - d(g) ≤ 3 cm;
  - at least 4 of the measured frames in [g − 6, g] have d ≤ 3 cm.
- Loss at frame k, where k is the next measured frame after g with k − g ≤ 5, if both hold:
  - d(k) ≥ 8 cm;
  - the object's centroid moved ≥ 5 cm between g and k. In a real release the hand leaves and the object stays.
- Thresholds were set on ep 23 and are now frozen.

**Carry prior (what R-sep hands to a re-tracker):**
- Grip G = robust mean of H_j⁻¹ O_j over the measured held frames j in [g − 9, g] (translation median, rotation mean).
  H is step 4's hand frame (`hand_lock.hand_frame`).
- Prior P_k = H_k G for k > g. The hand frame is interpolated over unmeasured frames.
- The prior runs until the hand is unmeasured for > 30 frames, or the episode ends.
- The prior is a seed for a re-tracker, not a replacement. On CPU it is evaluated as is; release is not detected.

**R-rise (a lift the holding hand does not make: false lift):**
- Height h(k): the centroid's height above our table plane (`table_frame.npz` of our reference: plane_n, plane_d).
- Lifted(k): h(k) ≥ median(h over frames 0–9) + 2 cm, as `pressure_map.py`.
- Lift onset k0: the first frame of each run of ≥ 3 lifted frames.
- Owner hands: hands measured on ≥ 3 frames of [k0 − 8, k0], with d ≤ 3 cm on at least 3 of them.
- The lift is **unsupported** if there is at least one owner hand and none of them rises by ≥ 0.5 × the object's rise.
  Rises are measured from the measured frame nearest k0 − 6 to the measured frame nearest k0 + 4. The object rise
  uses the same two frames.
- With no measured owner hand, the rule abstains. MediaPipe misses grasps, as with the ep 2 lid.
- Every frame of an unsupported run is flagged as a false lift.

## Ground-truth labels (diagnostic side, after inference; `scripts/score_hand_check.py`)
- **Alignment:** W and X per track from `pressure_map.align_WX`, refit twice on the frames whose centroid error is
  ≤ 20 mm. This stops a lost stretch from biasing the fit.
- **Loss event:** a run of ≥ 10 frames with centroid error > 50 mm, preceded by ≥ 10 frames ≤ 20 mm. The onset is
  the run's first frame.
  - A detection matches an event if it falls within ±10 frames of its onset.
  - A false detection is one matching no event.
- **False-lift frame:** lifted by our rule while the true centroid (mocap brought into our world by W) is < 1 cm above
  its frames 0–9 median.
- **True-lift frame:** the true centroid is ≥ 2 cm above that median, and our track's centroid error is ≤ 20 mm.

## Test set
- Every track with hands, other than the development scenes:
  - v2 tracks (17 episodes with hands: 0, 2, 11, 13, 21–24, 26, 31, 39–45);
  - v5mix tracks (the same 17);
  - obb tracks (eps 0, 21, 31);
  - G1 tracks (16 episodes, all but 24).
- **Excluded:** ep 23 from the R-sep test, and ep 11 from the R-rise test, in every set.
- Hands: G1 MediaPipe hands; ep 24 from `20261024-w1-37cc551`. Camera trajectories are identical across sets
  (≤ 5e-8, checked about 11:50).

## Hypotheses (each falsified if its bar is missed)
- **H-sep1 (false alarms):** ≤ 0.05 false R-sep detections per object-track that has a hold, pooled over the test set.
- **H-sep2 (recall):** at least half of the test loss events are detected.
  - Descriptive only if the test set has fewer than 3 loss events.
- **H-rise1 (false alarms):** ≤ 5 % of true-lift frames are flagged by R-rise. INVALID with fewer than 200 true-lift
  frames.
- **H-rise2 (recall):** at least half of the false-lift frames are flagged. Descriptive only below 20 such frames.
- **H-carry (is the hand prior good enough to seed a re-tracker?):**
  - Setup: on every test hold of a correctly tracked object (v2 set, ep 23 excluded; a run of ≥ 20 measured frames
    with d ≤ 3 cm and track centroid error ≤ 20 mm), a carry is started at the 10th frame of the hold.
  - The carried prior's centroid error against mocap, over the next ≤ 60 frames: median ≤ 30 mm **and** p90 ≤ 60 mm.
  - Rotation error is reported.
  - The bar is about the size of the basin FoundationPose's refiner recovers from (a few cm). It is a planning number
    for the GPU step, not a measured property of the refiner.

## Reported without a verdict
- **Development cases:**
  - whether R-sep fires on ep 23 board 2 near frame 146–149, and R-rise on ep 11's blue cup near frame 64–68;
  - the carry prior's error over ep 23's lost frames 149–280 (the lost track: 175–365 mm).
- **Pressure map (E2E per-frame records, CPU):** frames flagged by either rule are dropped. Agreement, ρ and frame
  counts are reported before and after, for the fresh split and dev 24.
- **What a GPU step would need** (not part of this test):
  - perc2 takes the carry prior as a second initial pose, wherever R-sep fired;
  - FoundationPose's own scorer picks between "tracked from the last pose" and "refined from the prior";
  - then mkref for the changed episodes.
  - The cost is stated before any rental.

## Known limits
- One development case per rule. Their thresholds are fitted to them, so the development cases prove nothing. The
  test is mostly about false alarms.
- Holds that last longer than the hand stays measured fall back to the tracker.
- R-rise needs the reference's table plane, so it runs after mkref's plane fit. That plane comes from our own depth
  and tracks.
