# Status (2026-10-21, evening; times TRT = UTC+3)

## 2026-12-04 ~22:15 UTC: steps 1–4 under way (owner go-ahead ~21:55, GPU steps $1.3–2.3)
- **01:31 UTC 5 Dec, steps 2 + 3 RESULT** (`docs/research/grasp-vision-2026-12-03/results/meshtrack-20261204-3c18f06/`):
  - Box 64148986 finished at 01:14 and destroyed itself (0 instances). Cost about $3.16; credit now $4.36.
  - **H-mt1 not falsified:** v5mix vs v2 median path error +0.29 mm, no new failures. A box breaks tracking (8 of 10
    lost), so the path is sensitive to gross shape but not to reconstruction-level detail. Exception: the blue cup,
    3.8–3.9 mm worse with v5 in episodes 13 and 22.
  - **H-mt2 not falsified** (0.833), but only because the meshes rarely differ in path and the box is easy to reject.
    In the 2 pairs where v2 vs v5mix mattered, the fit score picked the worse mesh (post-hoc).
  - **Step 2:** today's tracks fix episode 0's lid (52.7 → 2.5 mm) and episode 11's cups (24.6 / 33.9 → 8.7 / 4.1 mm).
    Both new references pass `qa_ref`. Episode 23's boards are the only failure left among the 20 public episodes.
  - **Step-1 pressure map on the new episode 0 / 11 references** (descriptive): 7 of 7 holds tracked (was 1 of 6).
    208 lifted frames; agreement with the true object 0.94, ρ 0.94. Lid 6.9 N/kg (right thumb 0.51); beige cup
    10.2 N/kg.
  - **New problem (post-hoc):** the episode 11 blue cup is falsely "lifted" 25–47 mm while the beige cup is stacked
    on it; mocap ≤ 1.3 mm. ADD-S misses axial slides: 3 blue-cup tracks counted as tracked are off by more than
    20 mm in 10–31 % of frames. A centroid term would catch them [H].
  - No machine running. Vast credit $4.36.
- **07:15 UTC: owner "go ahead with all":** (A) centroid term in the path check, (B) stacking / false-lift detector,
  (C) masked fit score on GPU (about $1–2). In progress.
  - **07:19 A done:** the centroid term changes nothing in step 1. It removes the episode 11 false lift, and it shows v5
    losing one more blue-cup track than v2 (`results/pathcheck-20261205/`).
  - **07:24 C started:** box 64203730 (RTX 5090, $0.52/h), SAM2 masks for the 20 public episodes; pre-registered in
    `stepC_prereg.md`.
  - **07:29 B pre-registered** (`stepB_prereg.md`): penetration and hand drift rejected on episode 11; the detector
    is the per-frame masked IoU drop, so B waits for C's masks.
  - **08:02 C restarted:** box 64203730 hung at the Docker pull for 36 min (destroyed, $0.009). Box 64208202
    (RTX 5090) made the masks in 11 min; cost about $0.34.
  - **09:20 C RESULT:** all three hypotheses falsified (`results/masked-fit-20261205/`).
    - The masked score is no better than video_fit at choosing a mesh, and worse at flagging failures: AUROC 0.75 vs
      0.93; 0.81 vs 0.94 on valid masks.
    - 12 of 33 masks are invalid, from bad Grounding DINO prompts (lid, sweeper / dust pan, wooden pieces).
    - Keep video_fit and library_v2.
  - **10:01 B RESULT** (`results/falselift-20261205/`):
    - the IoU-drop flag ranks bad frames (test AUROC 0.84, H-fl1 not falsified);
    - but the ep 11 threshold catches none of them (H-fl2 falsified);
    - bad masks flood it with false flags. Not adopted.
- **~09:55 owner "okay go ahead" with next steps:** (1) depth check, (2) identity swaps, (3) hand placement, (4) gate.
  - **(1) dropped:** already built and falsified on 2026-10-30 (`pipeline/depth_audit.py`, AUROC 0.60).
  - **(2) done** (`results/idfix-20261205/`): the existing `pipeline/identity_fix.py` repairs the board swaps
    (ep 23 board 1, dev ep 24). Fresh pressure map: 27 of 33 holds tracked (was 25), agreement 0.982, ρ 0.917.
  - **(3) already exists:** articulated hand fit A of 2026-12-04.
  - **10:21 GPU running (owner OK 10:19):** box 64224685 (RTX 4090, $0.464/h), run `20261205-refsv2-7a819df`.
    It builds references from the step-3 v2 tracks plus the board fix (`stepE2E_prereg.md`). Then the pressure map runs
    on CPU here.
  - Vast credit $4.01 before the run.
  - **11:27 E2E RESULT** (`results/e2e-20261205/`): both hypotheses not falsified.
    - 36 of 36 fresh holds tracked (step 1: 25 of 33); agreement 0.960, ρ 0.930 on 1556 frames (step 1: 0.979 / 0.927
      on 1177).
    - Stricter centroid label: 31 of 36; on those, 0.981 / 0.934 on 1449 frames.
    - Left: ep 11 blue cup (stacking false lift) and ep 23 board 2 (misplaced track); pitcher handle; weak ρ on eps 22
      and 44.
    - Dev 24 recovered to 0.994 / 0.864. GPU cost $0.38; credit $3.63; no machine running.
