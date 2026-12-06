# Meshes judged by tracking, and what the fitted hand can tell us about the object (ideas, 2026-12-04)

Owner, 2026-12-04, about 21:35 UTC:
> "we only checked the meshes for mesh accuracy but not for the object tracking right, like a mesh might not perform
> perfect compared to scan but it might be fitted better to the video perfectly and the object path is correct … and
> maybe since we have better hand tracking we can know about the physics of the object"

The goal is the pipeline, not the challenge: better object paths, hand–object contacts and simulator references,
measured on public episodes against mocap.

Labels:
- **[M]** measured;
- **[D]** diagnostic against mocap or scans, after inference;
- **[L]** literature;
- **[E]** estimate;
- **[H]** hypothesis, always with the experiment that would falsify it.

## 1. What we know

**How meshes were chosen in October.**
- Meshes were chosen by shape against the scans (CD-O), plus the kit's registration of mesh to scan (spec Rules A / B,
  `docs/mesh-v5-spec-draft.md`). The owner is right about that.
- Tracking with different meshes was compared only twice, both times with the registered AUC. That number mixes
  three things: path error, the mesh-to-scan registration and symmetry.
  - Episode 18: our meshes as tracking templates scored 0.970, the scans 0.957 [D].
  - Beige cup, v5 against v2: 0.937 against 0.933 [D].
- The compliant v5 library was *worse* in shape than v2 for 4 of 5 objects [D]. It was never tested as a tracking
  template beyond the beige cup.

**Where tracking fails** (25 Oct, per-frame) [D]:
- Every large error started at frame 0, from detection or identity. None came from drift in mid-episode.
- Fixes so far:
  - on-table rule: episode 11, 0.102 → 0.898;
  - TRACK_GUARD: episode 0, 0.496 → 0.964;
  - the episode 23 board swap is still open.
- The tracker is fragile to its own settings: 4 or 8 refinement iterations each dropped one episode by 0.25 [D].

**Today, with the mesh frame factored out** (`results/trackdiag-20261204/`) [D]:
- 13 of the 18 fresh-split objects are tracked correctly, with library_v2 meshes.
- Their path error is **2.6–4.5 mm median** (p90 4–9 mm), although those meshes are 0.3–0.9 cm from the scans in
  shape.
- The mesh frame sits 1–4° and up to 11 mm off the scan frame. That offset is constant, so the path does not notice.
- The other 5 objects are frame-0 detection or identity failures (25–53 mm). Two of them already have fixed October
  tracks.
- The same check corrected the fresh-split write-up: 3 episodes failed, not 4.

**The object's physics in the simulator today:**
- every object gets a placeholder **0.3 kg** (`pipeline/make_assets.py`) and thin-shell inertia;
- friction is μ = 1.0;
- the friction LP in our scorers has no force cap, so its feasibility does not depend on mass
  (`scripts/score_c2_lp.py` docstring).

So: where frame 0 is right, the path is already near the depth noise. **The two open questions** are whether another
mesh would track *more robustly* (fewer frame-0 failures, less sensitivity to settings), and how much mesh shape
matters to *contacts and the simulator* rather than to the path.

## 2. Ideas

### A. Judge every track by its path, not through the mesh (adopted as a diagnostic today, $0)
- Path error = ADD and ADD-S after one world alignment and one constant body offset per object
  (`scripts/traj_decomp.py`).
- For hand–object work, also report the shared-alignment number: hands and all objects live in one world.
- Use it in every later comparison below. It stops our scorers from counting a mesh-frame offset, or a turn about a
  symmetry axis, as tracking error.

### B. Choose the mesh by how well it tracks (the owner's idea)
- **[H-mt1]** Across mesh variants of the same object, shape accuracy against the scan does not predict path error,
  where frame 0 is right.
  - **Test:** re-track the 20 public episodes with 3 mesh variants per object, each with the same detection and seeds:
    1. library_v2;
    2. the own-track v5 / per-episode fusions;
    3. a deliberately coarse primitive (box or cylinder of the same size), as the negative control.
  - **Falsified** if Spearman ρ between CD-O and path error, over (object, variant) pairs, is ≥ 0.6.
  - Also report frame-0 failures and the setting sensitivity per variant.
- **[H-mt2]** A ground-truth-free *fit-to-video* score ranks the variants by path error.
  - The score: render our mesh at our pose, then compare with the object mask (IoU) and with our stereo depth
    (median residual on the mask).
  - **Falsified** if it picks the variant with the lowest path error for fewer than 80 % of objects.
  - If it holds, the mesh can be chosen on any new video without a scan.
  - **Trap:** a mesh fused along our own track matches the video by construction, even when track and mesh are wrong
    together. The coarse control and the mocap path error are there to catch exactly that.
- **Cost:** GPU, tracking only. G1 tracked 16 episodes in about 43 min. With setup and data, 60 runs come to about
  2–3 h on one RTX 4090, **≈ $1–2 [E]**. Scoring runs here on the CPU.
- **Expected effect [E]:** small on the path where frame 0 is right (it is already 3–5 mm). Any gain shows up in
  robustness, or in contacts, if a better mesh surface also puts the hand on the right surface. The pitcher handle,
  where the fitted hand fails, is the case to look at.

### C. Let the hand help the object tracker (CPU first, $0)
- **[H-hd]** During a hold, the hand fitted *without* the contact pull (image and stereo terms only) lies within a few
  centimetres of the tracked object. A wrong detection or an identity swap shows up as a large gap.
  - **Test:** the fresh split plus dev, flag score = median hand-to-surface gap per hold. Known failures: the 8 holds
    above.
  - **Falsified** if AUROC < 0.9.
  - A first hint already exists: on episode 11's wrong cup tracks, the fit stays on the image (12–13 px) but cannot
    reach the object.
