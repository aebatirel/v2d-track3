# Pre-registration: F7 / H9, the squeeze's load check with pad-normal contacts, on development holds (written 2026-12-06 14:41 UTC, CPU, $0)

- **Owner:** "Go ahead" (14:29) after the F6b report, which proposed this check: "recompute the squeeze with each pad
  treated as one soft contact, and see whether rim pinches then ask for at least 20 N".
- **Data:** development holds only. These are F6a's 21 holds plus the ep 44 pot, all seen before. No eval episode is
  used here: the six eval pots are seen for G2 / G4 / G5, and the held-out test of whatever passes here is F6c
  (separate pre-registration, frozen before any eval rollout).
- **Seen before writing:**
  - all F1–F6b outcomes;
  - a synthetic LP check (`h9_lp_test.py`, no episode data). On a made-up 0.33 kg rim pinch it gives: patch 21 N, soft
    70.5 N, and infeasible when one pad has no contact;
  - a contact dump of the selected grips on six development pots (`--dump_contacts`, the old model's contacts only;
    scalars in the table below).

  No patch or soft F_min has been computed on any episode, and no H9 rollout has been run.

## Evidence that motivates the change (measured, development, selection time only)
| Grip | Old F_min (N) | Pad contacts L / R | Contacts with \|n · a\| < 0.7 | min n · a |
|---|---|---|---|---|
| ep 42 G5 (pot rim) | 0.0 | 7 / 14 | 2 | 0.00 |
| ep 27 G5 (pot rim) | 0.0 | 8 / 16 | 3 | 0.00 |
| ep 44 G5 (pot, from above) | 0.0 | 6 / 12 | 3 | 0.12 |
| ep 40 G5 (dust pan) | 0.0 | 9 / 15 | 2 | 0.00 |
| ep 41 G5 (pot body) | 19.0 | 5 / 12 | 0 | 0.95 |
| ep 45 G5 (pot body) | 8.3 | 5 / 15 | 0 | 0.99 |
| ep 40 G1 (dust-pan handle) | 6.5 | 7 / 12 | 5 | 0.10 |
| ep 42 / 27 G1 (pot handles) | 15.9 / 28.3 | 5 / 6, 3 / 11 | 0 | 0.77, 0.93 |

- Every grip with F_min 0 has pad contacts whose MuJoCo normal is almost perpendicular to the closing direction a
  (pad edges and side faces pressing along the pad face). The pot grips with F_min > 0 have none.
- These contacts are not sufficient on their own: ep 40's G1 has 5 of them and still needs 6.5 N.
- Full table: `results/f7-20261206/diag/contact_summary.txt`. The per-contact dumps stay in the scratchpad: they hold
  grip poses chosen from the pressure map.
- The LP lets those edge contacts carry the load with no squeeze. In the F6b eval rollouts every rim pinch then
  squeezed at the 10 N floor and swung out. The F6b reading "the rim rests on the pads" is refined to "the pad edges
  hook the rim".

## Literature (focused; notes in `results/f7-20261206/README.md` once written)
- **REACH** (Danielczuk, Xu, Mahler, Matl, Chentanez, Goldberg, ISRR 2019) models each parallel-jaw pad as an area
  contact:
  - the patch is the CSG intersection of the extruded pad polygon with the object mesh;
  - pressure is p(r) = k δ(r) (n̂ · â), so surface whose normal is perpendicular to the jaw's approach carries
    nothing;
  - each patch triangle has friction with an elliptical limit surface;
  - a QP checks resistance to the gravity wrench.
  - On 2,625 physical grasps, REACH has average recall 0.72 against 0.55 for a soft point contact model, at similar
    average precision (0.77 / 0.76).
- **Soft point contact** (Dex-Net; Kao, Lynch & Burdick; Mason & Salisbury): one contact per jaw with a Coulomb cone
  plus torsion about the normal, γ f_n. It is the conservative baseline in REACH.