- **~11:30 UTC owner "go ahead" with the four leftovers (N1–N4).** State at 12:05 UTC:
  - **N4 done** (`results/rho-range-20261205/`): the weak ρ on eps 22 / 44 comes from a narrow force range, not wrong
    forces. Report the share within 20 % next to ρ. No fix.
  - **N2 / N1 checks done** (`results/handcheck-20261205/`, `stepHC_prereg.md`):
    - R-sep (the object leaves its hand) fires on 0 of 55 correctly tracked held objects, so it is a clean trigger.
    - The hand-carried pose is too coarse (56 mm).
    - R-rise (a lift the hand does not make) is falsified.
    - Nothing is adopted. The grasp-point rise is a post-hoc candidate for ep 11 and needs new data.
  - **N1 code ready, GPU waiting for the owner's go-ahead** (`stepN1_prereg.md`, `ops/jobs/handguard_23.sh`, commit
    80d8bff):
    - the hand guard (`pipeline/hand_guard.py`, env `HAND_GUARD` in perc2, off by default) re-detects a held object
      that leaves its hand;
    - offline it fires only on ep 23's lost board (frame 149);
    - estimate $0.6–0.8 on an RTX PRO 6000 (about $1.35/h today).
  - **N3 running on CPU** (`stepN3_prereg.md`, `pressure_map.py --anchor`): contact-anchored depth for monocular hand
    frames.
    - 26 runs: 13 episodes × {base, anchor}.
    - Dev ep 22 pitcher, descriptive: frames with contacts 13 → 28 of 31, feasibility 0.32 → 0.90.
  - **13:10 N3 RESULT** (`results/anchor-20261205/`):
    - H-anc1 falsified: +0.038 on 342 monocular frames. The bar of +0.10 was unreachable, since the base was 0.915.
    - H-anc2 not falsified: agreement and ρ both +0.009.
    - The targeted failure, no contact at all, is rare: in the test set only ep 43, where 34 → 41 of 41 frames get
      contacts.
    - Recommend `--anchor` on by default, supported by the dev case, one test case and the no-harm test.
  - **13:10 N1 RESULT** (`results/handguard-20261205/`):
    - box 64240745, $0.38, self-destroyed 13:02;
    - the guard fires at the loss (frame 149) and re-acquires at once;
    - silent on board 1 and on ep 24;
    - but the accepted poses pass through the hand, so the board is not recovered (H-hg3 falsified).
    - Keep `HAND_GUARD` off.
    - [H] Next: accept only grip-consistent candidates. Testing that needs a GPU run that dumps all candidates (about
      $0.4).
  - **13:11 owner "Do whats neccesary":** `pressure_map.py --anchor` is now the default; N1b run (grip rule + candidate
    dump, `stepN1b_prereg.md`).
  - **13:46 N1b RESULT** (`results/n1b-20261205/`; box 64243726, $0.47, self-destroyed 13:39):
    - H-g2 and H-g3 falsified; H-g1 vacuous (nothing accepted). Over the whole episode the grip arm is worse than no
      guard (board 2 near in 45 % of frames, against 69 %).
    - Q1: correct candidates exist only in frames 149–155 (2–17 mm) and at the set-down (242–248), none in 158–239.
    - The wrist test separates right (5.2–5.9 cm) from wrong (14.4–28.1 cm) on this episode, but the 5 cm bar rejected
      the right ones.
    - Post hoc, four causes: the right proposal at the trigger was the other board's and was cut by GUARD_K = 4;
      re-detection every 10 frames misses 152/155; the hand-lost state never ends, so the table-test recovery at ~245
      is blocked; and from 158 board 2 is carried over board 1, every proposal merges the two boards, and
      registration lands on board 1.
    - Keep both guards off.
  - **13:52 N1c RESULT** (CPU, $0; `results/n1c-20261205/`, `stepN1c_prereg.md`):
    - H-split passes 27/27, but it does not discriminate: the unsplit proposals pass 25/27. Board 1 is only 14–23 %
      of the "merged" proposals' visible pixels.
    - FoundationPose uses the mask only for its initial translation, and that starts near board 2 (median 34 mm,
      against 95 mm to board 1). Refinement, which sees the full frame, moves the pose onto board 1 (10 mm) in 24 of
      24 cases.
    - The cause is registration, not segmentation; the N1b README is corrected. Drop the mask-only split.
    - [H] Next: masked-depth registration (zero the depth outside the split mask).
  - **14:16 N1d RESULT** (owner "Go ahead" 14:00; box 64248572, $0.23, self-destroyed 14:15; `results/n1d-20261205/`):
    - H-md not falsified: split mask + masked depth gives a near candidate in **26 of 27** carry frames (best 1.9–8.5
      mm). The control reproduces the dump (0.8 mm; 0 of 27). Masked depth without the split: 3 of 27. Split without
      masked depth: 0 of 27.
    - GT-free R3 (d ≤ 3 cm, off the other object, wrist ≤ 10 cm) accepts 31 candidates at precision 1.0 (median
      4.8 mm), with a near accept in 26 carry frames and no far accept. The 10 cm bar is post hoc on this episode.
    - First fix that recovers the carried board, per frame only. `track_one` still sees the full depth.
    - [H] Next: integrate in perc2 (off by default), re-track ep 23 and run a no-harm pass on the other public episodes;
      about $1–2, needs the owner's go-ahead.
  - Credit $2.51; no machine running.
  - **N1e (owner "Go ahead" ~15:39, about $1–2; `stepN1e_prereg.md`; scorer `scripts/score_n1e.py` committed before
    output):** `perc2.py` `HAND_RECOVER=1` (off by default): hand guard observes; post-tracking recovery pass with split
    masks + masked-depth registration + R3 acceptance; interpolation.
    - **16:00 first box lost its GPU** (64260709, $0.38): CUDA "unspecified launch failure" in ep 23's recovery pass
      (frame 165), then no device in `nvidia-smi`. No-harm eps 0, 2, 11 done.
    - **No-harm finding:** white_pot moves 1.2–2.8 mm with no separation because FoundationPose draws its diameter
      from an unseeded `np.random.choice` for meshes over 10000 vertices (white_pot, water_pitcher, plastic_dish_rack).
      The pre-registered H-rec3 rule counts that as harm. Post hoc (`n1e_posthoc_diam.py`): only changed-diameter
      objects move; all others are bit-identical. [H] Fix to propose: seed the draw (changes those tracks).
    - **16:02 retry 1:** box 64262519 (Germany) ran ~100× slow on CPU (broken host); destroyed at 16:34, $0.57.
    - **16:35 retry 2** (box 64266538, Czechia): rc 0, self-destroyed 17:08, $0.92. **N1e total $1.87**; credit $0.63.
    - **17:14 RESULT** (`results/n1e-20261205/`):
      - **H-rec1 falsified:** board 2 at 16.7 mm with centroid > 20 mm in 25 % of frames (off arm 84 %).
      - **The carry itself is recovered:** 94 accepted frames (149–242), 0 of 94 over 20 mm (off arm: 94 of 94).
        Common-alignment near share in 146–244 is 94.9 % (off 0 %). The new reference passes QA.
      - What fails: the base track after the release (board 2 on board 1, wrong orientation, as without recovery) and
        6 grasp/release frames.
      - **H-rec2 not falsified.**
      - **H-rec3 falsified only by the unseeded FoundationPose diameter draw:** 0 of 16 episodes fire; every moved
        object is a changed-diameter large mesh, everything else bit-identical.
      - [H] Next: keep tracking from the last recovered pose on split depth after the release; start the pass before
        `held_at`; seed the diameter draw. Each needs a GPU run and the owner's go-ahead.
      - Pressure map on the new reference: the carry hold is now continuous, and 17 % of its contacts are within 10 mm of
        the true board (was 0 %). Carry Fmin ranking −0.12 → 0.43, but the pooled Spearman drops 0.92 → 0.36 (a level
        offset from contacts missing the true surface). Contact-level force needs better than ~10 mm carry poses.
    - No machine running.
  - **N1f (owner "Sure" ~17:29 to the three next steps; CPU prep done 17:50, GPU run waits for a Vast top-up):**
    - `perc2.py`, all off by default:
      - `REC_CONTINUE=1`: after the last accepted frame, `track_one` from the recovered pose on split depth;
      - `REC_BACK=6`: the pass also tries the 6 frames up to `held_at`, without counting for the stop rules;
      - `FP_SEED=0`: numpy seeded per estimator construction, state restored.
    - Pre-registered in `stepN1f_prereg.md` (H-cont1–4, H-seed1–3). Scorer `scripts/score_n1f.py`, tested on a stand-in
      from the N1e outputs. Job `ops/jobs/n1f.sh`, dry-run with stubs (all 21 perc2 calls with the right flags).
    - CPU tests (`scripts/mock_n1f/`), all pass:
      - flags off equal N1e exactly;
      - REC_BACK leaves the forward pass unchanged;
      - continuation call order, depth masking and holds;
      - seeded draw repeats and restores the generator.
    - The simulated seed-0 diameters equal, to 10 digits, values already in the logs:
      - white_pot 0.3632638348, plastic_dish_rack 0.5017664026;
      - so H-seed2 predicts which seeded tracks are bit-identical to step 3 or N1e.
    - Plan: one RTX PRO 6000 box, about 45–50 min, **about $1.1–1.3**. Credit $0.63: needs a top-up first.
    - **18:30 owner topped up $10 ("okay we have 10 bucks go crazy"); credit $10.63.**
    - **18:32 GPU run started:** box 64279869, RTX PRO 6000 WS, British Columbia, offer 58492825, $1.346/h; run
      `20261205-n1f-54eb9c4`. Command: `ops/vast.sh V2D_COMMIT=54eb9c4… SETUP=none DISK=80 create 58492825
      20261205-n1f-54eb9c4 'bash ops/jobs/n1f.sh'`. (Offer 48618648 was gone at create.)
    - **19:15 ep 23 scored early** (the rest of the run is still going), with the pre-registered `score_n1f.py`:
      - **H-cont1 not falsified: physical board 2 is now tracked:** ADD-S median 3.3 mm, centroid > 20 mm in 0.6 % of
        frames. N1e: 16.7 mm and 25.2 %; no recovery: 16.1 mm and 84 %.
      - H-cont2: post-release (243–324) 2.8 mm (N1e 46 mm). H-cont3: frames 145–148 15.1 mm (N1e 98 mm).
      - H-cont4: board 1 3.5 mm, unchanged.
      - Segments: 0–144 3.4 / 149–242 3.7 / 243–324 2.8 mm. The forward accepted frames are identical to N1e's
        (149–242). Early frames 141–144 were accepted.
      - Common-alignment near share 99.4 % (off 69.2 %).
      - ~~With this, all 20 public episodes' objects are tracked by the path metric.~~ **Corrected 19:30:** 32 of 33.
        The ep 11 blue cup still fails: 8.7 mm median, but the centroid is more than 20 mm off in 18 % of frames
        (stacking). It was wrong in October too. Development evidence: the rule was tuned on this episode.
    - **19:25 N1f RESULT** (`docs/research/grasp-vision-2026-12-03/results/n1f-20261205/`): all 7 hypotheses not
      falsified. Repeats are bit-identical with `FP_SEED=0`. No separation and no harm on 18 episodes; every object
      equals its predicted twin. Box self-destroyed 19:18; cost $1.20 (credit 9.43).
    - **19:30 accuracy, start vs now** (`results/accuracy-20261205/`; 20 public episodes, development):
      - Official-style registered AUC: 0.868 (Oct 25 sweep, reproduced exactly) → **0.935**.
        - Ep 23 accounts for +0.044 (new this work: identity fix + N1e/N1f).
        - Ep 0's lid accounts for +0.023 (October's TRACK_GUARD, which the sweep lacked).
        - Every other episode is within ±0.005.
      - Path metric: 29 → **32 of 33** objects tracked; mean ADD-S 7.2 → 3.8 mm.
    - **19:26 N1g launched** under the pre-registered rule: all three flags kept.
      - First box 64286055 (Germany) failed the host check (matmul 36 s); destroyed by hand 19:28, $0.02.
      - Retry `20261205-n1g2-5424f5f` on offer 63065475 (Virginia, $1.377/h), code fd1cfc3 (same code as 5424f5f).
        Uploaded to the store.
    - **~19:40 owner "go ahead":** fix the ep 11 blue cup (fix A on CPU, then fix B on GPU), and test a CPU-only
      policy seeded by the pressure map.
    - **19:46 fix A RESULT** (`results/n2b-20261205/`): the rise clamp fixes the blue cup (0 % of frames over 20 mm)
      but harms the ep 18 dust pan (H-A2 falsified; real lift, rise ratio 0.29). **Not adopted.**
    - **19:52 fix B running:** `MASK_OTHERS=1`, depth-ordered pixel ownership in a second tracking pass (perc2,
      commit 71550277). Pre-registered in `stepN2b_B_prereg.md`. Box 64288928, run `20261205-n2b-7cbd61d`, about
      $1.0–1.4.
    - **19:57 CPU-only policy:** the simulator (FlashCHORD) is in the store's env snapshot (`workspace/v2d`). Fetching
      it here (16 GB at about 100 MB/s) to check it runs on CPU; then a pre-registered test.
    - Credit $8.77 at 19:54, with both boxes running.
    - **20:04 FlashCHORD runs on CPU here.** ep39 zero action, 1 world: copied grasp 0.168, GPU-searched grasp 0.805.
      A warm replay takes 20 s per 16 s of video.
    - **CPU1 running** (`stepCPU1_prereg.md`), 8 perturbed copies each:
      - ep39: copied 0.170, GPU-searched (no RL) 0.787;
      - ep18: copied 0.19 / 0.13, GPU-searched 0.40 / 0.45 (exact copy 0.28).
      - RL on 24 Oct reached 0.999 / 0.992, so **H-C2 (no RL needed) is falsified**, as predicted.
      - The CPU searches are running.
    - **20:17 N1g RESULT** (`results/n1g-20261205/`, $0.95):
      - H-gen1 not falsified: the trigger fired on 2 of 20 eval episodes, both on the spoon.
      - **H-gen2 falsified on ep 33.** Recovery fixed a real spoon track failure (window 0.46 → 0.65 video_fit), but
        `REC_CONTINUE` then lowered the fit after it (0.72 → 0.66).
      - Ep 32 was a false trigger from hand assignment. Nothing was tuned on eval.
    - **~20:16 owner:** try (a) robot fingertips on the pressure-map contact points (new IK) and (b) per-finger
      squeeze from the needed force, again. Being built for CPU, pre-registered as CPU2.
    - **20:36 CPU2 running** (`stepCPU2_prereg.md`, commits e3030e21 + amendment e5a342f7, before any arm ran):
      - New code: `pipeline/pm_targets.py` (contact targets and per-finger forces from the pressure map) and
        `pipeline/pressure_grasp.py` (IK of the robot fingertips onto them; squeeze dq = Jᵀf / kp).
      - Arms A0 copied / A1 IK + uniform squeeze / A2 IK + force squeeze, 8-copy CPU rescore; ep18 first, then ep39.
      - ep18 IK (residuals only): fingertips 1–13 mm from the targets, penetration 1.6 mm; wrist 27–38° from the human
        hand. Targets: all five fingers on each handle, forces 5–18 N.
      - CPU rebuilds of the copied arm: ep39 zero replay 0.229 (floor 0.176), ep18 0.137 (floor 0.619).
    - **N2b box slow:** env extraction ran about 30 min (slow disk; N1g took 4 min). It is progressing, so it is not cut.
      Expect cost above the $1.0–1.4 estimate.
    - **CPU1:** the ep39 CPU search is at generation 17 of 20 with best 0.15, below the copied grasp.
    - **20:58 CPU2 RESULT** (`results/cpu2-20261205/`):
      - **H-P1 falsified:** contact IK alone is not better than copying (ep39 0.164 vs 0.174; ep18 sweeper +0.04).
      - **H-P2:** the force squeeze is +0.09 / +0.12 on ep18 but nothing on ep39. The ep18 gain is less disturbance:
        the pan is left near rest. No arm carries any object.
      - **Why:** the grasps that work for this robot (the October GPU-searched ones) touch 2–11 cm away from the
        human's contacts and lean on the palm. Our IK puts the fingertips on the human contacts (2–10 mm) with the
        palm off.
      - The force squeeze's linear Jᵀf / kp breaks at 5–18 N (up to 0.89 rad, joints clipped, the ep18 pan thumb
        swings away).
      - [H] Next: a grasp chosen for the wrench it resists (robot contacts including the palm, LP-feasible for the
        pressure map's load). Not yet pre-registered.
      - A3 (CPU search from A2, ep18) running.
    - **21:22 CPU2b RESULT** (`results/cpu2b-20261205/`; owner ~21:00 "copy the grasp and also copy the pressure
      points"):
      - A4 (copied wrist + fingers onto the points): ep39 0.168 (A0 0.174); ep18 0.307 / 0.219 (A0 0.203 / 0.137).
        H-Q1 falsified on ep39, holds on ep18.
      - A5 (+ per-finger pressures): ep39 0.167; ep18 0.257 / 0.157. H-Q2 falsified everywhere.
      - **No arm carries any object.** The copied wrist leaves the robot palm 41–83 mm off the object (the human palm
        touched). With the wrist fixed only 2–4 fingers reach their points, and a uniform squeeze curls them past the
        thin handles.
      - Only the October GPU-searched ep39 grasp carries (palm + ring + pinky, 7–11 cm from the human contacts).
        [H] Transfer the load, not the contact layout.
    - **N2b box 64288928 lost** to the stall watchdog at 20:38, mid env extraction (slow disk; no file under the
      watched paths). About $1.09 for nothing. Fix committed (be478897: progress files during extraction). **Not
      re-rented:** waiting for the owner.
    - **CPU1:** H-C1 falsified on ep39 (CPU search 0.167 vs GPU 0.787). The ep18 search was resumed after the
      session's 30-min background limit stopped it.
    - Credit $7.42 at 20:46. No machine running.
    - **~21:24 owner "ok try the load-based grasp then": CPU3** (`stepCPU3_prereg.md`, `pipeline/load_grasp.py`).
      The wrist is chosen by an LP load margin: robot contacts after closing, palm allowed, the pressure map's load on
      our reference.
    - **21:52 ERROR found and fixed (0fa5f7a5):** every CPU2 / CPU2b / CPU3 / A3 8-copy rescore had scored frame 0 to
      hold end + 20, not to the end as pre-registered.
      - Cause: the episode length was read with the system python, which has no pyarrow.
      - CPU1's numbers are unaffected (hard-coded lengths; they reproduce to 4 decimals).
      - All affected arms were rescored on the full window (`results/cpu3-20261205/fullwindow_scores.json`). The
        CPU2 / CPU2b READMEs carry dated corrections.
      - **Only one verdict changes: CPU2's H-P1 on the ep18 pan is now falsified** (+0.046; was "holds at the bar").
        The numbers quoted in the 20:58 and 21:22 entries above are on the short window.
    - **21:58 CPU3 RESULT** (`results/cpu3-20261205/`; full window, 8-copy means for ep39 pan / ep18 pan / ep18
      sweeper):
      - A0 copied 0.171 / 0.127 / 0.134;
      - A6 load grasp 0.149 / 0.150 / 0.145: **H-L1 falsified everywhere**;
      - A7 (+ force design) 0.170 / 0.234 / 0.231: H-L3 falsified on ep39, holds on ep18.
      - **H-L2 holds only in the exact copy.** A6 lifts the ep39 pan through the whole hold (32.7 cm), but 9.8 cm off
        our reference's pose, and the 7 jittered copies leave it on the table.
      - **H-L0 falsified:** the LP margin is at its cap for grasps that carry and for grasps that do not.
      - **Per copy** (post-hoc; "on path" = lifted and hold ADD ≤ 5 cm): no pressure-map grasp (A0–A7) is on path in
        any copy. Only the simulator-searched grasps are: GPU on the ep39 pan 8/8 and ep18 pan 3/8; CPU1's search on
        the ep18 sweeper 7/8.
      - **Conclusion:** four ways of turning the pressure map into a robot grasp (contact locations, forces, both, load)
        do not carry on ep39 / ep18. Grasps that carry come from simulator search with jittered copies.
    - **CPU1 RESULT** (`results/cpu1-20261205/`):
      - H-C1 falsified (ep39 CPU search 0.167 vs GPU 0.787; ep18 0.658 / 0.603 vs 0.397 / 0.455, near the 0.619
        floor). H-C2 falsified.
      - On ep18 the CPU search carries the sweeper and leaves the pan; the GPU search does the opposite.
      - H-P3 falsified (A3 0.538 / 0.523 full window).
      - Search CPU time 870–1530 s per hold (0.5–1.1 vCPU-h).
    - **Open:**
      - the N2b re-rent (about $1.0–1.4) waits for the owner;
      - next pressure-map / policy step to be chosen by the owner (see `results/cpu3-20261205/README.md`, "What this
        means").
Goal (owner): know where to put pressure on the object, for any embodiment. Plan: `docs/research/grasp-vision-2026-12-03/tracking-physics-ideas.md`.
- **Step 1 (CPU):** pressure map + hand-gap detector, `scripts/pressure_map.py`, pre-registered in `step1_prereg.md`.
  Dev 39 done (feasible 0.89, ours vs true-object agreement 0.976, ρ 0.82, Fmin median 32.7 N/kg). Dev 18/24 running;
  then the 12 fresh episodes.
- **23:20 UTC, step 1 RESULT** (`docs/research/grasp-vision-2026-12-03/results/pm-fresh-20261204-a9dda7f/`):
  - the pressure map holds (feasibility agreement with the true object 0.98, ρ 0.93; about 19 N/kg grip median);
  - the hand-gap detector fails: AUROC 0.57, with 5 of 8 failures being identity swaps and centimetre-level hand
    placement.
  - Step 3 is running on box 64148986 (RTX PRO 6000, $1.17/h, about 3.5–4 h).
- **22:38 UTC update:**
  - Step 4 FALSIFIED: locking the object to the hand raises p90 by 16 %; the hand track is about 5× worse than the
    object track.
  - Step 3's 4090 box failed: sm_120-only env build, then out of GPU memory. Destroyed; cost $0.25. A PRO 6000 run
    (~$3.5–4.5 full) is waiting for the owner's OK.
  - Step 1 fresh run is on CPU.
  - Commercial replacements: `docs/research/grasp-vision-2026-12-03/commercial-licences.md`.
- **Steps 2 + 3 (GPU, next):** `ops/jobs/meshtrack.sh`: re-track 20 public episodes with 3 template meshes (v2, v5mix,
  obb box control), GT-free fit-to-video score, then references for episodes 0 and 11. Pre-registered in
  `step3_prereg.md`. Credit $7.76.
- **Step 4 (CPU):** hand–object locking during holds, after step 3.
- Commercial-use check recorded in `components.md` §2.

## 2026-12-04 ~21:30 UTC: hand fit tested on a fresh split: H-fit falsified on physics only; H-prox holds (owner: challenge over, pipeline only)
Owner, 21:1x UTC: "the challenge is gone this is just to improve the pipeline". Goal: better hand poses, contacts and
references, measured on public episodes against mocap. Branch `claude/great-faraday-xvbdpm`.
- **Fresh split (GPU, owner go-ahead "$1–2"):** box 64131240, run `20261204-refsfresh-4b37922` (RTX 4090 NL,
  $0.482/h). It builds mkref references (perc2mc) for public episodes 0 11 13 22 23 26 40–45, reusing the G1 tracks
  and hands of `20261025-g1-022fece`.
  - Inputs needed three hand fixes: the store's `hf download --include` stalled, and single connections ran at
    13–117 KB/s. The fixes are in `docs/research/grasp-vision-2026-12-03/scripts/box/fastpull*_refsfresh.sh`. All
    depth files are sha256 OK.
  - References 0 and 11 were done by 21:10; the rest run two at a time. The box self-destroys when done.
  - Credit was $8.566 before the run.
- **Hand fit (CPU, $0):** `scripts/hand_fit.py`, an articulated delta-skinning fit of the WiLoR hand. Scorer:
  `scripts/score_fit.py`.
  - Dev 18/24/39, frozen setting v2 (`w2d` 4, `tcap_mm` 30), translation-only → fit:
    - LP feasibility 0.774 → 0.935 (MediaPipe 0.813);
    - thumb 0.67 → 0.97 (MediaPipe 0.30);
    - plausible grasp 0.63 → 0.95;
    - image error 38 → 15 px.
  - **Pre-registered** in `fit_prereg.md` (commit 4faaf70), before any fresh-split run:
    - H-fit: feasibility +0.05, plausible +0.10, image guard ≤ +2 px;
    - H-prox: fitted-hand prox10 beats MediaPipe on the physics.
  - Fresh scoring runs per episode as references arrive (`fresh_run.sh`), pooled by `merge_fresh.py`. Expected
    ≈ 22:30 UTC.
- **RESULT (21:30 UTC, `docs/research/grasp-vision-2026-12-03/results/fit-fresh-20261204-4faaf70/README.md`).**
  The box destroyed itself at 21:24; cost $0.77 (credit $7.796).
  - **H-fit falsified on physics only:** LP feasibility +0.030 (needed +0.05; translation-only was already 0.916).
  - Geometry passes widely: plausible grasp 0.565 → 0.872, penetration 28 % → 6 %, image 52 → 18 px.
  - **H-prox holds:** fitted-hand contacts 0.946 vs MediaPipe 0.733 (pitcher handle the exception).
  - Tracking fails on 3 of 12 fresh episodes: 0 lid, 11 cups, 23 boards, all at frame 0.
    - Corrected 21:47: the "4 of 12" counted two scorer artefacts.
    - Elsewhere the path error is 3–5 mm (`docs/research/grasp-vision-2026-12-03/results/trackdiag-20261204/`).
- **Owner, about 21:35:** judge meshes by tracking, not only by shape; what can the hand tell us about the object's
  physics?
  - Answer and plan: `docs/research/grasp-vision-2026-12-03/tracking-physics-ideas.md`
    - A: a path metric (done);
    - B: mesh-by-tracking test, GPU ≈ $1–2, needs the owner's OK;
    - C: hand-gap detector;
    - D: hand–object locking;
    - E: required friction μ_min. Mass cannot be recovered from motion alone.
  - Steps C and E run first, on CPU, $0.
- **Next (pipeline), owner's call:**
  - (1) build references from fitted-hand contacts and compare `qa_ref` / contact_retarget stats on these 12 episodes;
  - (2) look at the pitcher-handle failure;
  - (3) object tracking on episodes 0, 11, 13, 23.

## 2026-12-03 ~21:30 UTC: new direction (owner): a vision model for grasp type, contact and pressure — PLAN, $0
Plan: `docs/research/grasp-vision-2026-12-03/README.md` (+ three literature reviews and `feix_taxonomy.csv` there).
Branch `claude/great-faraday-xvbdpm`. CPU only, nothing rented.
- **Data [M]:**
  - no grasp, contact or pressure labels anywhere in the challenge data;
  - Track 3 has no hand data;
  - **Track 2 tier 1** has SOMA-X bodies with 25 finger joints per hand plus a tracked, scanned object in each of 30
    episodes. Fingers are articulated and close with object motion (median r 0.43); the thumb barely moves (median
    spread 0.07 rad).
- **Literature [L]:**
  - contact: HACO-type per-vertex classifiers reach F1 0.56–0.67 on held-out egocentric data;
  - grasp type: no egocentric Feix labels at scale. Hands23 is coarse (7 classes, 56 % in the wild); HOGraspNet has 28
    instructed classes;
  - pressure: no metric bare-hand labels on real objects; learned force tracks real force at r 0.3–0.5; physics with
    known mass gives 1–2 N.
- **Proposed model:**
  - Stage A, contact: HACO, then a fit to our tracked mesh;
  - Stage B, grasp: factorised heads, with Feix-17 and a hook label;
  - Stage C, force: friction LP lower bound × human margin, with an EgoTac prior for the split between fingers.
  - Ten pre-registered tests.
- **Owner decisions pending:**
  - licence use (almost all inputs are non-commercial);
  - MANO registration;
  - P1 zero-shot pilot go-ahead, about $6–9, including permission to run third-party model code on the box (the
    sandbox here refused SOMA-X);
  - dataset forms;
  - 300–500 labelled crops;
  - object masses.
- **P1 pilot, MANO-free part, done (2026-12-04 ~00:00 UTC; RTX 4090, about $0.9; outputs in the HF store
  `runs/20261203-gcpP1-7819f8a/`):**
  - **T1:** fingers and palm touch in 99.3 % of carry frames. **The thumb touches in 85 % of lifted holds**, so the
    thumb doubt is falsified: Track 2 gives thumb contact labels too.
  - **EgoTac zero-shot:**
    - Track 3: contact AUROC 0.83 (moving vs rest); force does not follow motion (ρ 0.05);
    - Track 2 third-person video: chance level.
  - **Hands23:** at first blocked by the weights host's expired certificate; run later (see below).
  - **Bug found and fixed:** SOMA-X bodies are Y-up and need a 180° rotation about X into the Track 2 OpenCV world.
  - **Next:** the MANO stage (WiLoR + HACO on Track 3, C1–C3).
    - MANO files are in the store (`weights/MANO_*.pkl`, owner, 2026-12-04).
    - Job `ops/jobs/gcp_p1_mano.sh` and scorer `scripts/score_c1_mano.py` are written and code-tested on fake data.
    - C1 / C3 are pre-registered on 8 public thin-object holds (README §6); C2 (contact LP) and P3 (EgoTac force rank)
      too, in `scripts/score_c2_lp.py`.
    - **Done (2026-12-04 17:27 UTC; box destroyed, 0 instances; $0.80 incl. the stuck first box; credit $8.91).**
      Run `20261204-gcpP1mano2-717e879`. Results: `results/p1mano-20261204-gcpP1mano2-717e879/README.md`.
      - **C1 falsified (narrowly, part ii):** 49.2 % of contacts within 10 mm of the surface (threshold 50 %).
        - Part (i) passes (thumb share 0.99 vs 0.30).
        - The "74 % false contact on far hands" reading was withdrawn (post-hoc): those hands mostly rest on the
          untracked table. In the air, 9 of 20.
      - **C2 falsified:** LP feasibility 0.77 (HACO) vs 0.81 (MediaPipe).
      - **C3 not falsified:** stereo wrist placement matters (0.49 vs 0.09 within 10 mm).
      - **P3 falsified:** median ρ −0.25.
      - Per README §7, P2 as designed does not go ahead. The redesign needs the owner's call.
      - The job file now includes the hand fixes this run needed (commit c43b9a7).
  - **Hands23 done (2026-12-04 18:26 UTC; box destroyed, 0 instances; $0.30; credit $8.61).** Run
    `20261204-gcpP1h23-24ffba0`. Results: `results/p1h23-20261204-gcpP1h23-24ffba0/README.md`.
    - Weights: the owner accepted the unverified download. The verified attempt was refused (expired UMich cert). The
      file loaded weights-only, and all 586 tensors match the model. sha256 b3d2ff96…f723c is pinned. The file is in
      the store's `weights/`.
    - **Track 2 third-person video:** contact vs the SOMA-X 10 mm reference: F1 0.72, accuracy 0.74, κ 0.48
      (post-hoc). "Always contact" scores F1 0.67, and EgoTac is at chance. This is the first usable zero-shot contact
      signal on Track 2. Per-episode κ ranges from 0.08 to 0.94.
    - **Track 3 egocentric:** recall 0.96 and precision 0.63 against the motion proxy (κ 0.28). In the 8 C1 holds the
      holding hand is in contact in every frame, mostly Pre-Pris.
    - It does not change the MANO-stage conclusion: C1 failed on vertex placement, which Hands23 does not give.
    - P1 total: about $1.98, against the $6–9 estimate. **The P2 redesign is the owner's decision.**
  - **Step 1 of the redesign done (2026-12-04 ~19:27 UTC, CPU, $0).** Results:
    `results/gate-20261204-8865505/README.md`. Breakdown and ranked modifications: `components.md`.
    - **H-gate falsified on the thumb** (test episodes 2, 12, 21, 27, 31).
      - Gated contacts: 0.84 on the surface; physics 0.86 vs MediaPipe 0.75.
      - Thumb hold median 0.51 vs 0.83.
      - Plain proximity of the placed MANO hand does as well: **HACO's labels add nothing measurable**.
    - Post-hoc: the hand pose / placement limits (oracle 0.57–0.67), worst where our stereo hand had no depth.
    - **H7 falsified:** EgoTac force does not follow load (ρ 0.08). Force must come from physics + masses.
    - **Next (owner):**
      - (1) GPU go-ahead, about $1–2 [E], for our perception on the 12 public episodes without references, to get a
        fresh test split;
      - (2) the CPU articulated stereo-anchored hand fit, built on dev episodes only;
      - (3) FAH zero-shot: licence decision;
      - (4) object masses for the force estimate;
      - (5) labelled crops for grasp type.
- **Public datasets (2026-12-03 ~22:15 UTC):** verified catalogue in
  `docs/research/grasp-vision-2026-12-03/datasets.md`.
  - Contact: EPIC-Contact, HOT3D, TACO, HRDexDB (pots, pans, rack, with masses).
  - Grasp: Hands23, HOGraspNet (form), Yale / MeganePro.
  - Force: EgoTac weights, EgoTactile, TouchScale.
  - Sizes: pilot ≈ 8–12 GB; wave 1 ≈ 150–170 GB.
  - Owner actions in its §7.

## 2026-10-30 ~06:40 UTC: batch 2 generative probe done ($4.36, box destroyed; results [D])
Report: `docs/research/mesh-2026-10-26/results/gen-probe/README.md`. Code: `docs/research/mesh-2026-10-26/gen/`.
- Five generators were run on our crops and posed views; 104 one-shot scan scorings. Mean CD-O over 10 objects:
  - SAM 3D 0.501 and Pixal3D-MV 0.490 (each beats library_v3 on about half the objects);
  - Hunyuan3D-2.1 0.602, TRELLIS.2 0.594, TripoSG 0.984;
  - library_v3: 0.477.
- Oracle best-of-generated per object: 0.315; beats our best hand-built only on the pot and the blue cup.
- Pose side is worse (generated meshes ADD 10-29 mm vs library ~6 mm).
- The GT-free selector is too weak (Spearman 0.46).
- No submission change. SAM 3D access is approved. Its 12.4 GB of checkpoints sit in the HF store under the run
  folder and can be deleted.

Also read `docs/context-and-decisions.md` for the owner's goals, preferences and earlier answers.

## 2026-10-30 ~06:45 UTC: PACK 7 UPLOADED (owner-approved) — AUC 0.81460, our best, but 7th: the field moved
- Pack 7 = pack 6 + eval 33 from arm B. AUC 0.81460 (+0.0007), RPE 3.932, MPPE 2.921, SP-SR 0.85, MP-SR 0.65.
- AUC board: 0.940 / 0.931 (DDD) / 0.883 / 0.870 / 0.860 / 0.856 / **0.8146 us** / 0.773. 5th needs ≈ +0.046.
- Small variance swaps cannot close this; large levers only (reference side, spoon, eval 10).
- ~08:10: GT-free depth audit FALSIFIED (AUROC 0.600 < 0.65; fragile): depth cannot flag our typical 2–3 cm
  reference errors, so it does not justify reference/spoon spend. Running: eval-1 official confirmation (58370419),
  worst-5 videos (58363797).

## 2026-10-30 ~06:20 UTC: eval-1 carve passes on the training box; pack-7 candidate built (NOT uploaded); plan written
- **Eval 1 (placement carve, standard learner):** seed 43 0.931 ± 0.006 (10 draws, training box), seed 42 0.885 ± 0.050;
  rule mean ≥ 0.852, sd ≤ 0.239: pass. Needs an official-evaluator confirmation (N = 20, ≈ $1.6, rule pre-registered
  in the work log 06:20), because the training box showed 0/10 bad draws for policies the official evaluator fails
  5/22 times. Job prepared and verified on CPU first (workflow wf_02052244-fe2).
- **Leaderboard scoring (kit `AUC.py`):** the submitted trajectories are scored as they are, nothing is re-run. So
  pack 6's lucky draws are banked; swaps (eval 33, eval 1) add ≈ +0.0003 to +0.0007 [estimate]. Their larger value
  (≈ +0.007 [estimate]) appears only if the organisers re-run checkpoints at validation (unknown).
- **Pack-7 candidate** `results/submissions/20261030-track3g-candidate/` (pack 6 + eval 33 from arm B; sha 137c8687…;
  integrity and provenance verified). **Not uploaded; the owner decides.**
- **Plan:** `docs/research/work/next-steps-2026-10-30/PLAN.md` (owner decisions: ask organisers about re-runs; one
  upload, pack 8 or 7; insurance retrains only if re-runs count).
- Spend this session: $27.27 actual of $45. 0 boxes running.

## 2026-10-30 ~04:50 UTC: eval-33 candidate CONFIRMED (0.934 ± 0.008, 10 draws); eval-14 carve failed
- **Eval 33:** arm B's checkpoint passes the pre-registered rule (needs ≥ 0.884, sd ≤ 0.137) against the packed
  policy's H5 0.854 ± 0.137. Candidate for the next pack; **the owner decides any upload** (nothing sent).
- **Eval 14 carve:** both seeds fail (0.617 ± 0.236, 0.579 ± 0.099 vs bar 0.645). Packed eval-14 policy stays.
- **Running:** eval-1 carve retrain, 2 seeds (boxes 58340108/118), results ≈ 06:00–07:00 UTC; rule mean ≥ 0.852,
  sd ≤ 0.239.
- Spend this session: $21.28 actual + ≈ $11 planned of $45.

## 2026-10-30 ~03:30 UTC: recipe arms inconclusive; packed recipe stays. Carve retrain running; eval-33 confirmation
- **Recipe arms** (A control vs B CURR_SCALE 0.4 vs C ball kd 2, 5-eval means): no signal and no falsification for B or
  C by the pre-registered rule, so no second seed. Details: work log 30 Oct 03:25.
- **Eval-33 candidate** (B's checkpoint, 0.923 ± 0.013 on 5 draws): 10-draw confirmation box, rule fixed beforehand
  (mean ≥ 0.884, sd ≤ 0.137). A fresh retrain alone (A: 0.906 ± 0.058) also beats the packed policy's H5 mean 0.854.
- **Running:** carve retrain batch (evals 1 and 14, 2 seeds each, NREP 10; boxes 58340108/118/125/131, results
  ≈ 06:00–07:00 UTC). Rule: eval 1 mean ≥ 0.852 and sd ≤ 0.239; eval 14 mean ≥ 0.645 and sd ≤ 0.199.
- **Refine stage:** S2 (0.545-frame timing advance) adopted on public data (+0.006, 17/20); S1/S3 rejected, S4 neutral.
- Spend this session: $16.90 actual + $19 planned of $45. Nothing sent to Kaggle.

## 2026-10-29 ~23:15 UTC: H5 done. Pack 6 was lucky; true expected ≈ 0.78 on the leaderboard
- **10 fresh draws per packed checkpoint:** mean of means **0.8755** vs packed 0.9164. A re-run of today's policies
  ≈ 0.78 AUC on the leaderboard (estimate, transfer 0.74–0.78). Summary: `docs/analysis/h5-20261029/h5_summary.json`.
- **High-variance episodes:** 1, 14, 25, 30, 33. Re-seed/retrain candidates by the pre-registered rule: **1, 14, 30,
  33**. Three of them (1, 14, 30) have reference collision causes, so placement collision copies come next.
- **Running:** recipe arms A/B/C (control, CURR_SCALE 0.4, ball kd 2) on ep12 / eval 32 / eval 33; refine-stage
  build (CPU). Spend so far: $2.45 actual + $13.50 planned of this session's $45.

## 2026-10-29 ~21:30 UTC: owner topped up $100 (credit $103.51); this session owns GPU launches overnight
- **Owner's instructions:**
  - full autonomy overnight to improve the algorithm and pipeline;
  - **nothing to Kaggle without approval**;
  - check changes on public episodes now and then.
- **Session:** `claude/focused-pascal-2nz9s1`, now merged with `main-bsky37` (2bb20e3).
  - Carry-control research is in note 26 (`docs/research/notes/26-carry-control-force.md`).
  - The reference audit tool is `pipeline/audit_ref.py`.
- **Coordination:**
  - this session is the only GPU launcher tonight; the main-branch session (blocked on the top-up) stays paused;
  - the mesh session (`bold-albattani`) is CPU-only;
  - spend ledger: `ledger/spend.jsonl` in the HF store.
- **Budget split** (owner, ~21:45 UTC: "give mesh session vast credits"):
  - this session ≤ $45;
  - mesh session (bold-albattani, session_01W8Softjo2xx7o6ofSiheuQ) ≤ $25, informed by message with the ledger
    protocol;
  - reserve ≥ $30 for the owner's review.
- **Plan, in priority order:**
  1. H5: 10 more evaluations of all 20 packed checkpoints.
  2. Fixes for the verified reference defects, validated on public twins against GT (CPU), then retraining.
  3. Recipe tests: curriculum end stage (`CURR_SCALE`) and ball-wrist damping, with a same-code control.
  4. Spoon proxy check.
  5. Eval-10 task-side change, tested on its public twin (ep11) first.
- Choice rules are pre-registered in the work log before each batch.

## 2026-10-27 ~06:15 UTC: eval-10 zero-start test falsified; waiting for the owner's top-up
- `20261027-e10Z-aa7b5f8`: 0.4459 (5-eval) < gl10A2 0.4539, so eval 10 is unchanged; box destroyed. Credit $3.52,
  0 boxes.
- Best leaderboard: 0.81391 (pack 6), 5th; DDD 0.827.
- Eval 10 is parked: RL avoids the stack from ≈ 1M steps whatever the start (work log 27 Oct). A retry needs a
  task-side change (relaxed termination in the nest phase, or more clearance).
- After the top-up (owner): placement carves for 14 / 28 / 30 / 1; 10 evaluations of all 20 packed checkpoints
  (robustness review H5, ≈ $2); spoon proxy measurement (CPU).

## 2026-10-27: eval-10 zero-start test running (last of the credit); top-up pending
- `20261027-e10Z-aa7b5f8`: residual actor head with a zero-initialised mean (`zero_dense`), exploration 0.05,
  frozen-variant plan, carved cups. ≈ $1.5. Rule pre-registered (work log, 27 Oct).
- 05:20 UTC: its first training failed at start (STEPS not divisible by 4096; fixed) and its push failed (store.sh bug
  from 26 Oct; fixed). Training restarted on the same box with the finished plan (REUSE_REF=1); results ≈ 06:00 UTC.
- Best leaderboard: 0.81391 (pack 6), 5th; DDD 0.827. Credit ≈ $6.8 before this box.

## 2026-10-26 ~17:15 UTC: SIXTH SUBMISSION — Track 3 AUC 0.81391 (our best); DDD 0.827 still 4th
- Pack 6 (`results/submissions/20261026-track3f/`): pack 5's rollouts (eval 10 gl10A2, eval 32 s46) with eval 20's
  pitcher mesh reverted.
- Today's failed ideas, all recorded:
  - the eval-10 stack (rim collision, learned avoidance from the first checkpoint);
  - the early-checkpoint test;
  - the interruptible seed race;
  - the pitcher mesh swap (−0.0045).
- Credit ≈ $12; 0 boxes. Open levers: eval-10 training start (zero-residual init / lower exploration), placement
  carves, spoon proxy measurement (robustness review).

## 2026-10-26 ~15:35 UTC: push to beat DDD (0.827): three boxes running
- **Pack 5** (`20261026-pack5-526918b`):
  - eval 32 = s46, eval 10 = gl10A2;
  - eval 20's submitted pitcher → our lathe reconstruction (`meshes/library_v3p`; twin ep21 registered 0.776 → 0.874
    with the same rollouts);
  - then upload.
- **Eval-10 early-checkpoint test** B′ / C′ (`20261026-e10B/e10C-6762f80`), results ≈ 16:30 UTC; a pack 6 if one
  wins.
- Mesh-swap tests: only the pitcher gains (`docs/analysis/meshswap-20261026/`).

## Mesh session status entries (branch `claude/bold-albattani-6qmxsv`, merged into main 2026-10-30)

## 2026-10-27 ~13:30 UTC: building the A+B mesh engine (CPU, $0); research verdict: generic-only route failed
- **Owner wants:** A (generic automatic engine) + B (agent-authored part programs per object), with minimal CD-O
  against the public scans. Selection stays GT-free, and oracle numbers are reported separately.
- **Research workflow `wf_c5cfe08d-5e2` (work log 13:20):** both generic-only probes were refuted (pot structure, dust
  pan), and the GT-free gate was blind to a missing wall.
- **Stage 1 running:** `wf_31952e44-35c` builds `docs/research/mesh-2026-10-26/autokit/`:
  - loader;
  - per-frame refinement;
  - thin shell;
  - part DSL;
  - gates v2;
  - integration, then audits.

  Stage 2 follows: authoring, GT-free selection, one pre-registered scan round.
- **Correction:** under the owner's 22 Oct decision (eval meshes re-fused per eval episode), new eval meshes need eval
  depth (≈ $2–4 GPU, owner go-ahead). The 07:10 "no eval depth needed" holds only for a pack swap of public-built
  meshes.
- **Deadline:** the owner handles the leaderboard freeze (13:40); do not plan around it.

## 2026-10-27 ~07:10 UTC: kit-of-parts meshes done (CPU, $0, branch `claude/bold-albattani-6qmxsv`)
Report: `docs/research/mesh-2026-10-26/README.md` §9. Pre-registered rules and all results are in the work log.
- **Passing objects:** white pot, lid and dish rack now beat library_v3 on the public scans [D].

  | Object | CD-O (cm) | ADD (mm) | Flips |
  |---|---|---|---|
  | Pot | 0.437 → **0.342** | 6.7 → 3.05 | 0/8 |
  | Lid | 0.421 → **0.220** | 8.1 → 4.46 | 0/6 |
  | Rack | 0.555 → **0.456** | 6.0 → 5.37 | 0/7 |

- **Boards fail.**
  - Board 1 flips on 1 of 6 seeds.
  - Board 2's ep23 track looks like board 1.
- **Leak found and removed.** My brief gave the builders scan-measured thicknesses. A pre-registered clean-up re-ran
  the lid and rack over 1.5 / 2.5 / 4.0 mm. Both pass at every value. Fidelity, which uses no ground truth, also
  dropped the scan-informed upright cup holder.
- **Eval:** the meshes come from public episodes like library_v3 and share its frame, so they need no eval depth.
  Swapping pot, lid and rack ≈ CD-O 0.402 → 0.367 [E].
- **Owner decision:** swap only the packed mesh ($0, frames match), or also the simulator copy (GPU re-run of the
  affected eval episodes)?
- **Still pending (owner):**
  - eval depth run (≈ $2–4, for cup lathes on eval);
  - WeVisOne test (≈ $1–1.5);
  - generative probe (≈ $4–8, plus code permission).

## 2026-10-26 ~16:40 UTC: mesh accuracy research round (branch `claude/bold-albattani-6qmxsv`, CPU only, $0)
Report: `docs/research/mesh-2026-10-26/README.md`. Also there: ledger of all past mesh work, three literature
reviews, scripts and results.
- **Why it matters:** CD-O ours 0.402 cm against leaders 0.112–0.154. The same mesh registration sets the body frames
  of all five pose boards.
- **Measured [D]:**
  - Our stereo points along our own tracks lie a median 0.85–1.9 mm from the scans and cover 60–90 % of most objects
    (rack 28 %). The 4 mm binary-blur mesher discards that accuracy (walls 12–20 mm against real 2–4 mm).
  - The scans are thin double walls and **partial** (no deep inner cup wall). CD-O's RMS-radius scale fix punishes a
    wrong area distribution: blue-cup lathe 0.382 as scored vs 0.316 at true scale.
- **New method (GT-free), `lathe_obs.py`:** a thin-walled lathe fitted to observed points.
  - Blue cup 0.523 → **0.291** (ep21; ADD 10.0 → 4.1 mm, 0/7 flips). Ep22: 0.364. Merged: 0.396 (fusion hurts again).
  - `obs_fidelity.py` (GT-free) picks the right episode.
  - Pot not yet: 0.413–0.468 vs 0.437 (inflated handle).
  - Screened Poisson on raw points fails (≈ 1.0).
- **Generative models (SAM 3D, TRELLIS.2, Hunyuan3D) were never tried.** Crops are ready (`crops.py`).
  - The sandbox blocked running third-party model code here.
  - SAM 3D gives HF 403 (token lacks the gate).
- **Owner decisions needed:**
  - (1) permission to run third-party generative model code;
  - (2) request SAM 3D access and give the token gated read;
  - (3) GPU probe P1, ≈ $4–8 (ceiling $12), on a box separate from the eval-10 boxes;
  - (4) licence choice (Hunyuan excludes EU/UK/KR).
- Nothing in the submission pipeline was changed.
- **~18:30 UTC eval meshes:**
  - Page: https://claude.ai/artifact/TSEF4dCCSRdErBcfCPR2Ex (submitted eval meshes in 3-D, overlays on the eval
    videos, public comparisons).
  - New-method eval meshes need eval depth, which was never cached: `ops/jobs/eval_perc.sh`, ≈ $2–4, owner
    go-ahead. Single-frame (frame-0) lathes fail on public data (1.1–1.3 cm, flips), so they are not used.
  - **Found:** the submitted white-pot mesh (6 eval pairs) has an open base, a ≈ 4–5 cm hole; the eval-10 beige cup
    has an open base; the pitcher is see-through. Simulator impact not checked.

## 2026-10-26 ~15:25 UTC: eval-10 check done (CPU); one small GPU test proposed
- Cause: every learner learns to avoid the beige cup. The open-loop plan carries it, but the cup hits the blue cup's
  rim (6–7 cm misalignment in the simulation) and is flung after release.
- `docs/analysis/ev10-stack-20261026/README.md`. New tools, off by default: `grasp_lock.py --rest_below_cm`,
  `wrist_ilc.py --hold` (object-level ILC). Best CPU replay 0.632, not robust (0.42–0.54 under ±3–6 mm jitter).
- Zero action of the frozen-variant plan: 0.663 vs submitted 0.447. A zero-residual policy is not used: the kit asks
  for a trained policy (22 Oct rule).
- Proposed, not rented: eval 10 frozen variant with checkpoints every 1M steps for 20M (curve includes near-plan
  checkpoints), ≈ $2. Credit $17.29, 0 boxes.

## 2026-10-26 ~13:20 UTC: batch done; eval-10 grasp-lock idea falsified; eval 32 → s46 (small)
- Eval 10: grasp lock on the carved cups never lifts a cup (A 0.454, B 0.438; current 0.452). Rule winner A by 0.002.
- Eval 32: seeds 44–46 → s46 0.803 vs s42 0.779 (rule winner s46).
- Both winners wait for the next pack (together ≈ +0.001 AUC, estimate). Credit $17.29, 0 boxes.
- Robustness review running in session_012XqAPiLToh4uBKNWqzx3bV (`docs/analysis/robustness-review-20261026.md`).

## 2026-10-26 ~11:35 UTC: five boxes running (owner go-ahead), on demand
- Eval 10, grasp lock on the carved cups (SF=0, PIECES ev10): `20261026-gl10A2-5e0e100` (eval_both variant) and
  `20261026-gl10B2-5e0e100` (frozen variant).
- Eval 32, frozen recipe, seeds 44 / 45 / 46: `20261026-fr32s44b/45b/46b-5e0e100`.
- ≈ $10.5 together, results ≈ 12:50 UTC. Choice rules pre-registered (work log, 26 Oct). Then pack 5 and upload.
- Interruptible boxes were paused within ≈ 10 min, so the seed race on interruptible is not viable today.

## 2026-10-26 ~11:00 UTC: FOURTH SUBMISSION — Track 3 AUC 0.81056, 5th (DDD passed us at 0.82716)
- Pack 4 (`results/submissions/20261026-track3d/`):
  - carved collision copies with the standard learner: eval 10 (s43; s42's chosen checkpoint was pruned) and eval 25
    (s42);
  - eval 33 = frozen seed 43;
  - 3/5/15/16 restored to pack 2's seed-43 rollouts.
  - Our mean 0.912. Boards: SP-SR 0.85, MP-SR 0.65, RPE 4.03 cm, MPPE 2.94 cm.
- Gaps: 4th DDD 0.827 (+0.017), 3rd 0.865 (+0.054). 0 boxes running.
- Open owner decisions: seed race pilot (interruptible, ≈ $10–12, `docs/research/seed-race-20261026/`); next levers in
  `docs/analysis/episode-scoreboard-20261026.md`.

## 2026-10-26 ~09:45 UTC: eval 25 → carve s42; eval 32 keeps s42; eval 10 / eval 33 still running; seed race proposed
- Waiting: eval-10 carve s42 / s43 and eval-33 frozen s43 (≈ 10:30 UTC), then one pack and upload.
- Owner question on many seeds: analysis and proposal in `docs/research/seed-race-20261026/README.md` (level at 40 %
  predicts the final, R² 0.79; one cut at 40 %; ≈ $12–13 per episode for 8 seeds). Not rented; needs the owner's go.

## 2026-10-26 ~07:35 UTC: batch running (owner go-ahead); forensics delivered
- Running (credit $41.63 at launch):
  - eval-25 slot carve, standard learner s42 / s43 (57773973 / 57773975), results ≈ 09:30 UTC;
  - eval-10 hybrid cups, standard learner s42 / s43 (57781951 / 57781953), ≈ 10:15 UTC;
  - frozen recipe s43 for 32 + 33 (57781954), ≈ 09:30 UTC.
- Choice rules pre-registered (work log 26 Oct). Then one pack with
  KEEP_RESULTS="20261025-pack3-3758189 20261025-pack2-46b8389" (restores the seed-43 rollouts of 3/5/15/16) and upload.
- Forensics: `docs/analysis/forensics-20261026/README.md`; 20 videos sent to the owner (store
  `runs/20261026-subvid2-d9c3f7d/results/sub_videos/`).

## 2026-10-26 ~07:20 UTC: forensics running; packing bug found; eval-25 carve retrains running
- **Bug:** the third submission packed the FIRST pack's seed-42 rollouts for evals 3, 5, 15, 16 (not the rule-chosen
  seed-43 ones): pulled old submission folder + `cp -n`. ≈ −0.005 Track 3 (estimate). Fixed in pack_eval.sh (empty
  folder + sha check); the next pack restores them.
- Running: eval-25 carve retrains (57773973 s42, 57773975 s43; results ≈ 09:30 UTC); video box 57776867
  `20261026-subvid2-d9c3f7d` + follow-up for 3/5/15/16.
- Forensics report draft: `docs/analysis/forensics-20261026/README.md` (score split, per-episode causes, hull census,
  hidden losses, ranked plan). Eval-10 hybrid cup collision copy built and CPU-tested (`meshes/carve/ev10/`); GPU
  rerun not yet proposed to the owner.

## 2026-10-26: eval-25 slot carve passes both CPU tests; GPU rerun proposed (not rented)
- `pipeline/interaction_carve.py slot` cuts the boards' slots into the SIMULATOR collision copy only (the submitted mesh
  is unchanged), from our own identity-correct eval-25 reference: 21 + 11 convex pieces in `meshes/carve/ev25/`.
- CPU proxy (MuJoCo, board 2 dragged along the reference): board 2 at assembly 1.17 cm / 103.7° (today's shapes)
  → **0.06 cm / 0.5°** (cut). Collision overlap 11.8 → 0.17 cm³.
- FlashCHORD's own physics (`tools/carve_fc_test.py`, Newton/MuJoCo Warp CPU, dt 0.01, gravity, both boards
  spring-driven): board 2 relative to board 1 **7.47 cm / 47.9° → 0.12 cm / 0.4°**.
- Proposed: `ops/jobs/carve_rerun.sh` eval 25, seeds 42 + 43, ≈ $8–10, choice rule pre-registered in the work log
  (26 Oct). Credit $47.20. Next CPU work: eval 10's cup collision copy (lathe / cavity).

## 2026-10-25 ~23:10 TRT: THIRD SUBMISSION — Track 3 AUC 0.78893, 4th (was 0.58252, 9th)
- All six boards (agent upload; receipt `results/submissions/20261025-track3c/`):
  - AUC **0.789, 4th**: 1–3 are 0.932 / 0.884 / 0.865; 5th is SRL at 0.752.
  - SP-SR 0.80 (5th, tied), MP-SR 0.60 (4th), RPE 4.59 cm (4th), MPPE 3.29 cm (4th), CD-O 0.402 cm (11th).
- **What changed** (GT-free choices, rules fixed before results):
  - standard learner on evals 1, 19, 25, 28, 30;
  - references rebuilt with the track guard for 8, 14, 20, 32, 33;
  - the frozen recipe won 32 and 33;
  - eval 25's boards are named correctly;
  - eval 20 has the arc foot (twin 0.657 → 0.772);
  - eval 8 uses the v5 beige cup.
- **Left as before:**
  - eval 10 (stacked cups: njmax overflow, about 15× slower simulation; needs the blue cup's cavity carve);
  - 3, 5, 6, 15, 16, 35–38.
- **Cost:** ≈ $54.6 of the $100 top-up; credit $47.20; 0 boxes running.
- **Next candidates (not started):**
  - eval 10's collision cavity carve;
  - second seeds for the bimodal episodes (25, 33);
  - 3 and 16 with the standard learner;
  - the parked lathe meshes for CD-O (owner decision on the organiser question).

## 2026-10-25 ~18:10 TRT: owner topped up $100 → pre-registered eval rerun batch running (9 boxes, ≈ $13.4/h)
- **Running** (code ee7ba8e / 02de0c7; details and instance ids in the work log, 25 Oct ~14:55 UTC):
  - `eval_both`: 8 + 10 (library_v3x), 14 + 20, 32 + 33;
  - `std_learner`: 1 + 16, 19 + 28, 30;
  - ep21 arc-foot twin: SF_ARC=0 vs SF_ARC=1, which decides whether eval 20's rebuilt policy is used;
  - **eval 25 with the board identity repair** (`ops/jobs/eval_idfix.sh`). Its stored reference had the two boards
    swapped and one turned 180°. The GT-free knob rule is ported to `pipeline/identity_fix.py` and reproduces
    approach 1 on eval 25 and public ep24.
- **Next:** collect the choices, then pack with `KEEP_RESULTS=20261025-pack2-46b8389` plus the PICKs, upload the five
  pose boards and CD-O, and read the ranking. Est. ≈ $50 in all; ≈ $50 is left for a second round chosen from these
  results.

## 2026-10-25 ~13:45 TRT: contact slot names fixed (mkref column, analysis scripts, report corrections)
**Branch:** branch `claude/inspiring-mendel-lbgp9e`, started from `main-bsky37` 53929d0. Merge it into the working
branch; T2/P1 ran there in parallel.

**Owner's choice:** mkref writes a new `contact_slot_names` column (PROBE_SITES + 'palm', one name per contact slot) in
`loaded/` and `processed/`; `mano_link_names` is unchanged.

**Compatibility:**
- Checked [C] against the evaluator-pin source (8c778f90): FlashCHORD `load_reference` ignores columns it does not
  name; the kit's `from_parquet` drops them; E2S keeps the kit class.
- Round trip on the ep12 reference [M]: identical contacts, wrists and fingers through `load_reference`
  (`tests/test_contact_slots.py`).
- The first real mkref run after this commit is the end-to-end check: its VALIDATION step runs `load_reference`.
- Training is unaffected: FlashCHORD and our pipeline use any-slot activity only.

**Analysis code:**
- Slots are labelled through `tools/contact_slots.py`. The column is used when present; older mkref references fall
  back to the mkref order; anything else is refused.
- Fixed: `human_grasp_census.py`, `contact_plot.py`, `mano_where.py`, `mano_contacts.py`, `refload.py` and
  `human_board.py`.

**Reports:** the biomech (§0, §0.2, §9.2), plates (§3), boards (§2.2) and starts (§2.2, §3.2, §4.2) reports carry dated
notes with corrected tables. Every old number was first reproduced exactly; the corrected outputs are new files.

Corrected readings [M] (our perception, no GT):
- ep2 lid: palm 0.00 (the old "palm 0.76–0.80" was the thumb tip).
- Pot handle: the palm is at the far end, the thumb nearer the pot.
- Pitcher: palm 0.92–0.93.
- Plates, boards and sweepers: perceived thumb 0.03–0.35 (ep39 pick-up 0.51).
- No measured thumb-vs-finger opposition.
- The F4 "palm on the knob" lid design and the "like the human's clamp" claims now rest on mechanics only.

## 2026-10-25 ~12:45 TRT: owner's approaches researched; grip portfolio + event anchoring built; CPU tests running
**Research (CPU/web, `docs/research/approaches-2026-10-25/`):**
- Approach 1, meshes from motion: carve only the simulator collision copy (slots, nesting, start overlaps), never the
  submitted mesh. Big side finding: our eval-25 board identities look swapped, so that episode is near zero vs truth.
  The GT-free identity rule (marker knobs vs frame-0 video) is a prototype; rerun eval 25 (≈ $4–6).
- Approach 2, primitives: lathe fits help the blue cup and pot on CD-O (0.523 → 0.307, 0.437 → 0.319 cm, diagnostic
  vs public scans; board CD-O ≈ 0.405 → ≈ 0.33 if adopted) and give the beige cup a flat base. Boards, pitcher, lid,
  rack and plates are not fixed by primitives.
- Approach 3, grasp taxonomy: a type classifier on our hands does not work (noise); the owner's phase model and a
  try-every-grip portfolio scored in the simulator do. Training steps: more steps rarely rescue a low start
  (`training-steps.md`).
- Contact slots in references are in mkref PROBE_SITES order, not `mano_link_names` order (older audits mislabelled).

**Built (default off, recipe unchanged):** `grasp_lock --events 1` (load before lift-off, release at the placement;
`pipeline/object_events.py`), `pipeline/grip_types.py` (board clamp long/short, platform; thumb on top because the
Sharpa thumb cannot reach the fingertips), `grasp_evolve --from0 --f1 --cvar --push_cm --rescore`,
`tools/grip_portfolio.sh` + `grip_choose.py`, `tools/cpu_glock_zero.sh`, `tools/window_score.py`.

**CPU tests (pre-registered at cb86b5b):** T2 event-anchored windows **FAILED** (0 of 4 twins improved; not adopted).
P1 grip portfolio on ep24 board 1 **not falsified**: short-end clamp worst-quartile 0.475 vs copy 0.321, but it lifts
the board only 4.9 cm by f30; the GPU A/B after fine-tuning (≈ $8–12) decides adoption.

**GPU batch (25 Oct ~18:50 TRT):** owner topped up $100. The pre-registered eval rerun batch + eval 25 identity
repair is run by ANOTHER session (branch `claude/inspiring-mendel-lbgp9e`, 9 boxes from 14:51 UTC). This session
launched duplicates by mistake and destroyed them in setup (≈ $0.9); it does not touch that session's boxes.

## 2026-10-25 ~09:50 TRT: fixes validated overnight; eval reruns wait for the top-up (credit $1.82)
**Kaggle (unchanged since 01:00 UTC):** AUC 0.58252 (first submission 0.57468), MPPE 6.69 cm, RPE 8.82 cm, SP-SR 0.50,
MP-SR 0.40.

**Validated on public data (rules written before each test):**
- On-table detection rule: ep11 tracking 0.102 → 0.898 (shipped).
- Track guard (below-table poses → re-register / re-detect / hold): 8 public episodes 0.724 → 0.782 (ep0 0.50 → 0.96),
  no regression (shipped). It changes eval references 8, 14, 32, 33 only.
- v5 beige cup (fused along the fixed ep11 track): CD-O 0.856 → 0.730; ep11 twin 0.525 → 0.570 → adopted for evals 10, 8
  (`meshes/library_v3x`).
- Arc foot (unobserved round base completed as an 8-sector foot, simulator geometry only): ep21 pitcher stands (4.7 mm /
  1.2° vs a 158 mm fall); GPU twin still to run; changes eval 20.
- Owner: "use both" learners → the standard learner next to the grasp lock on the 12 episodes below gate 0.9.

**Negative results:** perception precision sweep (no gain; base kept); v5 library worse than v2 except the beige cup;
v5 pitcher = v3 pitcher.

**Next (pre-registered batch, ≈ $50, needs the top-up):** rebuild + both learners for evals 8, 14, 32, 33, 20, 10;
second learner on stored references for 1, 16, 19, 25, 28, 30; ep21 arc-foot twin; pack; upload.

## 2026-10-24 ~22:55 TRT: night work (owner asleep, "do as much as you can with the vast money", credit $29.98)
- Running: `20261024-seed43-61101f5` (57567887): a second seed for evals 19, 3, 5, 15, 16 and 28 on the same
  references. The better seed is chosen by mean sim_vs_ref.
- Next: CPU fixes (detection guard, start-overlap rule, capped beige cup, spoon diagnosis), then public validation,
  then a rerun of evals 1, 8, 10 and 30, then a second pack and Kaggle upload. See the work log for every step.

## 2026-10-24 ~22:35 TRT: eval videos (20) sent; low-score analysis `docs/analysis/eval-20261024-low-scores.md`
- Causes, from the diagnostics and the videos: (A) broken meshes: the pitcher is a twisted shell, the beige cup an
  open shell, the boards lack their slots (evals 20, 10, 25); (B) perception: objects tracked onto the person's left
  wrist / white watch (30 from frame 0; 33 and 14 when the cup is hidden); (C) grasps: lid never lifted (1), dust pan
  (19), boards, spoon (33); (D) spoon accuracy vs the truth ≈ 0.12 (inference).
- Next, in priority order: spoon, mesh v5 (owner directive), hand and wrist masking in perception, grasps. Each is
  validated on public twins first.

## 2026-10-24 ~21:45 TRT: FIRST LEADERBOARD SCORE — Track 3 AUC 0.57468, 9th
- All six boards (owner joined): AUC 0.575 (9th), SP-SR 0.45 (11th), MP-SR 0.35 (9th), RPE 12.6 cm (13th), MPPE 8.7 cm
  (10th), CD-O 0.405 cm (10th). Leaders: MPPE 1.2 cm, CD-O 0.11 cm.
- Uploaded by the agent through the owner's Kaggle token (network secret; `tools/kaggle_upload.py`). Board: 0.932 /
  0.884 / 0.865 / 0.752 / 0.730 / 0.662 / 0.636 / 0.630 / **0.575 us**. Other five boards: owner must Join first.
- Below the 0.68 estimate: perception loses ~19 % on eval (3–4 % on public twins); estimated mostly the spoon
  (spoon factor ≈ 0.72 by inference). Spoon perception + mesh become the top priority inside the v5 rebuild.

## 2026-10-24 ~21:20 TRT: FIRST FULL SUBMISSION PACKED — waiting for the owner's Kaggle upload
- `results/submissions/20261024-track3/track3_submission.parquet` (20 episodes, 9,120 rows, 1.3 MB, 0 mesh warnings,
  code commit 6f1aea3). Packed rollouts sim_vs_ref mean 0.710; projected ADD-AUC ≈ 0.68 (0.62–0.72).
- Owner: upload (`python3 submit/v2d_submit.py track3_submission.parquet --track track_3 -m "..." --wait` from the kit),
  share the repo with GitHub `Nvidia-V2D-Challenge`, send the organiser email. Next: mesh pipeline v5 (owner directive).

## 2026-10-24 ~20:40 TRT: all 20 eval policies trained; final pack running (`20261024-pack-31ef267`, 57544403)
- sim_vs_ref mean 0.692 (spoon 0.860, others 0.525); weak: 1 lid 0.30, 10 cups 0.33, 20 pitcher 0.29, 25 boards 0.24,
  30 sweeper+rack 0.47, 33 cup+spoon 0.39, 14 cup+rack 0.51. Projected ADD-AUC ≈ 0.66 (0.60–0.70), ≈ 6th on the
  23 Oct board. The owner uploads the packed file to Kaggle.

## 2026-10-24 ~20:10 TRT: owner directive — rebuild every mesh for the simulation (v5), after tonight's pack
- Plan (`docs/mesh-v5-spec-draft.md` + today's pitcher base completion): CPU port, G1 re-track 16 public episodes
  (≈ $2–3), library v5 with stand tests, G2 public-twin validation vs GT (≈ $15–20), G3 20-eval rerun + pack (≈ $33).
  Total ≈ $50–55; second submission ≈ 27–28 Oct. GPU steps need the owner's go-ahead.

## 2026-10-24 ~18:05 TRT: 20-episode eval run — six boxes running (owner topped up $50)
- evA 1,3,5 | evB 6,8,10 | evC 14,15,16 | evD 19,20,25 | evE 28,30,32 | evG 37 (all `20261024-ev?-664e5fd`, $9.17/h
  together); evals 33/35/36 (evF) and 38 (ev2) are done. Then `ops/jobs/pack_eval.sh` over ev2 + evA-G; the owner
  uploads to Kaggle. Estimate ≈ $29-33 in total, ready about 4 h after 15:05 UTC.

## 2026-10-24 ~15:05 TRT: eval run under way (box F: eval 33/35/36); six boxes wait for credit
- GPU validation of the recipe (registered AUC vs mocap, 5 evaluations): ep39 0.958, ep18 0.957, ep27 0.949, ep12
  0.868 (one rollout in five fails), **ep24 (boards) 0.241 ± 0.125** (standard RL 0.31: boards stay weak, only eval
  25 has boards). Eval 38 done: sim_vs_ref 0.9997, checkpoint in the store (ev2 run).
- Rules check (owner asked, 15:40): the method is within the published rules as read. Three items are open and need
  the organisers (email draft `docs/organiser-email-draft-2026-10-22.md`, now 5 questions, not sent): the kp 400
  wrist embodiment, mesh provenance (library_v3 built along scan-templated tracks; v5 rebuild not done), and the
  spoon template.
- Box F done: eval 35 0.9915, eval 36 0.9935, **eval 33 0.391** (sim_vs_ref; our perceived cup track tilts 90–130°
  after frame 48: a perception failure). Eval 33 retrained after a GPU OOM (fixed: at most 2 trainings per GPU).
- Expected result of this run (estimate, revised after eval 33): 20-episode ADD-AUC ≈ 0.74 (0.58–0.85). Leaderboard on 23 Oct 21:52 UTC:
  0.930 / 0.884 / 0.831 / 0.730, so the estimate is about 4th. The weak episodes are eval 1, 20, 25 (and 28).
- Box F 57507961 (`20261024-evF-38877d0`) running; credit $7.73 at 12:00 UTC, the other 16 episodes (A-E, G ≈ $20)
  wait for the owner's top-up. Then `ops/jobs/pack_eval.sh` over all eval runs (ev2 + evA-G).

## 2026-10-24 ~14:15 TRT: GPU validation of the onset anchor + robust evolutionary grasp search running
- Boxes 57498018 (`20261024-ev3-2c1e4dd`: ep39, ep18, ep24) and 57498007 (`20261024-ev2-2c1e4dd`: ep12, ep27, then eval
  38 from the eval videos). ~3 h, ~$8; credit $14.08 before. Owner wants the 20-episode eval run tonight (~$25-30;
  needs ~$20 more after this).
- CPU results so far (zero action, no policy): ep39 0.176 -> 0.877 (robust at mm level), ep18 0.135 -> 0.352 (chaotic;
  needs the robust search), ep24 in progress. Research reports in `docs/research/grasp/`.

## 2026-10-24 ~10:15 TRT: owner chose option 2 — one recipe (grasp-lock) with designed grasps; research first
- Eval run on hold. Root-cause audit of every failed public episode + in-depth research (hand anatomy and
  biomechanics, evolution of human grasping, robot thin-object / tool grasping, evolutionary algorithms vs RL,
  FlashCHORD capabilities): workflow `wf_cdd41283-528`, reports in `docs/research/grasp/`. Then the grasp design,
  CPU tests, and a costed GPU test plan for the owner.

## 2026-10-24 ~10:00 TRT (07:00 UTC): overnight robustness batch done; eval-run plan waits for the owner
- Report for the owner: Claude Docs "V2D Track 3 overnight report, 24 Oct" (https://claude.ai/artifact/SnxYC73hNa84NFPjFDCpRH).
- No boxes running. Credit $4.08 (overnight spend $12.72 measured).
- Results (registered AUC vs mocap, 5 evaluations): grasp-lock strong on rigid graspables (ep27 0.957–0.972, ep12
  0.854–0.910, eval spoon sim_vs_ref 0.97), weak on plates and stacked / unsupported starts (ep39 0.174, ep18
  0.22–0.41, ep21 0.281, ep2 0.306, ep26 0.383; ep31 0.767). **Standard FDR RL (250M) lifts the ep39 dust pan:
  0.802 ± 0.280** (4 of 5 rollouts 0.94), as it solved ep18 (0.776 / 0.889).
- Keep: early approach 15 cm, re-plan (kept only when replay improves), 3 evaluations per checkpoint, support fill
  (neutral). Drop: recovery training (drop starts), library_v4 flattened boards. Early stopping off (owner).
- Proposal (owner's ruling needed: "we cannot pick and choose"): `ops/jobs/eval_both.sh` (7a08bf4, not run) =
  grasp-lock learner on every eval episode, standard learner on the same reference where the grasp lock tracks
  below 0.9, then `tools/choose_learner.py` (mean sim_vs_ref vs the perceived path; picked the better learner in
  3 of 3 public pairs). Option B ≈ $45–55, ≈ 7 h, staged (first box eval 38 + eval 3). Projected eval ADD-AUC ≈ 0.77
  (estimate, range 0.67–0.86); leaderboard #3 is 0.831 (23 Oct 21:52 UTC).
- Owner decisions open: the choice rule, go-ahead + top-up (≈ $60), which rollout to pack (fresh unmodified
  evaluator by default), Kaggle upload.

## 2026-10-23 ~23:00 TRT: 5 boxes running — support fill, grasp re-plan in the simulated world, recovery training
- Owner: "snap and grasp in a dynamic world; a drop should not stop the recipe" → both parts built and approved:
  - **part 1** re-plans holds against the simulated world (`grasp_lock.py --sim_trace`, `glock_public.sh REPLAN`);
  - **part 2** adds recovery training to FlashCHORD: drop starts with relaxed termination
    (`ops/box/patch_flashchord_drop.py`, `FC_DROP_START`, training only, CPU-tested).
- Running:

  | box | run | test |
  |---|---|---|
  | A | `20261023-sf18-bfb973a` | ep18 with the support fill |
  | B | `20261023-sf1227-bfb973a` | ep12 + ep27 with the support fill |
  | C | `20261023-rp18-a674fd7` | ep18 without the fill + REPLAN 2 |
  | D1 | `20261023-dr18-a674fd7` | ep18 without the fill + drop starts 0.2 |
  | D2 | `20261023-dr12-a674fd7` | ep12 with the fill + drop starts 0.2 (regression check vs B) |

- Credit $14.41 at 22:55 TRT; total of these batches ≈ $9.4.
- After results: videos of ep18 (`ops/jobs/vid_after.sh` on a held box, or locally from the pushed traces).

## 2026-10-23 ~21:30 TRT: support-consistent meshes (stability certificate) ready; public check ep18/12/27 next
- Owner: the mesh should physically support the start pose, with a mathematical stability condition. Done in
  `pipeline/support_fill.py` (notes 25):
  - criterion: the COM must be over the support polygon with margin d ≥ 3 mm and tip angle atan(d / h) ≥ 3°;
  - as-is poses are judged after quasi-static rocking of up to 3°;
  - otherwise the smallest certified underside fill (0.5–2 cm) is added, if it stays in free space along our
    reference;
  - `tools/rest_check.py` checks it in the simulator (zero action: within 5 mm / 2° until grasped). On the round-2
    ep18 trace the brush moved 88.7 mm / 81.7°.
- Decisions on the public references:
  - ep18 brush: 1 cm fill; dust pan as is;
  - ep12: cup 0.5 cm fill, rack blocked;
  - ep27: pot 1 cm fill;
  - ep24: unchanged, so its 0.202 stands.
- The human holds the ep18 plates with a thumb–fingers clamp (palm contact 0–13%), so the grasp rule is unchanged for
  this test.
- Next: `glock_public.sh` with SF=1 on ep18 (alone) and ep12 + ep27; ≈ $4, approved with the $10 top-up.

## 2026-10-23 17:25 TRT (14:25 UTC): **eval spoon episodes: ep3 0.968, ep35 0.978 (fine-tuned, mean of 5 evaluations)**
- Recipe that works on eval ep3: wrap grasp-lock reference (`grasp_lock.py`, wrap on the handle) + wrist ILC + **kp 400
  wrist embodiment (`sharpa_hands_mid`)** + RL fine-tune (FDR + VOC fix). Official evaluator (VOC 0, frame 0), sim_vs_ref
  vs our reference, one evaluation each: 40M 0.965, 60M 0.980, **70M 0.981** (policy committed:
  `results/e2e/spoon_20261023/ep3_ft_k400_s42_policy_70M.safetensors`, sha256 f889339d…), 90M 0.965. Zero action on
  the same reference 0.658; RL alone 0.380 / 0.413; floor 0.439. The same fine-tune with the kp 25 wrist fails
  (0.23–0.42, spoon not lifted) → the stiff wrist is essential. Repeat evaluations of the chosen checkpoint still to do.
- eval ep35: single-hand wrap carry with the anatomy closing (`--mcp_first 1 --close 10 --palm_clear -0.001`) 0.521 at
  zero action (was 0.15–0.27; RL alone 0.337; floor 0.112); copying the human's hand switches fails so far (the copied
  left-hand bowl grasp drops the spoon: 0.07–0.18). Fine-tune of the kp 400 version running (`ft_ep35k.sh`, 70M).
- Physics-aware design (notes 24): minimal-force squeezes hurt (ep3 0.309); a firm squeeze + anatomy closing order
  helps ep35 but the same rule costs ep3 0.2 at zero action (not isolated yet).
- **eval ep35 fine-tune (kp 400 reference, zero action 0.412): 40M 0.979; 5 repeated evaluations mean 0.978 (sd
  0.002)**; seed 43 reproduces (40M 0.973). ep3 70M 5 repeats mean 0.968 (sd 0.020); ep3 seed 43 at 40M 0.843 (the pot,
  held by the copied human grasp, is the variable part) → train 70M and select by repeated sim_vs_ref.
  Policies: `results/e2e/spoon_20261023/ep3_ft_k400_s42_policy_70M.safetensors`, `ep35_ft_k400_s42_policy_40M.safetensors`.
- Box `20261023-spoon3R-4c31271`: hold expires 14:30 UTC, the watchdog pushes runs/ + results/ and destroys it.
  `/content/glock` (references, traces, videos) in the HF store `runs/20261023-spoon3R-4c31271/glock`.
- Next (owner go-ahead + cost needed, Vast top-up likely): the other 8 spoon eval episodes (≈ $12–15 one seed); validate
  the recipe on public episodes with other objects against ground truth (≈ $6–8); a secure second-hand (bowl) grasp.

## 2026-10-23 15:15 TRT (12:15 UTC): wrap grasp-lock reference beats RL on ep3; ep35 release being fixed
- `pipeline/grasp_lock.py` + `pipeline/wrap_grasp.py` + `pipeline/wrist_ilc.py`: a built wrap (power) grasp on the
  spoon handle, locked to the object during the hold, wrist lag corrected by ILC. Zero action, evaluator physics,
  sim_vs_ref (our reference only): **ep3 0.462** (floor 0.439, VOC-fixed RL s42 0.380); **ep35 single-hand carry
  0.267** with the v4 release (floor 0.112, VOC-fixed RL s42/s43 0.289/0.337). ep35 still loses the spoon at the final
  release (f404); v5 release (unroll fingertips first, then lift the palm away) running.
- Rehearsal (VOC fix): ep35 s43 final 0.337; ep3 s43 at 230M/250M at 12:08 UTC. Then the ep3 wrap RL fine-tune
  (`/content/glock/ft_ep3.sh`, seed 42, 250M) starts by itself on the same box.
- Box `20261023-spoon3R-4c31271` held to 14:30 UTC (`/content/hold_until.sh`); copy `/content/glock/*` off first.

## 2026-10-23 12:45 TRT (09:45 UTC): spoon root cause = VOC explosion; rehearsal restarted on the fix (2 seeds)
- Rehearsal seed 42 (FDR + detection rules + capped lead-in): **ep3 0.410 (floor 0.439), ep35 0.105 (floor 0.112)**,
  no object moves in any rollout. Reference, contact labels and the in-hand physics checked out (work log).
- **Root cause [measured]:** FlashCHORD's virtual object controller (VOC) scales torque by the MEAN inertia; the spoon's
  long axis has 1/38 of that, so with VOC > ~0.13 (curriculum stages 1.0 → 0.25, ≈ 64M of 250M steps) the spoon
  explodes in training (zero-action replay from frame 0: 1.9 m off at frame 3 CPU, 1e8 m at frame 30 GPU; stock VOC
  0.25 → 82 m by frame 60, 0.1 → 13 cm). Fix `ops/box/fc_v2d_voc.py` (torque R I Rᵀ α), default on via
  `FC_VOC_INERTIA` in `lib.sh fc_patches`; patched VOC 1.0/0.5/0.25 stays stable. Training only (evaluator VOC 0).
- **Owner (≈09:30 UTC): restart with the fix, 2 seeds each** (≈ $15). Both boxes restarted in place 09:34 UTC at
  8db32a1 (`restart_job.sh`; old runs kept as `/content/{runs,results}/perc2mc_voc0`, logs `*_voc0.log`):
  `export SPLIT=eval CONTACT_RETARGET=1 RETRIES=0 SEEDS_MIN=2 EPS=<3|35>; bash ops/jobs/auto_runs.sh`.
  Seed 42 ≈ 12:10 UTC, final ≈ 15:00 UTC. Credit $19.82 at ≈ 09:30 UTC.
- **11:15 UTC owner decision: build a secure grasp-lock reference** (grasp-first; security over replication; gate on
  zero-action replay before RL; develop on public episodes). In progress (work log 14:15 TRT).
- Learning curves (VOC-fixed seed 42): pick-up learned at 70–90M as VOC fades; drop point flat from 90M to 250M
  (ep3 f105–109, ep35 f141–147) → longer training unlikely to fix the hold.
- Owner asked about non-RL alternatives: plan in `docs/research/notes/23-grasp-controller-and-rl-handoff.md`
  (grasp controller written into the reference, then RL fine-tune); waits for the fixed rehearsal and a go-ahead.
- Measured (`tools/hand_object_gap.py`): the reference puts the right fingers on the spoon; zero action reaches
  1.5–3.3 cm; the seed-42 (stock VOC) policies pulled the wrist 35–43 cm away (learned avoidance).
- The rollout videos from `render_rollout.sh` were misleading (view_policy ends episodes on drift and restarts at
  frame 0, the evaluator does not). Evaluator-like renders of the failed seed-42 policies running
  (`scratchpad/render_eval.sh`: failure terms off, VOC caps 0, no reset assist).

## 2026-10-23 00:50 TRT: FlashDexRetarget-style rewards ready for a 2-episode x 2-seed A/B
- Owner (22:xx TRT 10-22): "start developing the flashdexretarget version"; test on a few public episodes, per-episode
  training, ≈ $10 (ep12 + ep18, seeds 42 / 43); if acceptable, go to the full 20.
- **Port, training reward only** (`ops/box/fc_v2d_fdr.py`, installed by `ops/box/patch_flashchord_fdr.py`, inert
  unless `FC_FDR_OBJ` / `FC_FDR_TIPS` are set): the `object_keypoints` slot becomes FDR's point match (128 points on
  our own object mesh at its true size, top-3 error, exp(-e/0.1)); the `force_closure` slot becomes FDR's one-sided
  fingertip bound (exp(-max(0, d_sim - d_ref)/1 cm), d_ref from our reference robot tips). Weights: object 20, tips 6,
  wrench support 10 → 3, unintended contact -10 → -2; hand terms unchanged (0.25 / 0.25). The checkpoint config keeps
  FlashCHORD's own term names (unpatched evaluator loads it). Not ported: K=10 future encoder, per-hand actor-critic,
  multi-reference training, FDR terminations, FDR's 5.8 cm point normalisation (we use true size: the score is ADD).
- **Correction:** FlashCHORD's Sharpa recipe already lets the policy move the wrist ±20 cm / ±1 rad from the reference
  (normalized rational mapping up to the clip; 5 cm / 0.15 rad is only the gain near zero), so no action change.
- CPU tests passed (ep18 reference; `scratchpad/fdr/test_fdr*.py`): both terms 1.0 on the reference, object +2 cm →
  0.8187 = exp(-0.2), hands +5 cm → tip term 0.11–0.71, mesh distance = trimesh within 0.002 mm, eager env steps OK.
- **Owner (04:35 TRT): FDR is the default (`FDR=1` in auto_runs; `FDR=0` = stock). Fix the spoon episodes before the
  full launch.** Spoon plan ≈ $10–12 (work log 04:40): ep35 + ep36 with FDR, detection dumps + replay, ep3 end to end.
- **FDR A/B done (04:15 TRT): FDR rewards help.** Registered AUC, 6 evaluations each: ep12 0.790 → 0.891 (s42) /
  0.762 (s43); ep18 0.715 → 0.776 (s42) / 0.889 (s43, all rollouts succeed). Mean of four runs 0.830 vs 0.753.
  Recommendation: FDR rewards as the default training (owner to confirm). Table `results/e2e/fdr_20261023/`.
- **ep35 retrain with the capped lead-in: 0.147** (was 0.127, floor 0.112): the start was not the main limit. The
  reference turns the spoon up to 140° (in-hand reorientation); hypothesis: FlashCHORD's 1 m axis-point reward gives
  no gradient past ~0.3 rad. Next test: ep35 with FDR rewards (≈ $3).
- Ready to launch (commit after this one; `ops/vast.sh V2D_COMMIT=<head> ENV_SNAPSHOT=pt2.11-cu130-py313-20261020 create
  <WS offer> <run_id> '<job>'`): ep35 + FDR `export SPLIT=eval CONTACT_RETARGET=1 RETRIES=0 EPS="35" FDR=1; bash
  ops/jobs/auto_runs.sh` (≈ $3); detection dumps `bash ops/jobs/det_dump.sh` (≈ $2); full eval with FDR = the same
  auto_runs job with all 20 eval episodes (≈ $50–60, one training per GPU, WS cards).
- Credit $4.54, no instances. Next GPU needs a top-up: ep35 + FDR (≈ $3), detection dumps (≈ $2), then the first
  full eval submission with FDR (≈ $50–60).
- **ep35 (spoon alone, eval): weak, sim_vs_ref 0.127 vs static floor 0.112** (box self-destroyed 00:27 TRT, ≈ $6).
  The simulated hands never move; the spoon stays on the table. Cause [measured]: the right hand is first detected at
  f6 and mkref's lead-in brought it in from 18 cm away in 6 frames (60 cm/s); with zero action the simulated wrist
  is 16 cm behind by step 10 (wrist limit 15 cm). Fixed generically: `mkref --lead_in_speed 0.2` (commit 20d0017).
  Retrain ep35 to confirm (≈ $3–5) before the eval run.
- Spoon detection fix, CPU side ready (commit 2aaca55): perc2 dumps all frame-0 candidates (`DET_DUMP`, `DET_ONLY`),
  `tools/det_replay.py` (52 rule variants, grid + selection rule fixed in advance), `tools/det_score.py` (public
  labels, 18 episodes / 72 frames rendered). Needs one GPU job `ops/jobs/det_dump.sh` (≈ $1.5–2) for the dumps.
- VLM / grounding research done (`scratchpad/vlm/`, summary in the work log 01:30 TRT): ship first the cheap fixes
  (soft size term, part-of merge rule) replayed on public frame-0 dumps; Grounding DINO tiny as an extra assignment
  term second; a VLM verifier only after the first submission.

## 2026-10-22 evening (19:10 TRT): priorities by score weight
- Final AUC = plain mean over the 20 eval episodes; objects equal within an episode. Object shares: **spoon 32.5 %**,
  pot 15 %, blue cup 12.5 %, rack 12.5 %, dust pan 7.5 %, beige cup 5 %, sweeper 5 %, lid / pitcher / boards 2.5 % each.
- ep24 with the organisers' meshes (s42): 0.389 vs 0.307 with ours; board 2 is never lifted in any rollout (it floats
  2.6 cm above the table in our reference at the grasp) → ep24's limit is mostly not the mesh. Seed 43 pending
  (box 57224262). Boards are 5 % of the score → stop ep24-specific spending.
- Next: spoon reconstruction / registration robustness first; generic support constraint (objects at rest sit on the
  table); mesher evidence round `wf_f198e86a-d3b` running; sweeper flips at eval ep30's registration seed.

## 2026-10-22 morning (09:20 TRT): overnight closed; next = physically valid meshes built from interactions
- Last box (L, ep12 rest settle + stable pose) done: 0.740 ± 0.032 vs retargeting alone 0.790 ± 0.023 (one seed).
  Rest settling helps only where an object cannot stand by itself (ep18). Overnight spend $49.76 (credit $2.93,
  no instances). Report final: `docs/overnight-2026-10-22.md` (results, recommendation, spend per run id).
- Owner (08:30–09:00): ep24 also has the two hands snapping onto one board and boards without their interlocking
  slots; asked whether the per-object patches are robust (they are not: hand-made per object/episode) and suggested
  building the meshes from how the pieces interact. Two research workflows running (literature sweep + verification;
  interaction census over our 12 two-object public episodes, mesh-vs-scan defect diagnostics, code map, three designs
  judged). Plan to follow in `docs/` (sim-valid meshes).
- Waiting on the owner: top-up for GPU tests (ep24 with slots + standing edges, ep18 second seed ≈ $10).
- **Owner decisions (11:20):** reconstruct the spoon ourselves; generalised automatic rules OK; per eval episode
  re-create the mesh from that episode's video (library mesh only as a tracking seed); room map dropped (GT-registered).
- **Plan proposed (11:25), awaiting go-ahead + ≈ $60 top-up for step 1:** (1) baseline eval submission with the current
  pipeline; (2) mesher fix (TSDF zero level, thin walls, CPU); (3) automatic physics check + repair incl. interaction
  carving; (4) per-eval re-fusion + spoon reconstruction; (5) floor guard (done 11:40); (6) public-twin validation
  ≈ $40; (7) final eval run ≈ $70. Library must be rebuilt (v5): v1–v4 used public scans as `--others`.

## 2026-10-22 overnight (owner asleep; $50 top-up, credit $52.69 at 01:00 TRT; "go crazy, I trust you")
Plan: round 1 = contact-retargeted references ("k") on ep12, ep18, ep24, ep27 (seed 42, 250M, sweep) + 6 repeat
evaluations each of the new and the base policies; round 2 = second seed + fixes for what fails; round 3 = confirm the
best setup with a fresh seed. Live log of rounds: `docs/work-log.md` (2026-10-22 entries).

Morning summary (07:10 TRT; full report `docs/overnight-2026-10-22.md`, rows `results/e2e/overnight_20261022/`):
registered AUC with our meshes, mean of 6 evaluations: base ep12 0.725 / ep27 0.942 / ep18 0.345 / ep24 0.297;
contact retargeting 0.790 / 0.911 / 0.32–0.36 / 0.31 (consistent rollouts, mean ≈ +0.01). No variant lifts ep18
above ~0.38 or ep24 above ~0.32. Root causes found: ep18's reconstructed sweeper cannot stand (rounded underside) and
falls with no hand near it once the object assist is off; objects float 1–4 cm above the table in our references
(ep12, ep24, ep27); ep24's limit is learning the lift/stand-up. Fixes: `flatten_base.py` + `meshes/library_v3`,
`contact_retarget --rest_settle 1` (stable rest poses); GPU tests running: K = ep18 kfi (≈ 08:00 TRT), L = ep12 kr
(≈ 09:00 TRT). Credit $7.55 at 06:55 TRT; both boxes self-destroy.

## 2026-10-21 night: contact-anchored retargeting ready for the GPU A/B (prepared before the top-up)
Details: `docs/work-log.md` (22:35–23:05 TRT entries). Vast credit **$2.69**, no instances running.
- **Diagnosis (measured):** the robot hand in our references sits 16–20 mm (p95) inside the objects at most contact
  frames (easy and hard episodes alike); the evaluation starts without the training's 20-step object assist.
- **`pipeline/contact_retarget.py`** (owner: "snap the fingertips, let the wrist follow"): per frame, human fingertips
  near a surface become contact targets; wrist pose (±6 cm / ±0.5 rad) and finger joints are solved so the robot
  pads reach them while the simulator's own collision (CPU MuJoCo on the scene's convex pieces) reports no
  penetration. CPU, 3–6 min per episode. Simulator check: ep24 penetrating frames 242 → 62 / 275 (p95 20.1 → 6.0 mm),
  ep18 ~77 % → 41 / 361 (p95 16 → 2.7 mm), no hand–hand overlap, frame 0 clean (0.8° / 0.7°). Remaining one-step pops
  are mostly carried boards falling (the policy must grip), not penetration.
- **Wired in:** `pipeline_ep.sh` stage 3c (`CONTACT_RETARGET=1`, E2S parquet kept as `e2s_reference.parquet`);
  `ops/jobs/hard_ab.sh` (pull a run's perception + references, retarget, train 250M seed 42 with the sweep, then 6
  repeat evaluations each of the new policy and today's base policy from `policies/`, registered scores; also scores
  the ep12 / ep27 controls left in the store).
- **Launch after the top-up and the owner's go-ahead (≈ $7–8 for both at 23:10 TRT offers of $1.62–1.75/h, ~2.2 h):** two RTX PRO 6000 boxes,
  `ops/vast.sh V2D_COMMIT=<head> ENV_SNAPSHOT=pt2.11-cu130-py313-20261020 create <offer> <run_id>
  'PAIRS="24:20261021-auto24-966eb96:mcs" bash ops/jobs/hard_ab.sh'` and the same with
  `PAIRS="18:20261021-auto18-966eb96:mc"`. Falsified if the new mean (sim_vs_ref and registered AUC over the
  repeats) does not beat the base mean on both episodes.
- Next after that (ideas with tests in `docs/forensics-2026-10-21.md`): physics search over hand motions (SPIDER /
  Do as I Do style) for the remaining hard segments; object-scaled keypoint reward; one-sided fingertip reward.

## 2026-10-21 afternoon: validation of the new pipeline (owner topped up $10; credit $19.79 at 14:58 TRT)
Details: `docs/work-log.md` (15:20 TRT onwards).
- **HF PRO (owner, 2026-10-21):** 1 TB private storage included, then pay-as-you-go $18/TB/month. `store.sh` refuses
  uploads once the store holds `STORE_MAX_GB` (800); checkpoints kept every 10th (was 25th); eval depth caches are
  pushed (`own_eval.sh PUSH_DEPTH=1` default). The store still reports 99.5 GB used.
- **Validation, round 1 (box 57047922, 11:58–12:51 UTC, ≈ $1.4):** ep18 mkref refused our dust pan (3.5 cm under the
  table); both ep24 trainings were SIGKILLed in the 4096-world build. Causes found and fixed (details in the work log):
  - mesh undersides filled solid (dust pan 3.5 cm, white pot 5.5 cm under the table) → `recon_mesh --below_carve`,
    `meshes/library_v2` (pot now 13.1 × 19.0 × 36.2 cm vs scan 13.2 × 18.9 × 35.7; registered AUC 0.991–0.998);
  - Newton splits coloured meshes into one shape per colour (174 per board) → `make_assets.py` writes colourless
    simulator copies (reproduced and verified on CPU with FlashCHORD's pins: 64 worlds 4.2 s / 0.61 GB).
- **Validation, round 2 (commit 966eb96 + 47518d5, two boxes from 13:22 UTC).** Final hard-episode scores today
  (registered, our own meshes): **ep18 0.396** (mc s42; static floor 0.637; reference 0.982), **ep24 0.232** (mcs s42 =
  wrist cost 3.0 + hand separation; floor 0.229; reference 0.816). Earlier (scans): ep18 0.128 / 0.337, ep24 0.236 / 0.152.
  - Found and fixed on CPU replays (`scratchpad replay_probe.py`, `contact_probe.py`, FlashCHORD pins): the two robot hands
    overlapped at ep24's reset (right hand unseen f0–16 and held next to the left) → `mkref --hand_sep 0.04 --lead_in 10`;
    ep24 0.080 → 0.232.
  - Falsified: mid-stiffness wrist (ep18 0.193, ep24 0.050), larger joint clearance (10 mm: finger deeper in the board).
  - Rollout noise: one policy, 8 evaluations, 0.13–0.41 vs mocap; `sim_vs_ref` (no GT) correlates 0.98.
  - Controls ep12 + ep27 running on box 57058717 (newest code, RETRIES=0), results ≈ 22:30 TRT; credit ≈ $2 after.
- **Forensics and ideas for the owner: `docs/forensics-2026-10-21.md`** (architecture shortcomings, embodiment options
  incl. NVIDIA's `sharpa_hands_primitive` (CPU-tested, helps ep24's start), manipulation-type segmentation prototype
  `tools/manip_segments.py`, physics preflight gate, SPIDER-style references; research on the two leaders pending).

## 2026-10-21 (owner topped up: credit $27.19 before the batch)
Details and commands: `docs/work-log.md` (2026-10-21 entries).
- **Hard-episode A/B batch done** (3 boxes destroyed 11:35 TRT; **credit $10.63**, the batch cost ≈ $16.6;
  training took 3.3 h at ~21k steps/s per policy with two per box). Sim vs mocap AUC (registered ≈ same):
  **ep21 pouring 0.826** (SP 1, MP 1; ref 0.985), **ep24 planter boards 0.235 = static floor** (boards never lifted),
  **ep18 sweeper + dustpan 0.127 / 0.337, below the static floor 0.61** (the sweeper falls). Wrist cost 3.0: no
  consistent effect. Policy failure on hard tasks is the main risk (eval twins 19, 25, 30, 38).
- **(Resolved: squash, then HF PRO in the afternoon.) Blocker: the HF store is full** (99.6 GB of the private quota; final pushes failed with "Private storage limit
  reached"). Cause: `store.sh push-run` pruned checkpoints one directory level too high, so every 5M-step policy and
  state went up (state_ files of finished runs: 44 GB). Prune fixed (7b4621e). Freeing space needs the owner:
  delete finished runs' state_ files + `super_squash_history` (irreversible), or a larger HF plan.
- **Leaderboard moved** (2026-10-21 00:55 UTC): Zihao Guo AUC 0.831 (SP 0.95, MP 0.75, CD-O 0.313), SoySauceChicken
  0.823 (CD-O 0.065), SRL 0.657. The bar is 0.831.
- **The official pose scorers now register our submitted mesh to the hidden scan** (kit `metric_code/track_3`,
  `_score_registered_track3`): mesh ICP → poses moved to the scan's anchor and axes → one frame-0 scene alignment on
  the first object without a symmetry axis → symmetry-aware errors (cup spin and lid 180° not scored).
  `pipeline/score_registered.py` reproduces it locally with the public scan as stand-in. With the scan as our mesh the
  20-episode perception mean is unchanged (0.8828 → 0.8824); ep12 0.998 → 0.940 (the rack now sets the rotation),
  ep11 0.873 → 0.913.
- **Mesh quality is now first-order for all five pose metrics.** Damaged-scan test (6 episodes, mean AUC): clean
  0.987, convex hull 0.947, bottom missing 0.904, 3 mm noise 0.825, 5 mm thicker 0.608 (flat objects register
  flipped). Scale errors are free.
- **FAQ (current):** "participants should reconstruct the objects to generate object trajectories and submit their
  own reconstructed meshes" → **owner decision**: (A) reconstruct first, track with our own mesh (compliant, more
  work) or (B) keep tracking with the public scans and submit only our own meshes (rule risk); and ask
  v2d_challenge@nvidia.com whether public scans may be used for tracking.
- **Own-mesh reconstruction** (`pipeline/recon_mesh.py`, CPU in the cloud VM, 1.5–4 min/object; versions v0–v6 in
  the work log): TSDF of our stereo depth in the object frame along our tracks; table (per-frame refit plane),
  hands and other tracked objects carve but never vote surface; auto closing (fill vs near). Registered AUC with
  our mesh / with the scan: **ep41 pot 0.998 / 0.999, ep23 boards 0.997 / 0.999** (v5), ep39 dustpan 0.953 / 0.997
  (v3; the edge filter hurts it), ep21 cup + pitcher 0.917 / 0.975 (v3). Risk: board registration flips 180° in
  0–25 % of sampling seeds depending on small parameter changes. Multi-episode fusion implemented, not yet tested.
  QA tool for eval tracks: `pipeline/track_overlay.py`.
- **Eval-episode plumbing** done in code (`SPLIT=eval`), not yet run on a box. Eval ep1 videos have 335 frames =
  the kit roster.
- `.gitignore` had hidden `results/`; `results/e2e`, `results/registered`, `results/recon` are now committed.

## Night of 2026-10-20 → 21 (owner asleep; mandate: spend the $25 Vast credit on retries, fix failures, research)
Details and every command: `docs/work-log.md`. Branch `main-bsky37`.
- **Infrastructure works on Vast.** Snapshot restore 2 min (`ENV_SNAPSHOT=pt2.11-cu130-py313-20261020`), full setup
  10 min, HTTPS `ops/vast.sh exec` instead of SSH (SSH blocked), headless rollout video `pipeline/render_rollout.sh`.
- **First end-to-end score was invalid** (AUC 0.009): mkref's table fit picked the floor, objects fell 60 cm. Fixed
  (support-plane choice + guard). ep12 perc2 + oracle retrained on box 1, results ≈ 01:20–01:40.
- **Perception:** compactness detection prior (now default) → 20-episode mean AUC 0.883 → 0.932 (ep26 0.065 → 0.988).
- **Reference (hands → robot):** (1) Viterbi hand-identity linker (default) fixes the ep12 hand-over swap; A/B over
  all episodes running (`ops/jobs/hands_ab.sh`). (2) Robot wrist jumps of 10–31 cm/frame come from NVIDIA's E2S IK
  (wrist cost 0.2 vs fingertips 1.0, warm-start drift); `mkref --wrist_cost 3.0` cuts them to ≤ 8 cm on ep44/ep12
  (fingertip error +1–2 cm). Bone normalisation and a larger `mano_to_robot_scale` did not help.
- **Robot:** mid-stiffness wrist embodiment `flashchord_conf/embodiment/sharpa_hands_mid.yaml` (kp 400 vs 25 N/m;
  FAQ allows other embodiments; owner to confirm before any submission uses it).
- **End-to-end results, ep12 (public; sim vs mocap, our scorer with the kit metric functions):**

  | run | config | AUC | SP | MP | MPPE | robot tracking (sim vs ref) |
  |---|---|---|---|---|---|---|
  | perc2 | greedy hands, NVIDIA retarget weights, default wrist | **0.890** | 1.00 | 1.00 | 1.5 cm | 0.863 |
  | oracle | mocap objects (diagnostic only) | 0.858 | 1.00 | 0.00 | 1.8 cm | 0.855 |
  | vw | Viterbi hands + mid-stiffness wrist | 0.860 | 1.00 | 1.00 | 1.8 cm | 0.841 |
  | vc | Viterbi hands + E2S wrist cost 3.0 | 0.604 (failed) | 0 | 0 | 7.7 cm | 0.576 |

  Reading: on ep12 the robot, not perception, sets the score (~0.14 AUC lost in tracking; ±0.03 between policies);
  the mid wrist gave no measurable gain; wrist cost 3.0 failed once (one seed). Loss in the good runs = final cup
  placement (ends ~8 cm off, on the rack edge).
- **Hand linker:** Viterbi was mixed over 18 episodes (fixes the ep12 hand-over, follows spurious tracks elsewhere);
  greedy is the default again.
- **ep27 (pot into rack) vc: AUC 0.965, SP 1, MP 1, MPPE 0.9 cm; ep2 (pot + lid) vc: AUC 0.926, SP 1, MP 1,
  MPPE 1.3 cm.** Both rollouts reproduce the video (pot flipped onto the rack; lid off, pot lifted). Best run per
  episode over 12/27/2: mean AUC 0.927 (public, one seed each; not a leaderboard estimate).
- All boxes destroyed; Vast credit $2.22 left (≈ $22.8 spent on 2026-10-20). Results in the HF store and `results/e2e/`.

## Path to the first score (route A, owner decision 2026-10-21; "do whatever it takes for the best score")
1. Mesh library v1 from the public videos (CPU here; `meshes/library_v1/`, coloured by `mesh_color.py`; spoon = our
   parametric model). Fused pot on episodes 41–45: registered AUC 0.958–0.987 vs 0.966–0.999 with the scan, no flips.
2. One GPU box, `ops/jobs/own_eval.sh` (~3 h, ~$4.5): assets from our meshes; H2 check (tracking with our meshes on
   8 public episodes, scored against mocap); perception + hands + references for the 20 eval episodes.
3. Visual QA of the eval tracks (`qa_eval.sh` → `results/qa/`), fix the worst.
4. **Owner: top up Vast ≈ $60**, then 20 trainings on ~10 boxes (`ops/jobs/train_eval.sh`, RESUME_FROM = the
   own_eval run, 2 per box, ~3.5 h, ≈ $50).
5. Pack (`tools/pack_submission.py --meshes` = our library per episode, `--code-commit` URL), **owner uploads**
   (Kaggle rules accepted for the 6 Track 3 competitions; repo shared with GitHub user `Nvidia-V2D-Challenge`).
6. Iterate on the weakest episodes (policy fallback when a rollout is worse than not moving; spoon; meshes).

## Next steps (proposed for the owner, updated 2026-10-21)
0. **Meshes and the FAQ rule** (new, highest priority): finish reconstruction v0 on all objects (public episodes,
   CPU), then (H2) a GPU run tracking with our own reconstructed mesh instead of the scan, measured on public
   episodes; decide A/B with the owner; spoon from its parametric model or reconstruction.
1. **Multi-seed per episode** and pick the policy by sim-vs-our-reference (no GT): policy variance is ±0.03 and a
   catastrophic failure (ep12 vc) can happen in one seed.
2. **Wrist IK cost**: test 1.0 vs 3.0 vs 0.2 over several episodes and seeds (3.0 removed the jumps; one failure on
   ep12, successes on 27 and 2).
3. **Eval run plumbing**: perception on eval videos with object names from the kit json; spoon model + frame decision;
   then a first 20-episode submission (≈ $50 on demand at ~$2.4 per policy, less with interruptible boxes).
4. Open questions: njmax overflow and the mid-wrist embodiment vs the rules; spoon frame A vs B.
- **Open questions for the owner:** njmax 512 overflows in training (raising it changes sim settings → ask the
  organisers); the mid wrist (embodiment) for submissions; spoon frame (A vs B).

## Goal and constraints
- **Goal:** top of the NVIDIA V2D Challenge Track 3 leaderboard (ranked by AUC), plus the Industry Innovation award.
  Freeze 2026-11-04 17:00 EST. The owner said "anything goes" for the leaderboard, within the rules.
- **Budget:** the professor considered $1,000–1,500 reasonable. The plan below needs about $110–200 of GPU time.
- **Owner-only actions:** Vast.ai account and credit, challenge registration, accepting the Kaggle Track 3 rules,
  sharing a repo with the organisers (this one or a cleaned copy), uploading submissions. The agent cannot sign up,
  sign in or pay.

## How Track 3 is scored (verified from the kit)
- Submitted rows must be **FlashCHORD rollouts from the official evaluator** of a trained policy per eval episode, with
  evaluator code digests, a checkpoint digest and a GitHub commit URL on every row. Perception output alone cannot be
  submitted. The packer is `tools/pack_submission.py` in the kit.
- 20 eval episodes: 1, 3, 5, 6, 8, 10, 14, 15, 16, 19, 20, 25, 28, 30, 32, 33, 35, 36, 37, 38. Their objects are in the
  kit's `data/track_3_evaluation_objects.json`. **Wooden spoon in 10** (3, 5, 6, 15, 16, 32, 33, 35, 36, 37; slot 0 and
  alone in 35–37). **White pot in 6** (1, 3, 5, 6, 8, 28).
