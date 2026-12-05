# Pre-registration: the pressure map end to end on the newest tracks (written 2026-12-05 about 10:30 UTC, before the GPU run)

Owner, about 10:25 UTC: "go ahead with the GPU run". The stated cost was about $0.8–1.5.

**Why.**
- Step 1's pressure map (`results/pm-fresh-20261204-a9dda7f/`) used the older G1 tracks: 13 of 18 fresh-split
  objects tracked.
- Step 3's v2 tracks plus the board identity fix (`results/idfix-20261205/`): 16 of 18.
- The pressure map needs references (mkref) built from the tracks it uses.

## Run
- **GPU:** `ops/jobs/refs_v2.sh` on one self-destroying box.
  - mkref (variant v2c = library_v2 assets, `--wrist_cost 3.0`, as step 1's references) on the step 3 v2 tracks of
    fresh episodes 13, 22, 23, 26 and 40–45, and dev ep 24.
  - First the GT-free board fix (`pipeline/identity_fix.py`) wherever the roster is the board pair (ep 23, 24).
  - Hands: the G1 MediaPipe hands (24 Oct hands for ep 24). Same camera trajectory, checked bit for bit.
  - Episodes 0 and 11 already have references on the v2 tracks (step 2, store `runs/20261204-meshtrack2-3c18f06/refs/perc2mc/`).
- **CPU here:** `scripts/pressure_map.py`, unchanged in inference (e9eb53e; `--scan_fit`), on the 12 fresh episodes
  with these references and tracks. Same WiLoR / HACO inputs and same hands as step 1.
  - Diagnostic side as step 1, plus `--gt_alias` wherever the identity fix renamed the boards.

## Hypotheses (fresh split, 12 episodes)
- **H-e2e1 (coverage):** the share of holds whose object is tracked (step 1's hold label: path error ≤ 20 mm) is
  ≥ **0.85**.
  - Step 1: 25 / 33 = 0.76. With the board fix only: 27 / 33 = 0.82.
  - Holds come from each reference, so their number can change; the share is the measure.
- **H-e2e2 (accuracy holds):** pooled over tracked holds, feasibility agreement with the true object ≥ **0.95** and
  ρ(Fmin) ≥ **0.80**.
  - Step 1: 0.979 / 0.927. Step 1's own pre-registered bar was 0.85 / 0.5. The bar here asks that the wider coverage
    costs little accuracy.

## Reported without a verdict
- **Dev ep 24 on the v2 track** (3.4 / 4.5 mm) against the 24 Oct track (agreement 0.81, ρ −0.32). This tests the
  [H] that the poor dev agreement came from the 16.6 mm track error.
  - The [H] fails if agreement stays below 0.90 with the better track.
- Per object: feasibility, grip force per kg, load shares, as step 1.
- Lifted frames counted, qa_ref flags, and the ep 11 blue-cup false lift (expected to persist; no gate is applied).

## Known limits
- Same 12 episodes as step 1. They have been looked at many times, so this is a pipeline comparison, not an unseen
  test.
- The ep 23 board 2 and the ep 11 blue cup stay wrong (known).