- **MuJoCo 3.8.1** (the simulator here) has multi-contact convex collision on by default (`mjDSBL_MULTICCD` exists as
  a disable flag), so each pad already acts as a small patch of 5–16 contacts in the rollouts.

## Change (code: `pipeline/franka_grasp.py` at the commit of this file)
- **Flag** `--squeeze_model {contact, patch, soft}`, default `contact` (unchanged behaviour). The candidate choice is
  unchanged: it still uses the old contact-normal F_min. Only the squeeze F = clip(2 · F_min_q, 10, 70) N changes; an
  infeasible F_min_q gives 70 N.
  - **patch:** every contact point of a pad keeps its position, and its normal is replaced by the pad's closing
    direction. μ = 1 pyramid, no torsion term (the many points carry torsion and tilt). The pressure distribution
    stays free, as in the simulator's solver. This is REACH's n̂ · â idea without its fixed pressure shape.
  - **soft:** one soft point contact per pad at the centroid of its contact points, with normal = closing direction,
    μ = 1 and torsion limit 0.005 m · f_n (= (2/3) μ r for a uniform 7.5 mm patch; the same value as F2's torsional
    coefficient).
- `--dump_contacts` is a diagnostic only.

## Runs
- **G5:** tag Q9 (patch) and S9 (soft) on all 22 holds, with F6a's G5 commands plus the flag. 44 runs.
- **G1:** tag QG / SG on the three holds where G1 differs from G5 (ep 42, ep 27, ep 40). 6 runs, descriptive.
- **Settings:** 2 ms, 8 copies (1 exact, 7 jittered by 5 mm / 5 mrad, seed 1), each hold alone, scored against OUR
  reference.
- **Runner:** `runq7.sh` (= F6a's runq6.sh with its own queue log), three at a time. Job list `runner/jobs.txt`.
- **Comparators:** F6a's G5 (tag B8) and G1 (`G1_plain`) from `results/f6-20261206/collect_all.json`. The simulation
  is deterministic: F6a's G5, G5 + path check and other repeats with an identical plan gave identical counts. So any
  change comes from the squeeze.
- **Collector:** `scripts/f7_collect.py`, committed with this file.

## Hypotheses (development)
- **H9a, mechanism (selection time).** On the development G5 grips whose old F_min is 0 (ep 42, ep 27, ep 44, ep 40),
  F_min_q ≥ 10 N, or infeasible, on at least 3 of the 4. That makes the squeeze ≥ 20 N.
  - Falsified if fewer than 3 of 4. Tested for patch and soft separately.
- **H9b, no harm.** Over F6a's 21 holds, G5 with the new squeeze totals ≥ 71 − 3 = 68 on-path copies, and no hold where
  F6a's G5 reached ≥ 6 / 8 loses ≥ 3.
  - Falsified otherwise. Tested for patch and soft separately.
- **H9c, the F6b failure mode on a development pot.** ep 44's G5 is a body grip from above. At 10 N it lifts 7 / 8 but
  stays on path only 2 / 8: the same lift-then-swing as the eval rim pinches. With the new squeeze it gains ≥ 3 on-path
  copies.
  - Falsified otherwise. One hold: a weak test, reported as such.

## Decision rule for F6c (fixed now)
- **The squeeze model F6c uses is chosen in this order:**
  - patch, if H9b (patch) is not falsified;
  - else soft, if H9b (soft) is not falsified;
  - else the old contact model.
- **Patch is preferred a priori** for two reasons:
  - REACH: an area model recalls more good grasps at similar precision;
  - it matches the simulator's own multi-point pad contact.
- H9a and H9c are reported but do not decide. F6c's held-out test decides whether the change helps.

## Descriptive
- Per hold: F_min_q, F, on-path and lift for both models.
- G1 + patch / soft on the three handle grips.
- Twist on changed pot holds (`f5_twist.py`), post-hoc.

## Cost
- CPU here, $0. 50 runs, three at a time: about 15 minutes.
