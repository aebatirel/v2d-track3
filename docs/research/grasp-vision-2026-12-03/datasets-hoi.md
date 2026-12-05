# Hand–object datasets: access, licence, size and object overlap, checked one by one (2026-12-03)

Purpose: decide what to download to train per-vertex MANO contact and hand pose from egocentric RGB (optionally
stereo or depth). This is a fact check that fills gaps in, and corrects, `lit-contact.md` §4 and `lit-grasp-type.md` §2.
Desk work only: no dataset content was downloaded. READMEs, licences, URL lists and Hugging Face API listings went to
`/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/datasets-hoi/` (1.3 MB, nothing
executed).

**Labels.**
- **[L]**: opened the official page, README, licence, dataset card or HF API.
- **[L-2nd]**: seen only through a paper snippet or a third party.
- **[?]**: could not verify.
- **[E]**: my estimate. **[I]**: my inference.

In the tables, an untagged cell is [L] from the row's source in §6. HF sizes are sums from the HF `treesize`/`tree`
API on 2026-12-03 (GB = 10⁹ bytes).

Our objects:
- pot with stick handle, and its lid with a strap handle;
- blue and beige cups/mugs;
- dish rack and plates;
- two thin wooden boards (~8 mm);
- mini dust pan with a ring handle and a mini sweeper/brush;
- pitcher/watering can;
- wooden spoon.

---

## 1. Master table A: where, who must act, licence, size

