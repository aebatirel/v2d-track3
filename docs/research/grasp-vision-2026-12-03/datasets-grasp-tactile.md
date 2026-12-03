# Public datasets for grasp type and hand pressure / force: verified access facts (2026-12-03)

Scope: the practical facts needed to choose downloads for (a) a grasp-type classifier (Feix/Cutkosky, including
non-prehensile classes) and (b) a hand pressure / force prior, both from egocentric RGB of hands on kitchen objects.
This file adds to `lit-grasp-type.md` §2/§6 and `lit-pressure.md` §2/§4/§7.5 and corrects them; it does not repeat
their method summaries. CPU and web only, $0. Nothing downloaded except API listings, READMEs and LICENSE files, and a
few small metadata samples (three EgoTactile per-clip JSONs, one EgoTouch annotation + pressure grid, the EgoTac-SC
manifest). They sit in the session scratchpad (`.../scratchpad/datasets-gt/`) and nothing from them was executed.

Labels: **[L]** read on the official page, README, LICENSE, dataset card or host API (URL in §5). **[L-2nd]** taken
from the paper, or carried over from `lit-*.md` without my re-opening the dataset page. **[?]** could not verify.
**[C]** arithmetic on [L] numbers. **[I]** my inference.
Sizes are bytes from the host (HF `treesize`/tree API, Dataverse/Zenodo API, HTTP HEAD `content-length`), in GB = 10⁹.

Our objects: pot with stick handle, its lid with strap handle, cups/mugs, dish rack, plates, two ~8 mm wooden boards,
mini dust pan with ring handle, mini brush, water pitcher / watering can, wooden spoon.

## 0. Corrections and additions to the literature reviews

| item | lit review said | verified now |
|---|---|---|
| EgoTactile release format | 162 sensors, newtons; object weights in metadata | Per-clip `data.json` holds **raw 256-channel integers** (`RH.sensor_256`; max 235 / 209 / 100 in 3 files) and **`object_weight: 0`, `object_material: "none"`** in all 3 [L]. The 256→162 map, `object_info.json` and `raw_to_training.py` named in the code README are **not in the repo**; no EgoPressureDiff checkpoint is linked [L]. Weights are only in the paper's appendix (Pot 446 g, Mug 350 g, GlassBowl 273 g, PaintBrush 31 g, WoodenStick 93 g) [L-2nd]. |
| EgoTactile bare-hand subset | usable for transfer | 75 clips (p001, p002, p012 × 25 objects), **no Pot, Mug or GlassBowl**; the kitchenware is in the gloved set only [L]. Gloved set has 11 participants (p001–p011) × 63 objects = 693 clips [L]. Release video is 15 FPS (capture 30 fps) [L]. |
| EgoTac-SC sensor | "264 force sensors" per glove | 60 finger + 72 palm = **132 force channels per hand** (264 for both hands); bend channels dropped [L-2nd, appendix B]. |
| EgoTac code / weights licence | not read | HF model card **Apache-2.0**, not gated, two checkpoints of 0.934 GB each [L]. GitHub repo has **no LICENSE file** [L]. Weights README says the checkpoints contain a fine-tuned DINOv2 backbone and points to `docs/THIRD_PARTY_REVIEW.md`, which is not in the repo [L]. |
| HOPE licence | not checked | Code, checkpoint and release data **CC BY-NC 4.0**. Requires HaWoR (**CC BY-NC-ND 4.0**), DINOv3 (DINOv3 License) and MANO [L]. |
| DexCanvas | HF `DEXROBOT/DexCanvas`, gated, v0.1 = 1 % preview | Moved to **`Dex-GEM/DexCanvas`**: **not gated**, licence **ODbL 1.0**, **957.5 GB** full release (68.3 GB trajectory Parquet + 889.1 GB images). Its 32 `action_label` values are tagged `annotations_creators: machine-generated`; forces are simulated [L]. |
| OpenTouch | tactile only | Also a **grasp-type set**: every clip has a `grip_type` from 29 GRASP-taxonomy types, labelled by GPT-5 and about 90 % correct on human check [L-2nd]. Total **21.09 GB**; the three `home_kitchen` scenes are **1.80 GB** [L]. No licence in the repo or on the page [L]. |
| EgoTouch | head camera | Files are named `chest.mp4` + `left.mp4`/`right.mp4`, while the paper says head-mounted [L / L-2nd]; viewpoint [?]. Pressure is **normalised 0–1** on a 21×21 grid (217 valid cells), raw max 64 [L]. HF now has 1,933 episodes and 213 tasks (paper: 1,891 / 208) [L]. |
| ManipulationKinodynamics | archive on core-cloud | Share link **unreachable** from here (curl TLS connect error; WebFetch 503) [L attempt]. The Stage C margin-model plan depends on it. |
| HOGraspNet objects | 30 (22 YCB + 8) | List from `scripts/config.py`: mug, bowl, plate, spoon, knife, spatula, wine_glass, disk_lid, master_chef_can, … [L]. No pot, pan, board, brush or pitcher. |
| Yale CSV | grasp + opposition + power | It also has object A/B/C dimensions (cm) and **Mass (g)** per instance [L, dataset PDF Table 2]. |
| New 2025–26 sets | — | **TouchScale** (500 h, gated-auto, CC BY-NC, 193 objects incl. pitchers, boards, brush, rack tray); **HRDexDB** (pots, pans, dish rack, watering cans, brushes; masses; grasp labels promised but not yet in the metadata) [L]. |

