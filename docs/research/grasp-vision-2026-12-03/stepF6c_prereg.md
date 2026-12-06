# Pre-registration: F6c, held-out GT-free Franka test of the human pair (G1), body-first (G5) and the patch squeeze on all 20 eval episodes (written 2026-12-06 14:57 UTC, CPU after a $1 GPU stage)

- **Owner:** "Go ahead" (14:29) to both proposed steps: H9 on development holds (done: F7) and one GPU box for WiLoR +
  HACO on the 20 eval videos, so the human-pair arms can be tested held-out.
- **Frozen at the commit of this file, before:**
  - any eval pressure map is computed (the GPU box is still running);
  - any eval hold list with a human pair is made;
  - any Franka rollout on the 14 eval episodes F6b did not use, and any G1 or patch rollout on any eval episode.
- **Seen before writing:**
  - all F1–F7 outcomes;
  - F6b's G2 / G4 / G5 outcomes (contact squeeze, no human pair) on the six eval episodes with a pot (1, 3, 5, 6, 8, 28);
  - the Franka prep logs of the 14 other eval episodes (grasp-lock zero-replay sim_vs_ref, inference only).
- **Integrity:** eval episodes have no ground truth we may read; none is read. Every score compares against OUR
  reference. Nothing is tuned on these results.

## Inputs (inference only; fixed procedure)
- **Hands on video:** WiLoR + HACO on the 20 eval camera-a videos (run `20261206-evalmano-dac634a`, job
  `ops/jobs/gcp_p1_mano_eval.sh`, dac634a8), the same models and settings as the public run.
- **References:** the support-filled references (`refs/sf/ep<N>`) that the October pack's policies used. Their split
  (base reference, its hands, tracks) is `$G/f6c/split.json` from `scripts/f6c_split.py`; check in
  `results/f6c-prep/split_check.json`.
- **Pressure map:** `pressure_map.py --gt none` (placement A, `--scans`, `--lib meshes/library_v2`), then
  `pipeline/pm_targets.py` per episode, as F3 / F4. MANO-derived: scratch only.
- **Franka prep:** `scripts/f6e_prep.sh` (grasp lock + ILC chain and scene export). The six F6b episodes reuse F6b's prep
  unchanged.
- **Holds:** `f3_holds.py --no_pm` on all 20 episodes, as F6b: rise ≥ 3 cm and an onset found; g = onset − 1. Hold
  inclusion does not depend on the pressure map; the human-pair flag (thumb + index targets) is reported per hold.
  - The hold table is added to this file as an input appendix before any rollout. It cannot change the rules below.
- **If the GPU box yields no usable output:** F6c runs without a human pair. G1 is then missing everywhere, C2 is
  untestable, and C1 uses G2 / G4 / G5 on the 14 unseen episodes only.

## Runs (code: `pipeline/franka_grasp.py` at the commit of this file)
- Every included hold of all 20 eval episodes, twice:
  - **C6:** `f4_run.sh $G/f6c EP PHASE g 0.002 C6 --arms G1,G2,G4,G5` (old contact-model squeeze);
  - **P6:** the same with `--squeeze_model patch` (F7's choice by its pre-registered rule).
- **Settings, frozen from F6a / F6b:** 2 ms; 8 copies (1 exact, 7 jittered by 5 mm / 5 mrad, seed 1); each hold alone,
  other gripper parked; no path check, no re-anchoring; squeeze clip(2 · F_min, 10, 70) N.
- **On path** = rise ≥ 0.5 × the reference rise and hold-median ADD ≤ 5 cm, against OUR reference. **Success** = ≥ 6 / 8
  copies on path.
- Runner: `runq6c.sh` (F7's runner with its own queue log), three at a time.
- Collector: `scripts/f6c_collect.py`, committed with this file and dry-run on F6b's outputs only.

## Which cells are tests
- **Unseen cells:** every arm on the 14 episodes F6b did not use (10, 14, 15, 16, 19, 20, 25, 30, 32, 33, 35, 36, 37, 38).
  On the six F6b episodes, only G1, and only where its grip differs from every grip F6b rolled out on that hold.
- A grip is identified by (F_min, width, approach_up, other-object overlap) at selection. These do not depend on the
  human pair, so a grip F6b already rolled out is recognised.
- **Not a test:** the patch squeeze on the six F6b episodes. H9 was motivated by those pots, so they cannot test it.
  Those runs are descriptive.

## Hypotheses
- **C1, the part rule (the main claim of F4–F6a).** Over the unseen contact-squeeze cells, counting each distinct grip
  once per hold, grips on the body (`thin` = false, known at selection) succeed at a higher rate than grips on a thin
  part.
  - Falsified if the body rate ≤ the thin rate. Untestable if either group has fewer than 3 grips.
  - Development: body grips 8 of 9 against handle grips 1 of 16 (F4 / F5); F6b's eval pots: 1 of 5 body grips.
- **C2, body-first over the human pair.** On the unseen episodes' holds where G1 and G5 are both selected and differ,
  G5's on-path total (contact squeeze) exceeds G1's.
  - Falsified if G5 ≤ G1. Untestable if no such hold.
  - Development: 71 against 52, from three holds where they differ (+8, +8, +3).
- **C3, the patch squeeze does no harm.** On the unseen episodes, G5 with the patch squeeze totals ≥ the contact total
  − 3, and no hold where contact reaches ≥ 6 / 8 loses ≥ 3.
  - Falsified otherwise. Development (H9b): 74 against 71.
- **C4, the patch squeeze helps.** On the unseen episodes, G5's patch total exceeds its contact total.
  - Falsified if patch ≤ contact (a tie falsifies it). Development: +3 over 21 holds, from two holds.
- **Known weaknesses, stated now:**
  - The 14 unseen episodes hold no pot. They have cups, spoons, a pitcher, sweepers, dust pans, racks and wooden
    pieces. H9's mechanism (rim pinches on heavy wide objects) may rarely occur, so C4 may be weak.
  - The eval pressure maps cannot be checked against ground truth; a poor map makes G1 worse, not the test unfair.

## Descriptive
- **The final pipeline** (G5 + patch) on the unseen holds: on-path copies, successes with a Wilson 95 % interval, lifts.
  Development for comparison: 74 on-path copies over 18 holds that ran (F7, patch).
- All arms and both squeezes per hold; totals per arm on the unseen episodes.
- G1 on the six F6b episodes (both squeezes), flagged unseen or not.
- **Determinism check:** on the six F6b episodes, an arm that picks the same grip as in F6b must give the same contact
  outcome.
- Human-pair coverage: included holds, holds with thumb + index targets, holds with a G1.
- Post-hoc, labelled as such: twist and swing on failed body grips (`f5_twist.py`).

## Cost
- GPU stage: box 64414518, approved, running (estimate about $0.40–0.60).
- Franka runs: CPU here, $0. Expected roughly 2 × 30 holds; about 20 minutes three at a time (estimate).
