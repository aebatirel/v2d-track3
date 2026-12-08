# Literature review: hand pressure and contact force from vision, physics and wearable labels (2026-12-03)

Scope: pressure and force only (grasp type and contact location are in `lit-grasp-type.md` and `lit-contact.md`).
CPU only, $0, nothing downloaded beyond paper PDFs and web pages.

Labels: **[L]** full paper or README opened; **[L-abs]** abstract or record only; **[L-2nd]** only through a citing
source; **[I]** my inference; **[E]** estimate; **[H]** hypothesis, with the experiment that would falsify it;
**[C]** arithmetic done here. Every URL opened is in §8.

## 1. Answer in one paragraph

A learned pressure head that outputs calibrated newtons per hand region is not realistic for us yet. All good
vision-pressure labels come from one of three sources, and none matches our setting:
- **Sensel Morph pads:** PressureVision, EgoPressure and EgoMyo. These cover a bare hand on one flat pad only.
- **Tactile gloves:** EgoTactile, EgoTac, OpenTouch, EgoTouch and TouchSight. The glove hides the skin cues vision
  relies on, and the calibration is per sensor, or missing.
- **Simulation:** EgoPHI and TactoHand. Forces from a simulator or from object motion, not measurements.

Transfer is weak [L]:
- PressureVision → ContactLabelDB: volumetric IoU 41 % in domain falls to 9 %; the reverse to 2 %.
- Temporal Pearson against real glove forces: 0.27 bare-hand (TouchSight), 0.51 in-domain gloved (EgoTac).
- A pad-trained model predicts 5.7 N for an 8.2 N hard press.

Physics is the stronger backbone [L]. With known mass and friction and good tracking, errors are about 1–2 N per
contact: HOForce normal MAE 1.0 N, Pham et al. per-finger SD 2.3 N, EgoPHI 0.5–1.35 N. All three say motion does not
determine the internal squeeze.

Recommendation, in three layers:
1. **Physics module, the backbone.** Keep our friction-cone LP. Feed it object-mass bands and smoothed accelerations.
   It gives a certified lower bound on the grip force.
