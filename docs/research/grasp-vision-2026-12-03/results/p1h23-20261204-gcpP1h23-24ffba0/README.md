# P1 Hands23 stage: run `20261204-gcpP1h23-24ffba0` (2026-12-04)

Hands23 (Cheng et al., NeurIPS 2023; `EvaCheng-cty/hands23_detector` at 1bc0f919) ran zero-shot on public video only:
- Track 3: the 20 public episodes, cam_a, every 6th frame;
- Track 2: the 30 tier-1 episodes, exo camera, every 3rd frame.

It returns, per detected hand: a box, the side, a contact state (no / self / other person / object / object-to-object)
and one of 8 coarse grasp classes. Hands23's "object" contact includes furniture.

Plan, hypotheses and the earlier P1 results: `../../README.md` §6–§6.1. Run details: `docs/work-log.md`, 2026-12-04.

## Run

| | |
|---|---|
| job | `ops/jobs/gcp_p1_hands23.sh` at commit 24ffba0 (`H23_SHA256` pinned afterwards in e65b654) |
| command | `SETUP=none DISK=80 ops/vast.sh create 58067853 20261204-gcpP1h23-24ffba0 'bash ops/jobs/gcp_p1_hands23.sh'` |
| machine | Vast instance 64111977: RTX 4090, the Netherlands, $0.470/h; 32 cores, 126 GB RAM; image pinned in `ops/config.env` |
| time | 17:47–18:26 UTC. Stages: data 10 min, env 2.7 min, weights a few minutes, Hands23 about 20 min (T3 2.2 min at 6.8 frames/s; T2 15.4 min at about 8 frames/s) |
| outputs | HF store `runs/20261204-gcpP1h23-24ffba0/results/gcp_p1_hands23/`. The `hands23/{t3,t2}/result.json` files (3 MB and 21 MB) stay in the store only |
| cost [M] | **$0.30** (Vast credit $8.912 → $8.609). P1 total so far is about $1.98, against the $6–9 estimate |
| end | The box destroyed itself; `ops/vast.sh show` listed 0 instances at 18:26:29 |

This folder holds:
- `t3_hands23_score.json` and `t2_vision_h23.json`: the pre-registered scores;
- `t2_hands23_baselines.json`: the post-hoc check;
- `logs/`: the box logs and pip freeze;
- `hands23_weights/`: weights provenance;
- `fetch_score.sh`: fetches the outputs and reproduces every number here.

## Weights provenance (owner-accepted unverified download)

The weights' only published source is the authors' UMich page. Its TLS certificate is expired, and no mirror or
checksum is published. On 2026-12-04 the owner accepted an unverified download on the rented box, for that one URL.

What the run did and recorded (`hands23_weights/`):
1. **A verified download first.** curl refused it with exit 60 ("unable to get local issuer certificate";
   `verified_attempt.txt`).
2. **The server certificate.** `CN=all.eecs.umich.edu`, issuer InCommon RSA Server CA 2, valid from 2024-05-08 to
   2025-05-08, SHA-256 fingerprint `16:A4:76:B7:…:2C:AF` (`server_cert.txt`).
3. **The unverified download, this URL only.** HTTP 200 from Apache; Last-Modified 2024-05-24; 467,798,701 bytes
   (`headers.txt`). sha256 `b3d2ff966d8a19b991a3ce170e2d8f86040f614ef2edf4a55423288b278f723c` (`sha256.txt`).
4. **The safe load.** The file was opened with `torch.load(weights_only=True)` on the first try; the numpy fallback
   was not needed. Top-level keys: model, iteration, trainer.
5. **The architecture check.** 586 of 586 tensors match the names and shapes of the model built from the repo's
   config. None are missing or unexpected, and no shape differs. 116.9 M parameters (`load_report.json`).
6. **The copy demo.py loads.** demo.py loaded a re-saved, tensors-only copy, never the downloaded file.
7. **Kept for later runs.** The file and a provenance note are in the store's `weights/` (`model_hands23.pth`,
   `model_hands23.provenance.txt`). The job pins the hash, so later runs load the store copy and check it.

What this does and does not show: the file loads without running code and has exactly Hands23's architecture. It does
not prove the weights are the authors' own. The results below behave like a trained Hands23, for example a 98.5 %
right-hand detection rate on Track 3, which is indirect evidence.

## Results

All Hands23 numbers are zero-shot and descriptive: Hands23 had no pre-registered pass / fail threshold. The scorers
were fixed before any Hands23 output existed:
- `score_t3_hands23.py`, fixed 2026-12-04;
- `score_t2_vision.py`, fixed 2026-12-03.

Ground truth was read only by the scorers, after inference. [M] = measured here; "post-hoc" = written after the
results.

### Track 3 public, egocentric cam_a (pre-registered `score_t3_hands23.py`)

- **Detection.** 884 frames, 1,893 hands. The left hand is detected in 88.7 % of sampled frames and the right in
  98.5 %.
- **Motion proxy (a).** Frame contact vs moving-object frames, pooled over 693 frames, 380 of them moving.
  - Recall 0.963, precision 0.626, accuracy 0.664.
  - Per-episode precision ranges from 0.37 to 0.84.
  - Post-hoc, from the pooled counts: a constant "always contact" predictor scores precision 0.548 and F1 0.71;
    Hands23's F1 is 0.76 and Cohen's κ 0.28.
  - The proxy is weak. A hand resting on a still object counts as a negative, so precision is bounded well below 1.
