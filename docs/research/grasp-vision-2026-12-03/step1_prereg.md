# Pre-registration: pressure map and hand-gap detector on the fresh split (2026-12-04)

Committed before `scripts/pressure_map.py` runs on any fresh-split episode. Nothing below may change after the first
fresh-split run without a dated note here and in `docs/work-log.md`.

**Why.** The owner, 2026-12-04, about 21:55 UTC:
> "the reason I am focused on understanding the grasp is to know where to put pressure on the object so even with or
> without lock or with any embodiment I know where to put the pressure first so that I can replicate the movement as
> close as possible"

**What is built.** `scripts/pressure_map.py`, whose docstring holds the exact definitions. Per lifted frame and object,
from our own mesh (library_v2), our own track and our own reference, with no ground truth:
- **where:** contact patches on the object, from the fitted hand's vertices within 10 mm of our mesh, labelled by hand
  and part (palm, thumb, index, middle, ring, pinky);
- **which direction:** the inward normal of our mesh at each patch;
- **how hard, per kg of object:** the minimum total normal force at μ = 1 and μ = 0.5 (N/kg), from the required
  wrench of our reference trajectory, by the friction LP;
- **who carries the load:** that minimum's split over the labels;
- **what is essential:** labels whose removal makes the motion infeasible;
- **friction needed:** μ_min.

The fit is the frozen setting of `fit_prereg.md`, `{"w2d": 4, "tcap_mm": 30}`. Its object terms now act on **our
mesh**, not the public scan. `--scan_fit` reruns the scan version for comparison.

## Split
- **Fresh public episodes 0, 11, 13, 22, 23, 26, 40–45**, with the same inputs as the fit test:
  - references from run `20261204-refsfresh-4b37922`;
  - tracks and MediaPipe hands from `20261025-g1-022fece`;
  - WiLoR / HACO from `20261204-gcpP1mano2-717e879`.
- Holds of ≥ 15 frames on any object, from our references.
- **Development:** dev episodes 18, 24 and 39 only. The script was written and run on them first (episode 39 at
  about 22:10 UTC; 18 and 24 afterwards).

## Hypotheses and verdicts (`verdict()` in `pressure_map.py`)

**H-hd: the object-free hand flags wrong object tracks** (`tracking-physics-ideas.md` C, written before any data).
- Per hold, hand gap = median over matched frames of the smallest distance from the hand to our tracked surface. The
  hand here is fitted to the image, our stereo joints and the prior only.
- Label: the hold's object is *not tracked*. That means its path error (ADD-S after a per-object alignment and body
  offset, mocap, read only for this label) is > 20 mm.
  - The 25 Oct and today's diagnostics expect 8 such holds: episode 0 lid ×2, episode 11 ×3, episode 23 ×3.
- **Not falsified if AUROC ≥ 0.90.**

**H-mu: on correctly tracked objects, the fitted-hand contacts need no more than skin-like friction**
(`tracking-physics-ideas.md` E, written before any data).
- **Not falsified if μ_min ≤ 1.0 in ≥ 90 % of lifted frames (ours) of tracked objects.**
- Inference side only.
- Known weakness: without a force cap, opposing contacts need almost no friction. μ_min sits at its floor (0.05) in
  most frames on dev, so this is a weak test. It is kept because it was written down before any data.

**H-pm: the ground-truth-free pressure map agrees with the same contacts checked against the true object.**
- The [D] check carries the contacts into the true object's frame, with the scan's normals, the mocap wrench and the
  scan centroid.
- Pooled over frames lifted in both, on tracked objects.
- **Not falsified only if both hold:**
  - feasibility at μ = 1 agrees in ≥ 85 % of frames;
  - Spearman ρ between the two minimum forces (frames feasible in both) is ≥ 0.5.
- These thresholds were chosen **after** seeing dev episode 39: agreement 0.976, ρ 0.82. They are therefore below what
  dev reached, so that only a clear break fails.

**INVALID** (no verdict) for H-mu and H-pm if there are fewer than 100 lifted frames on tracked objects. **INVALID**
for H-hd unless both failed and tracked holds exist.

