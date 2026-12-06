# F6a: body-first grips win on the pots; fixing the approach push does not rescue handle grips (2026-12-06, CPU, $0)

- **Pre-registration:** `../../stepF6_prereg.md` (e5bf8bff, 13:15 UTC); amendment 1 (5885f3ea, 13:20) after H7a.
- **Owner:** "go ahead with all" after F5.
- **Code:** `pipeline/franka_grasp.py` with:
  - `--path_check` (H7);
  - arm `G5` and `thin_part` (H8);
  - `--reanchor` (H7'). All are off by default.
  - Runner `scripts/f4_run.sh` (unchanged); collector `scripts/f6_collect.py`.
  - Diagnostics: `scripts/f6_label_check.py`, `scripts/f6_diag_approach.py`, `scripts/f5_twist.py`.
- **Runs:** 108, all exit 0, on CPU here, three at a time:
  - 65 in 13:15–13:29;
  - 43 in 13:30–13:38. The chained start of the second batch waited on the wrong text and never fired; it was
    started by hand at 13:30.
- **Cost:** $0.
- **GT-free:** every score compares against OUR reference; nothing reads mocap.
- **Data:** development holds only. They are F3 / F4's 21 included holds plus the ep 44 pot, all seen before.

## Verdicts
| Test | Measured | Verdict |
|---|---|---|
| Label check (before any G5 rollout): generic thin-part label = `f4_where.py`'s pot label | 58 / 58 agree | pass |
| H7a: path check, the 3 pushed pots ≤ 1 cm off at g − 8 | G1 unchanged on all 3; still 1.4 cm / 12.7°, 0.5 cm / 4.3°, 0.2 cm / 1.9° of motion with a finger touching | **falsified** |
| H7b: path check, no harm on the 6 holds where G1 succeeds | 7 / 8 / 7 / 8 / 8 / 7, identical | not falsified |
| H7'a: re-anchor, no contact before the close and ≤ 0.5 cm, ≤ 3° of motion (≥ 2 of 3) | 3 of 3: no contact; 0.0–0.04 cm, 0.0–0.3° | **not falsified** |
| H7'b: re-anchor, no harm on the same 6 | 7 / 7 / 7 / 7 / 8 / 6: losses of 0–1 | not falsified |
| H8a: G5, no harm on the same 6 | G5 = G1 on all 6 | not falsified |
| H8b: G5 ≥ 6 / 8 on ≥ 5 of the 7 lid-off pots | 4: ep 41 8, 42 8, 45 8, 27 8; ep 26 0, 43 2, 44 2 | **falsified** |

## Totals (on-path copies summed over the 21 holds)
| G1 | G1 + path check | G1 + re-anchor | **G5** | G5 + path check | G5 + re-anchor |
|---|---|---|---|---|---|
| 52 | 52 | 46 | **71** | 71 | 58 |

## What happened
- **Body-first (G5) is the only change that helps.**
  - It differs from G1 on 3 holds: ep 42 pot 0 → 8, ep 27 pot 0 → 8, ep 40 dust pan 0 → 3. Each is a body grip
    instead of a handle grip.
  - G5 = G1 everywhere else. It never hurt.
  - Where G5 fails, no body grip is available:
    - ep 26 and ep 43: every kept candidate is on the handle (18 / 18 and 23 / 23). The body grips are rejected by
      the penetration checks, so the pot's body is blocked where it stands.
    - ep 0 and ep 2: the lid is on, so every body grip overlaps it and G5 falls back to the handle.
    - ep 44: a body grip from above lifts 7 / 8 but stays on path only 2 / 8 (as in F5).
- **The path check (H7) changes almost nothing.**
  - It removes 0–58 candidates per hold, but G1 only once (ep 11 beige cup, 0 → 0). The straight approach is
    already clear of the object at its reference pose.
- **Why the pots were pushed** (amendment 1, `approach_pots.txt`):
  - The simulated pot settles 0.8–0.9 cm and about 4° from our reference before the approach (ep 2).
  - At the handle, that exceeds the 5 mm finger clearance, so one finger touches at g − 13 / g − 9 with the jaws
    still open.
- **Look, then move (H7') removes the push:**
  - no contact before the close on all three pots;
  - ep 27's handle grip now lifts 8 / 8 (was 1 / 8);
  - ep 2's handle grip now holds the pot with a 1.2 cm median path error (was: closed on nothing).
- **But handle grips still fail:**
  - ep 27: twists out (−45° mid-hold), 2 / 8 on path.
  - ep 2: sags; it rises 3.5 cm against our reference's 10.6, so the lift test fails on all copies.
  - ep 42: the round handle is squeezed out of the jaws, which close on nothing.
  - Summed outcomes are slightly worse with re-anchoring (G1 52 → 46, G5 71 → 58). One reading [hypothesis]: the
    frozen correction also rotates the rest of the hold path by the settling angle.
- **Reading:**
  - The push was real but not decisive.
  - A two-jaw grip on a long handle fails for this gripper in three ways: twist about the jaw axis, sag, and
    squeeze-out.
  - It succeeds on the pot body whenever the body can be reached.
  - So "where to press" for this embodiment is a rule about the part, not about the approach.

## F6b configuration (frozen in `stepF6b_prereg.md` before any eval rollout)
- **Arm:** G5, the best development total (71). Its "no harm" check passed.
- **Approach:** no path check (identical results) and no re-anchoring (lower totals).
- **Comparators:** G2 and G4.

## Files
- `collect_all.json`, `collect_all.txt`: verdicts and per-hold rows.
- `scores.json`: all 108 runs' scores (scalars), keyed `<prep dir>_<tag>_ep<N>_h<phase>`.
- `label_check.txt`: the generic thin-part label against `f4_where.py`'s.
- `approach_pots.txt`: frame by frame from g − 40 to g on the three pushed pots, with and without re-anchoring.
- `twist_pots.txt`: twist and grip drift on those pots for G1 + path check, G1 + re-anchor, and G5.
- `logs/`: every run's log and `queue.log`.
- `runner/`: `jobs.txt`, `jobs2.txt`, `runq6.sh`, `chain2.sh` as run.
- **Not committed** (MANO-derived or large): `selection.json` grasp poses and traces, in the scratchpad (`$G/f3/runs4`,
  `$G/f4/runs4`).
