# What we have built and run, and how each part could be changed (2026-12-04)

Owner request, 2026-12-04: break down the models and software used so far, and work out how each could be modified
or improved to serve our purpose. The purpose is contact points on a known, tracked object, grasp type and grip
force, for retargeting human demonstrations to the robot.

Labels:
- [M] measured in this project (with the place it is recorded);
- [L] from an opened primary source (the literature reviews in this folder);
- [I] inference;
- [H] hypothesis, with the experiment that would falsify it;
- [E] estimate.

## 1. The chain as it runs today

```
stereo + colour head cameras (Track 3)
  ├─ FoundationStereo depth ─┐
  ├─ OWLv2 → SAM2 → FoundationPose ── object 6-DoF track (+ scan mesh) ─┐
  ├─ SIFT + depth PnP ── camera track ────────────────────────────────────┤
  └─ MediaPipe Hands + stereo depth fit + bone-length refine ── 21 hand joints per hand
                                                                          │
           our reference: proximity contact slots ("MediaPipe contacts"), hold phases
                                                                          │
           retargeting to the robot hand (E2S, contact_retarget.py) → robot policy

P1 pilot, added on the side (zero-shot, rented GPU, outputs in the HF store):
  WiLoR hand mesh ─ placed with our stereo wrist ─ HACO per-vertex contact ─ fit to our object (translation)
  Hands23 contact state + coarse grasp class          EgoTac per-vertex contact + force
  Track 2: SOMA-X body fits + object scans → hand-object distances → contact labels
  CPU: friction LP (minimum force, feasibility), pre-registered scorers
```

## 2. Component inventory

| # | Component | Version / source | Licence | In → out | What we measured |
|---|---|---|---|---|---|
| 1 | **FoundationStereo** depth | NVIDIA; `pipeline/perc2.py` | NVIDIA non-commercial [L] | rectified stereo pair → depth | input to hands and objects; not scored on its own |
| 2 | **Object detection**: OWLv2 boxes, SAM2 masks, DINOv2 / Grounding DINO rules | `pipeline/perc2.py`, `det_rules.py` | Apache-2.0 (OWLv2, SAM2, DINOv2, Grounding DINO) [I: per their repos, not re-read here] | first frame → object masks | rule changes validated on public episodes (work log 2026-10-23/25) |
| 3 | **FoundationPose** tracking (+ TRACK_GUARD) | NVIDIA; `pipeline/perc2.py` | NVIDIA non-commercial [L] | masks + depth + scan → object pose per frame | registration residual vs mocap: 3–7 mm on episodes 18 / 39; 155–183 mm on episode 24 [M, MANO results README] |
| 4 | **Camera track** | SIFT keyframes + depth PnP | ours | → world_T_cam | folded into the residual above |
| 5 | **MediaPipe Hands** + stereo fit + `hand_refine.py` | mediapipe 0.10.14 | Apache-2.0 | colour frame + depth → 21 metric joints | collapses when gripping (episode 24); fingertips 0.6–1.8 cm off surfaces [M, `contact_retarget.py` header]; detection 99 % of frames, side fixed by rules |
| 6 | **Reference + "MediaPipe contacts"** | `pipeline/mkref.py`, `hold_phases.py` | ours | joints + object → contact slots (tips, pads, palm) on the held object | thumb found in only 3–63 % of thin-object holds (median 0.30) [M, C1 baseline] |
| 7 | **WiLoR** | `rolpotamias/WiLoR` fcb9113, space rev 99fe3d7 | CC-BY-NC-ND + MANO + Ultralytics [L] | frame → hand boxes (YOLOv8), MANO mesh per hand | a hand in 99.9 % of frames, 2.13 detections per frame. Its monocular depth is poor: 9 % of contacts within 10 mm (vs 49 % with our stereo wrist) [M, C3] |
| 8 | **HACO** | `dqj5182/HACO_RELEASE` c774211, HaMeR backbone checkpoint | CC BY-NC 4.0 + MANO [L] | hand crop → contact probability on 778 MANO vertices | thumb marked in 0.99 of hold frames. After our placement + fit, 49 % of contact vertices within 10 mm of the true surface (C1 failed). LP feasibility 0.77 vs MediaPipe 0.81 (C2 failed) [M] |
| 9 | **Hands23** | `EvaCheng-cty/hands23_detector` 1bc0f919, detectron2 247691a; weights sha256 b3d2ff96… | code MIT (README), data CC BY-NC 4.0 [L] | frame → hand box, side, contact state, 8-way grasp | Track 2: κ 0.48 vs SOMA-X contact. Track 3: recall 0.96 against the motion proxy. Grasp classes unchecked [M] |
| 10 | **EgoTac** | `Mr-Zwkid/EgoTac` 87ba705, `wkzhang/EgoTac` h4 | data Apache-2.0; code / model licence not read [L] | egocentric frame history → contact + force on 2 × 778 vertices | Track 3 contact AUROC 0.83 vs motion; force vs speed ρ 0.05; Track 2 at chance; force vs physics ρ −0.25 (P3 failed) [M] |
| 11 | **SOMA-X** | `py-soma-x` 0.3.6 (MHR identity model) | not recorded here | Track 2 body parameters → body mesh; with object scans → hand-object distances | fingers / palm ≤ 10 mm in 99.3 % of carry frames; thumb in 85 % of lifted holds (T1). Closest hand 0.2 mm in carry, so contact is partly imposed by the capture's reconstruction [M] |
| 12 | **Friction LP** | `scripts/score_c2_lp.py` (scipy HiGHS) | ours | contact points + normals + object motion → feasible?, minimum normal force | used for C2 / P3; needs masses for newtons |
| 13 | **Translation fit** ("ContactOpt-lite") | `scripts/score_c1_mano.py` | ours | placed hand + HACO contacts + object scan → hand moved ≤ 30 mm | part of the C1 pipeline above |
| 14 | **MANO** hand model | mano.is.tue.mpg.de (owner registered) | non-commercial [L] | shape + pose → 778-vertex hand | needed by 7, 8, 10 |

