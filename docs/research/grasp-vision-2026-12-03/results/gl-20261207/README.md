# GL: grasp-type labels for the 47 G2 holds by a blinded model, and the pressure map against them (2026-12-07)

- **Owner:** "okay label the 47 hold with you(a vlm) but we gotta know what kind of grasp types are there first."
- **Pre-registration:** `../../stepGL_prereg.md` with `../../gl_label_guide.md` and the scripts, frozen at c6edcb76
  (11:35 UTC) before any label existed.
- **Data:** public episodes only (the public `ego_cam_a` video, CC BY 4.0); no ground truth. **Cost:** $0 (CPU here;
  four labelling sub-sessions, about 145 K tokens each).

## Verdicts
| Test | Measured | Verdict |
|---|---|---|
| Reliability gate: pass 1 vs pass 2, coarse class (power / intermediate / precision / other) | κ 0.80 (47 holds) | passed (≥ 0.40) |
| H-G2c: the pressure map's palm load share separates power from intermediate + precision | AUROC 0.484 (30 holds, 15 power) | **falsified** |

Per pass: AUROC 0.479 (pass 1) and 0.498 (pass 2). Contact-type κ 0.70. The exact Feix type agrees on 33 of 47 holds
(70 %).

## What grasp types occur in our 47 holds
- Almost all holds are prehensile (43 and 40 of 47 per pass); 4–6 are non-prehensile (flat palm or fingers pushing).
  **No hook** was labelled, not even on the dust pans.
- Coarse consensus (both passes agree): precision 19, power 16, intermediate 2, other 4; the passes disagree on 6.
- Feix types where both passes agree (33 holds):
  - #6 Prismatic 4 Finger, 12 (precision: the thumb against four finger pads, palm free);
  - #3 Medium Wrap, 5, and #1 Large Diameter, 3 (power wraps);
  - #8 Prismatic 2 Finger, 3; #16 Lateral, 2; #2 Small Diameter, 2; #5 Light Tool, 1; #12 Precision Disk, 1;
  - no type (non-prehensile or not visible), 4.
- By object (consensus): the white pot is mixed (power 9, precision 6, disagree 2, other 2); the boards are mostly precision (8 of 11); the pot lid precision (2); the blue cup mostly power (3 of 5);
  the dust pans split (power 2, intermediate 2, precision 1).
- Confidence was low or medium on 46 and 43 holds; the hand was only partly visible in 28 and 21 holds. These are model
  labels, not ground truth (prereg caveat: two passes of one model share its biases).

## Where the failure sits (post-hoc, labelled; `gl_posthoc.txt`, `scripts/gl_posthoc.py`)
- **Hands23 agrees with the model labels**: 26 of 37 holds (κ 0.50; power-power 11, precision-precision 15). In G2,
  Hands23 and the pressure map disagreed (κ −0.03). So the image-based sources agree with each other, and the
  disagreement in G2 came from the pressure map.
- **The minimum-force solution drops the palm.** The palm's load share is 0 on 23 of the 30 holds, power or not
  (median 0 in both classes). The LP finds a fingertip-only solution whenever one exists, so the share cannot carry
  grasp type.
- **Palm contact presence carries some of it.** The fraction of frames in which the fitted hand's palm touches the
  object: median 0.64 on power holds vs 0.28 on the others, but AUROC only 0.556 over the 30 holds. On the 10 holds
  both passes saw clearly (7 power), AUROC 0.905, but with 3 non-power holds this is far too small to read.
- **Hypothesis (new, post-hoc):** palm contact presence of the fitted hand (geometry, not the LP load) tracks the power
  class where the hand is seen well. Falsifier: on an independent labelled set (owner labels, or HOGraspNet's true
  hands with its contact maps), presence AUROC < 0.65.

## Files
- `labels_pass1.json`, `labels_pass2.json`: the model labels per hold (from images; no MANO data).
- `holds_shown_to_labellers.json`: exactly what the labellers saw besides the guide and the sheets.
- `idmap.json`: hold id to episode, hand, object, frames and video frames.
- `gl_score.json` / `.txt` (pre-registered scorer), `gl_posthoc.txt`.
- Sheets (13 MB, regenerable with `scripts/gl_frames.py`): not in git.

## Commands (this container, CPU)
```
G=<scratchpad>/grasp; cd docs/research/grasp-vision-2026-12-03
$G/venv/bin/python scripts/gl_frames.py results/g-20261207/g2_type.json \
  $G/h23run/runs/20261204-gcpP1h23-24ffba0/results/gcp_p1_hands23/hands23/t3/result.json \
  $G/glab/hfds/track_3/public/videos/chunk-000/observation.images.ego_cam_a $G/glab/label $G/glab/idmap.json
# four labelling sub-sessions (prompts: guide + holds.json + sheets only): p1a H01-H24, p1b H25-H47, p2a odd, p2b even
$G/venv/bin/python scripts/gl_score.py $G/glab/idmap.json results/g-20261207/g2_type.json \
  $G/glab/out/pass1.json $G/glab/out/pass2.json $G/glab/gl_score.json
D=$G/gspec/e2e_dl/runs/cpu-20261205-e2e-0a8c001
$G/venv/bin/python scripts/gl_posthoc.py $G/glab/gl_score.json $G/glab/idmap.json $D $G/pm $G/glab/gl_posthoc.txt
```
- For the record, G2's own command (it was not written down in the G README):
  `g2_type.py results/g-20261207/g2_type.json $H --b $D/pm_ep*.json --b_breakdown $D/e2e_breakdown.json --a_dev
  $G/pm/dev18.json $G/pm/dev24.json $G/pm/dev39.json`, with H the Hands23 result above.

## Owner spot check (pending)
- 12 holds drawn at random before the owner saw any label (`random.Random(1).sample` over the sorted ids): H05, H07,
  H08, H09, H14, H17, H25, H29, H31, H32, H37, H42. Sent as a PDF of the same sheets with a one-word answer per hold
  (power / precision / intermediate / other). Scored with `gl_score.py ... OWNER.json` per the pre-registration
  (owner vs model agreement; H-G2c on the owner's labels when ≥ 10 holds).
