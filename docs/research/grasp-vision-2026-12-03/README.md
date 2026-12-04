# A vision model for grasp type, contact points and pressure (plan, 2026-12-03)

Status: PLAN, for the owner's decision. CPU only, $0, nothing rented. Sources: three literature reviews in this
folder, `lit-grasp-type.md`, `lit-contact.md`, `lit-pressure.md` (each lists every URL opened). The Feix table as
data is in `feix_taxonomy.csv`.

Labels:
- **[M]** measured here;
- **[L]** primary source opened (through the reviews);
- **[I]** inference;
- **[H]** hypothesis, with the experiment that would falsify it;
- **[E]** estimate.

## 0. Answer in brief

- **Nothing in the challenge data is labelled for this** [M]:
  - no grasp type, contact or pressure anywhere;
  - Track 3 has no hand data at all.
- **Track 2 tier 1 is the hidden asset.** It has:
  - 30 episodes with full multi-view SOMA-X bodies, 25 finger joints per hand;
  - a scanned, tracked object in each.

  The fingers are really articulated and close with the object's motion. The thumb barely moves, so the source is
  good for power, hook and wrap grasps, and weak for pinches [M].
- **A single "camera → pressure in newtons" network is not realistic today** [L]:
  - metric bare-hand pressure labels exist only for a hand pressing a flat pad;
  - real-object labels come from gloves, which hide the skin cues;
  - learned force tracks measured force at r ≈ 0.3–0.5.
- **The model we propose answers three questions, each from the source that can answer it:**
  - **Where does the hand touch?** A learned contact head: HACO-type per-vertex contact on the MANO hand, then
    fitted onto our own tracked object mesh. State of the art on held-out egocentric data is F1 ≈ 0.56–0.67.
  - **Which grasp is it?** Factorised heads, not 33 flat classes:
    - contact state (none / flat palm / fingers only / prehensile);
    - power / intermediate / precision;
    - opposition (palm / pad / side);
    - thumb (abducted / adducted);
    - then the 17 merged Feix cells, plus a "hook / suspended" label that Feix excludes.

    Humans agree at κ 0.54 on full Feix types from head video, and about 0.81 on 4 coarse classes [L].
  - **How hard does it press?** Physics, not learning:
    - our friction-cone LP gives the minimum force per contact from the object's motion and a mass band;
    - a human safety-margin factor (about 1.3–2.5 [E]) gives the expected grip;
    - a pretrained vision prior (EgoTac / HOPE) only says how the force is shared between fingers and how it varies
      over time.
- **Next step, if approved:**
  - a zero-shot GPU pilot, about $6–9 [E];
  - runs the released models on our 20 public Track 3 episodes and builds the Track 2 contact labels;
  - then CPU scoring against pre-registered rules.

  Training our own heads comes after that (about $20–40 [E]) and needs dataset forms and licence decisions from the
  owner (§8).

## 1. What "the model" must output, and what a camera can see

The owner asked for:
1. the **grasp type** (GRASP taxonomy, Feix et al. 2016);
2. the **contact points** on the hand and on the object;
3. the **pressure**: how hard each contact presses, and the total grip force.

These are not equally observable:
- **Contact location** is geometric.
  - It is visible up to the hand-pose error.
  - Monocular egocentric hand-to-object error is 2–4 cm (ARCTIC-ego, HOT3D) [L], 3–10× the 2–10 mm thresholds that
    define contact. That is why thresholding a fitted hand's distance fails, and why our MediaPipe hands missed the
    thumb on thin objects (approach-3 report).
  - Direct per-vertex classifiers predict *which* vertices touch from appearance and do better [L].
- **Grasp type** is a summary of contact plus hand shape. Feix: a joint-angle-only sensor "might not be sufficient";
  medium wrap and prismatic 4-finger look alike but differ in opposition [L].