| Dataset | Host / identifier | Access and who acts | Data licence; MANO needed? | Total size | Smallest useful subset |
|---|---|---|---|---|---|
| **EPIC-Contact** (ECCV 2026) | HF `Sid2697/epic-contact` (not gated); RGB only in a OneDrive bundle zip. Weights: HF model `Sid2697/HOPformer` (**gated: auto**, i.e. click-through) | Data: open, no account. Weights: owner's HF account must accept. | **CC BY-NC 4.0** + MANO licence. Posed 778-v `.obj` hand meshes ship, so MANO is needed only to re-pose from `hand_pose.npz`. | HF 14.53 GB (incl. 7.93 GB optional HOPformer pickles). Full bundle ~22 GB (frames 7.9–8.1 GB only in the zip). Weights repo 64.3 GB (3 × 7.33 GB ckpts + 42 GB predictions). | `central_frames/` 1.70 GB + `contact_assets` + `object_assets` + splits + quality CSVs ≈ **1.71 GB**: every true-GT frame, already at 456×256. Dataset without pickles: 6.6 GB HF + the 22 GB zip. |
| **HOT3D** (Meta) | Clips: HF `bop-benchmark/hot3d` (**not gated**). Full VRS dataset: projectaria.com | Clips: no sign-up; use implies the HOT3D licence, which the **owner** must accept. Full set: email sign-up, links expire after 14 days. | **Per data type**: sequences CC BY-SA; **hand data CC BY-NC-SA**; object models CC BY-SA + "shall not sell". API Apache-2.0. MANO is optional: UmeTrack is also provided; MANO `.pkl` is needed for MANO meshes. | Clips 762.3 GB: train_aria 163.2 (1,516 clips), train_quest3 131.0 (1,288), test_aria 44.3, test_quest3 56.6, BOP-format copies, ref sequences, vis_* 117.5. Full VRS size [?]. | Aria train clips ≈ 0.108 GB each (150 frames). 300 clips ≈ **32 GB** [E] + `object_models` 0.17 GB. |
| **TACO** (CVPR 2024) | HF `leolyliu/TACO` (not gated); also Dropbox, OneDrive, Baidu | Open | README: **CC BY 4.0**; the HF card says MIT (inconsistent; treat as CC BY 4.0). MANO needed: `Hand_Poses` are MANO pkls. | HF 1,047 GB (allocentric videos 913 GB) | Ego RGB 24.67 + Hand_Poses 15.23 + Object_Poses 0.03 + Object_Models 0.42 + ego cams 0.02 = **40.4 GB**. Ego depth adds 91.4 GB. Zips are monolithic, so no smaller cut. |
| **HRDexDB** (2026) | HF `HRDexDB/HRDexDB` (not gated); Google Drive mirror, one `.tar.gz` per object | Open | **CC BY-NC 4.0** (HF card; the GitHub page states none). MANO meshes ship as `hand/mano/*.obj`, plus `mano_params`. | 1,571 GB, mostly robot hands; `human/` **108.4 GB** (94 objects) | Per object: e.g. `human/saucepan` 1.54 GB (5 scenes × 23 videos). ~12 kitchen objects ≈ **18 GB** [E] + `object_6d_pose_v2` 0.39 GB + `assets` 1.79 GB. |
| **ARCTIC** | arctic.is.tue.mpg.de; `download.is.tue.mpg.de` URL lists on GitHub | **Owner** registers ARCTIC, SMPL-X and MANO accounts; the scripts read the usernames and passwords from environment variables. | MPI **non-commercial scientific research**; "single-user… personally"; no distribution or sharing; MANO + SMPL-X required. | Full images 649 GB; cropped 116 GB; raw_seqs 0.215 GB; meta 0.091 GB; splits 18 GB | 339 per-sequence zips (10 subjects × 11 objects); the ego view cannot be split out [I]. raw_seqs + meta + one subject's cropped zips ≈ **12 GB** [E]. |
| **HOI4D** (CVPR 2022) | hoi4d.github.io → OneDrive / Baidu; GitHub `leolyliu/HOI4D-Instructions` | Open (no form on the page) | **CC BY-NC 4.0** (site); instructions repo MIT. MANO needed (MANO pickles). | [?] (not stated) | [?] `release.txt` lists **2,971** released sequences; the rest is held back as a test set. |
| **H2O** (ICCV 2021) | h2odataset.ethz.ch; GitHub `taeinkwon/h2odataset` | **Owner** registers (name, email, affiliation, "I Agree"); emailed credentials last 7 days. | ETH terms: academic only, no commercial use, no transfer to third parties, revocable. MANO for `hand_pose_MANO`. | [?] | Script modes: `ego` (egocentric view only) and `pose` (poses only, no RGB-D). Sizes [?]. |
| **DexYCB** | dex-ycb.github.io → Google Drive | Open | **CC BY-NC 4.0**; toolkit GPL-3.0; MANO needed | 119 GB | One subject 12 GB; models 1.4 GB |
| **HO-3D v3** | GitHub `shreyashampali/ho3d` → OneDrive | Open link; terms accepted on use | Academic research only; no redistribution, modification or commercial use; MANO needed; YCB models downloaded separately | [?] | [?] |
| **HO-Cap** (NeurIPS 2025 D&B) | Box (project page); HF `JWRoboticsVision/HO-Cap-Dataset` (not gated; uploader assumed to be an author [?]) | Open | **CC BY 4.0** (project page + HF card); toolkit GPL-3.0; MANO needed | Box ≈ 100 GB (9 subject zips 3.2–20.6 GB); HF 119.3 GB (64 tars, 0.7–3.9 GB each) | One sequence tar 0.7–3.9 GB + models 0.14 GB + labels 0.04 GB |
| **OakInk v1** | HF `oakink/OakInk-v1` | Data open, but the **annotation file needs a Google Form** (owner) | HF card **CC BY-NC-SA 3.0**; code MIT; MANO | 124.5 GB (image 118.0, shape 2.06, OakBase 4.37) | Shape part ~6.4 GB (no images) |
| **OakInk2** (CVPR 2024) | HF `kelvin34501/OakInk-v2` | Open | HF card **CC BY-SA 4.0**; MANO + SMPL-X for preview | 2,131.7 GB: 627 sequence tars, ≈ 3.4 GB each; anno_preview 36.7 GB | One sequence ≈ 2.5–5.4 GB + object tars 0.35 GB |
| **GigaHands** (CVPR 2025) | HF `freddie007/GigaHands`, an "HF mirror of the official release" (first released via Globus) | Open | **CC BY-NC 4.0**; MANO not included | 1,076.9 GB (videos 1,057 GB) | Everything except video ≈ **20 GB**; one session's video via tar range reads |
| **EgoDex** (Apple) | GitHub `apple/ml-egodex` → `ml-site.cdn-apple.com` | Open | **CC BY-NC-ND**; no MANO | 1,716 GB (5 × 300 + test 16 + extra 200) | Test set **16 GB** |
| **DexCanvas** | Full: HF `Dex-GEM/DexCanvas` (**not gated**, 2026-11). Preview: HF `DEXROBOT/Dexcanvas-v0` (gated: auto) | Open (full); click-through (preview) | **ODbL 1.0**; hand URDFs derived from MANO, so MANO terms apply | 957.5 GB = trajectories 68.3 GB + images 889.1 GB; preview 8.2 GB | Trajectory parquet 68.3 GB (simulated contacts and forces) |
| **ContactPose** | GitHub `facebookresearch/ContactPose` → IEEE DataPort "ContactPose – Part 1" | **Paid IEEE DataPort subscription** (or IEEE society member) | DataPort lists **CC BY 4.0**; GitHub says MIT; object models individually licensed | ≈ 616 GB on DataPort (videos_full 596 GB); doc: RGB-D ≈ 2.5 TB raw | grasps 0.12 GB + contact_maps 8.1 GB + data 7.45 GB |
| **GRAB** | grab.is.tue.mpg.de | **Owner** registers and accepts the licence | MPI non-commercial; MANO + SMPL-X | [?] | No images, so not usable for vision training |
| **HOGraspNet** (ECCV 2024) | GitHub `UVR-WJCHO/HOGraspNet` | **Google Form** (owner), then wget | Academic research only; no redistribution, modification or commercial use; MANO | [?] | [?]; raw data lost, processed crops remain |
| **FPHA** | guiggh.github.io/…/first-person-hands | **Form** (owner) | Not stated [?] | [?] | [?] |
| **HInt** | GitHub `ddshan/hint`; `HInt_annotation_partial.zip` via wget | Open, except Ego4D frames, which need **Ego4D licence approval (~48 h)** | Repo MIT; frames inherit their source licences | [?] | Partial zip (everything except Ego4D frames) |
| **Ego-Exo4D hand pose** | docs.ego-exo4d-data.org; access moved to **lab22.ai** | **Owner** signs; an institutional signatory is "typically" required; ~48 h approval; AWS credentials expire after 14 days | Ego-Exo4D licence | Recommended set ≈ 14 TiB | `--benchmarks handpose` annotations [?] |
| **AffordPose** (ICCV 2023) | affordpose.github.io | **Google Form** | **CC BY-NC-ND 4.0** | 0.855 GB + 7.29 GB rendered images | 0.855 GB |
| **EgoPressure** (CVPR 2025) | yiming-zhao.github.io/EgoPressure | [?] | [?] | [?] | Not opened further: touchpad only, no objects |

