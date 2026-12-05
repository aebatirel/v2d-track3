# Literature review: hand–object contact from vision (2026-12-03)

Scope: per-vertex contact on the MANO hand (778 vertices) and the matching region on the object, from egocentric
RGB, optionally stereo depth, a known object mesh and a 6-DoF pose. Grasp-type classification and pressure/force
estimation are covered in the sibling reviews. Read-only desk research; nothing was run or rented.

**Labels.**
- **[L]** = full paper (arXiv HTML/ar5iv) or full README/project page opened.
- **[L-abs]** = only the abstract or record opened.
- **[L-2nd]** = only seen through a citing source or a search snippet.
- **[I]** = my inference. **[H]** = hypothesis, with the experiment that would falsify it. **[E]** = estimate.

All numbers are the authors' own and come from *their* datasets. None was measured on our episodes. Metric protocols
differ between papers: the same HACO checkpoint scores F1 0.657, 0.491 and 0.196 on similar data in three papers
(§5). Compare numbers only within one table.

---

## 1. Answer in one paragraph

The field moved in 2025–2026 from "fit a hand, then threshold its distance to the object" to **direct per-vertex
contact classifiers** built on hand-mesh backbones:
- HACO (NeurIPS 2025) uses a HaMeR ViT-H backbone. Code and checkpoints are released under CC BY-NC 4.0.
- Its successors are VACO (WiLoR backbone), Vid-HACO (8-frame video), EgoPHI (also object contact and force,
  given an object template), DenseHap and EgoHSI3R.

How well they work [L]:
- Held-out egocentric hand-vertex F1 is about **0.56–0.62** for single images (HOT3D) and **0.67** for video
  (HRDexDB). In-domain F1 is 0.66–0.86. Precision is the weak side.
- Geometric contact from an estimated hand is not usable as it stands: egocentric hand error *relative to the
  object* is **2–4 cm** (ARCTIC-ego MRRPE 23–37 mm, contact deviation 32–45 mm), 3–10× the 2–10 mm contact
  thresholds. This matches our MediaPipe finding.
- Contact-driven fitting to a known mesh helps: 15–25 % lower joint error, 2–15× more correct contact, less
  penetration (ContactOpt, CPF, S2Contact, TOCH, HOForce).

Recommendation: start from **HACO's released checkpoint**; fine-tune on egocentric contact data, first
**EPIC-Contact** (ECCV 2026; manual dense labels on pans, plates, mugs, saucepans, occluded regions included), then
HOT3D, ARCTIC-ego and H2O with labels computed from GT meshes. Get the object region and final hand placement by
**ContactOpt-style fitting** of MANO (WiLoR/HaMeR start, stereo-corrected translation) to our *own tracked* object
mesh and pose. Everything needs the non-commercial MANO licence, as do most weights and datasets.

---

## 2. Methods that predict contact

