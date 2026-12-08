# GC8 / GC9 pre-registration: a grasp-type finger prior for the hand fit (H-GC8), and a grasp-type classifier learned from HOGraspNet hands (H-GC9) (2026-12-08, 12:20 UTC)

**Owner (2026-12-08):** "do whats neccessary".

Proposed in GC5 (`results/gc5-hog-20261208/README.md`). Frozen with the scripts named below before:
- any prior or classifier was built from the full data;
- any GC8 / GC9 run on our holds;
- GC7's result (`stepGC7_prereg.md`) was seen. GC7 was running at freeze time.

CPU here, $0. Public episodes only; no ground truth of our episodes is read. HOGraspNet terms are academic use only:
- everything derived from it (features, priors, models) stays in scratch;
- only aggregate scores go to git.

## Literature (focused review, 2026-12-08)
- **Suzuki et al., "Affordance-Guided Diffusion Prior for 3D Hand Reconstruction"** (arXiv 2510.00506, read today):
  - a diffusion prior over hand poses trained on HOGraspNet, conditioned on affordance text that includes the 28-class
    grasp taxonomy;
  - it refines HaMeR estimates while keeping the 2-D projection on the visible keypoints;
  - PA-MPJPE 8.59 → 8.28 mm overall and 19.0 → 16.4 mm under heavy occlusion, against an unconditioned prior;
  - VLMs found the 28-class taxonomy "highly challenging", so the authors used the ground-truth taxonomy.
  - So a type-conditioned pose prior helps occluded fingers, and the fine type is hard to read from images.
- **GanHand** (Corona et al., CVPR 2020): predicts grasp type from the image and refines a per-type hand pose. This
  supports the same per-type route.
- **HOGraspNet** (Cho et al., ECCV 2024): a learned classifier on hand mesh plus contact reaches 0.88 accuracy on 28
  classes (sequence split, not subject-held-out).
- **Ours:**
  - Our image type (Gemini) agrees with GL at κ 0.50 on 4 classes. Its Feix cell agrees on 21 of 32 GL-agreed holds.
  - So the prior is chosen by the merged 17-cell (`feix_taxonomy.csv` merged17_id), not by the exact Feix class.
  - Gemini's most common type, #6 Prismatic 4 Finger, is not among HOGraspNet's 28 classes. Its cell, 12, contains
    #12 and #13, which are.