## 2. Master table B: view, ground truth, scale, overlap with our objects, caveats

| Dataset | View / modality | Hand GT; contact; object GT | Scale | Overlap with our objects | Caveats |
|---|---|---|---|---|---|
| **EPIC-Contact** | **Egocentric, in the wild** (EPIC-Kitchens head camera); RGB; central frames 456×256, propagated frames 854×480; fixed f = 5000 convention, no real intrinsics | MANO (betas, pose, transl) + posed 778-v mesh. **Manual painted contact** on a 3,106-v MANO (fingers/thumb/palm), with a 778-v version and bijective object-surface points. Object = **category template, VLM-scaled**, posed by EC-fit | 2,272 clips (2,035 train / 237 test); **true GT on 2,272 central frames only**; 62,299 propagated pseudo-GT rows; one annotated hand per clip (`annotated_side`) | pan 492, saucepan 72 → **pot**; mug 160, cup 121, glass 211 → **cups**; **plate** 437; bowl 396; bottle 286; can 97 | Per-frame tier: relative pose is "GT-quality" but absolute placement is noisy (WiLoR failures, hand-side errors); filter with `confidence`. `kp3d` is not semantic. HOPformer pickles execute code: do not load them. An unofficial duplicate exists at `saber-shiki/epic-contact` (same 14.53 GB): use `Sid2697`. |
| **HOT3D** | **Head-mounted**: Aria = 1 RGB 1408×1408 fisheye + 2 mono 640×480; Quest 3 = 2 mono 1280×1024 (stereo-like); 30 fps | Mocap GT. MANO `thetas` + `wrist_xform` and UmeTrack per frame; per-clip MANO shape. **No contact labels**: compute them from GT. Scanned object meshes + 6-DoF poses + modal/amodal masks and visibility | 833 min, 3.7 M+ images, 19 subjects, 33 objects; 3,832 clips (2,804 train / 1,028 test) | **spoon_wooden**, **plate_bamboo**, bowl, **mug_white**, **mug_patterned**, spatula_red, potato_masher, **coffee_pot** (handled pouring vessel), flask | Test clips withhold `hands.json`/`objects.json` (and shapes for `test_ht_shape`), so train on `train` only. Lab scenes, not real kitchens. No pot, lid, rack, board, dust pan or brush. |
| **TACO** | **Egocentric RGB-D** (helmet; device given as L515 by `lit-contact` [L-2nd]); depth 1920×1080 uint16 at 0.25 mm; + 12 allocentric | MANO pkls per hand per sequence; tool and target object 6-DoF poses; 206 object models. Contact must be computed. | 2,317 sequences (2,212 with ego data); 151 tool–action–object triplets | Targets: **pan** (432 seq), **plate** (886), bowl (429), cup (80), kettle (149), teapot (63). Tools: **spoon** (316), **brush** (230), spatula (315), roller (371), bowl, cup, kettle, teapot | Optical markers are on the objects and only the allocentric videos have a marker-removed version, so markers are probably visible in the ego RGB [I]. Hands are markerless fits [L-2nd]. |
| **HRDexDB** | 23 synchronised cameras; "egocentric RGB" and an optional `ego_calib.json` "for human ego cameras" are mentioned. The scene I listed (`human/saucepan/0`) has 23 mp4s and **no `ego_calib.json`**, so which views are egocentric is [?] (2 stereo helmet cameras per `lit-contact` [L-2nd]) | Human: MANO meshes + params per frame; object 6-DoF (`object_6d_pose_v2`) + meshes (`assets/mesh_v2`); object masses for 76 of 102 objects. Human contact files not seen [?]; compute them. | 3.2 K trials over 5 embodiments; human: 94 objects | **saucepan, grey_pot, brass_pot, circular/rectangular frying pan** (pot); **pastel_blue_cup, frog_cup**, yellow_plastic_glass; **wood_dish_rack**; **washing_brush ×2, beige_brush**; **wateringcan, white_wood_handle_watering_can**, 2 elephant jugs (pitcher); bowls, colander, potato_masher, scoops | Grasp-and-lift trials, not kitchen tasks. Released 2026; accuracy not reported on pages opened [?]. allegro_v5 was re-uploaded 2026-11-01 (only matters for robot data). |
| **ARCTIC** | 8 allocentric + **1 egocentric** (+ a distorted ego copy); per-frame ego camera pose | MANO + SMPL-X + articulated object poses; contact computed (3 mm in the paper per `lit-contact`) | 2.1 M frames, 339 sequences, 10 subjects, 11 objects | **None** (box, capsule machine, espresso machine, ketchup, laptop, microwave, mixer, notebook, phone, scissors, waffle iron) | Articulated, bimanual objects; useful as the standard ego contact benchmark (HACO, HOPformer `p2_arctic_ego`). |
| **HOI4D** | **Helmet** with Kinect v2 + RealSense D455; RGB-D | MANO (`poseCoeff`, `beta`, `trans`) fitted from manual 2D keypoints on 20 % of frames, interpolated and refined; **accuracy not reported**. Category-level object pose; CAD and reconstructed meshes. Example code uses the right hand only [L]; single-hand tasks [L]. | 2.4 M frames, 4,000+ sequences (2,971 released), 800 instances, 16 categories; 4 participants (arXiv) vs 9 (site) | **Mug**, **Bowl**, **Kettle** (pitcher), Bottle, Bucket (handle), Knife | 610 real rooms, so diverse backgrounds. Category-level pose quality [?]. |
| **H2O** | 4 static + **1 head-mounted** (cam4) RGB-D, 1280×720 | 21 joints + MANO for both hands; 6-DoF object poses (21-point boxes + RT); meshes. GT error ≈ 1 cm (`lit-contact`) | 4 subjects, 8 objects; frame count [L-2nd] | **None** (book, espresso, lotion, spray, milk, cocoa, chips, cappuccino) | OpenPose-based fits with smoothing |
| **DexYCB** | 8 static RGB-D; not egocentric | MANO + YCB poses | 10 subjects × 12 GB | 024_bowl, 025_mug, 019_pitcher_base | Third-person only |
| **HO-3D v3** | Static RGB-D (multi-camera in v3); not egocentric | MANO-based fits; YCB poses; v2/v3 GT released 2024-11 | 103,462 images; **right hand only** | YCB (list not opened [?]) | Python 2.7 tools; fingertip check on 53 frames only |
| **HO-Cap** | 8 RealSense RGB-D + HoloLens (`hololens_kv5h72`, PV pose) | MANO from MediaPipe triangulation; hand error 3.8–4.6 px; BundleSDF object meshes and 6-DoF | 64 videos, 9 subjects, 64 objects; ≈ 656 K frames counted over 9 views (≈ 73 K per view) | [?] objects are IDs (G01_1…); the paper excludes thin items such as spatulas | Whether HoloLens RGB images ship is [?] |
| **OakInk v1** | 4 third-person views | MANO + object poses; OakInk-Shape 50 K grasps | 230 K images, 12 subjects, 100 objects / 32 categories | teapot confirmed; rest [?] | Annotation file behind a form |
| **OakInk2** | 3 allocentric + **1 egocentric**, 848×480, 30 fps [L-2nd] | SMPL-X + MANO + object 4×4 poses; affordance parts | 627 sequences, 4.01 M frames, 75 objects [L-2nd] | [?] (complex daily tasks; list not opened) | "Preview; annotations subject to change". Missing files fixed Dec 2024. |
| **GigaHands** | 51 cameras, 1280×720; **not egocentric** | MANO fits + triangulated 3D keypoints (both hands); object poses **only 3,333 manually validated sequences** (138 objects), keyframes only | 34 h, 56 subjects, 417 objects, 12,903 sequences | **mug, teapot, tea_kettle, noodle_spoon, sandwich_pan, spatula, salad bowl, colander, chopping_board, measuring cup, brushes** | `lit-contact` said annotations were "to be released soon": they are released |
| **EgoDex** | **Egocentric** Vision Pro, 1080p 30 Hz, video "synthesized from multiple cameras" | ARKit joints (~67 incl. hands) with confidence; **no MANO, no object pose, no contact** | 829 h, 194 tasks | Tasks not checked [?] | 2D reprojection may not match the video; poses are in a per-session frame |
| **DexCanvas** | Two third-person cameras (+ 22 mocap) | MANO right hand; object 6-DoF; **simulated per-frame contacts and forces** (RL physics) | 111,857 trajectories, 55.4 M frames, 22 categories, 8 hand shapes | bowl, **pitcherbase**, mayonnaise bottle; the rest are primitives | **Images are not frame-aligned to trajectories** (`trajectory_frame_to_image_index = unavailable`), so images cannot supervise contact directly. Right hand only. |
| **ContactPose** | Static RGB-D (Kinect) | MANO fits + thermal contact maps on the object | 2,306 grasps, 50 participants, 25 objects | bowl, cup, **mug**, **pan**, utah_teapot, water_bottle, wine_glass | Annotation fixes for P31–35 (2021) |
| **GRAB** | No images | MANO + SMPL-X; per-object-vertex contact ids 0–55 | 10 subjects, 51 objects | mug (others not listed) | Use as a grasp prior only |
| **HOGraspNet** | 4 Azure Kinect; one fixed at eye height, not head-mounted | MANO + **per-vertex contact (778×1) in the JSON** + 6-DoF | 1.49 M frames, 99 subjects, 30 objects | YCB-based (not re-opened) | Raw data lost; processed 640×480 crops remain |
| **FPHA** | Egocentric RGB-D | 21 joints from 6 **magnetic sensors (visible on the hand)**; object 6-DoF for a subset only | 100 K+ frames, 45 actions, 26 objects | [?] | Sensors bias the appearance |
| **HInt** | Egocentric (VISOR, Ego4D) + New Days | 2D keypoints + occlusion labels only | [?] | none (no object GT) | 2D evaluation only |
| **Ego-Exo4D** | Aria + exo | 3D/2D hand keypoints (manual or auto); no MANO, no object pose | [?] | none | Heavy access process |
| **AffordPose** | Rendered only (224×224 renders) | Synthetic hand meshes on PartNet objects; affordance labels | 26.7 K interactions, 641 objects, 13 categories | mug, pot, knife, bottle (from file names; partial) | Not real images |

