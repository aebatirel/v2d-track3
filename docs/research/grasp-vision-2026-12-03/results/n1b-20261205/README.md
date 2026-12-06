# N1b: candidate dump and grip-consistent acceptance on ep 23 (2026-12-05, GPU $0.47)

- Pre-registration: `../../stepN1b_prereg.md`, written about 13:16 UTC, before the run.
- Code: `pipeline/hand_guard.py` (`grip=True`) and `pipeline/perc2.py` with env `HAND_GUARD_GRIP=1`, `GUARD_DUMP=1`
  (both off by default; commit b44538e). Job: `ops/jobs/handguard_23b.sh`.
- Owner, 13:11 UTC: "Do whats neccesary" after the N1 result and the ~$0.4 plan.
- Baseline: the N1 run (`../handguard-20261205/`): off/ep23 (no guard) and on/ep23 (guard, accept ≤ 3 cm only).

## Verdicts (`score_n1b.json`, scorer `scripts/score_n1b.py`, commit e28dca2, written before any output)

| | Result | Verdict |
|---|---|---|
| H-g1: no accepted re-detection is > 50 mm off | nothing was accepted (72 candidates tested online) | not falsified, **vacuous** |
| H-g2: board 2 near (≤ 20 mm) in ≥ 20 % of frames 146–244 | 0 % (median 223 mm); off 0 %, on 4 % | **falsified** |
| H-g3: board 2 tracked (path metric) | ADD-S median 34.1 mm; not tracked | **falsified** |

- **Over the whole episode the grip arm is worse than no guard:** board 2 near in 44.6 % of frames (median 193 mm),
  against 69.2 % (12.4 mm) off and 70.5 % (12.2 mm) on.
  - The cause is a design flaw, found post hoc (below): the hand-lost state never ends, so the table-test recovery at
    frame ~245 is blocked.
- GT-free video_fit of the raw board track: 0.884 (p10 0.150); N1 off 0.763, on 0.820.

## Q1: is a correct pose among the candidates? (descriptive)
- 34 dumped frames (every 3rd frame from the separation at 149), 8 proposals each: 272 registered candidates.
- **Near candidates exist in 6 of 34 frames:**
  - right after the separation: frames 149, 152, 155 (best 17, 2.1, 5.9 mm);
  - at the end, when the board is set down: frames 242, 245, 248 (8–11 mm).
- **None in frames 158–239** (28 dumped frames; best 27–135 mm).
- The prediction "no near candidate, so acceptance cannot help" holds for the carry, not for the first 6 frames after
  the separation.

## Q2: acceptance rules on the dump (descriptive)
Over the 272 candidates with a measured hand (13 near):

| Rule | Accepted | Precision | Recall |
|---|---|---|---|
| R0: plausible, d ≤ 3 cm (N1) | 15 | 0.27 | 0.31 |
| R1: R0 and wrist ≤ 5 cm (N1b) | 0 | — | 0.0 |

- R0 accepts all 4 near candidates of frames 149–155, but 11 wrong ones too.
- R1 rejects everything. The wrist displacement of the 4 near candidates is 5.2–5.9 cm, just above the 5 cm bar.
  - The 11 wrong ones are at 14.4–28.1 cm.
  - So the wrist test separates right from wrong on this episode, but the bar was set too tight.
  - Any bar between 6 and 14 cm would have separated them. This is post hoc on the development case; it is not evidence
    for a particular value.

## Why it failed (post hoc, mocap read for diagnosis only; `scripts/n1b_posthoc.py`, `n1b_posthoc.json`)
Four separate causes. The first three are in the acceptance logic and could be fixed; the fourth is in detection and
blocks any acceptance rule.

1. **The right proposal was never tried online at the trigger frame.**
   - At frame 149 the near candidate is the best proposal by score, but the detector had assigned it to the other
     board's slot.
   - `candidates(keep_taken=True)` puts the other object's proposals last and keeps only `GUARD_K` = 4. It was cut.
   - Online, the 4 tested candidates were 22.4, 14.1, 0.2 and 30.6 cm from the hand. The 0.2 cm one has a wrist
     displacement of 15.2 cm (a wrong pose).
2. **Re-detection cadence.** Correct candidates exist only at frames 149–155. Online re-detection runs at the trigger
   and then every 10 frames (149, 159, 169, …). So only frame 149 had a chance.
3. **The hand-lost state never ends while the hand stays measured.**
   - The state ends only on acceptance, or after more than 30 frames with no measured hand.
   - With R1 nothing was accepted, so every later candidate still had to pass the hand tests. That includes the board
     set down on the table at frame ~245, which is 10 cm from the hand by then.
   - The off and on arms recover there through TRACK_GUARD's table test: 9 mm at frame 246. The grip arm stays at
     190–200 mm to the end.
