# Can the chain be used commercially? Replacements for the non-commercial parts (2026-12-04)

**Owner, 2026-12-04 (evening):**
> "Is there replacements that we can use to make this model useable commercially like can we build the missing pieces
> or find opensource alternatives that we can use or modify. btw so what if they are trained on cc by nc data"

**Status of this note.** This is **not legal advice**. It collects facts to hand to a lawyer.
- A research subagent read every source listed: LICENSE files, NGC and Hugging Face model cards, licence PDFs, court
  PDFs and statute text.
- I re-checked two points myself (2026-12-04 22:35 UTC): the Meta MHR LICENSE and the NVIDIA Isaac ROS pose-estimation
  LICENSE are both Apache-2.0.
- Everything else is [L] as the subagent read it, with its URLs. "Unclear" means the code is permissive but the weights
  or the training data are not.

**Abbreviations for NVIDIA licences:**
- **NV-NC:** NVIDIA Source Code License-NC, research or evaluation only.
- **NV-EULA:** NVIDIA Deep Learning Models License. It has no non-commercial clause, but allows NVIDIA GPUs only, no
  reverse engineering and no stand-alone redistribution, and requires an indemnity. Read from the 2021 "21-08" PDF;
  confirm it is still the current version.
- **NV-OML:** NVIDIA Open Model License: "commercially usable", derivative models allowed.
- **NV-OMA:** NVIDIA Open Model Agreement: "commercially usable", with an indemnity.

## 1. What is non-commercial today, and the best replacement found

| Part (today) | Today's licence | Commercial replacement | Its licence | What it costs us |
|---|---|---|---|---|
| Stereo depth: FoundationStereo (NVlabs) | NV-NC | **The same network, commercial weights:** the TAO FoundationStereo model on NGC, or C-Fast-FoundationStereo on Hugging Face | NV-OML / NV-OMA, "ready for commercial use" | Run them through TAO or ONNX, never with the NVlabs NC code. Fallbacks: Isaac ROS ESS (NV-EULA), then OpenCV SGBM (Apache-2.0, much noisier). |
| Object tracking: FoundationPose (NVlabs) | NV-NC | **Isaac ROS FoundationPose:** Apache-2.0 code plus an NGC model with a tracking mode | NV-EULA, "does not require additional training for commercial applications" | NVIDIA GPU and TensorRT only. Fallback: MegaPose / GigaPose code (Apache-2.0 / MIT) retrained on Google Scanned Objects only, then Open3D ICP (MIT). |
| Hand model: MANO | non-commercial; also bans training for commercial use | **Meta MHR** (Momentum Human Rig): articulated fingers, linear blend skinning, 127 joints | **Apache-2.0** (checked) | Our fit uses MANO vertex indices (fingertips 744 / 320 / 443 / 554 / 671, part labels), which must be redone on MHR. |
| Image → 3-D hand: WiLoR (+ Ultralytics YOLOv8) | CC-BY-NC-ND + MANO + AGPL | **SAM 3D Body** (outputs MHR; has its own hand detector), plus MediaPipe Hand Landmarker | SAM License: no non-commercial clause; trade-control and military limits; indemnity; Meta may change it. MediaPipe: Apache-2.0 | YOLOv8 is out unless we buy the Ultralytics Enterprise licence. |
| Contact: HACO | CC BY-NC 4.0 + MANO | **Geometry:** distance from the fitted hand to the tracked object mesh | our code + Open3D (MIT) | No permissive learned contact model was found. We already measured that HACO's labels added nothing over geometry. |
| Hands23 | data and weights NC (EPIC-KITCHENS VISOR) | not needed (OWLv2 / SAM2 + geometry) | Apache-2.0 | nothing |
| Already fine | | MediaPipe, OWLv2, SAM2, DINOv2, Grounding DINO, video_to_data / FlashCHORD, our code; the Track 3 dataset (cc-by-4.0, attribution) | | |

**Can we build the missing pieces ourselves?** Yes, for most of them:
- the pressure map, friction LP, hand fit, contact and physics code are already ours;
- the hand fit would be ported from MANO to MHR;
- the only parts we should not try to rebuild are the two foundation networks, stereo and pose. NVIDIA already sells
  or gives commercial weights for both.

## 2. "So what if they are trained on CC BY-NC data?" Short answer: it is unsettled, and contracts matter more than copyright

- **Creative Commons' own guidance** (creativecommons.org/using-cc-licensed-works-for-ai-training, May 2025):
  - CC licences "have no effect" where no copyright permission is needed, e.g. fair use or a statutory exception.
  - Where permission is needed, NC applies to all uses that need it.
  - CC also says that in many cases neither the model nor its outputs would be a derivative work.
