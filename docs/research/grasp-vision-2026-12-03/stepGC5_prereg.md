# GC5 pre-registration: the frozen Feix rules on HOGraspNet's annotated hands (option 2, H-GC5) (2026-12-08, 11:46 UTC)

**Owner (2026-12-08):** "1. Clone the below GitHub. https://github.com/UVR-WJCHO/HOGraspNet 2. Copy the below URL and
follow the remain instructions on Github." The data link is kept in the private store (`private/hograspnet_url.txt`),
not in git.

This fills in option 2 of `stepGC2_prereg.md` (frozen at f253d2ab), whose test is unchanged:
- `gc_classify.py`'s rules (frozen at cb6750ec), applied without change to the dataset's hand and object;
- contact by signed distance at 10 mm;
- **H-GC5:** κ(coarse class from the rules, coarse class of the dataset's Feix label via `feix_taxonomy.csv`) ≥ 0.40.

Frozen with `scripts/gc5_hog.py` and `scripts/gc5_score.py` before any rule output on HOGraspNet has been seen.
CPU in this container; $0.

## Data
- **HOGraspNet** (Cho et al., "Dense Hand-Object (HO) GraspNet with Full Grasping Taxonomy and Dynamics", ECCV 2024;
  arXiv 2409.04033, read today):
  - 99 subjects, 30 YCB-like objects, 28 of Feix's 33 classes;
  - MANO hands fitted to multi-view RGB-D (2-D joints, masks, depth); object 6-D pose from motion capture;
  - per-frame grasp labels and contact maps.
  - Terms: academic research only, no redistribution or modification. The data and per-trial outputs stay in scratch.
    Only aggregate scores go to git.
- **Subset:** the repo's `download_data.py --type 3 --subject small`, the labelled frames of the 5 subjects that the
  authors' "small" option selects (S43, S63, S83, S84, S93).
  - 182 sequences, 363 trials, 27 grasp classes, 30 objects.
  - By label: power 198 trials (99 sequences), precision 133 (67), intermediate 32 (16).
  - These label counts were read before the freeze; no rule output has been seen.

## Rebuild (checked before the freeze, no labels read; `gc5_hog.py verify`)
- **Hand:** the dataset's MANO parameters through a numpy copy of manopth's `ManoLayer`, with the settings of the
  dataset's own `scripts/visualization.py` (right hand, no PCA, flat hand mean, centred on the wrist, axis-angle).
  - Then `verts / mano_scale + mano_xyz_root`.
  - Check against the dataset's 21 world joints (`annotations[0].data`), 772 frames of 21 trials: median 0.0 mm,
    max 0.28 mm. The faces equal our MANO aux faces.
- **Object:**
  - `.obj` vertices × `_OBJECT_SCALE_FIXED`, then `object_mat` (rotation orthonormal to 1e-5; bottom row
    [0, 0, 0, 1]).
  - Units are centimetres. Extents: cracker box 16.1 × 22.3 × 6.2 cm, banana 19.0 cm, golf ball 4.4 cm, plate 26.0 cm.
  - Converted to metres so that the rules' 10 mm threshold and `hand_fit.ScanN`'s 2 mm surface sampling apply as in
    our pipeline.
- **Every hand is a right hand** (`mano_side`), so the rules get side 'r'.
- **Alignment check against the dataset's own contact map** (305 frames, 25 trials): the map is a smooth proximity
  score that falls with our signed distance.

  | Our signed distance | Median contact value |
  |---|---|
  | −5 to 0 mm | 0.996 |
  | 2–5 mm | 0.98 |
  | 5–10 mm | 0.93 |
  | 10–15 mm | 0.82 |
  | 15–20 mm | 0.67 |
  | 20–30 mm | 0.39 |
  | > 30 mm | 0 |

  - So hand and object are placed as the dataset placed them.
  - A map value of 0.9 corresponds to about 10 mm, so the contact-map variant below uses ≥ 0.9.
  - This threshold was chosen from this unlabelled calibration.
- **Hand–object distance:** 5th-percentile signed distance per frame, median 2.9 mm (5th percentile −7.4 mm). The
  hands touch, with some penetration.

## Units and frames
- **Unit:** a trial (`<sequence>/trial_k`).
  - Trials of one sequence share subject, object and grasp, so confidence intervals use a cluster bootstrap over
    sequences.
- **Frames:**
  - Every labelled frame of the trial, one annotation per frame number: the first existing camera among mas, sub1,
    sub2, sub3. The hand and object are in the world frame (the mas camera), so all cameras give the same pose.
  - Selected: frames where at least 3 hand vertices lie within the contact threshold of the object, the rules' own
    part-contact minimum.
  - A trial with no selected frame counts as 'other'.
- **Per trial:** `gc_classify.frame_label` on every selected frame, then the majority rule of `gc_classify.main`:
  - coarse class by majority, ties power > precision > intermediate > other;
  - cell by majority within that class;
  - thumb abducted share; part contact shares.
- **Label:** the class id in the sequence name (= `annotations[0].class_id`), mapped by `feix_taxonomy.csv`:
  `power_class` (coarse), `opposition`, `thumb`, `merged17_id`.
  - The label's coarse classes are power, precision and intermediate; the rules can also say 'other'.

## Hypotheses (`scripts/gc5_score.py`)
- **H-GC5 (primary, as frozen in GC2):** κ(rule coarse class at 10 mm, label coarse class) over the 363 trials ≥ 0.40.
  - 95 % CI: cluster bootstrap over sequences (2,000 resamples, seed 0). The verdict uses the point estimate.
  - **Not falsified:** the rules read grasp type from correct hands, so GC's failure lies in our fitted hands.
  - **Falsified:** the rules fail even on correct hands; Feix's factors cannot be read this way from contact plus
    normals.
- **H-GC5b (mechanism, new):** on correct hands, precision grasps do not touch with the proximal finger segments.
  - Statistic: over label-precision trials, the median of the mean of the index- and middle-proximal contact shares
    (10 mm). This is H-GC3's statistic; GC's fitted hands gave 0.93 on precision holds.
  - < 0.80 → not falsified: a correct hand separates precision from power by proximal contact, and our fit's near-total
    finger contact is a fit artifact.
  - ≥ 0.80 → falsified: proximal segments come within 10 mm even in true precision grasps, so the rules' proximal-contact
    test cannot work at this threshold on any hand.
- **Descriptive:**
  - power vs not κ (cluster CI);
  - confusion matrix;
  - the rules' coarse class per Feix class;
  - 17-cell agreement, opposition agreement and thumb agreement (thumb abducted share ≥ 0.5 vs the label's thumb);
  - median part contact shares by label class;
  - palm contact share AUROC, power vs not (GC's fitted hands: 0.604);
  - the 6 mm and 14 mm variants;
  - the contact-map variant: the dataset's map ≥ 0.9 as the contact set.

## Reference points (not tests)
- HOGraspNet's own learned classifier (a mesh autoencoder with per-vertex contact, trained on their S0 split) reaches
  0.88 accuracy on 28 classes. Grasp type is therefore learnable from hand plus contact on this data. H-GC5 asks
  whether the hand-written rules read it.
- **Majority baseline:** power, 198 of 363 trials = 0.545 accuracy, κ 0.
- **GC on our fitted hands:** κ 0.076 (H-GC1); power vs not 0.061.

## What would change what we do
- **H-GC5 not falsified:** the rules work, and the fitted hands are what failed. Next is the fit: H-GC7 (the starting
  pose from WiLoR), or a type-conditioned finger prior from the image type (option 3).
- **H-GC5 falsified, H-GC5b not falsified:** proximal contact does differ on true hands; the opposition logic (normals,
  110°, palm rule) is what fails. Look at the confusion by Feix class.
- **Both falsified:** contact at 10 mm does not carry type even on true hands. Type comes from images (H-GC6: κ 0.50),
  or from a classifier learned on HOGraspNet hands (as the authors'), as a new, separately pre-registered test.

## Disclosure (before freezing)
- Seen before the freeze:
  - the `verify` outputs above;
  - the contact-value calibration (`cmap_probe.py` in scratch: our distance vs the dataset's map, no labels);
  - label counts per class;
  - the paper's text on contact maps and classification.
- **Smoke tests:**
  - `gc5_hog.py run` on one sequence (2 trials), with its output not displayed; only the exit status and field names
    were checked;
  - `gc5_score.py` on a constant dummy (every trial 'power'): κ 0, as expected.
- **Analyst:** knows GC, GC2 and GL's results.