- Metrics: one rigid warp from slot 0 at frame 0, no scale fix. AUC = ADD swept over 1–9 cm (trapezoid; ranking metric);
  SP-SR (≤ 10 cm and ≤ 0.5 rad); MP-SR (< 3 cm and < 30° for every object); RPE; MPPE (6 points at 5 cm).
- Leaderboard on 2026-10-12: SoySauceChicken AUC 0.765 / SP 0.80 / MP 0.50 / MPPE 3.0 / CD-O 0.583. Other teams
  0.23–0.37. Leaving every object at its frame-0 pose scores about 0.446.

## What works (measured)
- **Simulator and evaluator on Colab G4** (RTX PRO 6000 96 GB):
  - FlashCHORD at the evaluator pin (`8c778f90`); jax 0.10.2, warp 1.14, newton 1.2, mujoco 3.8.1.
  - Sharpa FlashSAC trains at about 45,300 env steps/s with a 40.5 GB peak (`XLA_PYTHON_CLIENT_PREALLOCATE=false`),
    so a 250M-step policy takes about 1.5–2 h.
  - The official evaluator (1 world, trajectory export) works. A 20M-step tissue-box policy scored AUC 0.918 against
    its own reference.
- **Perception** (`pipeline/perc2.py`) on the 20 public episodes, scored with the kit's metric functions against mocap:
  **mean AUC 0.809, SP 0.90, MP 0.85, MPPE 4.76 cm**. Per episode:
  - 0.986–0.998: 12, 13, 23, 27, 40.
  - 0.935–0.962: 18, 22. Episode 2 ≈ 0.98, inferred from the mean.
  - 0.795–0.887: 11, 21, 24, 31, 41, 42, 43, 44, 45.
  - Failures: 39 at 0.550 (dustpan offset about 5 cm once moving); 0 at 0.179 (lid 180° symmetric, so its rotation
    is wrong from frame 0); 26 at 0.031 (white pot inside the white rack; wrong detections).
