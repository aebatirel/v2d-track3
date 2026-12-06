# Pre-registration: masked-depth registration of the carried board, GPU check on ep 23 (N1d; written 2026-12-05 about 14:01 UTC)

- Context: `results/n1c-20261205/README.md`.
  - During the carry (frames 161–239) FoundationPose's initial translation lies near board 2 (median 34 mm). Refinement
    then moves the pose onto board 1, which lies below it (10 mm from board 1), in 24 of 24 merged proposals.
  - FoundationPose's refiner and scorer see the full-frame depth. perc2 passes the full depth.
- Owner, 14:00 UTC: "Go ahead" with the GPU check at about $0.35–0.45.
- **Written before the run.** No registration with masked depth has been run yet.

## [H] Masked-depth registration
Before `register`, zero the depth outside the object's mask. Board 1's geometry then cannot pull the refiner or the
scorer. Board 1 stays in the gray image. The literature handles mutual occlusion with depth buffers (RBOT, ICG,
Schmaltz 2007); FoundationPose pipelines pass full depth (`results/n1c-20261205/`).

## Inputs (all GT-free)
- The N1b dump (`runs/20261205-handguard23b-b44538e/`, `guard_dump.npz`): raw `wooden_piece_1`'s proposals at the 34
  dumped frames 149–248, stored at 1/4 resolution.
- Proposals with detection score Si ≤ −10 are skipped, as perc2's `candidates()` skips them. That leaves 212.
- Masks are upsampled ×4 (nearest) to 1000 × 1600.
- The split masks of N1c (`scripts/n1c_split.py` rule: drop the pixels of the tracked raw `wooden_piece_2` unless
  they lie ≥ 2 cm in front of it), computed here by `scripts/n1d_prep.py` and sent to the box through the HF store.
- A split mask with fewer than 30 pixels at 1/4 resolution counts as empty: it covered only board 1 and is not
  registered.
- perc2's depth cache, rectified camera-c frames, KR and the library_v2 mesh of raw `wooden_piece_1`. FoundationPose
  runs as in perc2: gray textures, `register(iteration=5)`.

## Arms (`scripts/n1d_register.py`)

| Arm | Mask | Depth | Proposals |
|---|---|---|---|
| A (control) | unsplit | full | the merged ones (split removes 10–90 % of pixels; 30) |
| B (mask-only split) | split | full | the merged ones |
| C (hypothesis) | split | zeroed outside the split mask | all non-empty splits |
| D (is the split needed?) | unsplit | zeroed outside the unsplit mask | all 212 |

## Measures (CPU here afterwards; mocap for scoring only, as in `score_n1b.py`)
- Error = the distance from the candidate's implied centroid of physical board 2 to its true centroid. The mapping is
  the identity fix's flip F and the common alignment W from board 1. "Near" = ≤ 20 mm.
- **Carry frames:** the 27 dumped frames 161–239.

### Hypotheses
- **H-md (primary):** arm C gives at least one near candidate in ≥ 14 of the 27 carry frames. If fewer, masked depth
  does not stop the slide onto board 1, and the ep 23 work stops here.
- **H-md-ctl (control validity):** arm A reproduces the dump. The median translation difference from the dumped pose
  of the same proposal is ≤ 10 mm, and arm A is near in ≤ 2 of the 27 carry frames, as the dump was (0). If this
  fails, the upsampled masks or the replay setup differ from perc2's, and arms B–D cannot be read against the dump.

### Descriptive
- Near-frame counts over the carry frames for arms B and D. B is expected at about 0, from N1c.
- Frames 149–155 (no overlap): near candidates per arm.
- Frames 242–248 (set-down): near candidates per arm.
- **GT-free selection, descriptive only; no bar is set, as this is the development episode.** For arm C candidates:
  - hand distance d and wrist displacement, replayed offline with `pipeline/hand_guard.py` over the N1b grip arm's
    track. The replay is checked against the d / wrist values the dump stored online.
  - distance from the tracked raw `wooden_piece_2` (the other object).
  - Precision and recall, against "near", of:
    - R0': d ≤ 3 cm;
    - R2: R0' and centroid > 3 cm from the other object's tracked centroid;
    - R3: R2 and wrist ≤ 10 cm.
  - R3's 10 cm is post hoc from N1b (right 5.2–5.9 cm, wrong 14.4–28.1 cm). It is reported as such.

## Run
- **Job:** `ops/jobs/maskdepth_23.sh` on one RTX PRO 6000 box. It needs the sm_120 env snapshot.
  - Steps: env, data, the 2 GB depth cache, the split-mask file, then `n1d_register.py`.
  - Output: `results/maskdepth/ep23/n1d_poses.npz` (frame, rank, arm, pose, time) → HF store.
- **Estimate:**
  - setup about 5 min;
  - about 460 registrations at about 1.4 s each (the N1b dump: 272 in about 380 s), about 11 min.
  - In all about 17–20 min at about $1.35/h: **$0.35–0.45**.
- The stall watchdog applies; the box destroys itself when the job finishes.