| Method (venue, id) | Input | Output | Best reported contact result (split) | Code / weights, licence | Label |
|---|---|---|---|---|---|
| **HACO** (NeurIPS 2025, 2505.11152) | single RGB hand crop. ViT-H initialised from HaMeR (other backbones released). Detector: WiLoR or MediaPipe in the demo | contact probability on 778 MANO vertices (right hand; the left is flipped); multi-level 336/84/21 | MOW: P 0.525, R 0.607, **F1 0.522** vs DECO 0.197 (body) / 0.395 (hand-retrained). RICH 0.781, Hi4D 0.565, HIC 0.263. DexYCB grasp optimisation F1 0.666 vs DeepContact 0.612. Trained on 14 datasets, ~655 K images, labels at **10 mm** | code + train + image/video demo (temporal smoothing); checkpoints on HF (`dqj5182/haco-checkpoints`). **CC BY-NC 4.0** | [L] |
| **VACO** (arXiv 2611.17755, Nov 2026) | single RGB. ViT-H from the **WiLoR** checkpoint; each MANO vertex samples features at its projected location | 778-vertex contact | F1: DexYCB 0.693 (HACO 0.657), Hi4D 0.860 (0.653), RICH 0.840, **HOT3D held-out ego 0.615 (HACO 0.560)**, HOCap held-out 0.488 (0.461). Inference threshold 0.52. 768 GPU-h (8×4090) | no code statement | [L] |
| **Vid-HACO** (in CARD, arXiv 2610.36539) | 8-frame clip, HaWoR crops, V-JEPA 2.1 ViT-L + DPT, 411 M parameters | 778-vertex contact + frame-level contact flag | 12-dataset validation: vertex F1 84.3 (HACO 57.1). **Held-out ego HRDexDB: F1 67.2 (P 67.9, R 66.5), frame F1 95.3** (HACO 63.3 / 76.3). 1.55 M frames, 71 % HOT3D + ARCTIC | no release statement | [L] |
| **EgoPHI** (ECCV 2026, 2608.13014) | single ego RGB + **object template mesh** + hand pose (HaMeR at test). Object pose is *estimated* by an iterative module | per-vertex contact and force on both hands **and the object** | ARCTIC s05: hand F1 0.190 (HACO 0.196), **object F1 0.060**, object IoU 0.032. H2O ego: hand F1 0.097, object F1 0.037. Trained on ARCTIC only. HaMeR poses lowered hand F1 0.190→0.128 | code, weights (Google Drive), force data on HF. **MIT**. Depends on HACO_RELEASE | [L] |
| DenseHap (arXiv 2610.26583) | single RGB | contact + distance field + pressure | +8.5 pp F1 on unseen datasets, +3 pp in-distribution, vs prior SOTA | "upon acceptance" | [L-abs] |
| EgoHSI3R (arXiv 2610.40832) | online ego video | world-space MANO + per-vertex contact | ARCTIC F1 44.3 vs HACO 48.9; DexYCB 48.2 vs 49.1. Higher precision, lower recall. Labels 1 cm | "preparing" | [L] |
| ContactPrompt (arXiv 2605.05886) | RGB + MLLM, training-free | dense hand contact | "comparable to" HACO; no numbers in the abstract | project page only | [L-abs] |
| **ContactOpt** (CVPR 2021, 2104.07267) | MANO hand (from an image estimator) + object mesh | DeepContact predicts contact on both meshes, then the hand pose is optimised | HO-3D, image estimates: MPJPE 57.7→**48.1 mm**, coverage 4.4→14.7 %, intersection 15.3→6.0 cm³; human raters prefer it ~6:1. ContactPose: contact P 64.6→75.9 %, R 34.0→50.0 %. Contact = ±2 mm; 2 mm penetration allowed; 62 ms/grasp (batched) | code; **MIT** (weights not confirmed in the README) | [L] |
| CPF (ICCV 2021 / TPAMI 2024, 2012.00924) | RGB + **known object model** | 17-region palm anchors ↔ object vertices as springs (20 mm), then grasp-energy optimisation | HO3D v1+: penetration 18.6→11.4 mm, hand MPVPE 24.8→24.0 mm | code + PiCR training; licence not stated | [L] |
| S2Contact (ECCV 2022, 2208.00874) | hand + object point clouds from image estimates | contact maps on both | HO-3D: joint error 11.1 → 9.7 (ContactOpt) → **8.7 mm**, coverage 19.2 % | project page only | [L] |
| TOCH (ECCV 2022, 2205.07982) | noisy hand *sequence* + known object mesh | refined motion via object-centric correspondence | GRAB with both noises: C-IoU 1.8→26.6 %, MPJPE 17.3→10.3 mm. HO-3D PA-MPJPE 9.32 (ContactOpt 9.47). ±2 mm | code via project page; licence not stated | [L] |
| **HOForce** (arXiv 2611.23871) | single-view **RGB-D** video + metric meshes (pose from FoundationPose) + mass/friction | finger–surface contacts + forces (MuJoCo) | DexYCB: MPJPE 27.5→20.9 mm with joint optimisation; penetration 1.94 vs 9.40 (HOTrack). No contact P/R. WiLoR wrist depth corrected from depth in the hand mask | HF Space only | [L] |
| HOPformer + EPIC-Contact (ECCV 2026, 2606.30598) | single RGB; object mesh retrieved by category | bimanual hand + object pose | EPIC-Contact: CDev **20.7 mm** (JointTransformer 30.1), SR@0.05 29.8. ARCTIC CDev 31.9 mm | code + checkpoints (GitHub/HF); licence not stated | [L] page, [L-abs] paper |
| ARCTIC InterField (CVPR 2023, 2204.13662) | RGB (ego or allo) | per-vertex hand↔object distance (≤10 cm) | ego test: 8.0 / 9.1 mm mean distance error (LSTM) | baseline code; non-commercial | [L] |
| DECO (ICCV 2023, 2309.15273) | RGB | SMPL body-vertex contact | on hand benchmarks (VACO table): DexYCB F1 0.199, HOT3D 0.205 | weights (DAMON needs registration); MPI licence | [L] README, [L-abs] |
| 100DOH detector (CVPR 2020) | RGB | hand box, side, **contact state** (none/self/other/portable/stationary) | H+State AP 75.0 on ego test (100K+ego model) | weights; **MIT** | [L] README |
| ContactHands (NeurIPS 2020) | RGB | hand box + self/person/object contact | no AP in README; dataset "will be out soon" | weights; MIT | [L] README |
| HiCE / TouchMoment (CVPR-F 2026, 2604.12343) | ego video | contact-onset frame | +16.91 % AP (±2 frames); 4,021 videos | none | [L-abs] |

