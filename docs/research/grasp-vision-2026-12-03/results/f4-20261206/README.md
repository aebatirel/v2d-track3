# F4: a speed cap does not make 10 ms trustworthy; grip the pot's body, not its handle (2026-12-06, CPU, $0)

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
  - Rollouts on F3's holds: 11:39–11:50.
  - Fresh-episode prep: 11:39–12:13.
  - Fresh rollouts: 11:53–12:15.
- **Post-hoc grip location:** `scripts/f4_where.py` uses the sim scene's own hulls and our selection. Output in
  `where_pots.txt`.

## Verdicts
| Test | Measured | Verdict |
|---|---|---|
| H2a: capped close, 4 tunnelled holds ≤ 3 mm at g + 3 | ep 0 lid **19.0 mm**; others −0.9 / 0.3 / 1.2 mm | **falsified** |
| H2b: capped 10 ms totals within ±3 of 2 ms | R0 **39** vs 43; R70 43 vs 43 | **falsified** |
| H3a: G2 or G3 ≥ 6 / 8 on a failing pot (ep 0, 42, 43) | ep 42 G2 **8**; ep 43 G3 **6** | not falsified |
| H3b: G3 no harm on F3's 13 holds | totals 43 = 43, but ep 11 blue cup 3 → **0** | **falsified** |
| H3c: G3 ≥ G1 on fresh holds (held out) | G3 **12**, G1 9 (G2 16), 5 holds | not falsified |
| H1: flagged fresh holds fail more often | 1 flagged (ep 2 lid, 2 / 8, fails); unflagged 1 / 4 succeed | not falsified (very weak) |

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

## Fresh holds (eps 2, 12, 21, 27, 31; held out; 2 ms unless stated)
- **Holds:** 7 phases, 5 included. Excluded, with no thumb + index target in the pressure map:
  - ep 21 water pitcher;
  - ep 31 mini sweeper.
- **Prep:** every episode prepared without errors. ep 2's pressure map took 18 min, against 5–10 min for the others.

| ep | object | rise (cm) | g | floor drift (cm) | flagged | G1 | G2 | G3 | 10 ms capped G1 / G2 / G3 |
|---|---|---|---|---|---|---|---|---|---|
| 2 | white pot | 10.6 | 113 | 1.0 | no | 0 | 1 (lid overlap 22 mm) | **4** | 0 / 3 / 6 |
| 2 | pot lid | 5.6 | 58 | **5.35** | **yes** | 2 | 0 | 0 | 7 / 0 / 4 |
| 12 | blue cup | 17.4 | 27 | 0.0 | no | 0 (lift 7) | 1 | 1 | 5 / 1 / 1 |
| 21 | blue cup | 8.6 | 33 | 0.4 | no | **7** | 6 | 6 | 7 / 6 / 6 |
| 27 | white pot | 29.7 | 22 | 0.0 | no | 0 | **8** | 1 | 0 / 6 / 0 |

**H1, the screen (not falsified, but very weak):**
- Only the ep 2 lid is flagged, and it fails (2 / 8). Unflagged holds with a G1 succeed 1 / 4 (ep 21 cup).
- The lid's drift is close to the threshold: 5.35 cm in the 2 ms floor check, 6.04 cm at 10 ms.
- **Pooled with F3 (descriptive; F3 is where the screen was derived):** flagged 0 / 4 succeed, unflagged 6 / 14.
  One-sided Fisher p = 0.16.
- The screen catches 4 of the 12 failures. Most failures are not flagged.

**H3c, G3 against G1 (not falsified):**
- G3 12, G1 9. Per hold:
  - ep 2 pot +4;
  - ep 2 lid −2;
  - ep 12 cup +1;
  - ep 21 cup −1;
  - ep 27 pot +1.
- The gain is one hold (the ep 2 pot), so this is weak support.
- G2 sums 16, mostly from the ep 27 pot (8 / 8).

**10 ms with the cap (descriptive)** differs from 2 ms by ≥ 2 copies in some arm on 4 of 5 holds:
- G1 on the ep 12 cup: 5 against 0;
- G1 on the ep 2 lid: 7 against 2;
- G2 and G3 on the ep 2 pot: 3 and 6 against 1 and 4;
- G2 on the ep 27 pot: 6 against 8.

The ≥ 6 / 8 verdict flips on two of them (ep 2 lid G1, ep 2 pot G3). The capped close does not make 10 ms a
stand-in for 2 ms.

## Post-hoc: where the gripper holds the pot decides the outcome (`where_pots.txt`)
- **Geometry:** the white pot's collision hulls are a body about 19 cm across plus a long handle (from 20 cm along
  the body's long axis). This comes from the sim's own scene; no ground truth is used.
- **Pot holds:** 8 in total (F3: eps 0, 26, 41, 42, 43, 45; fresh: eps 2, 27). Each arm's grip falls on the body or on
  the handle.

