# Pre-registration: hand-guarded re-detection for the lost ep 23 board (N1; written 2026-12-05 about 12:01 UTC)

Owner, about 11:30 UTC: "go ahead" with (1), re-tracking the misplaced ep 23 board 2. The GPU run itself waits for the
owner's go-ahead on the stated cost.

Owner, 12:48 UTC: "Go ahead" with the GPU run at the stated $0.6–0.8 (at most about $1.1). Nothing in this file
changed after that.

**Written before the guard has run inside the tracker.** What has been looked at so far:
- the development case, ep 23, on stored tracks;
- the offline replay of the trigger on the stored tracks of 17 public episodes (below).

## Evidence so far (`results/handcheck-20261205/`, `docs/work-log.md`)
- FoundationPose loses the board in the fastest part of a right-hand carry and never recovers.
  - Already 57 mm off at frame 146.
  - After the board-identity fix: 16.1 mm ADD-S, centroid > 20 mm in 84 % of frames (step 3 v2). Not tracked.
- TRACK_GUARD reacts only to poses below the table, so it never fires here.
- The right hand stays MediaPipe-measured through the carry.
- R-sep (`stepHC_prereg.md`) fired on 0 of 55 correctly tracked held objects. It is a clean trigger, but its recall is
  untested.
- Carrying the grip with the hand was too coarse (56 mm), so the fix is re-detection, not a hand-carried pose. This is
  the loss-detector plus re-initialisation pattern of tracking-by-detection systems.
- **Offline replay** of `pipeline/hand_guard.py` on stored tracks (v2, v5mix and G1 sets; raw and identity-fixed names):
  - it fires only on ep 23's lost board, at frame 149, right hand;
  - it fires on no other track of the 17 episodes;
  - ep 24's lost board 2 does not trigger it (that loss is not a hand separation).

## Rule (inference only; `perc2.py` with env `HAND_GUARD=<hands.npz>`; off by default, so earlier runs reproduce)
- **Trigger (R-sep, frozen in `stepHC_prereg.md`):**
  - the object is held at the last measured frame g:
    - hand-to-surface distance d ≤ 3 cm;
    - d ≤ 3 cm on ≥ 4 measured frames in [g − 6, g];
  - the next measured frame k ≤ g + 5 has d ≥ 8 cm;
  - the tracked centroid moved ≥ 5 cm between g and k.
  - d is measured on the tracker's raw proposal for frame k.
- **On a trigger:**
  - the object is *lost with hand h*;
  - re-detection runs at once, then every GUARD_EVERY = 10 frames while lost;
  - this is TRACK_GUARD's detector and FoundationPose registration, up to GUARD_K candidates;
  - while lost, proposals assigned to the other objects are tried last, because the boards are near-identical.
- **Accept** a candidate only if both hold:
  - it passes TRACK_GUARD's table test;
  - it registers within 3 cm of hand h, by the same distance d.
- **If none is accepted:** the tracker restarts from its own pose for that frame (`set_last`), so the failed
  registrations do not change it.
- **The lost state ends** at an accepted candidate, or once h has been unmeasured for > 30 frames.
- **Hands:** the MediaPipe hands of the G1 run, in perc2's world frame.
  - perc2's VO is deterministic; the job logs the camera-trajectory difference to the step-3 track.
  - If it exceeds 1 mm, the run is INVALID.
- **Not tuned:** all thresholds are R-sep's, frozen at 11:44 UTC. The acceptance distance equals the hold distance.
  Nothing was fitted to ep 23.

## Run (one GPU box, RTX PRO 6000; `ops/jobs/handguard_23.sh`)
Three perc2 arms with the same code, depth and meshes (library_v2, TRACK_GUARD on):
- **off/ep23:** no hand guard; the reproduction baseline.
- **on/ep23:** hand guard on.
- **on/ep24:** hand guard on; a control.

Then, per arm:
- video_fit, the GT-free fit to stereo depth;
- identity_fix;
- mkref v2c for both ep 23 arms; for ep 24 only if the guard fired there.

## Hypotheses (mocap read afterwards on CPU; path metric as in `results/pathcheck-20261205/`)
- **H-hg1 (it fires):** on/ep23 logs a separation of the board track between frames 140 and 160.
- **H-hg2 (it re-acquires):** an accepted re-detection follows within 30 frames of that separation.
- **H-hg3 (it fixes the track):** after identity_fix, on/ep23 physical board 2 is *tracked*:
  - ADD-S median ≤ 20 mm;
  - centroid > 20 mm in ≤ 10 % of frames;
  - off/ep23 is reported next to it.
- **H-hg4 (no harm):**
  - on/ep23 physical board 1 stays tracked, with path ADD-S within 2 mm of off/ep23;
  - on/ep24 logs no separation.
- If H-hg1 fails, H-hg2–3 are not testable. Then the result is reported as a recall miss of the trigger online.

## Reported without a verdict
- Each arm's guard events: separation, every re-detection try, candidates tried and rejected (by the table test or the
  hand), and the re-acquisition frame.
- **Run-to-run noise:** off/ep23 against the stored step-3 ep 23 track.
- **The pressure map on ep 23:** E2E settings, `pressure_map.py` unchanged, using the on/ep23 reference against the
  off/ep23 one:
  - lifted frames of physical board 2 with contacts;
  - A_D feasibility;
  - agreement.
- video_fit per arm.

## Known limits
- One episode. A pass says the mechanism can recover this loss. It does not say how often R-sep catches losses: no
  other mid-hold loss exists in the 17 public episodes.
- The board moves fastest at the loss. Motion blur can defeat the detector and registration at the trigger frame; the
  10-frame retries continue while the hand is measured.
- A hand-near candidate can still be the wrong board when both are in the hand. identity_fix runs afterwards.

## Cost
- RTX PRO 6000. Today's cheapest on-demand offers are about $1.35/h all-in (12:03 UTC; it was $1.17/h on 4 Dec).
  Downloads cost about $2.7–4/TB.
- Expected about 25–35 min: boot and env 5–8 min, data 3–5 min, 3 × perc2 at about 2 min, mkref 2 × about 5 min in
  parallel.
- **About $0.6–0.8**, at most about $1.1 with a slow env fetch.
