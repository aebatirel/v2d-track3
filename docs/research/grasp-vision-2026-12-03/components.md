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

## 4. Step 1: gating HACO by our tracked surface

(filled in from `scripts/score_gate.py` once it has run; see `results/gate-20261204/README.md`)

## 5. How each part could be modified

(filled in after the focused literature review; see `lit-modify.md`)
