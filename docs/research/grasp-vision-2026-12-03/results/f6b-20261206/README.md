# F6b: on six new pots, the body-first rule succeeds once in five; the pot is lifted, then swings out of a light rim pinch (2026-12-06, CPU, $0)

- **Pre-registration:** `../../stepF6b_prereg.md`, frozen at 13:48 UTC (8cc7a0f7) before any eval rollout.
  - Collector `scripts/f6b_collect.py` (0d6aec45), committed before any result was read.
- **Data:** held out. The six eval episodes with a pot (1, 3, 5, 6, 8, 28); 11 included holds, 6 of them pot holds.
  - They were used once, GT-free: eval episodes have no ground truth we may read, and none was read.
  - Nothing is tuned on these results.
- **Inputs:** the October pack's support-filled references, prepared with the F3 / F4 chain (`scripts/f6e_prep.sh`,
  13:19–13:48).
  - The first attempt failed at URDF load (wrong link path) and produced nothing; its log is `prep/prep_attempt1_failed.log`.
  - Grasp-lock zero-replay sim_vs_ref per episode: 0.19, 0.63, 0.50, 0.52, 0.40, 0.51.
- **Runs:** 11 (one per hold, arms G2, G4, G5, 2 ms, 8 copies), all exit 0, 13:48–13:54. CPU here, $0.
- **No pressure map** on the eval videos, so there is no human pair, no G1, and G5 is the body-first lowest-F_min
  candidate. The GPU tier that would add G1 has not run; it waits for the owner's go-ahead on its cost (about $1).

## Verdicts
| Test | Measured | Verdict |
|---|---|---|
| E1: G5 on the body reaches ≥ 6 / 8 on at least half of the pot holds where it is on the body | 1 of 5 (ep 3 6; ep 5 0; ep 6 2; ep 8 1; ep 28 0) | **falsified** |
| E2: a body G5 beats a handle G2 / G4 by ≥ 3 on the same pot | no such pair: G2 = G4 = G5 on the body on all 5 | untestable |
| E3: a pot whose G5 falls back to a thin part stays < 6 / 8 | ep 1 (lid on): 0 / 8 | not falsified |

## All holds (on-path / 8; lift / 8 in brackets; the same grip for all three arms unless noted)
| Eval ep | Hold | Object | G2 | G4 | G5 | Note |
|---|---|---|---|---|---|---|
| 1 | 0 | white_pot | 0 (3) | 0 (0) | 0 (0) | Lid on. G2 is on the body but overlaps the lid by 8.8 mm. G4 = G5 is on the handle; one finger touches at g − 8 and the pot turns 16°. |
| 1 | 1 | white_pot_lid | 0 (4) | 0 (4) | 0 (4) | |
| 3 | 0 | white_pot | **6** (7) | **6** (7) | **6** (7) | Rim pinch |
| 3 | 1 | wooden_spoon | 0 (5) | 0 (5) | 0 (5) | |
| 5 | 0 | white_pot | 0 (4) | 0 (4) | 0 (4) | Rim pinch |
| 5 | 1 | wooden_spoon | 0 (5) | 0 (5) | 0 (5) | Every candidate is on a thin part (the handle) |
| 6 | 0 | white_pot | 2 (7) | 2 (7) | 2 (7) | Rim pinch |
| 6 | 1 | wooden_spoon | 0 (6) | 0 (6) | 0 (6) | All thin |
| 8 | 0 | beige_cup | 0 (4) | 0 (4) | 0 (4) | g = 0: no approach time |
| 8 | 1 | white_pot | 1 (6) | 1 (6) | 1 (6) | Rim pinch |
| 28 | 0 | white_pot | 0 (5) | 0 (5) | 0 (5) | Rim pinch |

Pot totals: G2 9, G4 9, G5 9 of 48.

## How the body grips fail (`twist_pots.txt`; exact copy, against OUR reference; post-hoc)
- **Every rim pinch has a load-check F_min of 0 N,** so the squeeze is the 10 N floor of the rule clip(2·F_min, 10, 70).
- **The grip point stays put** (within 1.2 cm through g + 5 on all five), **but the pot swings about the pinch:**
  - rotation about axes across the jaw axis reaches 15–56° by g + 20 (ep 3 25°, ep 5 23°, ep 6 15°, ep 8 27°,
    ep 28 56°);
  - then the pot drops (contacts 0, jaws shut) before the hold ends on ep 5, 6, 8 and 28 (by g + 20 on ep 28,
    g + 43 on ep 8).
  - ep 3 keeps it (6 / 8) despite a 25–33° swing.
- **Why F_min = 0 [hypothesis]:** the closed-jaw contact points on the curved rim make the LP read the lip as resting
  on the pads, so no squeeze appears to be needed.
  - In the simulation, the pot's weight acts about 9–10 cm from the pinch (the body radius; an estimate). Only the pad patch resists that torque, and
    it needs squeeze.
  - The same 10 N rim pinches carried the development pots (ep 42, 27: 8 / 8). The eval motions evidently load the
    pinch more.
  - Falsifying experiment: on development holds only, recompute F_min with one soft contact per pad (torsion limited
    by the pad patch) and check whether rim pinches then demand ≥ 20 N.
- **Lifts are common** (4–7 of 8 on the rim pinches); following the path is not.
- **The spoons are gripped by the handle** (eps 5 and 6: every candidate is thin) and lift 5–6 of 8, but none follows
  the path.

## What this changes
- F6a's development result (body grips 8 of 9 when reachable) **does not transfer**: 1 of 5 on new pots.
  - Choosing the part (body over handle) is necessary on this pot, but not sufficient.
  - The squeeze is the next weak link. For a light pinch on a heavy, wide object, the load check underestimates the
    force needed to stop it swinging.
- **This was the held-out test for the CPU-tier rule.** These six pots are now seen for G2 / G4 / G5. Any fix
  developed next (for example the soft-contact F_min above) has to be developed on development holds, and needs new
  held-out data to be tested.
  - G1 on the eval episodes (GPU tier) has not been run, so it remains untouched.

## Files
- `collect.json`, `collect.txt`: verdicts and per-hold rows.
- `scores.json`: the 11 runs' scores (scalars).
- `twist_pots.txt`: twist, swing and grip drift on the six pot holds (G5, exact copy).
- `holds.json`: the eval hold list (g, rise, windows; GT-free).
- `logs/`: run logs and `queue.log`.
- `prep/`: prep logs, support-fill records, grasp-lock run logs, scene export logs, and the failed first attempt.
- `runner/`: `jobs.txt`, `runq6e.sh`, `prep_all.sh`, `dl.py` (store download; the proxy injects the key).

## Note added 2026-12-06 18:03 UTC (after F6c; the results above are unchanged)
- F6c re-ran these six pots with a human pair from the eval pressure maps. The arms then break ties among the many
  zero-F_min rim pinches by distance to that pair. They pick an 11.3 mm pinch instead of this run's 15.7 mm one, and
  with the same 10 N squeeze G5 holds 38 of 48 copies (here 9 of 48).
- So the reading above ("the squeeze is the next weak link") is incomplete: among candidates the load check cannot tell
  apart, the rim location mattered at least as much, and the tie-break here was candidate order. See
  `../f6c-20261206/README.md`.
