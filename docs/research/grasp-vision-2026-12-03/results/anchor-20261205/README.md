# N3: contact-anchored depth for hand frames without stereo (2026-12-05, CPU, $0)

Pre-registration: `../../stepN3_prereg.md`.
- Written about 11:53 UTC, with its depth-grid amendment, before any run.
- Code: `scripts/pressure_map.py --anchor` (commit 8b0b1b1; default off).
- Owner, about 11:30 UTC: "go ahead".

## Verdicts (`anchor_score.json`; 12 test episodes: 0 11 13 23 26 40–45 and dev 24; development case ep 22 excluded)

| | Bar | Result | Verdict |
|---|---|---|---|
| H-anc1: A_D feasibility on monocular lifted frames | rise ≥ 0.10 (≥ 50 frames) | 0.915 → 0.953 (+0.038), 342 frames | **falsified** |
| H-anc2: pooled agreement / ρ(Fmin) | both within 0.02 | 0.964 → 0.973 (+0.009) / 0.925 → 0.934 (+0.009), 1794 frames | **not falsified** |

- **H-anc1's bar was unreachable.** The base was already 0.915 on these frames, so the most any change could add was
  0.085, below the bar.
  - The pre-registration took the bar from the development case (0.16 on ep 22's monocular frames). It did not know
    the test base rate.
  - This is a design flaw of the test. It is not evidence about the anchor either way. The verdict stands as written.
- **The failure mode the anchor targets is rare.** It targets monocular frames with no contact at all:
  - test set: 329 of 342 monocular frames already had contacts without the anchor; 336 with it;
  - the one clear test case is ep 43, with 34 → 41 of 41 frames with contacts and feasibility on the true object
    0.83 → 0.90.
- **No harm overall:** pooled agreement and ρ both rise slightly.
  - Contacts within 10 mm of the true surface on monocular frames: 0.649 → 0.673 (median).

## Development case, ep 22 pitcher (descriptive; this case shaped the rule)
- Lifted frames with contacts: 13 → 28 of 31.
- Feasibility at μ = 1 (ours and on the true object): 0.32 → 0.90. Agreement stays 1.0.
- Episode ρ: 0.459 → 0.679.
- 30 frames anchored; 3 had no contact depth; chosen depth 0.15–0.34 m (median 0.25 m).

## Per episode (monocular lifted frames; A_D feasibility base → anchor; episode ρ base → anchor)

| ep | mono frames | A_D feasible | ρ |
|---|---|---|---|
| 0 | 20 | 0.65 → 1.0 | 0.810 → 0.927 |
| 11 | 5 | 1.0 → 1.0 | 0.829 → 0.831 |
| 13 | 7 | 1.0 → 1.0 | 0.858 → 0.866 |
| 23 | 3 | 0.67 → 0.67 | 0.916 → 0.915 |
| 26 | 5 | 1.0 → 1.0 | 0.768 → 0.775 |
| 40 | 66 | 1.0 → 1.0 | 0.557 → 0.792 |
| 41 | 113 | 1.0 → 0.98 | 0.954 → 0.933 |
| 42 | 45 (51 lifted) | 0.87 → 0.98 | 0.702 → 0.641 |
| 43 | 41 | 0.83 → 0.90 | 0.834 → 0.872 |
| 44 | 1 | 1.0 → 1.0 | 0.424 → 0.462 |
| 45 | 16 | 1.0 → 1.0 | 0.967 → 0.888 |
| 24 (dev for E2E) | 20 (26 lifted) | 0.60 → 0.60 | 0.864 → 0.874 |

- Episode ρ moves both ways: up on eps 0 and 40, down on eps 42 and 45. The pooled ρ rises by 0.009.
- Re-placing a hand that already touched the object changes which fingers carry the load more than whether the grip
  is feasible. The median share total variation is 0.245 → 0.261.

## What this means for the pipeline
- `--anchor` fixes the case it was built for, a hand with no stereo depth placed far from the object (ep 22 pitcher,
  ep 43), and does no measurable harm on the rest.
- The improvement test failed because its bar could not be met, not because the anchor did harm.
- **Recommendation:** turn it on by default, labelled as supported by:
  - the development case;
  - the no-harm test;
  - one test case (ep 43).
  It is not supported by a passed improvement test. A fair improvement test needs episodes where monocular frames
  lack contacts. Few public episodes have them.

## Run record
- CPU here, 11:56–13:02 UTC, 26 runs, 4 at a time. Command per episode and arm:
  `pressure_map.py --box <WiLoR/HACO box run 20261204-gcpP1mano2-717e879> --split e2e_ep<N>.json --gt <T3 public>
  --scans <scans> --lib meshes/library_v2 [--anchor]`.
  These are the E2E inputs: step-3 v2 tracks plus the board fix, references of run `20261205-refsv2-7a819df`, and the G1
  hands.
- Scoring: `scripts/score_anchor.py`.
  - Scorer fix at 13:05 UTC, after a KeyError and before any verdict was printed: A_D exists only on frames also lifted
    in truth, as in `summarise`.
- HF store: per-episode outputs with per-frame records, at `runs/cpu-20261205-anchor-8b0b1b1/` (store commit c083aeb8).
  Contact dumps were not written.
- Cost $0.
