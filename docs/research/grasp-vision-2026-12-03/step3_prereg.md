# Pre-registration: does the mesh decide the object's path? (step 3; written 2026-12-04 ~22:15 UTC, before any run)

**Owner, 2026-12-04, about 21:35 UTC:**
> "a mesh might not perform perfect compared to scan but it might be fitted better to the video perfectly and the
> object path is correct"

Go-ahead for the rental at about 21:55 UTC ("you can go ahead with your steps"; stated cost $1.3–2.3 for steps 2 + 3).

## Run
- Job `ops/jobs/meshtrack.sh`, one RTX 4090-class box, self-destroying.
- Each of the 20 public episodes is re-tracked once per **arm**. An arm is a different tracking-template mesh; nothing
  else changes:
  - perc2 with today's defaults: on-table rule, gated re-proposal, TRACK_GUARD;
  - the same cached stereo depth;
  - every arm takes its vertex colours from library_v2 (`scripts/mesh_variants.py`).
- **Arms** (`meshes/variants_20261204/variants.json`):
  - **v2:** library_v2, the G1 templates.
  - **v5mix:** our October own-track library_v5 where it exists, library_v2 for the rest (pot, lid, boards).
    - v5 objects: blue cup, dust pan, sweeper, rack and pitcher (run `20261025-lib5-c476e68`), plus the beige cup
      fused along the re-tracked episode 11 (`20261025-cups-46b8389`).
    - October measured v5 as worse in shape than v2 on 4 of 5 objects (CD-O in cm, v5 vs v2): pitcher 0.890 vs 0.894,
      dust pan 0.368 vs 0.331, sweeper 0.526 vs 0.316, rack 0.818 vs 0.555, blue cup 0.540 vs 0.523 [D, 25 Oct].
  - **obb:** the control, library_v2's oriented bounding box (a coloured box, same frame).
- Per track, on the box, a ground-truth-free **fit-to-video score** (`scripts/video_fit.py`): the share of the
  rendered mesh's visible pixels whose stereo depth is within 1 cm. The object score is the median over every third
  frame.
- Step 2 in the same job: mkref references for episodes 0 and 11 on the v2 arm's tracks.

## Scoring (agent's CPU, after the run; mocap read only here)
- **Path error** per (arm, episode, object): ADD-S after one world alignment and one constant body offset per object,
  median over frames (`scripts/traj_decomp.py`, ADD-S W+X).
- **Tracked** = path error ≤ 20 mm. A larger error is a frame-0 detection or identity failure: there has been no
  mid-episode loss since 25 Oct.

## Hypotheses

**H-mt1: within the range of our reconstructions, shape accuracy does not decide the path.**
- Over (episode, object) pairs of the six v5 objects that are tracked in both v2 and v5mix:
  - the median path error of v5mix minus that of v2 lies within **±1.0 mm**;
  - **and** v5mix has no more untracked pairs than v2.
- **Falsified otherwise.** A v5mix clearly better than v2 also falsifies it: then shape changes the path, in the
  other direction.
- **Sensitivity check, stated now:** if obb is also within 1.0 mm of v2 with no more untracked pairs, the path is
  insensitive even to a box. Then H-mt1's "not falsified" says nothing about fine shape, and is reported that way.

**H-mt2: the ground-truth-free fit-to-video score picks a good mesh.**
- Over (episode, object) pairs with at least 2 arms tracked, the arm with the highest fit-to-video score has a path
  error within max(1 mm, 20 %) of the best arm.
- Picking an untracked arm counts as a miss.
- **Not falsified if this holds for ≥ 80 % of pairs.**
- Also reported among v2 and v5mix only, where it is not helped by the easy rejection of a box.

**INVALID** if fewer than 10 pairs qualify for either hypothesis.

## Reported without a verdict
- Per arm:
  - untracked pairs (frame-0 failures);
  - path error median and p90;
  - fit-to-video score;
  - run time.
- Per object: all three arms side by side.
- Episodes 0 and 11: the new references' `qa_ref`, then the step-1 pressure map on them (descriptive, separate).

## Known limits
- **v5mix and v2 differ on 6 objects only.** The pot, which dominates the frames, is the same in both.
- The fit-to-video score does not penalise a mesh smaller than the object, because there is no mask.
- A mesh fused along our own track can fit our depth well while track and mesh are wrong together. The mocap path error
  is there to catch exactly that.
- GPU nondeterminism: October saw ±0.002 AUC between identical runs. A 1 mm margin is well above that.

## Note, 2026-12-04 22:45 UTC (before any usable track; the first box produced none)
- **Box:**
  - the first box, an RTX 4090, could not run perc2: the env is compiled for sm_120 only, and perc2 needs more than
    24 GB of GPU memory;
  - the run moves to an RTX PRO 6000, as in the October G1 run. Owner, 22:43: "whatever that is needed".
- **Efficiency change, no change to any comparison:**
  - on the 9 episodes without a v5 object (0, 2, 23, 24, 41–45), the v5mix meshes are byte-identical to library_v2
    (`cmp`);
  - so the v5mix arm reuses the v2 track there instead of re-tracking (marker file `SAME_AS_V2`);
  - those pairs do not enter H-mt1, which uses the six v5 objects only. For H-mt2 they count as a v2 / v5mix tie, which
    the scorer resolves to v2 (the first arm). Hits are unaffected because the two paths are identical.

## Note, 2026-12-04 about 23:30 UTC: obb on a subset (cost), and H-mt2 over different meshes only
**What happened.** The obb arm on episode 0 took 881 s, against 307 s for v2. The box shape triggered many
re-detections: 84 implausible poses, 14 re-detections. All 20 episodes would take about 4 h more for obb alone and
use up nearly all the remaining credit ($7.5).

**What was seen before this choice:**
- episode 0's two video-fit scores (v2);
- perc2's own built-in end-of-run score lines in the obb episode-0 log, which perc2 prints on public episodes (vo AUC
  0.001).
- No path error from `score_meshtrack.py` had been computed.

**Changes:**
1. **obb runs on episodes 0, 12, 18, 21 and 31 only.** A gate on the box (`scripts/box/obb_gate_meshtrack2.sh`) stops
   the other obb runs at start (rc 143).
   - The subset was chosen by object coverage: pot, lid, blue cup, rack, sweeper, dust pan and pitcher. The beige cup
     appears only in episode 11, a known swap.
   - H-mt1's obb sensitivity check is computed on these episodes.
2. **H-mt2 counts only arms whose meshes differ for that object.** v5mix is a candidate only for the six v5 objects;
   elsewhere its mesh is byte-identical to v2. Without this, identical-mesh pairs would be trivial hits.
   - So H-mt2's pairs are: v5 objects (v2 vs v5mix, plus obb where run), and the non-v5 objects of the obb episodes
     (v2 vs obb).
   - The INVALID rule (< 10 pairs) is unchanged.
