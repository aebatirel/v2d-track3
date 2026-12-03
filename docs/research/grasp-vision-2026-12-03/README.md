# A vision model for grasp type, contact points and pressure (plan, 2026-12-03)

Status: DRAFT. CPU only, $0, nothing rented. The literature sections are filled from the three reviews in this
folder (`lit-grasp-type.md`, `lit-contact.md`, `lit-pressure.md`).

Labels:
- **[M]** measured here;
- **[L]** primary source opened;
- **[I]** inference;
- **[H]** hypothesis, with the experiment that would falsify it;
- **[E]** estimate.

## 0. Answer in brief

PENDING (written last).

## 1. What the owner asked, and what "the model" is

The owner wants a pretrained model that takes camera frames of a human hand manipulating an object and outputs:
1. the **grasp type**, in the GRASP taxonomy (Feix et al. 2016);
2. the **contact points**: where the hand touches the object, on the hand and on the object;
3. the **pressure**: how hard each contact presses, and the total grip force.

The three outputs are not equally observable from a camera:
- **Contact location** is geometric. It is visible up to the hand-pose error, which is about the size of the gripped
  features in our data (±1–2 cm with MediaPipe; approach-3 report §2).
- **Grasp type** is a summary of contact plus hand shape. Trained human raters agree only at κ = 0.54 on head-mounted
  video (Bullock et al. 2015) [L].
- **Force** has two parts:
  - the net wrench the hand must apply follows from the object's motion and mass (Newton–Euler), so it is observable
    whenever the object is tracked and its mass is known or estimated;
  - the internal squeeze that cancels out (grip force above the minimum) is not visible in object motion at all. It
    can only come from a learned prior (skin, nail, finger posture cues) or a human safety-margin model
    (Johansson & Westling).

So the design is **vision for where and which, physics for how much, learning for the split between them**.

## 2. What our data holds (audit) [M]

| source | images | hands | objects | contact | pressure / force | grasp-type labels |
|---|---|---|---|---|---|---|
| Track 3 public (20 episodes, 5,246 frames, 20 fps) | ego colour 2028×1520 + mono stereo pair | **none** (no hand mocap) | mocap 6-DoF + textured scans, 10 objects | none | none; net wrench computable from mocap if mass is known (URDF mass is a 0.3 kg placeholder) | none |
| Track 3 eval (20 episodes) | same | none | none (video only) | none | none | none |
| Our perception on Track 3 (40 episodes) | — | MediaPipe 21 joints + stereo depth, MANO fit, ±1–2 cm | our tracked poses | proximity labels (16 slots) from the MANO fit | — | rule-based families (approach-3: weak) |
| Track 1 (30 episodes) | exo RGB | none | none | none | none | none |
| **Track 2 tier 1** (30 episodes, 22,990 frames, 30 fps) | exo RGB 1536×1152, **no calibration** | **SOMA-X full body, 25 finger joints per hand**, multi-view fit | one tracked object per episode, textured scan, 29 objects | computable (hand mesh vs object scan) | net wrench computable if mass is estimated | none (task text only) |

Track 2 finger check (`scripts/t2_finger_activity.py`, `results/t2_finger_activity.json`) [M]:
- The fingers are articulated. Per-finger flexion spread over an episode (5–95 %, sum of joint 1–3 rotation angles):
  median 0.29 / 0.42 / 0.52 / 0.56 rad for index / middle / ring / pinky, up to 1.3 rad.
- They close when the object moves. Total flexion vs object speed: median r = 0.43; r > 0.4 in 35 of 60 hands. The
  foot-push control (episode 29, rolling luggage) stays at 0.03–0.10 rad.
- **The thumb barely moves:** median spread 0.07 rad, max 0.21 rad.
- [I] The multi-view capture resolves finger closure (power, hook, wrap) but probably not thumb opposition. So
  Track 2 is a usable in-house source of contact and power/hook/wrap labels, and weak for pad and side grasps.
- Not yet checked: hand meshes and actual hand–object distances. That needs the SOMA-X layer, which is third-party
  model code. Running it in this container was refused by the sandbox (as earlier third-party model code was), so it
  goes on the GPU box (§7, step P1).
- Track 2 has no camera intrinsics or extrinsics. Using its video for training requires solving a static camera per
  episode (2-D body keypoints vs the 3-D SOMA joints, PnP). That is cheap but not free.

Conclusion [I]: **none of the challenge data carries grasp-type, contact or pressure labels.** The supervised signal
must come from public HOI datasets (§3). Our data gives:
- in-domain test material: object mocap for physics checks on Track 3; hand + object geometry on Track 2;
- weak in-domain labels: Track 2 contacts and power/hook/wrap families.

## 3. Literature (summary of the three reviews)

PENDING.

## 4. Proposed model

PENDING the reviews for the concrete backbone and dataset choice. The structure below does not depend on them.

### 4.1 Output space