- **Force** has two parts:
  - the net wrench on the object follows from its motion and mass (Newton–Euler) and is observable when the object
    is tracked;
  - the internal squeeze (the grasp map's null space) is invisible in object motion. HOForce, Pham et al. and
    TactoHand all state this [L]. Only priors can fill it: human safety margins, or appearance cues such as nail
    and skin blanching on visible bare fingers.

## 2. What our data holds (audit) [M]

| source | images | hands | objects | contact | force | grasp-type labels |
|---|---|---|---|---|---|---|
| Track 3 public (20 episodes, 5,246 frames, 20 fps) | ego colour 2028×1520 + mono stereo pair | **none** | mocap 6-DoF + textured scans, 10 objects | none | net wrench computable from mocap if mass is known; URDF mass is a 0.3 kg placeholder | none |
| Track 3 eval (20 episodes) | same | none | none | none | none | none |
| Our perception on Track 3 (40 episodes) | — | MediaPipe 21 joints + stereo depth, MANO fit, ±1–2 cm | our tracked poses | proximity labels (16 slots) | — | rule-based families (approach-3: weak) |
| Track 1 (30 episodes) | exo RGB | none | none | none | none | none |
| **Track 2 tier 1** (30 episodes, 22,990 frames, 30 fps) | exo RGB 1536×1152, **no calibration** | **SOMA-X full body, 25 finger joints per hand**, multi-view fit | one tracked object per episode, textured scan, 29 objects | computable (hand mesh vs object scan) | net wrench computable if mass is estimated | none (task text only) |

Track 2 finger check (`scripts/t2_finger_activity.py`, `results/t2_finger_activity.json`; data-only, no body-model
code) [M]:
- **Fingers articulated.** Per-finger flexion spread over an episode (5–95 %, sum of joint 1–3 rotation angles):
  median 0.29 / 0.42 / 0.52 / 0.56 rad (index / middle / ring / pinky), up to 1.3 rad.
- **They close with the object's motion.** Total flexion vs object speed: median r = 0.43, and r > 0.4 in 35 of 60
  hands. The foot-push control (episode 29) stays at 0.03–0.10 rad.
- **The thumb barely moves:** median spread 0.07 rad, max 0.21 rad.

[I] The capture resolves finger closure (power, hook, wrap) but probably not thumb opposition. Grasp literature
says the thumb touches in 100 % of GRAB's "use" grasps [L], so a mostly static thumb is more likely a capture limit
than real behaviour.

Not yet checked: hand meshes and hand–object distances.
- That needs the SOMA-X layer (Apache-2.0, `nvidia/SOMA-X`; the MHR identity backend matches the data's
  45 / 68 / 6 parameters).
- Running it here was refused by the sandbox (third-party model code), so it goes on the GPU box (P1).
- Track 2 also has no camera calibration. Pairing its video with labels needs a per-episode static camera solved from
  2-D body keypoints against the 3-D joints (PnP).

Conclusion [I]:
- The supervised signal must come from public HOI datasets (§3).
- Our data gives in-domain *tests*:
  - Track 3 object mocap for physics checks;
  - Track 2 hand + object geometry for contact checks.
- It also gives weak in-domain labels: Track 2 contacts and power / hook / wrap families.

## 3. Literature in one page (details and sources in the three reviews)

**Grasp type** (`lit-grasp-type.md`):
- No large egocentric dataset has per-frame Feix labels, and no Feix classifier weights are public [L].
- **Hands23** (NeurIPS 2023): 7 Cutkosky-style classes, including two non-prehensile ones, on about 65 K crowd-labelled
  hands, including egocentric EPIC frames. Weights released; 56 % in the wild. Data CC BY-NC.
- **HOGraspNet** (ECCV 2024): 28 Feix classes, 1.5 M RGB-D frames, 99 subjects.
  - Grasps are instructed, cameras are third-person, and there are 3 grasp types per object, so a model can learn the
    object instead of the grasp.
  - Its 0.88 accuracy used ground-truth hand mesh + contact, not images. Image + HaMeR features reach 87.6 % on unseen
    subjects with seen objects (Suzuki 2025).
  - Access by form, academic only.
- **Egocentric test sets:** Yale (κ 0.54 between raters; labels CC BY 4.0), MeganePro (10 types), UT Grasp.
- **Cross-subject and cross-scene drops are large:** GUN-71 falls from 85 % (seen subject and scene) to 18–21 %;
  Cai et al. score 92 % same-trial vs 59 % on real machinist video.
- **Hardest confusions** (Feix Table I): tripod ↔ lateral (69.7 %), prismatic 2 ↔ palmar pinch / lateral, power
  sphere ↔ precision disk.
- **VLMs:** no benchmark of VLMs naming Feix grasps exists.

**Contact** (`lit-contact.md`):
- Per-vertex contact classifiers on hand-mesh backbones are the 2025–26 state of the art.
- **HACO** (NeurIPS 2025, HaMeR ViT-H, 778 MANO vertices; code + weights, CC BY-NC): held-out egocentric HOT3D F1 0.56.
- **VACO** (WiLoR backbone) reaches 0.62; **Vid-HACO** (8-frame video) 0.67 on held-out egocentric data. Neither has
  code.
- Precision is the weak side: contact spreads to neighbouring vertices.
- Scores depend strongly on the scoring protocol (the same checkpoint scores 0.66, 0.49 or 0.20 in three papers),
  so we must fix our own.
- Fitting MANO to a **known object mesh + pose** with predicted contacts (ContactOpt, MIT) cuts joint error 15–25 %
  and multiplies correct contact 2–15× [L].
- **EPIC-Contact** (ECCV 2026) has manual kitchen contact labels, including regions hidden from the camera. HOT3D and
  ARCTIC give egocentric labels computed from ground truth.

**Pressure / force** (`lit-pressure.md`):
- Metric bare-hand pressure labels come only from flat pads (PressureVision, EgoPressure).
- Real-object labels come from tactile gloves: EgoTactile (63 objects including a pot and a mug, CC BY-NC); EgoTac
  (2 × 778 MANO-vertex force, data Apache-2.0); OpenTouch; HOPE.
- Cross-dataset transfer collapses: volumetric IoU 41 → 9 % and 2 %.
- Learned magnitude tracks real force at r 0.27 (bare hand) to 0.51 (in domain).
- Physics with known mass and friction gives about 1–2 N per contact: HOForce 1.0 N, Pham et al. SD 2.3 N.
- **Human grip** follows load with a safety margin. Grip / slip ≈ 1.6–2.4 in one 300 g study. Finger shares in
  five-digit lifts: index 42 %, middle 27 %, ring 18 %, little 13 % (Kinoshita 1995).

## 4. Proposed model

Working name: the **GCP model** (grasp, contact, pressure). Three stages; each can be tested on its own.

### 4.1 Stage A: where the hand touches (per frame, per hand)

1. **Hand detection and mesh.**
   - Detection: Hands23 detector (box, side, contact state, coarse grasp) or WiLoR's detector.
   - Mesh: WiLoR / HaMeR MANO mesh, or HaWoR for temporally coherent video.
   - Correct the wrist depth from our stereo depth inside the hand mask (HOForce recipe; a second view cut HOT3D
     keypoint error 15.4 → 10.9 mm [L]).
   - MediaPipe stays as a fallback.
2. **Vertex contact.**
   - HACO zero-shot first.
   - Then fine-tune with a frame-level contact flag and a short temporal window (the Vid-HACO design).
   - Fine-tuning data: EPIC-Contact → HOT3D → ARCTIC-ego / H2O.
3. **Object side and final placement.**
   - ContactOpt-style fit of MANO to **our own tracked** object mesh and pose. Eval episodes: perceived poses only,
     never the `pose` field.
   - Pull predicted contact vertices to within ±2 mm of the surface; penalise penetration.
   - Thin parts (8 mm boards, the ring handle): keep only the face whose normal opposes the finger pad.
   - Output: hand contact (778 vertices and 17 regions = palm + 3 phalanges × 5 digits + palm heel, matching
     FlashCHORD's 17 contact links), object contact points and normals.

### 4.2 Stage B: which grasp (per hold, both hands)

- **Inputs:**
  - hand-mesh tokens (HaMeR / WiLoR);
  - the Stage A contact map;
  - the object-relative contact geometry: opposition angles between thumb, finger and palm normals, as in our
    approach-3 rules, now fed by better contacts.

  Feix types are defined by contact and opposition, so the contact map is an input, not a by-product.
- **Heads** (factorised):
  - contact state;
  - power / intermediate / precision;
  - opposition;
  - thumb;
  - Feix-17 cell (`feix_taxonomy.csv`);
  - extra labels: hook / suspended and two-hand support.
- **Temporal smoothing** within each hold. The holds and events (lift-off, final rest) come from our object track;
  they are the sharpest events we measure (approach-3 §6).
- **Training:**
  - Hands23 for the encoder and the coarse heads (egocentric domain);
  - HOGraspNet for the Feix heads (report the unseen-object split S3, because of the object shortcut);
  - Track 2 weak labels for power / hook / wrap.
- **Testing:** Yale, MeganePro, and our own labelled crops (§5).
- **Baseline:** the approach-3 rule classifier on the new contacts. If the learned heads do not beat it, keep the
  rules.

### 4.3 Stage C: how hard (per hold)

1. **Mass band per object.** In order of preference: weighed or looked-up real values; scan volume × density band
   (0.5 / 1.0 / 1.5 g/mL); EgoTactile's measured kitchen objects. Every force is also reported per kg, since the
   minimum scales linearly with mass.
2. **Required wrench:** `pipeline/task_wrench.py`, applied to smoothed poses (public: mocap for diagnostics; eval:
   perceived only). Frames with acceleration spikes are marked invalid, not given forces.
3. **Friction-cone LP** on the Stage A contacts:
   - existing: `docs/research/grasp/hand-biomech-scripts/grasp_lp.py`, `pipeline/grasp_force.py`;
   - add the soft-finger torsion option;
   - use μ at the high end (1.0–1.5), so the result is a true lower bound.

   The bound is valid only if every real contact (palm included) is modelled, μ_model ≥ μ_true, and the mass used
   is ≤ the true mass [L / I].
4. **Expected human grip** = k · F_min (+ F₀).
   - Fit k on ManipulationKinodynamics (Pham 2018: measured finger forces + mass + friction + motion).
   - Check it on EgoTactile peak force vs object weight.
5. **Vision prior** (EgoTac zero-shot, MANO-vertex force; HOPE as an alternative):
   - used only for the distribution over contacts and its change over time;
   - fused by Pham's projection: the physics-consistent forces closest to s·(vision prior), with s set by the margin
     model.
6. **Output per contact region and in total:** {lower bound, expected, prior range} in newtons, with validity flags.

## 5. How we evaluate on our own data (no labels exist there)

Ground truth is read only after inference, as diagnostics, on public episodes (repo rule).
1. **Object consistency (Track 3 public).** Place the predicted contacts on the object scan at the mocap pose,
   through our registration. Report:
   - share within 5 / 10 mm;
   - penetration;
   - thumb contact share on the 14 thin-object holds. Baseline: MediaPipe proximity, thumb share 0.03–0.36 in 9 of 14
     holds.
2. **Physics consistency (Track 3 public).** The share of hold frames whose predicted contacts can carry the
   mocap-derived wrench (LP feasible at μ 1.0, mass band). Single-pair pinches and pure hooks are infeasible through
   the observed tilts (biomech §10).
3. **Track 2 agreement.** Predicted contact (run on the exo video) vs contact computed from the SOMA-X hand and the
   scan. Per-region F1, fingers and palm only.
4. **Our own labelled set.**
   - Two team members label the factorised grasp scheme on 300–500 hand crops from the 20 public Track 3 episodes; a
     second rater covers about 100 of them for κ.
   - This is the only in-domain grasp-type test, and it gives our human ceiling.
5. **External benchmarks, one fixed protocol for all:** HOT3D held-out (contact F1), Yale / MeganePro (grasp heads),
   EgoTactile (force timing).
6. **Downstream, later.** Do the contacts improve the contact-anchored retargeting and FlashCHORD sim_vs_ref on the
   public twins?

## 6. Hypotheses and the experiments that would falsify them [H]

Thresholds are pre-registered here, before any run.

| id | hypothesis | test | falsified if |
|---|---|---|---|
| C1 | HACO zero-shot + the ContactOpt fit to our tracked object finds the thumb where MediaPipe proximity misses it | §5.1 on the 14 thin-object holds of the public twins | the median thumb contact share does not rise by ≥ 0.20 over the MediaPipe baseline, or < 50 % of predicted contact vertices lie within 10 mm of the mocap-posed surface |
| C2 | Better contacts make the physics consistent | §5.2, LP feasibility on hold frames, μ 1.0, mass band | the feasibility rate is not higher than with MediaPipe contacts |
| C3 | Stereo wrist correction matters | C1 with and without it | the thumb share and the within-10 mm share change by < 0.05 |
| T1 | Track 2 is a usable contact source for fingers and palm, not for the thumb | SOMA-X hand vs object scan during lifts | finger / palm contact (≤ 10 mm) in < 50 % of carry frames (finger use falsified), or the thumb touching in ≥ 80 % of lifted-object holds (thumb doubt falsified) |
| G1 | Factorised heads generalise better than a flat head collapsed to the same attributes | train on HOGraspNet S1, test on Yale / MeganePro egocentric frames | power-class and opposition accuracy are not higher for the factorised model |
| G2 | HOGraspNet's object shortcut is large | S3 (unseen objects) vs S1 | S3 is within 5 points of S1 |
| G3 | Coarse heads transfer to our domain | our labelled crops (§5.4) | contact state < 80 %, or power class < 70 % (human κ 0.81 at this level) |
| P1 | Human grip ≈ k · F_min | ManipulationKinodynamics | k's coefficient of variation > 0.4, or R² < 0.5. Then report lower bounds only |
| P2 | The LP minimum is a valid lower bound | ManipulationKinodynamics, μ_model ≥ logged μ | the minimum exceeds the measured force in any experiment (missing contacts or wrong frames) |
| P3 | The vision prior tracks force over time | EgoTac total force vs physics F_min over held phases, public episodes (diagnostic) | Spearman ρ ≤ 0.3. Then vision is used for location only |

**C1 / C3 scoring, fixed 2026-12-04 before any WiLoR or HACO output existed** (`scripts/score_c1_mano.py`; its
docstring holds every definition). Clarifications of the table:
- **8 holds, not 14.** The 14 counted 6 holds of eval episodes 19 and 25. P1 processes public video only, and part (ii)
  needs mocap. The 8 are public episodes 18, 24 and 39 (dust pan, sweeper, boards). MediaPipe baseline: thumb share
  0.03–0.63, median 0.30.
- **(i)** compares medians. The thumb counts as touching when HACO marks ≥ 1 vertex of the thumb's proximal or distal
  phalanx (as in T1).
- **(ii)** uses the stereo-corrected hand after the fit to our tracked object (translation-only ContactOpt-lite). The
  hand is placed in the mocap frame through our camera track and one rigid registration per episode. Holds whose
  held-object registration residual exceeds 20 mm are left out and listed. Episode 24's tracking is about 15–18 cm
  off, so its 3 holds will drop out.
- **C3** compares placement A (WiLoR monocular with the real camera) and B (stereo joints). HACO's labels do not
  depend on the placement, so the thumb share used for C3 is the geometry-confirmed one (a thumb contact vertex within
  10 mm of our tracked surface).
- **C2** (`scripts/score_c2_lp.py`, fixed the same day, before results):
  - frames: hold frames in which mocap shows the object lifted ≥ 2 cm off its rest height, so no table support;
  - required force per unit mass from the mocap motion, with zero torque about the centroid;
  - friction μ 1.0, 8-edge inscribed pyramid;
  - HACO contacts merged per 1 cm, pushing along the inward scan normal; MediaPipe contacts are the reference's slots;
  - without a force cap, feasibility does not depend on mass, so the "mass band" drops out;
  - falsified if HACO's pooled feasibility rate is not higher than MediaPipe's. Episode 24 is also reported
    separately.
- **P3** (same script, `--egotac`): per hold, Spearman ρ over lifted frames where HACO's LP is feasible (≥ 10
  frames). It compares the LP's minimum total normal force with EgoTac's total force. Falsified if the median ρ ≤
  0.3. The MediaPipe-contact minimum is reported alongside.
- **Hands23 on Track 3** (`scripts/score_t3_hands23.py`, fixed 2026-12-04 before any Hands23 output; descriptive, no
  threshold). Two parts:
  - frame contact vs object motion on all 20 public episodes (the EgoTac Track 3 definitions);
  - on the same 8 holds and far hands as C1: the holding hand's contact share and grasp classes, and the false-contact
    rate on hands more than 10 cm from every object (HACO: 0.74).
  - Hands23 on Track 2 is scored by the existing `score_t2_vision.py` (fixed 2026-12-03).

- **Step 1 of the redesign, H-gate** (`scripts/score_gate.py`; owner go-ahead 2026-12-04; fixed and committed before
  it ran on any episode; CPU only):
  - the hypothesis: keeping only HACO contact vertices within 10 mm of our tracked object surface after the fit
    ("gate10") puts the contacts on the true surface and beats MediaPipe contacts on the physics;
  - test split: public episodes 2, 12, 21, 27, 31 (the only other public episodes with our references), every hold of
    >= 15 frames on any object. Episodes 18, 24, 39 are reported as dev, without a verdict;
  - H-gate is not falsified only if (a) LP feasibility of gate10 > MediaPipe's, (b) >= 50 % of gate10 vertices lie
    within 10 mm of the mocap-posed scan, and (c) gate10's median thumb share beats MediaPipe's by >= 0.20.
    (b) is partly true by construction; (a) decides;
  - control fixed in advance: prox10 (every fitted-hand vertex within 10 mm of our surface, no HACO labels). If it is
    at least as good on (a) and (c), HACO's labels add nothing measurable;
  - exploratory, labelled, no verdict: other gate distances, HACO probability thresholds, a rigid (ICP) fit.

### 6.1 Results so far (run `20261203-gcpP1-7819f8a`, 2026-12-04; details in docs/work-log.md)
- **T1:**
  - finger use confirmed: finger or palm ≤ 10 mm in 99.3 % of 10,687 carry frames;
  - **thumb doubt falsified**: the thumb is ≤ 10 mm in 22 / 26 = 84.6 % of lifted holds, at or above the 80 %
    threshold. The four misses are hook-type handle and rim grasps.
  - Track 2 is a usable contact-label source for fingers, palm and thumb. Its contact is partly imposed by the
    reconstruction (closest hand 0.2 mm during carry).
- **EgoTac, zero-shot (descriptive):**
  - Track 3 public, moving vs rest frames: contact AUROC 0.83, force AUROC 0.77; force vs speed ρ 0.05.
  - Track 2 third-person video: at chance (AUROC 0.48 / 0.57 with the hands swapped).
- **MANO stage, WiLoR + HACO zero-shot** (run `20261204-gcpP1mano2-717e879`, 2026-12-04, $0.80). Details:
  `results/p1mano-20261204-gcpP1mano2-717e879/README.md`. On the 8 pre-registered holds (5 registered):
  - **C1 falsified (narrowly), on part (ii):**
    - placement B after the fit puts 49.2 % of contact vertices within 10 mm of the mocap-posed scan (threshold
      50 %; per hold 0.42–0.62);
    - part (i) passes (median thumb share 0.99 vs MediaPipe 0.30).
    - Correction (post-hoc): the pre-registered check found HACO contact on 74 % of hands more than 10 cm from every
      tracked object. Those hands are mostly resting on the untracked table (454 of 474 within 3 cm of it in
      episodes 18 / 39). In the air, HACO marks 9 of 20, so the evidence of over-prediction is weak.
  - **C2 falsified:** LP feasibility on 571 lifted frames is 0.77 with HACO vs 0.81 with MediaPipe (0.66 vs 0.83
    without episode 24).
  - **C3 not falsified:** the stereo wrist placement matters.
    - Within 10 mm after the fit: 0.49 (stereo) vs 0.09 (monocular).
    - Geometry-confirmed thumb share: 0.66 vs 0.48.
  - **P3 falsified:** median ρ −0.25 between the LP minimum force on HACO contacts and EgoTac's force (6 holds).
    EgoTac's force signal itself is unvalidated here.
  - **Consequence (§7 rule):** C1 and C2 both fail, so P2 as designed does not go ahead unchanged.
    - Hypotheses for a redesign are in the results README: gate HACO by distance to the tracked surface; check the
      domain gap. Neither is tested.
- **Hands23, zero-shot** (run `20261204-gcpP1h23-24ffba0`, 2026-12-04, $0.30; descriptive, no threshold). Details:
  `results/p1h23-20261204-gcpP1h23-24ffba0/README.md`.
  - Weights: the owner accepted the unverified download (expired certificate). The file loaded weights-only, all 586
    tensors match the model, and its sha256 is pinned.
  - **Track 2 third-person video:** vs the SOMA-X 10 mm reference: precision 0.78, recall 0.68, F1 0.72, accuracy
    0.74.
    - κ 0.48 (post-hoc); "always contact" scores F1 0.67.
    - Hands detected on 75 % of visible hand-frames.
    - Per-episode κ ranges from 0.08 to 0.94.
    - It is the first model here with a usable zero-shot contact signal on Track 2.
  - **Track 3 egocentric:**
    - motion proxy: recall 0.96, precision 0.63 (κ 0.28, post-hoc);
    - in the 8 C1 holds, the holding hand is in contact in every frame, mostly Pre-Pris;
    - far hands 0.72 in contact, mostly on the table.
  - Grasp classes are unchecked: there are no grasp-type labels.
  - It does not change the consequence above: Hands23 gives frame-level contact, and C1 failed on where the contact
    vertices lie.

- **Step 1 of the redesign (H-gate; 2026-12-04, CPU, $0).** Details: `results/gate-20261204-8865505/README.md`.
  Test split: public episodes 2, 12, 21, 27, 31; 10 holds.
  - **Falsified on (c), the thumb.**
    - gate10: placement 0.84 within 10 mm; LP feasibility 0.86 vs MediaPipe 0.75.
    - Thumb hold median 0.51 vs MediaPipe 0.83.
  - **The control (prox10) is at least as good:** HACO's labels add nothing measurable over the placed hand's geometry.
  - **Post-hoc:**
    - an oracle vertex choice on the same hand reaches only 0.57–0.67, so the hand pose and placement limit;
    - the worst holds are the monocular-fallback ones.
  - **H7 falsified:** EgoTac force vs load, median ρ 0.08 over 28 lifts.
  - Next modifications, ranked, with costs: `components.md` §5.
    - A fair test needs our perception on the 12 public episodes without references: GPU, about $1–2 [E], owner
      go-ahead.
- **Articulated hand fit (components.md rank 1; 2026-12-04; references $0.77 GPU, fit and scoring CPU).** Details:
  `results/fit-fresh-20261204-4faaf70/README.md`; pre-registration `fit_prereg.md`.
  Fresh split: public episodes 0, 11, 13, 22, 23, 26, 40–45; 33 holds, 1340 lifted frames.
  - **H-fit falsified on (a), physics:** LP feasibility 0.916 → 0.946 (+0.030 < +0.05).
  - (b) passes, plausible grasp on the true surface 0.565 → 0.872 (penetration 28 % → 6 % of frames).
  - (c) passes, image error 52 → 18 px.
  - **H-prox not falsified:** fitted-hand contacts 0.946 vs MediaPipe 0.733 on the physics.
  - Exception: the water pitcher (MediaPipe 53 / 57 feasible, fit 11 / 57).
  - Object tracking failed on 4 of the 12 episodes (58–284 mm).
    - Corrected 21:47 UTC: 3 episodes (0 lid, 11 cups, 23 boards), all frame-0 detection or identity errors; the
      episode 0 pot and the episode 13 cup were scorer artefacts. Elsewhere the path error is 3–5 mm
      (`results/trackdiag-20261204/`).

## 7. Plan and cost [E]

Price anchor: RTX PRO 6000 96 GB on Vast, about $1.04–1.18/h on demand (`docs/gpu-rental/report.md`). Every box
self-destructs at the end; the stall watchdog follows the repo rules.

| phase | what | where | cost [E] | needs from the owner |
|---|---|---|---|---|
| P0 | Reviews, data audit, Feix table, Track 2 finger check **(done)**. Next: the scoring harness for §5.1 / §5.2 (any contact source in, metrics out), run on today's MediaPipe contacts as the baseline; 778-vertex → 17-region map | here, CPU | $0 | — |
| P1 | **Zero-shot pilot.** WiLoR (+ stereo wrist fix), HACO, Hands23 and EgoTac (HOPE if weights exist) on the 20 Track 3 public episodes (about 10 K hand-frames); SOMA-X hands + contacts on the 30 Track 2 episodes. Outputs to the HF store; scoring on CPU here (C1–C3, T1, P3) | one PRO 6000, about 5–7 h including setup | **about $6–9** | go-ahead; permission to run these third-party models on the box; MANO files (registration) |
| P2 | **Train our heads.** Fine-tune the contact head (EPIC-Contact, HOT3D, ARCTIC-ego subsets); train the factorised grasp heads (Hands23, HOGraspNet, Track 2 weak labels); fit the margin model (P1/P2 tests) | 1–2 PRO 6000s, about 15–30 GPU-h, plus downloads | **about $20–40** | dataset forms and licence decisions (§8); the labelled crops (§5.4) |
| P3 | Integrate: contact-anchored retargeting + physics grip into the robot pipeline; FlashCHORD on public twins | as earlier runs, about $2–3 per policy | **about $10–20** for 4–6 twins | only if the robot pipeline is still a goal |

P1 is the decision point. If C1 and C2 fail, the contact route as designed does not beat what we have, and P2
changes before any money goes into training.

## 8. Owner decisions needed

1. **Purpose and licences.**
   - Almost every usable piece is non-commercial: MANO, HACO (CC BY-NC), WiLoR / HaWoR (CC BY-NC-ND: no redistribution
     of fine-tuned weights), Hands23 data, HOGraspNet (academic only), EgoTactile, EPIC-Contact, DexYCB.
   - Fine for research, a report or an award write-up. Not for a commercial product or the Apache-2.0 release the
     challenge asked of winners.
   - A licence-clean path exists but costs more: the SOMA-X hand instead of MANO, EgoTac data (Apache-2.0),
     PressureVision (MIT), ContactOpt and EgoPHI (MIT).
   - Which use is this for?
2. **MANO registration** (mano.is.tue.mpg.de): every hand-mesh route needs it. The agent cannot accept licence
   terms. The files go to the private HF store, never to git.
3. **P1 go-ahead** (about $6–9) and **permission to run third-party model code on the rented box**: WiLoR, HACO,
   Hands23, EgoTac / HOPE, SOMA-X.
4. **Forms, for P2:**
   - fill: HOGraspNet (Google form), Yale videos, HOT3D (projectaria.com), ARCTIC (account);
   - email the authors for licences: EgoPressure, OpenTouch, ManipulationKinodynamics.
5. **Labelling:** 300–500 hand crops by two team members (a few hours), for the only in-domain grasp-type test.
6. **Integrity:** keep mocap-derived physics on Track 3 public episodes as diagnostics only, not training targets
   (recommended). Training on Track 2's geometry is ordinary use of another public dataset.
7. **Object masses:** can anyone weigh or look up the 10 Track 3 objects (pot, lid, cups, boards, dust pan, sweeper,
   pitcher, rack)? Without that, forces are given per mass band.