- **Hands:** MediaPipe 0.10.14 on the **colour** camera finds two hands in 173/181 (ep 12) and 338/373 (ep 0) frames.
  On the mono cameras it finds almost none.
- **Retargeting without MANO is feasible.** NVIDIA's `ego_recon_to_sharpa.py` reads only 21 joint positions plus
  orientations, in MediaPipe order. See `docs/research/notes/22-hand-reference-contract.md`.

## Staging for Vast (2026-10-20): see `docs/runbook-vast.md`
- **Ready off the clock.** Scripts are written but not yet run on Vast (only `ops/vast.sh offers` was tested on the
  live market):
  - `ops/vast.sh`: launch, list, logs, label and destroy through the API with curl;
  - `ops/box/`: on-start, bootstrap, HF store, stall watchdog, self-destroy;
  - `ops/jobs/smoke.sh` (box 0) and `ops/jobs/day1.sh` (box 1);
  - `pipeline/fetch_data.sh`: the whole 1.47 GB dataset;
  - `pipeline/oracle_poses.py`: the evaluation-only mocap oracle.
- **Changed in the pipeline:**
  - `setup.sh` now also installs CUDA dev headers, both hand venvs and the MediaPipe model, and can pull weights from
    the HF mirror.
  - `pipeline_ep.sh` now defaults to the validated **perc2** (it ran the unvalidated perc4 before), keeps one output
    folder per variant and seed, supports `PERC=oracle`, and resumes training from the newest `state_` checkpoint.