- **USA:** decided case by case.
  - *Bartz v. Anthropic* (N.D. Cal., June 2025) found training on lawfully acquired books "exceedingly transformative"
    and fair use.
  - *Kadrey v. Meta* (June 2025) found for Meta only on its record, and warned that "in most cases the answer will
    likely be" that such training is not fair use.
  - *Thomson Reuters v. Ross* (D. Del., Feb 2025) **rejected** fair use for a **non-generative** AI tool. Our models
    are non-generative.
  - The US Copyright Office report Part 3 (May 2025, pre-publication) says copying weights infringes only where the
    model memorised expression.
  - All of these are first-instance rulings or guidance.
- **EU:** the DSM Directive Art. 4 allows commercial text and data mining of lawfully accessible works unless the
  rightholder reserved it.
  - Unlike Arts. 3, 5 and 6, a contract **can** override Art. 4.
  - Whether "NC" counts as a reservation, and whether Art. 4 covers selling the trained model, is unsettled.
- **UK:** *Getty Images v Stability AI* (High Court, Nov 2025) held that model weights that store no copyright works
  are not an "infringing copy". The training claim was not decided.
- **Contracts are the bigger risk.**
  - Datasets that are licences you accept at download bind whoever accepted them, whatever copyright law says: MANO,
    ARCTIC, ShapeNet (which binds the employer), HO3D and FreiHAND.
  - MANO and ARCTIC expressly ban training for commercial use.
  - HaMeR, WiLoR and HACO also **load MANO when they run**, so MANO's terms bind us directly, not only through
    training data.
  - Whether such terms bind someone who only uses weights trained by another party is a question for the lawyer.
- **Commercial weights trained on NC data still carry some risk.** SAM 3D Body was trained partly on InterHand2.6M and
  DexYCB (both CC BY-NC). NGC FoundationPose's Objaverse training set contains CC-BY-NC objects. The licensor grants
  commercial use, but we indemnify the licensor (SAM License §5b, NV-OMA §7, NV-EULA §2.6).

## 3. Proposed commercial chain, and how to check it costs no accuracy

1. **Stereo:** C-Fast-FoundationStereo or TAO FoundationStereo.
   - [H] Depth error within 10 % of today's on our stereo pair.
   - Falsify: per-pixel depth difference and downstream object path error on public development episodes.
2. **Object pose:** Isaac ROS FoundationPose.
   - [H] Same path error as today (3–5 mm).
   - Falsify: `scripts/traj_decomp.py` ADD-S W+X on the same 20 public episodes as step 3.
3. **Hand:** MHR + SAM 3D Body + MediaPipe, with our stereo-anchored fit ported to MHR.
   - [H] The step-1 pressure-map numbers hold: feasibility agreement ≥ 0.85, ρ ≥ 0.5.
   - Falsify: rerun `scripts/pressure_map.py` with MHR on the fresh split.
4. **Contact:** geometry only (already measured to be at least as good as HACO).

**Open risks:** NVIDIA terms (NVIDIA GPU and TensorRT only, encrypted models); the SAM License can change and ends if
we sue Meta over IP; MediaPipe's model card names "research and entertainment" as its primary use; patents were not
checked.

**Sources for the parts proposed (as read 2026-12-04):**
- github.com/NVlabs/FoundationStereo (NV-NC)
- catalog.ngc.nvidia.com/orgs/nvidia/teams/tao/models/foundationstereo (NV-OML)
- huggingface.co/nvidia/c-fast-foundationstereo (NV-OMA)
- catalog.ngc.nvidia.com/orgs/nvidia/teams/isaac/models/dnn_stereo_disparity (ESS, NV-EULA)
- github.com/NVlabs/FoundationPose (NV-NC)
- catalog.ngc.nvidia.com/orgs/nvidia/teams/isaac/models/foundationpose (NV-EULA)
- github.com/NVIDIA-ISAAC-ROS/isaac_ros_pose_estimation (Apache-2.0, checked)
- github.com/facebookresearch/MHR (Apache-2.0, checked)
- github.com/facebookresearch/sam-3d-body (SAM License)
- MediaPipe Hand Landmarker model card (Apache-2.0)
- mano.is.tue.mpg.de/license.html
- ultralytics.com/license
- the Creative Commons AI-training guidance, the US Copyright Office report Part 3, the Bartz and Kadrey orders
  (CourtListener), EU Directive 2019/790 Arts. 4 and 7, and [2025] EWHC 2863 (Ch).

**Candidates checked and rejected:**
- **non-commercial:** MonSter, Stereo Anywhere, FoundPose, Any6D, BundleSDF, Handy, HaMeR (needs MANO), Hamba;
- **unclear** (permissive code, but the weights or training data are not): RAFT-Stereo, IGEV, CREStereo,
  Selective-Stereo, DEFOM-Stereo (its larger variants are non-commercial), MegaPose, GigaPose, SAM-6D, CosyPose, NIMBLE,
  GHUM (licence form-gated);
- **datasets:**
  - non-commercial: InterHand2.6M and DexYCB (CC BY-NC 4.0), HO3D, FreiHAND, ARCTIC (which also bans training for
    commercial use) and SceneFlow (no commercial licence available);
  - HOT3D is mixed: its hand annotations are CC BY-NC-SA.