**Not contact predictors.** gSDF (CVPR 2023), HOISDF (CVPR 2024), HORT (ICCV 2025), EasyHOI (CVPR 2025), MCC-HO
(3DV 2026), G-HOP (CVPR 2024) and HOLD reconstruct an *unknown* object [L-abs], as does FollowMyHold [L-2nd]. They
matter only without a mesh. ContactGen (ICCV 2023) synthesises grasps from the object alone, with no images [L-abs].
MOHO was not opened. HACO used its contact output to refine EasyHOI on MOW; the gain was marginal (PVE 21.25→21.09
mm) [L].

---

## 3. Hand-mesh recovery (geometry for contact)

PA (Procrustes-aligned) errors of 5–8 mm hide what contact needs: scale, rotation and, above all, translation
relative to the object. The useful rows are the non-aligned ones.

| Model | Accuracy (mm unless noted) | Egocentric / occlusion evidence | Weights, licence | Label |
|---|---|---|---|---|
| **HaMeR** (CVPR 2024, 2312.05251) | HO3Dv2 PA-MPJPE 7.7, PA-MPVPE 7.9, F@5 0.635. HOT3D world frame (HaMeR+SLAM): PA 9.39, W-MPJPE 156 | Ego4D PCK@0.05: **occluded 23.0 vs visible 52.0**. VISOR 25.9 vs 56.6. Training on HInt raises Ego4D occluded to 33.1 | download script. Code **MIT**. MANO required | [L] |
| **WiLoR** (CVPR 2025, 2409.12259) | HO3Dv2 PA 7.5 / 7.7, F@5 0.646. FreiHAND 5.5. DexYCB PA 5.01, heavy occlusion 5.68 (HaWoR table). Detector 138 fps (4090) | HOT3D is in its training mix. Occlusion robustness shown only qualitatively | HF. **CC-BY-NC-ND** + MANO + Ultralytics licences | [L] |
| **HaWoR** (CVPR 2025, 2501.02973) | DexYCB PA 4.76 (heavy occlusion 5.07). HOT3D: PA 4.79, **W-MPJPE 33.2**, WA 11.3. ~40 ms/frame | built for egocentric video. Infiller for out-of-view hands (W-MPJPE 66 vs 75 for linear interpolation) | HF. **CC-BY-NC-ND** + MANO. Needs DROID-SLAM and Metric3D | [L] |
| Hamba (NeurIPS 2024, 2407.09646) | FreiHAND PA-MPVPE 5.3. HO3Dv3 PA 6.9 (with extra data; HandOS table) | none reported | code on GitHub; weights and licence not stated on the page | [L-abs], [L] HandOS |
| Dyn-HaMR (CVPR 2025, 2412.12861) | 4D global hands from a moving camera; no numbers opened | HOI4D, H2O, FPHA | code at ZhengdiYu/Dyn-HaMR (dyn-hamr/dyn-hamr gave 404). Licence not stated | [L-abs] |
| HandOS (2412.01537) | DexYCB PA 5.2. HO3Dv3 8.4 (6.8 with extra data) | — | project page | [L] |
| GeoHand (2605.17354) | adds a MoGe2 geometry prior; claims SOTA on DexYCB/HO3Dv3, biggest gain under occlusion. FreiHAND 5.1 | — | no code | [L-abs], [L-2nd] |
| DewHand (2610.29936) | world space, rigid-aligned: HOT3D **28.4**, ARCTIC 36.2 (StableHand 32.9 / 76.2) | egocentric, metric scale | no code | [L-abs] |
| EgoHSI3R (2610.40832) | camera-space MPJPE-p: ARCTIC 19.7, HOT3D 23.4 | online egocentric | preparing | [L] |
| ARCTIC-ego challenge winners (HANDS23, 2403.16428) | **MPJPE 16.3. MRRPE (hand relative to object) 23–27. CDev 32.6** | errors from occlusion by the object, close bimanual contact, and fisheye distortion at image edges (+22 % MPJPE). Missed *thumb* in the failure figures | — | [L] |
| UmeTrack on HOT3D (2411.19167) | MKPE 15.4 with one view → **10.9 with two views** (Quest 3) | stereo/multi-view gives ~30 % lower error | — | [L] |
| HOPformer (2606.30598) | EPIC-Contact MPJPE 19.9, CDev 20.7 | in-the-wild egocentric kitchens | released | [L] |

