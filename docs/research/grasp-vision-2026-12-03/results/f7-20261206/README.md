# F7 / H9: a pad-normal load check raises the squeeze on rim pinches; development total 71 → 74 (2026-12-06, CPU, $0)

- **Pre-registration:** `../../stepF7_prereg.md`, frozen at 14:42 UTC (4f9891ad) before any H9 rollout.
  - Collector `scripts/f7_collect.py`, committed with it.
- **Owner:** "Go ahead" (14:29) after the F6b report.
- **Code:** `pipeline/franka_grasp.py` at 4f9891ad, flag `--squeeze_model {contact, patch, soft}`. The candidate choice
  is unchanged; only the squeeze F = clip(2 · F_min_q, 10, 70) N changes.
- **Data:** development holds only: F6a's 21 holds plus the ep 44 pot. No eval episode was used.
- **Runs:** 50, all exit 0, 14:42–14:53 UTC, on CPU here, three at a time. Cost $0.
  - 44 G5 runs (tag Q9 = patch, S9 = soft) and 6 G1 runs on the three handle grips (QG, SG).
- **GT-free:** every score compares against OUR reference; nothing reads mocap.

## Verdicts
| Test | Patch | Soft |
|---|---|---|
| H9a: F_min_q ≥ 10 N or infeasible on ≥ 3 of the 4 F_min-0 G5 grips | 3 of 4 (ep 42 16.3, ep 27 13.5, ep 44 11.6; ep 40 7.0) — **not falsified** | 4 of 4 (61.8, infeasible, 106.4, 27.5) — **not falsified** |
| H9b: total over F6a's 21 holds ≥ 68, no hold with ≥ 6 / 8 losing ≥ 3 | 74 (base 71), no big loss — **not falsified** | 73, no big loss — **not falsified** |
| H9c: ep 44 G5 gains ≥ 3 on-path copies (base 2) | 6 — **not falsified** | 7 — **not falsified** |

- **F6c squeeze model (decision rule fixed in the pre-registration): patch.** H9b (patch) is not falsified, and patch
  comes first in the rule.
- H9c is a single hold: a weak test, as pre-registered.

## What changed (on-path / 8; only holds whose count moved)
| Hold | Old squeeze (F6a G5) | Patch | Soft |
|---|---|---|---|
| ep 12 blue cup | 0 (F 10) | **4** (F 38.9) | **5** (F 70) |
| ep 44 pot (not in the 21) | 2 (F 10) | **6** (F 23.3) | **7** (F 54.9) |
| ep 40 dust pan | 3 (F 10) | 2 (F 14.0) | 0 (F 70) |
| ep 11 blue cup | 3 | 3 | 4 |
| ep 27 pot | 8 | 8 | 7 |

- Everything else is identical, including the four pot holds that already succeeded (ep 41, 42, 45, 27 at 8 / 8).
- The squeeze changes widely without changing outcomes elsewhere: for example ep 21's blue cup goes from 14 N to 12 N
  (patch) or 70 N (soft) and stays at 7 / 8.
- **G1 on the three handle grips** (ep 42, 27, 40) stays at 0 / 8 with either model. A firmer squeeze does not rescue a
  two-jaw grip on a handle.

## Why it helps (post-hoc, `twist_changed.txt`, exact copy)
- **ep 44 pot (a body grip from above):** with the old 10 N squeeze, the pot swings about the pinch: 26° about axes
  across the jaw axis by g + 20, 39° by mid-hold, then it drops. With the patch squeeze (23 N) the swing stays at 6–8°
  through mid-hold. This is the F6b eval failure mode (lift, then swing out), and the stronger squeeze removes it here.
- **ep 12 blue cup:** the swing at g + 20 is about the same (16–17°), but the cup stays in the jaws until later in the
  hold; it still falls by the end on the exact copy.
- **ep 40 dust pan (a thin part):** a firmer squeeze does not help. At 70 N the early swing shrinks (4.5° at g + 20
  against 14.6°), but the pan drops before mid-hold on the exact copy in all three versions.

## Mechanism (selection time, `diag/contact_summary.txt`)
- Every development G5 grip with an old F_min of 0 has 2–3 pad contacts whose MuJoCo normal is nearly perpendicular to
  the closing direction (|n · a| < 0.7). Those are pad edges and side faces pressing along the pad. The old LP lets them
  carry the load with no squeeze.
- With the pad-normal model (REACH's n̂ · â idea), those contacts cannot carry load without squeeze, so rim pinches now
  ask for 12–16 N (patch), that is a 23–33 N squeeze.
- Not sufficient on its own: ep 40's G1 has 5 such contacts and still needs 6.5 N under the old model.

## Literature used
- **REACH** (Danielczuk, Xu, Mahler, Matl, Chentanez, Goldberg, ISRR 2019): parallel-jaw pads as area contacts.
  - The patch is the intersection of the extruded pad with the object mesh.
  - Pressure p(r) = k δ(r) (n̂ · â).
  - Elliptical friction limit surface per triangle; a QP against the gravity wrench.
  - On 2,625 physical grasps: average recall 0.72 against 0.55 for soft point contact, at similar precision (0.77 / 0.76).
- **Soft point contact** (Dex-Net; Kao, Lynch & Burdick): one contact per jaw with torsion γ f_n. REACH's conservative
  baseline. Here it gives the highest squeezes (often the 70 N cap) and loses the dust pan.
- The patch model here is simpler than REACH: it keeps the simulator's contact points, replaces their normals by the pad
  normal, and leaves the pressure distribution free.

## Limits
- Development holds only; these holds were seen before. The held-out test is F6c (eval episodes, pre-registered
  separately before any eval rollout).
- The six eval pots of F6b are seen for G2 / G4 / G5, so H9 cannot be tested on them; F6c tests it only where the arm
  and episode are unseen.

## Files
- `collect.json`, `collect.txt`: verdicts and per-hold rows (scalars).
- `scores.json`: the 50 runs' scores (scalars), keyed `<prep dir>_<tag>_ep<N>_h<phase>`.
- `twist_changed.txt`: twist, swing and grip drift for G5 on ep 44, 12 and 40, old / patch / soft (exact copy).
- `diag/contact_summary.txt`: the selection-time contact diagnostic. The per-contact dumps stay in the scratchpad
  (they hold grip poses chosen from the pressure map).
- `logs/`: every run's log and `queue.log`.
- `runner/`: `jobs.txt`, `runq7.sh` as run.
