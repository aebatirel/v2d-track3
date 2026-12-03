# Grasp taxonomies and grasp-type recognition from vision: literature and open-source review

Date: 2026-12-03. Scope: grasp-type labels and recognisers only. Contact maps and force/pressure are covered by the
other two reviews. Evidence labels: **[L]** = full paper or README opened; **[L-abs]** = abstract or record only;
**[L-2nd]** = only through a citing source. "Hypothesis" marks ideas that have not been tested.

## 1. Answer in one paragraph

There is no large egocentric, in-the-wild dataset with per-hand, per-frame Feix labels and no public pretrained
Feix classifier. The usable sources split three ways:
- **Fine-grained Feix labels, lab only.** HOGraspNet has 28 Feix classes on 1.5 M RGB-D frames from 99 subjects, but
  the labels are instructed (subjects were told which grasp to make), there are 3 grasp classes per object, the
  cameras are fixed and third-person, and access is gated and academic-only.
- **Coarse labels on real egocentric frames.** Hands23 has 7 classes (Cutkosky power/precision × prismatic/circular,
  lateral, and two non-prehensile classes) on about 65 K annotated hands, including EPIC-KITCHENS VISOR frames, with
  released detector weights.
- **Small egocentric Feix-labelled sets for evaluation.** Yale (27.7 h head camera, segment labels, CSV CC BY 4.0),
  MeganePro (Tobii glasses, 10 Feix types, instructed), UT Grasp (17 types) and GUN-71 (71 Liu-taxonomy classes; we
  found no download link).

What is reported for vision:
- Fine-grained accuracy collapses once subjects, objects or scenes are unseen: GUN-71 gets 18–21 % leave-one-subject-out
  and 85 % when subject and scene may repeat; Cai et al. get 92 % cross-trial, 73 % cross-user and 59 % on real
  machinist video.
- HOGraspNet's 0.88 comes from ground-truth MANO mesh plus contact, not from images. The image-based 87.6 % (HaMeR
  features, unseen subjects) still sees the same objects.
- Hands23's in-the-wild 7-way grasp accuracy is 56 %.
- Human raters themselves reach only κ = 0.54 on Feix types in head-camera video, against κ = 0.81 for a 4-class
  power / precision / intermediate / non-prehensile scheme (different study).

Recommendation (section 6): predict a factorised label (prehensile vs non-prehensile, power/intermediate/precision,
opposition, thumb, then Feix-17), not 33 flat classes. Pre-train on Hands23 for the egocentric domain, train the
fine heads on HOGraspNet with HaMeR or WiLoR hand features, and measure on Yale/MeganePro and on a small set of our
own crops that we label ourselves.

## 2. Datasets

Size, viewpoint, label set, how labels were made, licence and access. "Weights" means pretrained grasp-classification
weights.