## 1. Grasp-type datasets

| dataset | host / id | access | licence (data; code / weights) | size; smallest useful subset | view, modality | grasp labels (how made) | scale | overlap with our objects (weights?) | caveats |
|---|---|---|---|---|---|---|---|---|---|
| **Hands23** | zip `fouheylab.eecs.umich.edu/~dandans/projects/hands23/data/hands23_data.zip`; weights `.../model_weights/model_hands23.pth`; code `github.com/EvaCheng-cty/hands23_detector` (README: "official") [L] | open `wget` [L]; from here the host **fails TLS verification**; project page 503 [L attempt] | data **CC BY-NC 4.0**, forced by VISOR; "non-commercial research", users accept the source datasets' terms [L supp. datasheet]; code MIT [L]; weights: no separate licence [L] | single zip, size [?]; weights size [?]. SAM masks are generated locally with SAM ViT-H [L] | mixed: EPIC VISOR egocentric + COCO / New Days / Articulation third-person [L-2nd] | 7 Cutkosky-based classes incl. NP-Palm, NP-Fingers (crowd, hierarchical) [L-2nd] | 257 K images, 401 K hands, about 65 K hands with grasp labels [L-2nd] | EPIC kitchens: pans, plates, spoons, boards likely [I]; no weights | no per-dataset subset download; size must be measured from the GPU box |
| **HOGraspNet** | `github.com/UVR-WJCHO/HOGraspNet`; data on Dropbox [L] | **Google form** `forms.gle/UqH15zN2PiBGQDUs7` returns a URL zip [L] | "academic research only … non-commercial … not redistribute, modificate" [L]; no top-level code LICENSE [L] | total [?]. `download_data.py --type 3` = labels only; `--subject small` = 5 subjects; `--type 0` = crops + labels + masks [L] | third-person 4-camera rig, RGB-D [L-2nd] | 28 Feix types (instructed); 3 per object [L config, L-2nd] | 1.49 M frames, 99 subjects [L-2nd] | mug, bowl, plate, spoon, spatula, disk_lid, knife, wine glass [L]; weights not given [?] | raw full-res data lost; processed only [L]. Built on the Korean AI-Hub data [L] |
| **Yale Human Grasping** | `eng.yale.edu/grablab/humangrasping/` [L] | **web form** (name, email, purpose, research-only checkbox) [L] | CSV **CC BY 4.0**; code MIT; video and images © authors, research only, ask before redistributing [L] | [?] (did not open the post-form listing) | head camera, fisheye, 640×480 [L-2nd] | Feix 33 + "no grasp"; OppType; Power / Intermediate / Precision; one trained rater per segment [L PDF] | 27.7 h, 18,210 instances (11,539 with grasp) [L PDF] | housekeeping + machine shop; per-instance mass (g) and dimensions [L]; pots / brooms [?] | form uses the old Parse JS backend, and the page carries an "Error querying download link" message [L]; may need the contacts listed on the page |
| **MeganePro MDS1** | Harvard Dataverse `doi:10.7910/DVN/1Z3IOM` v1.2 [L] | **open**, 0 restricted files [L] | **CC BY 4.0** (terms of use) [L] | 240.1 GB, 244 files (162.7 GB mp4, 77.3 GB .mat); per subject 4.7–6.2 GB → **one subject ≈ 5 GB** [L] | Tobii glasses scene camera 1920×1080, 25 fps + gaze, sEMG [L-2nd] | 10 Feix types; instructed by speech, onsets realigned to sEMG; original and realigned labels both kept [L-2nd] | 45 subjects (30 able-bodied, 15 amputees) [L] | mug, plate, bottle, can, jar, knife, fork [L-2nd]; no weights | static grasp repetitions, not free manipulation |
| **UT Grasp v1/v2** | Google Drive folders linked from `cai-mj.github.io/project/visual_grasp_analysis` [L] | open link; folder listing needs a Google sign-in from here [L attempt] | not stated [L] | [?] | GoPro head camera [L-2nd] | 17 Feix + non-grasp, instructed [L-2nd] | 5 subjects × 5 object sets [L-2nd] | desktop daily objects; list [?] | — |
| **EPIC-KITCHENS affordance** (Yu 2023) | `github.com/zch-yu/epic-affordance-annotation` [L] | open | repo: no LICENSE [L]; EPIC-KITCHENS **CC BY-NC 4.0** [L] | CSVs 3.26 + 0.36 MB [L]; frames via `epic_downloader.py` per participant, size [?] | egocentric | 6 grasp codes per clip, propagated [L-2nd] | 18.5 K + 2.1 K rows [L-2nd] | EPIC kitchen nouns [I] | per clip, not per hand / frame |
| **FPHA grasp labels** (Kim 2021) | none | — | — | no release link in the paper; none found [L-2nd / ?] | egocentric RGB-D | Feix-based + no-object types | — | — | not available |
| **OpenTouch** (as grasp set) | see §2 | gdown | not stated | labels zip 0.46 MB + `home_kitchen_p1–p3` 1.80 GB [L] | Aria egocentric, gloved right hand | `grip_type`, 29 GRASP types, **GPT-5** on 3 frames per clip, ~90 % correct [L-2nd]; used as a label column in `build_label_data.py` [L] | 2,900 clips [L-2nd] | home kitchen scenes; example "Instant Pot lid" [L-2nd] | per clip; glove hides the fingers |
| **DexCanvas** | HF `Dex-GEM/DexCanvas` [L] | **open** [L] | **ODbL 1.0**; hand URDFs carry MANO terms [L] | 957.5 GB; `data/` Parquet 68.3 GB; `metadata/` 2.2 MB [L] | 2 third-person cameras; images match trajectories per capture, not per frame [L] | 32 `action_label` (palmar pinch, prismatic, lateral, sphere, tripod, writing tripod, ring, distal, index extension …), instructed, `machine-generated` tag [L] | 111,857 trajectories, 55.4 M frames, 22.2 M JPEGs [L] | bowl, pitcher base [L]; masses [?] | simulated contact forces (N) [L] |
| **HRDexDB** (new, 2026) | HF `HRDexDB/HRDexDB` [L] | **open** [L] | **CC BY-NC 4.0** [L] | 1.57 TB; `human/` 108.4 GB; `metadata/` 0.53 MB [L] | multi-view + egocentric RGB; MANO meshes [L] | 23 Feix types in the paper, "will release"; **no grasp column** in `episodes.parquet` yet [L] | 3.2 K trials, 100+ objects [L] | **grey_pot, brass_pot, saucepan, 2 frying pans, wood_dish_rack, 2 watering cans, 3 brushes, cups, bowls**; masses for 76 / 102 objects [L] | watch for the grasp labels; human-hand bare or gloved [?] |
| **YCB-Affordance** | `github.com/enriccorona/YCB_Affordance` [L] | Google Drive | "released only for research purposes" [L] | grasps 3.83 GB, models 0.49 GB (+ optional YCB-Video) [L] | RGB scenes **without hands** | Feix 33 on 367 hand-annotated grasps, transferred to 133,936 frames [L] | 58 YCB objects | YCB mug, bowl, pitcher, spatula [I] | pose priors only; no hand appearance |
| **GUN-71** | author page | — | — | page HTTP 520 twice; no download found [?] | chest RGB-D | 71 classes | 12 K images [L-2nd] | — | unavailable |

