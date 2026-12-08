# GC5: the frozen Feix rules on HOGraspNet's annotated hands (option 2, H-GC5) (2026-12-08)

- **Owner:** gave the HOGraspNet repo and data link (2026-12-08). The link is in the private store
  (`private/hograspnet_url.txt`), not in git.
- **Pre-registration:** `../../stepGC5_prereg.md`, frozen with `scripts/gc5_hog.py` and `scripts/gc5_score.py` at
  8f68c4b5 (11:47 UTC), before any rule output was seen. The test itself was fixed in `stepGC2_prereg.md`
  (f253d2ab).
- **Data:**
  - HOGraspNet (Cho et al., ECCV 2024), labelled frames of the 5 "small" subjects: 182 sequences, 363 trials, 27
    Feix classes, 12,741 frames.
  - Academic-use terms: the data and per-trial outputs stay in scratch; only aggregates are here.
- **Cost:** $0 (CPU in this container: run 1.5 min, post-hoc 1.4 min).

## Verdicts
| Test | Measured | Verdict |
|---|---|---|
| H-GC5: frozen rules' coarse class vs the label's (363 trials) κ ≥ 0.40 | κ **0.089** (95 % CI 0.035–0.146), accuracy 30 % | **falsified** |
| H-GC5b: label-precision trials touch with the proximal index / middle segments in < 0.80 of frames (median) | **0.45** (133 trials; our fitted hands: 0.93) | **not falsified** |

**Reference points:**
| Source | Result |
|---|---|
| Majority class (power) | accuracy 0.545, κ 0 |
| Power vs not | κ 0.22 (CI 0.09–0.34) |
| GC, the same rules on our fitted hands | κ 0.076 |
| HOGraspNet's learned classifier (hand mesh + contact map, their S0 split) | 0.88 accuracy on 28 classes (paper; not rerun) |

## What the two results mean together
- **The rules fail even on correct hands.** GC's κ 0.076 was not only our fit's fault: the same rules give κ 0.089 on
  well-fitted multi-view hands.
- **The fitted hands are wrong too.** True hands show the contact pattern that the fitted hands lack. Median share of
  frames in which a part touches (10 mm), by label class:

  | Part | Power (198) | Precision (133) | Intermediate (32) | Our fitted hands, precision holds (GC) |
  |---|---|---|---|---|
  | Palm | 0.56 | **0.00** | 0.15 | 0.09 |
  | Thumb | 0.95 | 0.97 | 0.90 | 1.00 |
  | Index | 0.95 | 0.97 | 1.00 | 1.00 |
  | Index proximal | 0.77 | **0.56** | 1.00 | 0.97 |
  | Middle proximal | 0.71 | **0.37** | 0.52 | 0.92 |
  | Ring | 0.88 | 0.73 | 0.04 | — |
  | Pinky | 0.78 | 0.07 | 0.00 | — |

  - Palm presence separates power from not: AUROC 0.71 on true hands vs 0.60 on GC's fitted hands.
  - Our fitted hands' near-total proximal contact on precision holds (0.93) is not what correct hands do (0.45).
  - Together with GC2 (pulling less only lowers it to 0.83), this points at the pose the fit starts from (H-GC7).
- **What breaks in the rules: opposition.** 193 of 363 trials come out 'other' (no opposed pair found in most frames).
  These are mostly the pad grasps:

  | Feix class | Trials | Rules say |
  |---|---|---|
  | #12 Precision Disk | 36 | other 34 |
  | #31 Ring | 26 | other 24 |
  | #19 Distal Type | 32 | other 24 |
  | #24 Tip Pinch | 12 | other 11 |
  | #7 Prismatic 3 Finger | 9 | other 9 |

  The palm grasps come out power, as they should:

  | Feix class | Power |
  |---|---|
  | #2 Small Diameter | 6 of 6 |
  | #4 Adducted Thumb | 13 of 14 |
  | #5 Light Tool | 10 of 10 |
  | #11 Power Sphere | 6 of 6 |
  | #17 Index Finger Extension | 20 of 22 |

  - #16 Lateral (intermediate, 28 trials) is mostly called power (15), and only 4 times lateral.
  - Full table: `gc5_score.json` `by_feix`.

## Why opposition fails (post-hoc, labelled; `gc5_posthoc.json`, `scripts/gc5_posthoc.py`)
- **The most-opposed angle between the thumb's push direction and any touching finger's.** A part's push direction is
  the rules' d: the mean outward normal of its vertices within 10 mm. Median per trial, then over trials:

  | Label class | Thumb vs finger | Frames ≥ 110° (the rule) | Frames ≥ 90° |
  |---|---|---|---|
  | Power | 136° | 0.81 | 0.94 |
  | Intermediate | 154° | 0.95 | 1.00 |
  | **Precision** | **96°** | **0.29** | 0.58 |

  The worst classes:

  | Feix class | Thumb vs finger |
  |---|---|
  | #12 Precision Disk | 77° |
  | #9 Palmar Pinch | 86° |
  | #22 Parallel Extension | 86° |
  | #31 Ring | 89° |
  | #24 Tip Pinch | 93° |

- **Reading:**
  - In fingertip grasps the touching vertices are the ends of the digits, where the surface normal points along the
    finger. Thumb and index axes meet at about 90°, so their normals are not opposed even though the forces are.
  - Using only each part's 20 nearest vertices raises the precision median to 109°. Tip pinch stays at 93°.
  - Opposition from mean surface normals therefore works for wraps and lateral grasps, not for pinches.
