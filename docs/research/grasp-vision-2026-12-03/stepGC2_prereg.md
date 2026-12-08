# GC2 pre-registration: the fit's contact pull, grasp type on correct hands, and grasp type from images (2026-12-07, 18:20 UTC)

**Owner (2026-12-07, after the GC result):** "You can do all 3"
- (1) refit without the uniform pull;
- (2) the frozen rules on correct hand poses;
- (3) grasp type from images, with the fitted hand only for where the hand touches.

Frozen with the scripts named below before any of these runs. CPU here plus the Gemini API. Public episodes only; no
ground truth is read.

## Literature (focused review, 2026-12-07)
- **ObMan** (Hasson et al., CVPR 2019; arXiv 1904.05767 §3.2, read today):
  - attraction applies only to regions often in contact, vertices near the object in ≥ 8 % of ObMan grasps: "the
    fingertips and part of the palm";
  - it decays to negligible beyond a threshold;
  - attraction alone raised penetration in their ablation (Table 3).
- **HOMan** (Hasson et al., 3DV 2021; arXiv 2108.07044, read today):
  - uses ObMan's local interaction term;
  - it lowers penetration depth and the contact percentage.
- **ContactOpt** (Grady et al., CVPR 2021; arXiv 2104.07267, read today):
  - optimises the hand toward a contact map predicted by DeepContact, not toward every nearby vertex;
  - soft-tissue contact is modelled by a contact radius.
- **Ours** (`hand_fit.py`): every vertex within 15 mm is pulled to within 2 mm. None of the three does that. GC found
  near-total finger contact in both grasp classes (`results/gc-20261207/`).

## Arms (option 1 and the conditioned arm of option 3)
- **Setup:**
  - `pressure_map.py --pull_region / --pull_by_hold / --fit_report`, with `hand_fit.py` `pull_verts`;
  - otherwise identical to GC's rerun: `--gt none --no-anchor --hand_dump`, the 13 E2E and 3 dev episodes, 47 holds;
  - run by `scripts/gc2_run.sh`.

| Arm | Pull may act on | Role |
|---|---|---|
| B | all vertices (the frozen fit; reproduces GC) | reference for fit quality |
| F0 | no vertex (penetration, image, stereo, smoothness and prior terms unchanged) | H-GC3 mechanism test |
| FR | ObMan-style regions: the distal segments of thumb and fingers + the palm (wrist / thumb-CMC vertices; 485 of 778) | H-GC4 primary arm |
| FC | per hold, from the IMAGE: Hands23 power → FR's region; Hands23 precision → fingertips only (266 of 778) | option 3, type-conditioned fit |

- **Caveat on the regions:** they come from dominant joints, so they include the nail and dorsal sides of the segments.
  ObMan's regions are volar patches, so ours are coarser.
- **FC conditioning:** uses Hands23's per-hold class from G2 (`g2_type.json` `h23`, image-only), never GL's labels.

## Option 2 (rules on correct hands): BLOCKED at freeze time
- **HOGraspNet:** needs the owner's form URL, not yet in the HF store.
- **YCB-Affordance** (Corona et al. 2020; hand-posed MANO grasps with Feix labels on YCB CAD models; research-only):
  - found as an open substitute;
  - its grasp files sit in its GitHub repo, and attaching that repo was denied in this session.
- The test is fixed now for when either source opens. `gc_classify.py`'s rules are applied unchanged to the true hand
  and object, with contact by signed distance at 10 mm.
- **H-GC5:** κ(coarse class from the rules, coarse class of the dataset's Feix label via `feix_taxonomy.csv`) ≥ 0.40.
  - not falsified → the rules work on correct hands, so GC's failure is the fit's;
  - falsified → the rules themselves fail.

## Option 3 (image typing)
- **Labeller:** Gemini, a model family other than GL's labellers, through the API (`scripts/gc2_gemini.py`).
  - Model: `gemini-pro-latest`; the served version is recorded.
  - It gets the same GL guide (unchanged), the hold's `holds.json` entry and the hold's sheet. One call per hold, no
    other context.
  - Two independent passes. A malformed answer is re-requested once.
- **Expected cost:** a smoke call on one hold (H01; its answer was discarded) used about 3.1 K input and 0.7 K
  output + thinking tokens on `gemini-3.1-pro-preview`. 94 calls ≈ $1.5 at list prices ($2 / $12 per M; estimate),
  well under $6. The measured token counts are reported.
- **Parser fix found in the smoke call:** the model sometimes wraps the JSON object in a one-element list, which is
  now accepted.
- **Combined spec (descriptive):**
  - type from the images (Gemini pass 1; Hands23 alongside);
  - where from the FC fit: per hold, the share of frames each part touches, and the LP load share per part.
  - Scalars only.

## Hypotheses
Scored by `scripts/gc2_score.py`. Same holds as GC: classified holds whose two GL passes agree (41).
- **H-GC3 (mechanism):** with the pull off (F0), precision holds lose proximal-finger contact.
  - Statistic: over the GL-consensus precision holds, the median of the mean of index- and middle-proximal contact
    share.
  - < 0.80 → not falsified; ≥ 0.80 → falsified. On GC's dumps (= arm B) this statistic is 0.93 (scorer crash test).
- **H-GC4:** under FR, the frozen classifier's coarse4 κ vs the consensus is ≥ 0.40.
  - F0 gets the same test, as a secondary verdict.
- **No-harm (decides whether FR or F0 may replace the default fit; descriptive otherwise):** a refit arm passes if,
  against B over the same holds:
  - the median of the per-hold 2-D joint error rises by no more than 20 %;
  - the median 3-D joint error rises by no more than 20 %;
  - the median share of vertices deeper than 2 mm rises by no more than 0.02.
- **H-GC6 (option 3):** Gemini pass 1's coarse4 vs the GL consensus, κ ≥ 0.40.
  - Falsified → the GL labels are model-specific, and image typing is not settled.
  - Also reported: Gemini pass 1 vs pass 2 (reliability), Gemini vs Hands23 (power vs not), Feix cell agreement.
- **Descriptive:**
  - per arm: the frozen classifier's power-vs-not κ, coarse distribution and cells;
  - per-part contact shares by class;
  - fit quality;
  - LP feasibility at μ = 1 (share of lifted frames) and the palm's load share on power holds, vs B;
  - FC's classifier κ, flagged as partly circular: FC is conditioned on Hands23, which agrees with GL at κ 0.49.

## What would change what we do
- **H-GC3 not falsified and H-GC4 not falsified with no-harm:** FR replaces the uniform pull. The fitted hand then
  carries grasp type.
- **H-GC3 not falsified, H-GC4 falsified:** the pull was part of it, but the poses still miss type. Type comes from
  images (option 3), and the fit stays for where the hand touches.
- **H-GC3 falsified:** the fit's contacts come from the pose estimate itself (MediaPipe / WiLoR fingers in egocentric
  views), not the pull.
- **H-GC6 not falsified:** an independent image model reproduces the labels, so image typing is usable as the type
  source.

## Disclosure (before freezing)
- Smoke tests, no labels compared:
  - `pressure_map.py --pull_region none --fit_report` on episode 26 (1 hold): ran in 50 s; 2-D error median 19.5 px,
    3-D 17.9 mm, 3.4 % of vertices deeper than 2 mm;
  - one Gemini call on H01 (answer discarded);
  - `gc2_score.py` crash test on GC's outputs as arm B, with a constant dummy label file.
- The analyst knows GC's and GL's results (see their READMEs).
