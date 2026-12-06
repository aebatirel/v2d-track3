# Step 4 result: hand–object locking during holds (2026-12-04, CPU, $0)

Pre-registration: `../../step4_prereg.md` (commit 628521d, before the fresh run). Script: `../../scripts/hand_lock.py`.
Inputs as step 1: G1 tracks and MediaPipe hands of `20261025-g1-022fece`, references `20261204-refsfresh-4b37922`.
Command:
`python hand_lock.py --split fresh_split.json --gt <public> --scans <scans> --lib meshes/library_v2 --out fresh.json`,
10 s on this cloud session's CPU.

## Verdict: H-lock FALSIFIED, H-lock-b FALSIFIED (fresh split: 25 holds used, 2645 held frames on tracked objects)

| arm | median (mm) | p90 (mm) | p90 change |
|---|---|---|---|
| original track | 4.41 | 8.63 | |
| FUSE (pre-registered) | 5.38 | 10.04 | **+16 %** (needed −20 %) |
| LOCK (hand only) | 24.2 | 64.0 | +641 % |
| SMOOTH (object only) | 4.25 | 8.49 | −2 % |
| FUSE + SMOOTH | 5.33 | 9.72 | +13 % |

- Dev (18 / 24 / 39) said the same before the test: FUSE p90 +30 %.
- Every tracked object is worse with fusion:

  | object | original (median / p90 mm) | FUSE |
  |---|---|---|
  | white pot | 4.3 / 8.0 | 5.4 / 9.5 |
  | dust pan | 4.2 / 7.5 | 5.0 / 8.4 |
  | blue cup | 5.9 / 10.8 | 7.0 / 12.2 |
  | pitcher | 5.1 / 10.2 | 6.6 / 10.7 |

## Why (measured)
- **The grip transform is not constant as our hand track sees it.** Within a hold it wanders by a median 38 mm (dev
  24 mm), up to 100 mm on episode 41's pot.
- The hand-locked pose alone is 24 mm off. The object tracker is at 4.4 mm.
- The fusion weight looked only at high-frequency noise: hand 5.5 mm against object 1.3 mm, weight 0.06. It cannot see
  the hand frame's slow error, so even a 6 % weight costs 1 mm.
- **Most likely source:** the MediaPipe palm frame (wrist and MCP joints), whose rotation error swings the locked
  object around the wrist. A real regrip within a hold is also possible.
- **Not tested here:** the fitted MANO hand as the hand frame. Its object terms pull it onto our track, which would make
  the test circular; the object-free fit is available only on WiLoR-matched frames.

## What it means for the pipeline
- With the object tracker at 4–5 mm, our current hand track cannot improve it. The hand is the weaker sensor of the
  two, by about 5×.
- Locking stays a possible fallback for frames where the object tracker loses the object (none in these episodes since
  the 25 Oct guard). It would need a hand frame at least as good as the tracker.
- Smoothing alone changes almost nothing (−2 % p90): the tracks are not noisy, their remaining error is bias.