All P1 outputs live in the private HF store; MANO-derived arrays never go to git.

**Commercial use (owner asked 2026-12-04, evening; checked the same day; not legal advice).**
- **Non-commercial, so a product cannot ship them as they are:** FoundationStereo and FoundationPose (NVIDIA
  non-commercial), MANO, WiLoR (CC-BY-NC-ND + MANO + Ultralytics AGPL detector), HACO (CC BY-NC 4.0 + MANO), Hands23
  data and weights (CC BY-NC 4.0).
- **Commercial use allowed:** MediaPipe, OWLv2, SAM2, DINOv2, Grounding DINO (Apache-2.0); the Track 3 dataset (its
  Hugging Face card says cc-by-4.0, so attribution is required); video_to_data / FlashCHORD (Apache-2.0); our own code.
- Replacements: `commercial-licences.md` (2026-12-04). So our physics and pressure-map code is ours, but today's depth, object tracking and fitted MANO hand rest on
  non-commercial parts. A commercial chain would need licensed versions or swaps: for example a commercially
  licensed stereo network and pose tracker, and an own hand model in place of MANO. Not done; not costed.

## 3. Where the chain loses accuracy (measured)

1. **Hand placement in 3-D.** WiLoR alone puts the hand at the wrong depth (C3). Our stereo wrist fixes most of
   that, but the finger articulation still comes from one colour view.
2. **Contact labels are not tied to the object.** HACO predicts contact from the hand's appearance only. About half
   its contact vertices end up more than 10 mm from the true surface after placement (C1 ii).
3. **The MediaPipe contacts miss the thumb.** They are few (median 6 per frame) and fingertip-centred.
4. **Force has no validated source.** EgoTac's force did not follow motion or physics. The LP gives only a lower
   bound, and only with a known mass.
5. **Grasp type has no labels in our data**, so no grasp classifier can be scored here yet.
6. **Object tracking fails on some episodes** (episode 24), and every contact method inherits that.

## 4. Step 1: gating HACO by our tracked surface (done, CPU, $0)

Details: `results/gate-20261204-8865505/README.md`. On 5 fresh public episodes (10 holds):
- **Gating works for placement.** 84 % of contacts are within 10 mm of the true surface, against 46 % ungated.
- **It beats MediaPipe on the physics.** LP feasibility is 0.86 vs 0.75.
- **It does not beat MediaPipe on the thumb,** so H-gate is falsified as pre-registered.
- **HACO's labels add nothing measurable.** Plain proximity of the same placed MANO hand does as well.
- **The remaining error is the hand's pose and placement.**
  - An oracle choosing the best vertices on the same hand reaches only 0.57–0.67.
  - The worst holds are those where our stereo hand had no depth and placement fell back to monocular.
- **EgoTac's force does not follow the load** (H7 falsified, median ρ 0.08).

## 5. How each part could be modified

Ranked by expected value for our purpose and by cost. Sources: `lit-modify.md` (literature, written by a
sub-agent), the earlier reviews, and our measurements. Each modification is a hypothesis [H] with the experiment that
would falsify it.

