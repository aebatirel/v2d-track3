# F5: none of the three fixes works; pots fail on the handle, and the body is out of reach under a lid (2026-12-06, CPU, $0)

- **Pre-registration:** `../../stepF5_prereg.md` (763c87e9, 12:38 UTC), written before any F5 rollout.
- **Owner, after the F4 report:** "go ahead with all" (H5, H6, H2').
- **Code:**
  - `pipeline/franka_grasp.py` at 763c87e9 (`--grasp_speed`, arm G4, holds without a human pair);
  - runner `scripts/f4_run.sh` (unchanged);
  - collector `scripts/f5_collect.py`.
  - Post-hoc: `scripts/f5_twist.py` (twist, push and grip drift) and `scripts/f4_where.py` (grip part). Both
    GT-free.
- **Runs:** 117, all exit 0, CPU here, three at a time, 12:39–12:58. Cost $0. Every score compares against OUR
  reference; nothing reads mocap.

## Verdicts
| Test | Measured | Verdict |
|---|---|---|
| H2'a: gated squeeze, 4 tunnelled holds ≤ 3 mm at g + 3 (10 ms) | ep 22 cup −0.9, ep 41 pot 0.3, ep 0 pot 1.2, **ep 0 lid 5.5 mm** | **falsified** |
| H2'b: gated squeeze, 10 ms within ±3 of 2 ms (F3's 16 holds) | R0 **36** vs 42; R70 **41** vs 45 | **falsified** |
| H5a: G4 ≥ 6 / 8 on ≥ 5 of 9 pots | **4** (ep 41, 42, 45, 27, all known in advance from G2) | **falsified** |
| H5b: G4 ≥ 6 / 8 on a lid-on pot (ep 0, ep 2) | 3 and 0 | **falsified** |
| H5c: G4 no harm where G1 succeeds (6 holds) | ep 0 lid 7 → 0, ep 22 cup 8 → 1, ep 22 pitcher 7 → 0 | **falsified** (expected in advance) |
| H6: torsional pads, ≥ 6 / 8 on a handle pot (6) | 0, 0, 0, 2, 0, 0, the same as without torsion | **falsified** |

## H2': the step size, not the closing speed, makes 10 ms unreliable
- **Rule:** squeeze only while both pads touch the object, checked at every 2 or 10 ms physics step; otherwise close at
  0.05 m/s.
- **The ep 0 lid still tunnels at 10 ms.** The pads touch from g − 6 at 22–23 mm. From g − 1 to g they go from 21.2
  to 4.4 mm while both still touch parts of the lid, and reach −12.8 mm at g + 4. At 2 ms the same 19 N stays
  ≤ 0.6 mm.
  - **Reading (hypothesis):** at 10 ms, a sustained squeeze pushes the pads through the lid's thin part while they
    touch it. No closing logic prevents that.
- **Totals (on-path copies summed):**

| | Gated 10 ms | Gated 2 ms | Plain 2 ms (F3 / F4) |
|---|---|---|---|
| F3's 16 holds, R0 | 36 | 42 | 43 |
| F3's 16 holds, R70 | 41 | 45 | 43 |
| F4's 5 fresh holds, R0 | 15 | 9 | 9 |

- **10 ms against 2 ms with the same law:** on 37 hold-arms, 4 differ by ≥ 2 copies and 3 flip the ≥ 6 / 8 verdict.
  - The ep 2 lid scores 6 against 2, and the ep 12 cup 2 against 0, so 10 ms can also over-report.
- **The gated law itself at 2 ms:** 0 of 37 verdicts flip against the plain squeeze (R0 −1, R70 +2 copies). It is
  harmless, and it is how a real gripper's `grasp(width, speed, force)` behaves.
- **Use 2 ms for every rollout that decides anything.** 10 ms is fine only for smoke tests.

## H5 and H6: on the pot, the grip part decides; load and torsion do not rescue a handle grip
**G4 on the pots** (where it grips: `where_pots_G4.txt`):

| Pot | Lid on | G4 grips | F_min (N) | G4 on path | G1 on path (part) |
|---|---|---|---|---|---|
| ep 0 | yes | handle root (0.8 cm out) | 8.3 | 3 | 0 (handle) |
| ep 2 | yes | handle root (0.8 cm out) | 8.3 | 0 | 0 (handle) |
| ep 26 | no (unstable start) | handle (= G1) | 32.5 | 0 | 0 (handle) |
| ep 43 | no | handle (14 cm out, = G2) | 14.0 | 0 | 2 (handle) |
| ep 41 | no | body (= G2) | 0 | 7 | 8 (body) |
| ep 42 | no | body (= G2) | 0 | 8 | 0 (handle) |
| ep 45 | no | body (= G2) | 0 | 7 | 8 (body) |
| ep 27 | no | body (= G2) | 0 | 8 | 0 (handle) |
| ep 44 (never run before) | no | body, from above (= G2) | 0 | 2 (lift 7) | no human pair |

