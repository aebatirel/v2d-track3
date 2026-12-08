# Public datasets we can use for the grasp / contact / pressure model (catalogue, 2026-12-03)

Merged from two fact-checks in this folder, which hold the full tables, caveats and every URL opened:
- `datasets-hoi.md`: hand–object pose and contact, 23 datasets;
- `datasets-grasp-tactile.md`: grasp type and tactile / force, 25 datasets and models.

Spot-checked here against the Hugging Face API [M]:
- EPIC-Contact, HRDexDB, TACO and the HOT3D clips are not gated.
- EPIC-Contact and HRDexDB are CC BY-NC 4.0.
- TACO's HF card says MIT and its README says CC BY 4.0.
- HRDexDB's `human/` has 94 objects (list below).
- The HACO checkpoints are an open HF dataset repo (`dqj5182/haco-checkpoints`, 14.6 GB in total, main HaMeR-based
  checkpoint 2.68 GB), tagged **CC BY-NC-SA 4.0**. `lit-contact.md` said CC BY-NC.

Labels:
- **[L]** official source opened;
- **[L-2nd]** via a paper or third party;
- **[?]** not verified;
- **[E]** estimate;
- **[M]** measured here.

## 0. In one paragraph

There is enough public data to build every part of the model:
- **Contact:** the training data exists, and two sets are kitchen-specific.
  - EPIC-Contact: manual egocentric contact on pans, saucepans, plates and mugs.
  - HRDexDB: pots, a saucepan, a wooden dish rack, brushes and watering cans, with object masses.
- **Grasp type:** coarse egocentric labels exist (Hands23); fine Feix labels exist only in lab or GPT-labelled sets
  (HOGraspNet, OpenTouch).
- **Force:** real-object labels all come from gloves (EgoTactile, EgoTac, TouchScale). Only one tiny set has measured
  finger forces with known mass and friction, and its link is dead (ManipulationKinodynamics).
- **Downloads:** everything in the first training wave is open or a click-through. Only HOGraspNet and Yale need forms.
- **Licences:** almost every hand label needs the non-commercial MANO model, and most sets are non-commercial
  themselves.
- **Pilot needs almost no data:** about 5 GB of model weights plus our own 1.9 GB of challenge data. The first
  training wave is about 110–140 GB [E].

## 1. Our own challenge data (CC BY 4.0) — the in-domain test material

| set | size [M] | what it gives us |
|---|---|---|
| Track 3 public | 0.78 GB (106 files) | ego colour + stereo, object mocap + scans (10 objects). No hand data. Physics checks: mocap → required wrench |
| Track 3 eval | video only | the target domain. Never used for training or tuning |
| Track 2 tier 1 | data 0.03 GB + meshes 0.36 GB + exo videos 0.69 GB | SOMA-X bodies with 25 finger joints per hand + one scanned, tracked object per episode (29 objects). Contact labels computable; thumb weak (README §2). No camera calibration |

## 2. Contact and hand pose (Stage A)