| Dataset | Size | View / modality | Grasp labels | How labelled | Licence / access | Weights | Evidence |
|---|---|---|---|---|---|---|---|
| **HOGraspNet** (Cho et al., ECCV 2024) | 1,489,112 annotated RGB-D frames; 99 subjects aged 10–74; 30 objects (22 YCB + 8); 4 Azure Kinect cameras (1920×1080, 30 fps); 2–4 trials × 20 s per subject; right hand only | Third-person rig. One camera sits behind the subject "roughly at users' eye locations, imitating a fixed egocentric view". Not head-mounted. | 28 of the 33 Feix types, with Feix numbering (types 6, 8, 15, 21, 32 absent; merge targets not stated); 3 grasp classes per object (90 object–grasp scenarios). Also MANO/HALO meshes, contact maps, 6D object poses. | **Instructed**: "detailed instructions regarding grasp classes for each object were provided". No separate label check is described. | Google form (forms.gle/UqH15zN2PiBGQDUs7), Dropbox/server download. "Academic research only", non-commercial, no redistribution or modification without permission. Raw full-resolution data lost to a server failure; processed data (640×480 crops, augmented crops, JSON labels, masks) still available. Download size not stated. | None released. Paper baseline is a mesh+contact CoMA classifier; repo has a dataloader only. | [L] arXiv 2409.04033 + supp; [L] GitHub README, `config.py`, `docs/data_structure.md` |
| **Yale Human Grasping** (Bullock, Feix & Dollar, IJRR 2015) | 27.7 h; 4 subjects (2 machinists, 2 housekeepers); 18,210 instances (11,539 with a grasp); right hand only | Head-mounted tube camera, 640×480, 25 fps, ~140° fisheye; RGB | Feix 2009 types and "no grasp" (IJRR Table 2 says "one of 33 grasp types"; ToH 2013 says Cutkosky's "platform" was added, so check the CSV); columns for opposition type and power/intermediate/precision; object and task properties | **Annotated** from slowed video by one of two trained raters per segment; transitions under 1 s not recorded; occluded grasps "guessed" from context or marked unknown | CSV CC BY 4.0; code MIT; video and images copyright of the authors, research use only, no redistribution without permission. Download form asks for name, email and purpose. | None | [L] IJRR paper PDF; [L] download page (form; link query failed) |
| **GUN-71** (Rogez, Supančič & Ramanan, ICCV 2015) | ~12,000 RGB-D images; 8 subjects in 5 houses; 71 classes; 28 objects per grasp; 5–6 views per configuration | Chest-mounted Intel Senz3D; RGB-D | 71 classes from Liu et al. 2014's 73 (includes non-prehensile and gravity-dependent ones) | **Prompted** (subjects asked to perform each grasp on their own objects) | No download link found; author page returned HTTP 520 | None | [L] ICCV paper |
| **UT Grasp v1/v2** (Cai, Kitani & Sato, ICRA 2015 / THMS 2017) | v2: 5 subjects × 5 object sets × 2 trials = 50 videos, > 4 h | GoPro Hero2 head-mounted, 960×540, 30 fps | 17 Feix types plus "non-grasp" | **Instructed** after a short demonstration | Google Drive links on the project page; licence not stated | Code for ICRA 2015 (github.com/cai-mj/cvGrasp); no models | [L] THMS PDF; [L] project page |
| **Hands23** (Cheng, Shan, Hassen, Higgins & Fouhey, NeurIPS 2023) | 257 K images, 401 K hands; grasp labels on a random 65 K-hand subset of hands in contact | Mixed. EPIC-KITCHENS VISOR frames are egocentric; COCO, Internet Articulation and New Days are third-person. RGB. | 7 classes: NP-Fingers-only, NP-Palm, Power-Prismatic, Power-Circular, Precision-Prismatic, Precision-Circular, Lateral (Cutkosky-based); "unknown" when no consensus | **Crowd-annotated** hierarchically (NP-Palm / NP-Fin / prehensile, then the Cutkosky classes), with qualifiers, checks and multiple judgments; $3,400 for 154 K classification tasks | CC BY-NC 4.0 (forced by VISOR). Direct `wget` of hands23_data.zip; SAM masks generated locally. | **Yes**: `model_hands23.pth` (Detectron2; README MIT); 8-way grasp head | [L] paper + supplement; [L] github.com/EvaCheng-cty/hands23_detector and ddshan/hands23_data.pre_release READMEs |
| **EPIC-KITCHENS affordance** (Yu et al., WACV 2023) | 18,613 clips with 60 affordance labels; repo CSVs: 18,514 train and 2,083 test rows | Egocentric RGB video clips | 6-class grasp taxonomy "simplified from" Feix by power and thumb posture, combined with a motor action; the CSV holds codes 0–6 without names | 1,356 manual labels per (verb, noun, participant), **propagated** to other clips; 87.95 % correct on a 1,113-clip audit. Per clip, not per hand or frame. | GitHub CSV/PKL; licence not stated | None for grasp alone (SlowFast affordance model, 57.08 % top-1 over 60 classes) | [L] paper PDF; [L] repo + CSV inspected |
| **EPIC "afforded grasps"** (Goyal et al., CVPR 2022) | — | Egocentric | **Pseudo-labels** from a GUN-71 classifier, not manual | Automatic | — | — | [L] arXiv HTML |
| **MeganePro MDS1** (Cognolato et al., Sci Data 2020) | 30 able-bodied + 15 transradial amputees | Tobii Pro Glasses 2 scene camera, 1920×1080, 25 fps, plus gaze, EMG and IMU | 10 Feix types (medium wrap, lateral, parallel extension, tripod, power sphere, precision disk, prismatic pinch, index finger extension, adducted thumb, prismatic 4 finger) | **Instructed** protocol | Harvard Dataverse doi:10.7910/DVN/1Z3IOM; no registration mentioned; dataset licence not seen | None | [L] PMC full text (partly read) |
| **HANDS** (arXiv 2103.04845) | Not stated on the abstract page | Eye-view and hand-view images | 5 grasp types, ranked by several raters (no single correct label) | Annotated preferences | Not stated | — | [L-abs] |
| **FPHA per-frame grasp labels** (Kim et al., arXiv 2109.03783) | FPHA videos | Egocentric RGB-D; magnetic sensors visible on the hands | Feix-based hand types plus no-object types (e.g. "flattened palm") | Manual, by marking transition frames | Release not stated | — | [L] PDF |
| **DexCanvas** (arXiv 2510.15786) | 70 h real (~12 K sequences), 7,000 h with synthetic expansion; 5 operators; ~30 objects | 2 RGB-D cameras plus 22 mocap cameras; third-person | 21 "manipulation types" on Cutkosky/Feix plus in-hand manipulation | Instructed protocol (50 repetitions per object–type pair) | HF `DEXROBOT/DexCanvas`, gated (agree to share contact details), v0.1 = 1 % preview | None | [L] arXiv HTML; gating [L-2nd] |
| **YCB-Affordance** (GanHand, Corona et al., CVPR 2020) | 133,936 YCB-Video frames; 367 hand-annotated MANO grasps on 58 YCB models, each with a Feix label | RGB **without hands**: the grasps are pose annotations | Feix 33 | Manual on CAD models, transferred automatically | — | GanHand (affordance prediction, not recognition) | [L] CVF PDF |

Checked, **no grasp-type labels**:
- OakInk: intents use / hold / liftup / handover [L].
- OakInk2: primitives and affordances [L].
- HOI4D: action segmentation [L].
- TACO: tool–action–object [L-abs].
- HOT3D: hand and object poses only [L].
- GigaHands: text annotations [L-abs].
- EgoDex: 3D hand tracking [L-abs].
- ContactPose and ARCTIC: "intent"; FPHA: actions; DexYCB, HO-3D, H2O: none (HOGraspNet Table 1) [L-2nd].
  HOGraspNet's authors found that HO-3D covers 45 % and DexYCB 42 % of the Feix types.
- Ego4D: Hands23 could not annotate it "due to strict restrictions on data redistribution" [L].
- MECCANO: not opened.
- No dataset called "EgoGrasp" or "EPIC-Grasps" with grasp-type labels was found.

## 3. Methods and reported numbers

| Method | Input / backbone | Labels | Split | Reported result | Code / weights | Evidence |
|---|---|---|---|---|---|---|
| Rogez et al. 2015 (GUN-71) | Concatenated deep features (whole image + crop + segmented crop) + linear SVM; also HOG | 71 (and 33 / 17 subsets) | Leave one subject out (objects and houses also new) | 17.97 % (71-way); 20.50 % (33 subset); 20.53 % (17 subset); best view 22.67 %; **85 % if the same subject and scene may appear in train and test** | No | [L] |
| Cai, Kitani & Sato, THMS 2017 | Hand detection + HOG / CNN (AlexNet-type, fine-tuned) / dense hand trajectories (DHT) | 17 Feix | UT Grasp: cross-trial / cross-task / cross-user; Yale "Machinist" subset: 5-fold, single subject | Cross-trial 0.92 (CNN); cross-task 0.764 (DHT); cross-user 0.73 (CNN) and 0.72 (DHT). Machinist: DHT 0.59, CNN 0.49, HOG 0.34; chance (medium wrap) 0.20 | Code for 2015 version | [L] |
| Cai et al., arXiv 1807.08254 (extension of RSS 2016) | CNN ("GraspNet") on hand crops + object-attribute and action context (graphical model) | 13 types on GTEA, including **platform** | Leave one subject out, 4 subjects, 1,583 labelled images | 51.4 % CNN → 55.5 % + object context → 57.5 % full model; platform class 75–88 % | No | [L] |
| Yang, Fermüller & Aloimonos, CVPR 2015 | 5-layer CNN, 64×64 hand patches | 7 (power cylindrical / spherical / hook, precision pinch / tripodal / lumbrical, rest) | Oxford Hand dataset protocol (4,672 train / 660 test patches) | 59 % overall | No | [L] |
| Kim et al., arXiv 2109.03783 | ResNet-18 on hand crop (224 px), joint with MANO mean curvature | Feix-based + no-object types | FPHA test (split not checked) | 97.32 % hand-type accuracy | Not stated | [L] |
| HOGraspNet baseline (Cho et al. 2024) | **Ground-truth** MANO mesh with per-vertex contact → CoMA autoencoder → MLP | 28 | S0 (by sequence; all subjects and objects seen) | 0.88 accuracy; confusion matrix shown but not discussed. No numbers for S1–S4 | No | [L] |
| Suzuki et al., arXiv 2510.00506 (affordance diffusion prior) | RGB → HaMeR ViT tokens + HaMeR MANO pose → self-attention → MLP | 28 HOGraspNet | Evaluation set includes unseen subjects (S1); 119 K train / 3 K eval images (every 10th frame). Objects seen. | **87.6 %** | Not confirmed | [L] |
| Hands23 detector (NeurIPS 2023) | Detectron2 hand / object detector + per-hand MLP grasp head (1024-1024-8) | 7 (+unknown) | Hands23 test (mixed in-the-wild) | **56.0 %** grasp accuracy. Main confusions: power vs precision prismatic; precision prismatic vs non-prehensile fingers. Lateral too rare to be top-1. | **Yes** (weights + code) | [L] |
| Goyal et al., CVPR 2022 | ResNet-50 on EPIC hand crops, GUN-71 pseudo-labels + temporal contrastive adaptation | 33 Feix (7 present in eval) | Grasps afforded by objects (GAO) on YCB-Affordance | mAP 38.1 vs chance 30.2 and supervised 56.8 | Project page | [L] |
| Yu et al., WACV 2023 | SlowFast on clips | 60 affordance classes (motor action × 6 grasp classes) | EPIC split | 57.08 % top-1 (affordance, not grasp alone) | Annotations only | [L] |
| Dousty, Fleet & Zariffa, arXiv 2403.18094 | Hand pose + appearance → deep clustering | Unsupervised, personalised taxonomy; egocentric home video of 19 people with spinal cord injury | — | Cluster purity 67.6 ± 24.2 % | — | [L-abs] |
| **VLMs** | — | — | — | No benchmark of GPT-4V/4o or Gemini on naming human Feix grasps was found. Suzuki et al.: VLMs "still struggle to capture precise grasp taxonomy". OmniDexVLG reports hallucinations between similar grasp types [L-2nd]. The only numbers are for a **prospective** palmar-vs-lateral choice for 34 object photos (not recognition of a visible human grasp): Gemini 2.5 Flash 91.2 %, Claude 3.5/3.7 85.3 %, GPT-4.1 82.4 %, Gemma 3 44.1 %, against a 76.5 % majority baseline. GPT-4V is **not** used for grasp types in Wake et al. (arXiv 2311.12015). | — | [L] 2510.00506, 2509.13572, 2311.12015 |

What these numbers say together:
1. The 0.88–0.92 numbers all repeat the subject, object, scene, or (for HOGraspNet) ground-truth geometry.
2. Moving to a new subject costs about 20 points (Cai). A new subject plus new scene drops 85 % to 18 % (GUN-71).
3. In HOGraspNet each object has only 3 grasp classes, so an image model can lean on object identity. Splits S1 and
   S2 keep the objects; S3 removes them, but no classification result is published for S3 (hypothesis: a large drop;
   test by training on S0/S1 and testing on S3).
4. Temporal and motion features (dense trajectories) beat appearance features on real video (0.59 vs 0.49), partly
   because they tolerate poor hand detection.

## 4. Hierarchical, attribute-based and non-prehensile formulations

**Feix's factorisation** [L, figures 4 and 5 read directly]:
- Power / intermediate / precision.
- Opposition: palm, pad or side.
- Virtual fingers. VF1 is the palm for palm opposition and the thumb for pad and side opposition; the exception is the
  adduction grip (#23), where the thumb does not touch the object. VF2 is the finger set opposing VF1. VF3 (fingers
  that support) is assigned only for #4 (1), #5 ((1)) and #17 (2).
- Thumb abducted or adducted.

The 33 types fill **17 cells**. Merging each cell to its most frequent type keeps 75.8 % of instances and 83.4 % of
duration. Our prototype set reproduces both figures (Appendix A).

Feix also warns that the labels depend on **contact, not only hand shape**. For example, medium wrap (#3) and
prismatic 4 finger (#6) have a similar hand shape but different opposition (palm vs pad), "for automated grasp
recognition systems, those additional parameters can be difficult to obtain", and a joint-angle-only sensor "might
not be sufficient" [L]. The Yale CSV already carries opposition type and power/intermediate/precision columns, so
attribute labels come free with it [L].

**Evidence on coarser or attribute labels:**
- Cai 2017 learned a visual dendrogram over 17 types. Cutting it at 12 types gives 0.66 and at 5 types 0.78 on the
  machinist video (chance rises with the cut). The clusters follow the power / precision division except for
  precision disk and extension type [L].
- GUN-71: shrinking 71 → 33 → 17 classes changes accuracy only from 17.97 to 20.50 to 20.53 % [L]. In that setting
  the bottleneck is generalisation across subjects and scenes, not label granularity.
- Human agreement improves with coarser classes:
  - κ = 0.54 at Feix level (Yale) [L];
  - κ = 0.81 for power / precision / intermediate / non-prehensile in egocentric home video of people with spinal cord
    injury, from 473 double-annotated frames (Dousty et al., NNR 2023, PMC10350692) [L];
  - 87.95 % audit accuracy for Yu's 6 classes plus motor action [L].
  These come from different studies, so this is indicative only.
- Hands23 deliberately used a hierarchy that annotators could handle (pilot study, then 7 classes) [L].
- HOGraspNet groups its 28 classes as Power / Intermediate / Precision → Prismatic / Circular → sub-groups
  (supplement Fig. 11). It moves Parallel Extension (#22) to Power and Writing Tripod (#20) to Intermediate,
  departing from Feix. Its S4 "unseen taxonomy" split holds out #16, #23, #25 and #29, but is reported only for pose
  estimation [L].
- **No paper directly compares a factorised (attribute) head with a flat head on unseen subjects or scenes.**
  - Hypothesis H1: separate heads for prehension, power class, opposition and thumb generalise better across
    subjects than a flat 28-way head whose outputs are collapsed to the same attributes.
  - Falsified if, trained on HOGraspNet S1 and tested on Yale/MeganePro egocentric frames, the factorised model's
    power-class and opposition accuracy is not above the collapsed flat model's.

**Non-prehensile and gravity-dependent actions** (these matter for our data):
- **Feix excludes them.** The definition requires holding "irrespective of the hand orientation". Hook, flat-hand,
  platform and push grasps are dropped, as is Bullock's whole non-prehensile category [L]. Fixed Hook (#15) is still
  in the taxonomy, as a palm-opposition, thumb-adducted power grasp.
- **Bullock, Ma & Dollar 2013** give a hand-centric tree: contact → prehensile (cannot be represented by one virtual
  contact point, and the hand alone stabilises the object) → motion → within-hand motion [L].
- **Bullock et al. 2013 (Yale)** say they added Cutkosky's **platform** to the label set [L]. The IJRR 2015 field
  table lists only "no grasp, one of 33 grasp types", so check the CSV before relying on it.
- **Liu et al. 2014** list 73 types: 50 grasps, 4 press types, 10 grasp-and-press, 2 extend and 7 other. They annotate
  each with a force verb (press, pull, lift, squeeze …), direction and flow. GUN-71 uses this set [L].
- **Hands23** has NP-Palm and NP-Fingers; Kim 2021 adds "flattened palm" [L].
- **Mapping our cases** (our reading of the definitions, to be checked on frames):
  - A board dragged with a flat palm is non-prehensile: Hands23 NP-Palm, Liu "press" + "pull", Bullock "C, NP, M"
    (contact, non-prehensile, motion).
  - A plate lifted by an edge with fingers under it and the thumb on top is Feix #22 Parallel Extension (precision,
    pad, thumb adducted). With the thumb against the side of the index it is #16 Lateral.
  - A dust pan carried with fingers through a ring or slot is a gravity-dependent hook. Feix's Fixed Hook #15 is
    the nearest prehensile class, but a pure hook load falls outside Feix's definition. It needs its own label
    ("hook / suspended").
  - Note that Feix #31 "Ring" is a thumb–index ring around a cylinder, not a grip through a hole.

## 5. Ambiguity: which classes are hard even for humans

**Inter-rater agreement (Yale).** κ = 0.54 between two raters, from duration-based confusion on two 1-hour samples;
"no grasp" agrees about 90 % [L]. Much of the disagreement is timing at transitions (the matrix is roughly
symmetric). The rest is genuine:
- lateral pinch vs lateral tripod;
- lateral vs tripod-like precision grasps (hand configurations "in between");
- precision disk vs power sphere (object "not clearly in the fingertips or in the hand");
- medium wrap vs light tool [L].

**Feix 2016 Table I** gives the top inter-rater confusions for types above 5 % frequency [L]:

| Type | Confused with (share) |
|---|---|
| 3 Medium Wrap | 5 Light Tool 13.8 %; 1 Large Diameter 8.8 %; 25 Lateral Tripod 2.2 % |
| 8 Prismatic 2 Finger | 9 Palmar Pinch 27.1 %; 16 Lateral 26.7 %; 7 Prismatic 3 Finger 7.7 % |
| 11 Power Sphere | 12 Precision Disk 20.3 %; 25 Lateral Tripod 10.5 %; 16 Lateral 7.5 % |
| 12 Precision Disk | 11 Power Sphere 4.2 %; 16 Lateral 0.7 %; 6 Prismatic 4 Finger 0.3 % |
| **14 Tripod** | **16 Lateral 69.7 %**; 25 Lateral Tripod 6.9 %; 8 Prismatic 2 Finger 1.4 % |
| 16 Lateral | 14 Tripod 41.8 %; 8 Prismatic 2 Finger 8 %; 9 Palmar Pinch 4.8 % |
| 25 Lateral Tripod | 11 Power Sphere 13.5 %; 14 Tripod 13 %; 5 Light Tool 12.9 % |

Feix notes "no consistent pattern" of confusion **within** a taxonomy cell, so merging to 17 does not by itself remove
the main confusions. Tripod ↔ Lateral crosses cells (and the power class).

**From vision models:**
- Prismatic 2 / 3 / 4 finger: "hard to tell how many fingers are used" (Cai) [L].
- Large Diameter vs Ring when the last three fingers are hidden by the object (Rogez) [L].
- Adduction grip vs middle-over-index; pairs with the same pose but different function and contacts (Rogez) [L].
- Power vs precision prismatic, and precision prismatic vs non-prehensile fingers (Hands23) [L].
- Users perform the same named grasp differently, e.g. writing tripod (Cai) [L].
- Viewpoint: choosing the best view raises GUN-71 accuracy from 17.97 to 22.67 %, so some views are intrinsically
  ambiguous [L].
- Soft and irregular objects (towels) are hard for raters too (Bullock; Cai) [L].

**Implication for egocentric crops.** Hypothesis, consistent with the evidence above:
- Reliably separable: prehensile vs non-prehensile, palm vs pad/side opposition, power vs precision for clear
  wraps and pinches, thumb adducted vs abducted when the thumb is visible.
- Not reliable from a single frame: finger count (#6 / #7 / #8; #26 / #28; #27 / #14), object-size sub-variants
  within a cell (#1 / #2 / #3), tripod vs lateral.

## 6. Recommendation: datasets, models and owner steps

**Label space.** Use a factorised head per hand per frame, then smooth over each hold:
1. contact state: none / non-prehensile palm / non-prehensile fingers / prehensile;
2. power / intermediate / precision;
3. opposition: palm / pad / side;
4. thumb: abducted / adducted;
5. Feix-17 cell (Appendix A);
6. extra labels for our data: "hook / suspended" and "two-hand support".

Report per-head accuracy and ask for the 33-type label only where the crop shows the fingers.

**Pre-training and training data, in priority order:**
1. **Hands23**, the only large real egocentric-inclusive set with grasp labels and released weights. It covers the
   non-prehensile classes we need. Use its 7 labels for heads 1–2 and to pre-train the crop encoder.
   - Licence: CC BY-NC 4.0 (VISOR). Code: MIT.
   - Access: direct `wget https://fouheylab.eecs.umich.edu/~dandans/projects/hands23/data/hands23_data.zip`;
     weights `.../model_weights/model_hands23.pth`. The project page was down (HTTP 503) when checked.
2. **HOGraspNet**, for the Feix heads (28 types; opposition, thumb and power class derivable from Appendix A).
   - Train on hand crops plus HaMeR/WiLoR features, as Suzuki et al. did (87.6 % on unseen subjects).
   - Report S1 **and S3** (unseen objects), because of the 3-grasps-per-object shortcut.
   - Access: Google form, academic and non-commercial only, no redistribution; processed data only. A
     `subject=small` option (5 subjects) allows a quick start.
3. **Yale** CSV (CC BY 4.0) plus videos (research-only; download form) as the main egocentric, real-task **test**
   set. It has segment labels with opposition and power-class columns. Expect fisheye, 640×480 and right hand only.
4. **MeganePro MDS1** (Harvard Dataverse) and **UT Grasp v2** (Google Drive) as extra egocentric tests.
5. GUN-71 only if the authors can be reached; we found no download.

**Models to start from:**
- Hands23 detector (Detectron2), for hand boxes, side, contact and coarse grasp.
- HaMeR or WiLoR hand-mesh features (MANO pose + ViT tokens) as the hand representation for the Feix heads.
- A small temporal model over per-frame logits within each hold. Trajectory features helped Cai on real video.
- No public Feix-classification weights exist; we would train them (single-GPU scale; estimate, not measured).
- VLMs: use only as a baseline. No evidence they name Feix types reliably.

**Owner decisions and steps:**
- **Licences.**
  - Decide whether non-commercial and academic-only terms (Hands23 CC BY-NC, HOGraspNet academic-only,
    Yale video research-only) are acceptable for challenge use and submission; the challenge's rule on public
    pretrained models still needs owner confirmation.
  - MANO's licence also applies to HaMeR/WiLoR outputs.
- **Forms to fill** (each asks for name, email and purpose):
  - HOGraspNet: forms.gle/UqH15zN2PiBGQDUs7;
  - Yale: www.eng.yale.edu/grablab/humangrasping/;
  - HOT3D, only if needed later.
- **Labels on our own crops.** Have someone label 300–500 of our own hold crops per hand with the factorised scheme,
  with a second rater on about 100 to measure κ. This is the only test that matches our domain.
- **Integrity.** Our episode labels must come from human annotation of images or, for public episodes only, from
  mocap-derived diagnostics used for training and scoring. Never at eval-episode inference.

**Falsifiable checks before scaling:**
- H1: the factorised head beats the collapsed flat head (section 4).
- H2: HaMeR/WiLoR pose plus image features beat crop-only features on the Yale test. Falsified if the
  power/intermediate/precision accuracy gain is under 3 points.
- H3: the HOGraspNet object shortcut. Falsified if S3 accuracy is within 5 points of S1.

## 7. Sources

**Opened** (URL actually loaded):
- Feix et al., THMS 2016 — https://www.eng.yale.edu/grablab/pubs/Feix_THMS2016.pdf [L, including Fig. 4, Fig. 5 and Table I]
- Bullock, Feix & Dollar, IJRR 2015 — https://www.eng.yale.edu/grablab/pubs/Bullock_IJRR2015.pdf [L]
- Bullock et al., ToH 2013 (grasp frequency, inter-rater) — https://www.eng.yale.edu/grablab/pubs/Bullock_TOH2013_2.pdf [L]
- Bullock, Ma & Dollar, ToH 2013 (hand-centric classification) — https://www.eng.yale.edu/grablab/pubs/Bullock_TOH2013_1.pdf [L]
- Yale download page — http://www.eng.yale.edu/grablab/humangrasping/ [L]
- HOGraspNet:
  - https://arxiv.org/html/2409.04033 and https://arxiv.org/pdf/2409.04033 [L]
  - supplement https://hograspnet2024.github.io/assets/HOGraspNet_supp.pdf [L]
  - https://hograspnet2024.github.io/ [L]
  - https://github.com/UVR-WJCHO/HOGraspNet (README, `scripts/config.py`, `docs/data_structure.md`) [L]
- GUN-71 — https://openaccess.thecvf.com/content_iccv_2015/papers/Rogez_Understanding_Everyday_Hands_ICCV_2015_paper.pdf [L]
- Cai, Kitani & Sato, THMS 2017 — https://cai-mj.github.io/files/CKS_THMS2017.pdf [L]; project page https://cai-mj.github.io/project/visual_grasp_analysis [L]
- Cai et al. — https://arxiv.org/pdf/1807.08254 [L]
- Yang et al., CVPR 2015 — https://openaccess.thecvf.com/content_cvpr_2015/papers/Yang_Grasp_Type_Revisited_2015_CVPR_paper.pdf [L]
- Hands23:
  - https://proceedings.neurips.cc/paper_files/paper/2023/file/612a7948f3294a02a63d970566ca8536-Paper-Conference.pdf and the Supplemental PDF [L]
  - https://github.com/EvaCheng-cty/hands23_detector [L]
  - https://github.com/ddshan/hands23_data.pre_release [L]
- Yu et al., WACV 2023 — https://arxiv.org/pdf/2302.03292 [L]; https://github.com/zch-yu/epic-affordance-annotation (CSV inspected) [L]
- Goyal et al., CVPR 2022 — https://arxiv.org/html/2112.09120v2 [L]
- Kim et al. 2021 — https://arxiv.org/pdf/2109.03783 [L]
- Suzuki et al. 2025 — https://arxiv.org/pdf/2510.00506 [L]
- GanHand / YCB-Affordance — https://openaccess.thecvf.com/content_CVPR_2020/papers/Corona_GanHand_Predicting_Human_Grasp_Affordances_in_Multi-Object_Scenes_CVPR_2020_paper.pdf [L]
- Liu et al., Humanoids 2014 — https://www.homepages.ucl.ac.uk/~ucacyna/papers/TaxonomyEverydayGrasps.pdf [L]
- DexCanvas — https://arxiv.org/html/2510.15786v2 [L]
- VLM bionic-hand study — https://arxiv.org/html/2509.13572v1 [L]
- Wake et al. GPT-4V — https://arxiv.org/html/2311.12015 [L]
- MeganePro — https://pmc.ncbi.nlm.nih.gov/articles/PMC7010656 [L, partial]
- Dousty et al., NNR 2023 — https://pmc.ncbi.nlm.nih.gov/articles/PMC10350692 [L]
- Dousty et al. 2024 — https://arxiv.org/abs/2403.18094v1 [L-abs]
- HANDS — https://arxiv.org/abs/2103.04845 [L-abs]
- Other datasets:
  - OakInk https://github.com/oakink/OakInk [L]
  - OakInk2 https://github.com/oakink/OakInk2 [L]
  - HOI4D https://github.com/leolyliu/HOI4D-Instructions [L]
  - HOT3D https://github.com/facebookresearch/hot3d [L]
  - TACO https://arxiv.org/abs/2401.08399 [L-abs]
  - GigaHands https://arxiv.org/abs/2412.04244 [L-abs]
  - EgoDex https://arxiv.org/abs/2505.11709 [L-abs]
  - Bandini et al. https://arxiv.org/pdf/2203.16996v3 [L, interaction detection only]

**Failed or not used:**
- GUN-71 author page https://www.gregrogez.net/research/egovision4health/gun-71/ (HTTP 520; not retried).
- Hands23 project page (HTTP 503).
- github.com/ddshan/hands23_detector (404; the EvaCheng-cty repository was used instead, and its official status was
  not confirmed).
- Nature MeganePro page (login redirect; PMC copy used).
- `gh api` on the HOGraspNet repository (session not authorised; a public `git clone` was used).
- HOGraspNet supplement through WebFetch (over 10 MB; fetched with curl).
- arXiv 2006.05849 (wrong ID, unrelated paper).
- No primary source found for: a Dousty "hand grasp classification in egocentric video" paper; any GPT-4V/4o or
  Gemini benchmark on human Feix grasps; GUN-71 or Hands23 dataset sizes in GB.
- The HOGraspNet Fig. 9 confusion matrix is too low-resolution to read off-diagonal pairs.

## Appendix A. Feix et al. 2016 GRASP taxonomy as data

**Source.** Taken from the paper itself (Fig. 4 taxonomy matrix and Fig. 5 property table, both read as images from
https://www.eng.yale.edu/grablab/pubs/Feix_THMS2016.pdf). The same data is in `feix_taxonomy.csv` in this folder.

**Columns:**
- VF1: by the paper's rule (palm for palm opposition, thumb (1) for pad and side opposition; #23 is the stated
  exception).
- VF2, VF3: from Fig. 5.
- M17: the prototype Feix id of the type's Fig. 4 cell, chosen as the most frequent type in the cell by Table I.
  The resulting 17 prototypes reproduce the paper's stated coverage exactly (75.8 % of frequency, 83.4 % of
  duration), so the cell grouping and the prototype choice are both confirmed.
- HOG: HOGraspNet's class id, which equals the Feix id. Its order in `cfg.grasp_types` is
  [1,2,17,18,22,30,3,4,5,19,31,10,11,26,28,16,29,23,20,25,9,24,33,7,12,13,27,14], matching supplement Fig. 11
  left to right.

| # | Name | Class | Opp. | Thumb | VF1 | VF2 | VF3 | M17 | HOG | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Large Diameter | Power | Palm | Abd | palm | 2-5 | – | 3 | 1 | |
| 2 | Small Diameter | Power | Palm | Abd | palm | 2-5 | – | 3 | 2 | |
| 3 | Medium Wrap | Power | Palm | Abd | palm | 2-5 | – | 3 | 3 | |
| 4 | Adducted Thumb | Power | Palm | Add | palm | 2-5 | 1 | 5 | 4 | |
| 5 | Light Tool | Power | Palm | Add | palm | 2-5 | (1) | 5 | 5 | |
| 6 | Prismatic 4 Finger | Precision | Pad | Abd | 1 | 2-5 | – | 12 | absent | HOG merge target not stated |
| 7 | Prismatic 3 Finger | Precision | Pad | Abd | 1 | 2-4 | – | 7 | 7 | |
| 8 | Prismatic 2 Finger | Precision | Pad | Abd | 1 | 2-3 | – | 14 | absent | HOG merge target not stated |
| 9 | Palmar Pinch | Precision | Pad | Abd | 1 | 2 | – | 9 | 9 | |
| 10 | Power Disk | Power | Palm | Abd | palm | 2-5 | – | 3 | 10 | |
| 11 | Power Sphere | Power | Palm | Abd | palm | 2-5 | – | 3 | 11 | |
| 12 | Precision Disk | Precision | Pad | Abd | 1 | 2-5 | – | 12 | 12 | |
| 13 | Precision Sphere | Precision | Pad | Abd | 1 | 2-5 | – | 12 | 13 | |
| 14 | Tripod | Precision | Pad | Abd | 1 | 2-3 | – | 14 | 14 | |
| 15 | Fixed Hook | Power | Palm | Add | palm | 2-5 | – | 5 | absent | HOG merge target not stated |
| 16 | Lateral | Intermediate | Side | Add | 1 | 2 | – | 16 | 16 | |
| 17 | Index Finger Extension | Power | Palm | Add | palm | 3-5 | 2 | 17 | 17 | |
| 18 | Extension Type | Power | Pad | Abd | 1 | **2-4 (Fig. 4) / 2-5 (Fig. 5)** | – | 18 | 18 | Conflict inside the paper; Fig. 4 grouping used (reproduces the 17-cell coverage) |
| 19 | Distal Type | Power | Pad | Abd | 1 | 2-5 | – | 19 | 19 | |
| 20 | Writing Tripod | Precision | Side | Abd | 1 | 3 | – | 20 | 20 | HOG Fig. 11: Intermediate |
| 21 | Tripod Variation | Intermediate | Side | Abd | 1 | 3-4 | – | 21 | absent | HOG merge target not stated |
| 22 | Parallel Extension | Precision | Pad | Add | 1 | 2-5 | – | 22 | 22 | HOG Fig. 11: Power |
| 23 | Adduction Grip | Intermediate | Side | Abd | not stated | 2 | – | 23 | 23 | Thumb not in contact; VF1 unverified |
| 24 | Tip Pinch | Precision | Pad | Abd | 1 | 2 | – | 9 | 24 | |
| 25 | Lateral Tripod | Intermediate | Side | Add | 1 | 3 | – | 25 | 25 | |
| 26 | Sphere 4 Finger | Power | Pad | Abd | 1 | 2-4 | – | 18 | 26 | |
| 27 | Quadpod | Precision | Pad | Abd | 1 | 2-4 | – | 7 | 27 | |
| 28 | Sphere 3 Finger | Power | Pad | Abd | 1 | 2-3 | – | 28 | 28 | |
| 29 | Stick | Intermediate | Side | Add | 1 | 2 | – | 16 | 29 | |
| 30 | Palmar | Power | Palm | Add | palm | 2-5 | – | 5 | 30 | |
| 31 | Ring | Power | Pad | Abd | 1 | 2 | – | 31 | 31 | |
| 32 | Ventral | Intermediate | Side | Add | 1 | 2 | – | 16 | absent | HOG merge target not stated |
| 33 | Inferior Pincer | Precision | Pad | Abd | 1 | 2 | – | 9 | 33 | |

**The 17 cells** (prototype listed first):
- {3, 1, 2, 10, 11}
- {5, 4, 15, 30}
- {17}
- {31}
- {28}
- {18, 26}
- {19}
- {23}
- {16, 29, 32}
- {25}
- {21}
- {9, 24, 33}
- {14, 8}
- {7, 27}
- {12, 6, 13}
- {22}
- {20}

**HOGraspNet's 28 classes** (names as printed in supplement Fig. 11):
- 1 Large Diameter, 2 Small Diameter, 3 Medium Wrap, 4 Adducted Thumb, 5 Light Tool
- 7 Prismatic 3 Finger, 9 Palmar Pinch
- 10 Power Disk, 11 Power Sphere, 12 Precision Disk, 13 Precision Sphere, 14 Tripod
- 16 Lateral, 17 Index Finger Extension, 18 Extension Type, 19 Distal, 20 Writing Tripod
- 22 Parallel Extension, 23 Adduction Grip, 24 Tip Pinch, 25 Lateral Tripod, 26 Sphere 4 Finger
- 27 Quadpod, 28 Sphere 3 Finger, 29 Stick, 30 Palmar, 31 Ring, 33 Inferior Pincer

**Missing from HOGraspNet:** 6, 8, 15, 21 and 32. The paper says types were "merged" because they were visually or
geometrically close, but it does not say into which class. A guess that #6 and #8 went into #7 (Fig. 11 labels #7's
branch "3-fingers") is **unverified**. The annotation JSON stores `class_id` 1–33 and `class_name`; the paper's
classifier outputs ℝ^33.
