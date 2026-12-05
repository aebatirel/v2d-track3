# Pre-registration: rise clamp for stacking false lifts (N2b, fix A; written 2026-12-05 about 19:44 UTC)

- **Owner, about 19:40 UTC:** "go ahead". This follows the proposal: fix A on CPU first, then fix B, occlusion-aware
  tracking on the GPU.
- **Written before the rule ran on any episode other than ep 11.**

## Evidence (ep 11 blue cup, step 3 v2 track; diagnostic `n2b/diag11.py` reads mocap)
- **The error is vertical:** on the 25 bad frames, the median error is 23.2 mm along the table normal and 2.5 mm in the
  table plane.
- **The real cup does not move:** its mocap height is 10.6 cm in every frame.
- **Our track rises.** About 8.9 cm until frame 60, 12.5–13.1 cm over frames 72–96, and 10.6–11.4 cm from frame 102
  to the end.
- **The hand does not rise.** The left hand holds the cup while the beige cup is lowered into it, and its palm stays
  at 7.1–7.6 cm.
- **The existing rule detects the rise but abstains on the tail.** R-rise (`hand_check.py`) labels the run at frames
  66–104 unsupported (left hand +0.09 cm, cup +4.57 cm). It abstains on frames 115–136, where no hand is near.
- **Prior result (`results/handcheck-20261205/`, post hoc):** the rise ratio separates the cases. The ratio is the
  hand's rise over the rise of the grasped surface point. It is 0.02–0.09 on the ep 11 false lift and ≥ 0.42 on every
  real lift of a correctly tracked object.
  - The 0.3 bar used below was found on those same public tracks. On them the no-harm test below is partly in-sample
    for the bar; the held-out part is the eval set.

## Literature (focused)
- **FoundationPose** (Wen et al., CVPR 2024; arXiv 2312.08344) tracks each object on its own, with no model of mutual
  occlusion. Later work reports that it struggles with occlusion and data association in multi-object scenes:
  - STORM (arXiv 2511.09771);
  - Point2Pose (arXiv 2604.10415).
- **Physics-informed multi-object tracking.** Xu et al. (Leeds; physics-based particle filtering during robot
  manipulation) combine physics predictions with vision. They report large gains over vision-only tracking in clutter.
- **Hand–object refinement** constrains contacts in the object frame:
  - Hand2Robot (arXiv 2610.15769);
  - CHOIR;
  - TOCH (arXiv 2205.07982).
- **Our own MediaPipe hands are too noisy to carry an object.** The carry prior failed: 56 / 150 mm, about 29° of palm
  rotation error.
- **So this fix uses the weakest physical constraint that explains the failure: support.** An object does not rise
  unless the hand holding it rises with it. The rotation and the in-plane position stay as tracked.

## The rule (inference only: our track, our MediaPipe hands, our library meshes, our reference's table plane)
- **Script:** `scripts/rise_clamp.py`. It builds on `hand_check.py`'s R-rise, with frozen constants: lift 2 cm,
  run ≥ 3 frames, owner within 3 cm on ≥ 3 measured frames of [k0 − 8, k0].
- **Support test (changed from R-rise):** grasp-point ratio.
  - For each owner hand, ratio = hand palm rise / rise of the grasped point. The grasped point is the mesh sample
    nearest the palm at the baseline frame b, carried by our track. Both rises run from b to a, the frames of R-rise.
  - The run is **unsupported** if there is an owner and every owner's ratio is < 0.3.
  - It is **supported** otherwise, or if the grasped point does not rise.
  - With no owner, the rule abstains, as in R-rise.
- **Pin:** an unsupported run pins the object from its baseline frame b. The pin lasts until the onset of the next
  supported run, or to the end of the episode. Abstaining runs inside a pin do not end it.
- **Clamp:** pin height h_pin = median centroid height over frames [b − 5, b].
  - For every pinned frame k with h(k) > h_pin, the translation moves down the table normal by h(k) − h_pin.
  - Nothing else changes.
- **Output:** a poses.npz in perc2's format (world_T_cam unchanged; cam_T_<object> corrected) and a log of pins.

## Hypotheses
Scored by `scripts/score_n2b.py`, path metric of `path_metrics.py`.

- **H-A1 (development, ep 11):** the blue cup becomes tracked: ADD-S median ≤ 20 mm and centroid > 20 mm in ≤ 10 %
  of frames. The beige cup is unchanged (0 pinned frames).
- **H-A2 (no harm, public; partly in-sample for the 0.3 bar):** the "now" tracks of the other 19 public episodes
  (`results/accuracy-20261205/`):
  - pin set (pinned frames) = 0 on every object;
  - or, for any object that is pinned, its ADD-S median gets no more than 0.5 mm worse, its centroid > 20 mm fraction
    no more than 0.02 worse, and it does not go from tracked to untracked.
  - Falsified by any object that fails these bars.
- **H-A3 (held out, GT-free; the 20 eval episodes, N1g tracks, 24 Oct MediaPipe hands, reference table frames):**
  - the rule pins on at most 3 eval episodes;
  - where it pins, video_fit of the pinned object over the pinned frames is not lower than the unclamped track's.
    This is the median of per-frame scores (`video_fit.py`, `VF_FRAMES=1`, CPU here; depth cache from the store).
  - Falsified by more than 3 pinned episodes, or by any pinned object whose video_fit drops.
  - Eval 10 is known to contain the beige cup in the blue cup for about 87 frames, so it is expected among them.
  - If an eval episode lacks its table frame or hands, it is reported as missing, not counted.

## Cost
CPU only: $0. The eval depth caches come from the store.
