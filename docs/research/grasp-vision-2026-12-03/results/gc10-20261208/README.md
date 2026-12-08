# GC10 results: fingertip-only placement does not lift the hand off the object (2026-12-08)

Pre-registration: `stepGC10_prereg.md`, frozen at 5d147592. CPU here, $0. Public episodes only; no ground truth read.

## Verdicts (GL-consensus precision holds, n = 19; no-harm over all 47 holds)
| Hypothesis | Statistic | Threshold | Verdict |
|---|---|---|---|
| H-GC10a1: HACO's mask covers the proximal segments | **0.736** of frames have ≥ 3 mask vertices on index (middle) proximal parts | ≥ 0.80 supported, < 0.50 falsified | **partial** |
| H-GC10a2: the translation makes the contact | placement B before translation, proximal contact **0.603** | < 0.80 supported | **supported** |
| H-GC10b (TT, primary): fingertip placement + fingertip pull | proximal contact **0.922** (B 0.928); no-harm all pass (px 17.0, 3-D 28.9 mm, deep 0.038, LP 1.0) | < 0.80 and no-harm | **falsified** (contact) |
| H-GC10c (T): fingertip placement only | **0.935**; no-harm all pass (px 17.2) | as above | **falsified** (contact) |
| H-GC10d (TTP): TT + GC8's type prior | **0.837**; 2-D error **25.2 px** (1.46 × B) fails no-harm | as above | **falsified** (contact and no-harm) |

## What it shows
- **HACO is not the cause.**
  - On precision holds its mask is mostly fingertips and finger surfaces. The index and middle proximal parts make up
    only 8 % and 4 % of the mask vertices; the palm makes up 0 %.
  - Placing the hand on the fingertip part alone translates it as far and in the same direction as the full mask
    (post-hoc: median 25.0 vs 25.3 mm on precision holds, cosine 0.99). The starting hand's proximal contact is 0.85
    vs 0.87.
- **The translation does make the contact.**
  - Before it, placement B (WiLoR's hand at our stereo wrist) has proximal contact 0.60 on precision holds and 0.65 on
    power holds. True precision grasps sit at 0.45 (GC5).
  - Moving the fingertips onto the surface (about 25 mm, near the 30 mm cap) brings the proximal segments to it as
    well (0.85).
- **Why [H, post-hoc]: WiLoR's fingers are closed (GC7: ~102°).**
  - With a closed hand, the fingertips sit close to the palm. Putting the tips on the surface therefore puts the palm
    and proximal segments near it too.
  - An open hand (true precision ~65°) would reach the surface with its tips while the palm stays ~26 mm away.
  - The order is the problem: the hand is placed with WiLoR's closed fingers, and the articulated fit opens them only
    afterwards (GC8, TTP). By then it does not move the hand back out: its translation is held near where placement put
    it (prior and 30 mm cap).
- **The finger prior is the only lever that moved the contact** (TTP 0.84; P 0.89). It still costs ~8 px of
  agreement with MediaPipe's 2-D keypoints.
- **Fingertip-only pull (TT) is harmless and slightly better** (px 17.0, 3-D 28.9 mm). It also lowers palm contact on
  power holds: 0.67 → 0.61 (TT) → 0.27 (TTP).

## Tables
| Arm | proximal, precision | proximal, power | start proximal, precision | palm, power / precision | curl precision / power (°) | palm / proximal distance, precision (mm) | 2-D px | 3-D mm | deep 2 mm | LP feasible | palm load, power |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B (GC2) | 0.928 | 0.952 | 0.872 (GC7 S) | 0.673 / 0.085 | 116.6 / 118.9 | 14.2 / 1.0 | 17.24 | 29.9 | 0.042 | 1.0 | 0.029 |
| T | 0.935 | 0.954 | 0.852 | 0.648 / 0.059 | 115.6 / 119.7 | 14.4 / 0.9 | 17.23 | 29.9 | 0.040 | 1.0 | 0.023 |
| TT | 0.922 | 0.931 | 0.852 | 0.611 / 0.034 | 116.9 / 118.6 | 16.1 / 1.7 | 17.03 | 28.9 | 0.038 | 1.0 | 0.015 |
| TTP | 0.837 | 0.851 | 0.852 | 0.274 / 0.038 | 83.8 / 106.5 | 18.3 / 2.5 | 25.18 | 31.9 | 0.035 | 1.0 | 0.014 |
| HOGraspNet true precision (GC8 post-hoc) | 0.45 (GC5) | — | — | — | 66.8 | 26.1 / 10.6 | | | | | |

- **Placement B** (before translation, from arm T's start dumps): proximal contact 0.603 on precision holds and 0.651
  on power holds.
- **HACO mask share by part, precision holds:** thumb 0.25, index 0.33, middle 0.25, ring 0.09, pinky 0.02, palm 0.00.
  Index proximal is 0.084 and middle proximal 0.036 (the proximal parts are included in the finger shares).
- **Frames with no fingertip vertex in the mask** (kept at B): mean 0.95 % per hold.

## Run record
| Step | Command | Time (UTC) | Result |
|---|---|---|---|
| Arms T, TT | `G=$G bash scripts/gc2_run.sh T TT` | 14:47–15:54:39 | 32 splits, rc 0, commit 5d147592 |
| Arm TTP | `G=$G bash scripts/gc2_run.sh TTP` | 15:54–16:29:18 | 16 splits, rc 0 |
| Score | `python scripts/gc10_score.py $G/gc2 $AUX results/gl-20261207/idmap.json results/gl-20261207/gl_score.json $G/gc2/gemini_p1.json results/gc8-gc9-20261208/posthoc_place.json gc10_score.json` | 16:29 | commit 1fa32b9b |
| Post-hoc translation comparison | inline Python over arm T's and arm S's start dumps (`|full|`, `|tips|`, cosine) | 16:29 | after the verdict |

- Machine: the cloud container's 4 CPUs. Cost: $0.
- Hand dumps stay in scratch (`$G/gc2/{T,TT,TTP}`; MANO-derived).

## What changes (pre-registered branches, and what the data adds)
- All arms are falsified, so the frozen fit stays.
- The pre-registered branch for "a2 supported, all arms falsified on contact" says to look at fit A's other terms with
  the 2-D keypoints. The data points more precisely at the order of operations: the hand is placed with WiLoR's closed
  fingers.
- **Hypothesis H-GC11 (proposed, not pre-registered):** open the starting fingers to the image type's prior before
  placement, then place by fingertips (TT).
  - Expected: proximal contact on precision holds < 0.80.
  - The prior's 2-D cost is the known risk. It could be limited to finger joints that MediaPipe did not measure, or
    weighted against the 2-D term.
  - Falsifier: proximal contact stays ≥ 0.80, or the 2-D error exceeds 1.2 × B.
- The deeper cause is WiLoR's articulation (GC7). A hand estimator that reads open fingers better would fix it
  upstream. That needs a GPU run and the owner's go-ahead.
