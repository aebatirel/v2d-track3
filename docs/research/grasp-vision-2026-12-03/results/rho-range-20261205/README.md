# N4: why the force ranking is weak on episodes 22 and 44 (2026-12-05, CPU, $0, post-hoc)

Question (owner go-ahead about 11:30 UTC, "go ahead"): in the end-to-end run (`../e2e-20261205/`), Spearman ρ between
our grip force (Fmin at μ = 1) and the same contacts on the true object is 0.46 on episode 22 and 0.42 on episode 44.
The others range 0.56–0.97. Is something wrong there?

Method: `scripts/rho_range.py` on the per-episode outputs of the E2E run (store `runs/cpu-20261205-e2e-0a8c001/`).
Per episode it reports:
- ρ;
- the spread of the true-object force (IQR, p90 / p10);
- absolute agreement: median |log(ours / true)|, and the share of frames within 20 %.

Post-hoc and descriptive; no hypothesis was registered for it.

## Result (`rho_range.json`)

| ep | ρ | true force median (N/kg) | true IQR | true p90 / p10 | frames within 20 % | median abs. log ratio |
|---|---|---|---|---|---|---|
| 22 | 0.46 | 9.7 | **0.43** | 2.42 | **0.95** | 0.11 |
| 44 | 0.42 | 7.4 | **0.29** | **1.08** | **0.93** | 0.14 |
| 40 | 0.56 | 20.5 | 7.3 | 1.79 | 0.67 | 0.12 |
| 41 | 0.95 | 11.3 | 16.7 | 5.60 | 0.67 | 0.03 |
| 23 | 0.92 | 32.2 | 30.1 | 5.97 | 0.44 | 0.21 |
| all others | 0.70–0.97 | 10–42 | 2.4–24 | 1.5–6.6 | 0.70–0.97 | 0.04–0.10 |

- **In episodes 22 and 44 the true force barely changes:** IQR 0.3–0.4 N/kg, against 2–30 in the others.
  - Both are steady two-sided holds near the friction limit (about 1 g per μ, 7–10 N/kg).
  - With almost nothing to rank, ρ measures noise. Across the 12 episodes, ρ rises with the true spread (Spearman 0.59
    between ρ and p90 / p10).
- **In absolute terms these two episodes are among the best:** 93–95 % of frames are within 20 % of the true-object
  force.
- **The real absolute weak spot is episode 23:** 44 % within 20 % (the misplaced board 2; see N1). Episodes 40, 41
  and 13 follow at 0.67–0.70.

## What it means for the pipeline
- Nothing to fix in episodes 22 and 44.
- Future pressure-map reports should give the absolute agreement (share within 20 %) next to ρ. ρ alone penalises
  steady holds.