**MANO licence** (mano.is.tue.mpg.de) [L]:
- Free for non-commercial research, education and art only. Derivatives are allowed, but they may not be made
  available to third parties without written permission.
- Training models for commercial purposes is barred. Commercial licences: ps-license@tue.mpg.de.
- Every MANO-based model inherits this.

**CC-BY-NC-ND weights** (WiLoR, HaWoR) [I]:
- ND forbids sharing *adapted* material. Fine-tuning them internally is a grey zone; publishing a fine-tuned WiLoR or
  HaWoR is not allowed without permission.
- HaMeR's code is MIT, which makes it the cleaner base. HACO starts from HaMeR.

---

## 4. Datasets with contact labels, or ground-truth meshes to compute them

| Dataset | Size | Egocentric? | Contact labels / derivation | Licence | Access, download size | Label |
|---|---|---|---|---|---|---|
| **EPIC-Contact** (ECCV 2026) | 2.3 K clips, 62.3 K frames; 9 classes: pan, plate, bowl, bottle, glass, mug, cup, can, saucepan | **yes, in-the-wild kitchens** (EPIC-Kitchens) | **Manual** painting on a 3,106-vertex subdivided MANO (778↔3106 map), **occluded regions included**; transferred to the object by contact axes. κ 0.61 (hand), 0.62 (object). Posed meshes from a fit (EC-fit) | **CC BY-NC 4.0** + MANO | HF `Sid2697/epic-contact` (no gate seen), ~14.5 GB; frames 7.9 GB on OneDrive; full ~22 GB | [L] |
| **HOT3D** (Meta) | 833 min, 1.5 M multi-view frames (3.7 M images), 19 subjects, 33 rigid objects | **yes**: Aria (RGB + 2 mono) and Quest 3 (2 mono) | none; compute from GT. Mocap with 3 mm markers; UmeTrack + MANO. "In-hand" = within 1 cm. ~1.16 M frames fully annotated | HOT3D licence agreement; code Apache 2.0 | email sign-up at projectaria.com (links expire after 14 days); Clips on HF `bop-benchmark/hot3d`. Size not stated | [L] |
| **ARCTIC** | 2.1 M images, 339 sequences, 10 subjects, 11 articulated objects | **1 ego** + 8 allocentric | proximity **3 mm**, GRAB-style handling of thin structures | non-commercial | registration at arctic.is.tue.mpg.de. Size not stated | [L] |
| **H2O** | 571,645 RGB-D frames, 4 subjects, 8 objects | **1 head-mounted** + 4 static Azure Kinect | none; MANO + 6-DoF GT. **GT error ~1 cm** (0.82 / 0.93 / 1.10 cm) | not verified | h2odataset.ethz.ch | [L] |
| HOI4D | 2.4 M RGB-D frames, 4,000+ sequences, 800 instances, 16 categories (4 participants per arXiv, 9 per website) | yes (mount not stated) | none; HACO computes them at 10 mm | CC BY-NC 4.0 | OneDrive/Baidu | [L] |
| HO-Cap | 656 K RGB-D frames, 64 sequences, 9 subjects, 64 objects | HoloLens ego + 8 RealSense | none; MANO + 6-DoF; reprojection error < 5 px | **CC BY 4.0** (site) | Box, ~102 GB | [L] |
| TACO | 2.5 K sequences, 5.2 M frames, 196 object models (tools) | **1 helmet L515** + 12 allocentric | none (contact-aware fitting). Object mocap; hands triangulated | not stated | OneDrive/Dropbox | [L] |
| DexYCB | 582 K RGB-D frames, 1,000 sequences, 10 subjects, 20 YCB objects | no (8 static D415) | none; HACO/VACO use 10 mm | CC BY-NC 4.0 | Google Drive, **119 GB** | [L] |
| HO-3D v3 / H2O-3D | 103,462 / 76,340 images | no | none; HOnnotate fits; GT released Nov 2024 | academic only, no redistribution | OneDrive; CodaLab | [L] |
| ContactPose | 2,306 grasps, 50 participants, 25 objects, 2.9 M RGB-D images | no | **thermal** on the object (threshold 0.4; 95.4 % agreement with a pressure sensor); MANO fit joint error 7.65 mm; contact points 4.17 mm from the nearest hand point | code + data MIT (object models individually licensed) | IEEE DataPort; sample on Google Drive | [L] |
| ContactDB | 3,750 contact maps, 50 objects, 375 K RGB-D+thermal frames | no | thermal, **object only**, no hand pose | not stated | GitHub utilities | [L] |
| GRAB | 1,334 sequences, 1.62 M mocap frames, 10 subjects, 51 objects | **no images** | proximity **4.5 mm** + intersection rings, so thin objects get only the outer face. Per-finger contact rate in "use": thumb 100 %, index 96 %, middle 92 %, ring 79 %, pinky 39 %, palm 24 % | non-commercial | grab.is.tue.mpg.de registration | [L] |
| HOGraspNet | 1.49 M RGB-D frames, 99 subjects, 30 objects, full grasp taxonomy | one fixed camera at eye height; 4 Azure Kinect | contact maps from fitted meshes (threshold not stated) | academic only | **form**; raw data lost | [L] |
| OakInk / OakInk2 | OakInk-Image 230 K images, 4 third-person views. OakInk2: multi-view, 2.13 TB | OakInk no; OakInk2 not verified | none (MANO / SMPL-X + object poses) | OakInk repo MIT; OakInk2 HF card CC-BY-SA-4.0 | HF | [L] |
| GigaHands | 183 M frames, 34 h, 56 subjects, 417 objects, 51 views, markerless | not stated | none | not stated | annotations "to be released soon" | [L] |
| HRDexDB | human + robot grasps, 100 objects; 2 **ego stereo helmet** cameras + 21 exocentric | yes | used by Vid-HACO as held-out ego contact test | — | release announced | [L-2nd] |