| rank | dataset | why it is useful | first download | licence; access | caveats |
|---|---|---|---|---|---|
| 1 | **EPIC-Contact** (ECCV 2026), HF `Sid2697/epic-contact` | The only **manual** egocentric contact labels, including regions hidden from the camera. Real kitchens: pan 492, saucepan 72, plate 437, mug 160, cup 121, bowl 396 clips | central frames + assets **1.7 GB** (all true labels: 2,272 frames, one hand each); full bundle 22 GB | CC BY-NC 4.0 + MANO; open. HOPformer weights: HF click-through | 62 K more frames are propagated pseudo-labels. Do **not** load the HOPformer pickles (they execute code) |
| 2 | **HOT3D clips**, HF `bop-benchmark/hot3d` | Head-mounted Aria RGB + 2 mono cameras; mocap-grade MANO and object poses. Wooden spoon, bamboo plate, 2 mugs, bowl, coffee pot | 300 Aria train clips **≈ 32 GB** [E] + object models 0.17 GB; all Aria train 163 GB | hand data CC BY-NC-SA, sequences CC BY-SA; clips ungated, but using them means accepting the HOT3D licence (owner) | Contact must be computed (10 mm). Test clips have no GT. Lab scenes |
| 3 | **TACO**, HF `leolyliu/TACO` | Egocentric RGB-D tool use: pan 432, plate 886, bowl, cup, kettle, teapot targets; spoon 316, brush 230, spatula tools. **Most permissive licence** | ego RGB + hand / object poses + models **40.4 GB** (+91 GB ego depth) | CC BY 4.0 (README) / MIT (card); open; MANO for hands | Optical markers are probably visible in the ego RGB [I] |
| 4 | **HRDexDB** (2026), HF `HRDexDB/HRDexDB` | **Best object match:** grey_pot, brass_pot, saucepan, 2 frying pans, wood_dish_rack, 2 watering cans, 2 elephant jugs, washing_brush ×2, beige_brush, pastel_blue_cup, frog_cup [M]. MANO meshes + object 6-DoF. **Masses for 76 of 102 objects** (Stage C) | `human/<obj>` for about 12 kitchen objects **≈ 18–20 GB** [E] + poses 0.39 GB + assets 1.8 GB | CC BY-NC 4.0; open | Grasp-and-lift trials, not tasks. Which of the 23 cameras are head-mounted is [?]. Grasp labels (23 Feix types) promised, not yet released |
| 5 | **ARCTIC** (egocentric view) | The standard egocentric contact benchmark: HACO, HOPformer and EgoPHI report on it | one subject's cropped zips + meta **≈ 12 GB** [E]; 116 GB cropped | MPI non-commercial, single-user; owner needs ARCTIC + SMPL-X + MANO accounts | No object overlap (articulated toys and appliances) |
| 6 | **HOI4D** | Helmet RGB-D in 610 real rooms; mug, bowl, kettle categories | those three categories; size [?] | CC BY-NC 4.0; open | Hand fits interpolated from 20 % of frames; accuracy not reported |
| later | GigaHands (no video, 20 GB): chopping board, brushes, spoons, kettle, mug, pan; mostly as a grasp prior. H2O ego mode. DexYCB / HO-3D for comparability. HO-Cap (CC BY 4.0, third-person + HoloLens) | — | — | — | — |
| skip | ContactPose (paid IEEE DataPort); Ego-Exo4D (no object GT; heavy access); EgoDex (no MANO or object GT); DexCanvas images (not frame-aligned); OakInk2 (2.1 TB, object list unchecked) | — | — | — | — |

## 3. Grasp type (Stage B)

| rank | dataset | why | first download | licence; access | caveats |
|---|---|---|---|---|---|
| 1 | **Hands23** (data + `model_hands23.pth` detector) | Only real-image set with **non-prehensile classes** (flat palm, fingers only) and released weights; includes EPIC kitchen frames | the weights (zero-shot on our crops), then the single data zip | data CC BY-NC 4.0, code MIT; open `wget` | 7 coarse classes; 56 % in the wild. Size [?]: the umich host fails TLS from this sandbox, measure from the box |
| 2 | **HOGraspNet** | 28 Feix classes, 99 subjects, MANO + per-vertex contact in the labels. Objects: mug, bowl, plate, spoon, spatula, disk lid, knife | labels only (`--type 3`), then `--type 0 --subject small` (5 subjects) | academic only, no redistribution; **Google form** (owner) | Instructed grasps, third-person rig, 3 grasps per object (object shortcut); raw full-resolution data lost |
| 3 | **OpenTouch** | Egocentric (Aria) kitchens; 29 GRASP types per clip. Also tactile (§4) | labels 0.46 MB + 3 home-kitchen scenes **1.8 GB** (21 GB total) | **no licence published**: ask the authors first | Labels by GPT-5, about 90 % correct; right hand gloved |
| 4 | **Yale Human Grasping** (test) | Head camera, real work (housekeeping, machine shop), Feix 33 + opposition + power class per segment, **object mass and size per instance** | CSV, then only the videos it points to | CSV CC BY 4.0; videos research-only; **web form** (owner); the form may error, then write to the listed contacts | Fisheye 640×480; one rater per segment (κ 0.54) |
| 4b | **MeganePro MDS1** (open fallback test) | Eye-tracker scene camera, 10 Feix types, 45 subjects | one subject ≈ 5 GB | **CC BY 4.0**; open (Harvard Dataverse) | Instructed static grasps |
| watch | **HRDexDB** grasp labels (23 Feix types, pots / pans / rack) once released; YCB-Affordance (Feix on CAD, no hand images) as a pose prior | — | — | — | — |