2. **Human safety-margin model.** Turn the minimum into an expected grip force. Calibrate it on a dataset that has
   measured finger forces, known mass and motion (Pham et al.'s ManipulationKinodynamics).
3. **Pretrained vision prior.** Use EgoTac (Apache-2.0 data, MANO-vertex output) or HOPE. It says where force sits
   and how it varies over time, not how many newtons. Fuse it through Pham's projection: the physics-consistent force
   closest to the vision prior.

## 2. Vision-based pressure estimation

Notes:
- Errors are as the authors report them.
- "C-IoU / V-IoU" is contact IoU / volumetric IoU, in %, on held-out subjects unless stated.
- A Sensel Morph pad limits labels to a hand pressing one flat, rigid surface.

| method (venue) | input | output | label source | data | reported errors | 3-D objects? | code / weights / data / licence |
|---|---|---|---|---|---|---|---|
| **PressureVision** (ECCV 2022) [L] | single RGB, 4 static overhead cameras (exocentric) | 2-D pressure image in the pad plane, 9 log bins | Sensel Morph: 185×105 FSR grid, 1.25 mm pitch, ≥ 0.5 kPa, 99th pct 82 kPa | 36 participants, 16 h, 4 cameras (64 h of video), 36 actions; test 6 people, ≈ 490k images | temporal acc 96.2 %, C-IoU 55.8 %, V-IoU 41.3 %, MAE 39.9 Pa/pixel. Mean force: high prompt GT 8.16 N vs predicted 5.73 N; low 3.24 vs 3.63 N | No ("leave … more diverse shapes to future work"). Occluded parts predicted as zero | Code + data MIT. Data 960 GB full, 140 GB reduced; repo archived |
| **PressureVision++** (WACV 2024) [L] | single RGB hand crop, 7 webcams (exocentric) | pressure image + 6-D contact label (5 fingertips + force level) | Sensel Morph (182k full train frames) + **weak labels from prompts** on 106 objects / 20 locations | 51 participants, 2.9M frames at 15 FPS; mean total force 19.6 N (high prompt), 3.6 N (low) | full test: contact acc 89.3 %, C-IoU 41.9 %, V-IoU 27.5 %. Weak test: contact acc 80.5 % (= human annotators). **Cross-dataset V-IoU: PV-DB → CL-DB 9.2 %, CL-DB → PV-DB 2.3 %** | Fingertip contact only; magnitude supervised only on the pad | Code MIT; weights on Dropbox; ContactLabelDB "still working on dataset hosting" |
| **EgoPressure** (CVPR 2025 Highlight) [L] | RGB (± hand pose); 1 head-mounted + 7 Azure Kinect RGB-D | image pressure; **PressureFormer**: pressure on the MANO UV map (HaMeR backbone) | Sensel Morph 240×169.5 mm, pressure projected onto fitted MANO meshes | 21 participants, 5.0 h, 4.3M RGB-D frames, 30 Hz, 31 gestures; test 6 people | ego→ego PressureVisionNet: C-IoU 55.7, V-IoU 38.6, MAE 53.6, temporal acc 91.7; with GT pose 58.8 / 41.4. PressureFormer: C-IoU 43.0, V-IoU 31.6, MAE 71; UV V-IoU 24.5 vs 16.4. MAE is labelled "Pa" in one caption and "kPa" in the table header; magnitudes match Pa | No; authors plan objects as future work | Data "pre-release" on Google Drive, no data licence stated (site CC BY-SA 4.0); PressureFormer code "coming soon" |
| **EgoPressDiff** (2026) [L-abs] | egocentric video + pose + mesh + depth | UV pressure (video diffusion) | EgoPressure | EgoPressure ego view | "> 34 % relative V-IoU gain" | No | project page only |
| **EgoTactile / EgoPressureDiff** (ICML 2026) [L] | egocentric RGB clip (head/neck DJI, 720p); optional text: object weight, material, subject attributes | 162 glove-sensor values or heatmap | glove, 162 sensors, 0–350 N, ≈ 17 Hz; readings < 5 N zeroed, scaled by 200 N | 12 participants, **63 everyday objects (incl. pot 446 g, mug 350 g, glass bowl 273 g)**, 768 clips, 5.82 h, green screen; bare-hand subset (gloved hand off-camera, metronome-paired) | object-held-out (**5 test objects**): EgoPressureDiff temporal acc 96.4, C-IoU 56.3, V-IoU 38.9, MAE 3.4 N; PressureVision 24.5 / 16.8 / 9.2 N. In-the-wild (30 clips): PressureVision C-IoU 13.4, MAE 14.0 N. **Cross-trial human repeatability MAE 4.5 ± 1.0 N** | Yes (grasps of real objects), but labels come from a glove | Data HF, **CC BY-NC 4.0**, 5.48 GB; code GitHub |
| **EgoTac** (2026, arXiv v2) [L] | egocentric RGB frame history | force + contact on 2 × 778 MANO vertices | EgoTac-SC glove (264 force sensors) + OpenTouch + 7 contact-only datasets | 5.7M pairs; EgoTac-SC 3.9M frames, 857 clips, 24 environments incl. kitchens | in-domain MAE_act 0.056 N/vertex, **temporal Pearson 0.506**; contact F1 0.71–0.85 (HOT3D, H2O, ARCTIC) | Yes (gloved) | Code GitHub; model HF; data HF **Apache-2.0**, 458 GB |
| **HOPE** (NeurIPS 2026) [L] | monocular video + HaWoR hand mesh | per-vertex normal pressure (kPa) + contact on MANO, contact-gated | OpenTouch glove (linearly converted to kPa), PVDB pad, DexYCB/ARCTIC distance contact | OpenTouch 1,644 train / 190 test clips | OpenTouch: vertex F1 0.680, MAE 1.23 kPa (3.73 on contact vertices) vs PressureVision 1.55. Near-bare-hand: 2 **uncalibrated** fingertip sensors, so Spearman only | Yes | Code `github.com/subin6/hope` (licence not checked) |
| **TouchSight** (2026) [L] | monocular egocentric RGB, bare hand | taxel force + MANO contact | HumanTouch 500 h glove corpus [L-2nd] + 20 h of generated bare-hand re-renders | 54,931 episodes | bare-hand test: MAE_act 10.0, V-IoU 0.30, **temporal Pearson 0.27** | Yes | Release not checked |
| **TouchAnything / EgoTouch** (2026) [L] | head + 2 wrist cameras | 16 × 16 map per hand | JQ-Industries fabric glove, 256 channels, 8-bit, MAE on normalised values | 20 h, 2.1M frames, 1,891 episodes, 208 tasks | relative gains only (+5 % C-IoU with wrist views) | Yes (gloved) | HF 88.5 GB, no card or licence |
| **EgoMyo** (2026) [L] | egocentric video + wrist sEMG | contact + force on hand surface | Sensel Morph (newtons from the SDK, "without independent" calibration) | 50 participants, 5.75M frames | regional force MAE vision 6.35 N vs sEMG 5.33 N; with GT contact 7.31 vs 5.62 N | No (pad) | — |

Touch-JEPA (2026) [L-abs] learns tactile representations self-supervised from video and adds a few labels; it reports no
newton-level results.

Takeaways:
- **[L] Bare skin vs glove:**
  - Every bare-skin label with metric pressure comes from a flat pad.
  - Every 3-D-object label comes from a glove.
- **[L] Gloves change what vision can use.** HOPE and TouchAnything state that the glove covers the cues vision
  relies on: skin blanching, deformation, nail colour.
- **[L] Calibration is weak.**
  - OpenTouch's public annotations lack per-taxel physical calibration (EgoTac §5).
  - HOPE's real-object test uses uncalibrated sensors.
- **[L] Magnitude is the weak output.**
  - Contact location transfers.
  - Force magnitude reaches temporal correlation 0.27–0.51.
  - EgoMyo finds that vision localises contact well, but sEMG estimates magnitude better.
- **[I] Vision and physics agree on the split:** vision for where, something else for how much.

## 3. Force from vision and physics for object manipulation

| work | estimates | needs | accuracy vs reference | limits stated |
|---|---|---|---|---|
| **Pham, Kheddar, Qammaz, Argyros, CVPR 2015** [L]; **Pham, Kyriazis, Argyros, Kheddar, TPAMI 2018** [L] | 3-D force per fingertip (5 digits) on rigid objects, from one RGB-D camera (markerless hand-object tracking) | mass, inertia, contact points, friction; RNN learns the internal-force split, SOCP projects to physics | Dataset of 3.2 h, 193 configurations, Tec Gihan 50 N transducers. Measured net-force mismatch AHRS vs sensors 0.33 N. Best model (KDN-VF-F, closed-loop): per-finger error mean −0.04 N, **SD 2.30 N from vision** (2.20 N from IMU kinematics). Filtered acceleration from vision: net force error SD 0.72 N (central differences: 8.94 N) | static prismatic grasps only; "a given motion can generally be caused by an infinity of possible force distributions"; human repeat variability SD 0–2 N cited |
| **HOForce** (2026) [L] | normal + tangential fingertip forces, both hands, object–object forces | single-view RGB-D, **known mass, inertia, friction** (finger μ = 1.5 from skin–polycarbonate data) | 32 sequences with PaXini PX6AX tactile sensors: **normal MAE ≈ 1.02 N** (−24.5 % vs best baseline), 3-D vector error 1.22 N | "object motion alone cannot uniquely determine the forces … two opposing fingertips can squeeze harder" |
| **EgoPHI** (ECCV 2026) [L] | dense normal force on hand and object meshes, one RGB image + object mesh | sim-generated labels (SOFA) | 2 FTIR-instrumented objects, 8 participants, ≈ 2,000 frames: object-force MAE 0.48 N (cube), 1.35 N (cylinder); sim vs real Spearman 0.60–0.76 | no mass input, so no equilibrium enforced; normal only; simple shapes |
| **TactoHand** (2026) [L] | contact, proximity, 3-D force fields on the hand | **motion-derived labels with a 1 kg reference mass**: Newton–Euler wrench, then a friction-cone allocation regularised by magnitude and smoothness | no measured-force validation; rollout errors only | "vertex forces are non-unique estimates, not measurements" |
| **Physical Interaction** (Hu et al., SIGGRAPH Asia 2022) [L-abs], **HOIC** (SIGGRAPH 2024) [L-abs] | plausible contact forces during RGB-D hand-object reconstruction | object dynamics | plausibility, not force GT | — |
| **Ehsani et al., CVPR 2020** [L] | contact points + forces from RGB video, supervised by simulating effects (PyBullet) | YCB meshes, 2-D keypoint labels | **no force GT**: 174 videos, 8 objects, scored by keypoint reprojection after simulation | forces only "meaningful" in imitation |
| **Li et al., CVPR 2019** [L] | whole-body motion, contacts, forces/torques on tools from monocular video | trajectory optimisation, generic 74.6 kg body | Parkour MoCap with force plates: hand force error 108–113 N, sole 138–144 N | no hand-level validation |
| **Park et al., CVPR 2016** [L] | forces on the camera wearer (ski, bike) | egomotion dynamics | gravity / scale vs IMU | not hand-object |
| **EgoPhys** (2026), **ForceSight** (2023) [L-abs] | peak force on articulated objects; robot end-effector force goal | robot / gripper force sensing | EgoPhys peak-force MAE 5.2 N | robot labels, not a human hand |
| **D-Grasp**, **ArtiGrasp**, **PhysHOI** [L-abs] | physically plausible synthesis by RL in simulation | sim | forces are simulator outputs | not validated against measured forces |
| **Fingernail imaging** (Mascaro & Asada 2001 [L-2nd]; Grieve et al. 2010 [L-abs]; overview 2011 [L-abs]; Fallahinia & Mascaro 2020–21 [L-abs]) | 3-D fingertip force from nail and skin colour | close-up camera, controlled light, **per-fingernail calibration** ([L-2nd], TBME 2008) | RMS 0.3 N normal (6 % of 10 N), 0.3 N shear (Grieve 2010); 0.5 N normal (2011); max RMS 8.4 % at 30 fps (2021) | flat surfaces; nail must face the camera |

[I] Physics wins when mass, friction and a clean trajectory are known. Pham's 2.3 N per-finger SD is about the
human trial-to-trial variability (0–2 N cited by Pham; 4.5 N cross-trial MAE in EgoTactile).

## 4. Wearable tactile and pressure datasets usable as labels

| dataset | sensor layout | video sync | egocentric | size | access / licence |
|---|---|---|---|---|---|
| **EgoTactile** (2026) [L] | glove, 162 sensors over palm and fingers, 0–350 N, ≈ 17 Hz | 15 Hz master clock (sample-and-hold); bare-hand subset paired by metronome (onset / release gap 105 / 118 ms) | yes (head + neck) | 12 subjects, 63 objects with weights, 5.82 h | HF, CC BY-NC 4.0, 5.48 GB |
| **EgoTac-SC** (2026) [L] | glove, 264 force sensors + hand-tracking glove, mapped to MANO | yes | yes | 3.9M frames, 857 clips, 24 environments | HF, Apache-2.0, 458 GB |
| **OpenTouch** (2025) [L] | FPC glove, 169 taxels (16 × 16 electrodes on piezoresistive film), Rokoko pose glove, Aria glasses 1408² at 30 Hz | visual cue on screen; 30 Hz, ≈ 2 ms latency | yes | 5.1 h, 2,900 clips, 14 environments | GitHub + Google Drive (gdown); licence not stated; no per-taxel force calibration |
| **EgoTouch** (2026) [L] | JQ fabric glove 16 × 16 per hand (8-bit) + Rokoko; head + 2 wrist cameras | software sync | yes | 20 h, 2.1M frames | HF, 88.5 GB, no licence |
| **HumanTouch** (Xspark AI, 2026) [L-2nd] | full-palm glove, 275 trusted taxels per hand | yes | gloved video | 500 h | access unknown |
| **ActionSense** (NeurIPS 2022 D&B) [L] | conductive-thread gloves, ≈ 682 taxels per hand (palm 23 × 19, fingers 13 × 4 / 11 × 4, thumb 5 × 9); **open fingertips, no tip coverage**; calibrated with a postal scale | timestamps (no hardware sync described) | yes (Pupil Core world camera) | 10 subjects (9 complete), 778 min (543 min kitchen) | CC BY-NC-SA 4.0 |
| **STAG** (Nature 2019) [L] | knitted glove, 548 piezoresistive sensors, ≈ $10 | README: images "for illustration only" | no | 135k frames, 26 objects; weight-prediction set 1.06 GiB | research-only, non-commercial |
| **Luo et al. textiles** (Nature Electronics 2021) [L-abs] | knitted gloves, socks, vest, ML self-calibration | not stated | no | > 1M tactile frames | Dropbox; code `YunzhuLi/senstextile`; licence not stated |
| **PiMForce** (NeurIPS 2024) [L] | PPS TactileGlove 65 nodes + 5 fingertip sensors, ≤ 55 N/cm², 40 Hz; Manus pose; 8-channel sEMG | yes | **no video** | 21 subjects, 22 grasps, 0–20 N | project page |
| **ADL-21** (Sensors 2021) [L-abs] | Tekscan Grip 4256E, 361 sensels, 18 regions | none | no | 22 subjects, 21 ADLs | Zenodo, CC BY 4.0, 49.7 MB |
| **ManipulationKinodynamics** (Pham 2018) [L] | 5 three-axis fingertip transducers on instrumented box, bottle, mug; AHRS | CSV only, no video | no | 193 experiments, 3.2 h; mass, inertia, μ, contact points per experiment, SI units | archive on core-cloud; licence not stated |
| HOForce sensor set [L] | PaXini tactile on fingertips | yes | RGB-D, third person | 32 sequences | release not stated |
| OSMO [L-abs]; Touch in the Wild, FreeTacMan, DexUMI [L-abs / L] | 12 three-axis glove sensors; gripper GelSight-type pads; robot-hand tactile on exoskeleton tips | yes | mixed | — | robot-embodiment labels, not bare-hand pressure |

[I] For our kitchen objects, the best label sources are:
- **EgoTactile**: real grasps of a pot, mug and bowl, with object weights.
- **EgoTac-SC**: kitchens, MANO-vertex format, permissive licence.
- **ManipulationKinodynamics**: the only set with measured finger forces **and** known mass, friction and motion,
  exactly what a margin model needs.

## 5. Physics and biomechanics priors

**5.1 Net wrench from motion (Newton–Euler).** Inputs:
- object mass m and inertia I_c (about the centre of mass c);
- the tracked pose, giving linear acceleration a, angular velocity ω and angular acceleration α;
- gravity g;
- contacts i at points p_i with inward normals n_i.

Equilibrium:

  Σ_i f_i + w_env,f = m (a − g)
  Σ_i (p_i − c) × f_i + w_env,τ = I_c α + ω × (I_c ω)

Friction cone per contact (point contact), with optional soft-finger torsion (Buss et al. 1996 [L-2nd]):

  ‖f_i − (n_i·f_i) n_i‖ ≤ μ (n_i·f_i),  n_i·f_i ≥ 0;  soft finger: |τ_n,i| ≤ e_i μ (n_i·f_i)

**5.2 Minimum-force problem.** Boyd & Wegbreit (IEEE T-RO 2007) [L]:
- minimise max_i ‖f_i‖ subject to equilibrium and friction;
- it is an SOCP; a pyramidal-cone approximation makes it an LP;
- their dual gives certified lower bounds.

Alternatives:
- minimise Σ_i n_i·f_i (our LP);
- per-contact bounds: for each j, minimise n_j·f_j; often 0, because others can carry the load.

When is the solution a valid **lower bound** on the true forces [I, from convexity]? The true forces must be a
feasible point. That holds when:
- (a) the modelled contact set contains every real contact, palm included;
- (b) μ_model ≥ μ_true; a larger cone only enlarges the feasible set;
- (c) the mass used is ≤ the true mass. The optimum scales linearly with m when the environment carries no load.

If any of these fails, the "bound" can exceed the truth.

**5.3 What humans add.** [L-abs] unless noted.
- **Grip follows load, with a small individual safety margin** above the slip limit. It adapts to friction about
  0.1 s after contact; slips are corrected in 60–80 ms (Johansson & Westling 1984; Westling & Johansson 1984).
- **Grip anticipates inertial load during arm movements** (Flanagan & Wing 1997).
- **Tangential torques** of 0–50 N·mm raise the slip force in proportion. The margin stays constant across loads
  (Kinoshita et al. 1997). Torque-dominated holds (a pan by its handle) need much more grip than the weight alone
  suggests.
- **Finger shares in 5-digit lifts** of 200–800 g: index 42 %, middle 27 %, ring 18 %, little 13 %, constant across
  weights. Sandpaper vs plastic cuts grip about 40 % (Kinoshita et al. 1995).
- **Pinch requirements for daily tasks** (Smaby et al. 2004): 1.4 N (remote button) to 31.4 N (plug insertion);
  9 of 12 tasks need < 10.5 N.
- **A 300 g object oscillated in precision grip** (eNeuro 2024) [L]: grip 10–12 N falling to about 8 N. Excess over
  the slip force: 4.61 ± 2.58 N. This implies grip / slip-force ratios of about 1.6–2.4 [C].
- **Skin friction**: HOForce used μ ≈ 1.5, from fingertip-on-polycarbonate measurements of 1.25 ± 0.29 and
  1.61 ± 0.49 at 5 N [L-2nd]. Our earlier note cites dry skin about 0.5 and moist skin above 1
  (`docs/research/grasp/human-hand-biomechanics.md` §6).

**5.4 Expected human grip.** Model [H]:

  F_grip,human(t) ≈ k · F_min(t; m, μ) + F_0

- k is about 1.3–2.5 [E, from §5.3];
- F_0 is a small baseline squeeze.

Falsify: on ManipulationKinodynamics (§4), compute the LP minimum from the logged mass, contacts and friction, and
regress the measured normal forces on it. Reject the model if the coefficient of variation of k across the 193
experiments exceeds 0.4, or if R² < 0.5.

**5.5 Worked scale [C].** A 1 kg pot held still in a two-finger opposing pinch on vertical faces:
- each digit's tangential load is mg/2 = 4.9 N;
- the normal force needed is ≥ 4.9/μ: 9.8 N at μ 0.5, 4.9 N at μ 1;
- the handle torque raises this further.

## 6. What is observable, and realistic accuracy

**Observable from object motion** [L, Pham; HOForce; TactoHand]:
- The net non-gravitational wrench on the object, if m, I and the gravity direction are known.
- With unknown mass only the mass-normalised wrench w/m: timing, direction, relative size. TactoHand trains on
  exactly this, with a 1 kg reference.
- The inertia from our scans needs a density assumption. Hollow pots and cups break uniform density.

**Not observable from object motion:**
- **Internal (squeeze) forces**: the null space of the grasp map. For k point contacts, the dimension is
  3k − rank(G); two fingertips leave one free squeeze along the line joining them [I; the two-contact rank deficit is
  from Lynch & Park, cited in `human-hand-biomechanics.md` §7].
- The friction coefficient.
- Load sharing between contacts beyond the rank of the grasp map.
- Pressure distribution inside a contact patch.

**Partly observable from appearance** [L, PressureVision]:
- fingertip blanching, pad deformation, joint hyperextension, cast shadows;
- only for visible, bare digits;
- occluded digits are predicted as zero.

In egocentric kitchen grasps the loaded fingers are often behind the object [I].

**Realistic accuracy for us** [E]:
- **Physics lower bound, public episodes (mocap), mass within ±30 %:** ±30 % from mass (linear), plus acceleration
  noise (Pham: 0.72 N net-force SD with filtered vision kinematics), plus up to a factor 2 from μ (0.5 vs 1).
- **Physics on eval episodes:** only our perceived poses may be used (integrity rule), with 2–3 cm reference
  errors. Double differentiation amplifies these, so heavy smoothing (Gaussian or algebraic differentiators, Pham
  Table 4) is mandatory. Only slow, gravity-dominated phases will be reliable.
- **Expected human grip** (bound × k): error dominated by the spread of k across people. The literature margin
  spread is ±50 % of the excess [E].
- **Vision head zero-shot on our frames:**
  - contact and onset / release timing: plausible;
  - absolute newtons: not trustworthy;
  - temporal correlation with true force: expect ≈ 0.3–0.5 (TouchSight 0.27, EgoTac 0.51 in domain).

## 7. Recommendation

**7.1 Architecture: physics backbone, vision prior.**

1. **Mass prior per object** [H]. There are four routes:
   - (i) the owner weighs or looks up the real items (best, if accessible);
   - (ii) shell or solid volume from our scans × density band (Ego2X uses 0.5 / 1.0 / 1.5 g/mL [L-abs]);
   - (iii) EgoTactile's measured weights for similar objects (pot 446 g, mug 350 g);
   - (iv) report all outputs per mass band, since they are linear in m.
2. **Wrench from trajectory.** Smooth the poses before differentiating (public: mocap; eval: perceived only). Mark
   frames with acceleration spikes invalid, as TactoHand does, rather than allocating force to them.
3. **Friction-cone LP / SOCP** (existing) on our perceived MANO contacts. Output:
   - per-contact minimum normal force;
   - minimum total grip;
   - feasibility flags.

   Add the soft-finger torsion option. Use μ_model at the high end (1.0–1.5) so the result stays a lower bound (§5.2).
4. **Human-margin layer.** F_expected = k · F_min. Fit k and its spread on ManipulationKinodynamics, then check it on
   EgoTactile peak forces versus object weight.
5. **Vision prior.** Run EgoTac (MANO-vertex force and contact, Apache-2.0 data) and HOPE (MANO-vertex kPa) zero-shot
   on public-episode frames. Use them for:
   - which vertices carry force;
   - relative modulation over time.
6. **Fusion** (Pham's offline correction) [L]: minimise Σ_i ‖f_i − s·f̂_i‖² subject to Newton–Euler and the friction
   cones.
   - f̂ is the vision prior.
   - The scale s is set by the margin model, never by the vision head's absolute units.
   - The result reproduces the observed motion by construction.
7. **Outputs:** per contact region and total grip, as {lower bound, expected, vision-prior range}, with validity
   flags.

**7.2 Falsification tests before any spend.** All CPU; the GPU inference for EgoTac and HOPE is small.
- **H1 (margin model):** see §5.4. If it fails, report only lower bounds.
- **H2 (vision-prior contact):** do EgoTac / HOPE contact maps on public frames agree better with our geometric
  contacts than plain proximity does? Falsified if vertex F1 vs our contacts is ≤ proximity-only F1.
- **H3 (vision-prior magnitude):**
  - Hypothesis: within public episodes, Spearman ρ between predicted total force and the physics F_min over held
    phases is > 0.5.
  - If ρ ≤ 0.3, keep vision for location only.
  - This check reads mocap-derived quantities, so it is a **diagnostic**, run after inference.
- **H4 (bound validity):** on ManipulationKinodynamics, the LP minimum with μ_model ≥ the logged μ must never exceed
  the measured forces. Any violation means missing contacts or wrong frames.

**7.3 Training our own head: not now.** No in-domain labels exist. Gloves change appearance, and pads are flat.

Later routes: (a) fine-tune EgoTac or HOPE on EgoTactile (non-commercial licence); (b) collect a small in-domain set
with a tactile glove on a second person's hand (EgoTactile's bare-hand protocol) or sensors on replica objects. Cost
not estimated; hardware quotes needed.

**7.4 Integrity note.**
- Physics labels built from public-episode mocap are ground-truth-derived.
- Using them as **training targets** for a pressure head needs the owner's explicit decision under the CLAUDE.md
  rules.
- Using them for diagnostics after inference (H3) is allowed.
- On eval episodes, every force must come from perceived poses only.

**7.5 Access steps for the owner.**
- **EgoTac:**
  - code `github.com/Mr-Zwkid/EgoTac`, weights on HF `wkzhang/EgoTac` (code and model licence not read; GitHub API
    blocked here);
  - data Apache-2.0, 458 GB; download only if fine-tuning.
- **HOPE:** `github.com/subin6/hope`. Check the LICENSE and whether weights are released.
- **EgoTactile:** HF `HustleHard/EgoTactile`, CC BY-NC 4.0. Decide whether non-commercial terms fit challenge use.
- **EgoPressure:** Google Drive pre-release, no data licence stated; email the authors before use.
- **OpenTouch:** gdown from `OpenTouch-MIT/opentouch`, no licence stated; ask the authors.
- **ManipulationKinodynamics:** archive linked from `jrl-umi3218/ManipulationKinodynamics`, no licence stated; ask
  the authors (needed for H1 / H4).
- **PressureVision / PressureVision++:** MIT; PV++ data not hosted.
- **ActionSense:** CC BY-NC-SA 4.0.
- **STAG:** research-only licence.
- **ADL-21:** CC BY 4.0.

## 8. Sources

**Opened (URL as opened):**
- PressureVision: https://arxiv.org/abs/2203.10385 , PDF v3 (full text), https://github.com/facebookresearch/PressureVision
- PressureVision++: https://arxiv.org/abs/2301.02310 , https://arxiv.org/pdf/2301.02310 , https://pressurevision.github.io/ , https://github.com/pgrady3/pressurevision2
- EgoPressure: https://arxiv.org/abs/2409.02224 , https://arxiv.org/pdf/2409.02224 , https://yiming-zhao.github.io/EgoPressure/
- EgoPressDiff: https://arxiv.org/pdf/2606.06872 (abstract)
- EgoTactile: https://arxiv.org/pdf/2606.09243 , https://egotactile.github.io/ , https://huggingface.co/datasets/HustleHard/EgoTactile
- EgoTac: https://arxiv.org/pdf/2608.15060 , https://egotac.github.io/ , https://huggingface.co/datasets/wkzhang/EgoTac-SC
- HOPE: https://arxiv.org/pdf/2608.06192 , https://subin6.github.io/page-hope/
- TouchSight: https://arxiv.org/pdf/2609.20414
- TouchAnything / EgoTouch: https://arxiv.org/pdf/2605.13083 , https://jianyi2004.github.io/TouchAnything-Website/ , https://huggingface.co/datasets/zhouzhoujy/EgoTouch
- EgoMyo: https://arxiv.org/pdf/2611.34224
- Touch-JEPA: https://arxiv.org/pdf/2610.28519 (abstract)
- Tactus: https://arxiv.org/pdf/2610.39076 (abstract)
- OpenTouch: https://arxiv.org/pdf/2512.16842 , https://opentouch-tactile.github.io/ , https://github.com/OpenTouch-MIT/opentouch
- Pham et al.:
  - https://openaccess.thecvf.com/content_cvpr_2015/papers/Pham_Towards_Force_Sensing_2015_CVPR_paper.pdf
  - https://hal.science/hal-01356138/document
  - https://github.com/jrl-umi3218/ManipulationKinodynamics
- HOForce: https://arxiv.org/pdf/2611.23871
- EgoPHI: https://arxiv.org/pdf/2608.13014
- TactoHand: https://arxiv.org/pdf/2610.39585
- EgoPhys: https://export.arxiv.org/abs/2610.11347 (abstract)
- Ego2X: https://export.arxiv.org/abs/2611.24138 (abstract)
- Ehsani et al.: https://arxiv.org/pdf/2003.12045
- Li et al.: https://arxiv.org/pdf/1904.02683
- Park et al.: https://openaccess.thecvf.com/content_cvpr_2016/papers/Park_Force_From_Motion_CVPR_2016_paper.pdf
- Abstracts via export.arxiv.org/abs:
  - ForceSight 2309.12312
  - D-Grasp 2112.03028
  - ArtiGrasp 2309.03891
  - PhysHOI 2312.04393
  - Hu et al. 2209.10833
  - HOIC 2405.02676
  - OSMO 2512.08920
  - Touch in the Wild 2507.15062
  - FreeTacMan 2506.01941
  - DexUMI 2505.21864 (PDF also)
  - Fallahinia & Mascaro 2004.02311, 2109.15231
- Fingernail imaging: https://digitalcommons.usf.edu/esb_facpub/103 , https://digitalcommons.usf.edu/esb_facpub/6
- ActionSense: https://action-sense.csail.mit.edu/ , https://action-sense.csail.mit.edu/dataset_info.html , https://github.com/delpreto/ActionNet
- STAG: https://github.com/Erkil1452/touch , https://stag.csail.mit.edu/
- Luo et al. project: https://senstextile.csail.mit.edu/
- PiMForce: https://arxiv.org/pdf/2410.23629
- ADL-21: https://zenodo.org/records/4607289
- Boyd & Wegbreit: https://optimization-online.org/wp-content/uploads/2007/10/1794.pdf
- PubMed abstracts via NCBI E-utilities (efetch):
  - PMID 6705863 (Westling & Johansson 1984)
  - 6499981 (Johansson & Westling 1984)
  - 9006993 (Flanagan & Wing 1997)
  - 3582528 (Johansson & Westling 1987)
  - 7758447 (Kinoshita 1995)
  - 9310447 (Kinoshita 1997)
  - 15558375 (Smaby 2004)
- Instrumented object, eNeuro 2024: Europe PMC full text PMC10849037.

**Only through search snippets or citing sources [L-2nd]:**
- Buss, Hashimoto & Moore 1996.
- Mascaro & Asada 2001 (and the 0.5 N thesis figure).
- Per-fingernail calibration (TBME 2008).
- HumanTouch (via TouchSight).
- Liu & Sung friction (via HOForce).

**Failed:**
- nature.com (Luo et al. 2021): redirect to login. Not retried.
- openreview.net PDF (ActionSense): returned HTML.
- rpal.cse.usf.edu PDFs (haptics10, tbme08): returned HTML.
- web.stanford.edu Boyd page: 404; PDF returned HTML. Used the optimization-online copy.
- Europe PMC full text PMC3661894: HTTP 500.
- GitHub API (`gh api`, licence fields): blocked for this session. Licences were read from README pages only.
- humangrasp.io: frameset; followed to stag.csail.mit.edu.

## 9. Addendum 2026-12-07 09:07 UTC: force by grasp type (owner question: "past papers on the grasp taxonomy also showing how much force there are for each grasp types")
- **Feix, Bullock & Dollar, IEEE ToH 2014**, two parts ("Analysis of human grasping behavior: object characteristics and
  grasp type", vol. 7 no. 3; "... correlating tasks, objects and grasps", vol. 7 no. 4). Full text read (Yale GRAB Lab PDFs).
  - They report **object mass and grasp size per grasp type** (Part I, Fig. 10), **not measured forces**. "Power grasps are
    generally applied to large and heavy objects"; intermediate and precision grasps are used for similar objects.
  - 92 % of objects weigh ≤ 500 g. Heavy (> 350 g) and large (> 5 cm) objects: 89 % power grasps. Small (< 2 cm) and light
    (< 20 g) objects: precision grasps only 61 % of the time.
  - Task force is a qualitative label: "weight" (grip force set by the object's weight) in 60 % of instances,
    "interaction" in the other 40 %, where "the mass of the object does not give any information on the grasp force".
- **Measured force per grasp type** in daily use is scarce: normative data exist mainly for maximum cylindrical grip and
  pinch strength (PMC10477324 says so). Glove studies give finger-segment force distributions for maximum power grip
  (CDC/NIOSH report, stacks.cdc.gov/view/cdc/210725). Not found: a per-grasp-type table of forces used in everyday tasks.
- **Physics prior for lifting (from memory, not re-read today):** grip force scales with load force with a safety margin
  above the slip limit (Westling & Johansson 1984). Our pressure map's median, about 19 N per kg (2× weight), is in
  that range for moderate friction. To verify before use.
- **Use for us:** a magnitude check of pressure-map forces needs mass and friction (the "weight" holds), not grasp type.
  Grasp type could check the spatial pattern instead (palm share for power grasps, fingertips only for precision).
