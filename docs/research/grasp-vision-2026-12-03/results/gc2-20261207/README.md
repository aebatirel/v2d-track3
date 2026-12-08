# GC2: the fit's contact pull, rules on correct hands, and grasp type from images (2026-12-07)

- **Owner:** "You can do all 3" (after GC: refit without the uniform pull; the rules on correct hand poses; type from
  images with the fitted hand only for where).
- **Pre-registration:** `../../stepGC2_prereg.md`, frozen with the scripts at f253d2ab (18:24 UTC), before any run.
- **Data:** public episodes only; no ground truth.
- **Cost:**
  - CPU in this container: refits 18:24–20:43 UTC;
  - Gemini API: 95 calls, input 294,380 tokens, output 9,787 + thinking 135,885 → **≈ $2.3** at $2 / $12 per M (an
    estimate from list prices, not a bill).

## Verdicts
| Test | Measured | Verdict |
|---|---|---|
| H-GC3: with the pull off (arm F0), precision holds lose proximal-finger contact (< 0.80) | 0.83 (B: 0.93) | **falsified** |
| H-GC4: frozen classifier κ ≥ 0.40 under FR (fingertip + palm pull) | κ 0.076 (= B) | **falsified** |
| H-GC4 (secondary): the same under F0 (no pull) | κ 0.043 | **falsified** |
| No-harm FR vs B (2-D error, 3-D error, deep vertices) | 17.2 / 29.5 mm / 0.040 vs 17.2 / 29.9 mm / 0.042 | pass |
| No-harm F0 vs B | 16.9 / 33.7 mm / 0.027 | pass (3-D error +13 %) |
| H-GC6: Gemini pass 1 vs the GL consensus, coarse class κ ≥ 0.40 (41 holds) | κ **0.50** | **not falsified** |
| Option 2: the rules on correct hands (H-GC5) | not run | **BLOCKED** (below) |

## (1) The pull is not what makes every finger touch
Contact share of frames, median over GL-consensus holds (10 mm):

| Arm | Pull acts on | Precision holds: index / middle proximal | Power holds: palm | Precision holds: palm | Classifier κ (4 classes) |
|---|---|---|---|---|---|
| B | every vertex within 15 mm (frozen fit) | 0.97 / 0.92 | 0.67 | 0.09 | 0.076 |
| FR | fingertips + palm (485 of 778 vertices) | 0.97 / 0.89 | 0.65 | 0.08 | 0.076 |
| F0 | nothing | 0.89 / 0.83 | 0.67 | 0.14 | 0.043 |
| FC | from the image (Hands23): fingertips, or fingertips + palm | 0.96 / 0.91 | 0.63 | 0.06 | 0.076 |

- Restricting the pull changes almost nothing: FR and FC give the same coarse class as B on all 47 holds (same cell on
  45 and 46). F0 changes the class on 9 holds, without improving agreement.
- Switching the pull off lowers proximal contact by about 0.1 but leaves it at 0.83. Most of the finger-wide contact is
  already in the pose the fit starts from: WiLoR's finger articulation, placed on our surface by the translation fit.
  The pull is not the main cause.
- None of the refits is worse at fitting:
  - the 2-D joint error stays at about 17 px;
  - without the pull, penetration drops (vertices deeper than 2 mm: 4.2 → 2.7 %) and the 3-D joint error rises
    (29.9 → 33.7 mm);
  - the lifting LP stays feasible on 100 % of lifted frames in every arm.
- Naming: arm "F0" (no pull) is not `pressure_map.py`'s internal image-only fit, which is also called F0.
- Arm B reproduces GC exactly (`repro_B.json`: 0 mismatched fields; identical classifier output).

## (3) Grasp type from images works
- **Gemini** (`gemini-pro-latest`, served as gemini-3.1-pro-preview):
  - another model family than GL's labellers;
  - same frozen guide and sheets, one call per hold.
- **Agreement:**

  | Comparison | κ |
  |---|---|
  | Gemini vs GL consensus, coarse class | **0.50** |
  | Gemini vs GL consensus, power vs not | **0.75** |
  | Gemini pass 1 vs pass 2 | 0.73 |
  | Hands23 vs GL consensus, power vs not | 0.49 |
  | Gemini vs Hands23, power vs not | 0.34 |

  - Feix 17-cell agreement with GL: 21 of 32 holds where both GL passes agree.
  - Two model families looking at the same images agree well, so the labels are not one model's quirk. They are still
    model labels: their accuracy against human labels is unmeasured (owner spot check pending).
- **Disagreements:**
  - Gemini never says "other" in pass 1. The 4 holds both GL passes called non-prehensile or not visible, it calls
    precision.
  - 3 GL-precision holds are power for Gemini.
- **Types Gemini sees (pass 1, 47 holds):**

  | Feix type | Holds |
  |---|---|
  | #6 Prismatic 4 Finger | 16 |
  | #3 Medium Wrap | 10 |
  | #1 Large Diameter | 4 |
  | #5 Light Tool | 4 |
  | #14 Tripod | 3 |
  | #16 Lateral | 3 |
  | #10 Power Disk | 2 |
  | #12 Precision Disk | 2 |
  | #7 Prismatic 3 Finger | 2 |
  | #9 Palmar Pinch | 1 |

  Coarse: power 20, precision 24, intermediate 3.