No other 2024–26 egocentric set with released per-hand grasp-type labels was found besides OpenTouch (and HRDexDB once
its labels appear). HF dataset search for "grasp type / taxonomy" returned nothing [L].

## 2. Tactile / pressure / force datasets and models

| dataset | host / id | access | licence | size; smallest useful subset | view; hand in video | sensor, units, rate, sync | scale | overlap (weights?) | caveats |
|---|---|---|---|---|---|---|---|---|---|
| **EgoTactile** | HF `HustleHard/EgoTactile`; code `github.com/Russell-Zeng/EgoTactile` [L] | **open** [L] | **CC BY-NC 4.0**; code: no LICENSE [L] | **5.476 GB** (768 mp4 5.20 GB + 769 JSON 0.27 GB); gloved 4.93 GB, bare 0.55 GB; **9 kitchen-like objects 0.67 GB** [L C] | head / neck 1280×720, 15 FPS release; gloved set + bare-hand set [L] | glove 162 locations, 0–350 N, ~17 Hz, held to 15 Hz [L]; release = raw `sensor_256` per frame [L] | 12 participants, 63 objects, 768 clips [L] | **Pot 446 g, Mug 350 g, GlassBowl 273 g, PaintBrush, ShoeBrush, WoodenStick, Sponge** (weights in the paper only) [L / L-2nd] | units and channel map undocumented in the release; green screen [L] |
| **EgoTac** (model) | HF `wkzhang/EgoTac`; code `github.com/Mr-Zwkid/EgoTac` [L] | **open** [L] | **Apache-2.0** (card); code no LICENSE [L] | `egotac_base_h4.pt` 0.934 GB (+ h1 0.934 GB) [L] | any egocentric RGB | outputs force + contact on 2 × 778 MANO vertices [L] | — | — | DINOv2 inside; MANO only for rendering [L] |
| **EgoTac-SC** | HF `wkzhang/EgoTac-SC` [L] | **open** [L] | **Apache-2.0** [L] | **458.25 GB** in 45 stored ZIPs (~10.2–10.7 GB; last 4.09 GB); +427 GiB to extract [L] | ZED 2i head, 1080p 30 FPS; gloved [L-2nd] | 132 force channels per hand, linearly resampled, mapped to MANO vertices; units N; calibration procedure [?] [L-2nd] | 857 sequences, 3.9 M frames, 24 environments incl. kitchens [L / L-2nd] | object list not published [?] | sequence names are timestamps, so no kitchen subset can be chosen before download [L] |
| **TouchScale** (new) | HF `2077AIDataFoundation/TouchScale`; code `github.com/phai-lab/touchscale` [L] | **HF gate, auto-approve** (account needed) [L] | **CC BY-NC 4.0** (tag); code MIT, `n0-vtla/` CC BY-SA 4.0 [L] | **1.085 TB**: 430 WebDataset tars (avg 2.46 GB) [C]; previews 26.1 GB; meshes 2.35 GB; **`metadata/` 5.5 MB** (episodes, objects, glove geometry) [L] | head RGB-D (Orbbec) + 2 wrist cameras, 30 Hz; **gloved** [L / L-2nd] | Tachin glove, **880 taxels / hand**, 0.2–30 N/cm², 0.05 N/cm² resolution, 50 / 100 Hz [L-2nd]; README says normal + shear, paper says normal [L] | ~500 h, ~20 participants, ~2 K tasks [L-2nd] | **bowl, ceramic mug, cleaning brush, cutting board, thick wooden board, measuring and water pitchers, ladle (wooden handle), draining rack tray, plates, teaspoon, travel mug, tongs** [L]; weights [?] | card unreadable until the gate is accepted |
| **OpenTouch** | `github.com/OpenTouch-MIT/opentouch`; 27 Google Drive files [L] | open (gdown) [L] | **not stated** in repo or page [L] | **21.09 GB**; kitchen 1.80 GB; labels 0.46 MB [L] | Aria 1408², 30 Hz; gloved right hand [L-2nd] | FPC glove 169 taxels; sync 30 Hz, ~2 ms; no per-taxel physical calibration [L-2nd] | 5.1 h, 2,900 clips, 14 environments [L-2nd] | kitchen scenes [L] | HOPE trains on it |
| **HOPE** (model) | `github.com/subin6/hope` [L] | open (Google Drive) | **CC BY-NC 4.0**; HaWoR CC BY-NC-ND; DINOv3 licence; MANO [L] | checkpoint tar 1,269,760 bytes (HEAD) [L]; release files ~1.1 GB [L] | monocular video | kPa on MANO vertices [L-2nd] | — | — | small tar; completeness [?] |
| **EgoTouch / TouchAnything** | HF `zhouzhoujy/EgoTouch` [L] | **open** [L] | **none stated** (no card) [L] | **88.51 GB**; `chest.mp4` + pressure for all 22.4 GB; **12 kitchen tasks (62 episodes) 1.46 GB** [L C] | ego + 2 wrist; JQ glove [L-2nd] | 21×21 grid per hand, 217 valid cells, normalised 0–1 (raw max 64), baseline-corrected [L] | 1,933 episodes, 213 tasks [L] | cook, wash_cup, brew_and_pour_tea, hold_teapot, kettle [L]; no weights | not calibrated |
| **PressureVision** | `github.com/facebookresearch/PressureVision` (archived), Dropbox [L] | open | **MIT** (data + code) [L] | small set 140 GB at 3 FPS; full 960 GB [L] | 4 overhead cameras; bare hand | Sensel pad | 36 people [L] | flat pad only | exocentric |
| **PressureVision++ / ContactLabelDB** | `github.com/pgrady3/pressurevision2` [L] | weights Dropbox | MIT [L] | weights `paper_29.pth`; data **not hosted** [L] | exo webcams | pad + weak labels | — | 106 objects, fingertip contact only [L-2nd] | — |
| **EgoPressure** | Google Drive "Pre-Release" from `yiming-zhao.github.io/EgoPressure/` [L] | open link | **none for data** (site template CC BY-SA) [L] | [?] | head + 7 Kinects; bare | Sensel pad | 21 people, 5 h [L-2nd] | pad only | PressureFormer "coming soon"; the ETH Research Collection link is a master's thesis, not the data [L-2nd] |
| **ActionSense** | `action-sense.csail.mit.edu` → `data.csail.mit.edu/ActionNet/` [L] | open HTTPS | **CC BY-NC-SA 4.0** [L] | wearable HDF5 19 files **39.06 GB**; first-person video 17 mp4 **216.9 GB** [L HEAD] | Pupil Core first person; gloved (S00–S05) | ~682 taxels per hand, no fingertips, postal-scale calibration [L-2nd] | 10 subjects [L-2nd] | kitchen: peel, slice, jar, set table, dishes [L] | **S06–S09 wore no tactile gloves** [L] |
| **STAG** | `github.com/Erkil1452/touch`, data `humangrasp.io` [L] | open (site not opened) | custom research-only licence [L] | [?] | not egocentric | 548-sensor glove | 26 objects [L-2nd] | [?] | images "for illustration only" [L] |
| **ManipulationKinodynamics** | `github.com/jrl-umi3218/ManipulationKinodynamics` → `mycore.core-cloud.net` share [L] | **link unreachable** [L attempt] | **none stated** [L] | [?] | no video | per-finger 3-D force, mass, inertia, μ, contact points, AHRS kinematics, SI units [L README] | 193 experiments [L] | instrumented box, bottle, mug [L-2nd] | needed for the margin model |
| **PiMForce** | `pimforce.hcitech.org` → Dropbox folder [L] | open | not stated [L] | [?] | **no video** | pressure glove + sEMG | 21 subjects [L] | — | — |
| **ADL-21** | Zenodo `4607289` [L] | open | **CC BY 4.0** [L] | `dataset.mat` 49.5 MB [L] | no video | Tekscan 4256E; raw kPa (725 columns incl. gaps), grip force N, 18 regions; 50 Hz [L / L-2nd] | 22 subjects × 21 ADLs [L] | bottle pour, glass, spoon, knife, fork [L-2nd] | — |
| HOForce / EgoMyo / TouchSight (TwinTouch-20H) | HF Space `fnoi16wjhui/HOForce` = project page + preprint only [L] | — | — | no data released [L / ?] | — | — | — | — | not available |

