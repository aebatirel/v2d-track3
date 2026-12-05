# P1 MANO stage: WiLoR + HACO zero-shot on Track 3 public (2026-12-04)

The tests (C1, C2, C3, P3) and their thresholds were fixed before any WiLoR or HACO output existed. They are in
README §6 and in the docstrings of `scripts/score_c1_mano.py` and `scripts/score_c2_lp.py`. Nothing was tuned on
these results.

## Run
- **Box:** instance 64097161, RTX 4090, the Netherlands, $0.456/h. Run `20261204-gcpP1mano2-717e879`.
  - Job `ops/jobs/gcp_p1_mano.sh` at commit 717e879.
  - Started 16:00 UTC; inference ended about 17:27; the box saved its outputs, destroyed itself, and was gone by
    17:31 (0 instances).
- **Cost (measured from Vast credit):** this box $0.76 ($9.667 → $8.912). The first box (64093373) was stuck pulling
  its image: $0.04. Total for the MANO stage: **$0.80**.
- **Hand fixes on the box** (details in `docs/work-log.md`, 16:33–16:45; all are in the job file since commit c43b9a7):
  - Hugging Face downloads ran at about 1 MB/s per connection. Fixes:
    - weights fetched by a parallel, sha256-checked prefetch (`scripts/box/prefetch_weights.sh`);
    - the two MANO files downloaded one per call;
    - the weights stage run by hand with the same commands (`scripts/box/weights_manual_64097161.sh`);
    - only the 20 public cam_a videos linked (the job reads nothing else).
  - WiLoR's detector needs `dill`; installed `dill==0.4.1` in the venv.
  - The job was then restarted in place at the same commit. `logs/manual_steps.txt` records this.
- **Inference (measured):** 20 videos, 5246 frames, 11,161 hand detections (2.13 per frame; a hand in 99.9 % of
  frames).
  - 0.45 s per frame, about 40 min.
  - The share of hands HACO marks as in contact, per episode: median 0.82, range 0.45–0.95 (`logs/wilor_haco.log`).
- **Outputs:** WiLoR meshes and HACO per-vertex contact, per detection.
  - In the HF store only (MANO-derived): `runs/20261204-gcpP1mano2-717e879/results/gcp_p1_mano/wilor_haco/`.
  - Scoring ran here on CPU (`fetch_score.sh`). Fitted contact dumps stay out of git.

## Results (8 thin-object holds of public episodes 18, 24, 39; 5 registered: episode 24's tracking is 15–18 cm off)

| test | measured | threshold | verdict |
|---|---|---|---|
| C1 (i) thumb found | median thumb share HACO 0.99 vs MediaPipe 0.30 (+0.69; paired +0.64) | rise ≥ 0.20 | passes (see the false-contact check) |
| C1 (ii) on the surface | placement B after the fit: 49.2 % of contact vertices within 10 mm of the mocap-posed scan (pooled over 5 holds; per hold 0.42–0.62) | ≥ 50 % | **falsified** (narrowly) |
| C2 physics | LP feasibility on 571 lifted frames: HACO 0.772, MediaPipe 0.813; without episode 24: 0.664 vs 0.829 | HACO higher | **falsified** |
| C3 stereo matters | within 10 mm after the fit: B 0.49 vs A (monocular) 0.09; geometry-confirmed thumb share, median: B 0.66 vs A 0.48 | change ≥ 0.05 | not falsified: the stereo wrist fix matters |
| P3 force over time | Spearman ρ of the LP minimum force (HACO contacts) vs EgoTac total force, median over 6 holds: −0.25 (MediaPipe contacts: −0.11) | ρ > 0.3 | **falsified** |