| rank | component | modification | why (evidence) | falsified if | cost [E] |
|---|---|---|---|---|---|
| 1 | 5 + 7 + 13: hand placement | **One articulated hand fit per frame, anchored to both views.** MANO pose + shape + global pose, starting from WiLoR, fitted to: our stereo 3-D joints and the 2-D keypoints of cam_a; signed distance to the tracked scan (no penetration beyond 2 mm, contact pull within ±2 mm); smoothness over time. A CPU optimiser; ContactOpt / MEgoVista / CHOIR recipes [L, lit-modify §1, §3] | the oracle ceiling shows that the pose limits [M]; MEgoVista reports PA-MPJPE 4.3 mm with a stereo wrist-depth term [L]; ContactOpt articulates where we only translate [L] | on a fresh pre-registered split: within-10 mm placement of proximity contacts rises < 0.10 over translation-only, or LP feasibility does not rise | build ~1 day; CPU |
| 2 | 5: stereo hand depth | **Fill the frames where our stereo hand has no depth** (the monocular fallback) by triangulating MediaPipe or WiLoR 2-D keypoints across the stereo pair, instead of depth lookup only | the three worst holds are the fallback holds [M] | the fallback share drops but those holds' placement does not rise by ≥ 0.10 | CPU (MediaPipe runs on CPU); needs the stereo videos downloaded [E] |
| 3 | 6: contact definition | **Replace "MediaPipe contacts" by proximity on the fitted MANO surface** (prox at 10–15 mm), with the gate distance chosen on dev, not test | prox10 ≥ MediaPipe on physics on the test split, ties on thumb when pooled over frames [M, post-hoc] | on a fresh split, LP feasibility not above MediaPipe's | CPU, once rank 1 exists |
| 4 | 8 → FAH: contact head | **Try FAH zero-shot** in place of HACO (dense hand surface points, contact flags; HOT3D F1 0.80 vs HACO 0.58 in its own paper) | HACO's labels added nothing over geometry [M]; FAH trained on HOT3D, which is egocentric [L] | on the fresh split, FAH-gated contacts do not beat prox contacts on (a) or the thumb | ~1 GPU-h, $0.5–1; licence: non-commercial weights + SAM 3D Body (owner) |
| 5 | 12: force | **Physics force with a human margin:** F_grip ≈ k · LP minimum, k in the Flanagan & Wing band 2.3–3.1, with object masses | EgoTac failed three times (P3, speed, H7) [M]; humans scale grip with load at 2–3 [L] | no measured force exists for our objects, so it can only be checked against published grip ranges; owner masses needed | CPU; masses from the owner |
| 6 | 9: grasp type | **Refit Hands23's grasp head** on frozen features with 300–500 labelled crops from our videos + Track 2 weak labels (power / hook / wrap) | Hands23 detects hands and contact well (κ 0.48 on Track 2, recall 0.96 on Track 3) [M]; its 7-class accuracy in the wild is 56 % [L] | power-class accuracy on held-out episodes of our crops rises < 10 points over zero-shot | < 1 GPU-h; a few hours of labelling (owner / labeller) |
| 7 | 3: object tracking | Fix the episodes where tracking fails (episode 24: 15–18 cm off) | every contact method inherits it [M] | — | separate workstream (perception) |
| 8 | 8: HACO fine-tune | Fine-tune HACO on Track 2 SOMA-X labels (needs a SOMA→MANO vertex map; none is published) | domain gap and imposed contact make it risky [L, M] | held-out Track 2 vertex F1 rises < 0.05 or Track 3 placement falls | 3–10 GPU-h, $2–5 |

**Results so far (2026-12-04, fresh split 0, 11, 13, 22, 23, 26, 40–45; `results/fit-fresh-20261204-4faaf70/`).**
- **Rank 1, the articulated fit: falsified as pre-registered, on physics only.** LP feasibility +0.030 against
  translation-only (needed +0.05). The geometry passes by wide margins:
  - plausible grasp on the true surface 0.565 → 0.872;
  - penetration into the true object 28 % → 6 % of frames;
  - image error 52 → 18 px.
- **Rank 3, proximity contacts on the fitted MANO hand instead of MediaPipe's: not falsified.** Feasibility 0.946 vs
  0.733. The pitcher handle is the exception.
- **Rank 7, object tracking: 4 of the 12 fresh episodes are 58–284 mm off.** It is now the larger error source on this
  split.
  - **Corrected 21:47 UTC:** 3 episodes, all frame-0 detection or identity errors; two have October fixes. Where frame 0
    is right, the path error is 3–5 mm. See `results/trackdiag-20261204/` and `tracking-physics-ideas.md`.

**What a fair test needs.** Episodes 2, 12, 21, 27 and 31 have been looked at, and 18, 24 and 39 too. To test ranks 1–4
honestly, our perception (objects, stereo hands, references) must run on the 12 public episodes without references
(0, 11, 13, 22, 23, 26, 40–45). That is a GPU job. Estimate: 10–20 min per episode on one RTX 4090, so about 2–4 h,
**$1–2** [E]. It needs the owner's go-ahead.
