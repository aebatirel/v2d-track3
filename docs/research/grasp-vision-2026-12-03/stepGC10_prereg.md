# GC10 pre-registration: is the hand placed too deep by the contact-mask translation? (2026-12-08, 14:47 UTC)

**Owner (2026-12-08):** "go ahead in all" (GC10 as proposed after GC8).

Proposed in `results/gc8-gc9-20261208/README.md` (post-hoc H-GC10). Frozen with `scripts/gc10_score.py`,
`pressure_map.py --place_mask` and `gc2_run.sh` arms T / TT / TTP before any GC10 arm was run. CPU here, $0. Public
episodes only; no ground truth is read.

## Why
- GC8: a per-type finger prior opened the fingers (precision curl 117° → 83°), but proximal contact on precision holds
  stayed 0.89.
- Post-hoc after GC8: our hands sit too close to the object, already at the start.
  - Palm to object: 14–17 mm on our precision holds vs 26 mm in true precision grasps.
  - Index and middle proximal segments to object: 1–2 mm vs 11 mm.
- Placement has two steps before the articulated fit:
  - **B:** WiLoR's hand, moved to our stereo (MediaPipe) wrist where there is stereo depth.
  - **T:** B translated by up to 30 mm so that the mean displacement of **HACO's predicted contact vertices** to OUR
    surface is zero (`pressure_map.tfit`).
- The articulated fit A then pulls every vertex within 15 mm of the surface to within 2 mm (`hand_fit` 'con'). GC2:
  without that pull, proximal contact on precision holds was still 0.83.

## Literature (focused review, 2026-12-08)
- **HACO** (Jung & Lee, NeurIPS 2025, arXiv 2505.11152; our notes in `lit-contact.md`):
  - labels are vertices within **10 mm**;
  - training uses a vertex-level class-balanced loss, because contact in the datasets is "significantly skewed to
    finger tip regions" — it raises recall away from the fingertips;
  - MOW: precision 0.525, recall 0.607. Held-out egocentric F1 is about 0.56–0.63 (HOT3D, HRDexDB, reported by
    VACO / Vid-HACO). About half the predicted contact vertices are not in contact.
- **Hypothesis [H]:** `tfit` treats HACO's "within 10 mm" as "on the surface" (mean displacement zero). A mask that
  includes proximal and palm vertices then pulls the hand in until those touch.
- **ObMan** (Hasson et al., CVPR 2019): attraction is limited to frequent-contact regions (fingertips and palm). Our GC2
  arm FR used this for the pull, not for placement.
- **ContactOpt** (Grady et al., CVPR 2021): optimises the hand to reach a predicted target contact on both surfaces,
  with a soft-tissue model that allows slight penetration. Its targets are graded, not binary.
- **CHOIR** and **EasyHOI** (2024–25): wrong relative depth makes proximity-based contact attach the hand to the wrong
  surface. Both align hand and object first on likely interaction regions, then refine.
- **Our choice:** place on the fingertip part of HACO's mask only (its most reliable region, and the contact
  that precision grasps need). Arm TT also limits the pull to the fingertips.

## Arms (`scripts/gc2_run.sh`, the same 16 splits and 47 holds as GC2, `--gt none --no-anchor --fit_report --hand_dump`)
| Arm | Placement T (translation fit) | Contact pull in fit A | Finger prior | Role |
|---|---|---|---|---|
| B (GC2, existing) | full HACO mask | all vertices | none | reference |
| **TT** | fingertip vertices of the HACO mask | fingertips (`--pull_region tips`) | none | **primary** |
| T | fingertip vertices of the HACO mask | all vertices | none | placement alone |
| TTP | as TT | fingertips | GC8's type prior (`$G/gc2/gc8_prior.json`) | with the finger prior |

- Fingertip vertices are the distal segments of the thumb and fingers (dominant joint `*_3`, as GC2's `tips`).
- A frame whose HACO mask has no fingertip vertex keeps placement B (no translation). The share of such frames is
  reported.
- Arms T, TT and TTP dump the starting hand with the HACO mask, the placement vertices, B's signed distances and the
  translation (`--start_dump`, scratch only).
- Smoke test, outputs not inspected: on split b26 the default (`--place_mask haco`) reproduces GC2's arm B fitted hands
  and GC7's starting hands exactly (max difference 0). The tips mode runs and writes all keys.

## Hypotheses (GL-consensus classes as GC2, precision holds n = 19)
Contact: a part touches in a frame if ≥ 3 of its vertices are within 10 mm. Per hold, the share of frames; "proximal" is
the mean of the index and middle proximal parts (H-GC3's statistic).

- **H-GC10a1 (HACO covers the proximal segments):** from arm T's dumped HACO masks, on precision holds, the median over
  holds of the share of frames whose mask has ≥ 3 vertices on the index (and middle) proximal parts, averaged.
  - ≥ 0.80 → supported.
  - < 0.50 → falsified: the mask does not ask for proximal contact.
  - Otherwise partial.
- **H-GC10a2 (the translation makes the contact):** proximal contact of placement B (before any translation) on
  precision holds.
  - < 0.80 → supported.
  - ≥ 0.80 → falsified: B is already in contact, and the cause is upstream of the translation.
- **H-GC10b (primary, arm TT):** fitted-hand proximal contact on precision holds < 0.80, AND no-harm against B over the
  47 holds:
  - median 2-D joint error ≤ 1.2 × B;
  - median 3-D joint error ≤ 1.2 × B;
  - median share of vertices deeper than 2 mm ≤ B + 0.02;
  - LP feasible share at μ = 1 ≥ B − 0.05 (new for GC10: removing palm contact could make the load infeasible).

  Otherwise falsified.
- **H-GC10c (arm T, placement alone)** and **H-GC10d (arm TTP)**: the same rule.
- **Descriptive:**
  - proximal and palm contact by class, including power holds (true power grasps use them);
  - curl;
  - the starting hand's proximal contact;
  - palm and proximal distance to the object, against HOGraspNet's (from `results/gc8-gc9-20261208/posthoc_place.json`);
  - frames without a fingertip vertex;
  - translation length;
  - palm load on power holds;
  - by Gemini type;
  - the HACO mask's share by part on precision holds.

## What would change what we do
- **H-GC10b not falsified:** TT replaces the frozen fit for where-to-press. Then:
  - run it held-out on the eval episodes (frozen, GT-free);
  - check the grasp spec and the Franka / multi-finger seeds with it;
  - consider per-type placement (full mask for power holds by image type) if power holds lose their palm contact.
- **H-GC10a1 supported, H-GC10a2 supported, all arms falsified on contact:** the translation is not the only source.
  Look at fit A's other terms with the 2-D keypoints.
- **H-GC10a2 falsified:** B is already in contact, so the depth error is upstream. Next is the stereo wrist placement,
  WiLoR's hand scale, or our object meshes' size, each its own pre-registration.
- **TT falsified on no-harm only:** fingertip-only placement fights the image or the physics. Try ObMan regions (tips +
  palm) for placement.

## Disclosure
- The analyst knows GC7, GC8 and GC9's results and the post-hoc placement table that motivated this test.
- No GC10 arm output exists at freeze.
- The scorer was crash-tested on stand-in data: GC7's arm S with random masks, outputs not inspected.
- Expected cost: 3 arms × 16 splits, about 40 min per arm on the 4 CPUs (two runs: T + TT, then TTP). $0.
