# N2b fix B: an occlusion-aware second tracking pass does not fix the ep 11 blue cup and breaks the ep 18 sweeper (2026-12-06, GPU)

- **Pre-registration:** `../../stepN2b_B_prereg.md` (2026-12-05 about 19:50 UTC). It was written before any GPU run
  of this code; the hypotheses are unchanged.
- **Owner, about 07:05 UTC 6 Dec:** "for N2b you have my go ahead" (re-rent after the first box was lost to a slow
  disk).
- **Code:** 92761c85 (`pipeline/perc2.py` with `MASK_OTHERS=1`; job `ops/jobs/n2b_mask.sh`).
- **Run:** box 64361681 (France, RTX PRO 6000 Max-Q, $1.422/h), run `20261206-n2b2-92761c8`.
  - Job 07:09–07:29 UTC (19 min). The box destroyed itself at about 07:29.
  - Outputs are in the HF store under `runs/20261206-n2b2-92761c8/results/n2b/`.
  - **Cost:** about $0.5 at the hourly price for about 21 min. Vast credit went from $7.42 before launch to $6.45 at
    07:35; billing was still being posted after the box was gone. See the work log for the final figure.
- **Scorer:** `scripts/score_n2b_B.py` on CPU here, written before the run. It reads mocap and the public scans after
  the run.
  - Base: N1f (`runs/20261205-n1f-54eb9c4`), same configuration and seed; for ep 18, step 3 v2.
- **Files:** `scores.json` (every object, arm and base, with the mask log), `ep11_vs_base.json`, `ep18_vs_base.json`,
  `job.log`.

## Verdicts
| Hypothesis | Measured | Verdict |
|---|---|---|
| H-B1 (development, ep 11) | blue cup ADD-S median 8.71 → 8.11 mm, but centroid > 20 mm in 18.2 % → **29.2 %** of frames (bar ≤ 10 %): still untracked, and worse on the centroid. Beige cup 4.07 → 4.22 mm (bar ±1.0). | **falsified** |
| H-B2 (no harm; 12 other episodes, 24 objects) | **ep 18 sweeper: tracked → untracked**, ADD-S median 3.07 → 8.12 mm, centroid > 20 mm in 0.3 % → 38 % of frames. Mean change +0.244 mm (bar 0.2). Every other object is within 1 mm; the next largest change is the ep 0 pot, +0.84 mm. | **falsified** |

- Without the sweeper, the other 23 objects change by +0.03 mm on average (descriptive). Ep 23's boards are
  unchanged (+0.06 / −0.03 mm).

## ep 11 by segment (centroid error, median and frames > 20 mm)
| Frames | Blue cup, fix B | Blue cup, base | Beige cup, fix B | Beige cup, base |
|---|---|---|---|---|
| 0–59 | 12.4 mm, 1 / 60 | 16.8 mm, 2 / 60 | 4.8 mm, 0 | 4.6 mm, 0 |
| 60–104 (beige cup lowered into the blue) | **24.6 mm, 33 / 45** | 20.0 mm, 23 / 45 | 2.8 mm, 0 | 2.5 mm, 0 |
| 105–136 | 9.4 mm, 6 / 32 | 7.5 mm, 0 / 32 | 4.4 mm, 0 | 4.1 mm, 0 |

- The second pass moves the blue cup by up to 32 mm, but the stacking segment gets worse, not better.
- The mask log shows a mean of 1.1 % of the blue cup's pixels dropped over the episode.
  - The CPU ownership check before the run dropped 320 of the beige cup's 347 pixels at frame 80. That check put the
    blue cup at its mocap pose, a diagnostic assumption.

## Why (hypotheses, post-hoc, not tested)
1. **[H] The ownership test uses the object's own estimate.** In the run, object n is rendered at its previous
   second-pass pose. Once the blue cup's estimate has slid up into the beige cup, the beige cup is no longer nearer
   than it by more than 5 mm. So its pixels are kept, and the slide sustains itself.
   - The CPU check avoided this only by using mocap.
   - Falsify: logging the per-frame drop counts for ep 11 shows ≥ 50 % of the beige cup's pixels dropped in frames
     60–104.
2. **[H] The ep 18 sweeper is a single bad second-pass track,** not an ownership effect.
   - Its mean drop fraction is 1.2 %. Yet the second pass moved it by up to 148 mm, and one implausible pose fell back
     to the first pass.
   - Re-tracking from frame 0 adds a second chance for FoundationPose to lose an object that the first pass kept.
   - Falsify: with the masks disabled (`MASK_OTHERS=1` but an empty drop map), the second pass alone loses the
     sweeper.

## What this means
- **Fix B is not adopted.** Both fixes for the ep 11 false lift are now falsified: fix A (rise clamp) and fix B.
- **The ep 11 blue cup stays a known failure.** The GT-free path is still unsolved: a cup sliding inside another cup
  while the hand lowers it.
- **The no-harm check earned its keep again.** Without it, the ep 18 sweeper loss would have reached the pressure map.
- **No further GPU spend is proposed for N2b.** A next attempt would need the self-referencing fixed first: for
  example, anchor the occluded object at its last pose before the occluder arrives. That is a CPU-testable change on
  the stored first-pass tracks.
