# Pre-registration: copy the grasp and also copy the pressure points (CPU2b; written 2026-12-05 about 21:06 UTC)

- **Owner, about 21:00 UTC:** "maybe we can try to copy the grasp and also try to copy the pressure points".
- **Written after CPU2's results** (`results/cpu2-20261205/`) **and before any A4/A5 template, IK pose or simulation.**

## What CPU2 showed, and why this combination is new
- **A0, the copied grasp, keeps our reference hand's wrist and palm.** But its fingers barely touch.
  - ep39: no fingertip within 7.6 mm of the pan at the grasp frame. The thumb is 44 mm away; snap logged
    `thumb: null`.
- **A1/A2 put the fingertips on the pressure points.** But they move the wrist 6–14 cm / 9–51°, and the palm ends
  14–19 mm off the surface.
- **The October GPU-searched grasp, which carries the ep39 pan, leans on the palm.**
- **A4 and A5 keep the copied wrist and palm exactly, and move only the fingers onto the pressure points.**
  - The forces of the pressure points are applied per finger on its flexion joints. In CPU2 the full-Jᵀf squeeze
    abducted the ep18 pan thumb 48 mm off the pan.

## Arms (ep39 and ep18; CPU; GT-free; same build and measurement as CPU2)
- **Build:** every arm from `refs/sf/ep<N>/.../ref_sf.parquet` with the recipe's grasp lock arguments, then wrist ILC
  (4, CPU) (`tools/cpu_glock_zero.sh`).
- **Measure:** CPU1's 8-copy rescore per hold (`--rescore 8 --theta_zero --pop 8 --jitter 0.005 --from0 --f1 <last>
  --all_objects --seed 1`) on the arm's own `ref_gl_ilc.parquet` and grasp lock report.
- **A0 copied:** CPU2's A0. Not rebuilt; the same build path and code.
- **A4 copied + pressure points:**
  - Template from `pressure_grasp.py --wrist fixed --squeeze none --rounds 6 --iters 30`.
  - The wrist is our reference hand's pose in the object frame at the grasp frame, the same wrist as A0's.
  - Only the 22 finger joints are solved, so each finger label's distal link touches its pressure-map target. There
    is no penetration (1 mm slack) and nothing goes below the support. Palm targets are dropped.
  - `--template_squeeze 0.4`: A0's uniform squeeze.
- **A5 copied + pressure points + pressures:**
  - Template from `pressure_grasp.py --wrist fixed --squeeze force_flex`.
  - The same IK posture. Per finger, dq = Jᵀ(F × inward normal) / kp on the flexion joints only (FE, PIP, DIP,
    IP), with F the label's force from `pm_targets.py` (CPU2's forces, unchanged). Clipped to joint limits.
- **Approach:** grasp lock applies the same 4 cm back-off to A0 and the templates (`--approach_cm 15`; A0's report says
  `back_cm 4.0`). Only the grasp posture differs between arms.
- **IK residuals are checked before the arms run.** A solver change found there is recorded as an amendment before
  any simulation.

## Hypotheses (per hold; 8-copy mean of sim_vs_ref, frame 0 to the end)
- **H-Q1 (copying the pressure points on top of the copied grasp helps):** A4 ≥ A0 + 0.05.
  - Falsified on a hold where A4 < A0 + 0.05.
- **H-Q2 (copying the pressures as well helps):** A5 ≥ A4 + 0.05.
  - Falsified on a hold where A5 < A4 + 0.05.
- **Descriptive:**
  - the worst 2 of 8 copies;
  - IK residuals and the fingers' gaps at the grasp frame and mid-hold (`cpu2_contacts.py`);
  - the simulated object's rise against our reference and its hold-time ADD (`cpu2_diag.py`).
- **"Carries" means** the simulated object rises at least half of our reference's rise during the hold. This
  separates a carry from leaving the object at rest, which raised CPU2's ep18 scores.

## What the outcomes mean
- **H-Q1 holds:** the human wrist / palm placement plus the human finger contacts is a better robot grasp than either
  alone. Next: the same on more public episodes, then a held-out check.
- **H-Q1 fails with A4 not carrying either:** human contact geometry does not transfer to this hand even with the
  human palm placement. That points to a wrench-based grasp choice (CPU2 README).
- **H-Q2:** whether per-finger pressures from the pressure map help once fingers are on the right points.

## Cost
- CPU here: $0.
- No rental.
