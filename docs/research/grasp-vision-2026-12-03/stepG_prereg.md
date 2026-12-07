# Pre-registration G: a physics check of the pressure map (G1), grasp type from the fitted hand (G2), an object-centric grasp spec and its translation to two robots (G3), a grasp-type seed (G4) (written 2026-12-07 09:38 UTC, CPU, $0)

- **Owner, 2026-12-07 (after the 09:07 proposal):** "build all". The proposal: a physics load check of the pressure map;
  grasp type as a check of where the pressure map loads the hand; an embodiment-neutral "job description" of each grasp,
  translated to the Franka and the Sharpa hand; grasp type as a seed for the multi-finger search.
- **Frozen at the commit of this file, before any G computation below.** Development and fresh public episodes only. No
  eval episode is used. Ground truth is read only by the [D] labels, after inference.
- **Cost:** CPU in this container, $0. No rental.

## Seen before writing
- All F1–F8 Franka results; the F8a census (every tied candidate's on-path count, rules order / com / fmin_q / random).
- Pressure-map summaries: step 1 (median about 20 N/kg at μ = 1, p90 41), E2E (36 / 36 tracked; agreement 0.960,
  ρ 0.930), per-object mean load shares in `results/*/summary.json`; one per-frame record (ep 0 lid) while reading the
  file format.
- The step-1 hand-gap detector of tracking failures: AUROC 0.57 / 0.54 (falsified).
- October approach 3 (`docs/research/approaches-2026-10-25/approach3-grasp-taxonomy.md`):
  - a rule classifier on perceived MediaPipe hands found no pad or side opposition, and its labels flipped under 2 cm
    of hand noise; only power vs not-power looked feasible;
  - seeding the ep 39 dust-pan search with the lateral key pinch (the type the RL policy used) reached 0.373, against
    0.81–0.865 from the copied grasp (GPU search);
  - the grip-type portfolio on the ep 24 board (P1): clamp_short beat the copy by 0.154 on CVaR.
- Hands23 per-hold class counts for the 8 C1 holds (ep 18, 24, 39; `results/p1h23-*/t3_hands23_score.json`): ep 18
  all Pre-Pris; ep 24 mixed; ep 39 right hand 19 Pow-Pris / 16 Pre-Pris.
- CPU1–CPU3 Sharpa results on ep 39 / ep 18 (8-copy means): copied 0.170 / 0.189 / 0.125; copied + CPU search
  0.167 / 0.658 / 0.603; pressure-map contact IK without search ('ik', CPU2) and the other A-arms, all near the copy.
- **Not seen:** any per-hold association of a G1 score with tracking failure; per-hold palm shares against Hands23
  classes; the D rule's picks on the census; any search from the S, T or U seeds below.

## G1: physics band of the pressure map (H13)
- **Score per hold (inference only).** Frames: the hold's frames on its object that are lifted (ours: reference height
  ≥ median of its first 10 frames + 2 cm) and have a pressure-map record ('A'). Out of band = `A.feasible` is false, or
  `A.Fmin_mu1` > 3 g = 29.4 N/kg. Score = the out-of-band fraction. Holds with < 3 such frames are excluded and counted.
- **Band, fixed from the literature, not tuned:** humans grip with a 10–40 % safety margin over the slip force
  (Westling & Johansson 1984; from memory, to be re-checked), and at μ 0.5–1 the slip force of a lift is 1–2× the
  weight. So a contact layout that needs more than 3× the weight even at a generous μ = 1 is outside what a human grasp
  would use: the fit (or the track) is probably wrong.
