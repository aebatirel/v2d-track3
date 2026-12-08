# Literature check for steps A–C (2026-12-05, about 07:20 UTC)

A research subagent read the sources below. It marked each item [checked] (it opened the source) or [unchecked]. I have
not re-read them myself. The owner's go-ahead for A–C came at about 07:10 UTC. This note was written before step B's
detector and step C's masks existed.

## 1. Pose metrics for symmetric objects (step A)
- **BOP replaced ADD / ADI (ADD-S) with VSD, MSSD and MSPD** [checked].
  - Hodaň et al. 2018 (arXiv 1808.08319) say ADI "can be un-intuitively low because of many-to-one vertex matching".
  - The BOP 2020 paper (arXiv 2009.07378) adds that average distances depend on surface sampling.
- **MSSD** (bop_toolkit `pose_error.py`) [checked]:
  - the largest per-vertex distance, minimised over the object's symmetry set;
  - continuous symmetries are sampled so that the farthest vertex moves at most 1 % of the diameter per step.
- **Inference:** symmetries are rotations, so no symmetry absorbs a slide along the axis. MSSD would have flagged the
  episode 11 blue cup. The centroid term of `scripts/path_metrics.py` gives the same protection for one-axis symmetric
  objects with no symmetry sets.
- **VSD** compares visible surfaces only. It misses a slide whose moving part is hidden, e.g. under a stacked cup.
- **[H] to test later:** MSSD with only the cup's rotational symmetry flags the same tracks as the centroid term.
  Falsified if MSSD on episode 11 stays below 2× ADD-S while the centroid error is over 20 mm.

## 2. Ground-truth-free physical plausibility of several objects (step B)
- **VeREFINE** (arXiv 1909.05730; MIT) [checked]: PyBullet simulation with a fitted support plane, plus a depth and
  normal score. Static scenes.
- **SporeAgent** (arXiv 2201.00239; MIT) [checked]:
  - signed distances between object surfaces classify each object as **intersecting / in contact / floating**, with
    ε = 1 cm;
  - stability from the centre of mass over the support points.
- **Mitash et al.** (arXiv 1710.08577) [checked]: a tree search with physics settling. No code found.
- **PhysPose** (arXiv 2503.23587) [checked]: collision cost on convex pieces plus a gravity cost; MegaPose average recall
  on YCB-Video rose from 0.620 to 0.707. No code found.
- **Ren et al., IJCV 2017** [checked]: multi-object tracking with signed-distance models that penalises surface points
  inside another object.
- **Caveat (all of them):** they assume static scenes on a table. A held object legitimately floats. Nested cups
  legitimately overlap in convex or filled approximations, so penetration must be measured on the real surfaces.
- **Consequence for B:** use surface-to-surface penetration between our tracked meshes (SporeAgent-style, ε = 1 cm),
  not a floating test. In episode 11 a hand really touches the blue cup.

## 3. Mask-based verification scores (step C)
- **FoundationPose's ranking network** [checked]: RGB-D crops, no mask; NVIDIA non-commercial licence.
- **MegaPose's coarse score** (Apache-2.0) [checked]: no mask.
- **CNOS** (MIT) [checked]: DINOv2 template similarity; most errors are misclassifications.
- **SAM-6D** [checked]: no licence file found, so treat it as not commercially usable.
- **Hand occlusion** (arXiv 2605.23523) [checked]: methods "remain highly vulnerable to severe occlusions by hand grasps
  despite the use of explicit masks".
- **Inference for our score:** silhouette IoU penalises a correct pose when a hand covers the object. VSD-style
  exclusion of hidden pixels lets an oversized mesh hide behind the hand. Our IoU uses the same mask for every arm, so
  hand occlusion lowers all arms alike. It adds noise, not bias between arms. That is a known limit for step C.
- **Commercial use:** SAM, SAM 2, DINOv2, MegaPose, CNOS and bop_toolkit are permissive [checked].
