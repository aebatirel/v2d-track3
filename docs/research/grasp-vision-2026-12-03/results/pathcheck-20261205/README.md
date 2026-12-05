# Step A: the path check with a centroid term, and what it changes (2026-12-05, CPU, $0)

Owner, 2026-12-05 about 07:10 UTC: "Okay go ahead with all", covering (A) this check, (B) a stacking / false-lift
detector and (C) a masked fit score.

**Why.** ADD-S takes the nearest surface point, so it cannot see a track sliding along an object's own symmetry axis.
In episode 11 the blue cup's track slid 25–47 mm up into a stacked cup while ADD-S said 8.7 mm
(`../meshtrack-20261204-3c18f06/README.md` §5).

**Definition** (`../../scripts/path_metrics.py`; ground-truth side only):
- W and X as before, from `pressure_map.align_WX`.
- Per frame: ADD-S of 300 scan points, and the distance between the scan centroid under our pose and under mocap.
- **Tracked:** median ADD-S ≤ 20 mm **and** centroid error > 20 mm in at most 10 % of frames. The old label was ADD-S
  only.
- **Bad frame:** either error > 20 mm.
- **Why a centroid, not MSSD:** for objects symmetric about one axis (cups, pot), a turn about the axis leaves the
  centroid in place, and a slide along the axis moves it. ADD-S plus the centroid therefore covers what BOP's
  symmetry-aware MSSD would, with no per-object symmetry sets. A literature check (BOP MSSD / VSD and others) is
  running; it will be added here.

**Run:** this session's CPU.
- `rescore_paths.py tracks.json <T3 public> <scans> paths.json` covers 51 tracks: step 1 dev (episodes 18, 24, 39),
  the step 1 fresh G1 tracks (12 episodes), and the 39 distinct step-3 tracks.
- Then `rescore_with_centre.py paths.json rescore.json --pm fresh … --pm ref2_ep0_ep11 … --mt score.json`.
- The code commit is the one that adds this folder.

## What changes (post-hoc and descriptive; published verdicts stand as pre-registered)

| result | old label (ADD-S) | new label (+ centroid) |
|---|---|---|
| step 1 holds relabelled (fresh, dev) | | **none**; every failure was already a failure |
| step 1 H-pm (fresh): agreement, ρ, frames | 0.979, 0.927, 1177 | 0.979, 0.934, 1159 (380 per-frame rows in bad frames dropped) |
| step 2 pressure map, episodes 0 + 11: holds tracked, agreement, ρ | 7 of 7, 0.941, 0.937 | **5 of 7**, 0.946, 0.941: both episode 11 blue-cup holds (the false lift) drop out |
| step 3 tracks relabelled | | **5**: ep11 blue cup (v2, v5mix), ep13 blue cup (v5mix), obb ep12 rack, obb ep18 sweeper |
| step 3 H-mt1: median v5mix − v2; untracked v2 / v5mix | +0.29 mm; 0 / 0 | +0.25 mm; **1 / 2**: under this label the "no more failures" clause **would fail** |
| step 3 H-mt2 hit rate (all arms; v2 vs v5mix) | 0.833; 0.889 (18 pairs) | 0.875; 0.938 (16 pairs) |

**Reading:**
- **Step 1's pressure-map conclusions do not depend on the metric.**
- **The step 3 shape conclusion needs a qualifier for the blue cup.** v5's mesh loses the episode 13 blue cup, which v2
  keeps within 20 mm in 92 % of frames. That track stays a borderline case: 7.9 % of frames over 20 mm, against a 10 %
  limit. Both meshes lose episode 11's stacked blue cup.
- So "fine shape does not move the path" holds for the other five v5 objects and fails for one of six blue-cup
  episodes.
- Per object after dropping bad frames (step 1 fresh):
  - pot 21.9 N/kg;
  - dust pan 18.1;
  - blue cup 8.8;
  - pitcher 24.1, feasible in 0.31 of frames.
  The load shares are as before.

**Files:** `paths.json` (per track: both labels, error summaries, bad-frame indices), `rescore.json`.
