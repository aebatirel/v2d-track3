# GC: Feix grasp types from OUR fitted hand poses, against the blinded model labels (2026-12-07)

- **Owner:** "based on the hand pose estimations we have can you tro to classify them:
  https://www.eng.yale.edu/grablab/pubs/Feix_THMS2016.pdf"
- **Pre-registration:** `../../stepGC_prereg.md`, frozen with `scripts/gc_classify.py` and `scripts/gc_score.py` at
  cb6750ec (12:37 UTC), before any comparison with labels.
- **Data:** public episodes only; no ground truth.
- **Cost:** $0 (CPU in this container; rerun 12:30–13:03 UTC).

## Verdicts
| Test (41 holds where both label passes agree) | Measured | Verdict |
|---|---|---|
| H-GC1: classifier coarse class (power / intermediate / precision / other) vs consensus, κ ≥ 0.40 | κ **0.076** (95 % CI −0.06 to 0.22), accuracy 37 % | **falsified** |
| H-GC2: power vs not power, κ ≥ 0.40 | κ **0.061** (95 % CI −0.19 to 0.31), accuracy 49 % | **falsified** |

**Reference points:**
| Source | κ |
|---|---|
| Majority class (precision) | 0 (accuracy 46 %) |
| Hands23 vs consensus, power vs not | 0.49 |
| Label pass 1 vs pass 2, coarse class (ceiling) | 0.80 |
| Classifier vs Hands23, power vs not | −0.20 |

The image-based sources agree with each other; the fitted hand agrees with neither. This is the same pattern as G2
and GL, where the pressure map's palm share failed.

## Which Feix types the fitted hands show
- **Coarse class:** power 31, other 14, precision 2. The labels say precision 19, power 16, intermediate 2, other 4,
  disagree 6.
- **17-cell prototype:**

  | Feix cell | Holds |
  |---|---|
  | #18 Extension Type / #26 Sphere 4 Finger (pad, power) | 19 |
  | no opposition found | 14 |
  | #31 Ring (pad, power, index only) | 5 |
  | #3 Medium Wrap cell (palm, abducted) | 5 |
  | #14 Tripod / #8 Prismatic 2 Finger | 2 |
  | #28 Sphere 3 Finger | 2 |

- **Against the labels:**
  - The labels' most common type, #6 Prismatic 4 Finger (cell 12), never comes out.
  - Cell agreement is 3 of 24 holds where both passes agree on the cell. The passes agree with each other on 32 of 40.
  - Opposition agrees on 19 of 39 holds; thumb abducted / adducted on 12 of 24.
- **By object** (consensus → classifier):
  - White pot: power → power 9 of 9, precision → power 5 of 6.
  - Pot lid: precision → power 2 of 2.
  - Boards: precision → power 4, → other 3, → precision 1.
  - Blue cup: power → other 3 of 3.
  - So the classifier finds the pot wraps, but calls nearly every precision hold power.
- **Contact threshold** (descriptive): at 6 mm κ 0.086 (power vs not 0.097); at 14 mm κ 0.043 (0.026). The failure
  does not depend on the threshold.

## Where it fails (post-hoc, labelled; `gc_posthoc.txt`, `scripts/gc_posthoc.py`)
- **The fitted hand touches the object with nearly everything, in both classes.** Median share of frames in which a
  part touches (10 mm):

  | Part | Power holds | Precision holds |
  |---|---|---|
  | Thumb | 0.97 | 1.00 |
  | Index | 1.00 | 1.00 |
  | Middle | 0.99 | 1.00 |
  | Index proximal segments | 0.97 | 0.97 |
  | Middle proximal segments | 0.96 | 0.92 |

  The fingers sit 2–3 mm inside OUR mesh (5th-percentile signed distance). In a real fingertip pinch the proximal
  segments do not touch, so "pad opposition with proximal contact" (power) fires on precision holds.
- **The palm is the one part that differs:** it touches in a median 0.67 of frames on power holds vs 0.09 on precision
  holds (5th-percentile distance 10 vs 20 mm). As a single score (palm presence) AUROC is 0.604 over 37 holds, weak.
  Palm opposition (palm plus ≥ 2 opposed digits) appears in only 16 % of power-hold frames. The palm is often near
  but its push direction is not opposed to the fingers.
- **Simpler rule variants**, on the same labels (post-hoc, not tests):
  - V1, pad opposition is always precision: κ 0.17 (power vs not 0.24).
  - V2, palm presence ≥ 0.5 → power: κ 0.10 (0.24).
  - Both are still far below Hands23 (0.49).
