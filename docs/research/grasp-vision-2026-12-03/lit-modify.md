# Modify or replace: contact, grasp type and grip force on a known, tracked mesh (review, 2026-12-04)

Provenance: written on 2026-12-04 by a research sub-agent of this session, from the sources it lists. Its [L] marks mean
that the sub-agent opened the source; the main session has not re-opened each one. Re-check a source before acting on
a number from it.

Desk review only: no model was run and no weights were downloaded. Builds on `lit-contact.md`, `lit-grasp-type.md`
and `lit-pressure.md`.
- [L] = opened this session; [prev] = opened only by those reviews; [I] = inference; [H] = hypothesis with its
  falsifying experiment; [E] = estimate.
- Licences are quoted as the repository writes them, or "none stated".

**Bottom line [I].**
- C1 (ii) (49 % within 10 mm) has three candidate causes, not yet separated:
  - the WiLoR finger pose;
  - HACO spreading contact (82 merged contacts per frame);
  - the translation-only fit.
- A CPU diagnostic on existing outputs separates them (H1).
- Two released options deserve one cheap trial each:
  - FAH's contact head;
  - an articulated test-time fit with penetration, normal and stereo terms.
- Force stays physics-first. The strongest human prior is grip tracking load at a ratio of about 2–3.

## 1. Contact on a known mesh and pose

| method | URL opened | code, licence | contact definition | what it changes for us |
|---|---|---|---|---|
| ContactOpt (CVPR 2021) | github.com/facebookresearch/ContactOpt | "released under the MIT License"; archived 2025-08 [L] | ±2 mm, 2 mm penetration allowed [prev] | articulated MANO fit (15 PCA) to a given mesh; `run_user_demo.py` takes custom pairs [L]. Replaces our translation-only fit |
| GraspTTA (ICCV 2021) | ar5iv.labs.arxiv.org/html/2104.03304; github.com/hwjiang1510/GraspTTA | weights (ObMan); licence none stated [L] | < 5 mm; candidates within 1 cm [L] | self-consistency loss: the object contact map implied by the hand vs ContactNet's, plus penetration. On HO-3D, contact 86.6 → 92.3 %, simulated displacement 4.98 → 3.80 cm, penetration slightly up [L]. A usable fit term [I] |
| CPF (ICCV 2021) | github.com/lixiny/CPF | licence none stated [L] | 17 palm anchors, 20 mm springs [prev] | the 17 regions match our planned output; GEO runs only on its own dumped predictions [L] |
| GeneOH Diffusion (ICLR 2024) | github.com/Meowuu7/GeneOH-Diffusion | weights; "MIT LICENSE" [L] | paper not opened | sequence denoiser given the object (GRAB, TACO, HOI4D) [L]; a GPU option for temporal consistency [I] |
| CHOIR (arXiv 2605.20992) | arxiv.org/html/2605.20992v2 | no code found [L] | ≤ 2 cm **and normals within a 60° cone** | weighted contact to object anchors (10³), one-sided penetration with a 5 mm dead zone (500), temporal terms. HO3D penetration 4.6 % vs HOLD 17.7 % [L] |
| Beyond Rigid Hands (arXiv 2611.31950) | arxiv.org/abs/2611.31950 + project page | "Code soon" [L] | 1 mm | seats the hand on the object, then deforms the skin: "more than doubles" skin contact, pose nearly unchanged [L] |
| **FAH** (arXiv 2611.07711, released 2026-10-31) | arxiv.org/html/2611.07711; github.com/noahcao/FAH | code "Apache 2.0, except upstream files…"; weights "for research and non-commercial use"; needs SAM 3D Body config [L] | 400 surface points → 778 MANO vertices; 5 / 10 / 20 / 35 mm; no object at inference [L] | **drop-in for HACO.** HOT3D F1 0.80 vs HACO 0.58; frame flag 0.98 vs 0.82 [L]. FAH trains on HOT3D training sequences, HACO does not [I] |

H-gate (distance gate, rigid ICP variant) is already pre-registered in `scripts/score_gate.py`. These hypotheses add to
it [H]:
- **H1 (bottleneck).** The pose, not the contact classifier, limits C1 (ii).
  - Test: per frame, select as many vertices as HACO marks, but the ones nearest the mocap surface after the fit (an
    oracle ceiling). Diagnostic only, on the 5 registered holds.
  - Falsified if the oracle share is ≥ 0.80 while HACO's stays 0.49.
