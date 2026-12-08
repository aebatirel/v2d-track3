# Pre-registration: F6b, held-out GT-free Franka check on the eval episodes with a pot (written 2026-12-06 13:40 UTC, frozen 13:48 UTC, CPU, $0)

- **Owner:** "go ahead with all" after F5. `stepF6_prereg.md` records how I read it:
  - eval episodes may be used for a GT-free, one-shot check;
  - the rules are frozen here, before any eval rollout;
  - nothing is tuned on the results;
  - the results are not used to change anything in F6a.
- **Seen before writing:**
  - all F1–F6a outcomes (development holds only);
  - the eval inputs below (grasp lock, hold list, scene export; inference only). I read the hold list for g and rise.
- **Not seen:** any Franka selection or rollout on an eval episode. None has been run.
- **Episodes:** the eval episodes with a white pot in the kit's `track_3_evaluation_objects.json`:
  - 1 (pot + lid);
  - 3, 5, 6 (pot + wooden spoon);
  - 8 (beige cup + pot);
  - 28 (dish rack + pot).
- **References:** the support-filled references that the October pack's policies used, prepared with F3 / F4's grasp
  lock + ILC chain (`scripts/f6e_prep.sh`, d539bdb6; log in the results).
  - Eval episodes have no ground truth we may read; none is read.
  - The eval videos have no WiLoR / HACO output, so there is no pressure map: no human pair, no G0 / G1 / G3.
    - G5 is then the body-first, lowest-F_min, no-overlap candidate, else G4.
- **Holds:** `f3_holds.py --no_pm`: rise ≥ 3 cm and an onset found; g = onset − 1. Every included hold of the six
  episodes runs. The pot holds are the test; the rest are descriptive.

| Eval ep | Phase | Object | g | Reference rise (cm) |
|---|---|---|---|---|
| 1 | 0 | white_pot | 100 | 12.8 |
| 1 | 1 | white_pot_lid | 44 | 5.6 |
| 3 | 0 | white_pot | 56 | 8.4 |
| 3 | 1 | wooden_spoon | 37 | 27.8 |
| 5 | 0 | white_pot | 26 | 24.0 |
| 5 | 1 | wooden_spoon | 35 | 30.6 |
| 6 | 0 | white_pot | 32 | 14.6 |
| 6 | 1 | wooden_spoon | 26 | 25.0 |
| 8 | 0 | beige_cup | 0 | 20.8 |
| 8 | 1 | white_pot | 95 | 7.9 |
| 28 | 0 | white_pot | 15 | 35.9 |

- **Six pot holds** form the test set (eps 1, 3, 5, 6, 8 phase 1, 28).
- The ep 8 beige cup moves from frame 1 (g = 0), so it has no approach time. It runs and is reported, as F3's
  ep 13 (g = 2) was.

## Arms and configuration (frozen from F6a)
- **G5**, body-first (F6a's best development total: 71 against G1's 52). Comparators: G2 (lowest F_min) and G4 (lowest
  F_min with other-object overlap ≤ 2 mm).
- **Approach:**
  - no `--path_check` (identical to G5 on all 22 development holds);
  - no `--reanchor` (lower development totals: 58 against 71).
- **Simulation:** 2 ms. Squeeze rule clip(2·F_min, 10, 70) N. 8 copies (1 exact, 7 jittered by 5 mm / 5 mrad,
  seed 1). Each hold alone, with the other gripper parked. Scored against OUR reference (on path = rise ≥ 0.5 × the
  reference rise and hold-median ADD ≤ 5 cm).
- **Code:** `pipeline/franka_grasp.py` at the commit of this file. Run with
  `f4_run.sh $W EP PHASE G 0.002 E6 --arms G2,G4,G5`.

## Hypotheses (pot holds only)
- **E1, body-first transfers to new pots.** Among the eval pot holds where G5 is on the body (`thin` = false; known at
  selection, before any rollout), G5 reaches ≥ 6 / 8 on path on at least half.
  - **Falsified if fewer than half do.**
  - Untestable, and reported as such, if no pot hold has a body G5.
  - Development rate for comparison: lid-off pots with a body grip, 4 of 5 (ep 41, 42, 45, 27; ep 44 missed).
- **E2, a body grip beats a handle grip on the same pot.** On the eval pot holds where G5 is on the body and G2 or G4
  is on a thin part, G5's on-path copies exceed that arm's by ≥ 3 on at least half of those pairs.
  - **Falsified otherwise.** Untestable if there is no such pair.
  - Development evidence: body grips 8 of 9 against handle grips 1 of 16 (F4 / F5 pooled).
- **E3, no body grip, no success (a prediction from F5 / F6a).** On eval pot holds where G5 falls back to a thin part
  (no reachable body grip, e.g. lid on), G5 stays below 6 / 8.
  - **Falsified if any of them reaches ≥ 6 / 8.** Untestable if there is none.

## Descriptive
- All arms on every included hold (pot, lid, spoon, cup, rack).
- Candidate counts, the thin flag of each arm, and F_min.
- Twist and grip drift on the pot holds (`f5_twist.py`).
- G2 / G4 / G5 totals.

## Not in this tier
- **G1 and the human-pair version of G5** need pressure maps on the eval videos: WiLoR + HACO on a GPU box (about $1,
  as the $0.76 public run), then `pressure_map.py` on CPU.
  - They run only after the owner's explicit go-ahead on that cost, under a separate pre-registration (F6c).

## Cost
- CPU, $0. 11 holds, one run each with 3 arms: roughly 10 minutes.