- **Likely mechanism (hypothesis H-GC3, untested):**
  - The hand fit's contact term (`hand_fit.py` `con`, `pull_mm` 15) pulls every vertex within 15 mm of the surface to
    within 2 mm, so any finger segment that comes near the object is made to touch it.
  - Contact then reflects closeness, not grasp type. The image keypoints barely constrain finger articulation in
    egocentric views (`hand_fit.py`: the stereo joints are MediaPipe's own shape and the 3-D term is weak).
  - **Falsifier:** refit the 47 holds with the pull off (or restricted to the fingertips). H-GC3 is falsified if
    precision holds still show proximal-segment contact in ≥ 80 % of frames (median), or if the frozen classifier
    stays below κ 0.20.
  - Before choosing any fix, check how published hand-object fits restrict their attraction terms. ObMan (Hasson et
    al. 2019) and ContactOpt (Grady et al. 2021) are recalled, not re-read today.
- **Separating the rules from the fit:**
  - HOGraspNet's true hands, with their Feix labels and contact maps (pending the owner's access form), test the
    frozen rules on correct poses.
  - If the rules work there, the fit is the problem; if not, the rules are.

## Checks
- **The rerun reproduces the records that G2 and GL read** (`repro.json`, `scripts/gc_repro.py`):
  - all 16 splits have identical holds (47 of 47) and per-frame records (3,597 frames), field by field;
  - the only differences are the ground-truth diagnostics the rerun leaves out by design (`--gt none`): `tracked`,
    path errors, `A_D`, `A_scan`, `within10_true`.
- **Volar sign of the palm normal:** on H13 (white pot, right hand) the contact centroid is on the volar side in 100 %
  of frames. Bone lengths are plausible (index proximal phalanx 33 mm).
- **Scorer bug, fixed after the first run:** the 6 / 14 mm sensitivity read the wrong level of the extra files (n 0).
  Fixed in `gc_score.py`, rerun; the verdicts are unchanged.
- **Thumb rule, changed before the freeze:** on one unlabelled smoke-test hold, the metacarpal-angle rule called a
  power wrap adducted. It was replaced by Feix's functional definition, as disclosed in the pre-registration.

## Files
| File | Contents |
|---|---|
| `gc_out_10mm.json` (primary), `gc_out_6mm.json`, `gc_out_14mm.json` | Per hold: coarse class, frame shares, opposition, Feix cell, thumb abducted share, VF2 median, thumb metacarpal angle (scalars only) |
| `gc_score.json` | Verdicts, confusion, cell, opposition and thumb agreement, per hold vs labels |
| `gc_posthoc.txt` | Post-hoc diagnostics |
| `repro.json` | Reproduction check |

The hand dumps (MANO-derived, 52 MB) stay in scratch, not in git.

## Commands (this container, CPU)
```
G=<scratchpad>/grasp; cd docs/research/grasp-vision-2026-12-03
bash $G/gc/run.sh   # 16 splits: pressure_map.py --gt none --no-anchor --hand_dump $G/gc/hand_{b,d} (see the script header)
D=$G/gspec/e2e_dl/runs/cpu-20261205-e2e-0a8c001
$G/venv/bin/python scripts/gc_repro.py $G/gc/repro.json $D/pm_ep40.json:$G/gc/pm_b40.json ... $G/pm/dev39.json:$G/gc/pm_d39.json
AUX=$G/mano/box/20261204-gcpP1mano2-717e879/wilor_haco/mano_aux.npz
for m in 10 6 14; do $G/venv/bin/python scripts/gc_classify.py $AUX results/gl-20261207/idmap.json $G/gc/hand_b \
  $G/gc/hand_d $G/gc/gc_out_${m}mm.json --contact_mm $m; done
$G/venv/bin/python scripts/gc_score.py $G/gc/gc_out_10mm.json results/gl-20261207/gl_score.json feix_taxonomy.csv \
  $G/gc/gc_score.json $G/gc/gc_out_6mm.json $G/gc/gc_out_14mm.json
$G/venv/bin/python scripts/gc_posthoc.py $AUX results/gl-20261207/idmap.json results/gl-20261207/gl_score.json \
  $G/gc/hand_b $G/gc/hand_d $G/gc/gc_posthoc.txt
```
- The run script: `run.sh` in scratch, its body recorded in the work log (2026-12-07 13:05 entry). Code at 41dc3dd6
  (`pressure_map.py`) and cb6750ec (classifier, scorer); the scorer fix and post-hoc are in the commit with this README.