## Data split (HOGraspNet, all 99 subjects, labelled frames)
- **Train:** subjects whose number is not divisible by 5 (80, including GC5's 5).
- **Held-out test (H-GC9 only):** subjects 5, 10, …, 95 (19). These are never used by GC8's prior.
- **Frames:** extracted by `hog_extract.py` (`hog_fetch.sh`; one annotation per frame as GC5), selected when ≥ 3 hand
  vertices are within 10 mm of the object.
- **Features:** `gc9_features.py`, the same code for HOGraspNet hands and for ours.
  - Pose (28): 15 bend angles at the finger and thumb joints (`hand_fit.bend_angles_np`; fingertips at our fit's tip
    vertices); 3 spreads between adjacent fingers; the thumb metacarpal vs the palm normal; 9 tip and palm distances
    scaled by hand size.
  - Contact (20): per part, the share of vertices within 10 mm and the clipped minimum distance.
- **Fetch status at freeze:** S01–S09 need a manual extract (their folders are zero-padded, which the fetch script
  missed; fixed after the fetch ends). The prior and the classifier use all subjects present once the fetch is done.
  The count is reported.

## H-GC8: grasp-type finger prior in the hand fit
- **Prior** (`scripts/gc8_prior.py`):
  - per merged17 cell, the mean and standard deviation of each of the 15 bend angles over the train frames of the
    Feix classes in that cell;
  - the standard deviation is floored at 0.10 rad;
  - a cell with < 200 frames falls back to its coarse class pool.
- **Per hold:** the cell of Gemini pass 1's Feix type (the image). GL's labels are never read to set the prior. A hold
  without a Gemini Feix gets no prior.
- **Fit:** `hand_fit.py` gains `cfg['tprior']`:
  - the term is Σ over the 15 angles of ((angle − μ) / σ)², averaged over frames, with weight 1 (`wtprior`), added to
    the frozen fit A;
  - every other term and weight is unchanged, including the existing prior that keeps rotations near WiLoR's start;
  - weight 1 and the summed form are chosen so that the term has the same form and scale as the existing articulation
    prior. They are not tuned (there is no development set for this).
- **Run:** `pressure_map.py --type_prior` (arm P of `gc2_run.sh`; otherwise identical to GC2's arm B: `--gt none
  --no-anchor --fit_report --hand_dump`), the same 16 splits and 47 holds.
- **H-GC8 (primary):** under P, on GL-consensus precision holds, the median over holds of the mean of index- and
  middle-proximal contact share is < 0.80. This is H-GC3's statistic (B 0.93; true precision grasps 0.45, GC5). It
  must hold AND P must pass GC2's no-harm rule against B, over all 47 holds:
  - median 2-D joint error ≤ 1.2 × B;
  - median 3-D joint error ≤ 1.2 × B;
  - median share of vertices deeper than 2 mm ≤ B + 0.02.

  Otherwise falsified.
- **Descriptive:**
  - the same statistic on power holds (B: 0.96 / 0.97);
  - palm contact by class;
  - the curl change from B;
  - the frozen rules' κ (not expected to work, GC5);
  - LP feasibility and the palm load share;
  - contact shares by class against HOGraspNet's (GC5).
- **Circularity, stated:** P's fingers are steered by the image type, so any type read back from P's hands partly
  reflects Gemini. Scores of P against GL are reported, but they are not evidence that the hand carries type
  independently.

## H-GC9: a classifier learned from HOGraspNet hands (`scripts/gc9_classifier.py`)
- **Model:** sklearn HistGradientBoostingClassifier (defaults, random_state 0, no tuning), per frame, target = the
  coarse class (`feix_taxonomy.csv` power_class: power / intermediate / precision). Two feature sets: pose (28) and pose
  plus contact (48).
- **Per trial or hold:** the mean of the frame class probabilities, argmax.
- **H-GC9 (primary):** pose plus contact, held-out subjects' trials: κ(coarse) ≥ 0.40.
  - 95 % CI by cluster bootstrap over sequences (2,000, seed 0).
  - Not falsified → grasp type IS readable from a correct hand plus contact by a learned model, where the hand-written
    rules were not (GC5: κ 0.089).
- **H-GC9b:** the same pose-plus-contact classifier on OUR fitted hands (GC2 arm B), against the GL consensus: κ4 ≥ 0.40
  over the 41 consensus holds (the classifier never says 'other', so the 4 'other' holds count as misses).
  - Falsified → our fitted hands do not carry type even for a learned reader.
- **Descriptive:**
  - the pose-only model, both on held-out subjects and on our hands;
  - frame-level κ;
  - power vs not;
  - the starting hands (GC7 arm S), and P's hands (circular, see above);
  - agreement with Gemini.

## What would change what we do
- **H-GC8 not falsified:** P replaces the frozen fit for where-to-press. Run it held-out on the eval episodes (frozen,
  GT-free), then check the grasp spec and the Franka / multi-finger seeds with it.
- **H-GC8 falsified on contact:** the image keypoints, the start-pose anchor and the contact pull outweigh the prior.
  Next is a stronger form (replace the start-pose anchor for fingers by the type prior), pre-registered separately.
- **H-GC8 falsified on no-harm:** the type prior fights the images. Apply it only to occluded joints, as Suzuki et al.
  do.
- **H-GC9 not falsified, H-GC9b falsified:** a correct hand carries type and ours does not. Type stays from images.
- **Both H-GC9 and H-GC9b not falsified:** a hand-based type reader exists for our fitted hands, and it can be combined
  with Gemini.

## Disclosure
- **Smoke and crash tests, outputs not displayed:**
  - `gc9_features.py` on GC5's 5 subjects (12,741 frames, 18 s);
  - `gc9_classifier.py train` on those features with one subject relabelled as held-out;
  - `apply` to GC2's arm B dumps.
- **Unseen at freeze:** no prior, classifier score or P run.
- **The analyst knows:**
  - GC, GC2 and GC5's results;
  - the HOGraspNet bend-angle and contact patterns as summarised in GC5's README.
- **Scorer:** `scripts/gc8_score.py` was written after the freeze commit (ca3b3d03) but before any arm P output
  existed. It implements the statistics above and was crash-tested with B standing in for P.
- **A note on contention:** with other jobs on the 4 cores, HistGradientBoosting's OpenMP threads stalled. Classifier
  runs use `OMP_NUM_THREADS=1`.
