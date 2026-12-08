# GC7 results: the hand fit starts from closed fingers (2026-12-08)

Pre-registration: `stepGC7_prereg.md` (frozen at db232603). CPU here, $0. Public episodes only; no ground truth read.

## Verdicts
| Hypothesis | Statistic (GL-consensus precision holds, n = 19) | Threshold | Verdict |
|---|---|---|---|
| H-GC7a: the start already wraps | median index/middle-proximal contact share of the STARTING hand: **0.872** (fitted 0.928) | ≥ 0.80 supported, < 0.50 falsified | **claim supported** |
| H-GC7b: start articulation is closed | median start curl **102.1°** vs HOGraspNet midpoint 68.9° (precision 64.1°, power 73.8°) | ≥ midpoint | **claim supported** |

Both are supported, so by the pre-registered decision rule the fix is a per-type finger prior (H-GC8), not a
placement fix and not a change to the fit's later terms.

## What it shows
- WiLoR's starting fingers are flexed about 102° on precision holds and 110° on power holds (mean of index and middle MCP + PIP
  angles). True grasps in HOGraspNet sit at 64° (precision) and 74° (power). The start is more closed than real grasps of
  either class; it is closest to HOGraspNet's Medium Wrap (104°) and Small Diameter (111°).
- The fit then closes the fingers further: +9.1° median from start to fit. Fitted curl is 116.6° (precision) and 118.9°
  (power).
- The proximal contact is mostly there before the articulated fit: 0.87 at the start against 0.93 after it on precision
  holds (power: 0.92 → 0.95). The palm already separates the classes at the start (power 0.54, precision 0.13).
- Per image type (Gemini, all 47 holds), the start curl is the same for every class (power 100°, precision 100°,
  intermediate 104°). WiLoR's articulation does not follow the grasp type seen in the image.

## Tables
**Curl (degrees; median over holds or trials)**
| | precision | power | intermediate |
|---|---|---|---|
| Our start (GL consensus) | 102.1 (n 19) | 110.4 | — |
| Our fit A (GL consensus) | 116.6 | 118.9 | — |
| HOGraspNet, GC5's 5 subjects (trials) | 64.1 [52.2, 82.1] (n 133) | 73.8 [48.5, 92.6] (n 198) | 141.7 [130.9, 148.5] (n 32) |

**Starting-hand contact share by part (GL consensus; ≥ 3 vertices within 10 mm, share of frames)**
| | palm | thumb | index | middle | ring | pinky | index prox | middle prox | ring prox | pinky prox |
|---|---|---|---|---|---|---|---|---|---|---|
| power | 0.536 | 0.855 | 0.978 | 0.976 | 0.884 | 0.669 | 0.924 | 0.954 | 0.843 | 0.453 |
| precision | 0.128 | 0.905 | 0.958 | 1.000 | 0.879 | 0.529 | 0.839 | 0.935 | 0.720 | 0.417 |

HOGraspNet curl by Feix class is in `gc7_score.json` (`hog_curl_by_feix`; aggregate only). Per-hold values there are
scalars (curl, proximal share), not hand data.

## Run record
- **Arm S:** `G=$G bash scripts/gc2_run.sh S`.
  - Ran 2026-12-08, 12:03:32 → 12:48:26 UTC, cloud container CPU, 16 splits, all rc 0.
  - Starting hands are in `$G/gc2/S/start_{b,d}`, fitted hands in `$G/gc2/S/hand_{b,d}`. They stay in scratch
    (MANO-derived).
- **Score:** `python scripts/gc7_score.py $AUX results/gl-20261207/idmap.json results/gl-20261207/gl_score.json
  $G/gc2/gemini_p1.json $G/gc2/S/start_b $G/gc2/S/start_d $G/gc2/B/hand_b $G/gc2/B/hand_d $S/hogx/npz
  feix_taxonomy.csv gc7_score.json`.
  - The HOGraspNet reference used GC5's 5 subjects, as frozen (the scorer filters to them).
- **Reproduction check:** arm S's fitted dumps equal GC2's arm B dumps exactly (47 files, maximum difference 0;
  `frames_match` true).
- **Code version:**
  - The run started at db232603.
  - `pressure_map.py` and `hand_fit.py` gained GC8's `--type_prior` / `tprior` at 12:05 (committed in ca3b3d03), while
    the run was going. Splits launched after that ran the new code with the prior off; its default is off and was
    unit-tested bit-identical.
  - The identical fitted dumps confirm that this changed nothing.
- **Cost:** $0.

## Caveats (as pre-registered)
- Viewpoints differ: egocentric single-view WiLoR against multi-view HOGraspNet fits.
- The reference uses different objects and subjects.
- Our holds' classes are GL model labels, not human labels.
