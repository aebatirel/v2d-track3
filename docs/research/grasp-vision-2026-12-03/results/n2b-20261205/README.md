# N2b fix A: the rise clamp fixes the ep 11 blue cup, but its no-harm test fails on ep 18 (2026-12-05, CPU, $0)

- **Pre-registration:** `../../stepN2b_prereg.md` (19:44 UTC, before any run outside ep 11).
- **Rule:** `scripts/rise_clamp.py` (inference only).
- **Scorer:** `scripts/score_n2b.py`. It runs the clamp first, then reads mocap.
- **Owner, about 19:40 UTC:** "go ahead".

## Verdicts
| Hypothesis | Measured | Verdict |
|---|---|---|
| H-A1 (development, ep 11) | blue cup ADD-S median 8.71 → **5.95 mm**; centroid > 20 mm in 18.2 % → **0.0 %** of frames; now tracked. The beige cup is not pinned. | not falsified |
| H-A2 (no harm, 19 other public episodes, 31 objects) | pins only the **ep 18 dust pan**: 101 frames (16–116), down by up to 3.2 cm. ADD-S median 1.93 → 4.13 mm (bar +0.5 mm); centroid fraction 0.003 → 0.006; still tracked. All other objects unchanged. | **falsified** |
| H-A3 (held-out eval, GT-free) | not run. The rule is falsified, so it will not be adopted. | — |

## Why it fails
- **The ep 18 dust pan lift is real, and its rise ratio is 0.29.** The ratio is the palm rise over the rise of the
  grasped point: palm 1.92 cm, grasped point 6.62 cm. The left hand tips the pan up; the grasped point rises 3.5 times
  as much as the MediaPipe palm.
- **The 0.3 bar came from post-hoc data without ep 18.** It was set on `handcheck-20261205`, where every real lift was
  ≥ 0.42. Ep 18 was not in that set: its hands were not among the inputs. So ep 18 was a fresh case, and the bar did
  not hold.
- **The margin is too thin to rely on.** The ep 11 false lift scored 0.02–0.09 and a real lift scored 0.29. Moving the
  bar to fit ep 18 would tune on the test.
- **The pin made it worse.** It lasted until the next supported lift (frame 117), so one wrong call cost 101 frames.

## What this means
- **Not adopted.** The diagnosis holds: the ep 11 error is a vertical slide (23 mm normal vs 2.5 mm in-plane on bad
  frames), and removing the unexplained rise fixes it.
- **The hand-rise signal is too weak to gate a correction.** MediaPipe palm heights do not separate a pivoting lift
  from a stacking slide reliably.
- **Next, fix B attacks the cause:** while the beige cup sits inside the blue cup, the blue cup's tracker sees the
  beige cup's depth.
  - Hypothesis: remove the other objects' predicted volumes from each object's depth in perc2's main tracking loop.
    This is the masking that made N1f's post-release tracking work (46 → 2.8 mm).
  - It needs a GPU run; its cost is stated before the rental.

## Run record
- **Where and when:** CPU here, 19:45–19:46 UTC.
- **Command:**
  `score_n2b.py inputs_now.json <T3 public> <scans> meshes/library_v2 <out>`
- **Tracks:** the "now" set of `../accuracy-20261205/`:
  - step 3 v2 for most episodes;
  - ep 24 v2 plus the identity fix;
  - ep 23 N1f.
- **Hands:**
  - MediaPipe for 17 episodes from `runs/20261025-g1-022fece/refs/perc2m/`;
  - eps 12 and 27 from `runs/20261024-w2-37cc551/refs/perc2mc/`;
  - ep 18 from `runs/20261024-e1-e49e83d/refs/perc2mckfid/`.
- **Table frames:** from the same references (`inputs_now.json`).
- **Outputs:**
  - `score_n2b.json`;
  - logs `ep11_log.json` and `ep18_log.json`;
  - diagnostic `scripts/diag_n2b_ep11.py`, which reads mocap.