## 3. Shortlists

**Grasp type**, ranked by usefulness for egocentric kitchen frames:
1. **Hands23 (data + `model_hands23.pth`)**. The only real-image set with non-prehensile classes and released weights.
   - First download: the weights (zero-shot on our crops), then the single zip.
   - Size [?]: measure with `curl -I` from the GPU box, because this sandbox fails TLS on the host.
   - CC BY-NC 4.0.
2. **HOGraspNet**, for the Feix heads.
   - First: `--type 3` (labels) for all subjects, then `--type 0 --subject small` (5 subjects, crops + labels + masks).
   - Size [?]; the README gives none.
   - Academic, non-commercial; Google form.
3. **OpenTouch**. Egocentric, in the wild, kitchens, 29 GRASP types per clip. Labels are GPT-5 (about 90 % correct) and
   the right hand wears a glove.
   - First: labels zip (0.46 MB) + 3 `home_kitchen` HDF5 = **1.80 GB**.
   - Licence unknown; ask before use.
4. **Yale** (test set).
   - First: the CSV (CC BY 4.0, with mass), then only the videos the CSV points to.
   - Size [?]; form.
   - Open fallback test set with no form: **MeganePro**, one subject ≈ 5 GB, CC BY 4.0.
   - Watch: **HRDexDB** grasp labels (pots, pans, dish rack, watering cans).