HACO's 14-dataset label recipe is public in the paper [L]:
- 10 mm Trimesh proximity on ObMan, DexYCB, HO3D, H2O3D, ARCTIC, HOI4D and H2O;
- 35 mm on MOW; 5 mm for hand–hand;
- native labels for RICH, Decaf and Hi4D.

---

## 5. Achievable accuracy and what limits it

**Dense hand-vertex contact, image or video** [L]:
- In-domain F1 is 0.65–0.86: DexYCB 0.66–0.69; RICH and Hi4D 0.78–0.86.
- On held-out egocentric data F1 is lower: HOT3D 0.56 (HACO) and 0.62 (VACO); HRDexDB 0.63 (HACO) and 0.67
  (Vid-HACO); HOCap 0.46–0.49.
- In the wild (MOW) F1 is 0.52.
- Frame-level "is the hand touching anything" is much easier: frame F1 95.3 for Vid-HACO; 100DOH contact-state AP 75.0
  on egocentric frames.

**Protocol sensitivity** [L]: HACO scores F1 0.657 (VACO: per image, contact hands only), 0.49 (EgoHSI3R: undefined
frames set to zero) and 0.196 with P 0.12 / R 0.89 (EgoPHI, mesh-level, ARCTIC s05). HACO's own protocol skips
no-contact hands, which it notes hides false positives. [I] We must score every candidate with one fixed protocol.

**Precision is the bottleneck** [L]:
- HACO-family models over-spread contact (recall 0.7–0.9, precision 0.12–0.6).
- VACO's analysis: palmar and dorsal vertices project to the same pixel, so image-plane features cannot separate them
  without depth or normal cues.
- [I] Our stereo depth and the known object surface are exactly the missing cue.

**Hand-pose error versus contact thresholds** [L]:

| Quantity | Typical size |
|---|---|
| Label thresholds | ContactOpt/TOCH ±2 mm; ARCTIC 3 mm; GRAB 4.5 mm; HACO/VACO/Vid-HACO 10 mm; CPF 20 mm |
| Monocular egocentric errors: ARCTIC-ego MPJPE | 16 mm |
| Monocular egocentric errors: hand-to-object root error | 23–37 mm |
| Monocular egocentric errors: contact deviation | 32–45 mm |
| Monocular egocentric errors: HOT3D world W-MPJPE (best) | 28–33 mm |
| Monocular egocentric errors: EPIC-Contact CDev (best) | 20.7 mm |

- Thresholding the distance from an estimated hand to the object therefore has an error 3–10× larger than the
  quantity it measures. This matches our 1–2 cm MediaPipe finding and explains the missed thumb contacts.
- Direct classifiers sidestep this partly, because they predict *which* vertices touch from appearance, not from
  metric distance. EgoPHI still lost a third of its hand F1 when GT hand poses were replaced by HaMeR poses
  (0.190→0.128).

