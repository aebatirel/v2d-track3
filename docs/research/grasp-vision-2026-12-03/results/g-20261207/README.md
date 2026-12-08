# G: a physics check of the pressure map, grasp type, an object-centric grasp spec and its translation to two robots (2026-12-07, CPU, $0)

- **Owner:** "build all" (2026-12-07), after the 09:07 proposal: a load check of the pressure map, grasp type as a check
  and as a multi-finger seed, and "grasp translation" across embodiments.
- **Pre-registration:** `../../stepG_prereg.md`, frozen at 635a0205 (09:38 UTC) before any G computation.
- **Data:** public development and fresh episodes only; no eval episode. Ground truth only in the [D] labels, after
  inference. **Cost:** this container's CPU, $0.

## Verdicts so far
| Test | Measured | Verdict |
|---|---|---|
| H13a: the 3g physics band flags tracking failures (step-1 holds) | AUROC 0.529 (38 holds, 9 failures) | **falsified** |
| H13b: the same on E2E holds | AUROC 0.529 (39 holds, 5 failures) | **falsified** |
| H-G2a: pressure-map palm share higher on Hands23 "power" holds | AUROC 0.443 (17 power, 21 precision) | **falsified** |
| H-G2b: agreement of our power / not-power with Hands23 | κ −0.03; 53 % agreement | (descriptive) no agreement |
| H12-F: Franka, among tied grasps pick the one nearest the human's pair | 63 vs random 65.7 (COM 66, order 64, best 86) | **falsified** |
| H12-S1: the spec's contact points (IK) beat the copied grasp (C) by ≥ 0.05 on ≥ 2 of 3 holds | 1 of 3 (ep 39 only) | **falsified** |
| H12-S2: a power wrap at the human's place (T) beats the same wrap at the COM (U) on ≥ 2 of 3 | 2 of 3, but one win is U's collapse to 0 | not falsified (**fragile**) |
| G4: the wrap seed (T) reaches C's best search fitness with ≥ 3× fewer evaluations on ≥ 2 of 3 | 2 of 3 (32 vs 128 and 160) | not falsified |

## G1: the physics band does not find wrong tracks; it finds grasps far from the centre of mass
- Rule (fixed before the data): a hold is out of band when its contact layout needs more than 3× the object's weight
  in total normal force at μ = 1, or cannot hold the load at all. Humans grip with a 10–40 % margin over slip, so
  more than that should mean a wrong fit or track.
- It flags the same holds in both data sets, tracked or not: pots held at the rim or by one handle (ep 0, 26), the
  pitcher (ep 22), boards (ep 23, 24) and dust pans held at the handle (ep 18, 39). 7 of 38 and 6 of 39 holds.
- These are grasps far from the centre of mass. A grip there really does need several times the weight, because it
  must also resist the gravity torque. The pressure map's LP already includes that; a fixed human band does not. The
  literature numbers (Westling & Johansson) are for pinches at the centre of mass.
- **Post-hoc check of that reading** (`g1_posthoc_lever.txt`, `scripts/g1_posthoc_lever.py`; 35 step-1 holds with a
  spec): the lever (load-weighted contact centroid to COM) correlates with the band score, Spearman ρ 0.59
  (p < 0.001), and with the minimum grip, ρ 0.66. Flagged holds have a median lever of 125 mm, the others 80 mm. Pots
  are held 150–185 mm from their COM (rim, handles); cups 14–78 mm.
- What a working load check would need: a band that scales with the lever, i.e. the human margin applied to the
  layout's own slip limit. That is the LP itself times 1.1–1.4, so it adds no independent check. A real independent
  check needs measured forces (a tactile glove dataset), not a literature band.
- Descriptive: on the two step-1 holds where the force itself was badly off ([D], > 1.5× from the true-object value),
  the band score ranks them high (AUROC 0.767 on 32 holds), but two positives are too few to read.
- Collector fix before the data B verdict: E2E's untracked list keys holds by their length; the first run matched none
  of the 5. Fixed in `scripts/g1_band.py`; the rule and data did not change.

## G2: our grasp type and Hands23's do not agree
- Our class: power if the palm carries ≥ 15 % of the minimum-force load. Only 5 of 38 holds qualify. The minimum-force
  solution rarely loads the palm, even when the palm touches.
- Post-hoc (labelled; `g2_posthoc_palm_contact.txt`): palm contact presence instead of load share does no better
  (AUROC 0.518).
- Reading: neither source is ground truth. Hands23 is 56 % accurate on its own test and confuses power and precision
  prismatic grasps most. October's classifier on our perceived hands also failed (no pad or side opposition found,
  labels flipped under 2 cm of noise). So we still have no validated grasp-type signal. A grasp-type check of the
  pressure map is not possible until one exists, which needs labelled examples.