**Pressure / force prior**, ranked:
1. **EgoTactile**. Real kitchenware grasps (pot, mug, bowl, brushes) with weights from the paper; the only set with a
   bare-hand subset.
   - First: everything, **5.48 GB**, or the 9 kitchen-like objects, 0.67 GB.
   - CC BY-NC 4.0, open.
   - Units and channel map must come from the authors.
2. **EgoTac**. Weights `egotac_base_h4.pt` (**0.93 GB**, Apache-2.0, open) for the zero-shot prior.
   - Add one EgoTac-SC part (**4.09 GB**, part 45) only to test fine-tuning.
3. **TouchScale**. Largest, the best object overlap (pitchers, boards, brush, rack tray, mugs, bowls), calibrated range
   in N/cm².
   - First: `metadata/` (5.5 MB) to pick kitchen episodes, then about 10 shards ≈ **25 GB** [C].
   - CC BY-NC 4.0; HF gate.
4. **ManipulationKinodynamics**. Tiny and the only measured finger forces with mass, μ and motion (needed for the
   margin model, H1 / H4).
   - Link dead from here; owner must ask the authors.
   - Fallback for scale checks: ADL-21 (49.5 MB, CC BY 4.0, kPa + N grip force, no video).

**Disk for the first wave** [C]:
- Grasp: ≥ 1.8 GB known, plus the Hands23 zip and the HOGraspNet subset (unknown).
- Force: 5.48 + 0.93 + 4.09 + ~25 ≈ **36 GB**.