| Grip | Arm-holds | ≥ 6 / 8 on path | Detail |
|---|---|---|---|
| Body, no overlap with another object | 8 (7 distinct poses) | **8** | ep 41 G1 8, G2 7, G3 6; ep 45 G1 8, G2 7, G3 7; ep 42 G2 8; ep 27 G2 8 |
| Body, pose overlaps the lid by 22–25 mm | 2 | 0 | ep 0 G2 4, ep 2 G2 1: not physically valid poses |
| Handle, 1.6–14 cm out from the body | 14 (13 distinct poses) | **1** | ep 43 G3 6 (4.8 cm out); all others 0–4 |

- **G1** follows the human pair. The human holds the handle, so G1 lands on the handle on 6 of 8 pots and fails on all
  6. On ep 41 and ep 45 G1 lands on the body and succeeds 8 / 8.
- **G2** (lowest F_min anywhere) lands on the body on 6 of 8 pots. It succeeds wherever no lid is in the way.
- **G3** (lowest F_min within 10 cm) mostly moves along the handle, nearer the body. This helps on ep 43 (6) and
  ep 2 (4), but not on eps 0, 27 and 42.
- **Mechanism (hypothesis):** the human wraps the whole hand around the handle and resists the pot's weight as a
  twist. Two flat pads on the handle must resist that weight at a 10–25 cm lever, largely as a twist about the jaw
  axis, with only friction over a small patch.
- **F_min does not capture this.** G1's handle grips have F_min 16–35 N and G3's 12–31 N, against 0–19 N on the
  body. On eps 0, 2 and 27, G3 halves F_min on the handle (to 12–13 N) and still reaches only 0, 4 and 1 / 8. The load
  check rates some handle grips as easy that the sim cannot carry.
- **Selection gap:** candidate selection does not reject poses that overlap another object (`pen_other_mm` is
  reported, not used). On pots with a lid, G2's body grip passes through the lid.

## What this means
- **H2:** the 10 ms step stays unreliable for fast-closing jaws even with a speed cap. The pads can still slip off an
  edge after the first touch, and on fresh holds the outcome differs from 2 ms by ≥ 2 copies on 4 of 5. Keep 2 ms for
  anything decided by a rollout.
- **H3:** "near the human" is the wrong rule for a two-jaw gripper on a long-handled pot. The human's grip point
  suits a wrapping hand, not two pads.
  - A lower-load choice helps when it can leave the handle (G2: 8 / 8 on ep 42 and ep 27).
  - A radius limit of 10 cm keeps it on the handle (G3).
  - The pressure map is still the right input for *which object part the load goes through*. A parallel gripper
    needs a separate step that moves the grip to where two pads can carry that load.
- **H1:** the screen is cheap and was right on all 4 flagged holds, but it catches few failures (4 of 12). It is not
  a substitute for a rollout.

## Proposed next steps (hypotheses, not run)
- **[H5] Body-first, collision-free load-aware choice.** Take the lowest F_min among candidates that overlap no other
  object (pen_other ≤ 2 mm), with no distance limit (G2 plus an overlap filter).
  - Experiment: every pot and pan hold not yet used. On eps 0 and 2 (lid on) it must find a body grip that avoids
    the lid.
  - Falsified if it reaches ≥ 6 / 8 on fewer than half of those holds, or loses ≥ 3 copies against G1 on any F3 or F4
    hold where G1 succeeds.
- **[H6] Torsion on handle grips.** If the handle failures come from twist about the jaw axis, F2's torsional pads
  should rescue some of them.
  - Experiment: G1 with `--torsion` on the 6 handle pots at 2 ms.
  - Falsified if no handle pot reaches ≥ 6 / 8.
- **[H2'] Keep the speed cap active through the squeeze.** Same 4 holds and the same criteria as H2a. It matters only
  if 10 ms is to be used again. 2 ms costs about 5× the CPU time; it is $0 here.

## Files
- `collect_all.json`, `collect_all.txt`: the collector's verdicts and per-hold rows (F3 holds and fresh holds).
- `scores_f3holds.json`: every H2 and H3 run's scores. `scores_fresh.json`: every fresh run (F = 2 ms, FC = 10 ms with
  the cap).
- `holds_fresh.json`: the 7 fresh phases with inclusion.
- `where_pots.txt`: grip location per pot hold and arm.
- `logs_f3holds/`, `logs_fresh/`: run logs; `logs_fresh/queue.log` covers every run.
- `prep.log`: prep per fresh episode. Its "code" lines are the repo HEAD at each start; `f4_prep.sh`, `f4_run.sh` and
  `franka_grasp.py` are unchanged since c8804fc4.
- `runner/`: the scratchpad runner scripts exactly as run (`prep_all.sh`, `auto4.sh`, `doep4.sh`, `runq4.sh`,
  `jobs_f3holds.txt`).
  - `runq4.sh` with an empty job list (ep 31) runs `f4_run.sh` once with no arguments. That call failed at argument
    parsing and left a stray `/runs4/_ep_h.log` outside the repo. No results were affected.
- **Not committed** (MANO-derived or large): pressure-map dumps and targets, `selection.json` grasp poses, scene
  exports, traces. These are in the scratchpad (`$G/f3`, `$G/f4`) and can be regenerated with `f4_prep.sh` and
  `f4_run.sh`.
