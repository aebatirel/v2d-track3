# Pre-registration: F5, three follow-ups to F4 (written 2026-12-06 12:38 UTC, CPU, $0)

- **Owner, after the F4 report:** "go ahead with all":
  - **H5:** a collision-free, load-aware grip choice with no distance limit;
  - **H6:** torsional pads on handle grips;
  - **H2':** keep the jaw speed cap on through the squeeze.
- **Seen before writing:**
  - every F1–F4 outcome;
  - `where_pots.txt` (which pot part each arm grips);
  - two smoke runs of a first H2' design, and one smoke run of the final design (below);
  - all on the ep 39 dust pan, which is in no F5 test set.
- **Not seen:**
  - any G4 outcome;
  - any outcome on the ep 44 pot;
  - any `--torsion` outcome on F3 / F4 holds;
  - any gated-squeeze outcome on F3 / F4 holds.
- **Data limits, stated in advance:**
  - All 20 public episodes have now been used by a Franka test.
  - The only pot hold never rolled out is the **ep 44 pot**. F3 excluded it because the pressure map has no thumb +
    index target. G4 does not need the human pair, so ep 44 can run G4 and G2.
  - Eval episodes stay unused, per the standing rule.
  - So H5 and H6 are tested on development holds (seen in F3 / F4) plus ep 44. Their verdicts describe these holds,
    not new data.
- **Literature and docs (focused):**
  - A grasp must resist the gravity wrench. A rigid pad contact has almost no torsional friction; soft or deformable
    pads add it ("soft point contact"; Danielczuk et al., ICRA 2020, *6D friction cones*; Dex-Net 3.0 wrench
    resistance).
  - MuJoCo clips actuator force to `forcerange`. `implicitfast` integrates velocity-dependent actuator forces
    implicitly (MuJoCo computation docs).
- **Code:**
  - `pipeline/franka_grasp.py`: `--grasp_speed` (H2'), arm `G4` with `--g4_overlap_mm` (H5), and a hold with no
    human pair (only G2 and G4 are formed).
  - Default behaviour is unchanged.
  - Committed with this file. The runner is `scripts/f4_run.sh` (unchanged); the collector will be
    `scripts/f5_collect.py`.

## H2': keep the speed cap on through the squeeze (10 ms against 2 ms)
- **Rule (`--grasp_speed 0.05`):** from g − 8 to the hold end, checked at every physics step:
  - while both fingers touch an object, apply the scheduled squeeze (the ramp to F by g, then F);
  - otherwise, the jaws' position target closes at 0.05 m/s per finger from where the jaws are (F4's capped close).
  - This extends F4's rule, which handed over to the force once, at the first touch (checked per 50 ms frame). The
    ep 0 lid then slipped and closed through in one frame.
- **Discarded first design (disclosed):** a speed-limited force law, force = −F − (F / v)·q̇.
  - Smoke on ep 39 at 70 N, 10 ms: the jaws closed through the dust pan to 1.7 mm (planned width 16.7 mm).
  - Like F4's damping attempt, the large implicit velocity term (about 1,400 N·s/m) makes the finger behave like a
    roughly 14 kg body in the contact solver and softens the contacts.
- **Final design smoke** (ep 39, 70 N, 10 ms, one copy): the jaws stop at 15.7–16.8 mm and the dust pan is carried.
- **H2'a (mechanism):** the four F3 holds that tunnelled at 10 ms, exact copy, at g + 3. Criteria as F4's H2a; falsified
  if any of them:
  - penetrates > 3 mm; or
  - has no jaw–object contact with the jaws below 1 mm.
  - The holds: ep 22 blue cup R70, ep 41 white pot R70, ep 0 lid R0, ep 0 white pot R0.
- **H2'b (step size no longer matters):** with the gated squeeze at both steps, over F3's 16 holds, the summed on-path
  copies at 10 ms are within ±3 of those at 2 ms. Required for R0 and R70. Falsified otherwise.
  - Unlike F4's H2b, both sides use the same closing law, so this isolates the step size.