- **If it holds:**
  - use the gap as a re-detection trigger, next to TRACK_GUARD;
  - at frame 0 or at a hold's start, choose among the detector's proposals the one the grasping hand touches;
  - for a swap like episode 23, take the identity from the proposal that moves with the hand that lifts it.
  - Then re-track (GPU, part of B's run).

### D. While held, object and hand move together (CPU, $0)
- **[H-lock]** In a stable hold the object pose equals the hand pose times a constant grip transform. Fusing the two
  tracks over the hold (a robust average of the grip transform, then a joint smoother) lowers the object's p90 path
  error in holds by ≥ 20 %, without raising the median.
  - **Falsified** otherwise, on all public holds with correct frame 0.
  - It helps most where the hand hides the object.
- **Related work [L]:**
  - HOLD (Fan et al., CVPR 2024) and HOMAN (Hasson et al., 2021) fit hand and object jointly from video with
    interaction terms;
  - CHOIR (2026) adds contact, penetration, silhouette and temporal terms;
  - Grasp-and-Lift (2026) instead lets the object's motion come out of a simulated hand.

### E. What the hand and the object's motion tell us about its physics
**Without knowing the mass** [M, from the LP's form]:
- **Required friction μ_min** per frame: the smallest μ at which our contacts can produce the object's motion. Forces
  scale with mass, so μ_min does not depend on it.
  - **[H-mu]** On correct tracks with fitted-hand contacts, μ_min ≤ 1.0 in ≥ 90 % of lifted frames (the range of skin
    on household surfaces [L, to check]). A μ_min far above that marks wrong contacts or a wrong track.
  - **Test:** CPU, the existing LP with a bisection on μ, fresh split and dev. **Falsified** below 90 %.
- **Load sharing:** which contacts carry the load, and how that shifts through the hold (the shape of the force
  distribution, not its size).
  - Use: set grip targets and contact order for the simulator's grasp.
- **Support transitions:** when the table carries the object and when the hand does; hook and lift phases.
  - `task_wrench.py` already has a support flag; the fitted hand makes its timing checkable.

**The mass itself:**
- Not identifiable from motion alone: every equation above scales with it.
- Options, none checkable here, because no mass ground truth exists for these objects:
  1. **Volume of our mesh × a density prior by material** (ceramic, plastic, wood) [E, about ±50 %];
  2. **lift kinematics:** people judge a lifted weight from how it is lifted (Runeson & Frykholm 1981) [L], but which
     variable carries it is unsettled (Shim & Carlton; Bingham 1987) [L];
  3. **published methods with force:**
     - Pham et al. (CVPR 2015) need mass and friction given;
     - HOForce (2026, RGB-D) takes masses partly from a language model's estimate;
     - differentiable-physics trackers (Kandukuri et al.; Link et al., IJCNN 2022) estimate friction or mass from
       object motion [L].
- **[H-mass-sim]** Our simulator's tracking of a reference is insensitive to mass between 0.15 and 1 kg.
  - If true, the placeholder 0.3 kg costs nothing, and mass can stay parked.
  - **Test:** replay existing policies with masses ×0.5 and ×3 (GPU, short).
  - **Falsified** if sim-vs-reference AUC drops by more than 0.05.
- Only worth doing if the simulator, not perception, is the next focus.

**Centre of mass:** rests constrain it (the support polygon; `rest_support.py` already uses this). A hand hold does
not, because the hand can apply any torque within friction.

## 3. Suggested order

| step | what | cost | owner OK needed |
|---|---|---|---|
| 1 | C (hand-gap detector) and E-μ (required friction) on existing data | CPU, $0, about 1–2 h | no (analysis only) |
| 2 | Rebuild fresh references 0 and 11 on the October fixed tracks; re-score with the path metric | GPU about $0.3 + CPU | yes |
| 3 | B: 3 mesh variants × 20 public episodes, path error + fit-to-video score; pre-registered first | GPU ≈ $1–2 | yes |
| 4 | D: hand–object locking in holds | CPU, $0 | no |
| — | mass: parked unless H-mass-sim fails or masses become available | — | — |

**Sources [L]:**
- [FoundationPose](https://arxiv.org/html/2312.08344v1)
- [BundleSDF](https://arxiv.org/pdf/2303.14158.pdf)
- [RGBTrack](https://arxiv.org/html/2506.17119v1) (FoundationPose and mesh scale)
- [HOLD](https://arxiv.org/pdf/2311.18448)
- [HOMAN](https://arxiv.org/pdf/2108.07044v2.pdf)
- [CHOIR](https://arxiv.org/html/2605.20992v2)
- [Grasp-and-Lift](https://arxiv.org/html/2601.18121v1)
- [HOForce](https://arxiv.org/pdf/2611.23871)
- [Pham et al. 2015](https://openaccess.thecvf.com/content_cvpr_2015/papers/Pham_Towards_Force_Sensing_2015_CVPR_paper.pdf)
- [Kandukuri et al.](https://arxiv.org/pdf/2309.15703)
- [Link et al. 2022](https://www.ais.uni-bonn.de/papers/IJCNN_2022_Link.pdf)
- [Bingham 1987](https://palab.sitehost.iu.edu/Resources/Publications/1980-1989/Bingham1987a.pdf)
- [Shim & Hecht 2009](https://experimental.psychologie.uni-mainz.de/files/2024/06/2009_shim-hecht-qjep-better.pdf)

These came from a quick search. No source here directly measures how a tracker degrades with mesh error; that is why
B is an experiment and not a lookup.