**Checked, nothing new and strong.**
- No 2025–2026 egocentric dataset beyond EPIC-Contact and HRDexDB combines real images, MANO, object pose and kitchen
  objects (two extended searches).
- **EgoDex-R** (in EgoAERO, arXiv 2606.08057): 4.3 M RGB-D frames, MANO, object 6-DoF and contact windows
  [L-2nd]. No release page found [?].
- **EgoPHI** (arXiv 2608.13014): a method that trains on simulated contact and force plus an instrumented-object
  benchmark [L-2nd]. Release not checked.
- **EgoPressure**: head-mounted Azure Kinect, 21 participants, 4.3 M frames, MANO plus pressure on a flat touchpad
  only, no objects [L].
- Unofficial HF mirrors exist for HOT3D, HOI4D, DexYCB and HO-3D (e.g. `LafouCC/hot3d-full`, `UCBProject/DexYCB`,
  `jhoonjwa/ho3d_full`). HO-3D and ARCTIC terms forbid redistribution. Use official sources only.

## 3. Corrections and additions to `lit-contact.md` §4 and `lit-grasp-type.md` §2

1. **EPIC-Contact.** Manual contact exists on only **2,272 central frames, one hand each**. The 62.3 K per-frame rows
   are propagated pseudo-GT. Objects are VLM-scaled templates. RGB frames are only in the 22 GB OneDrive zip.
   HOPformer weights are gated (click-through).