## Reported without a verdict
- Per hold:
  - load share by label;
  - share of frames where each label is essential;
  - minimum force in N/kg (p10, median, p90);
  - path error and fit time.
- Contacts within 10 mm of the true surface [D].
- **Our mesh against the public scan** (`--scan_fit`): feasibility with our-mesh contacts vs scan contacts. This speaks
  to the owner's mesh question for contacts, not for the path.
- The dev numbers next to the test numbers.

## Known limits
- No mass is known. Every force is per kg of object, and the simulator uses a placeholder 0.3 kg.
- The essential-label test removes one label at a time. With many contacts, a single label is rarely essential, so the
  load share is the more useful ranking.
- Contacts are the human's solution. Another embodiment may need other patches; the required wrench is what
  transfers.
- MANO-derived contact points go only to `--dump` (scratch / private HF store), never to git or chat.

## Command
```bash
python docs/research/grasp-vision-2026-12-03/scripts/pressure_map.py --box WILOR_HACO_DIR --split fresh.json \
  --gt T3_PUBLIC --scans SCAN_ROOT --lib meshes/library_v2 --out pm_fresh.json --scan_fit --dump DUMP_DIR
```
Run per episode (2 workers), then pooled with the script's own `summarise()` / `verdict()`.

## Amendment, 2026-12-04 about 22:20 UTC: after dev 18 and 24, before any fresh-split run
**What dev showed.**
- Pooled dev 18, 24 and 39: H-mu and H-pm are not falsified. Feasibility agreement 0.984, ρ 0.85, μ_min ≤ 1 in 0.944
  of frames.
- **H-hd fails on dev: AUROC 0.37.** The hand gap on episode 24's three "not tracked" holds is 0.0–0.1 mm, the same as
  on tracked holds.
- **Cause, a [D] diagnostic: episode 24 is an identity swap.**
  - Our `wooden_piece_1` track follows the mocap `wooden_piece_2` (centroid path error 8.2 mm after one rigid
    alignment) and vice versa (5.6 mm).
  - The two boards relative to each other are wrong by 299 mm.
  - So the hand really is on the physical object we track; only the name is wrong. Episode 18 gives 2.2 and 1.6 mm on
    its own names, and 20 mm crossed.
- A hand-gap test cannot see a swapped name, by construction. The pre-registered label "path error > 20 mm" mixes
  swaps, which are invisible to it, with misplaced poses, which it is meant to catch.
- A second weakness, seen in the code and not in data: the smallest |signed distance| is near 0 whenever the hand
  crosses the surface at all, however deep it goes.

**Changes, written before any fresh-split run:**
1. **H-hd stays exactly as written** and is reported with its verdict.
2. **New H-hd-b**, written now:
   - Label, [D] only:
     - **misplaced** = not tracked, and our track follows no other object of the episode either: ADD-S path error
       after W and X against every other mocap object > 20 mm;
     - **swapped** = not tracked but within 20 mm of another object. Swapped holds are left out of H-hd-b and counted
       separately.
   - Score: **penetration-aware gap** = median over frames of |smallest signed distance| of the object-free hand to
     our surface. If no vertex is inside, this is the outside gap; otherwise it is the penetration depth.
   - **Not falsified if AUROC (misplaced vs tracked) ≥ 0.90.**
   - **INVALID** with fewer than 2 misplaced holds or no tracked hold.
3. **Positive control, descriptive and with no verdict:** the same gap with our object displaced by 20 and 50 mm
   along ±x, ±y, ±z in its own frame, against the undisplaced tracked holds. This checks that the measure can see a
   misplacement at all, independently of how many real ones the split has.
4. The cross terms are reported, also without a verdict: the original gap against the misplaced label, and the new gap
   against the original label.

H-mu, H-pm, their thresholds and the tracked definition (≤ 20 mm on the object's own name) are unchanged. Dev numbers
for the new items come from a dev rerun with the amended code (`scripts/pressure_map.py`, commit after this note).
