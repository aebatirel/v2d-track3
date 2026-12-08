# Pre-registration: F8a, a tie-break for grasp candidates the load check rates equal (written 2026-12-06 22:14 UTC, CPU, development holds only)

- **Owner:** "go ahead with the tie-break fix and the input fixes" (logged 22:00 UTC).
- **Frozen at the commit of this file, before any F8a rollout.** The census plan (`results/f8a-20261206/census_plan.json`)
  and the job list are committed with it. They were made from selection only (`--select_only`), which reads no
  outcome.
- **Data:** development holds only (F7's 22 holds; 19 have candidates, 15 have a tie). No eval episode is used. There is
  no unused Track 3 data left, so this is development evidence, not a held-out test.
- **GT-free:** every score compares against OUR reference.

## Seen before writing
- All F1–F7, F6b, F6c outcomes. In particular, under the patch squeeze:
  - ep 42's 11.3 mm rim pinch held 8 / 8 and ep 44's 15.7 mm rim pinch held 6 / 8 (2 / 8 at 10 N);
  - on the eval pots (seen), the 11.3 mm pinch held 45 / 48 and the 15.7 mm pinch held 9 / 48 at 10 N (F6b, contact).
- The selection-only dumps of this step (tags D8, N8, NC, PC: `pipeline/franka_grasp.py` at 0f480c33 / 89ed3f65):
  - **Pots:** the contact F_min = 0 set is exactly two candidates in every development pot. One is the 15.7 mm pinch,
    111.5 mm from the COM; the other is the 11.3 mm pinch, 73.6 mm from the COM (ep 27: 9.2 / 9.7 mm).
    - The patch F_min_q is lower for the 15.7 mm pinch on every pot (11.6–13.9 N against 15.3–16.4 N).
    - So F6c's suggestion (break ties on F_min_q) would pick the grip that failed.
  - **No pair:** G5 differs between candidate order and the COM tie-break on 12 of 19 holds.
  - **With the pair:** G5 differs only on ep 44 (no pair there). G2 / G4 differ on 11 / 9 holds.

## The rule under test (T1, `--tiebreak com`)
- Among candidates with the same F_min (to 1e-6 N), G2 / G3 / G4 / G5 take the one whose grasp centre is nearest the
  object's COM. Today they take the one nearest the human pair, or, without a pair, the first in candidate order.
  G1 is unchanged.
- **Literature:** the distance between the contact centroid and the COM is a standard geometric grasp-quality
  measure, "QB1" in Roa & Suárez's review (Auton. Robots 2015) and in later comparisons (e.g. "Grasp success prediction
  with quality metrics", arXiv 1809.03276).
  - Rationale: a grasp near the COM leaves smaller gravity and inertia torques for the contacts to resist.
  - This matches the observed pot failure: the 15.7 mm pinch swings out about the pinch (F6c `twist_posthoc.txt`).
  - Not verified: the review's full text (paywalled here). The measure's definition is from the abstracts and
    search snippets.

## Design: a tie census (no-pair condition)
- On each of the 15 development holds where G5's pool (no pair) has ≥ 2 candidates tied at its minimum F_min, roll
  out every tied candidate: 99 candidates (`census_plan.json` lists them and each rule's pick).
- **Command per hold** (`runner/jobs_k8.txt`):
  `f4_run.sh W EP PHASE g 0.002 K8 --arms C<i>,... --squeeze_model patch --no_pair --cand_arms <i>,...`
- **Settings as F7:** patch squeeze clip(2 · F_min_q, 10, 70) N; 2 ms; 8 copies (1 exact, 7 jittered by 5 mm / 5 mrad,
  seed 1); each hold alone.
  - On path = rise ≥ 0.5 × the reference rise and hold-median ADD ≤ 5 cm. Success = ≥ 6 / 8.
- **Rules compared on the same outcomes:**
  - order: the no-pair pick today;
  - com: T1;
  - fmin_q: the lowest patch F_min_q (F6c's suggestion);
  - random: the mean over the tie set (the expected value of an arbitrary pick).
- Runner: `runq8.sh` (F7's runner, own queue log), four at a time. Collector: `scripts/f8a_collect.py`, committed
  with this file.

## Hypotheses (development evidence)
- **T1a (main):** over the 15 holds, com's on-path total > order's. Falsified if com ≤ order.
- **T1a' (less contaminated):** the same, without the five pot holds that motivated the rule (ep 27, 41, 42, 44, 45).
  Falsified if com ≤ order on the other 10.
- **T1b:** com's total > random's total (sum of per-hold means). Falsified if com ≤ random.
- **T1c:** fmin_q's total < com's. Falsified if fmin_q ≥ com.
- **T1d (no harm, with the pair):** G5 with the pair and `--tiebreak com` on F7's 22 holds totals ≥ 71 (F7: 74).
  - The selection check shows G5 changes only on ep 44, so the total is 74 − 6 + census(ep 44, candidate 329).
  - Falsified if that total < 71.
- **Determinism check:** each census candidate that equals F7's G5 grip must reproduce F7's on-path count (ep 27 C58,
  ep 40 C12, ep 42 C366, ep 44 C12). A mismatch voids the comparison.
- **Decision:** `--tiebreak com` becomes the default for the next pipeline version if T1a, T1b and T1d are not
  falsified. Otherwise the default stays and the result is reported.
- **Known weaknesses, stated now:**
  - Development holds only; the pots motivated the rule (hence T1a').
  - Some holds have large tie sets (21 on ep 11 h0); a rule can win by luck on few holds. Report per-hold ranks.

## Descriptive
- Per hold: the on-path counts of all tied candidates, each rule's pick and its rank within the tie set.
- Successes (≥ 6 / 8) per rule.
- Post-hoc and labelled as such: other scalars (width, approach_up, near-ties within 0.5 N) against outcome.

## Cost
- CPU here, $0. About 99 candidate rollouts of 8 copies, 20–40 s each, four at a time: about 15 minutes (estimate).

## Note added after the run (2026-12-07 09:04 UTC; the text above is unchanged)
- T1d's baseline "F7: 74" is wrong: 74 is F7's total over F6a's 21 holds, which exclude ep 44. F7's G5 total over
  its own 22 holds is 80, so the formula should read 80 − 6 + census(ep 44, candidate 329). The verdict does not
  change (82 ≥ 71, and ≥ 77 with the same margin). See `results/f8a-20261206/README.md`.