- **Found today:**
  - FlashCHORD resumes (`training.resume=true training.checkpoint_path=<state file>`) and checkpoints every 10,000,384 steps
    (the Sharpa recipe overrides the 5M default; corrected 2026-10-22, note 23); the replay buffer is not saved by default.
  - The Vast image `vastai/pytorch:2.11.0-cu130-cuda-13.2-mini-py313-2026-10-16` matches Colab's torch, CUDA and
    Python.
  - PRO 6000 WS on demand costs $1.45–1.65/h all-in (market on 2026-10-20 afternoon); interruptible from $0.54/h.
- **Storage:** a private HF dataset repo (`HF_STORE` in `ops/config.env`) holds the weight mirror, environment
  snapshots, depth caches and run outputs. Git holds code and summaries. Boxes never push to git.
- **Keys:**
  - Vast key and HF read token → network secrets in the Claude cloud environment.
  - HF write token and GitHub read-only token → Vast account env vars (narrow scope, expiring).
  - Owner checklist: runbook §3.

## Training budget (2026-10-22): see `docs/research/notes/23-training-budget.md`
- Analysis only, from the pinned FlashCHORD code; nothing run. The 250M-step schedule is "validated" by NVIDIA but not
  shown to be the minimum. 49 % of steps are assisted, 31 % unassisted, the last 20 % mostly eval-like frame-0 starts.