There is no large egocentric dataset with human-checked per-frame Feix labels. So the 300–500 crops we label
ourselves (README §5.4) remain the only in-domain grasp-type test.

## 4. Pressure / force (Stage C) and the physics calibration

| rank | dataset / model | why | first download | licence; access | caveats |
|---|---|---|---|---|---|
| 1 | **EgoTac** model `wkzhang/EgoTac` | Zero-shot vision prior: force + contact on 2 × 778 MANO vertices from egocentric RGB | `egotac_base_h4.pt` **0.93 GB** | **Apache-2.0** (card); open | Trained on gloved video; DINOv2 inside. Code repo has no LICENSE file |
| 2 | **EgoTactile**, HF `HustleHard/EgoTactile` | Real kitchenware grasps: pot 446 g, mug 350 g, glass bowl 273 g, brushes; small | all **5.48 GB** (kitchen-like objects 0.67 GB) | CC BY-NC 4.0; open | Release has raw 256-channel readings; the channel map, units and object weights are missing (weights only in the paper). The bare-hand subset has no pot or mug. Ask the authors |
| 3 | **TouchScale**, HF `2077AIDataFoundation/TouchScale` | Largest (≈ 500 h); best overlap: water and measuring pitchers, cutting board, thick wooden board, cleaning brush, draining rack tray, mugs, plates, teaspoon, wooden ladle; calibrated N/cm² range | `metadata/` 5.5 MB, then about 10 kitchen shards **≈ 25 GB** | CC BY-NC 4.0; HF gate with auto-approval (owner's account + token on the box) | Gloved; normal vs shear unclear |
| 4 | **ManipulationKinodynamics** (Pham 2018) | The only set with **measured finger forces + mass + μ + motion**: needed to fit and falsify the margin model (tests P1 and P2) | the archive (small) | no licence stated; **link dead** from here; owner asks the authors | Without it: ADL-21 (49.5 MB, CC BY 4.0, grip force in N, no video) for scale checks only |
| object masses | **HRDexDB** (76 / 102 objects), **Yale CSV** (per instance), **EgoTactile** paper | Mass priors for kitchen items similar to ours | metadata only | as above | Our own 10 objects still need weighing or a look-up |
| optional | EgoTac-SC one part (4.09 GB, Apache-2.0) to test fine-tuning; OpenTouch tactile (licence first); EgoTouch kitchen tasks 1.46 GB (no licence); ActionSense (CC BY-NC-SA, gloved, no fingertip taxels) | — | — | — | — |
| skip | PressureVision / ++ / EgoPressure (flat pad only); STAG (not egocentric); PiMForce (no video); HOForce / EgoMyo / TouchSight (data not released) | — | — | — | — |

## 5. Download waves, disk and cost

Third-party datasets are downloaded on the GPU box from their official hosts. They are **not mirrored** into our HF
store: ARCTIC, HO-3D and HOGraspNet forbid redistribution, and the rest are cheap to re-fetch.

| wave | contents | size [E] | when |
|---|---|---|---|
| 0, pilot (P1) | **Model weights:** HACO HaMeR checkpoint 2.7 GB + HACO base data (MANO-free parts), WiLoR, Hands23 detector, EgoTac 0.93 GB. **Body model:** SOMA-X assets (~0.8 GB with the full MHR model). **Our data:** Track 3 public 0.78 GB + Track 2 1.1 GB | **≈ 8–12 GB** | after the P1 go-ahead + MANO files |
| 1, training (P2) | EPIC-Contact 22 GB; HOT3D 300 Aria clips 32 GB; TACO ego 40 GB; HRDexDB kitchen objects 20 GB; Hands23 zip [?]; HOGraspNet labels + small [?]; EgoTactile 5.5 GB; OpenTouch kitchen 1.8 GB (if licensed); MeganePro 1 subject 5 GB; TouchScale 10 shards 25 GB | **≈ 150–170 GB** + unknowns | after the forms and licence decisions |
| 2, if needed | HOT3D all Aria train (+131 GB); ARCTIC ego (12 → 116 GB); TACO ego depth (+91 GB); EgoTac-SC part (+4 GB) | up to +350 GB | only if wave 1 is not enough |

- Box disk: about 400 GB for wave 1, to leave room for unpacking. Disk is a small cost next to the GPU hours.
- Download time on a Vast box: roughly 10–40 min for wave 1 at 100–300 MB/s [E]; a few hosts (OneDrive, Dropbox)
  are slower.
- The README §7 cost estimates (P1 $6–9, P2 $20–40) already include this setup time.

## 6. Licences at a glance

- **Permissive for the data itself:**
  - our challenge data and the Yale CSV, MeganePro, ADL-21 and HO-Cap (all CC BY 4.0);
  - TACO (CC BY 4.0 / MIT);
  - EgoTac model and EgoTac-SC (Apache-2.0);
  - DexCanvas (ODbL);
  - OakInk2 (CC BY-SA 4.0);
  - PressureVision (MIT);
  - SOMA-X (Apache-2.0).
- **The MANO catch.** Every set whose hand labels are MANO parameters still needs the non-commercial MANO model to
  turn them into meshes. EPIC-Contact and HRDexDB ship posed meshes, but those are MANO-derived too.
  - The fully commercial-clean route: SOMA-X's own hand layer + Track 2 + TACO / EgoTac-SC geometry re-expressed
    without MANO.
- **Non-commercial or research-only:**
  - EPIC-Contact, HRDexDB, HOI4D, Hands23, DexYCB, EgoTactile, TouchScale (CC BY-NC);
  - HACO weights (CC BY-NC-SA);
  - HOT3D hands (CC BY-NC-SA);
  - ARCTIC, H2O, HO-3D, HOGraspNet, GRAB (academic-only terms);
  - WiLoR / HaWoR (CC BY-NC-ND: fine-tuned weights cannot be redistributed);
  - HOPE (CC BY-NC).
- **No licence published (ask first):** OpenTouch, EgoTouch, EgoPressure, ManipulationKinodynamics, UT Grasp.

## 7. Owner actions (the agent cannot accept terms, create accounts or fill forms)

| priority | action | unblocks |
|---|---|---|
| 1 | Decide: research / report use (non-commercial is fine) or commercial (only the permissive list + a MANO-free hand) | which rows above are usable |
| 2 | **MANO**: register at mano.is.tue.mpg.de and download the model; it goes to the private HF store `weights/`, never git | every hand-mesh model and most labels |
| 3 | **HF account:** accept the HOPformer click-through and the TouchScale gate, then give the box an HF read token as a secret | EPIC-Contact baseline; TouchScale |
| 4 | **HOT3D:** accept the licence (clips are ungated, but use implies it) | HOT3D |
| 5 | **Forms:** HOGraspNet (`forms.gle/UqH15zN2PiBGQDUs7`); Yale (`eng.yale.edu/grablab/humangrasping/`) | Feix heads; egocentric test |
| 6 | **Ask authors** (GitHub issues are fine): OpenTouch licence; EgoTactile channel map, units and object weights; ManipulationKinodynamics working link and licence; EgoTouch licence (HF discussion tab) | GPT-labelled grasp set; tactile prior; margin model |
| 7 | Optional: ARCTIC (+ SMPL-X + MANO accounts, logins as secrets), H2O, OakInk form | benchmark comparability |
| 8 | Weigh or look up our 10 Track 3 objects | absolute forces |

## 8. Hypotheses tied to the data choice [H]

- **D1:** adding the computed contact from HOT3D, TACO and HRDexDB to EPIC-Contact fine-tuning improves held-out
  EPIC-Contact test F1. Falsified if vertex F1 on its 237 test clips does not rise by more than the 3-seed spread over
  EPIC-Contact-only fine-tuning (from `datasets-hoi.md`).
- **D2:** kitchen-object overlap matters. Fine-tuning on HRDexDB's pots, pans and rack improves contact on our pot
  and rack holds (README C1 metrics) more than the same number of frames from non-overlapping HOT3D objects.
  Falsified if the gain is within the seed spread.
- **D3:** Hands23's coarse heads transfer to our crops (README G3). Falsified if its zero-shot contact-state
  accuracy on our labelled crops is below 80 %.
