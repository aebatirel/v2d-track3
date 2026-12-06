# Pre-registration: the existing board identity fix on the step-1 and step-3 tracks (item 2; written 2026-12-05 about 10:03 UTC, before running it on these tracks)

Owner, about 09:55 UTC: "okay go ahead" (next steps: depth check, identity swaps, hand placement, gate).

**Evidence.**
- Step 1's failed holds: 5 of 8 are identity swaps (`results/pm-fresh-20261204-a9dda7f/README.md`):
  - ep 11, the two cups;
  - ep 23, the boards;
  - dev ep 24, the boards.
- `pipeline/identity_fix.py` already exists (rule R1 of `docs/research/approaches-2026-10-25/approach1-motion-constrained-meshes.md` §2.6).
  - It is GT-free: the darkness of each board's marker knobs in camera c's video. It tries both name assignments and
    each board's 4 in-plane flips.
  - It was validated on public ep 24 only, on the 24 Oct track that is also step 1's dev ep 24, and is used on eval
    runs.
  - It was never applied to the G1 tracks of step 1 or the meshtrack tracks of step 3.

**Run (CPU, $0).** `identity_fix.py VIDEO_C CALIB DIR library_v3/wooden_piece_{1,2}.glb`, default frames 0,2,4,6, on
copies of:
- step 1 G1 ep 23 (fresh);
- step 3 v2 ep 23 (fresh);
- step 3 v2 ep 24 (control: both boards already tracked);
- step 1 dev ep 24 (in-sample replication).

Labels afterwards: `path_metrics.py` (step A).
- tracked = ADD-S median ≤ 20 mm **and** centroid error > 20 mm in ≤ 10 % of frames.

## Hypotheses
- **H-id1 (fresh, ep 23):** for each of the two ep 23 track sets (G1, v2), the number of boards labelled tracked
  rises from 0 to ≥ 1.
  - Falsified if it stays at 0 for either set.
- **H-id2 (control, v2 ep 24):** both boards stay tracked.
  - Falsified if either becomes untracked.

## Reported without a verdict
- Dev ep 24, as a replication of the validation.
- The step 1 pressure-map holds of ep 23 (and dev ep 24): whether the repaired tracks turn failed holds into
  correct ones. This needs step 1's pressure map re-run on these episodes only.

## Known limits
- Only the board pair is covered.
- The ep 11 cup swap (G1 track) needs a different cue. The current tracker (step 3 v2) does not swap there; its ep 11
  error is the stacking false lift.
- If a board track is misplaced and not only swapped, renaming cannot fix it. Step 1 reports ep 23's
  `wooden_piece_1` as misplaced.
- n = 2 fresh track sets on one episode.