- **H2 (normal gate).** CHOIR's 60° normal test added to gate10 raises LP feasibility.
  - Falsified if it does not exceed gate10 on the H-gate test split.
- **H3 (articulated fit).** Fitting pose, rotation and translation beats translation only.
  - Terms: stereo anchors, ±2 mm contact, signed-distance penetration, GraspTTA consistency, smoothness.
  - Falsified if the 5 mm placement share rises by < 0.10 on a new pre-registered split.

## 2. Fine-tuning a HACO-type head on our weak labels

Facts [L] (github.com/dqj5182/HACO_RELEASE, `docs/data_train.md`, `data/DexYCB/dataset.py`;
arxiv.org/html/2505.11152v2):
- **Code:** `train.py --backbone …`, 12 backbones from ViT-H (HaMeR initialisation) to ResNet-18.
- **Licence:** `LICENSE` reads "Attribution-NonCommercial 4.0 International". It is not ND, so non-commercial
  fine-tunes may be shared; MANO terms still apply [I].
- **Data interface:** one `dataset.py` per dataset, returning the crop (`bbox_ho`) and `contact_h` from
  `{sample_id}.npy`. No label scripts and no custom-dataset guide.
- **Labels and training:**
  - labels: 10 mm Trimesh proximity; right hand only;
  - loss: VCB + 0.1 regularisation + smoothness;
  - optimiser: AdamW 1e-5, batch 24, 10 epochs on one A6000; ViT-H needs about 26 GB.

**Mapping:**
- SMPL-X → MANO: the official `MANO_SMPLX_vertex_ids.pkl` from smpl-x.is.tue.mpg.de (github.com/vchoutas/smplx,
  "non-commercial scientific research") [L].
- SOMA-X:
  - the hand layer has 2,859 / 718 / 134 vertices and "interoperability with user-supplied MANO models" through
    per-backend sparse barycentric matrices;
  - the direction of the matrices and any SOMA→MANO export are undocumented; Apache 2.0
    (huggingface.co/nvidia/SOMA-X; nvlabs.github.io/SOMA-X/stable/model_card.html) [L].
- **No published SOMA→MANO map was found.**
  - [I] Build a one-off rest-pose nearest-surface map after aligning the joints, and check it by a round trip of
    synthetic contact patches.
  - Or use FAH's fit, which also outputs MHR-Hand, the backend behind Track 2's data [L/I].

**Recipe [I].**
1. Labels: SOMA-X hand vertices within 10 mm of the scan, mapped to the 778 MANO vertices.
2. Crops: the existing Hands23 detections on Track 2.
3. Train on 20 episodes; hold out 10.

- **H4.** Fine-tuning raises held-out Track 2 vertex F1 by ≥ 0.05 without lowering the Track 3 placement share.
  - Falsified otherwise.
  - Risks: the domain is exocentric, and the reconstruction imposes part of the contact.

## 3. Stereo or multi-view hand mesh

| method | URL opened | code, licence | relevance |
|---|---|---|---|
| HandQuery (arXiv 2611.36369) | arxiv.org/abs/2611.36369; github.com/ReconWorldLab/handquery | "released under the Apache-2.0 License"; weights on HF [L] | uncertainty-weighted multi-view MANO fit from per-view 2D predictions; inputs sized by camera count; shown with 4–8 views, 2 unverified [L] |
| POEM-v2 (TPAMI 2025) | github.com/JubSteven/POEM-v2 | README "non-commercial scientific research" vs sidebar "Apache-2.0" [L] | any calibrated overlapping views; right hand only [L] |
| MEgoVista (arXiv 2609.16684) | arxiv.org/html/2609.16684v1 | no code [L] | **closest to our rig**: WiLoR/HaMeR per frame, plus reprojection, a stereo wrist-depth term, a finger anchor, smoothness and joint-limit barriers. PA-MPJPE 4.3 mm vs HaWoR 16.3 (own mocap) [L] |
| FAH | as §1 | as §1 | fitting MANO to predicted dense points beats its own parameter head: HOT3D PA-MPVPE 4.09 vs 6.79 mm [L] |

- **H5.** An MEgoVista-style CPU fit of MANO (WiLoR start) to the 2D keypoints of both stereo views and the colour
  view beats placement B.
  - Falsified if the within-10 mm share and the confirmed thumb share each change by < 0.05.

## 4. Grasp type