4. **During the carry, no proposal isolates the carried board.** Board 2 is carried over board 1 and stacked on it.
   - From frame 158 the two boards overlap in the image. Board 2 is 6–7 cm nearer the camera (0.47–0.53 m against
     0.56 m); the centroids are 145 mm apart at frame 158, falling to 16 mm at 245.
   - In frames 161–239 (27 dumped frames) no proposal holds board 2 without board 1.
     - In every frame one proposal covers board 2 (74–98 % of its projected surface samples). It also covers board 1:
       90–98 % in 21 frames, 38–46 % in the other 6 (frames 203–221).
     - The other board proposals hold only the visible part of board 1.
   - Registration in that proposal lands on board 1 in all 27 frames: 6–13 mm from board 1's true centroid, 28–128 mm
     from board 2's. The gap shrinks as board 2 is lowered onto board 1.
   - The well-tracked board 1 (3.5 mm) projects 84–95 % into the merged proposals.
   - So in these frames no acceptance rule can recover board 2 from these proposals. Even with a correct acceptance at
     frame 152, the tracker would have to follow board 2 through this overlap; that is untested.
   - **Correction (N1c, 13:52 UTC, `../n1c-20261205/`):** the shares above count projected surface samples, hidden ones
     included. In visible pixels, board 1 is only 14–23 % of these proposals. FoundationPose uses the mask only for its
     initial translation, and that starts nearer board 2 (median 34 mm, against 95 mm to board 1). It is the
     refinement, which sees the full frame, that moves the pose onto board 1. So the cause is registration, not
     segmentation.

## What this means for the pipeline
- **Keep `HAND_GUARD` and `HAND_GUARD_GRIP` off** (the default). The guard has not improved ep 23 in either form.
- **If the guard is used again, three acceptance-side changes are needed** [H, untested]:
  - try every proposal at the trigger, not 4, including the other object's;
  - re-detect every frame for the first ~10 frames after the separation;
  - end the hand-lost state after a fixed time, or once the hand is far from every plausible candidate, so that the
    table test can recover the board.
  - Even all three would not fix the carry over board 1. The open problem there is registration next to a stacked
    object (corrected by N1c; first written as segmentation).
- **[H] Depth-ordered mask split for stacked objects.** Tested in N1c (`../n1c-20261205/`) and dropped as a mask-only
  change; the next candidate is masked-depth registration.
  - Remove from each proposal the pixels explained by other objects that are tracked well, using the rendered tracked
    board 1 and its depth. Keep the pixels that lie in front of board 1 by more than about 2 cm, or outside its
    silhouette. Then register board 2 on what remains.
  - GT-free: it uses only another object's track.
  - Board 1 is tracked to 3.5 mm here; its tracked pose covers 85–95 % of the merged masks.
  - Falsification, CPU first (exact thresholds to be pre-registered before the check): with the stored depth for frames
    158–245, the split masks must keep most of board 2's visible pixels and few of board 1's.
    - If they do not, the split cannot give registration a board-2-only mask, and the idea is dropped before any GPU.
    - If they do, a GPU run registers board 2 on the split masks and scores the result as Q1 did.
- **Scope.** Stacking is common in the boards and blocks episodes, so the merged-mask failure may not be limited to
  ep 23. But ep 23 is the only public episode where a board was lost mid-hold.

## Run record
- **Box 64243726:** RTX PRO 6000 S, UK, offer 57425532, $1.341/h. Run `20261205-handguard23b-b44538e`, commit b44538e.
  - Command: `ops/vast.sh V2D_COMMIT=b44538e… SETUP=none DISK=80 create 57425532 20261205-handguard23b-b44538e
    'bash ops/jobs/handguard_23b.sh'`.
  - Created 13:16 UTC. The box destroyed itself at 13:39 (job 17 min).
    - perc2 grip+dump: rc 0, 607 s. The camera trajectory matches step 3 to 3e-8.
    - Guard on raw `wooden_piece_1` (physical board 2): implausible 109, redetect 18, reacquired 0, held 109,
      hand_sep 1 (frame 149).
    - identity_fix: swapped, Rx (as in N1).
    - mkref v2c `hggrip`: qa_ref pass.
  - **Cost $0.47** by credit difference (3.214 → 2.743 at 13:43; it may include trailing charges). The estimate was
    $0.35–0.45.
- **HF store** `runs/20261205-handguard23b-b44538e/`:
  - `results/handguard/grip/ep23/`: poses, `track_guard.json`, `guard_dump.npz`, identity_fix, video_fit;
  - `refs/perc2hggrip/ep23/`;
  - `posthoc/n1b_posthoc_full.json`: the per-candidate rows of the post-hoc check.
- **CPU scoring here:**
  - `score_n1b.py N1_RUN N1B_RUN DATA_ROOT OUT` → `score_n1b.json`;
  - `n1b_posthoc.py N1_RUN N1B_RUN DATA_ROOT meshes/library_v2 OUT` → `n1b_posthoc.json` (the per-candidate rows are left
    out of the git copy).