- **Loosening the angle does not rescue the rules:**

  | Opposition angle | 70° | 80° | 90° | 100° | 110° (frozen) |
  |---|---|---|---|---|---|
  | κ, coarse class | 0.23 | 0.20 | 0.17 | 0.12 | 0.089 |
  | κ, power vs not | 0.29 | 0.29 | 0.29 | 0.26 | 0.22 |

  Below 110° pinches start to count as opposed, but then power is over-called (235 of 363 at 70°). All of these were
  tuned on the test data, and none reaches 0.40.
- **Other variants** (pre-registered, descriptive):

  | Variant | κ, coarse class | κ, power vs not | Precision proximal contact |
  |---|---|---|---|
  | 6 mm | 0.125 | 0.25 | 0.21 |
  | 14 mm | 0.074 | 0.22 | 0.60 |
  | The dataset's own contact map (≥ 0.9) | 0.077 | 0.19 | 0.41 |

  The failure does not depend on how contact is defined.

## Checks
- **Rebuild** (`verify.json`, all 12,741 frames): our numpy MANO with the dataset's settings reproduces its world
  joints.
  - Median error 0.0 mm, max 0.28 mm.
  - Object poses are rigid. Every hand is a right hand.
  - 5th-percentile hand–object signed distance per frame: median 2.4 mm.
- **Alignment:** the dataset's contact map falls with our signed distance (calibration in the prereg).
  - Value 0.996 at −5 to 0 mm, 0.93 at 5–10 mm, 0 beyond 30 mm.
  - So the hand and object sit where the dataset puts them. `verify.json`'s contact numbers use a 0.5 cut, as
    `verify` was written before the calibration.
- **Frames:** 12,103 of the 12,741 frames have ≥ 3 vertices within 10 mm (median 31 per trial). No trial is empty.
  The coarse-class majority has a median frame share of 0.72.

## Consequences for the pipeline
- **Type:** grasp type should not come from hand-written contact rules on any hand. The image route stays:
  - Gemini vs the GL labels: κ 0.50, and 0.75 for power vs not (GC2).
  - Hands23 for power vs not: κ 0.49.
- **Where to press:** a correct hand's contact pattern is informative. The palm touches in power grasps and not in
  precision grasps. Proximal segments touch in about half the frames of precision grasps, against about 0.75 in power
  grasps.
  - Our fitted hands get the palm roughly right (GC2: 0.51 vs 0.04 by image type), but not the fingers.
  - Fixing the finger pose matters more than the classifier.
- **Open hypotheses (new, not tested):**
  - **H-GC7** (from GC2): WiLoR's starting articulation already wraps the fingers.
    - Falsifier: dump the starting hand for the 47 holds. If the precision proximal stat is < 0.5 there, the fit's
      later terms cause the wrap.
    - CPU, about 35 min.
  - **H-GC8:** a finger-pose prior per image grasp type, built from HOGraspNet hands (pose statistics per Feix class),
    brings the fitted hands' precision proximal contact from 0.93 toward the true 0.45, without worse 2-D or 3-D error.
    - Falsifier: the stat stays ≥ 0.80, or no-harm fails.
    - CPU. Needs more HOGraspNet subjects, so that the prior is not built from the subjects scored here.
    - Academic-use terms apply to anything derived.
  - **H-GC9:** a classifier learned on HOGraspNet hands (subject-held-out) reads coarse type on held-out HOGraspNet
    subjects at κ ≥ 0.40, but not on our fitted hands, until their fingers are fixed.
    - Falsifier: on held-out subjects κ < 0.40.
    - The authors' 0.88 on 28 classes suggests it will pass.

## Files
| File | Contents |
|---|---|
| `gc5_score.json` | Verdicts, confusion, rule class per Feix class, agreement (17-cell 18 of 363, opposition 70 of 363, thumb 118 of 363), contact shares by class, variants |
| `gc5_posthoc.json` | Post-hoc angles per Feix class and class, opposition-angle sweep |
| `verify.json` | Rebuild check over all frames (aggregates) |

Per-trial outputs (`gc5_out.json`) and the data stay in scratch.

## Commands (this container, CPU)
```
S=<scratchpad>; E=$S/ext; G=$S/grasp; SC=docs/research/grasp-vision-2026-12-03/scripts
AUX=$G/mano/box/20261204-gcpP1mano2-717e879/wilor_haco/mano_aux.npz; LAB=$E/hogwork/data/labeling_data; OBJ=$E/hogwork/data/obj_scanned_models
# data: HOGraspNet repo (HEAD 2555f359) README: HOG_DIR=$E/hogwork python scripts/download_data.py --type 3 --subject small; unzip_data.py
$G/venv/bin/python -I $SC/gc5_hog.py verify $LAB $OBJ $E/mano_models/MANO_RIGHT.pkl $AUX $S/gc5/verify_all.json
$G/venv/bin/python -I $SC/gc5_hog.py run $LAB $OBJ $E/mano_models/MANO_RIGHT.pkl $AUX $S/gc5/gc5_out.json      # 11:48, 89 s
$G/venv/bin/python $SC/gc5_score.py $S/gc5/gc5_out.json $SC/../feix_taxonomy.csv $S/gc5/gc5_score.json
$G/venv/bin/python -I $SC/gc5_posthoc.py $LAB $OBJ $E/mano_models/MANO_RIGHT.pkl $AUX $SC/../feix_taxonomy.csv $S/gc5/gc5_posthoc.json
```
- Code: 8f68c4b5 (frozen); `gc5_posthoc.py` is added with this README.