## 4. Owner actions

These need the owner (forms, accounts, licence decisions); an agent cannot do them.

| dataset | action | route |
|---|---|---|
| all non-commercial sets | Decide whether CC BY-NC / academic-only terms fit challenge use and submission. NC or research-only: Hands23, HOGraspNet, EgoTactile, TouchScale, HRDexDB, HOPE (+ HaWoR NC-ND), EPIC, ActionSense (NC-SA), Yale video, YCB-Affordance, STAG. Permissive: EgoTac model + EgoTac-SC (Apache-2.0), DexCanvas (ODbL), MeganePro, ADL-21, Yale CSV (CC BY 4.0), PressureVision (MIT). | owner decision |
| HOGraspNet | Fill the form (name, affiliation, purpose); it returns the URL zip for `assets/urls`. | `https://forms.gle/UqH15zN2PiBGQDUs7` |
| Yale | Fill the form (name, email, purpose, research-only checkbox). If it errors, write to the contacts listed on the same page. | `https://www.eng.yale.edu/grablab/humangrasping/` |
| TouchScale | Log in to HF and accept the gate (auto-approval); put an HF read token on the GPU box as a secret. | `https://huggingface.co/datasets/2077AIDataFoundation/TouchScale` |
| EgoTactile | No form. Ask the authors for the 256→162 channel map, units / calibration, and `object_info.json` (weights). | issue on `github.com/Russell-Zeng/EgoTactile`; or the correspondence address on `egotactile.github.io` |
| OpenTouch | Ask for the data licence (none published). | issue on `github.com/OpenTouch-MIT/opentouch` |
| EgoTouch | Ask for the licence (no dataset card). | HF discussion tab on `zhouzhoujy/EgoTouch` |
| ManipulationKinodynamics | Ask for a working link and the licence. | issue on `github.com/jrl-umi3218/ManipulationKinodynamics` |
| HOPE / OpenTouch backbone | Request DINOv3 weights (Meta approval) if HOPE is used. | `ai.meta.com/resources/models-and-libraries/dinov3-downloads/` |
| MANO | Register (HOPE, EgoTac rendering, HOGraspNet visualisation). | `mano.is.tue.mpg.de` |
| Hands23, EgoTac, DexCanvas, MeganePro, HRDexDB | No form. Check the Hands23 host from the GPU box. | — |