**False-contact check (diagnostic, pre-registered):**
- **What was measured:** hands that our own perception places more than 10 cm from every tracked object.
  - HACO marks contact on 404 of 548 such hands (0.74), and the thumb on 229 (0.42).
  - Per episode: 18 → 0.87 / 0.87; 39 → 0.74 / 0.25; 24 → 0.42 / 0.08 (24's object tracking is unreliable).
- **Correction (post-hoc, 2026-12-04 18:12 UTC):** these hands are mostly resting on the table, which is not
  tracked, so the check does not measure false contact.
  - First reading, withdrawn: "HACO over-predicts contact", based on this check.
  - `scripts/diag_far_hands_table.py`, written after the results, splits these hands by height above the table plane
    in the mocap frame (`diag_far_hands_table.json`).
  - In episodes 18 and 39, 454 of the 474 matched far hands are within 3 cm of the table, so they are most likely
    touching it.
  - HACO marks 0.80 of those in contact (364 / 454). Only 20 hands are clearly in the air (3 cm or more above the
    table), and HACO marks 9 of them (0.45).
  - Hands23, on every 6th frame: 0.74 near the table (55 / 74), 0 of 2 in the air.
- **What this means:** the evidence that HACO over-predicts is weak: 9 of 20 hands in the air. C1 (i) still passes,
  but "thumb found" means "some thumb vertex marked", which HACO does on almost every frame of a hold.

**Per hold (C1):**

| episode | hand | object | frames | MediaPipe thumb | HACO thumb | registration (mm) | B fit within 10 mm |
|---|---|---|---|---|---|---|---|
| 18 | l | dust pan | 11–187 | 0.19 | 0.99 | 3.9 | 0.58 |
| 18 | r | sweeper | 61–219 | 0.15 | 1.00 | 5.8 | 0.42 |
| 18 | r | sweeper | 251–323 | 0.03 | 1.00 | 3.1 | 0.46 |
| 39 | l | dust pan | 44–103 | 0.59 | 1.00 | 7.1 | 0.62 |
| 39 | r | dust pan | 70–292 | 0.28 | 0.87 | 7.2 | 0.45 |
| 24 | l | board 2 | 3–202 | 0.32 | 0.98 | 155 (excluded) | – |
| 24 | r | board 2 | 37–78 | 0.63 | 0.93 | 183 (excluded) | – |
| 24 | r | board 1 | 105–244 | 0.36 | 0.99 | 172 (excluded) | – |

**C2 per object (feasible frames, HACO / MediaPipe):**
- ep18 dust pan: 71 / 65 of 74.
- ep18 sweeper: 42 / 78 of 90.
- ep39 dust pan: 124 / 153 of 193.
- ep24 board 1: 129 / 93 of 139.
- ep24 board 2: 75 / 75 of 75.
- Median contacts per frame: HACO 82 (after merging per 1 cm), MediaPipe 6.

**P3 caveat:** EgoTac's own force signal has not been validated on this footage. Earlier, its force against hand
speed gave ρ 0.05. So P3 measured agreement between two unvalidated signals, and a failure does not say which one is
wrong.

## What it means for the plan (README §7: "If C1 and C2 fail, the contact route as designed does not beat what we have")
- C1 and C2 both fail, so P2 as designed (fine-tune a HACO-style contact head, then train) should not go ahead
  unchanged.
- **Positive findings:**
  - The stereo wrist placement (C3) is clearly better than WiLoR's monocular placement.
  - WiLoR's detector finds a hand in 5240 of 5246 frames (99.9 %), with 2.13 detections per frame, so some are
    duplicates or false detections (not checked).
- **Hypotheses only, not tested here:**
  - H-gate: gating HACO contact by distance to the tracked surface (contact = HACO ∧ within d mm after the fit) would
    remove the contact vertices the fit leaves off the held object, and lift C2.
    - Falsified if, on a new pre-registered split (for example the other 17 public episodes, with holds from our
      references), gated HACO's LP feasibility is not above MediaPipe's.
  - H-domain (weaker after the correction above): HACO marks contact on hands in the air because of the domain gap
    (egocentric, hands close to the camera) versus its training data.
    - Falsified if HACO's contact rate on in-air hands is as high on its own test footage. Our sample is 20 hands.