- **Combined spec** (`gc2_score.json` `spec_v2`; type from Gemini and Hands23, where from the FC fit). By Gemini's type:

  | Gemini type | Holds | Palm touches (median share of frames) | Palm load share > 0 | Median palm load |
  |---|---|---|---|---|
  | Power | 20 | 0.51 | 14 of 20 | 0.024 |
  | Precision | 24 | 0.04 | 8 of 24 | — |

  - So the fitted hand's PALM agrees with the image type. The fingers cannot be told apart by contact, because they
    touch in every grasp.
  - The useful split: type and opposition from the image, and on the hand, trust the palm and fingertip locations but
    not proximal-finger contact.

## (2) Rules on correct hands: blocked
- **Update 2026-12-08:** run on HOGraspNet after the owner's data link (`../gc5-hog-20261208/README.md`): H-GC5
  falsified (κ 0.089); true precision grasps touch with the proximal segments in 0.45 of frames.
- **HOGraspNet:** needs the owner's access-form URL in the HF store (`private/hograspnet_url.txt`); not there yet.
- **YCB-Affordance** (Corona et al., CVPR 2020: hand-posed MANO grasps with Feix labels on the YCB models;
  research-only):
  - the per-video-frame zip on Google Drive (3.8 GB) holds only the transfers to YCB-Video frames. Its listing was
    read by HTTP range requests; nothing was downloaded;
  - the CAD-model grasps are in the authors' GitHub repo, and attaching that repo was denied in this session.
- The test is pre-registered (H-GC5 in the prereg) and runs unchanged once either source is available. MANO model
  files are in the HF store (`weights/`), so MANO parameters can be turned into vertices on CPU.

## Reading
- The fitted hand's finger contacts do not carry grasp type, with or without the pull, and with the pull region chosen
  from the image. The pull adds about 10 % proximal contact; the rest comes from the estimated pose.
- Grasp type is readable from images: Gemini and the GL labels agree at κ 0.50 (0.75 for power vs not), across two
  model families.
- Where to press: the palm-contact signal of the fit is consistent with the image type (0.51 vs 0.04). Fingertip
  contacts are present in every type, as expected.
- Open hypothesis H-GC7 (new, not tested):
  - Claim: WiLoR's finger articulation for these egocentric holds is closed (wrap-like) whatever the grasp, so the
    fitted pose starts with proximal contact.
  - Falsifier: dump the starting hand (placement B + translation fit, before the articulated fit) for the 47 holds. If
    precision holds there show proximal contact < 0.5, the fit's other terms (penetration push, smoothness) cause it,
    not WiLoR.
  - CPU, about 35 min.

## Files
| File | Contents |
|---|---|
| `gc2_score.json` | Verdicts, per arm (κ, confusion, contact shares by class, fit quality, LP, per hold), Gemini agreement, `spec_v2` |
| `gemini_p1.json`, `gemini_p2.json` | Gemini labels (GL format) and per-call token use |
| `gc_out_{B,F0,FR,FC}.json`, `gc_score_{arm}.json` | Frozen classifier and GC scorer per arm |
| `fc_map.json` | FC's per-hold pull region (from Hands23) |
| `repro_B.json` | Arm B vs GC |

Hand dumps (MANO-derived) stay in scratch.

## Commands (this container)
```
G=<scratchpad>/grasp; cd docs/research/grasp-vision-2026-12-03; AUX=$G/mano/box/20261204-gcpP1mano2-717e879/wilor_haco/mano_aux.npz
$G/venv/bin/python scripts/gc2_fc_map.py results/g-20261207/g2_type.json $G/gc2/fc_map.json
G=$G bash scripts/gc2_run.sh F0 FR B FC            # 18:23:59; stopped at the 2 h background limit with FC at 7 of 16
G=$G SPLITS="d:18 d:24 b:0 b:45 b:22 b:11 b:13 b:26 d:39" bash scripts/gc2_run.sh FC   # 20:24-20:43
$G/venv/bin/python scripts/gc2_gemini.py gl_label_guide.md $G/glab/label $G/gc2/gemini_p1.json --workers 3
$G/venv/bin/python scripts/gc2_gemini.py gl_label_guide.md $G/glab/label $G/gc2/gemini_p2.json --reverse --workers 3
for a in B F0 FR FC; do $G/venv/bin/python scripts/gc_classify.py $AUX results/gl-20261207/idmap.json $G/gc2/$a/hand_b \
  $G/gc2/$a/hand_d $G/gc2/$a/gc_out.json; $G/venv/bin/python scripts/gc_score.py $G/gc2/$a/gc_out.json \
  results/gl-20261207/gl_score.json feix_taxonomy.csv $G/gc2/$a/gc_score.json; done
$G/venv/bin/python scripts/gc2_score.py $G/gc2 results/gl-20261207/gl_score.json results/gl-20261207/idmap.json \
  results/g-20261207/g2_type.json $AUX feix_taxonomy.csv $G/gc2/gemini_p1.json $G/gc2/gemini_p2.json $G/gc2/gc2_score.json
```
- Code: f253d2ab (frozen). `gc2_run.sh` gained the SPLITS override at f47d7a3c; it changes nothing computed.
