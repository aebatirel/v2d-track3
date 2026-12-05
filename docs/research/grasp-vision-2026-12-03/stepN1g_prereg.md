# Pre-registration: held-out, GT-free check of hand-triggered recovery on the 20 eval episodes (N1g; written 2026-12-05 about 18:38 UTC)

- Context:
  - Hand-triggered recovery (`HAND_RECOVER`, N1e) and its follow-ups (N1f: `REC_CONTINUE`, `REC_BACK`, `FP_SEED`) were
    developed on one public episode, ep 23. It is the only public episode where an object is lost while held.
  - On the 16 other public episodes with hands, the trigger never fired.
  - Whether the trigger stays quiet elsewhere, and whether recovery helps where it fires, is untested.
- The 20 eval episodes (1, 3, 5, 6, 8, 10, 14, 15, 16, 19, 20, 25, 28, 30, 32, 33, 35, 36, 37, 38):
  - they have no ground truth, and none of their results was used to develop the recovery rule;
  - MediaPipe hands exist for all of them (the 24 Oct eval runs, `runs/20261024-ev*/refs/perc2mck/ep<N>/hands.npz`).
- Owner, about 18:30 UTC: "okay we have 10 bucks go crazy" (Vast top-up of $10).
- **Written before N1f's results were seen and before any N1g run.**
- **Rule: nothing is tuned on these results.** They are reported as they come.

## Configuration (fixed from the public N1f verdicts, `stepN1f_prereg.md`, before this run)
- Always: `HAND_GUARD` (the eval hands), `HAND_RECOVER=1`, `KF_MIN=120`, library_v2, `SPLIT=eval`.
- `REC_CONTINUE=1` is kept if H-cont2 and H-cont4 are not falsified.
- `REC_BACK=6` is kept if H-cont3 and H-cont4 are not falsified.
- `FP_SEED=0` is kept if H-seed1 is not falsified.
- Each flag not kept is left at its default (off). The job takes the result as `CONF`.

## Run (`ops/jobs/n1g_eval.sh`; one RTX PRO 6000 box, two streams)
- Per eval episode: perc2 with the configuration above.
- **VO check:** the run's `world_T_cam` against the 24 Oct eval run's perc2 poses. The hands are in that run's world
  frame.
- If a recovery event accepted any frame:
  - a base run: `FP_SEED` alone, with no hand guard. It equals the observe-only main loop; the N1e no-harm pass found
    the two bit-identical;
  - `video_fit` (GT-free, every frame, per-frame scores) on both.

## Hypotheses (GT-free; read from the box's outputs on CPU)
- **Precondition (VO):** an episode whose `world_T_cam` differs from the 24 Oct run's by more than 1e-4 is excluded
  from H-gen1 and H-gen2, because its hands are in another frame. Exclusions are reported.
- **H-gen1 (specificity):** the separation trigger fires on at most 2 of the valid eval episodes.
  - Basis: on public episodes it fired on 1 of 17 (the true loss on ep 23) and on 0 of 55 correctly tracked held
    objects (`results/handcheck-20261205/`).
  - Falsified by 3 or more episodes with a separation.
- **H-gen2 (no harm where it acts):** for every event that accepts at least one frame, the recovered object's video_fit
  over the frames recovery changed (accepted, interpolated and continued) is not lower than the base run's over the
  same frames. Both are medians of per-frame scores.
  - Its median over the whole episode is also not lower by more than 0.02.
  - Falsified by any event that fails either test.
  - If no event accepts a frame, H-gen2 is untested; that is reported, not counted as a pass.
- **Descriptive:**
  - for each event, the recovery summary (start, accepted and interpolated frames, continuation, runtime);
  - per-frame video_fit around the event;
  - frames of the eval video (camera c) at the trigger, mid-recovery and after it, inspected visually here (GT-free)
    to say whether the hand still held the object when the trigger fired.

## Cost
- About 20 perc2 runs at 1.5–2.5 min in two streams, plus about 12 s per recovered frame for any event: about
  30–45 min.
- With setup, about 40–55 min at about $1.2–1.5/h: **about $1.0–1.4**, within the owner's $10.
