# N1g: held-out GT-free check of hand-triggered recovery on the 20 eval episodes (2026-12-05, $0.95)

- **Pre-registration:** `../../stepN1g_prereg.md` (about 18:38 UTC, before N1f's results and before any N1g run).
- **Scorer:** `../../scripts/score_n1g.py` (GT-free: perc2 outputs, logs and video_fit only).
- **Configuration**, by the pre-registered N1f rule: `HAND_GUARD`, `HAND_RECOVER=1`, `REC_CONTINUE=1`, `REC_BACK=6`,
  `FP_SEED=0`, `KF_MIN=120`, library_v2, `SPLIT=eval`.
- **Rule:** nothing is tuned on these results.

## Verdicts
| Hypothesis | Measured | Verdict |
|---|---|---|
| VO precondition | all 20 episodes within 1e-4 of the 24 Oct eval run (max 6e-8) | 20 valid, 0 excluded |
| H-gen1 (trigger fires on ≤ 2 of 20) | fired on **2**: ep 32 and ep 33, both the wooden spoon | not falsified (at the limit) |
| H-gen2 (no harm where recovery acts) | one event acted (ep 33). Spoon video_fit over the 155 changed frames: **0.654 vs base 0.674**. Whole episode: 0.646 vs 0.661 (−0.015, inside the 0.02 margin). | **falsified** (changed-frame median lower) |

## The two events
- **Ep 32** (left hand, frame 94; recovery window 87–124):
  - The recovery accepted no frames (241 registrations, 434 s), so the track is unchanged.
  - Frames (`ep32_strip.jpg`, camera c): the right hand holds the spoon by the handle throughout and scoops in the cup
    the left hand holds.
  - At frame 94 the spoon's bowl comes out of that cup. The trigger had assigned the spoon to the left hand while its
    bowl sat in the cup next to that hand.
  - So this is a false trigger from the hand assignment. Nothing was released and the track did not fail.
- **Ep 33** (right hand, frame 186; recovery window 178–225):
  - 23 frames accepted (178–219) and 19 interpolated; then the continuation ran over frames 219–347 (128 frames).
  - Frames (`ep33_strip.jpg`): the right hand holds the spoon throughout. It raises the spoon at 183–186, then brings it
    to the cup.
  - The base track fails there: spoon video_fit drops from 0.83 at frame 178 to 0.52 at 183 and **0.07 at 186**, and
    stays at 0.34–0.47 until about frame 215.
  - So the trigger caught a real tracking failure (the track left the hand that still held the spoon), not a release.

## Where the ep 33 harm comes from (descriptive, post-hoc split of the same per-frame scores)
| Frames | n | Recovered median | Base median | Recovered better / worse |
|---|---|---|---|---|
| before the event, 0–177 | 178 | 0.653 | 0.653 | identical |
| recovery window, 178–219 | 42 | **0.651** | 0.463 | 39 / 3 |
| continuation, 220–347 | 113 | 0.661 | **0.717** | 58 / 55 |

- **The recovery window helps:** it improves 39 of 42 frames.
- **The continuation (`REC_CONTINUE`) costs more than that gains.** It carries the recovered pose forward with the
  hand. On some frames it fails badly: frame 225 0.05, frame 240 0.0005, frame 260 0.02, frame 340 0.10, against base
  0.30 / 0.63 / 0.40 / 0.87.
- `REC_CONTINUE` was adopted from public ep 23 alone (N1f H-cont2 / H-cont4). This is its first held-out use, and it
  fails here.
- **One event is little evidence either way.** By the rule, `REC_CONTINUE` is **not** switched off on these results.
  - [H] The continuation should end where the object's own registration agrees with the video again.
  - Falsify on public data first: on ep 23, a continuation that stops at the first frame where FoundationPose's own
    track scores within 0.05 of the continued pose's video_fit. It should not lose the N1f post-release gain
    (46 → 2.8 mm).
  - Then a fresh held-out check.

## Run record
- **Box:** 64286443 (RTX PRO 6000 Max-Q, Virginia, $1.377/h), run `20261205-n1g2-5424f5f`.
  - Code fd1cfc3, the same code as 5424f5f.
  - Job `ops/jobs/n1g_eval.sh`, from 19:33 to 20:14 UTC (40 min); the box destroyed itself.
- **First attempt:** box 64286055 failed the host check ($0.02).
- **Cost:** about $0.95. Credit was 9.407 at 19:28 and 7.992 at 20:15; that includes the N2b box's first ~23 min,
  about $0.52.
- **Per episode:** perc2 46–114 s with no event. Eps 32 / 33 took 538 / 546 s (recovery about 450 s each), plus the
  ep 33 base run and video_fit.
- **Outputs:** `job.log`, `score_n1g.json`, `ep32_track_guard.json`, `ep33_track_guard.json`, and the frame strips
  (eval camera c, from the public challenge dataset). The full run is in the store under
  `runs/20261205-n1g2-5424f5f/`.
