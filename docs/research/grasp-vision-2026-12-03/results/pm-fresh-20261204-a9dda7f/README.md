# Step 1 result: pressure map and hand-gap detector on the fresh split (2026-12-04, CPU, $0)

- **Pre-registration:** `../../step1_prereg.md`, commit df35f50. A dated amendment (commit a9dda7f) was added after dev
  and before any fresh run.
- **Code:** `../../scripts/pressure_map.py` at a9dda7f; pooled by `../../scripts/merge_pm.py`.
- **Inputs:**
  - the 12 fresh public episodes 0, 11, 13, 22, 23, 26 and 40–45;
  - references `20261204-refsfresh-4b37922`;
  - G1 tracks and MediaPipe hands `20261025-g1-022fece`;
  - WiLoR / HACO `20261204-gcpP1mano2-717e879`;
  - our meshes `meshes/library_v2`.
- **Run:** this cloud session's CPU, 3 workers, 22:31–23:15 UTC.
  - Command per episode: `pressure_map.py --box … --split fresh_split.json --gt … --scans … --lib meshes/library_v2
    --out ep<N>.json --eps <N> --scan_fit --dump …`.
- **Outputs:**
  - here: `summary.json` (fresh) and `dev_summary.json` (dev 18 / 24 / 39), scalars only;
  - per-frame records and contact dumps (MANO-derived): HF store `runs/cpu-20261204-pm-fresh-a9dda7f/` (store commit
    f67febad).

## Verdicts

| hypothesis | needed | fresh result | verdict |
|---|---|---|---|
| **H-pm**: the GT-free pressure map agrees with the same contacts on the true object | feasibility agreement ≥ 0.85 and Spearman ρ(Fmin) ≥ 0.5 | **0.979** and **0.927** (1177 frames) | **not falsified** |
| **H-mu**: μ_min ≤ 1 on tracked objects | ≥ 90 % of lifted frames | 97.7 % (1210 frames) | not falsified (a weak test, as pre-registered) |
| **H-hd**: the object-free hand flags bad tracks | AUROC ≥ 0.90 | 0.57 | **falsified** |
| **H-hd-b**: the same, swap-aware label, penetration-aware gap | AUROC ≥ 0.90 | 0.54 (3 misplaced holds, 25 tracked) | **falsified** |

## What the pressure map says (descriptive, tracked objects, lifted frames)

| object | frames | feasible at μ 1 | min grip force, N per kg (median / p90) | largest load shares | essential part (share of frames) |
|---|---|---|---|---|---|
| white pot | 880 | 0.99 | 21.9 / 42.9 | r index 0.17, l index 0.14, r thumb 0.13, l thumb 0.13 | none (≤ 0.1 %) |
| dust pan | 157 | 1.00 | 18.7 / 27.2 | l index 0.26, r index 0.24, r thumb 0.22 | none |
| blue cup | 142 | 1.00 | 8.8 / 19.0 | l thumb 0.30, l middle 0.15, r thumb 0.12 | r index 3.5 % |
| water pitcher | 31 | **0.32** | 26.7 / 43.6 | r thumb 0.60, r palm 0.31 | r thumb 30 % |

- Pooled: minimum grip force median **19.2 N per kg** of object (p10 7.8, p90 40.9). The share split differs from the
  true-object version by a median total variation of 0.28.
- Contacts within 10 mm of the true surface: 0.67 (median per frame).
- With the public scan in place of our mesh, feasibility is 0.966 against 0.977 with our mesh. For contacts, our mesh is
  as good as the scan.
- **The water pitcher is the weak object again.** The hand holds the handle with thumb and palm only. The true-object
  check agrees: 100 % agreement there, so the contacts, not the scoring, are missing. This matches the hand-fit test,
  where the fit also failed on the pitcher handle.

## Why the hand-gap detector fails (measured)
- **Five of the 8 failed holds are identity swaps.** The hand really is on the physical object we track; only the name
  is wrong.
  - Episode 11: the blue-cup track follows the mocap beige cup at 10.3 mm.
  - Episode 23: the `wooden_piece_2` track follows `wooden_piece_1` at 3.4 mm.
  - Dev episode 24 is the same case.
  - A hand-gap test cannot see a swap by construction.
- **The remaining 3 are misplaced:** episode 0's lid ×2 and episode 23's `wooden_piece_1`. Only one hold has a large gap:
  episode 0's second lid hold at 40.9 mm.
- **The positive control fails.** Moving our object by 20 or 50 mm gives AUROC 0.50 and 0.60, i.e. the object-free hand
  cannot see displacements of that size.
  - Its placement error is centimetres: the penetration-aware gap on correctly tracked holds is already 3–29 mm.
  - Step 4 measured the same: the grip wanders 24–38 mm.
- **Consequence:** with today's hand track, the hand can confirm *which physical object* is held, but not refine *where
  it is* below a few centimetres.
  - Swaps need a different check: the identity of the object the lifting hand touches, compared with the name our
    tracker gave it. That is the "identity from the hand that lifts it" idea in `tracking-physics-ideas.md` C. It is
    not tested yet.

## Answer to the owner's question ("where to put pressure, for any embodiment")
- The object-centric pressure map can be computed without ground truth: where on the object, which direction, how
  hard per kg, which finger carries the load.
- It agrees with the version checked against the true object in 98 % of frames on feasibility and with ρ 0.93 on the
  force needed.
- So it is a usable embodiment-agnostic target. A robot hand has to provide patches that can resist the same wrench
  with about 20 N/kg of total normal force (median; 41 N/kg at p90).
- **Mass:** forces are per kg because mass is not identifiable from motion. A real robot needs the object's mass, or
  a margin.
- **Limits:**
  - one object (the pitcher) fails;
  - "share" follows the human's solution, which another embodiment need not copy;
  - μ_min sits at its 0.05 floor in most frames, because without a force cap opposing contacts need almost no
    friction. A force-capped version would say more.