**Ground truth is itself only ~5–10 mm good** [L]:
- H2O GT error is ~1 cm. ContactPose MANO fits have 7.65 mm joint error.
- HOT3D marks lower-quality frames (only ~1.16 M of 1.5 M fully annotated).
- [I] The 10 mm label threshold is a pragmatic match to label noise, and F1 above ~0.8 on ±2 mm contact is not a
  realistic target.

**Occlusion and the thumb** [L]: HaMeR's egocentric occluded-joint PCK@0.05 is less than half the visible value
(23.0 vs 52.0, Ego4D). HANDS23 failures show missed thumbs, and ARCTIC contact deviation is worse egocentric than
allocentric. Only EPIC-Contact labels contact *hidden* from the egocentric camera. GRAB prior: the thumb touches in
100 % of "use" grasps.

**Thin objects** [L]:
- GRAB labels only the outer face of thin structures (intersection rings).
- HOForce adds a bone-axis contact-side rule for thin walls.
- [I] At a 10 mm label threshold an 8 mm board puts vertices on both faces in "contact"; the face must be chosen
  from the object normal versus the finger's palmar direction.

**Known mesh + pose refinement** [L]:
- Gains are in §2: ContactOpt MPJPE −17 % and coverage ×3.3; S2Contact 11.1→8.7 mm; TOCH contact IoU 1.8→26.6 %;
  HOForce 27.5→20.9 mm; CPF penetration 18.6→11.4 mm.
- Refinement can raise pose error while improving contact (TOCH rotation-noise rows; CPF on FHB).
- EgoPHI's residual error comes mainly from egocentric *object* pose under occlusion.
- [I] Eval-episode object poses are our own estimates (2–3 cm reference errors reported earlier in STATUS), so their
  error enters the contact directly.

**Depth / stereo** [L]: a second view cut HOT3D keypoint error 15.4→10.9 mm. HOForce corrects WiLoR's wrist depth
from depth inside the hand mask. GeoHand reports its largest gains under hand–object occlusion.

---

## 6. Recommendation

**Pipeline** [I]. Each stage is falsifiable on public data (or on external datasets, since our public episodes have
no hand ground truth).

1. **Hand geometry.**
   - Use WiLoR (detector + mesh) per frame on the colour camera, or HaWoR for temporally coherent egocentric video.
   - Correct wrist translation with stereo depth inside the hand mask (HOForce recipe), or triangulate 2D keypoints
     across the stereo pair (HOT3D shows ~30 % gain from a second view).
   - Keep MediaPipe only as a detector fallback.