## 5. Sources

**Opened [L]:**
- **Hugging Face API** (`/api/datasets|models/<id>`, `/tree`, `/treesize`, raw README):
  - `HustleHard/EgoTactile`, plus 3 per-clip JSONs;
  - `wkzhang/EgoTac`, `wkzhang/EgoTac-SC`, plus `aether_v1/manifest.json`;
  - `Dex-GEM/DexCanvas`, plus LICENSE, NOTICE_ASSETS.md, IMAGE_DATA.md, DATA_SCHEMA.md;
  - `2077AIDataFoundation/TouchScale` (API listing only; the card is gated);
  - `zhouzhoujy/EgoTouch`, plus one `manual_contact_annotation.json` and one `pressure_grids.npz`;
  - `HRDexDB/HRDexDB`, plus the datasets-server rows of `episodes` and `cameras`;
  - Space `fnoi16wjhui/HOForce`.
- **GitHub** README / LICENSE / file tree, via `raw.githubusercontent.com` and blobless `git clone` + `ls-tree`
  (the GitHub API was refused): Russell-Zeng/EgoTactile, Mr-Zwkid/EgoTac (+ data / asset / weights docs),
  subin6/hope (+ docs/data.md), OpenTouch-MIT/opentouch (+ download script, build_label_data.py),
  EvaCheng-cty/hands23_detector, ddshan/hands23_data.pre_release, UVR-WJCHO/HOGraspNet (+ config.py),
  zch-yu/epic-affordance-annotation, enriccorona/YCB_Affordance, facebookresearch/PressureVision (+ downloader.py),
  pgrady3/pressurevision2, Erkil1452/touch, jrl-umi3218/ManipulationKinodynamics, delpreto/ActionNet,
  phai-lab/touchscale.
- **Project and download pages:**
  - egotactile.github.io, opentouch-tactile.github.io, touch-scale.github.io, snuvclab.github.io/HRDexDB;
  - yiming-zhao.github.io/EgoPressure, pressurevision.github.io, pimforce.hcitech.org;
  - action-sense.csail.mit.edu (index + data.html, plus HEAD on the `data.csail.mit.edu` files);
  - www.eng.yale.edu/grablab/humangrasping/ (+ BullockFeixDollarDataset.pdf);
  - cai-mj.github.io/project/visual_grasp_analysis, epic-kitchens.github.io.
- **Archive APIs:** Harvard Dataverse API `doi:10.7910/DVN/1Z3IOM`; Zenodo API `4607289` (+ "Dataset description.pdf").
- **Google Drive HEAD** (`content-length`): OpenTouch × 27, HOPE checkpoint, YCB-Affordance × 2.

**Via papers [L-2nd]:**
- arXiv HTML / abstracts: 2512.16842 (OpenTouch), 2606.09243 (EgoTactile), 2608.15060 (EgoTac), 2610.10288
  (TouchScale), 2605.13083 (TouchAnything), 2604.14944 (HRDexDB), 2609.20414, 2611.09129, 2610.39076, 2611.23871,
  2611.34224, 2410.23629.
- Kim 2021 PDF (2109.03783); Hands23 NeurIPS paper + supplement; UT Grasp THMS 2017 PDF.
- PMC7010656 (MeganePro) and PMC8068022 (ADL-21) via WebFetch; lit-grasp-type.md / lit-pressure.md for facts not
  re-opened.

**Failed:**
- `fouheylab.eecs.umich.edu`: TLS "unable to get local issuer certificate" via the proxy; WebFetch 503. Hands23 sizes
  unknown.
- `mycore.core-cloud.net` (ManipulationKinodynamics): curl TLS connect error (exit 35); WebFetch 503.
- `gregrogez.net` GUN-71 page: HTTP 520.
- Google Drive folder listings (UT Grasp, EgoPressure): sign-in wall.
- OpenTouch `final_annotation.zip` GET: Google 503 (HEAD had worked); not retried.
- ETH Research Collection: 500 via curl (WebFetch showed it is a thesis record).
- GitHub REST API for all repos: "access not enabled for this session".
- HF datasets-server `filter` on HRDexDB: index loading.
- Not opened on purpose: the Yale download listing behind the form, and the HOGraspNet form.
