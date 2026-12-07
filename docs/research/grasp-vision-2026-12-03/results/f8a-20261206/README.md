# F8a: a tie-break for grasp candidates the load check rates equal. The COM rule passes its pre-registered test only through the pots; on other objects it is no better than chance (2026-12-06, CPU, $0)

- **Pre-registration:** `../../stepF8a_prereg.md`, frozen at 22:14 UTC (d97b2f68) before any F8a rollout.
  - Census plan `census_plan.json` and collector `scripts/f8a_collect.py`, committed with it.
- **Owner:** "go ahead with the tie-break fix and the input fixes" (logged 22:00).
- **Code:** `pipeline/franka_grasp.py`:
  - `--dump_cands`, `--select_only` at 0f480c33;
  - `--tiebreak {D, com}`, `--no_pair` at 89ed3f65;
  - `--cand_arms` at d97b2f68.
  - Defaults are unchanged.
- **Data:** development holds only (F7's 22). No eval episode was used. **GT-free:** every score compares against OUR
  reference.
- **Runs (this cloud container, CPU, $0), all exit 0:**
  - selection only, 22:07–22:12: 88 runs (D8, N8, NC, PC × 22 holds);
  - census, 22:14–22:23: 15 runs, 99 candidates × 8 copies (K8).

## Why the tie-break mattered (selection-only diagnostic, before the pre-registration)
- In every development pot, the contact-model F_min = 0 set is exactly **two** candidates, not hundreds as F6c's
  README guessed:
  - a 15.7 mm rim pinch, 111.5 mm from the COM;
  - an 11.3 mm rim pinch, 73.6 mm from the COM (ep 27: 9.2 / 9.7 mm).
- **F6c's suggested fix was wrong.** F6c suggested breaking ties on the patch-model F_min_q. F_min_q ranks the 15.7 mm
  pinch better on every pot (11.6–13.9 N against 15.3–16.4 N), which would pick the grip that failed. The F6c README
  now carries a correction note.
- Distance from the grasp centre to the COM separates the two the other way. That distance is a standard geometric
  grasp-quality measure (QB1 in the review literature): a grasp near the COM leaves smaller gravity and inertia
  torques.

## Verdicts (census: every tied candidate rolled out, no-pair condition, patch squeeze; on-path copies)
| Test | Measured | Verdict |
|---|---|---|
| T1a: COM beats candidate order, 15 holds | 66 vs 64 | not falsified |
| T1a': the same without the five motivating pots, 10 holds | 28 vs 29 | **falsified** |
| T1b: COM beats a random pick (mean of the tie set) | 66 vs 65.7 | not falsified (by 0.3) |
| T1c: F_min_q (F6c's suggestion) is worse than COM | 65 vs 66 | not falsified (by 1) |
| T1d: no harm with the human pair, F7's 22 holds | **82** (F7 80; ep 44 6 → 8; corrected 2026-12-07, see below) | not falsified |
| Determinism: census reproduces F7 where the grip is the same (ep 27, 40, 42, 44) | no mismatch | ok |

- **Correction (2026-12-07 09:04 UTC): T1d's baseline was wrong.**
  - The pre-registration and the first version of this README used 74 as F7's total. 74 is F7's total over F6a's
    21 holds, which exclude ep 44. F7's G5 total over its own 22 holds (19 with a candidate) is **80**, so T1d's
    total is 80 − 6 + 8 = **82**, not 76.
  - The verdict is unchanged: 82 ≥ 71 (the pre-registered threshold) and ≥ 77 (the same 3-copy margin on the right
    baseline). No other number in this step changes.
  - `scripts/f8a_collect.py` now computes F7's total from F7's `scores.json`; `collect.json` / `collect.txt` were
    regenerated from the same census scores (rows and totals identical, only the T1d entry changed). The frozen
    pre-registration keeps its text, with a note.
- **Decision (pre-registered rule): adopt `--tiebreak com`.** T1a, T1b and T1d are not falsified.
- **But the evidence is weak, and it says so:**
  - all of the gain is on pots (ep 42 +1, ep 44 +2);
  - on cups, the dust pan and lids, COM is no better than candidate order or chance;
  - successes (≥ 6 / 8): COM 6 holds, order 7, random 7.6 expected.
  - What is worth keeping is the principle: the pipeline no longer depends on candidate order, and on pots it picks
    the pinch near the COM. Distance to the human pair (the old tie-break) is no longer used by G2–G5.

## What the census shows (descriptive)
- **The tie set matters a lot.** Outcomes inside one tie set range widely: ep 12 cup 0–8, ep 13 cup 0–5, ep 22 cup
  1–7, ep 40 dust pan 0–5.
  - Best tied candidate per hold ("oracle"): **86** copies; COM 66; order 64; random 65.7.
  - So 20 copies (about +30 %) sit in choosing among grips the load check cannot tell apart.
- **No selection-time scalar predicts which tied grip works** (post-hoc, `posthoc_within_tie.txt`; within-tie
  Spearman ρ averaged over 8 holds):
  - approach from above +0.33;
  - patch F_min_q −0.30;
  - width +0.21;
  - COM distance −0.02.
  - Signs vary from hold to hold.
- ep 11's beige cup is 0 / 8 for all 21 tied candidates, and ep 2's lid 0 / 8 for both: there the problem is the scene
  (F8b), not the grip.

## What this changes
- `--tiebreak com` becomes the default of the next pipeline version (pre-registered decision). Expect little change
  outside pots.
- **New hypothesis (H10, post-hoc, untested):** a planning-time robustness check would capture most of the 20-copy
  headroom. That means simulating each tied candidate's grasp and lift a few times at planning time, with perturbations
  drawn from a different seed than the scoring copies, and keeping the most robust one.
  - Literature: robust grasp metrics under pose and friction uncertainty (Dex-Net's robust quality, from sampled
    perturbations); simulation-based grasp filtering.
  - Risk: the check and the score use the same simulator, so a gain may not carry to a real robot.
  - Falsifying experiment: on these 15 development holds, the robust pick totals ≤ COM's 66, or < 75 (half the
    headroom).

## Files
- `census_plan.json`: per hold, the tie set (index, width, approach_up, F_min_q, COM distance, thin) and each rule's
  pick, frozen before the rollouts.
- `collect.json`, `collect.txt`: verdicts, totals, per-hold rows (scalars).
- `scores.json`: the 15 census runs' scores (scalars).
- `posthoc_within_tie.txt`: post-hoc feature association and the oracle.
- `logs/`: the census logs and the queue log (all F8a runs).
- `runner/`: `jobs_d8.txt`, `jobs_sel2.txt` (selection only), `jobs_k8.txt` (census), `runq8.sh`.