## G3: the grasp spec (`pipeline/grasp_spec.py`)
- Per hold, the object-centric "job description" any robot must satisfy:
  - the object's mass and COM;
  - the load per kg over the lifted frames, and the lever (contact centroid to COM);
  - the task-force class, "weight" or "interaction" (Feix et al. 2014);
  - the minimum grip the human contact layout needs (μ = 1 and 0.5);
  - contact regions per hand part (point, inward normal, load share) and the opposition pair;
  - the grasp class, marked not validated.
- Spec files hold MANO-derived contact regions: scratch only (regenerable from the contact dumps in the HF store).
  Built for development episodes 18 and 39 and the 12 fresh episodes: 38 holds, 29 "weight" and 9 "interaction"
  (`spec_summary.json`, scalars only). Mass and COM come from the October reference URDFs.
- Example (scalars): ep 18 dust pan, left hand: "interaction" (on the table most of the hold), lever 88 mm, minimum grip
  34 N/kg; ep 18 sweeper: "weight", lever 64 mm, 16 N/kg; ep 39 dust pan, right: lever 79 mm, 31 N/kg.

## G3: translation to the Franka, the human's place as a tie-break (H12-F)
- On the 15 census holds of F8a, every tied candidate was already rolled out, so the rule could be scored without new
  rollouts.
- Picking the tied grasp nearest the human's opposition pair gives 63 on-path copies. A random pick gives 65.7, the COM
  rule 66 and candidate order 64. The best tied grasp per hold would give 86.
- So the human's place does not help even as a soft prior among grasps the physics check rates equal. Together with
  F6a (copying the place: 52 vs 71), the human "where" has not helped the Franka in any form tested.

## G3 / G4: the Sharpa hand (`g_sharpa.json`, `g_sharpa.txt`; CPU here, 09:40–12:25 UTC, $0)
8-copy rescore means (the pre-registered score), and the search's best fitness:

| Hold | C, copied grasp + search (CPU1) | S, spec contact IK | T, wrap at human's place | U, wrap at COM, no human |
|---|---|---|---|---|
| ep 39 dust pan, right | 0.167 (best 0.151) | 0.370 (0.464) | 0.667 (0.691) | **0.797** (0.863) |
| ep 18 dust pan, left | **0.658** (0.401) | 0.402 (0.372) | 0.545 (0.517) | 0.455 (0.565) |
| ep 18 sweeper, right | **0.603** (0.725) | 0.510 (0.561) | 0.555 (0.567) | 0.000 (0.439) |

- **The spec's "where" (S) does not beat copying** (H12-S1 falsified): it wins only on ep 39, where the copy is worst.
- **A robot grasp form as the seed works** (G4 not falsified): the unedited wrap (T, generation 0, 32 evaluations)
  already beats C's final search best on ep 39 (0.468 vs 0.151) and ep 18 dust pan (0.517 vs 0.401); C needed 128 and
  160 evaluations to reach its own best. On the sweeper, T never reaches C's best (0.567 vs 0.725).
- **On the final score, the wrap wins big only on ep 39** (T 0.667, U 0.797 vs C 0.167). On ep 18 the copied grasp
  stays ahead (0.658 vs 0.545; 0.603 vs 0.555).
- **The human's place (T vs U) is not settled.** T wins the ep 18 dust pan (0.545 vs 0.455) and the sweeper only because
  U's final episode rescore collapsed: all 8 copies 0, no lift. U's phase 0 already had a failed exact replay (copy 0 =
  0; the 7 jittered copies 0.40–0.66), and its phase 1 search then edited frames 10–343, which overlap the dust pan hold.
  On ep 39, the wrap at the COM beats the wrap at the human's place (0.797 vs 0.667). Read H12-S2 as "no clear
  evidence either way" until U's ep 18 collapse is diagnosed (post-hoc reading; the verdict stands as computed).
- n = 3 holds; single differences of ±0.05 are within the October jitter noise (prereg).

## Files
- `g1_band.json`, `g1_band.txt`: per-hold scores and verdicts (scalars).
- `g2_type.json`, `g2_type.txt`, `g2_posthoc_palm_contact.txt`.
- `g3_franka_d.json`, `g3_franka_d.txt`.
- `g_sharpa.json`, `g_sharpa.txt`: Sharpa verdicts and per-hold numbers (logs and references in scratch `$G/gsharpa/`).
- Scripts: `../../scripts/g1_band.py`, `g2_type.py`, `g3_franka_d.py`, `g_sharpa_run.sh`, `g_sharpa_collect.py`;
  `pipeline/grasp_spec.py`; `pipeline/grasp_lock.py --wrap_ref`.