- 250M is NVIDIA's 1.97B-step PPO schedule divided by 10, plus a 50M frame-0 stage (recomputed exactly). No paper
  measures where this training plateaus; FlashSAC's own dexterous curves still rise at 50M, so 125M is the test.
- Our references play at twice NVIDIA's speed (motion_speed 1.0 at 20 fps vs 0.5 at 30 fps), so we may need more steps,
  not fewer. The 20M tissue-box result (AUC 0.918) is weak evidence: that policy trained almost only at full assist.
- **Day 1 as written cannot measure a learning curve:** `logging.mode=disabled` records no training metric, and
  `store.sh push-run` keeps only the newest policy. Fixes are listed in note 23 §8 (not made yet).
- A half schedule (all thresholds × 0.5, 125M) composes as a Hydra override (config check only). Proposed A/B:
  {250M, 125M} × 2 seeds on public eps 12, 22, 27 (18 GPU-h, about $9–29). If it holds, a 20-policy cycle drops from
  about 40 to 20 GPU-h.

## Written, not run yet (first things to test)
- `hands_mp.py` → `mkref.py` → `pipeline_ep.sh` → `score_sim.py`. `README_ref.md` lists the checks to do first:
  - pinocchio frame/finger/task counts should be 67/22/11;
  - `daqp` must be available;
  - hand overlay alignment and handedness;
  - URDF warnings;
  - contact fractions;
  - FlashCHORD `load_reference` validation;
  - Hydra quoting of a path containing `=`.
- `perc.py` (perc4): render-and-compare detection check plus reworked VO. Episode 0 with `KF_MIN=250` scored worse
  (0.087): masking leaves fewer features, so a keyframe was added nearly every frame. A rerun with `KF_MIN=120` was
  interrupted. Validate it against perc2 per episode before adopting it.

## Key facts and gotchas
- **Cameras:**
  - Videos are stored upright; do not rotate them.
  - The mono stereo pair is left = `ego_cam_c`, right = `ego_cam_b`, about 75 mm apart. Rectified focal length
    ≈ 600.2 px, baseline 0.0755 m.
  - `ego_cam_a`'s `extrinsics_to_stereo_left` maps cam_a to **cam_b**: X_b = R X_a + t.
  - Stereo frame k pairs with cam_a frame k+1, with a few clips at k+2. cam_a is rolling shutter (31.6 ms per height).
- **Timing rule (note 06):** write `fps=20.0` and exactly N frames, train with `task.motion_speed=1.0` and `sim=rl`
  (20 fps). The default `motion_speed` of 0.5 silently breaks the frame mapping.
- **Quaternions:** the public parquet `pose` is `[x, y, z, qw, qx, qy, qz]`. The kit and evaluator export use xyzw.
- **Detection:**
  - OWLv2 text prompts fail on mono images.
  - FoundationPose's register score is not comparable across masks (a rack fragment scored 143, the true cup 73).
  - Use the scan-matching detector: SAM2 proposals × DINOv2 against 42 grey renders, a 3-D size gate and an
    intensity term.
- **Symmetric objects** (lid, cups, pot body) need spin disambiguation. Note 17 found marker-based correction works
  (marker-only lid AUC 0.977).
- **Room map (note 18):** a public-frames SfM map relocalises all eval clips with about 1–2 mm accuracy, worth about
  +0.06–0.07 AUC over our VO. Not yet integrated.