2. **HOT3D.** Hand data is **CC BY-NC-SA**. **The Clips need no sign-up** (HF is not gated); the 14-day links apply
   only to the full VRS set. The Clips total 762 GB. Its objects overlap ours.
3. **TACO.** **CC BY 4.0** (README), not "not stated". Ungated on HF; the egocentric subset is 40 GB.
4. **GigaHands.** Hand and object poses are released, not "soon". CC BY-NC 4.0; not egocentric.
5. **HRDexDB.** Released, CC BY-NC 4.0, 108 GB of human data. Best object overlap; egocentric views unconfirmed.
6. **DexCanvas.** The full release is `Dex-GEM/DexCanvas`: ungated, ODbL. Contacts are simulated and images are not
   frame-aligned. `lit-grasp-type` described only the gated 1 % preview.
7. **OakInk.** Data is CC BY-NC-SA 3.0; the MIT licence covers code only. The annotations need a Google Form.
   **OakInk2** has one egocentric view [L-2nd].
8. **ContactPose.** Needs a **paid IEEE DataPort subscription**.
9. **ARCTIC.** 116 GB cropped / 649 GB full; per-sequence zips; three accounts; a personal, no-sharing licence.
10. **HOI4D.** Helmet Kinect v2 + D455; 2,971 sequences released; hand fits with no reported accuracy.
11. **H2O.** Ego-only and pose-only download modes; ETH academic-only licence.
12. **HO-Cap.** CC BY 4.0 confirmed.
13. **Ego-Exo4D.** Access moved to Lab22.

