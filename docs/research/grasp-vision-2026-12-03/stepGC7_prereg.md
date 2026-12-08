# GC7 pre-registration: does the hand fit start from closed fingers? (H-GC7) (2026-12-08, 12:03 UTC)

**Owner (2026-12-08):** "do whats neccessary".

Proposed in GC2 (`results/gc2-20261207/README.md`) and GC5. Frozen with the scripts named below before the run. CPU
here, $0. Public episodes only; no ground truth is read.

## Why
- Our fitted hands touch with the proximal finger segments on precision holds in 0.93 of frames (GC). Without the
  contact pull it is still 0.83 (GC2).
- True precision grasps touch that way in 0.45 of frames (GC5, HOGraspNet).
- The fit starts from WiLoR's articulation (placement B), moved onto our surface by a translation fit (T). The
  articulated fit then keeps finger rotations near the start (`hand_fit.py` prior: flexion σ 0.6 rad, abduction 0.15,
  twist 0.08).
- If the start is already closed like a power grasp, no fit term can open it much, and a type-conditioned prior
  (H-GC8) is needed.

## Run
- `scripts/gc2_run.sh S`: arm B of GC2 (the frozen fit) plus `pressure_map.py --start_dump`. Same 16 splits, 47 holds.
  - Starting hands go to `$G/gc2/S/start_{b,d}`, fitted hands to `$G/gc2/S/hand_{b,d}` (scratch, MANO-derived).
- `--start_dump` saves, per hold, T = placement B + translation fit (the input of `fit_hold` for fit A), in the
  `--hand_dump` format. It is computed before and independently of the fit, and changes nothing else.
- Scored by `scripts/gc7_score.py`:
  - starting hands from arm S;
  - fitted hands from GC2's arm B dumps (`$G/gc2/B/hand_{b,d}`);
  - the arm S fitted dumps are checked against them.

## Measures
- **Contact:** a part touches in a frame if ≥ 3 of its vertices are within 10 mm (as GC and GC2). Per hold, the share
  of frames.
- **Curl:** per frame, the mean over index and middle of two angles, in degrees:
  - the angle at the MCP between wrist → MCP and MCP → PIP;
  - the angle at the PIP between MCP → PIP and PIP → DIP.

  Taken from the 21 joints (MANO's regressor joints; fingertips are not used). Per hold or trial, the median over
  frames. It is placement-free: it reads articulation only.
- **Reference:** HOGraspNet's annotated hands of GC5's 5 subjects (`hog_extract.py`). Per-trial median curl, then the
  medians by label class.
  - Power 198 trials, precision 133.
  - Neither the reference values nor any curl of our hands was looked at before this freeze (scorer crash test with its
    output hidden).

## Hypotheses (holds: GL consensus classes, as GC2)
- **H-GC7a (contact at the start):** on GL-consensus precision holds, the median over holds of the mean of index- and
  middle-proximal contact share of the STARTING hand.
  - ≥ 0.80 → claim supported: the fingers already wrap at the start.
  - < 0.50 → falsified: the articulated fit's later terms make the contact.
  - In between → partial.
- **H-GC7b (articulation, placement-free):** the median curl of the starting hands on GL-consensus precision holds.
  - Claim supported (WiLoR's fingers are closed like a power grasp) if it is at or above the midpoint between
    HOGraspNet's precision and power medians.
  - Falsified if below.
- **Descriptive:**
  - the same for power holds and for the fitted hands;
  - the curl change from start to fit;
  - by Gemini image type;
  - HOGraspNet curl by Feix class.

## Caveats
- **H-GC7b compares viewpoints:** egocentric single-view estimates (WiLoR) against multi-view fits (HOGraspNet). That
  is the point: whether WiLoR's articulation matches true grasps of the same class.
- **The references differ:** different objects and subjects, so the HOGraspNet medians are a class reference, not a
  matched one.
- **Labels:** our holds' classes are GL's model labels (consensus of two passes), not human labels.

## What would change what we do
- **H-GC7a and H-GC7b supported:** the start is closed and the fit cannot open it. H-GC8 (a finger prior per image
  grasp type from HOGraspNet hands) is the right fix.
- **H-GC7b falsified (start articulation looks like precision) but H-GC7a supported:** the contact comes from placement
  (translation onto our surface, wrist depth), not finger closure. Fix the placement before any finger prior.
- **H-GC7a falsified:** the articulated fit closes the fingers. Re-examine its terms (penetration push, smoothness)
  before H-GC8.

## Disclosure
- `pressure_map.py` gained `--start_dump`; `gc2_run.sh` gained arm S (= B + start dump).
- Crash test of `gc7_score.py` with GC2's fitted dumps standing in for the starting hands, output not displayed.
- HOGraspNet subjects beyond GC5's are being downloaded for H-GC8 / H-GC9. They are not used here.