2. **Hand-vertex contact.**
   - Run **HACO** (HaMeR-ViT-H checkpoint, released) zero-shot first. Then fine-tune it with a frame-level contact
     head (Vid-HACO's design) and, optionally, a short temporal window.
   - Fine-tuning data, in priority order:
     - **EPIC-Contact** (kitchen pans, plates, mugs; manual, occlusion-aware labels);
     - **HOT3D** (Aria ego; labels computed at 10 mm and 5 mm from GT);
     - ARCTIC-ego and H2O-ego;
     - HOI4D and DexYCB for volume.
   - VACO's vertex-aligned sampling is the most promising architectural change, but no code is released. Treat it
     as a later ablation.
3. **Object side and final hand placement.**
   - Use our *own tracked* mesh and pose. In eval episodes nothing may come from the GT `pose` field (CLAUDE.md).
   - Run ContactOpt-style fitting:
     - optimise MANO pose and translation, starting from step 1;
     - targets: predicted-contact vertices within ±2 mm of the surface, with up to 2 mm penetration tolerated;
     - non-contact vertices stay off the surface;
     - penetration penalty;
     - a weak prior from the image keypoints and stereo depth.
   - The object contact region = object vertices within 2–5 mm of the fitted contact vertices.
   - On thin parts (boards, the dust-pan ring) keep only faces whose normal opposes the finger pad.
   - ContactOpt's code is MIT and already works on MANO + mesh pairs.
   - EgoPHI (MIT) is the only released model that takes an object template and outputs object contact. Its object
     F1 is low (0.06), and it estimates object pose rather than taking it as input, so use it only as a baseline.
4. **Grasp priors** for occluded thumbs: when the tracked object is lifted, require thumb–finger opposition (GRAB:
   thumb contact in 100 % of use grasps).

**Hypotheses and the experiments that would falsify them** [H]:
- **H1.** HACO zero-shot hand-vertex F1 is at least 0.5 on HOT3D Aria test clips (10 mm labels from GT, our
  protocol, CPU-scored). Falsified if it is below 0.4. If so, fine-tuning on egocentric data comes first.
- **H2.** Adding stereo-depth translation correction cuts hand-to-object root error by at least 30 %. Test on HOT3D
  Quest-3 stereo, or on our public episodes against the tracked object using contact-frame consistency. Falsified if
  the gain is under 10 %.
- **H3.** Contact-driven fitting to the known mesh raises *thumb-region* recall by at least 15 points over
  distance-thresholding the initial fit, on HOT3D and EPIC-Contact. Falsified if the gain is under 5 points.
- **H4.** Fine-tuning on EPIC-Contact + HOT3D improves held-out HOT3D F1 by at least 5 points over released HACO.
  Falsified otherwise. Train on HOT3D training subjects only.

**Cost scale** [E]: VACO trained on 626 K frames for 768 GPU-hours on RTX 4090s [L]. A HACO fine-tune on ~100–200 K
egocentric frames should need a few tens of GPU-hours. Not priced here.

**Licences and access steps for the owner.** All of these are non-commercial unless noted. Confirm that the V2D
challenge rules allow non-commercial research weights and data in a submission.

| Item | Licence | Access step |
|---|---|---|
| **MANO** | non-commercial | register at mano.is.tue.mpg.de and accept the licence (required by everything) |
| HACO checkpoints | CC BY-NC 4.0 | open on HF |
| HaMeR | code MIT | weights by script |
| WiLoR / HaWoR | CC-BY-NC-ND (no redistribution of fine-tuned versions) | open on HF |
| EPIC-Contact | CC BY-NC 4.0 + MANO (+ EPIC-Kitchens terms; not verified) | HF + OneDrive, ~22 GB |
| HOT3D | HOT3D licence agreement | email sign-up at projectaria.com (download links expire after 14 days) |
| ARCTIC | non-commercial | account at arctic.is.tue.mpg.de |
| GRAB | non-commercial | account at grab.is.tue.mpg.de |
| DexYCB | CC BY-NC | open, 119 GB |
| HOI4D | CC BY-NC | open |
| HO-Cap | CC BY 4.0 | open, ~102 GB |
| HOGraspNet | academic only | request form |
| ContactPose | MIT | IEEE DataPort account |

---

## 7. Sources

**Opened (URL as fetched)**

Contact methods:
- HACO: https://arxiv.org/html/2505.11152v2 (both parts) [L]; README https://github.com/dqj5182/HACO_RELEASE [L]
- VACO: https://arxiv.org/abs/2611.17755, https://arxiv.org/html/2611.17755 [L]
- CARD / Vid-HACO: https://arxiv.org/abs/2610.36539, https://arxiv.org/html/2610.36539 [L, first 100 K characters]
- EgoPHI: https://arxiv.org/abs/2608.13014, https://arxiv.org/html/2608.13014 [L]; https://github.com/eth-siplab/EgoPHI [L]
- DenseHap: https://arxiv.org/abs/2610.26583 [L-abs]
- EgoHSI3R: https://arxiv.org/abs/2610.40832, https://arxiv.org/html/2610.40832 [L]
- ContactPrompt: https://arxiv.org/abs/2605.05886 [L-abs]
- ContactOpt: https://arxiv.org/abs/2104.07267, https://ar5iv.labs.arxiv.org/html/2104.07267, https://github.com/facebookresearch/ContactOpt [L]
- CPF: https://ar5iv.labs.arxiv.org/html/2012.00924, https://github.com/lixiny/CPF [L]
- S2Contact: https://arxiv.org/abs/2208.00874, https://ar5iv.labs.arxiv.org/html/2208.00874 [L]
- TOCH: https://arxiv.org/abs/2205.07982, https://ar5iv.labs.arxiv.org/html/2205.07982 [L]
- HOForce: https://arxiv.org/html/2611.23871 [L, first 100 K characters]
- EPIC-Contact / HOPformer: https://arxiv.org/abs/2606.30598 [L-abs]; https://sid2697.github.io/epic-contact [L]; https://huggingface.co/datasets/Sid2697/epic-contact [L]
- DECO: https://github.com/sha2nkt/deco [L]; https://arxiv.org/abs/2309.15273 [L-abs]
- 100DOH: https://github.com/ddshan/hand_object_detector [L]
- ContactHands: https://github.com/cvlab-stonybrook/ContactHands [L]
- TouchMoment: https://arxiv.org/abs/2604.12343 [L-abs]

Reconstruction methods and tactile datasets, abstracts only [L-abs]:
- gSDF https://arxiv.org/abs/2304.11970; HOISDF https://arxiv.org/abs/2402.17062; HORT https://arxiv.org/abs/2503.21313
- EasyHOI https://arxiv.org/abs/2411.14280; MCC-HO https://arxiv.org/abs/2404.06507; HOLD https://arxiv.org/abs/2311.18448
- ContactGen https://arxiv.org/abs/2310.03740; G-HOP https://arxiv.org/abs/2404.12383
- HT-Bench https://arxiv.org/abs/2606.19161; EgoTac https://arxiv.org/abs/2608.15060

Hand mesh:
- HaMeR: https://arxiv.org/html/2312.05251, https://github.com/geopavlakos/hamer [L]
- WiLoR: https://arxiv.org/html/2409.12259, https://github.com/rolpotamias/WiLoR [L]
- HaWoR: https://arxiv.org/html/2501.02973, https://github.com/ThunderVVV/HaWoR [L]
- Hamba: https://arxiv.org/abs/2407.09646, https://humansensinglab.github.io/Hamba/ [L-abs]
- Dyn-HaMR: https://arxiv.org/abs/2412.12861, https://dyn-hamr.github.io/ [L-abs]
- HandOS: https://arxiv.org/html/2412.01537v2 [L]
- GeoHand: https://arxiv.org/abs/2605.17354 [L-abs]
- DewHand: https://arxiv.org/abs/2610.29936 [L-abs]
- JoHan: https://arxiv.org/abs/2610.10512 [L-abs]
- HANDS23 benchmark: https://arxiv.org/html/2403.16428v2 [L]
- MANO licence: https://mano.is.tue.mpg.de/license.html [L]

Datasets:
- ARCTIC: https://ar5iv.labs.arxiv.org/html/2204.13662, https://github.com/zc-alexfan/arctic [L]
- HOT3D: https://arxiv.org/html/2411.19167, https://github.com/facebookresearch/hot3d [L]
- ContactPose: https://github.com/facebookresearch/ContactPose, https://ar5iv.labs.arxiv.org/html/2007.09545 [L]
- ContactDB: https://contactdb.cc.gatech.edu/ [L]
- GRAB: https://github.com/otaheri/GRAB, https://ar5iv.labs.arxiv.org/html/2008.11200 [L]
- DexYCB: https://dex-ycb.github.io/, https://arxiv.org/html/2104.04631v1 [L]
- HO-3D: https://github.com/shreyashampali/ho3d [L]
- OakInk: https://github.com/oakink/OakInk [L]
- OakInk2: https://oakink.net/v2/, https://github.com/oakink/OakInk2, https://huggingface.co/datasets/kelvin34501/OakInk-v2 [L], https://arxiv.org/abs/2403.19417 [L-abs]
- HOI4D: https://hoi4d.github.io/ [L]; https://arxiv.org/abs/2203.01577 [L-abs]
- H2O: https://taeinkwon.com/projects/h2o/, https://arxiv.org/html/2104.11181v2 [L]
- HOGraspNet: https://arxiv.org/html/2409.04033, https://github.com/UVR-WJCHO/HOGraspNet [L]
- TACO: https://taco2024.github.io/, https://arxiv.org/html/2401.08399 [L]
- GigaHands: https://ivl.cs.brown.edu/research/gigahands.html [L]; https://arxiv.org/abs/2412.04244 [L-abs]
- HO-Cap: https://irvlutd.github.io/HOCap/, https://arxiv.org/html/2406.06843 [L]

Search snippets only [L-2nd]:
- HRDexDB (arXiv 2604.14944)
- FollowMyHold (arXiv 2508.18213)
- the FreiHAND 5.1 figure for GeoHand
- a 2024 HOT3D challenge report (21.66 mm MPJPE)

**Failed or not opened**
- https://github.com/dyn-hamr/dyn-hamr: HTTP 404. The project page gives ZhengdiYu/Dyn-HaMR, which was not opened.
- https://arxiv.org/html/2403.19417 (OakInk2 HTML): HTTP 404. OakInk2 counts and egocentric view not verified.
- https://arxiv.org/abs/2104.04631: the abstract has no counts; the HTML was used instead.
- Not opened (time):
  - MOHO, InteractVLM, PICO, NCRF, VPHO, GraspTTA;
  - the MOW dataset page;
  - the TOCH project page (code licence);
  - the HaMeR weights terms;
  - the EPIC-Kitchens licence;
  - the HOT3D licence text and download size;
  - ARCTIC, HOI4D, H2O and TACO download sizes.
