# GC8 / GC9 results: a grasp-type finger prior, and a learned grasp-type classifier (2026-12-08)

Pre-registration: `stepGC8_prereg.md`, frozen at ca3b3d03; the scorer was added at 5fd01e91, before any arm P output
existed. CPU here, $0. Public episodes only; no ground truth of our episodes is read. HOGraspNet terms: everything
derived from it (feature cache, prior, models) stays in scratch, and only aggregates are here.

## Verdicts
| Hypothesis | Result | Threshold | Verdict |
|---|---|---|---|
| **H-GC8**: per-type finger prior (arm P) | proximal contact on GL-consensus precision holds **0.894** (B 0.928; n 19). No-harm: 2-D joint error **25.1 px vs 17.2** (1.46 × B); 3-D 32.3 vs 29.9 mm (1.08 ×); deep share 0.038 vs 0.042 | < 0.80 AND px ≤ 1.2 × B AND 3-D ≤ 1.2 × B AND deep ≤ B + 0.02 | **falsified** (on contact and on no-harm) |
| **H-GC9**: learned classifier, held-out HOGraspNet subjects | pose + contact, trial κ **0.89** [0.871, 0.909], accuracy 0.936 (2,830 trials, 19 subjects) | κ ≥ 0.40 | **not falsified** |
| **H-GC9b**: the same classifier on our fitted hands (GC2 arm B) vs GL consensus | κ4 **0.341** (41 consensus holds) | κ ≥ 0.40 | **falsified** |

## What it shows
- **A correct hand carries grasp type, and a learned model reads it.**
  - On subjects it never saw, the model reaches κ 0.89 (3 classes).
  - The pose-only model reaches 0.78; object identity alone gives 0.41 (post-hoc).
  - The hand-written rules gave 0.089 on the same kind of hands (GC5).
- **Our fitted hands do not carry it.**
  - On our hands the classifier calls 34 of 47 holds power (κ4 0.34). Pose-only does slightly better: κ4 0.37, power
    κ 0.52 vs GL.
  - That matches GC7: our fingers are closed like a wrap whatever the grasp. Grasp type stays from images (Gemini
    κ4 0.50).
- **The type prior opens the fingers but does not move the contact.**
  - On GL-consensus precision holds, curl fell from 116.6° to 83.2°; HOGraspNet precision trials sit at 64°. In cell
    12 (precision disk / sphere, 18 holds) it fell from 110° to 75°.
  - Proximal contact barely moved: 0.93 → 0.89 overall, 0.89 → 0.84 in cell 12. True precision grasps sit at 0.45.
  - Opening the fingers by 35° left the proximal segments on the surface.
- **The prior costs image agreement.** The 2-D joint error rose from 17.2 to 25.1 px. It is measured against
  MediaPipe's 2-D hand keypoints (`pipeline/hands_mp.py`), a detector independent of WiLoR. MediaPipe also guesses
  occluded fingers, so this is disagreement with a second estimate, not error against a true hand. The guard was
  pre-registered and the verdict stands.

## What changes (pre-registered branches)
- **H-GC8 falsified:** the frozen fit stays for where-to-press. P is not adopted.
- **Falsified on contact:** the pre-registered next step was a stronger prior that replaces the start anchor for the
  fingers. The post-hoc table below argues against it: opening the fingers by 35° left the proximal segments 1.6 mm from
  the surface, so a stronger finger prior alone is unlikely to help [H].
- **Falsified on no-harm:** the pre-registered next step is to apply the prior only to joints the image does not see,
  as Suzuki et al. do. It is still worth doing for the 2-D cost. The contact result says it will not, alone, fix where
  the hand presses.
- **H-GC9 not falsified, H-GC9b falsified:** a correct hand carries type and ours does not. Type stays from images.

## Post-hoc: where the proximal contact comes from (`gc8_posthoc_place.py`, after the verdicts; not pre-registered)
Medians per hold (ours, GL consensus) or per trial (HOGraspNet train subjects, every 5th trial):

| | curl (°) | palm to object (mm, clipped 30) | index/middle proximal to object (mm) | index/middle finger share within 10 mm |
|---|---|---|---|---|
| HOGraspNet precision (n 834) | 66.8 | **26.1** | **10.6** | 0.3 |
| HOGraspNet power (n 1072) | 74.0 | 10.0 | 4.6 | 0.4 |
| Ours, start S, precision (n 19) | 102.1 | 15.4 | 2.4 | 0.5 |
| Ours, fit B, precision | 116.6 | 14.2 | 1.0 | 0.6 |
| Ours, fit P, precision | 83.2 | 17.1 | 1.6 | 0.5 |
| Ours, fit P, power (n 16) | 106.4 | 7.8 | 1.1 | 0.5 |

- In true precision grasps the palm stays about 26 mm from the object and the proximal segments about 11 mm. Ours sit
  at 14–17 mm and 1–2 mm, already at the start (S). With the fingers opened (P), they stay 1.6 mm from the surface.
