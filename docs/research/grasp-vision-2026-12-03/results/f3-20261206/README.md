# F3: on 16 fresh holds the squeeze rule does not matter; the failures happen before or after the squeeze (2026-12-06, CPU, $0)

- **Pre-registration:** `../../stepF3_prereg.md` (3d738ed0, 08:48 UTC), written before any rollout on these holds.
- **Owner, about 08:23 UTC:** "Sure go ahead". This answers the proposal: a squeeze rule from the settled contacts, or
  simply 70 N, tested on new holds.
- **Code:**
  - `pipeline/franka_grasp.py` with `--holds`, `scripts/f3_holds.py` and `scripts/f3_run.sh`, all at 3d738ed0.
  - Prep: `scripts/f3_prep.sh`. It was last modified at 08:27:45, before the first episode started, and is identical in
    b7d4a75c.
  - Collector: `scripts/f3_collect.py` (5f5e263c).
  - Post-hoc diagnostics: `scripts/f3_diag.py`, GT-free: our reference, the sim traces and the floor-only check.
- **Machine:** this CPU container (4 cores).
  - Prep: 08:27–10:07, two episodes at a time.
  - Rollouts: 08:48–10:09 at 10 ms, about 11–21 s each.
  - Descriptive 2 ms runs: 10:09–10:13.
- **Cost:** $0. Nothing read mocap; the scores compare against OUR reference, as in F1–F2.

## Holds (`holds.json`; inclusion rule pre-registered)
- 13 E2E episodes, 18 grasp-lock phases.
- 16 included. Excluded, because the pressure map has no thumb + index target:
  - ep 23 board 2;
  - ep 44 white pot.
- Each hold was run alone, with only its own gripper, G1 only, 8 copies.

## Verdicts (10 ms, on-path copies out of 8, summed)
| Hypothesis | Measured | Verdict |
|---|---|---|
| H-F70a: 70 N > F1's rule (13 holds with a G1) | R0 **42**, R70 **42** | **falsified** |
| H-F70b: no hold loses ≥ 3 copies at 70 N | largest loss 1 (ep 0 lid 6 → 5; ep 43 pot 1 → 0) | not falsified |
| H-RS: settled-contact selection + torsion pads > R0 | R0 **42**, RS **41** | **falsified** |

**Descriptive:**
- **Sign test, R70 against R0:** 1 hold better, 2 worse, 10 tied (p = 1.0).
- **Holds at ≥ 6 / 8:** 5 / 16 in every arm.
- **2 ms (R0 and R70 only, `table_dt2.txt`):** R0 43, R70 43. Same holds pass and fail.

## Per hold (10 ms; `table_dt10.txt`)
`D` is the distance to the human pair (cm), `F_min` comes from the load check (N), and `F` is the squeeze used (N).

| ep | object | ref rise (cm) | D | F_min | R0: F, on / lift | R70: on / lift | RS: F, on / lift |
|---|---|---|---|---|---|---|---|
| 0 | white pot | 16.9 | 1.6 | 34.9 | 70, 0 / 0 | 0 / 0 | 69, 0 / 0 |
| 0 | pot lid | 5.7 | 6.6 | 9.4 | 19, 6 / 8 | 5 / 5 | 10, 7 / 8 |
| 11 | beige cup | 20.6 | 5.8 | 5.5 | 11, 0 / 0 | 0 / 0 | 22, 0 / 0 |
| 11 | blue cup | 5.4 | 4.0 | 2.5 | 10, 4 / 5 | 6 / 7 | 10, 6 / 6 |
| 13 | blue cup | 18.2 | 6.3 | 2.9 | 10, 0 / 2 | 0 / 0 | 44, 0 / 3 |
| 22 | blue cup | 8.4 | 7.1 | 3.3 | 10, **8 / 8** | **8 / 8** | 16, **8 / 8** |
| 22 | water pitcher | 31.9 | 6.8 | 7.0 | 14, **8 / 8** | **8 / 8** | 38, 7 / 8 |
| 23 | board 1 | 13.6 | no G1 | | | | |
| 24 | board 1 | 23.1 | no G1 | | | | |
| 24 | board 2 | 26.1 | no G1 | | | | |
| 26 | white pot | 17.7 | 4.0 | 32.5 | 65, 0 / 0 | 0 / 0 | 10, 0 / 1 |
| 40 | dust pan | 26.8 | 1.7 | 6.5 | 13, 0 / 0 | 0 / **6** | 20, 0 / 1 |
| 41 | white pot | 19.5 | 8.7 | 19.0 | 38, 7 / 8 | 7 / 8 | 64, 5 / 8 |
| 42 | white pot | 17.0 | 3.2 | 15.9 | 32, 0 / 0 | 0 / 0 | 62, 0 / 0 |
| 43 | white pot | 20.4 | 2.2 | 32.2 | 64, 1 / 7 | 0 / 7 | 56, 0 / 7 |
| 45 | white pot | 27.5 | 5.7 | 8.2 | 16, **8 / 8** | **8 / 8** | 27, **8 / 8** |

