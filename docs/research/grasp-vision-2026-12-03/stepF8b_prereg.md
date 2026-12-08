# Pre-registration: F8b, scene consistency of the reference's starting poses (written 2026-12-06 22:25 UTC, CPU, development holds only)

- **Owner:** "go ahead with the tie-break fix and the input fixes" (logged 22:00 UTC).
- **Frozen at the commit of this file, before any F8b rollout.** Fix: `pipeline/scene_consistency.py`. Runner:
  `scripts/f8_run.sh`. Collector: `scripts/f8b_collect.py`. All are committed with this file.
- **Data:** development episodes only. **GT-free:** the fix reads only our reference and our scene export. Scores
  compare against OUR reference, here the corrected one.

## Problem (measured before writing; `results/f8b-20261206/diag.txt`)
In the no-gripper floor run, some objects leave the pose our reference gives them at frame 0. The gripper then closes
where the simulated object no longer is (F6c: 5 of 31 eval holds were flagged).
- **Tilted rest poses:** the object stands on an edge with its COM about 32 mm outside its support polygon, and
  topples: ep 11 beige cup; ep 21 pitcher, which rolls off the table.
- **Interpenetration:**
  - lids 17–21 mm inside their pot (ep 0, ep 2), which pop out and tilt up to 32°;
  - the ep 26 pot 23 mm inside the rack.
- **Floating / slightly tilted:** racks about 1 cm up (ep 12, 13, 27); boards and pots tilted 1–3°.
- Plain settling under gravity is not a fix for the first two: it turns a tilt error into a toppled object.

## The fix (`scene_consistency.py`; frame 0; objects in order of their lowest point)
- **Rest gate:** an object that stays within 5 mm and 3° in a 2 s floor run is left exactly as it is.
- The others go through four steps:
  1. **Stable-pose snap:** on the table with the COM less than 5 mm inside the support polygon → rotate to the
     nearest stable rest pose of its convex hull (trimesh `compute_stable_poses`, the quasi-static rest poses Dex-Net
     uses), by the smallest rotation about the COM, at most 30°.
  2. **Interpenetration:** the smaller of two moves that clears it, at most 30 mm and keeping the COM over the table:
     straight up, or horizontally away from the other object. If neither works, the object is left as is and reported
     unresolved.
  3. **Floating:** drop to contact if the gap is at most 30 mm.
  4. **Physics settle:** 1 s, all objects. An object takes its settled pose only if that moves it ≤ 15 mm and ≤ 10°.
     This is geometry first, then physics, as in physics-consistent real-to-sim scene construction (arXiv 2602.12633).
- Each changed object's correction is a constant body-frame transform applied to every frame (a registration bias of
  its track).
- **Result on the 17 development episodes (seen before writing):**
  - fixed, floor drift now ≤ 1 mm: ep 0 lid, ep 2 pot and lid, the ep 12 / 13 / 27 racks, the ep 23 / 24 boards (3°);
  - **not fixed by the rule:** ep 11 beige cup (nearest stable pose 44.5° away), ep 21 pitcher (59.5°), ep 26 pot in
    the rack (no move ≤ 30 mm clears it). These are tracking errors this step cannot repair.

## Runs
- G5, patch squeeze, with the human pair, **`--tiebreak D`** (F7's settings exactly, so that only the reference
  changes), on every F7 development hold whose episode has a changed object:
  - ep 0 h0, h1; ep 2 h0, h1; ep 12 h0; ep 13 h0; ep 26 h0; ep 27 h0 (8 holds with candidates);
  - the boards ep 23 h0, ep 24 h0, h1 (no candidate expected).
- `REFDIR=$G/f8b f8_run.sh W EP PHASE g 0.002 SC8 --arms G5 --squeeze_model patch --tiebreak D` (`runner/jobs_sc8.txt`),
  four at a time.
- Settings otherwise as F7 (8 copies, seed 1; on path = rise ≥ 0.5 × reference rise and hold-median ADD ≤ 5 cm;
  success ≥ 6 / 8).

## Hypotheses
- **S2 (main):** G5's on-path total over the 8 holds > F7's on the same holds (21: ep 0 h0 0, h1 7; ep 2 h0 0, h1 2;
  ep 12 4; ep 13 0; ep 26 0; ep 27 8). Falsified if ≤ 21.
- **S3 (no harm):** no hold with F7 ≥ 6 / 8 (ep 0 h1, ep 27) loses ≥ 3. Falsified otherwise.
- **Mechanism prediction:** ep 2 h1's lid (popped 30 mm, 32° in the floor run) gains. If it does not, the scene was not
  its problem.
- **Decision:** `scene_consistency.py` becomes a step of the pipeline (before Franka selection) if S2 and S3 are not
  falsified.
- **Known weaknesses, stated now:**
  - The score target is the corrected reference. For fixed objects it moved 1–16 mm, so part of any gain is by
    construction (the target now agrees with physics).
  - Whether the corrected pose is closer to the truth is not tested here; ground truth could check it on public
    episodes, as a diagnostic after inference.
  - 8 holds; ep 13, 26 and 2 h0 failed in F7 for reasons the scene does not explain (thin grips).

## Cost
- CPU here, $0. 11 runs, about 5 minutes (estimate).