- **Data A (primary):** step-1 pressure maps: 12 fresh episodes (33 holds) and development episodes 18 / 24 / 39
  (8 holds). [D] label: not tracked (step 1's `tracked` false: path error > 20 mm, swapped or misplaced).
- **Data B (secondary):** E2E pressure maps (per-episode outputs of `runs/cpu-20261205-e2e-0a8c001`, 39 holds). [D]
  label: untracked by the centroid label (`e2e_breakdown.json`).
- **H13a:** AUROC of the score for not-tracked holds, data A, ≥ 0.65. Falsified if < 0.65.
- **H13b:** the same on data B. INVALID if fewer than 2 positives.
- **Descriptive:** the hold flag (score > 0.5): precision and recall; per-hold median F_min against the band; AUROC
  for "the pressure map's force is off by more than 1.5×" ([D]: median over frames of |log(Fmin_mu1(A) /
  Fmin_mu1(A_D))| > log 1.5), on frames where both are feasible.

## G2: grasp type from the fitted hand, checked against an image classifier
- **Our class (inference only):** per hold (hand h, object o), frames as G1 that are also feasible.
  palm share = the median over frames of share[h_palm] / Σ share[h_*] (the minimum-force solution's split).
  **power** if palm share ≥ 0.15, otherwise **not-power**. Descriptive: thumb share, number of digits with share ≥ 0.05,
  and F_min per kg by class.
- **Hands23 class (independent, image only):** colour frame j = parquet frame k + 1 (A_OFFSET, as
  `score_t3_hands23.py`); per sampled frame, the highest-scoring detection of the hold's side, counted only when its
  contact_state is `object_contact`. Power if Pow-* detections outnumber Pre-* ones, precision if the reverse; ties and
  holds with neither are excluded.
- **Data:** data B holds that are tracked, plus data A's development holds that are tracked.
- **H-G2a (the pressure-map check the owner asked for):** palm share is higher on Hands23 power holds than on Hands23
  precision holds: AUROC ≥ 0.65. Falsified if < 0.65. INVALID if either class has fewer than 3 holds.
  - Hands23 is not ground truth (56 % on its own test; power vs precision prismatic is its main confusion). A
    falsification means the two sources disagree, not which is wrong.
- **H-G2b (descriptive):** Cohen's κ between our class and Hands23's. For scale: human raters on egocentric video
  κ 0.54 (Bullock 2015); October's two perceived classifiers agreed 0.52 per hold.

## G3: the grasp spec and its translation (H12)
- **Build `pipeline/grasp_spec.py`:** per hold, an object-centric, embodiment-neutral record:
  - the object (name, mass, COM, size);
  - the required wrench from OUR reference (force per kg and torque about the COM, median and peak over lifted frames);
  - the task-force class: "weight" when the object is lifted free of its support for most of the hold, else
    "interaction" (Feix et al. 2014's two classes);
  - the grasp class (G2);
  - contact regions in the object frame with their load share and inward normal, and the opposition pair.
  - The contact regions come from the MANO fit, so spec files stay out of git (scratch / HF store); summaries only.
- **H12-F (Franka; human "where" as a soft prior; no new rollouts):** on F8a's census holds, among the candidates tied at
  G5's minimum F_min, the D rule picks the one nearest the human's opposition pair (`D_cm` from the F8a D8 selection
  dumps, which ran with the pair).
  - Alignment check per hold: candidate i's F_min (1e-6 N) and width (0.1 mm) in the D8 dump equal the census plan's;
    otherwise the hold is excluded. Holds without a pair are excluded.
  - **Falsified if** the D rule's on-path total ≤ the tie-set mean (random) on the included holds. Reported beside COM
    and candidate order on the same holds.
- **H12-S (Sharpa hand; ep 39 dust pan right hand, ep 18 dust pan left, ep 18 sweeper right; n = 3, small):**
  - Every arm uses CPU1's search exactly: `tools/grasp_evolve.py --pop 32 --robust 4 --jitter 0.005 --gens 20
    --sigma_pos 0.03 --sigma_fin 0.3 --all_objects --keep_env --seed 0 --bake`, ep 18's phase 1 starting from the
    phase-0 result, then the 8-copy rescore (`--rescore 8 --theta_zero --pop 8 --jitter 0.005 --from0 --f1 N-1
    --all_objects --seed 1`), as `scripts/cpu1_run.sh`.
  - **C**, the copied human grasp: CPU1's searched results (already run; not rerun).
  - **S**, the spec's "where" translated by contact IK: CPU2's 'ik' arm reference (the pressure map's contacts → robot
    fingertip IK, template squeeze 0.4) as the search start.
  - **T**, a robot grasp form at the human's place: grasp lock with CPU2's arguments plus `--wrap_ratio 0
    --wrap_where_held 0` (a power wrap on the handle point nearest the human knuckles, palm nearest the human palm).
  - **U**, the same grasp form with no human input: plus `--wrap_ref com` (new; the handle point nearest the COM, palm
    facing world-down).
  - **H12-S1:** S beats C by ≥ 0.05 (8-copy mean) on ≥ 2 of 3 holds. Falsified otherwise.
  - **H12-S2 (does the human's place help the robot's own form):** T beats U by ≥ 0.05 on ≥ 2 of 3 holds. Falsified
    otherwise.

## G4: grasp type as a search seed
- **T vs C** on the same 3 holds. Efficiency = the number of evaluated candidates ((generation + 1) × 32) until the
  search's best fitness first reaches C's final best fitness.
- **Not falsified if** T reaches it with ≥ 3× fewer evaluations than C on ≥ 2 of 3 holds. Falsified otherwise. A T search
  that never reaches it counts as not 3× faster.
- **Reported beside it:** the final 8-copy means (T vs C); G2's class and Hands23's class for each hold.
- **Prediction, from October (ep 39 key-pinch seed 0.373 vs copy 0.81):** falsified at least on ep 39.

## Known weaknesses, stated now
- H12-S and G4 have 3 holds. Open-loop grasps are chaotic (October: a 1e-5 jitter moved a grasp from 0.58 to
  0.18–0.44), so single differences of ±0.05 are within noise. The 8-copy rescore is the guard.
- The wrap form fits handles; the dust pan and sweeper have handles, but the human did not hold them as a power wrap
  (October: key pinch, neck clamp). T and U are therefore a "robot form", not the human's type.
- Hands23 and our class are both noisy; G2 measures agreement, not accuracy.
- Data A's step-1 tracks are older than E2E's; their failures are what makes H13a testable.

## Files (to be written)
- `scripts/g1_band.py`, `scripts/g2_type.py`, `scripts/g3_franka_d.py`, `scripts/g_sharpa_run.sh`,
  `scripts/g_sharpa_collect.py`, `pipeline/grasp_spec.py`; results in `results/g-20261207/`.
- `pipeline/grasp_lock.py`: new `--wrap_ref {human, com}` (default human: unchanged behaviour).
