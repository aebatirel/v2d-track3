# F4: three follow-ups to F3 (2026-12-06, CPU, $0) — DRAFT, fresh-episode part pending

- **Pre-registration:** `../../stepF4_prereg.md` (c8804fc4, 11:38 UTC), written before any rollout counted here.
- **Owner, after the F3 report:** "Yes" to:
  - H1: a pre-rollout screen;
  - H2: a speed-limited jaw close;
  - H3: a load-aware grasp choice.
- **Code:**
  - `pipeline/franka_grasp.py` with `--close_speed` and `--g3_radius`;
  - `scripts/f4_prep.sh`, `scripts/f4_run.sh` (c8804fc4);
  - collector `scripts/f4_collect.py` (12055b00).
- **Machine:** this CPU container (4 cores). Cost $0. Nothing reads mocap; every score compares against OUR reference.

## H2: speed-limited close at the 10 ms step — **falsified**
Rule: from g − 8 the jaws' position target closes at 0.05 m/s per finger until both pads touch, then F1's squeeze.

**H2a: the four holds that tunnelled in F3 (exact copy, g + 3):**

| Hold | Arm | Planned width (mm) | F3 10 ms pen. (mm) | Capped 10 ms pen. (mm) | Contacts at g + 3 | On path (capped 10 ms / F3 2 ms) |
|---|---|---|---|---|---|---|
| ep 22 blue cup | R70 | 7.7 | 9.1 | −0.9 | 11 | 8 / 8 |
| ep 41 white pot | R70 | 12.9 | 14.3 | 0.3 | 8 | 8 / 8 |
| ep 0 pot lid | R0 | 15.9 | 17.1 | **19.0** | 20 | 5 / 7 |
| ep 0 white pot | R0 | 28.4 | lost contact | 1.2 | 5 | 0 / 0 |

- Three of the four are fixed. The ep 0 lid is not, so H2a is falsified.
- **What happens on the lid (post-hoc, exact-copy trace):**
  - The pads touch the lid from g − 5 at a 22 mm jaw opening (planned width 15.9 mm), so the cap hands over to the
    force squeeze there.
  - The jaws hold at 22 mm to g. Between g and g + 1 they go from 20.6 mm to −9.7 mm, through the lid, in one frame.
  - **Hypothesis (not tested):** the first touch is on an edge, and a slip releases the full squeeze with no speed
    limit. A cap that stays active during the squeeze would test this. Falsified if the lid still penetrates > 3 mm.

**H2b: totals over F3's 16 holds** (on-path copies out of 8, summed):

| Arm | Capped 10 ms | F3 2 ms | Difference |
|---|---|---|---|
| R0 | 39 | 43 | **−4** (allowed ±3) |
| R70 | 43 | 43 | 0 |

- R0 differences by hold: ep 0 lid 5 against 7, ep 43 pot 0 against 2, ep 45 pot 7 against 8, ep 22 pitcher 8 against 7.
- H2b is falsified. Single 10 ms rollouts still need a 2 ms check.
- **Run times:** 10 ms runs take 10.4 s on average (max 19 s). 2 ms runs with three arms take 55 s (max 117 s).

## H3: load-aware grasp choice (2 ms; F1's squeeze rule)
G3 is the lowest load-check F_min among candidates within 10 cm of the human pair. G2 is the lowest F_min anywhere.

**H3a: the three F3 pots that failed from a stable start — not falsified:**

| Pot | G1: D, F_min, on path | G2: D, F_min, on path | G3: D, F_min, on path |
|---|---|---|---|
| ep 0 | 1.6 cm, 34.9 N, 0 / 8 | 18.5 cm, 0 N, 4 / 8 (*) | 6.3 cm, 13.5 N, 0 / 8 |
| ep 42 | 3.2 cm, 15.9 N, 0 / 8 | 22.1 cm, 0 N, **8 / 8** | 4.1 cm, 14.7 N, 0 / 8 |
| ep 43 | 2.2 cm, 32.2 N, 2 / 8 | 10.0 cm, 14.0 N, 0 / 8 | 3.2 cm, 26.8 N, **6 / 8** |

- (*) The ep 0 G2 pose overlaps the lid by 25.4 mm (`pen_other_mm`). The selection does not reject candidates that
  intersect another object, so this score is not trustworthy.
- **ep 42, G2:** an 11.3 mm part approached from above (approach_up 0.98), 22 cm from the human pair, with F_min 0. The same
  part is G2 on the ep 0, 41 and 45 pots, so it is very likely the pot's handle. G1 approaches sideways (approach_up 0.05)
  and closes on nothing.
- **ep 43, G3:** a candidate 1 cm from G1, with a lower F_min (26.8 against 32.2 N) and a more vertical approach (0.91
  against 0.77). These two changes cannot be separated, so "load-aware" is not shown to be the reason.

**H3b: no harm on F3's 13 holds with a G1 — falsified:**
- Totals: G1 43, G3 43, G2 39.
- The ep 11 blue cup goes from 3 to 0 (G3 has F_min 0.16 against 2.55 N; both grip the 65–70 mm body).
- Other changes: ep 0 lid 7 → 6, ep 41 pot 8 → 6, ep 45 pot 8 → 7, ep 22 pitcher 7 → 8, ep 26 pot 0 → 2,
  ep 43 pot 2 → 6.
- **G2 against G1 per hold:**
  - G2 wins on ep 0 pot (4, see the caveat), ep 11 blue cup (7), ep 13 blue cup (3), ep 26 pot (2) and ep 42 pot (8);
  - G2 loses on ep 0 lid (0), ep 22 cup (1), ep 22 pitcher (0), ep 43 pot (0), and by one copy on the ep 41 and
    ep 45 pots (7).

<!-- FRESH -->
