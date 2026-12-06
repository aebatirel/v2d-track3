# Pre-registration: F4, three follow-ups to F3 (written 2026-12-06 11:38 UTC, CPU, $0)

- **Owner, after the F3 report (10:16 UTC):** "Yes" to the three proposed next steps:
  - H1: a pre-rollout screen predicts failures;
  - H2: a speed-limited jaw close removes the 10 ms tunnelling;
  - H3: a load-aware grasp choice for heavy pots.
- **Seen before writing:**
  - F3's 16 holds and every F3 outcome. They are development data for all three tests.
  - The October job logs' support-fill statuses for eps 2, 12, 21, 27 and 31.
  - Two smoke runs of the new close, one exact copy each:
    - **ep 22 blue cup at 70 N** (an H2 hold), with a first, damping-based implementation. It was discarded: the jaws
      went 9.7 mm past closed, so heavy implicit damping weakens the limit and contact constraints, and the cup was
      not carried.
    - **ep 39 pan, G1 at 70 N** (in no F4 set), with the final implementation. The jaws close at about 43 mm/s per
      finger and stop at the pan with about 1 mm penetration; the pan is carried. On ep 39, G3 = G2 (F_min 0); it was
      not carried.
- **Not seen:**
  - any Franka outcome on eps 2, 12, 21, 27, 31;
  - any speed-capped outcome on F3's holds beyond that one smoke copy;
  - any G3 outcome on F3's holds.
- **Code:**
  - `pipeline/franka_grasp.py`: `--close_speed` and `--g3_radius` (the G3 arm);
  - `scripts/f4_prep.sh`, `scripts/f4_run.sh`;
  - `f3_holds.py`, `f3_collect.py` and `f3_diag.py` unchanged.
  - Committed with this file.

## H2: speed-limited close (10 ms step)
- **Rule (`--close_speed 0.05`):** from g − 8, instead of the force ramp, the jaws' position target closes at
  0.05 m/s per finger until both pads touch the object. Then the scheduled squeeze applies: the ramp to F by g, then
  F to the hold end.
  - 0.05 m/s is chosen so a pad moves ≤ 0.5 mm per 10 ms step, under half the thinnest gripped part in F3 (3.9 mm). It
    was not tuned.
  - It mimics a real gripper's grasp(width, speed, force).
- **H2a (mechanism):** run the four F3 holds that tunnelled at 10 ms, with the cap at 10 ms:
  - ep 22 blue cup, R70;
  - ep 41 white pot, R70;
  - ep 0 lid, R0;
  - ep 0 white pot, R0.

  On each, the exact copy must touch the object at g + 3 with penetration (planned width − jaw opening) ≤ 3 mm.
  Falsified if any of the four:
  - penetrates > 3 mm at g + 3; or
  - has no jaw–object contact at g + 3 with the jaws below 1 mm (closed on nothing).
- **H2b (10 ms becomes trustworthy):** with the cap at 10 ms, the summed on-path copies over F3's 16 holds are each
  within ±3 of F3's 2 ms sums: R0 43 and R70 43. Falsified otherwise.
- **Descriptive:** per hold, on path and penetration at 10 ms with the cap against F3's 2 ms runs; run times.

## H3: load-aware grasp choice (2 ms step; F1's squeeze rule clip(2 × F_min, 10, 70) N)
- **Arms:**
  - **G3:** among the kept candidates with a finite load-check F_min and D ≤ 10 cm, the lowest F_min (ties: smaller
    D). 10 cm is about a hand width; not tuned.
  - **G2:** the lowest F_min anywhere (F1's arm), reported alongside.
  - **G1:** rerun in the same call as the reference arm.
- **H3a (development; the F3 pots that failed from a stable start: ep 0, ep 42, ep 43):** G2 or G3 reaches ≥ 6 / 8 on
  path on at least one of them. Falsified if none does.
- **H3b (no harm; F3's 13 holds with a G1):**
  - G3's summed on-path copies are ≥ G1's sum − 3;
  - no hold loses ≥ 3 copies against G1.
  - A missing G3 counts as 0. Falsified otherwise.
- **H3c (held out; the fresh holds below with a G1 or a G3):** G3's sum ≥ G1's sum (a missing arm counts as 0).
  Falsified if G3 < G1.

## H1: a pre-rollout screen predicts failure (fresh holds)
- **Fresh holds:** the five public episodes no Franka test has used: 2, 12, 21, 27, 31.
  - On the October recipe references (`f4_prep.sh`): the same generation as F1's ep 39 / ep 18 inputs, used as F1
    used them.
  - Hold list by F3's rule (`f3_holds.py`: rise ≥ 3 cm, an onset, a thumb + index target). An episode whose prep
    fails is reported and left out.
- **Screen (GT-free, known before the grasp acts):**
  - (i) no G1: reported separately and not part of the rates;
  - (ii) **unstable start:** in the floor-only check (no gripper), the held object drifts > 5 cm at some frame;
  - (iii) **no approach time:** g < 8.
  - Flagged = (ii) or (iii).
  - The support-fill status was considered and is not used: on F3 it flags ep 22's blue cup (BLOCKED at frame 0),
    which succeeded 8 / 8.
  - On F3, where the screen was derived, (ii) or (iii) flags ep 11 beige cup, ep 13 blue cup and ep 26 pot, and all
    three fail.
- **Outcome:** G1 at 2 ms with F1's squeeze rule. Success = on path ≥ 6 / 8.
- **H1 is falsified if either:**
  - any flagged fresh hold succeeds; or
  - the success rate of flagged holds is ≥ that of unflagged holds with a G1.
  - If no fresh hold is flagged, H1 is untested. It is reported with F3 pooled, descriptively only.
- **Power:** low. With about 5–10 fresh holds, a single flagged hold may decide. Stated in advance.

## Runs
- **H2:** F3's 16 holds, R0 and R70, `--close_speed 0.05`, 10 ms, G1 (32 runs).
- **H3:** F3's 16 holds, `--arms G1,G2,G3`, 2 ms (16 runs).
- **Fresh:** each included hold, `--arms G1,G2,G3`, 2 ms. Descriptive: the same with `--close_speed 0.05` at 10 ms.
- **All runs:** 8 copies (1 exact, 7 jittered by 5 mm / 5 mrad, seed 1), each hold alone, scored against OUR
  reference.

## Cost
- CPU here, $0. Prep about 1 h for five episodes; rollouts about 20 s (10 ms) to 1–2 min (2 ms, three arms) each.