## Why the 11 failing holds fail (post-hoc, GT-free; `diag_dt10.txt`, `diag_dt2.txt`)
The squeeze can only matter once the jaws hold the object. On these holds the failure mostly comes before that:

| Cause | Holds | Evidence |
|---|---|---|
| **No gripper pose possible** | ep 23 board 1, ep 24 boards 1 and 2 | 5,292–6,348 candidate poses each; every one collides at the open width or on the 10 cm approach. A board lying flat cannot be pinched without first sliding or tilting it. |
| **Our reference starts the object in a pose the sim cannot hold** | ep 11 beige cup, ep 26 white pot | Floor-only run, no gripper: the object moves 10.8 cm and 70.8 cm. `support_fill` had already flagged frame 0 as UNSTABLE (cup) and BLOCKED (pot). Both are gone before the grasp frame. |
| **No time to approach** | ep 13 blue cup | The hold starts at frame 0, so g = 2. F1's schedule approaches from g − 28 and starts the squeeze at g − 8; here the gripper jumps and closes in about one frame, and the jaws close empty. |
| **Jaws lose a heavy pot or miss a side-approached one** | ep 0 pot, ep 42 pot | ep 0: at 10 ms the jaws pass through the gripped part (see the caveat below). At 2 ms they hold the pot at 70 N (the rule's cap, F_min 34.9) from g to g + 15, then lose it by mid-hold without lifting it. ep 42: the approach is sideways (approach_up +0.05); the pot is 1–2 cm off the reference at g, and the jaws close empty at both steps. |
| **Held, then lost or carried off the path** | ep 40 pan, ep 43 pot | ep 40: at 13 N the pan slips out by g + 15. At 70 N it is held to g + 15 and lifts in 6 / 8 copies, but leaves the path (hold-median ADD > 5 cm) and drops by mid-hold. ep 43: lifts 7 / 8 but off the path in every arm. |
| **Partial** | ep 11 blue cup (4–6 / 8) | The reference itself contains our track's false 5 cm lift of this cup (N2b/N2c). The gripper is asked to follow it. |

- On the 8 holds where the jaws touch the object at g + 3 (R0), the totals are still R0 42, R70 42, RS 41. So even
  where the squeeze could act, a stronger or settled-contact squeeze does not help on average.
- The ep 40 pan is the only fresh hold where 70 N changes the outcome (lift 0 → 6), and it still does not follow the
  path.

### A simulator caveat found here: at the 10 ms step the closing jaws can pass through thin parts
| Hold | Squeeze (N) | Width (mm) | Penetration at g + 3, 10 ms (mm) | Penetration at g + 3, 2 ms (mm) |
|---|---|---|---|---|
| ep 22 blue cup, R70 | 70 | 7.7 | **9.1** | −3.1 |
| ep 41 pot, R70 | 70 | 12.9 | **14.3** | 0.3 |
| ep 0 lid, R0 | 19 | 15.9 | **17.1** | 0.6 |
| ep 0 pot, R0 (closes from 38 mm to −2 mm in two frames) | 70 | 28.4 | (lost contact) | 1.2 |

- **Likely cause:** the fingers weigh 15 g each. At 10 ms they close in one or two frames (50 ms), and the discrete
  collision check lets the pads tunnel through thin hull pieces. At 2 ms penetration stays ≤ 1.3 mm on every hold.
- **Effect on F3:** small, because the 2 ms totals match (43 / 43). It does mean single 10 ms rollouts of fast-closing
  jaws on thin parts are not trustworthy.
- **F2 check:** the ep 39 pan probe at 57 N shows 0.7 mm penetration, with contacts held to the hold end. F2's
  conclusion ("the squeeze carries the ep 39 pan") does not rest on this artifact.

## What this means
- **F1–F2's lesson does not transfer.** "Squeeze harder" fixed the ep 39 pan, but on 16 holds it never saw, the squeeze
  is not what limits the Franka. 70 N, F1's rule and the settled-contact rule give the same 5 / 16 holds at ≥ 6 / 8.
- **Where pressure goes, for this embodiment, is decided by three things:**
  1. **Can a two-jaw gripper reach the part at all?** Flat boards: no.
  2. **Is the object where the reference says, when the jaws close?** Unstable starts, a hold beginning at frame 0,
     and sideways approaches all fail here.
  3. **Can a two-point grip carry the load?** Heavy pots at the 35 N load-check limit fail; the pots gripped on a
     13 mm part at 8–19 N load succeed (ep 41, 45).
- **Proposed next steps** (hypotheses, not run; each would need its own pre-registration):
  - **[H1] Use the existing flags.** `support_fill`'s UNSTABLE / BLOCKED flag and "hold starts before frame 8" predict
    3 of the 11 failures before any rollout.
    - Experiment: count, over all public holds, how often a flagged hold reaches ≥ 6 / 8 versus an unflagged one.
    - Falsified if flagged and unflagged holds succeed at the same rate.
  - **[H2] Cap the jaw closing speed.** Position-servo to the planned width plus 2 mm, then apply force. This removes
    the 10 ms tunnelling.
    - Experiment: rerun the 4 holds above at 10 ms.
    - Falsified if any of them still penetrates > 3 mm at g + 3.
  - **[H3] Heavy pots need a load-aware grasp choice.** Prefer the candidate with the lowest F_min within a larger
    radius of the human pair, as F2's G2 did for the ep 18 pan.
    - Experiment: on the 3 failing pots with a stable start (ep 0, 42, 43), test whether G2 or a radius-limited minimum-F_min
      candidate reaches ≥ 6 / 8.
    - Falsified if none does.
  - **Boards** need a non-prehensile step or another embodiment. Out of scope for a parallel gripper.

## Files
- `holds.json`: the 18 phases with rise, onset, g, pressure-map labels and inclusion (label names only).
- `table_dt10.txt`, `table_dt10.json`: the collector's table, verdicts and descriptive statistics.
- `table_dt2.txt`: the 2 ms R0 / R70 table.
- `scores_dt10.json`, `scores_dt2.json`: every run's scores (selection statistics, per-copy results).
- `diag_dt10.*`, `diag_dt2.*`: the post-hoc diagnostics above.
- `logs/`: every run's log, plus `queue.log`.
- `prep.log`: prep per episode.
- `runner/`: the scratchpad runner scripts (`runq.sh`, `doep.sh`, `auto.sh`, `mkjobs.py`) exactly as run.
- Not committed (MANO-derived or large): pressure-map dumps and targets, `selection.json` grasp poses, scene exports,
  traces. These live in the scratchpad (`$G/f3`) and are regenerable with `f3_prep.sh` and `f3_run.sh`.
