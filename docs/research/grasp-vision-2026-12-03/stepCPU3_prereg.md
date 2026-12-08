# Pre-registration: a load-based robot grasp (CPU3; written 2026-12-05 about 21:27 UTC)

- **Owner, about 21:24 UTC:** "ok try the load-based grasp then".
- **Written before any load-based grasp was built or simulated.**
- **Seen so far:** two solver smoke runs of `pipeline/load_grasp.py` on ep39 (1 generation, 4 candidates; objective
  values only).
  - The copied grasp's load margin is 0: four fingertips, no thumb, no palm.
  - That run showed the plateau. Infeasible candidates now get a slope (below), changed before this document.

## Why
- **CPU2 / CPU2b:** placing the robot's fingers by the human's contacts (location, force, or both) never carried an
  object.
- **The only no-RL grasp that carries** (ep39, October GPU search) holds with the palm plus ring and pinky, 7–11 cm
  from the human contacts.
- **[H] What transfers from the pressure map is the load, not the contact layout.**

## Method (`pipeline/load_grasp.py`, CPU, GT-free)
- **Load per hold:** the pressure map's requirement on OUR reference trajectory, W_k = m Rₖᵀ(aₖ − g), as a force
  through the COM with zero torque about it.
  - On up to 12 lifted frames of the hold (rise ≥ 2 cm). Mass and COM are the simulator's.
- **Candidate:** a wrist pose in the object frame at grasp lock's grasp frame.
  - Fingers start from the seed posture opened by 0.3 rad. They are curled until they touch (grasp lock's
    `close_fingers`).
  - Contacts: the closest sample per hand link (finger PP/MP/DP, thumb MC/PP/DP, **palm**) within 4 mm of the hulls.
- **Load margin α_k:** the largest multiple of W_k those contacts can resist. It is an LP:
  - 8-edge friction pyramids at μ 1/√2;
  - finger joint torques Jᵀf within kp × the room to the limit;
  - the palm unlimited (wrist drive).
  - Where α_k = 0, α_k = −(the smallest unbalanced fraction of the load), between −1 and 0.
- **Score:** mean_k min(α_k, 2) − 100 × (penetration beyond 2 mm, m) − 100 × (depth below the support, m).
- **Search:** cross-entropy over 6 wrist offsets: initial spread 3 cm / 0.25 rad, pop 16, elite 4, 12 generations,
  seed 0.
  - Seeds: OUR reference hand at the grasp frame (the copied grasp's wrist), and CPU2's contact-IK wrist
    (`tpl_ep<N>_none.json`).
  - The best score wins.

## Arms (ep39, ep18; same build and measurement as CPU2)
- **Build:** grasp lock with the recipe's arguments, then wrist ILC (4, CPU), then CPU1's 8-copy rescore per hold.
- **A0:** CPU2's copied arm.
- **A6, load grasp:** its template with `--template_squeeze 0.4` (A0's uniform squeeze).
- **A7, load grasp + force design:** A6's template plus grasp lock's `--force_design 1 --sf 2 --f_min 4`. That is
  October's per-frame contact-force squeeze on the robot's own contacts, at its best setting.

## Hypotheses
- **H-L0 (the load margin means something in the simulator; descriptive check of the measure):** on ep39, the October
  GPU-searched grasp, the only one that carries, scores higher than A0, A2 (CPU2) and A4 (CPU2b) under the same
  evaluation.
  - The evaluation takes the wrist at mid-hold and re-closes the fingers.
  - Falsified if any of them scores ≥ the GPU grasp.
- **H-L1 (a load-based grasp beats copying):** A6 ≥ A0 + 0.05 (8-copy mean) on every hold.
- **H-L2 (it carries):** in A6's exact-copy replay, the ep39 pan rises at least half of our reference's rise
  (≥ 13.5 cm). The ep18 holds are reported the same way.
- **H-L3 (force design adds):** A7 ≥ A6 + 0.05 on every hold.
- **Descriptive:**
  - the load margin and links in contact of every grasp;
  - the worst 2 of 8 copies;
  - rise and hold ADD;
  - where the chosen contacts sit relative to the human's (`cpu2_contacts.py`).

## What the outcomes mean
- **H-L0 fails:** the LP margin does not capture what holds in this simulator. H-L1/L2 are then reported without
  that support.
- **H-L1 and H-L2 hold:** grasps planned from the pressure map's load, with the robot's own contacts, carry without a
  GPU search or RL. Next: more public episodes, then a held-out check.
- **H-L1 holds but H-L2 fails:** better than copying, but not yet a carry. The margin needs dynamics (inertia, slip) or
  a closed loop.

## Cost
- CPU here: $0.
- No rental.
