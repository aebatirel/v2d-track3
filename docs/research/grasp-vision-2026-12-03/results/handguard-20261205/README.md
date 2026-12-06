# N1: hand-guarded re-detection for the lost ep 23 board (2026-12-05, GPU $0.38)

- Pre-registration: `../../stepN1_prereg.md`, written about 12:01 UTC, before the guard ran inside the tracker.
- Code: `pipeline/hand_guard.py`, and `pipeline/perc2.py` with env `HAND_GUARD` (default off). Job:
  `ops/jobs/handguard_23.sh`.
- Owner: about 11:30 UTC "go ahead" with N1; 12:48 UTC "Go ahead" with the GPU run at the stated $0.6–0.8.

## Verdicts (`score_hg.json`)

| | Result | Verdict |
|---|---|---|
| H-hg1: the guard fires on the board track at frames 140–160 | separation at frame 149, right hand (held at 146; d 18.3 cm, moved 16.2 cm) | **not falsified** |
| H-hg2: an accepted re-detection within 30 frames | accepted at once, frame 149 | **not falsified** |
| H-hg3: physical board 2 tracked after identity_fix | ADD-S median 44.6 mm, centroid > 20 mm in 99 % of frames (off arm: 16.1 mm, 84 %) | **falsified** |
| H-hg4: no harm (board 1 within 2 mm; ep 24 does not fire) | board 1 3.50 mm in both arms; ep 24: 0 separations | **not falsified** |

- **The mechanism works as built.**
  - The trigger fires at the loss.
  - Re-detection runs, and the candidate is accepted.
  - Nothing changes elsewhere: on board 1 and on ep 24 the guard is silent.
- **But the accepted poses are wrong**, so the board is not recovered.
- off/ep23 reproduces the stored step-3 track exactly (same per-object path numbers). The camera trajectory is
  identical (max difference 0), so the hands are in the right world frame.

## Why it failed (post-hoc, mocap read for diagnosis only; `scripts/hg_posthoc.py`)
- **The board really is in the right hand.**
  - The world alignment was taken from the well-tracked board 1, not from the lost track.
  - Under it, the right hand is 0.3–1.6 cm from the true board 2 from frame 130 to about 285.
  - The board is lifted 0 → 21 cm between frames 140 and 150. The track is lost at 146–148, in the fastest part of the
    lift.
- **The accepted re-detections pass through the hand.**
  - During the hold (frames 130–143) the hand grips one end of the 22.8 cm board:
    - the grip point is 9–11 cm from the board centre, along its long axis;
    - the palm (MediaPipe wrist joint) is outside the board, 18–19 cm from the centre along the long axis.
  - At the accepted frames the palm is inside the board's volume (or on its surface), 3.6–4.4 cm from the centre
    along the long axis:
    - frames 149 and 154 (grip point 7–9 cm from the centre);
    - frame 197 (grip point 3.4 cm).
  - "Within 3 cm of the hand" is too weak a test: a board through the hand also passes it.
- **Under that common alignment, both arms are equally lost from frame 146 to 244:**
  - off: 100 % of these 99 frames over 20 mm, median 182 mm;
  - on: 96 %, median 211 mm.
  - Over the whole episode they are about the same: median 12.4 vs 12.2 mm, 30.8 % vs 29.5 % of frames over 20 mm.
  - Both recover at about frame 245, through TRACK_GUARD's table test, which already existed. The guarded arm is close
    about 20 frames earlier (35–45 mm at frames 225–235).
- **The pre-registered metric reports the guarded arm as much worse.** That metric aligns each track to mocap by
  itself. Its fit is pulled by the larger wrong segment.
  - Either metric gives the same verdict: not tracked.
  - "Worse" depends on the metric; "not fixed" does not.
- **GT-free video_fit** of the board track (raw perc2 name): off 0.763 (p10 0.175), on 0.820 (p10 0.020). Its median
  would have preferred the guarded track.

## What this means for the pipeline
- **Keep `HAND_GUARD` off.** The trigger is good: 0 false alarms on 55 good holds offline, 0 online on ep 24, and it
  fires at the real loss. The acceptance rule is not good enough.
- **[H] Grip-consistency acceptance.** Accept a re-detection only if the hand sits where it sat on the object during the
  hold. In the object frame, the palm must be within about 5 cm of its hold-time position, and the hand must not be
  inside the object.
  - Checked offline on this run, it would have rejected all three accepted poses: palm 3.6–4.4 cm from the board centre
    along its long axis, against 18–19 cm during the hold.
  - It cannot be tested offline whether any candidate would have passed. The run kept no rejected or accepted candidate
    poses.
  - A falsification test needs a GPU run that dumps every candidate's registered pose at the trigger and retry frames,
    so that acceptance rules can be compared offline against mocap. If no candidate is near the truth, the problem is
    detection or registration under motion blur, not acceptance.
- **Pressure map on both ep 23 references** (`pm_ep23_on_off.json`, descriptive; anchor off, the default then):
  - Step 1's ADD-S hold label counts board 2 as tracked without the guard (17.6 mm), but not with it (43.1 mm).
    The guarded arm therefore drops board 2's frames: 186 frames against 293 without the guard.
  - On the remaining frames: agreement 1.0 against 0.881, ρ 0.836 against 0.916.
  - Both ep 23 references pass `qa_ref` with identical numbers (wrist p95 11.1 / 19.2 mm).

## Run record
- **Box 64240745:** RTX PRO 6000 Max-Q, Switzerland, offer 59799536, $1.342/h. Run `20261205-handguard-5f8209b`,
  commit 5f8209b.
  - Command: `ops/vast.sh V2D_COMMIT=5f8209b… SETUP=none DISK=80 create 59799536 20261205-handguard-5f8209b
    'bash ops/jobs/handguard_23.sh'`.
  - Created 12:49 UTC; the job ran 12:52–13:02:
    - env 110 s and data at about 2 min;
    - perc2: off/ep23 122 s, on/ep23 144 s, on/ep24 72 s;
    - mkref 2 × 2 min in parallel; the ep 24 reference was skipped because the guard did not fire.
  - The box destroyed itself; 0 instances at 13:02.
  - **Cost $0.38** by credit difference (3.627 → 3.246). The stated estimate was $0.6–0.8.
- **HF store:** `runs/20261205-handguard-5f8209b/`:
  - tracks, `track_guard.json`, identity_fix and video_fit per arm, under `results/handguard/<arm>/ep<N>/`;
  - references under `refs/perc2hg{on,off}/ep23/`.
- **CPU scoring:**
  - `scripts/score_handguard.py` (commit 7e89ad1, written before any output), over the run directory, the stored
    step-3 ep 23 fixed track, the T3 public data and the scans;
  - `scripts/hg_posthoc.py` for the diagnosis.
