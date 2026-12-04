# Object-track error with the mesh frame factored out (2026-12-04, diagnostic, CPU, $0)

Owner, 21:3x UTC: "we only checked the meshes for mesh accuracy but not for the object tracking … a mesh might not
perform perfect compared to scan but it might be fitted better to the video and the object path is correct."

**What was run:** `scripts/traj_decomp.py` (committed with this folder), on the cloud VM's CPU, about 4 min. Inputs:
- the G1 object tracks (`runs/20261025-g1-022fece/perc2m/ep*/poses.npz`, library_v2 templates). These are the
  tracks behind the fresh-split references;
- the public mocap poses and scans. They are read here only, for diagnosis, after inference.

Command, per episode:
```bash
python -I scripts/traj_decomp.py T3_PUBLIC SCAN_MESH_ROOT G1/perc2m/ep$EP/poses.npz $EP
```
Output: `g1_fresh.txt`.

**Four ways to read one track** (500 scan points per object; median over all frames, mm):
- **scorer:** what `score_gate.py` / `score_fit.py` used to label a hold "registered". One world alignment from the
  first 10 frames where every object rests, shared by all objects, with no body-frame offset;
- **objW:** one world alignment per object, fitted over all frames;
- **objW+X:** that, plus one constant body-frame offset X per object (alternating Kabsch). X absorbs any constant
  difference between our mesh's frame and the scan's frame. What remains is the **path error**: how wrong the motion
  itself is, whatever the mesh frame;
- **ADD-S:** the same, but each point is matched to the *nearest* mocap-posed scan point. Turning a symmetric object
  about its axis then costs nothing.

## Result (12 fresh episodes, 18 objects)

| | objects | path error, ADD-S W+X, median (p90) | constant mesh-frame offset X |
|---|---|---|---|
| tracked correctly | 13: pots ×7, rack ×2, pitcher, dust pan, blue cup ×2 (22 and 13) | **2.6–4.5 mm (4.0–8.6)** | 1.0–4.0° and 0.2–11 mm (cup 13: 117°, its symmetry axis) |
| frame-0 detection / identity wrong | ep0 lid, ep11 blue and beige cups, ep23 both boards | 25–53 mm (43–81) | 29–177° and 78–125 mm |

1. **Where frame 0 is right, the path is right to about 3–5 mm.** That holds with library_v2 meshes, whose shapes are
   0.3–0.9 cm (CD-O) from the scans. The mesh frame sits 1–4° and up to 11 mm from the scan frame, but that is a
   constant offset and does not touch the path. On these objects, mesh shape error does not show up as path error.
   This supports the owner's point. It is a small sample, with one mesh version, and not a test.
2. **Every large error is a frame-0 detection or identity error,** as found on 25 Oct: the lid of episode 0, both cups
   of episode 11 and the swapped boards of episode 23. October already has fixed tracks for episode 0 (TRACK_GUARD:
   lid AUC 0.000 → 0.936) and episode 11 (on-table rule: 0.102 → 0.898). The fresh references were built on the older
   G1 tracks. The episode 23 swap is still unfixed.
3. **Correction to the fresh-split write-up:** "object tracking fails on 4 of the 12 episodes (0, 11, 13, 23)" was
   wrong. The scorer's shared alignment flagged two correctly tracked objects:
   - the **episode 0 pot** (scorer 96 mm; per object W 3 mm): the wrongly tracked lid dragged the shared alignment;
   - the **episode 13 cup** (scorer 61 mm; ADD-S 7.5 mm): its track is turned 117° about the cup's own axis, which
     the scorer counted as error.

   The real failures are 3 episodes and 8 of 33 holds (episode 0 lid ×2, episode 11 ×3, episode 23 ×3), not 4 episodes
   and 11 holds.
   - Those 3 wrongly excluded holds (episode 0 pot, 174 frames; episode 13 cup, 42 + 58) only left the (b) pool.
   - (a) pools all lifted frames and never used the label. The pre-registered verdicts stand as computed.
   - Re-scoring (b) with this alignment would be post-hoc and is not done here.

## Limits

- One track version (G1, library_v2 templates). The diagnostic says nothing yet about *other* meshes. Comparing
  meshes on the path needs re-tracking with each mesh (GPU); see `../../tracking-physics-ideas.md`.
- ADD-S can hide a real error on objects that only look symmetric, so both ADD and ADD-S are reported.
- objW+X is generous: it fits 12 parameters per object over the whole episode. For hand–object relations, the world
  alignment must be shared by all objects and hands; the per-object numbers are a lower bound there.