- **Grasp classes of in-contact hands on moving frames.** Pre-Pris 328, Pow-Pris 272, NP-Fin 27, Pow-Circ 4,
  Pre-Circ 2, NP-Palm 1. There are no grasp-type labels, so these are unchecked.
- **The 8 C1 holds (b).**
  - The holding hand was detected and in object contact in essentially every sampled frame: median share 1.0.
  - Grasp class: mostly Pre-Pris (precision prismatic); some Pow-Pris on the boards and the episode 39 dust pan.
- **Far hands.** Of the hands we place more than 10 cm from every tracked object, 63 of 87 (0.72) are in "object
  contact"; HACO's rate is 0.74.
  - A post-hoc diagnostic (`../p1mano-20261204-gcpP1mano2-717e879/diag_far_hands_table.json`) explains this. In
    episodes 18 and 39, 454 of 474 far hands are within 3 cm of the untracked table.
  - Hands23 marks 55 of 74 of those near-table hands as in contact, and 0 of 2 in the air.
  - So this number is mostly true contact with the table, not a false-positive rate.

### Track 2 tier 1, third-person exo video (pre-registered `score_t2_vision.py`)

The reference is the SOMA-X hand surface: a hand side is in contact if any of its vertices is within 10 mm of the
task object's scan. The scorer uses visible frames, every 3rd frame, and the best detection per side. A side with no
detection counts as no contact.

| model | hand-frames | precision | recall | F1 | accuracy | AUROC | κ (post-hoc) |
|---|---|---|---|---|---|---|---|
| **Hands23** | 15,348 (50.1 % in contact) | **0.775** | 0.677 | **0.723** | **0.740** | — (labels only) | **0.48** |
| Hands23, detected hands only (75.4 % detected) | 11,577 | 0.775 | 0.891 | 0.829 | 0.814 | — | — |
| EgoTac as saved (from P1) | 45,978 | 0.471 | 0.373 | 0.416 | 0.475 | 0.48 | — |
| EgoTac with hands swapped | 45,978 | 0.548 | 0.434 | 0.485 | 0.537 | 0.569 | — |
| "always contact" (post-hoc) | 15,348 | 0.501 | 1.0 | 0.668 | 0.501 | — | 0 |

EgoTac's rows cover every frame, Hands23's every 3rd frame, so the two n differ.

Post-hoc checks (`scripts/diag_t2_hands23_baselines.py`, `t2_hands23_baselines.json`):
- **Above chance, moderately.**
  - κ is 0.48: "moderate" agreement.
  - F1 is 0.72, against 0.67 for "always contact" and 0.57 expected from a coin at each episode's base rate.
  - So F1 alone flatters the result; κ and accuracy (0.74 vs 0.50) are the fairer summaries.
- **The side mapping holds up.** With Hands23's sides swapped against the reference, κ drops to 0.18 and F1 to 0.56.
  Some agreement remains, plausibly because both hands are often in contact at once (not checked).
- **Hand-agnostic** ("some hand in contact" per frame, 7,674 frames, 64.6 % positive): F1 0.85 against 0.79 for
  "always contact"; κ 0.57.
- **Spread over episodes is large.**
  - Per episode, κ has median 0.42 and ranges from 0.08 to 0.94 (29 episodes).
  - F1 has median 0.72 and ranges from 0.35 to 0.96.
  - The weakest episodes have high reference contact rates: episode 11 (86 %, κ 0.08), episode 23 (84 %, κ 0.11),
    episode 21 (65 %, κ 0.14).
- **The foot-task episode 29.** Its reference has no hand contact at all. Hands23 marks 37.8 % of its hand-frames as
  object contact.
  - The reference counts only the task object, so contact with furniture or other things counts as false here; on
    Track 3 that was mostly the table.
  - Untested: no frames were looked at.
- **Grasp classes on hand-frames in reference contact:** Pow-Pris 4,054, Pre-Pris 918, NP-Fin 552, NP-Palm 295,
  Pow-Circ 31, Pre-Circ 1. These are unchecked: Track 2 has no grasp-type labels.

## What this means for the plan

[M]:
- Hands23 is the first model in P1 with a usable zero-shot contact signal on Track 2's third-person video (κ 0.48;
  EgoTac is at chance there).
- On Track 3 egocentric video it finds nearly every moving-object frame. Its precision against the motion proxy is low,
  but that proxy cannot tell resting contact from no contact.

Hypotheses, not tested:
- **Hands23 as an attribute head (§4.2).** It could supply the per-frame "is the hand on an object" and coarse-grasp
  attributes the plan wanted.
  - Falsifying experiment: the labelled crops of §5.4, with G3's thresholds (contact state < 80 %, power class < 70 %).
- **Not a fix for C1.** It cannot repair HACO's vertex placement, which is where C1 failed:
  - Inside every C1 hold, Hands23 already says "contact" in every frame [M]. So gating HACO by Hands23's frame contact
    state changes nothing on those frames.
  - C1 (ii) failed on where the contact vertices lie, not on whether the hand is in contact.

The MANO-stage conclusion stands: C1 and C2 failed, so P2 as designed does not go ahead unchanged, and the redesign is
the owner's decision.

## Reproduce

```bash
bash docs/research/grasp-vision-2026-12-03/results/p1h23-20261204-gcpP1h23-24ffba0/fetch_score.sh 20261204-gcpP1h23-24ffba0
```

It needs the scratchpad inputs used for the MANO stage: the Track 3 public parquets and meshes, `mano/inputs.json`,
and P1's SOMA-X and EgoTac outputs. Scored here on CPU; no further cost.