- **Hypothesis [H-GC10]:** the hand is placed too deep, and placement, not curl, holds the proximal segments on the
  surface.
  - Proposed mechanism: the placement step (`pressure_map.tfit`) translates the hand by up to 30 mm so that HACO's
    predicted contact vertices land on our surface. If HACO's contact mask covers the proximal segments and the palm,
    the hand is pulled in until they touch.
  - Falsifier 1: the share of HACO mask vertices on the proximal parts and the palm, on precision holds. A small share
    would falsify the mechanism.
  - Falsifier 2: re-placing with the fingertip vertices of the mask only (P's prior kept) should bring proximal contact
    on precision holds below 0.80, with no-harm. If it stays ≥ 0.80, placement is not the cause.
  - Not run. It needs a literature check on contact-driven placement first (HACO, ContactOpt, GraspTTA).
- The rules' κ on P's hands is 0.145 (B 0.076). The classifier on P's hands gives κ4 0.19–0.23, lower than on B. These
  are circular (P's fingers follow Gemini) and descriptive only.

## Tables
**Arm P vs B (all 47 holds unless noted)**
| | B | P |
|---|---|---|
| proximal contact, precision holds (n 19) | 0.928 | 0.894 |
| proximal contact, power holds (n 16) | 0.952 | 0.891 |
| palm contact, power / precision | 0.673 / 0.085 | 0.479 / 0.085 |
| curl precision / power (°) | 116.6 / 118.9 | 83.2 / 106.4 |
| median curl change P − B (°) | — | −18.6 |
| 2-D joint error (px) | 17.24 | 25.10 |
| 3-D joint error (mm) | 29.9 | 32.3 |
| vertices > 2 mm deep | 0.042 | 0.038 |
| LP feasible share at μ 1 | 1.0 (3,324 frames) | 1.0 (3,313) |
| palm load share, power holds | 0.029 | 0.023 |
| rules κ4 / power κ vs GL | 0.076 / 0.061 | 0.145 / 0.154 |

**Per prior cell (holds; median curl and proximal share, B → P)**
| cell | holds | curl (°) | proximal share |
|---|---|---|---|
| 12 (precision disk / sphere) | 18 | 110.2 → 75.1 | 0.89 → 0.84 |
| 3 (medium wrap) | 16 | 107.8 → 92.0 | 0.92 → 0.89 |
| 5 | 4 | 121.2 → 115.5 | 0.87 → 0.83 |
| 14 | 3 | 115.2 → 99.4 | 0.98 → 0.89 |
| 16 | 3 | 114.1 → 125.0 | 0.98 → 0.90 |
| 7 | 2 | 117.9 → 104.2 | 0.99 → 1.00 |
| 9 | 1 | 129.6 → 115.7 | 0.78 → 0.77 |

**GC9 classifier on our hands (κ4 vs GL consensus; power κ vs GL; power κ vs Gemini; predictions)**
| hands | pose + contact | pose only |
|---|---|---|
| B (fitted, frozen) | 0.341; 0.329; 0.282; power 34 / precision 9 / intermediate 4 | 0.365; 0.523; 0.471; 18 / 15 / 14 |
| S (start) | 0.296; 0.263; 0.101; 30 / 12 / 5 | 0.367; 0.466; 0.321; 24 / 14 / 9 |
| P (circular) | 0.187; 0.292; 0.290; 36 / 10 / 1 | 0.234; 0.225; 0.192; 32 / 12 / 3 |

**GC9 held-out (19 subjects, 2,830 trials, 1,366 sequences)**
| model | trial κ [95 % CI] | accuracy | frame κ | power-vs-not κ |
|---|---|---|---|---|
| pose + contact (48) | 0.890 [0.871, 0.909] | 0.936 | 0.827 | 0.895 |
| pose (28) | 0.782 [0.756, 0.809] | 0.873 | 0.665 | 0.777 |

## Run record
| Step | Command | Time (UTC) | Result |
|---|---|---|---|
| Features | `OMP_NUM_THREADS=1 python -I scripts/gc9_features.py $S/hogx/npz MANO_RIGHT.pkl $AUX $S/gc9/feat_all.npz` | 13:20–13:29 | 99 subjects, 6,687 sequences, 553,043 frames |
| Prior | `python -I scripts/gc8_prior.py $S/gc9/feat_all.npz feix_taxonomy.csv $G/gc2/gemini_p1.json results/gl-20261207/idmap.json $G/gc2/gc8_prior.json` | 13:29 | 80 train subjects, 419,876 frames; all 47 holds got a cell |
| Arm P | `G=$G bash scripts/gc2_run.sh P` | 13:29:52–14:07:02 | 16 splits, rc 0, commit a5570e94 |
| Rules on P (descriptive) | `gc_classify.py` → `$G/gc2/P/gc_out.json`; `gc_score.py` → `$G/gc2/P/gc_score.json` | 14:07 | |
| GC8 score | `python scripts/gc8_score.py $G/gc2 $AUX results/gl-20261207/idmap.json results/gl-20261207/gl_score.json $G/gc2/gemini_p1.json gc8_score.json` | 14:07 | |
| GC9 train | `OMP_NUM_THREADS=1 python -I scripts/gc9_classifier.py train $S/gc9/feat_all.npz feix_taxonomy.csv $S/gc9/models gc9_train.json` | 13:29–13:31 | |
| GC9 apply | `gc9_classifier.py apply $S/gc9/models $AUX idmap gl_score gemini_p1 OUT B=… S=…` and then `P=…` | 13:31, 14:07 | `gc9_apply.json` (both runs merged) |
| Post-hoc | `scripts/gc9_posthoc_objbase.py` (object baseline) and `scripts/gc8_posthoc_place.py` (placement table) | after the verdicts | |

- Machine: the cloud container's 4 CPUs. Cost: $0.
- Scratch outputs: hand dumps `$G/gc2/P/hand_{b,d}`, prior `$G/gc2/gc8_prior.json`, models `$S/gc9/models`. They stay in
  scratch (MANO- and HOGraspNet-derived).

## Caveats
- **Labels:** GL labels are model labels (consensus of two passes), not human labels. The 4 'other' holds count as
  misses for the classifier.
- **The prior's type comes from Gemini** (κ 0.50 vs GL). A wrong type sets a wrong prior. Per-cell changes are
  descriptive.
- **Reference differences:** HOGraspNet's distances are to its own object scans, ours to our library meshes; objects
  and subjects differ.
- **The held-out split is by subject, not by object.** The 30 objects are shared between train and test.