- **Hands23 is trainable** [L]:
  - `trainval.py` (Detectron2) on COCO-format `train.json` / `val.json`; an 8-GPU example; "MIT license"
    (github.com/EvaCheng-cty/hands23_detector).
  - Its data repo (github.com/ddshan/hands23_data.pre_release) states no licence; [prev] gives CC BY-NC 4.0.
  - [I] Cheapest: refit only the grasp MLP (1024-1024-8 [prev]) on frozen ROI features, using our labelled crops and
    Track 2 power / hook / wrap.
- **HOGraspFlow** (arxiv.org/html/2509.16871; github.com/YitianShi/HOGraspFlow; licence none stated) [L]:
  - a 33-way head on DINOv2 + MANO features reaches 91.4 % on HOGraspNet validation;
  - with oracle contact only, 78.5 %.
  - [I] Contact alone is not enough, and the objects are seen in training.
- No new 2025–26 egocentric Feix dataset was found. Yale, MeganePro and UT Grasp remain [prev].
- **H6.** Refitting the head raises power-class accuracy on held-out episodes of our crops by ≥ 10 points over
  zero-shot.
  - Falsified otherwise.

## 5. Grip force

- **Vision force validated on real objects: yes, weakly.**
  - HOForce (arxiv.org/html/2611.23871; no code or licence stated) [L] scored 32 sequences against PaXini fingertip
    sensors. Normal-force MAE: EgoTac 1.47 N, EgoPHI 1.40, HOPE 1.33, HOForce physics 1.00.
  - Measured magnitudes are not given, so the relative error is unknown [I].
  - HOForce uses μ 1.5 and, where mass is unknown, mesh volume × 1000 kg/m³. No sensitivity to mass or μ is
    reported [L].
- **Human prior** (Flanagan & Wing, J Neurosci 1997; pmc.ncbi.nlm.nih.gov/articles/PMC6793733) [L]:
  - grip-rate vs load-rate cross-correlation 0.76–0.90; grip leads by about 14 ms;
  - median grip/load ratio 2.25–3.07;
  - 10 subjects; servo-simulated 0.7–1.4 kg loads.
  - It supports an expected grip of k·|m(a − g)| with k ≈ 2–3.
- **Pham et al., TPAMI 2018** (nkyriazis.github.io/publications/pham2018hand) [L]: an RNN with SOCP projection; 3.2 h
  of force and motion data; no data link there; per-finger SD 2.3 N [prev].
- **H7.** EgoTac's total force correlates with |m(a − g)| over lifted frames (CPU, existing outputs).
  - Falsified if the median per-hold ρ ≤ 0.3. Then drop EgoTac for magnitude and timing.

## 6. Ranked shortlist [E]

| rank | modification | effort [E] |
|---|---|---|
| 1 | H1 oracle diagnostic + H2 normal gate on existing WiLoR / HACO outputs, beside H-gate | CPU only; about half a day; minutes of compute |
| 2 | H3 + H5: one articulated test-time fit to the tracked scan. Terms: stereo 2D / 3D anchors, ±2 mm contact, signed-distance penetration (2 mm tolerance), smoothness | CPU only; about 1 day to build; < 1 CPU-h |
| 3 | FAH zero-shot (contact head + dense-point fit) on the 20 public episodes, scored by the same scripts | about 1 GPU-h ($0.5–1). Owner: SAM licence and non-commercial weights |
| 4 | Force: LP lower bound × k band (Flanagan); EgoTac dropped if H7 is falsified | CPU only; a few hours |
| 5 | Hands23 grasp-head refit on 300–500 labelled crops + Track 2 weak labels | < 1 GPU-h (about $0.5) plus a few person-hours of labelling |

Sixth: HACO fine-tuning on Track 2 (H4): about 3–10 GPU-h [E], plus a mapping to build and a domain gap.

**Also opened, low value [L]:**
- TOCH (github.com/kzhou23/toch): no licence, GRAB-only.
- HOLD (github.com/zc-alexfan/hold, MIT): unknown objects.
- Hand2Robot (arxiv.org/abs/2610.15769): no code.
- EasyMocap (github.com/zju3dv/EasyMocap): licence not shown.
- Rajabi et al. 2026 (arxiv.org/abs/2608.22586): box forces, RMSE 4.7–11 N; not grip.

**Failed:**
- Pham PDFs: HAL bot wall; CVF HTTP 403.
- `api.github.com` listing: HTTP 403.
- DeepSimHO: only seen in search snippets, not cited.