- **Descriptive:**
  - fresh F4 holds (5, R0) at both steps;
  - gated 2 ms against F3 / F4's plain 2 ms (does the law itself change outcomes?);
  - per-hold penetration at g + 3.

## H5: G4, the lowest F_min among candidates that overlap no other object (2 ms, F1's squeeze rule)
- **G4:** among the kept candidates with a finite load-check F_min and other-object overlap (`pen_other_mm`, at the
  open grasp pose) ≤ 2 mm, the lowest F_min. Ties go to smaller D, the distance to the human pair; there are no ties
  when there is no pair.
  - No distance limit.
  - 2 mm was proposed with H5 in F4, not tuned.
- **Known in advance:**
  - G4 equals G2 wherever G2 overlaps ≤ 2 mm.
  - F4 measured G2 on these pots: ep 41 7, ep 42 8, ep 43 0 (on the handle), ep 45 7, ep 27 8.
  - New information comes only from ep 0, ep 2 (lid on; G2 overlapped the lid by 25 and 22 mm), ep 26 (G2 overlap
    2.35 mm) and ep 44 (never run).
- **H5a (pot holds; 9: F3 eps 0, 26, 41, 42, 43, 45; F4 eps 2, 27; ep 44):** G4 reaches ≥ 6 / 8 on path on ≥ 5 of the
  9. Falsified otherwise.
  - 4 of the 5 are known from G2. H5a is therefore decided by eps 0, 2, 26 and 44.
- **H5b (pots with the lid on: ep 0, ep 2):** G4 reaches ≥ 6 / 8 on at least one. Falsified if neither.
- **H5c (no harm; the 6 F3 / F4 holds where G1 succeeds at 2 ms):** G4 does not lose ≥ 3 copies against G1 on any of
  them.
  - The holds: ep 0 lid, ep 22 cup, ep 22 pitcher, ep 41 pot, ep 45 pot, ep 21 cup.
  - **Expected falsified from F4's data.** On the ep 22 cup and pitcher, G2 overlaps nothing and lost 7 copies.
  - Recorded so that G4 is not adopted as a general rule.
- **Descriptive:**
  - G4 on every other included F3 / F4 hold;
  - the ep 44 pot's G2 and G4, reported as the only never-run pot (n = 1);
  - grip part (`f4_where.py`).

## H6: torsional pads on handle grips (2 ms, G1, F1's squeeze rule)
- **Rule:** `--torsion` (F2's factor T): condim 4 on the finger geoms, torsional coefficient 0.005 m.
  - It does not change G1's selection: the load check and the geometry are the same. G1's D and F_min will be
    checked to be identical to F4's.
- **H6 (the 6 pots where G1 grips the handle, `where_pots.txt`: ep 0, 26, 42, 43, 2, 27):** at least one reaches
  ≥ 6 / 8 on path. Falsified if none does.
  - ep 26 starts unstable (screen-flagged in F4).
- **Descriptive:** G1 with `--torsion` on the other 15 included F3 / F4 holds (no-harm view, no verdict).

## Runs (all: 8 copies, 1 exact and 7 jittered by 5 mm / 5 mrad, seed 1; each hold alone; scored against OUR reference)
- **H2':** F3's 16 holds × R0 / R70 × 10 ms / 2 ms (64 runs), `--arms G1 --grasp_speed 0.05`; plus the F4 fresh holds
  × R0 × both steps (10 runs).
- **H5:** the 21 included F3 / F4 holds, `--arms G4`, 2 ms. ep 44 pot: `--arms G2,G4`, 2 ms, g = 75 from F3's
  `holds.json`.
- **H6:** the 21 included F3 / F4 holds, `--arms G1 --torsion`, 2 ms.
- CPU here, three at a time.

## Cost
- CPU here, $0. About 117 runs: roughly 1 CPU-hour, 25 minutes of wall time.