- **Pooled over F4 and F5 (descriptive), counting arm-holds at ≥ 6 / 8:**
  - body grips with no overlap: **8 of 9** (ep 44 is the miss);
  - handle grips: **1 of 16**, regardless of F_min (8–35 N) or distance from the body (0.8–14 cm), and 0 of 6 more with
    torsional pads.
- **With the lid on (eps 0, 2)** every body grip overlaps the lid, so the overlap-free choice falls back to the handle
  and fails.
  - The 8 cm jaw cannot span the 19 cm body from the side. The only body grip, a pinch on the rim, sits under the lid.
  - So these two holds have no good two-jaw grip in this candidate set without moving the lid first.
- **Lowest F_min is not "best" off the pot:** on the ep 0 lid, ep 22 cup and ep 22 pitcher, the F_min-0 choice loses
  6–7 copies against G1.
- **H6:** torsional pads (condim 4, 0.005 m) leave the selection identical on all 21 holds. Totals: 50 with torsion,
  52 without.

### How the handle grips fail (`twist_pots.txt`; exact copy, against our reference)
| Mode | Holds | Evidence |
|---|---|---|
| **Twisted out while held** | ep 0 G1 (70 N), ep 0 G4 (17 N), ep 43 G1 (later in the hold) | Contacts kept and the grip point within 1.5 cm, but the pot turns about the jaw axis: 33–35° by g + 20 on ep 0, −71° by mid-hold on ep 43. |
| **Pushed before the jaws close** | ep 2 G1, ep 27 G1, ep 42 G1 | At g − 28 the pot is where our reference puts it (0.0–1.1 cm). By g − 8 one finger touches and the pot is 1.7–3.5 cm off and turned 4–12°. The jaws then close on nothing (ep 2, ep 42) or lose it by g + 20 (ep 27). |
| Body grips (contrast) | ep 41 G1, ep 45 G1, ep 42 G2, ep 27 G2 | ≤ 0.6 cm off at g − 8; twist under 16° through mid-hold. |

- The "pushed" mode points at a gap in selection. Candidates are checked for collisions only at the grasp pose and
  10 cm back, not along the path between them, and the open jaws can strike the handle on the way in. This is a
  hypothesis.

## What this means for "where to put pressure, for any embodiment"
- **The pressure map tells us which object part carries the load.** For a human that part is the pot's handle, held
  in a wrapping grip that resists the twist.
- **A two-jaw gripper must translate that, not copy it.** On a long-handled pot the same part fails, through twist
  or a push on approach. The body works whenever two pads can reach it.
- **The translation step needs object-part awareness** (body against handle), a collision check along the approach,
  and a fallback when the body is covered (lid on: no good grip without first removing the lid). Load alone (F_min)
  does not capture it.
- **Simulator:** use 2 ms. 10 ms errors in both directions on thin parts, whatever the closing logic.

## Proposed next steps (hypotheses, not run)
- **[H7] Check collisions along the approach path.** Reject candidates whose open jaws touch the object along the
  10 cm approach, checked every 5 mm.
  - Experiment: G1 with the check on ep 2, 27 and 42.
  - Falsified if the pot is still > 1 cm off at g − 8 on two of them.
- **[H8] Body first.** A part label from the hull profile (thin slices = handle). Use G1 if it is on the body;
  otherwise the lowest-F_min body grip with no overlap; otherwise G1.
  - On the 9 pots this reproduces the known body successes, so it cannot be tested without new data.
- **Data:** every public episode has now been used. A real held-out test of H7 / H8 needs new recordings, or the
  owner's decision to use eval episodes for GT-free Franka checks. The standing rule currently forbids that, so it
  was not done.

## Files
- `collect_all.json`, `collect_all.txt`: verdicts and per-hold rows (H2', H5, H6).
- `scores.json`: all 117 runs' scores (scalars), keyed `<prep dir>_<tag>_ep<N>_h<phase>`.
- `twist_pots.txt`: how the pot grips fail.
- `where_pots_G4.txt`: grip part per pot and arm, including G4.
- `logs/`: every run's log and `queue.log`.
- `smoke/`: the three smoke logs on the ep 39 dust pan (discarded law, final law, no-human-pair selection).
- `runner/`: `jobs.txt` and `runq5.sh` as run.
- **Not committed** (MANO-derived or large): `selection.json` grasp poses, traces, pressure-map targets. These are in
  the scratchpad (`$G/f3/runs4`, `$G/f4/runs4`).