- **Spoon:** the parametric model is in `spoon/`. The scan-frame rule gives **frame A by a near-tie**
  (P(B) ≈ 0.40–0.45; ≈ 0.17 if the organisers' scan lacks markers). This contradicts note 13's "commit to B". Decide
  from evidence (owner's choice); the owner can check overlays visually on request.
- **Setup gotchas:**
  - Background jobs started from an interactive terminal must use `setsid nohup … < /dev/null`, or apt gets
    SIGTTIN-stopped.
  - FoundationStereo's top-level `Utils` module shadows FoundationPose's; purge it from `sys.modules`.
  - The FoundationStereo cfg needs `vit_size`. New transformers renamed OWLv2's post-processing function.
  - `warp-lang` is required by FoundationPose.
  - Two GPU jobs sharing a card can OOM.
- MediaPipe ≥ 1.x dropped `mp.solutions`; pin 0.10.14. pin 4.1 (pinocchio) has `buildModelFromMJCF`.
- CoACD collision hulls differ by platform; build and evaluate on Linux x86_64.

## GPU plan (from `docs/gpu-rental/report.md`)
- **Vast.ai RTX PRO 6000 96 GB**, about $1.0–1.2/h on demand or $0.5–0.6 interruptible, billed per second.
  - Filters: `cuda_vers>=13.0 cpu_cores_effective>=16 cpu_ram>=65536 reliability>=0.98`, 200 GB disk.
  - Check each host's storage and bandwidth prices.
  - Destroy instances instead of stopping them.
- Fallbacks: RunPod Community $1.69/h, Nebius $1.80/h, RunPod Secure $2.49/h.
- Costs: first public end-to-end test $4–12; first submission (20 policies on 5–10 parallel machines) $35–50;
  campaign about $110.
- To verify on the first host (under $5): throughput (and Max-Q variants), two jobs on one GPU, whether training can
  resume from a checkpoint (needed before using interruptible machines), and restore time.
- **Remote access:** an agent working from a cloud session needs its own SSH key added to the owner's Vast account, and
  the cloud environment needs outbound network access to the rented host. Never commit private keys.

## Running from a Claude Code cloud session (checked against the docs, 2026-10-20)
- **Cost:** included in the owner's Claude plan; usage counts toward the plan's limits; no charge for the cloud VM.
  The VM is small (about 4 vCPU, 16 GB RAM, 30 GB disk, no GPU), which is enough to orchestrate. All GPU work runs on
  Vast.
- **SSH out is blocked (measured 2026-10-20).** The proxy resets non-TLS traffic, including SSH to a real Vast box
  through `ssh3.vast.ai`. Everything runs over HTTPS instead:
  - instances are created through the API; the on-start script clones this repo and runs the job on its own;
  - results go to the HF store; logs come through the Vast API and the label;
  - boxes self-destroy at the end;
  - **interactive access:** `ops/vast.sh exec <run_id> '<cmd>'` runs commands on a box through `rexec.py` behind a
    Cloudflare quick tunnel. The URL and token are in the HF store at `access/<run_id>.json`. This works.
- **Vast API key:** a *network secret* on the environment (host `console.vast.ai`); the `Authorization: Bearer` header
  works. HF uses the same mechanism (host `huggingface.co`). Vast account env vars hold `HF_TOKEN` and `GH_TOKEN`
  (owner swapped in narrow tokens).
- **Permission mode:** Auto mode's classifier blocks the tunnel and `ops/vast.sh create`. The owner runs this work in
  **Accept edits** mode and approves each command.
- **Idle pauses:** the VM pauses after a few idle minutes. The conversation survives, but background shell commands
  and loops do not. Long jobs must therefore run on the GPU box by themselves (nohup + self-destroy + stall watchdog) and
  must never depend on the cloud session staying awake.
- Each session starts from a fresh clone, so commit and push everything. Private repos need the Claude GitHub App
  installed on the repo, or `/web-setup` from a terminal.

## Next actions, in order
1. **Done 2026-10-20:** owner checklist (Vast key, $25 credit, HF store `aebatirel/v2d-store`, narrow HF/GH tokens) and
   the **box 0 smoke test: all checks passed, cost $0.01** (details in the work log). Still untested: the stall
   watchdog's destroy path, `setup.sh` on the Vast image, throughput on the PRO 6000.
2. **Box 1 (2026-10-20, instance 56915259, running):** setup 10 min, IMPORTS-OK, env snapshot
   `pt2.11-cu130-py313-20261020` and weight mirror in the store; perc2 ep12 perception AUC 0.997 on Vast; resume test
   passed; two trainings on one GPU ≈ 45–50k steps/s combined. The first end-to-end score (AUC 0.009) was invalid:
   mkref's table fit picked the floor, so the objects fell 60 cm in sim. Fixed in 30d3633; retraining perc2 + oracle
   since 19:20 UTC (`ops/jobs/train_pair.sh`). Fixed on the way: missing pandas etc. in setup, pinocchio 4.1 call in mkref.
3. Box 1 `ops/jobs/day1.sh`:
   - setup and environment snapshot;
   - perc2 on ep 12;
   - resume test;
   - ep 12 trained twice at once, on perception objects and on the evaluation-only mocap oracle, which separates
     tracking error from robot error;
   - evaluate and `score_sim`.

   Then ep 22 and 27 from the snapshot.
4. Perception fixes, validated on public episodes:
   - detection check (perc4 verify);
   - marker spin for lid and cups;
   - VO drift (room map or loop closure);
   - track recovery (re-registration, bidirectional tracking, full-resolution depth);
   - rest snap and table snap.
5. Spoon: fit the template to the eval videos (`spoon/fit_spoon.py` skeleton), track it, decide the frame from
   evidence; ask the owner for visual checks of overlays.
6. Eval run: perception on the 20 eval videos → references → 20 trainings in parallel → evaluator → kit
   `pack_submission.py` → owner uploads. Commit the exact code first (provenance).
7. Iterate: up to 5 submissions a week, unlimited in the final 3 days. Train several seeds per episode and keep the
   best.

## Expected score (estimates, not measurements)
- Tracking on eval videos: about 0.72–0.81, depending on the spoon.
- First submission after the robot's losses: about 0.60–0.75.
- After fixes: about 0.75–0.85.
- The first public end-to-end test replaces these guesses.

## 2026-12-05 23:08 UTC: F1 RESULT, a Franka gripper where the human pressed (`results/f1-20261205/`)
- **Owner, about 22:30:** use a simple Franka gripper at the place closest to the human's pressure.
- **Setup:** standalone MuJoCo with FlashCHORD's scene and settings (10 ms step). No-hands floor 0.1754 / 0.6184 against
  0.176 / 0.619 (H-F0 holds).
- **Three amendments, each before its run:** 10 ms step; fingers coupled as on the real hand; fingers must not cross.
  Earlier runs kept as v0 / v1. The verdicts would be the same on v1.
- **G1** (collision-free, holds the load at ≤ 35 N, closest to the human thumb-vs-fingers pair). 8-copy mean, then on
  path out of 8:
  - ep39 pan: 0.244, 0 of 8;
  - ep18 pan: 0.741, 1 of 8;
  - ep18 sweeper: 0.633, **6 of 8**.
- **Verdicts:**
  - H-F1 (on path ≥ 6/8 on every hold): falsified. It holds on the sweeper only.
  - H-F2 (≥ the GPU-searched Sharpa): falsified by ep39 (0.244 vs 0.787). On ep18, G1 scores above every Sharpa grasp,
    but the pan row's margin comes from the sweeper; the pan itself is below its floor.
  - H-F3 (G1 ≥ G0 + 0.05): holds. The thumb–index mapping (G0) collides with the pans and carries nothing.
  - The 2 ms run gives the same verdicts.
- **Why the pans fail:** the gripper lifts the ep39 pan (5 of 8) but it pivots 34–39° about the jaw axis and falls out.
  - In the simulator each jaw touches at 1–3 points with no torsional friction, so the pad acts as a hinge.
  - The load check assumed 4–15 contacts per jaw.
  - This is the same mechanism as the Sharpa hand's failure.
- **Next hypotheses (not run):**
  - pads with torsional friction (condim 4 on the pads only);
  - grasp choice from settled contacts plus a twist check;
  - closed loop.
- No machine running. Cost $0. N2b re-rent still awaits the owner.

## 2026-12-06 07:10 UTC: owner "do all" + N2b go-ahead
- **N2b re-rent running:** box 64361681 (offer 61520314, France, $1.424/h, fast NVMe), run `20261206-n2b2-92761c8`, code
  92761c85, started 07:08. Expected about $1.4–1.7. Credit $7.42 before.
- **F2 pre-registered** (`stepF2_prereg.md`): torsional pads, settled-contact selection, closed loop; factorial. Building
  on CPU.
- **07:21 F2 at 10 ms done (16 runs, fef8dc49); all four primary hypotheses falsified.** T0S0C0 reproduces F1. G1,
  on path out of 8 (ep39 pan / ep18 pan / ep18 sweeper):
  - F1 (T0S0C0) 0 / 1 / 6; torsional pads (T1S0C0) 0 / 2 / 4; settled selection (T0S1C0) 1 / 0 / 5;
    closed loop (T0S0C1) 0 / 2 / 5; all three (T1S1C1) **4** / 2 / 4.
  - Pads plus settled selection carry the ep39 pan (T1S1C0 3 / 8, 0.441; T1S1C1 4 / 8, 0.569; F1 0.244). It is the
    F1 grasp with a squeeze of 57 N instead of 27 N, which the twist check asks for. Neither change alone helps.
  - The ep18 pan still drops in every condition: it slides about 13 mm toward the fingertips as it is lifted and turns
    about the approach axis, not the jaw axis (post-hoc).
  - 2 ms sensitivity running on CPU. N2b box at episode 13 of 18.
- **07:27 F2 RESULT** (`docs/research/grasp-vision-2026-12-03/results/f2-20261206/`):
  - All four primary hypotheses are falsified at 10 ms. At 2 ms, H-T and H-S pass their absolute criteria, but only
    because F1 itself does (0 + 4 copies on the pans at 2 ms).
  - The ep39 pan gain (T1S1C1: 4 / 8 at 10 ms, 5 / 8 at 2 ms) comes from the squeeze, not the pads.
    - Pre-registered probe (addendum 1): F1's grasp at a fixed 57 N carries it without pads (4 / 8) and with them
      (3 / 8). My twist-capacity explanation is falsified.
    - F1's squeeze rule was too low (26.5 N).
  - The ep18 pan slides out along the fingers in every G1 condition. A grasp 15.6 cm from the human pair carries it
    (G2 under T0S1C0, 5 / 8).
  - The loop sits at its limits and adds ≤ 0.065. CPU, $0.
- **07:35 N2b fix B RESULT** (`docs/research/grasp-vision-2026-12-03/results/n2b-B-20261206/`): both hypotheses are
  falsified; not adopted.
  - The box ran 07:09–07:29 (19 min) and destroyed itself. Cost about $0.5 at its hourly price; credit $7.42 → $6.45
    at 07:35, with billing still being posted.
  - **H-B1:** the ep 11 blue cup is still untracked. The centroid is > 20 mm off in 29 % of frames (base 18 %), worse
    in the stacking segment (frames 60–104). The beige cup is unchanged.
  - **H-B2:** the ep 18 sweeper goes from tracked to untracked (3.07 → 8.12 mm); mean +0.244 mm. The other 23 objects
    are within 1 mm.
  - [H] The ownership test renders the occluded cup at its own already-slid estimate, so the occluder's pixels are
    kept. The CPU check before the run used mocap for that pose.
  - No machine running. No further N2b GPU spend proposed.

## 2026-12-06 08:44 UTC: owner "Sure go ahead" (about 08:23): F3 on fresh holds and N2c, both CPU, $0
- **N2c RESULT** (`docs/research/grasp-vision-2026-12-03/results/n2c-20261206/`): both hypotheses falsified; not
  adopted.
  - The anchor never fired on the ep 11 blue cup: its track already jitters 10–15 mm and 3–28° before the beige cup
    arrives, so the "still" precondition fails.
  - It harms board 1 in ep 23 / ep 24 (+1.0 / +1.7 mm). It is neutral on the containers.
  - Three ep 11 fixes are now falsified (A, B, C). No further work is proposed on this case without new evidence.
- **F3 prep running** (`scripts/f3_prep.sh`, detached, two at a time): 13 fresh E2E episodes.
- **F3 pre-registered (08:48)** (`docs/research/grasp-vision-2026-12-03/stepF3_prereg.md`), before any Franka rollout
  on the fresh holds. Arms R0 (F1 rule), R70 (squeeze 70 N), RS (settled contacts + torsion), G1 only, 10 ms.
  - Prep: eps 11 and 40 done at 08:47; the other 11 running detached (`$G/f3/prep.log`, ALLDONE when finished).
  - Next: `f3_holds.py` on all 13 episodes, then `f3_run.sh` per included hold and arm.
  - **08:54 running:** rollouts done for eps 11 / 40; ep 0 and 13 queued.
  - `$G/f3/auto.sh` starts each remaining episode once its prep is DONE. It writes AUTODONE to `$G/f3/runs/queue.log`.
  - Collect with `scripts/f3_collect.py` after merging the `holds_ep*.json`.
  - **09:43:** prep and rollouts done for eps 0, 11, 13, 22, 23, 24, 26, 40 and 41 (ep 41's rollouts starting).
    Eps 42–45 are still in prep. No failures so far.

## 2026-12-06 10:16 UTC: F3 RESULT: the squeeze rule does not matter on 16 fresh holds (`docs/research/grasp-vision-2026-12-03/results/f3-20261206/`)
- **H-F70a falsified:** R0 42 = R70 42 on-path copies. **H-RS falsified:** RS 41. H-F70b (no harm) holds.
  - At 2 ms: R0 43 = R70 43.
  - 5 / 16 holds reach ≥ 6 / 8 in every arm.
- **Failures come before or after the squeeze:**
  - no feasible two-jaw pose on flat boards (3 holds);
  - our reference starts the object unstable (2; `support_fill` had flagged both);
  - hold starts at frame 0 (1);
  - jaws lose a heavy pot or miss a side-approached one (2);
  - held, then lost or off the path (2);
  - the ep 11 blue cup follows our track's false lift (1).
- **Simulator caveat:** at 10 ms the 15 g fingers close in one or two frames and can tunnel through thin parts
  (9–17 mm). At 2 ms penetration is ≤ 1.3 mm. F2's ep 39 pan probe is unaffected (0.7 mm).
- **Proposed, not run:**
  - H1: the existing flags predict failures;
  - H2: cap the jaw closing speed;
  - H3: a load-aware grasp choice for heavy pots.
- No machine running. Cost $0.

## 2026-12-06 12:18 UTC: F4 RESULT: a speed cap does not make 10 ms trustworthy; grip the pot's body, not its handle (`docs/research/grasp-vision-2026-12-03/results/f4-20261206/`)
- **H2 (speed-limited close) falsified:**
  - the ep 0 lid still tunnels 19 mm (the pads slip after the first touch);
  - R0 at 10 ms with the cap totals 39 against 43 at 2 ms;
  - on fresh holds, 10 ms with the cap differs from 2 ms by ≥ 2 copies on 4 of 5.
  - Keep 2 ms for decisions.
- **H3 (load-aware choice):**
  - H3a not falsified (ep 42 pot G2 8 / 8; ep 43 pot G3 6 / 8);
  - H3b falsified (ep 11 blue cup 3 → 0; totals 43 = 43);
  - H3c (held out) not falsified: G3 12 against G1 9; G2 16.
- **H1 (screen) not falsified, very weak:** one fresh hold flagged (ep 2 lid, fails). Pooled with F3: flagged 0 / 4,
  unflagged 6 / 14 succeed (p 0.16). It catches 4 of 12 failures.
- **Post-hoc (`where_pots.txt`):**
  - On 8 pot holds, body grips succeed in 8 of 8 arm-holds when nothing overlaps.
  - Handle grips succeed in 1 of 14. G1 follows the human's handle grip and fails on all 6 pots where it lands on the
    handle.
  - G2's body grip passes through the lid when one is on (eps 0 and 2): selection reports `pen_other_mm` but does not
    reject on it.
- **Proposed, not run:**
  - H5: lowest F_min among collision-free candidates, no distance limit;
  - H6: torsional pads on handle grips;
  - H2': keep the cap through the squeeze.
- No machine running. Cost $0.
- **Stray file:** `/runs4/_ep_h.log` is outside the repo, from an empty-job-list call. The safety check refused the
  `rmdir`, so it is left in this disposable container.

## 2026-12-06 13:00 UTC: F5 RESULT: all three fixes falsified; pots fail on the handle, and the body is out of reach under a lid (`docs/research/grasp-vision-2026-12-03/results/f5-20261206/`)
- **H2' (squeeze only while both pads touch, checked every physics step) falsified.**
  - The ep 0 lid still tunnels 5.5 mm at 10 ms.
  - Gated 10 ms against gated 2 ms: R0 36 vs 42, R70 41 vs 45.
  - The gated law flips no verdict at 2 ms.
  - **Use 2 ms for anything decided by a rollout.**
- **H5 (G4: lowest F_min, no overlap with other objects) falsified** on all three parts.
  - With the lid on, G4 falls back to the handle root and fails (3 and 0 of 8).
  - The ep 44 pot (never run before) gets a body grip from above: lifted 7 / 8, on path 2 / 8.
- **H6 (torsional pads) falsified:** the handle pots score the same as without torsion (0, 0, 0, 2, 0, 0).
- **Post-hoc** (`twist_pots.txt`, GT-free): handle grips fail in two ways.
  - Twisted out about the jaw axis while held (33–35° by g + 20).
  - Pushed 1.7–3.5 cm by a finger on the approach, before the jaws close. Selection does not check collisions along
    the path to the grasp.
  - Body grips with no overlap succeed 8 of 9; handle grips 1 of 16.
- **Proposed, not run:**
  - H7: collision check along the approach path;
  - H8: a body-first part rule.
  - No held-out public data remains. A real test needs new recordings or the owner's decision on eval episodes.
- No machine running. Cost $0.

## 2026-12-06 13:39 UTC: F6a RESULT (owner "go ahead with all" after F5): body-first wins on the pots; fixing the approach push does not rescue handle grips (`docs/research/grasp-vision-2026-12-03/results/f6-20261206/`)
- 108 runs on development holds, CPU, $0.
- **H7 (approach-path collision check) falsified:** it never changes G1.
  - The pots were pushed because the simulated pot settles about 1 cm and 4° from our reference before the approach,
    not because the path hits the pot.
- **H7' (look, then move: carry the approach by the object's pose) removes the push** (3 / 3, no contact before the
  close). But handle grips still fail by twist, sag or squeeze-out, and the totals fall (G1 52 → 46).
- **H8 (G5, body-first: avoid thin parts, then lowest load with no overlap):**
  - no harm (H8a);
  - 4 of 7 lid-off pots, short of the 5 pre-registered (H8b falsified). The misses have no reachable body grip.
  - Total 71 against G1's 52 on 21 holds, from 3 holds that switch from handle to body: two pots 0 → 8, the dust pan
    0 → 3.
- **Next: F6b**, a held-out GT-free check on the six eval episodes with a pot.
  - G5 against G2 / G4, CPU tier, frozen before any eval rollout.
  - The GPU tier (eval pressure maps, about $1) waits for the owner's go-ahead on cost.

## 2026-12-06 13:55 UTC: F6b RESULT (held-out eval pots, GT-free): body-first succeeds once in five; the pot is lifted, then swings out of a 10 N rim pinch (`docs/research/grasp-vision-2026-12-03/results/f6b-20261206/`)
- **Setup:**
  - the six eval episodes with a pot (1, 3, 5, 6, 8, 28); 11 holds, 6 of them pots;
  - October pack references; pre-registration frozen at 13:48 before any eval rollout;
  - CPU, $0. No ground truth exists or was read.
- **E1 falsified:** G5 on the body reaches ≥ 6 / 8 on 1 of 5 pots (ep 3 6; ep 5 0; ep 6 2; ep 8 1; ep 28 0).
  - F6a's development result (body grips 8 of 9) does not transfer.
- **E2 untestable:** G2 = G4 = G5 on every lid-off pot.
- **E3 not falsified:** ep 1, lid on, falls back to the handle: 0 / 8.
- **Failure mode** (post-hoc, not tuned on):
  - every rim pinch has a load-check F_min of 0, so it squeezes at the 10 N floor;
  - the pot lifts (4–7 / 8) but swings 15–56° about the pinch by g + 20, then drops.
  - **Hypothesis:** the LP reads the curved rim as resting on the pads. Next test, on development holds: one soft
    contact per pad.
- **Held-out data:** these pots are now seen for G2 / G4 / G5. G1 on the eval episodes needs the GPU tier (about $1),
  which waits for the owner's go-ahead.

## 2026-12-06 14:33 UTC: owner "Go ahead" (14:29): H9 pad-model squeeze (CPU) + eval WiLoR / HACO box (GPU, about $1)
- **GPU box running:** instance 64414518, RTX 4080, Pennsylvania, $0.264/h; run `20261206-evalmano-dac634a`.
  - Job `ops/jobs/gcp_p1_mano_eval.sh` (commit dac634a): WiLoR + HACO on the 20 eval cam-a videos, videos only.
  - Expected about 1.5 h, about $0.40 (estimate). Ledger planned line $0.60. Credit before: $6.45.
  - Output: HF store `runs/20261206-evalmano-dac634a/results/gcp_p1_mano_eval/wilor_haco/`. The box destroys itself.
- **CPU, in parallel:** H9 (each pad as one soft contact in the squeeze rule), pre-registered and tested on development
  holds only; then Franka prep of the 14 other eval episodes and the F6c pre-registration.

## 2026-12-06 14:54 UTC: F7 / H9 RESULT (development, CPU, $0): the pad-normal load check raises rim-pinch squeezes; total 71 → 74; F6c will use the patch model (`docs/research/grasp-vision-2026-12-03/results/f7-20261206/`)
- 50 runs, all exit 0, 14:42–14:53. Pre-registered in `stepF7_prereg.md` (4f9891ad).
- **Patch** (each pad's contact points with the pad normal): H9a 3 of 4 (rim pinches now ask for 12–16 N, so a
  23–33 N squeeze), H9b 74 vs 71 with no big loss, H9c ep 44 pot 2 → 6. All not falsified.
- **Soft** (one soft point contact per pad): 4 of 4, 73, ep 44 2 → 7. Often hits the 70 N cap; the dust pan drops to 0.
- Gains: ep 12 blue cup 0 → 4, ep 44 pot 2 → 6. Loss: ep 40 dust pan 3 → 2. Everything else identical.
- Post-hoc: on ep 44 the pot no longer swings out (6–8° against 26–39° with the 10 N squeeze), the F6b failure mode.
- G1 on the three handle grips stays 0 / 8 either way: squeeze does not rescue handle grips.
- **Decision (pre-registered rule): F6c uses `--squeeze_model patch`.**
- Still running: GPU box 64414518 (WiLoR + HACO on the eval videos) and the Franka prep of the 14 other eval episodes.
  Next: F6c pre-registration, frozen before any eval rollout.

## 2026-12-06 15:29 UTC: F6c frozen (d6772592); eval GPU box done ($0.18); eval pressure maps running (CPU)
- **F6c pre-registration** (`docs/research/grasp-vision-2026-12-03/stepF6c_prereg.md`), frozen before any eval pressure
  map or eval rollout. Tests on unseen cells only: C1 part rule (body vs thin grips), C2 G5 vs G1, C3 / C4 patch squeeze
  no harm / helps. Collector `scripts/f6c_collect.py`.
- **GPU box 64414518:** all stages OK, exit 0 after 25 min, self-destroyed 15:00. Cost $0.18 measured (credit 6.45 →
  6.27). 0 instances. WiLoR + HACO output for the 20 eval videos is in the HF store and the scratchpad only.
- **Franka prep:** the 14 eval episodes F6b did not use are prepared (grasp lock rc 0 on all).
- **Hold list preview** (no pressure map needed for inclusion): 31 included holds, F6b's 11 plus 20 on the 14 unseen
  episodes (cups, spoons, pitcher, sweepers, dust pans, wooden pieces; no pot).
- **Running:** `pressure_map.py --gt none`, one process per episode, four at a time, since 15:28 (about an hour,
  estimate). Then `pm_targets.py`, the hold table appendix, and 62 Franka runs (C6 contact, P6 patch) on CPU.

## 2026-12-06 17:30 UTC: F6c runs started (62 Franka runs, CPU, $0); all inputs GT-free
- Eval pressure maps done for all 20 episodes (17:09), pm targets 17:27. 31 included holds, 28 with a thumb + index
  pair. Hold table appended to `stepF6c_prereg.md` before any rollout (95d9fa18).
- Runs: C6 (contact squeeze) and P6 (patch squeeze), `--arms G1,G2,G4,G5`, three at a time from 17:28. Queue log
  `$G/f6c/queue.log`; collector `scripts/f6c_collect.py`.
- No machine rented. Vast credit $6.27.

## 2026-12-06 18:04 UTC: F6c RESULT (held-out, all 20 eval episodes, GT-free): the patch squeeze helps (+6), but the pipeline carries 3 of 18 new holds; the part rule is not general (`docs/research/grasp-vision-2026-12-03/results/f6c-20261206/`)
- **Cost:** GPU $0.18 measured (box 64414518, self-destroyed); CPU $0. 62 runs, all exit 0. No machine running; Vast
  credit $6.27.
- **Verdicts (unseen cells):**
  - C1 part rule: body 2 / 20 vs thin 2 / 26. Formally not falsified, no real difference; equal without
    scene-flagged holds.
  - C2 G5 > G1: 5 vs 2, one hold decides.
  - C3 / C4 patch squeeze: 37 vs 31 (no big loss), and 25 vs 19 without scene-flagged holds. Not falsified.
- **Final pipeline (G5 + patch) on unseen holds:** 37 / 144 copies (26 %; development 51 %); 3 of 18 holds ≥ 6 / 8.
  - Cups drop mid-hold; spoons twist out of the pinch.
  - The ep 20 pitcher is a scene error: the reference puts it above its support.
  - Flat wooden pieces have no candidate.
- **Finding on F6b's six pots (descriptive):** with a human pair, ties among zero-F_min rim pinches break to an
  11.3 mm pinch instead of F6b's 15.7 mm one. G5 then holds 38 of 48 at the same 10 N (F6b 9 of 48), 45 of 48 with
  patch. The failing development pot ep 44 also used the 15.7 mm shape. F6b's "light squeeze" reading is incomplete
  (note added to the F6b README).
- **No held-out Track 3 data remains.** Next ideas need new episodes for a clean test:
  - (hypothesis) break load-check ties by F_min_q or a stability score;
  - fix references that float objects;
  - give flat pieces a candidate.

## 2026-12-06 22:30 UTC: F8 (owner: "tie-break fix and the input fixes"): COM tie-break adopted (weak), scene-consistency step adopted (+5 on development), boards need a slide primitive (feasible on 2 of 3) (`docs/research/grasp-vision-2026-12-03/results/f8{a,b,c}-20261206/`)
- **Scope and cost:** development holds only; CPU here, $0. No machine running; Vast credit $6.27. No held-out
  Track 3 data remains, so these are development results.
- **F8a, tie-break** (pre-registered `stepF8a_prereg.md`, d97b2f68):
  - The pot tie is two candidates, a 15.7 mm and an 11.3 mm rim pinch. F6c's suggestion (F_min_q) would pick the
    failing one; its README is corrected.
  - Census of all 99 tied candidates on 15 holds: COM-nearest 66, candidate order 64, random 65.7, F_min_q 65.
    **Adopted by the pre-registered rule** and made the default (`--tiebreak com`).
  - The gain is only on pots (ep 44 6 → 8). Without the pots, COM loses 28 vs 29.
  - Headroom: the best tied candidate gives 86, and no selection-time scalar predicts it. Hypothesis H10: a
    planning-time robustness check in simulation.
- **F8b, scene consistency** (pre-registered `stepF8b_prereg.md`, 14b612f9; new `pipeline/scene_consistency.py`):
  - The fix: rest gate → stable-pose snap → smallest clearing move → drop → small settle.
  - Fixes lids inside pots, floating racks, small tilts. Floor drift ≤ 1 mm on all fixed objects.
  - Leaves real tracking errors reported and unchanged: ep 11 beige cup 44.5°, ep 21 pitcher 59.5°, ep 26 pot in the
    rack.
  - Franka G5 on the 8 affected holds: **21 → 26**, no loss; the gain is ep 2's lid, 2 → 7, as predicted.
    **Adopted.**
  - Caveat: the score target is the corrected reference.
- **F8c, boards** (feasibility, not pre-registered):
  - No two-jaw grasp exists where they lie: 132 mm width > the 80 mm opening, and the table blocks a thickness pinch.
  - Slid 45 mm to the table edge, ep 23 and ep 24 h1 get 43–52 candidates at a 47–54 N squeeze. ep 24 h0 (121 mm from
    the edge) and eval ep 25 h0 (no time before the lift) stay out of reach.
  - Proposed slide-to-edge primitive H11 (Hang et al. RA-L 2019): **not built**.

## 2026-12-07 09:07 UTC: Franka score summary (CPU only, $0) and a correction
- **Correction:** F8a's T1d baseline was F6a's 21-hold total (74). F7's G5 total over its 22 holds is **80**; T1d is
  **82**, not 76. Verdict unchanged (`results/f8a-20261206/README.md`).
- **Franka, development** (on-path copies against OUR reference; 19 holds with a candidate, 8 copies each):
  - copy the human contact location (G1) 52 / 144 → simulator-checked pick (G5) 71 / 144 → patch squeeze 74 / 144
    (18 holds, F6a's set);
  - 80 / 152 with ep 44 (F7); 82 / 152 with the COM tie-break (F8a);
  - about 87 / 152 with the scene fix as well (**estimate**: F8a and F8b were measured separately).
  - The three flat boards have no candidate (F8c).
- **Franka, held-out eval episodes** (frozen rules, F6c): 37 / 144 copies on path (26 %), 3 of 18 holds ≥ 6 / 8; lifted
  in 90 / 144. F8 is untested there, and every episode has now been seen.
- **Owner's next question (open):** a pressure-map load check, the grasp-type seed for multi-finger hands, and "grasp
  translation" across embodiments. Literature notes: `lit-pressure.md` §9.

## 2026-12-07 09:54 UTC: G (owner "build all"): load check, grasp type, grasp spec + translation, type seed (`docs/research/grasp-vision-2026-12-03/results/g-20261207/`)
- Pre-registered `stepG_prereg.md` (635a0205). CPU here, $0. Development and fresh public episodes only.
- **G1 / H13 falsified:** a literature band (> 3× weight at μ = 1 = implausible) does not find wrong tracks (AUROC 0.53
  on both data sets). It flags grasps far from the COM; post-hoc, the lever correlates with the flag (ρ 0.59). A band
  that scales with the lever is the LP itself, so no independent check exists without measured forces.
- **G2 / H-G2a falsified:** pressure-map palm share vs Hands23 power / precision AUROC 0.44, κ −0.03. No validated
  grasp-type signal exists; a grasp-type check needs labelled examples.
- **G3:** `pipeline/grasp_spec.py` builds the object-centric job description per hold (mass, load, lever, task-force
  class, minimum grip, contact regions, opposition pair); 38 holds built (scratch; summaries in git).
  - **H12-F falsified:** the human's opposition pair as a Franka tie-break: 63 vs random 65.7 (COM 66).
- **Running:** Sharpa searches for H12-S (S: spec contact IK, T: power wrap at the human's place, U: power wrap at the
  COM, no human) and G4 (type seed), two lanes from 09:40, expected done about 11:30 (estimate). Outputs
  `$G/gsharpa/`; collector `scripts/g_sharpa_collect.py`. No machine rented.
- **11:43 Sharpa update:** 5 of 6 arm-episode runs done; U ep18 (phase 1) and T ep39 remain, expected done about 12:25
  (estimate). Interim, not verdicts: ep39 dust pan, U (wrap at the COM, no human) 0.797 vs C 0.167, S 0.370.

## 2026-12-07 11:44 UTC: GL, grasp-type labels for the 47 G2 holds by a blinded model (`docs/research/grasp-vision-2026-12-03/results/gl-20261207/`)
- Owner: "label the 47 hold with you (a vlm) but we gotta know what kind of grasp types are there first". Label set
  `gl_label_guide.md` (Feix 33 + non-prehensile palm / fingers + hook, factorised); pre-registered `stepGL_prereg.md`
  (c6edcb76) before any label. Public video only; $0.
- Two blinded passes (sub-sessions that saw only the guide and image sheets) agree well: coarse κ 0.80, Feix exact
  70 %. **H-G2c falsified:** palm load share vs model power / not-power AUROC 0.48 (30 holds).
- **Types present:** mostly prehensile; #6 Prismatic 4 Finger (precision) most common, then power wraps (#3, #1);
  no hooks; 4–6 non-prehensile. Confidence mostly low or medium.
- **Post-hoc:** Hands23 agrees with the model labels (κ 0.50), so G2's disagreement came from the pressure map. The
  minimum-force LP gives the palm zero load on 23 of 30 holds. Palm contact presence separates better on the 10
  clear-view holds (AUROC 0.90, only 3 non-power): a new hypothesis, to test on owner labels or HOGraspNet.
- **Owner actions:** 12-hold spot check (PDF sent; random seed 1); TouchScale gate; HOGraspNet form (URL into the
  private HF store as `private/hograspnet_url.txt`).

## 2026-12-07 12:26 UTC: G Sharpa verdicts (CPU here 09:40–12:25, $0; `results/g-20261207/README.md`)
- 8-copy means, C (copy + search) / S (spec contact IK) / T (wrap at human's place) / U (wrap at COM, no human):
  ep 39 dust pan 0.167 / 0.370 / 0.667 / **0.797**; ep 18 dust pan **0.658** / 0.402 / 0.545 / 0.455; ep 18 sweeper
  **0.603** / 0.510 / 0.555 / 0.000.
- **H12-S1 falsified** (spec "where" via IK beats the copy on 1 of 3). **G4 not falsified**: the unedited wrap reaches
  C's best search fitness at 32 evaluations vs 128 / 160 on 2 holds. **H12-S2 not falsified but fragile**: one of T's
  two wins is U's ep 18 collapse (all 8 copies 0); on ep 39 the no-human wrap is best of all.
- Reading: a robot grasp form chosen by the robot (wrap at the handle) is a good search seed and fixes the ep 39 copy
  failure; the human's place adds no clear value. n = 3.
- **Owner asked next (during the collection):** classify our fitted hand poses into Feix grasp types (Feix et al. THMS 2016).

## 2026-12-07 12:37 UTC: GC, Feix grasp types from the fitted hand poses — FROZEN, rerun running (CPU here, $0)
- Owner: "based on the hand pose estimations we have can you tro to classify them" (Feix et al. THMS 2016).
- `pressure_map.py --hand_dump` (41dc3dd6) writes the fitted hand of every matched frame (vertices, joints, signed
  distances; MANO-derived, scratch only). Rerun of the 13 E2E + 3 dev episodes, same flags as G2 (`--gt none
  --no-anchor`), 4 parallel, started 12:30 (`$G/gc/run.sh`, queue `$G/gc/queue.log`).
- Frozen at cb6750ec before any label comparison: `stepGC_prereg.md`, `scripts/gc_classify.py` (Feix's factors from
  the hand geometry: contact parts, opposed push directions, palm / side / pad opposition, functional thumb, 17-cell
  prototype), `scripts/gc_score.py`. H-GC1: κ(coarse4 vs GL consensus) ≥ 0.40; H-GC2: power vs not ≥ 0.40.
- Pre-freeze change, disclosed: the thumb metacarpal-angle rule (35°) called an unlabelled power wrap (H13) adducted
  at 13–21°; replaced by Feix's functional definition. Smoke-test holds seen without labels: H07, H12, H13, H30, H43.
- Next: rerun done → check it reproduces the original pm records → classify the 47 holds (+ 6 / 14 mm) → score → write up.

## 2026-12-07 13:05 UTC: GC result: the fitted hand does not carry Feix grasp type (`results/gc-20261207/README.md`)
- **H-GC1 falsified:** classifier coarse class vs the GL consensus κ 0.076 (CI −0.06–0.22; 41 holds).
  **H-GC2 falsified:** power vs not κ 0.061. Hands23 vs consensus κ 0.49; classifier vs Hands23 −0.20. Contact 6 / 14 mm: κ 0.09 / 0.04.
- The fitted hands come out as power 31, other 14, precision 2. Cells: #18 / #26 pad power 19, none 14, #31 Ring 5,
  #3 wrap 5, #14 2, #28 2. The labels' most common type (#6 Prismatic 4 Finger, cell 12) never comes out. The white
  pot wraps are found (9 of 9), but nearly every precision hold is called power.
- Post-hoc: the thumb, index and middle (including their proximal segments) touch in ~95–100 % of frames in BOTH
  classes, 2–3 mm inside the mesh. Only the palm differs (0.67 vs 0.09 of frames; AUROC 0.60).
- Hypothesis H-GC3: the fit's contact pull (`pull_mm` 15 → within 2 mm) manufactures contact. Falsifier: refit
  with the pull off or restricted to the fingertips; falsified if precision holds keep proximal contact ≥ 80 % or κ < 0.20.
- The rerun reproduces G2 / GL's records exactly (47 holds, 3,597 frames). Scorer sensitivity bug fixed after the
  first run (verdicts unchanged).
- Next options (owner): (1) H-GC3 refit test (CPU, $0, ~35 min); (2) the rules on HOGraspNet true hands (needs the
  form URL); (3) take grasp type from images (Hands23 or VLM) instead of the fit.

## 2026-12-07 18:24 UTC: GC2 running (owner "You can do all 3"; CPU here + Gemini API, est. ≈ $1.5)
- Frozen at f253d2ab: `stepGC2_prereg.md`; `hand_fit.py` `pull_verts`; `pressure_map.py --pull_region / --pull_by_hold
  / --fit_report`; `gc2_run.sh`, `gc2_fc_map.py`, `gc2_gemini.py`, `gc2_score.py`.
- Literature (read today): ObMan's attraction acts only on fingertip + palm regions; ContactOpt pulls toward a predicted
  contact map; ours pulls every vertex within 15 mm.
- (1) Refit arms B (frozen), F0 (no pull), FR (fingertips + palm), started 18:23:59 (task b6xnkfhv6, queue
  `$G/gc2/queue.log`, ~2.2 h for the four arms). H-GC3: F0 precision-hold proximal contact < 0.80 (B 0.93). H-GC4: FR κ ≥ 0.40.
- (2) BLOCKED: HOGraspNet URL not in the store; attaching the YCB-Affordance repo (open substitute) was denied.
- (3) FC arm (pull region from Hands23's image class) in the same queue; Gemini (`gemini-pro-latest` →
  gemini-3.1-pro-preview) two passes with the frozen GL guide on the GL sheets (task bw7u21h4b). H-GC6: κ ≥ 0.40.

## 2026-12-07 20:44 UTC: GC2 done (`docs/research/grasp-vision-2026-12-03/results/gc2-20261207/README.md`)
- (1) **H-GC3 falsified**: with the pull off (F0), precision holds keep proximal-finger contact (0.83 vs 0.93 with the
  uniform pull; bar 0.80). **H-GC4 falsified**: classifier κ 0.076 with the ObMan-style fingertip + palm pull (FR),
  0.043 with no pull. FR and the image-conditioned FC change no hold's coarse class. No-harm passes (FR ≈ B; F0 −35 %
  deep vertices, +13 % 3-D error). The finger-wide contact comes mostly from the starting pose, not the pull.
- (3) **H-GC6 not falsified**: Gemini (another model family; frozen GL guide and sheets) vs the GL consensus κ 0.50,
  power vs not 0.75; Gemini pass-to-pass 0.73. Types: #6 Prismatic 4 Finger 16, #3 Medium Wrap 10, #1 4, #5 4, ...
  Combined spec: by Gemini's type, the fitted palm touches in 0.51 (power) vs 0.04 (precision) of frames.
- (2) **Blocked**: HOGraspNet URL not in the store; YCB-Affordance repo attach denied. H-GC5 pre-registered.
- Cost: CPU here; Gemini ≈ $2.3 (95 calls; estimate from list prices).
- Next (owner): option 2 access (HOGraspNet form URL, or allow attaching enriccorona/YCB_Affordance read-only);
  H-GC7 (is WiLoR's articulation already closed? dump the starting hand, CPU ~35 min); use image type (Gemini /
  Hands23) as the grasp-type source in the spec and the G4 seed.

## 2026-12-08 11:46 UTC: GC5 (option 2, H-GC5) on HOGraspNet — FROZEN, run next (CPU here, $0)
- Owner gave the HOGraspNet repo and data link (link kept in the private store, `private/hograspnet_url.txt`).
  Downloaded per the README: labelled frames of the 5 "small" subjects (182 sequences, 363 trials, 27 classes; data
  in scratch only, academic-use terms).
- Frozen: `stepGC5_prereg.md`, `scripts/gc5_hog.py` (numpy MANO = manopth settings of the dataset's own
  visualization; rebuild matches the dataset's joints to 0.0 mm median), `scripts/gc5_score.py`.
- H-GC5: κ(frozen rules at 10 mm, label coarse) ≥ 0.40 over trials; H-GC5b: precision trials' proximal contact
  < 0.80 (fitted hands: 0.93).

## 2026-12-08 11:54 UTC: GC5 RESULT (HOGraspNet, option 2) (`docs/research/grasp-vision-2026-12-03/results/gc5-hog-20261208/README.md`)
- **H-GC5 falsified:** the frozen rules on HOGraspNet's well-fitted hands give κ 0.089 (CI 0.035–0.146; 363 trials,
  182 sequences; power vs not 0.22). So GC's failure is not only the fit: the rules fail on correct hands too.
- **H-GC5b not falsified:** true precision grasps touch with the proximal index / middle segments in 0.45 of frames
  (our fitted hands 0.93); palm 0.00 on precision vs 0.56 on power (AUROC 0.71). The fitted fingers are wrong as well.
- Post-hoc: opposition from mean contact normals misses pinches (thumb–finger angle median 96° on precision vs 136°
  on power; fingertip normals point along the finger). 193 of 363 trials → 'other'. Loosening the angle to 70° gives
  κ 0.23 at best.
- Consequence: type from images (Gemini κ 0.50 / 0.75 power), not hand rules. Fix the finger pose for where-to-press.
  New hypotheses H-GC8 (per-type finger prior from HOGraspNet) and H-GC9 (learned classifier, subject-held-out), not
  run. $0.

## 2026-12-08 12:20 UTC: owner "do whats neccessary" → GC7, GC8, GC9 (all CPU, $0)
- **GC7 running** (frozen db232603, `stepGC7_prereg.md`): arm S = frozen fit + starting-hand dump, 16 splits, started
  12:03 (bnzl66843); ~15 min per split under contention, ETA ~13:05.
- **HOGraspNet fetch running** (`hog_fetch.sh`, started 12:01): 94 more subjects, batches of 10, compact extract to
  `$S/hogx/npz`, raw deleted. S01–S09 need a manual extract (zero-padded folder names).
- **GC8 / GC9 frozen** (ca3b3d03, `stepGC8_prereg.md`): a per-type finger bend-angle prior from HOGraspNet train
  subjects, chosen by Gemini's image type, added to the fit (arm P); a HistGradientBoosting grasp classifier on
  HOGraspNet hands, tested on held-out subjects (S5, S10, …, S95), then applied to our hands. Unit test of the prior
  term passed (off = bit-identical to the frozen fit).

## 2026-12-08 12:51 UTC: GC7 RESULT: the fit starts from closed fingers (`docs/research/grasp-vision-2026-12-03/results/gc7-20261208/README.md`)
- Arm S (12:03–12:48, 16 splits rc 0) reproduces GC2's arm B fitted hands exactly (47 files, max diff 0).
- **H-GC7a claim supported:** the starting hand's index/middle-proximal contact on GL-consensus precision holds is
  already 0.872 (fitted 0.928; n 19).
- **H-GC7b claim supported:** start curl 102.1° vs HOGraspNet precision 64.1° / power 73.8° (midpoint 68.9°). WiLoR
  starts more closed than true grasps of either class (closest to Medium Wrap / Small Diameter). The fit then closes
  them further, by +9.1° median.
- By Gemini image type, the start curl is the same for every class (≈ 100°): WiLoR's articulation does not follow the
  type. So the decision rule points to H-GC8 (per-type finger prior).
- Fetch: 49 of 99 subjects extracted at 12:51. GC8 and GC9 wait for the rest.

## 2026-12-08 13:20 UTC: HOGraspNet fetch done; GC8 / GC9 inputs being built
- Fetch (bu6usomzc, 12:01–13:20:10, exit 0): all 99 subjects extracted (6,687 sequences, 1.4 GB compact npz in scratch;
  raw deleted except GC5's 5 subjects). S1–S9 were extracted by hand (zero-padded folders); `hog_fetch.sh` glob fixed
  afterwards.
- Now: `gc9_features.py` on all subjects (`$S/gc9/feat_all.npz`), then `gc8_prior.py`, arm P (`gc2_run.sh P`) and
  `gc9_classifier.py train / apply`.

## 2026-12-08 13:29 UTC: GC8 arm P and GC9 training running
- Feature cache: 99 subjects, 6,687 sequences, 553,043 frames (9 min 20 s; scratch `$S/gc9/feat_all.npz`).
- Prior (`gc8_prior.py`): 80 train subjects, 419,876 frames. All 47 holds got a cell from Gemini's Feix:
  cell 12 ×18, 3 ×16, 5 ×4, 14 ×3, 16 ×3, 7 ×2, 9 ×1. Every used cell has its own frames (≥ 14,988), so no coarse
  fallback.
- Arm P (`G=$G bash scripts/gc2_run.sh P`, bbmhk0whn) started 13:29:52 at a5570e94. GC9 `train` (bln232jun) runs in
  parallel.

## 2026-12-08 13:31 UTC: GC9 RESULT (learned grasp-type classifier)
- **H-GC9 not falsified:** pose + contact model on 19 held-out HOGraspNet subjects reaches trial κ **0.89**
  [0.871, 0.909], accuracy 0.936 (2,830 trials). The pose-only model reaches κ 0.78.
  - So grasp type IS readable from a correct hand by a learned model; the frozen rules gave κ 0.089 (GC5).
  - Post-hoc baseline: object identity alone gives κ 0.41.
- **H-GC9b falsified:** the same model on OUR fitted hands (GC2 arm B) vs GL consensus gives κ4 **0.341** (< 0.40).
  - It calls 34 of 47 holds power.
  - Pose-only on our hands: κ4 0.365, power κ 0.52 vs GL.
  - Starting hands (arm S): 0.296 (pose + contact), 0.367 (pose).
- Arm P (GC8) running since 13:29:52, ETA ~14:15.

## 2026-12-08 14:09 UTC: GC8 RESULT: the type prior opens the fingers but the contact stays (`docs/research/grasp-vision-2026-12-03/results/gc8-gc9-20261208/README.md`)
- **H-GC8 falsified** on both counts.
  - Contact: proximal contact on precision holds is 0.894 (B 0.928; needs < 0.80).
  - No-harm: 2-D joint error 25.1 vs 17.2 px (1.46 × B, limit 1.2 ×); 3-D 32.3 vs 29.9 mm; deep share 0.038.
  - P is not adopted; the frozen fit stays.
- The prior did open the fingers: precision curl 116.6° → 83.2° (true 64°); cell 12 went 110° → 75°. Proximal
  contact still only fell 0.89 → 0.84 there.
- **Post-hoc [H-GC10, not pre-registered]:** our hands sit too deep.
  - On precision holds the palm is 14–17 mm from the object (true precision grasps 26 mm). The proximal segments are
    1–2 mm away (true 11 mm), already at the start, and still after the fingers open.
  - Proposed mechanism: the placement step (`tfit`) pulls HACO's predicted contact vertices onto the surface.
  - Falsifiers named in the README. Not run; a literature check comes first.
- GC9 (13:31): H-GC9 not falsified (held-out κ 0.89); H-GC9b falsified (ours 0.34). Type stays from images.
- All CPU, $0. No machine running.

## 2026-12-08 14:47 UTC: owner "go ahead in all" → GC10 frozen (placement depth), runs next (CPU, $0)
- `stepGC10_prereg.md`: does the contact-mask translation place the hand too deep?
  - Arms: TT (primary; placement and pull on fingertip HACO vertices only), T (placement only), TTP (TT + GC8 prior).
  - Mechanism checks: H-GC10a1 (HACO mask covers the proximal segments); H-GC10a2 (placement B before translation is
    not yet in contact).
- Literature: HACO labels at 10 mm, class-balanced loss raises non-fingertip recall; precision ~0.5. ObMan,
  ContactOpt, CHOIR / EasyHOI.
- Code: `pressure_map.py --place_mask {haco, tips}` (default unchanged; smoke on b26 bit-identical to GC2 B and GC7 S);
  start dump gains the HACO mask, placement vertices, B's signed distances, translation. `gc2_run.sh` arms T / TT / TTP;
  `scripts/gc10_score.py`.

## 2026-12-08 16:30 UTC: GC10 RESULT: fingertip-only placement does not lift the hand (`docs/research/grasp-vision-2026-12-03/results/gc10-20261208/README.md`)
- **All arms falsified on contact** (precision proximal contact, needs < 0.80):
  - TT (primary) 0.922: no-harm passes, slightly better 2-D / 3-D;
  - T 0.935;
  - TTP 0.837, also failing no-harm on 2-D (25.2 px).
  - The frozen fit stays.
- **Mechanism checks:**
  - H-GC10a2 supported: placement B before translation is at 0.60; the ~25 mm translation brings it to 0.85–0.87.
  - H-GC10a1 partial (0.74). HACO's mask is mostly fingertips (proximal 8 % / 4 %, palm 0 %).
  - Post-hoc: the fingertip-only translation equals the full-mask one (25.0 vs 25.3 mm, cosine 0.99).
- **Reading [H]:** WiLoR's closed fingers plus "tips on the surface" put the palm and proximal segments on it too. The
  fit opens the fingers only after placement.
- **Proposed H-GC11 (not run):** open the starting fingers to the image-type prior before placement, then place by
  fingertips. Upstream alternative: a hand estimator that reads open fingers (GPU, owner go-ahead).
- CPU, $0; no machine running.