**Grasp type, predicted at three levels at once** (a flat 33-way label is the least reliable output, §1):
- **attributes:** opposition (pad / palm / side / none), power / intermediate / precision, thumb abducted /
  adducted, and which digits are VF2;
- **families:** the GRASP columns plus the non-prehensile classes our objects need: hook, platform (support from
  below), push / drag with the flat hand;
- **types:** the 28 HOGraspNet classes (Feix merged), with the full 33-type table in `feix_taxonomy.csv`.

**Contact** on two levels:
- per-vertex on the MANO hand (778 vertices);
- 17 regions: the palm and 3 phalanges × 5 digits, plus a palm-heel split. This matches FlashCHORD's 17 contact
  links per hand and our 16 reference slots.

Object-side contact comes from the hand contact plus the object mesh and pose when they are known (Track 3: our
tracker). That transfer is projection, not learning.

**Pressure:**
- a per-region share (a distribution over the 17 regions, summing to 1) from vision;
- absolute newtons from the physics module (§4.3).

### 4.2 Network (sketch; backbone choice pending)
- **Input:**
  - hand crops from the colour ego camera (both hands, 16-frame clips at 20 fps);
  - optional stereo depth crop;
  - optional object conditioning: a render of the known object mesh at its tracked pose (mask + depth) in the same
    crop.
- **Backbone:** a pretrained hand-mesh-recovery transformer (frozen first, then partly fine-tuned). It gives image
  tokens and a MANO hand.
- **Heads:**
  - contact: vertex queries cross-attending to image tokens;
  - pressure share: region queries;
  - grasp: a temporal transformer over per-frame pooled tokens + predicted contacts → attributes / family / type
    logits.
- **Test-time refinement, no ground truth:**
  - when the object mesh and pose are known, adjust the hand pose so predicted contacts touch the surface without
    penetration (ContactOpt-style);
  - then recompute the contact map.

### 4.3 Physics module (exists in pieces; no learning)

Per frame of a hold:
- **Required wrench**, from the object's tracked motion and mass m (`pipeline/task_wrench.py`):
  - W = [m(a − g); I α + ω × I ω].
- **Contact forces f_i:**
  - inputs: contact points and normals from §4.2, and friction μ (a range, 0.5–1.0);
  - solve min Σ fₙ subject to Σ Gᵢ fᵢ = SF·W, fᵢ in its friction cone, and fₙ ≥ F_min;
  - this is the friction LP of `docs/research/grasp/hand-biomech-scripts/grasp_lp.py` and `pipeline/grasp_force.py`.
  - The learned pressure share enters as a prior: min ‖f − s·p̂‖ plus the LP constraints.
- **Grip force:**
  - the LP minimum is the lower bound;
  - the human estimate adds a safety margin over the slip limit (Johansson & Westling: grip / load set from friction,
    with a margin of roughly 10–40 % [L-abs, biomech report §5; range to be confirmed by the pressure review]).
- **Mass:**
  - URDF masses are placeholders;
  - use scan volume × a material-density prior (marked [E]), or a value the team weighs or looks up;
  - forces scale linearly with mass, so every force is reported per kg as well.

What this gives, and what it cannot:
- the force the hand must at least apply, and where;
- not the true squeeze; the margin is a prior.

## 5. How we evaluate it on our own data (no labels exist, §2)

Ground truth is read only after inference, as diagnostics, on public episodes (repo rule).
1. **Object consistency (Track 3 public).** Place predicted hand contacts on the object scan at the mocap pose,
   through our registration. Report:
   - contact-to-surface distance;
   - the share of predicted contacts within 5 / 10 mm;
   - thumb contact share. Baseline: MediaPipe proximity, thumb share 0.03–0.36 in 9 of 14 thin-object holds.
2. **Physics consistency (Track 3 public).** The share of hold frames whose predicted contacts can balance the
   mocap-derived wrench (LP feasible), and the required force per contact. Single-pair pinches and pure hooks are
   infeasible through the observed tilts (biomech §10), so a model that predicts them where the human clearly
   succeeded is wrong.
3. **Track 2 agreement.** Predicted contact vs contact computed from the SOMA-X hand and the object scan. Report
   per-region F1, fingers and palm only (thumb unreliable there, §2).
4. **A small human-labelled set (optional, owner/team).** Two people label the Feix type of about 40 holds in the
   20 public Track 3 episodes from the video, independently. This gives κ, our human ceiling, and an in-domain test
   for families and types. About 1–2 h of work.
5. **Downstream (later).** Do predicted contacts improve the contact-anchored retargeting on public twins
   (sim_vs_ref, FlashCHORD)? That reuses the existing pipeline.

## 6. Hypotheses and the experiments that would falsify them [H]

PENDING the reviews (numbers depend on what pretrained models report).

## 7. Plan and cost [E]

PENDING the reviews (dataset access and model choices). Price anchor: RTX PRO 6000 96 GB on Vast, about
$1.04–1.18/h on demand (`docs/gpu-rental/report.md`).

## 8. Owner decisions needed

PENDING.