## 4. Shortlist for our goal, ranked

Goal: egocentric images → per-vertex MANO contact + hand pose, on kitchen objects. Contact on datasets without manual
labels is computed from GT meshes (`lit-contact` §4 recipe: 10 mm, or HOT3D's own 1 cm "in-hand" rule).

| Rank | Dataset | Why | First download | Disk |
|---|---|---|---|---|
| 1 | **EPIC-Contact** | The only **manual** egocentric contact labels, including occluded regions; real kitchens; pot, pan, plate, mug and cup classes; HOPformer baseline + weights | Full bundle zip (contains everything) | 22 GB (≈ 30 GB unpacked [E]); +7.3 GB for the `epic_epoch125` ckpt |
| 2 | **HOT3D-Clips, Aria train** | Head-mounted RGB + 2 mono (stereo-like; fits our optional stereo); mocap-accurate MANO and object GT; wooden spoon, plate, mugs, bowl, coffee pot | 300 of 1,516 Aria train clips + object models; later all Aria train (163 GB) | 32 GB [E] → 163 GB |
| 3 | **TACO, egocentric** | Head-mounted RGB-D; tool-use kitchen objects (pan, plate, spoon, brush, kettle, cup); **CC BY 4.0**, the most permissive here | Ego RGB + Hand_Poses + Object_Poses/Models + ego cams | 40.4 GB (+91.4 GB depth) |
| 4 | **HRDexDB, human** | Best object overlap: saucepan, pots, frying pans, dish rack, brushes, watering cans, cups. MANO meshes + object 6-DoF + masses (also useful for the force stage) | `human/<obj>` for ~12 kitchen objects + `object_6d_pose_v2` + `assets` + metadata | ≈ 20 GB [E] |
| 5 | **ARCTIC, egocentric** | Standard egocentric contact benchmark (HACO, HOPformer); accurate mocap; no object overlap | raw_seqs + meta + splits_json + one subject's cropped zips | ≈ 12 GB [E] → 116 GB |
| 6 | **HOI4D** | Helmet RGB-D in 610 real rooms; mug, bowl, kettle; open download; but weaker GT (interpolated fits) | Mug, Bowl and Kettle categories | [?] (size not stated) |

- **First wave:** ≈ **136 GB** [E] plus HOI4D [?]. Keep ~2× that free for unpacking and caches: ~300 GB on the box
  [E].
- **Later, only if needed:**
  - GigaHands without video (20 GB) for grasp priors on kitchen items;
  - H2O ego mode;
  - DexYCB / HO-3D for comparability with HACO numbers.
- **Skip:**
  - ContactPose (paid);
  - Ego-Exo4D (no object GT; heavy access);
  - EgoDex (no MANO or object GT);
  - DexCanvas images (not aligned);
  - OakInk2 at 2.1 TB until its object list is checked.

Hypothesis [H]: adding HOT3D, TACO and HRDexDB computed contact to EPIC-Contact training improves held-out
EPIC-Contact test F1. Falsified if vertex F1 on the 237 test clips does not rise by more than the seed spread
(3 seeds) over EPIC-Contact-only fine-tuning.

## 5. Owner actions

| Dataset | Action (the agent cannot do these) |
|---|---|
| All MANO-based sets | Register at mano.is.tue.mpg.de and accept the MANO licence (non-commercial). Put `MANO_RIGHT/LEFT.pkl` in the HF store, not in git. |
| EPIC-Contact | Decide on CC BY-NC 4.0 (no form). For the weights: log in to HF and accept the `Sid2697/HOPformer` gate. Provide the HF token as a secret. |
| HOT3D-Clips | Read and accept the HOT3D licence agreement (hand data CC BY-NC-SA). No form for Clips. The full VRS dataset would need an email sign-up at projectaria.com, with links valid 14 days. |
| TACO | Accept CC BY 4.0 (no form). |
| HRDexDB | Accept CC BY-NC 4.0 (no form). |
| ARCTIC | Create ARCTIC, SMPL-X and MANO accounts. Pass the credentials as environment secrets for the download box. Note the licence is personal to the registrant and forbids sharing, so the HF store must stay private. |
| HOI4D | Accept CC BY-NC 4.0 (no form). |
| Optional | H2O: registration, credentials valid 7 days. OakInk: Google Form for annotations. HOGraspNet: Google Form. AffordPose: Google Form. FPHA: form. Ego-Exo4D: Lab22 institutional agreement. ContactPose: paid IEEE DataPort subscription. |

## 6. Sources

**Opened [L]:**
- **EPIC-Contact**
  - huggingface.co/datasets/Sid2697/epic-contact (`README.md`, `DATASET.md`, tree/treesize API);
  - HF API for models/Sid2697/HOPformer and datasets/saber-shiki/epic-contact;
  - OneDrive link: HEAD request → 302 to the viewer (no login redirect).
- **HOT3D**
  - huggingface.co/datasets/bop-benchmark/hot3d (README, `object_models/models_info.json`, `clip_splits.json`, API);
  - huggingface.co/datasets/projectaria/hot3d README;
  - facebookresearch.github.io/hot3d;
  - github.com/facebookresearch/hot3d (README, LICENSE, `hot3d/clips/README.md`);
  - projectaria.com/datasets/hot3d/license.
- **TACO**
  - github.com/leolyliu/TACO-Instructions (README, `data_lists/v1_egocentric_data_available_sequences.txt`);
  - taco2024.github.io;
  - HF API leolyliu/TACO.
- **HRDexDB**
  - huggingface.co/datasets/HRDexDB/HRDexDB (README, `metadata/object_masses.json`, API listings of `human/`);
  - github.com/snuvclab/HRDexDB;
  - snuvclab.github.io/HRDexDB;
  - arxiv.org/abs/2604.14944.
- **ARCTIC**
  - github.com/zc-alexfan/arctic (README, LICENSE, `docs/data/README.md`, `docs/data/data_doc.md`, `bash/assets/urls/*.txt`);
  - arctic.is.tue.mpg.de.
- **HOI4D**
  - hoi4d.github.io;
  - github.com/leolyliu/HOI4D-Instructions (README, `release.txt`);
  - arxiv.org/abs/2203.01577;
  - ar5iv 2203.01577.
- **H2O**
  - h2odataset.ethz.ch;
  - taeinkwon.com/projects/h2o;
  - github.com/taeinkwon/h2odataset (README, `download_script.py` as text).
- **DexYCB**
  - dex-ycb.github.io;
  - github.com/NVlabs/dex-ycb-toolkit (README, `dex_ycb.py`).
- **HO-3D:** github.com/shreyashampali/ho3d README.
- **HO-Cap**
  - irvlutd.github.io/HOCap;
  - github.com/IRVLUTD/HO-Cap README;
  - arxiv.org/html/2406.06843v4;
  - HF JWRoboticsVision/HO-Cap-Dataset (card, API, dataset-viewer first rows).
- **OakInk**
  - HF oakink/OakInk-v1 card;
  - github.com/oakink/OakInk (README, LICENSE);
  - oakink.net.
- **OakInk2**
  - HF kelvin34501/OakInk-v2 card and API;
  - github.com/oakink/OakInk2;
  - oakink.net/v2;
  - arxiv.org/abs/2403.19417.
- **GigaHands:** HF freddie007/GigaHands (README, API object listing).
- **EgoDex:** github.com/apple/ml-egodex.
- **DexCanvas**
  - HF Dex-GEM/DexCanvas (README, `IMAGE_DATA.md`, `NOTICE_ASSETS.md`, API);
  - HF DEXROBOT/Dexcanvas-v0 README.
- **ContactPose**
  - github.com/facebookresearch/ContactPose (README, `docs/doc.md`, `data/object_names.txt`);
  - ieee-dataport.org/documents/contactpose-part-1.
- **GRAB**
  - github.com/otaheri/GRAB;
  - grab.is.tue.mpg.de.
- **HOGraspNet:** github.com/UVR-WJCHO/HOGraspNet (README, `docs/data_structure.md`).
- **FPHA:** guiggh.github.io/publications/first-person-hands.
- **HInt:** github.com/ddshan/hint.
- **Hands (WildHands):** github.com/ap229997/hands.
- **Ego-Exo4D:** docs.ego-exo4d-data.org (annotations, `ego_pose`, getting-started).
- **AffordPose:** affordpose.github.io.
- **EgoPressure:** arxiv.org/html/2409.02224v2.

**Search snippets only [L-2nd]:**
- OakInk2 camera, frame and object counts (arXiv PDF too large to fetch);
- EgoDex-R (EgoAERO arXiv 2606.08057);
- EgoPHI (arXiv 2608.13014).

**Failed:**
- github.com/NVlabs/HO-Cap (404; used IRVLUTD instead);
- research-collection.ethz.ch H2O record (HTTP 500);
- docs.ego-exo4d-data.org/annotations/egopose/ (404; `ego_pose/` worked);
- arxiv.org/html/2403.19417 (404) and the PDFs of 2403.19417 and 2203.01577 (over 10 MB);
- GitHub API for TACO-Instructions (not enabled in this session; raw files worked);
- not attempted: HOI4D OneDrive folder sizes, H2O and HO-3D archive sizes, GRAB sizes, and the HOGraspNet file list
  (all behind registration or interactive OneDrive/Dropbox pages).
