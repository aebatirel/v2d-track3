# F6c: held-out on all 20 eval episodes, the patch squeeze helps (+6 copies) but the pipeline carries only 3 of 18 new holds; the body-vs-thin rule does not hold on new objects (2026-12-06, $0.18 GPU + CPU)

- **Pre-registration:** `../../stepF6c_prereg.md`, frozen at 14:57 UTC (d6772592) before any eval pressure map or F6c
  rollout. Input hold table appended at 17:27 (95d9fa18), before any rollout.
  - Collector `scripts/f6c_collect.py`, committed with the pre-registration.
- **Owner:** "Go ahead" (14:29): H9 on development holds (F7) and one GPU box for WiLoR + HACO on the 20 eval videos.
- **GT-free:** eval episodes have no ground truth we may read; none was read. Every score compares against OUR
  reference. Nothing is tuned on these results.
- **Code:** `pipeline/franka_grasp.py` unchanged since d6772592; runs at 95d9fa18.

## Cost and runs
- **GPU:** box 64414518 (RTX 4080, $0.264/h), run `20261206-evalmano-dac634a`. All stages OK, exit 0 after 25 min,
  self-destroyed at 15:00. **$0.18 measured** (Vast credit 6.45 → 6.27).
- **CPU here, $0:**
  - Franka prep of the 14 eval episodes F6b did not use (14:47–15:18);
  - GT-free pressure maps for all 20 (15:08–17:09). The single-process run was too slow on the pot episodes, so it was
    restarted per episode, four at a time; ep 1 kept its first dump;
  - pm targets (to 17:27);
  - 62 Franka runs, all exit 0 (17:28–18:01).
- **Holds:** 31 included, 28 with a thumb + index pair. 20 holds on the 14 unseen episodes; the two ep 25 wooden-piece
  holds have no kept candidate (flat boards, as the development boards), so 18 unseen holds run an arm.

## Verdicts (unseen cells only, as pre-registered)
| Test | Measured | Verdict |
|---|---|---|
| C1, part rule: body grips succeed (≥ 6 / 8) more often than thin grips | body 2 / 20 (0.10, Wilson 0.03–0.30); thin 2 / 26 (0.08, 0.02–0.24) | **not falsified, but no real difference** |
| C2, body-first G5 beats the human pair G1 where they differ (contact) | 3 holds: G5 5, G1 2 (ep 19 dust pan 5 vs 2; ep 32 spoon and ep 38 dust pan 0 vs 0) | not falsified (one hold decides) |
| C3, patch squeeze does no harm (G5) | patch 37, contact 31; no big loss | **not falsified** |
| C4, patch squeeze helps (G5) | 37 > 31: ep 37 spoon 3 → 7, ep 38 dust pan 0 → 2, ep 19 dust pan 5 → 6, ep 15 spoon 5 → 4 | **not falsified** |

- **Sensitivity (post-hoc).** Five holds have an object that drifts more than 2 cm in the no-gripper floor run (the
  reference puts it above its support): ep 1 lid, ep 10 beige cup, ep 20 blue cup and pitcher, ep 30 sweeper. Without
  the four unseen ones:
  - C3 / C4: contact 19, patch 25 on 14 holds; the same +6.
  - C1: body 1 / 13, thin 2 / 26, equal rates. The formal "not falsified" rests on ep 10's beige cup, a scene-flagged
    hold.
- **Reading:**
  - The patch squeeze is the one change that held up out of sample: +3 on development (F7), +6 held-out, no big loss
    either time.
  - The part rule ("grip the body, not a thin part") came from pots. On new objects (cups, spoons, pitcher, sweepers,
    dust pans) body grips fail about as often as thin ones.

## The final pipeline on unseen holds (G5 + patch; descriptive)
- **37 of 144 on-path copies (26 %); 3 of 18 holds succeed** (Wilson 0.06–0.39): ep 10 beige cup 7, ep 37 spoon 7,
  ep 19 dust pan 6. Lifts 90 of 144.
- Development, for comparison: 74 of 144 copies (51 %) on F7's 18 development holds that ran.
- **By object (G5 + patch, on-path / 8):**

| Object | Holds | On path | Note |
|---|---|---|---|
| blue cup | 5 | 4 / 40 | ep 10 4; eps 14, 20, 32, 33: 0 |
| beige cup | 1 | 7 / 8 | ep 10 (scene-flagged) |
| wooden spoon | 7 | 11 / 56 | ep 37 7, ep 15 4; five holds 0 |
| water pitcher | 1 | 0 / 8 | scene-flagged: falls 7 cm at the start |
| mini sweeper | 2 | 7 / 16 | ep 30 5 (scene-flagged), ep 19 2 |
| mini dust pan | 2 | 8 / 16 | ep 19 6, ep 38 2 |
| wooden pieces | 2 | no grip | 0 kept candidates |

- **Arm totals on the unseen holds:** contact G1 14, G2 35, G4 35, G5 31; patch G1 17, G2 37, G4 37, G5 37. G1 has no
  pair on three holds.
- **How they fail** (post-hoc, `twist_posthoc.txt`, exact copy):
  - blue cup (ep 33, lift 6 / 8): held through g + 20 within 8°, then lost before mid-hold;
  - blue cup (ep 14): a 67 mm grip across the cup, lost by g + 49;
  - spoons (ep 36, lift 7 / 8): twist about the jaw axis grows from 13° at g + 10 to 23° at g + 20, then the spoon
    drops. This is the handle twist F5 saw on pots;
  - pitcher (ep 20): the pitcher has moved 33 cm before the jaws close. A scene problem, not a grasp.

## A finding on the six F6b pots (seen episodes; descriptive, not a test)
- With the human pair available, **G5 holds the pots far better than in F6b, with the same 10 N squeeze**:
  - contact squeeze 38 of 48 copies (F6b: 9 of 48);
  - patch squeeze 45 of 48.
- **The cause is the tie-break, not the squeeze:**
  - every rim pinch has a contact-model F_min of 0, so hundreds of candidates tie;
  - without a pair (F6b), the tie fell to a 15.7 mm-wide rim pinch;
  - with a pair, the arms break ties by distance to it and pick an 11.3 mm-wide rim pinch, 18–21 cm from the human's
    grip, which is on the handle;
  - narrow pinches carried the development pots (ep 42 11.3 mm, ep 27 9.2 mm: 8 / 8 at 10 N). The development pot
    that failed at 10 N (ep 44, 2 / 8) was a 15.7 mm, straight-down pinch, the same shape as F6b's failures (selection
    scalars from F7's scores).
  - The 11.3 mm pinch holds 8 / 8 on ep 3, 6, 8 and 28 at 10 N. ep 5 needs the patch squeeze (0 → 7).
  - In the twist check, the 15.7 mm pinch swings out or drops (ep 28: 56° by g + 20). The 11.3 mm pinch swings 13–25°
    but keeps contact.
- **This corrects F6b's reading.** F6b blamed the light squeeze. The grip location among tied candidates mattered at
  least as much, and F6b's tie-break was arbitrary (candidate order).
- **G1 on the six episodes** (a new arm there): ep 1 pot 6 / 8 on the handle at 66 N with the lid on; ep 3 pot 3;
  everything else 0.

## What this changes
- **Keep the patch squeeze.** It is the only fix in F3–F7 that helped held-out.
- **The part rule is not general.** It explains pots on development; it does not predict success on new objects.
- **New hypothesis (post-hoc, untested):** among candidates the load check cannot tell apart, the grip location decides
  success. Break ties with the patch-model F_min_q (it separates the 15.7 and 11.3 mm pinches) or with a learned or
  physical stability score, instead of candidate order or distance to the human pair.
  - **Correction (2026-12-06 22:24 UTC, F8a):** the F_min_q claim above was untested, and it is wrong in the useful
    direction. F_min_q ranks the 15.7 mm pinch *better* on every development pot (11.6–13.9 N against 15.3–16.4 N), so
    it would pick the failing grip. The tie on pots is two candidates, not hundreds. Distance to the COM separates them
    the right way. See `../f8a-20261206/README.md`.
  - Falsifying experiment: select on F_min_q on the development holds. No harm (≥ 71 − 3) and ep 44 improves, or it
    is dropped.
  - **There is no held-out Track 3 data left.** All 20 eval episodes are now seen for every arm. A new test needs new
    episodes.
- **Two input problems to fix before any further test:**
  - references that put objects above their support (5 of 31 holds here);
  - flat wooden pieces, which have no gripper candidate at all.

## Files
- `collect.json`, `collect.txt`: verdicts, descriptive tables and per-hold rows (scalars).
- `scores.json`: the 62 runs' scores (scalars).
- `twist_posthoc.txt`: twist, swing and grip drift on 7 unseen failures and on two pots (F6b's grip and F6c's).
- `holds.json`: the hold list (GT-free; pm label names only).
- `logs/`: every run's log and `queue.log`.
- `runner/`: `jobs.txt`, `runq6c.sh`.
- `prep/`: prep logs and scripts (`prep_all.sh`, `pm_par.sh`, `pm_targets_all.sh`, `skip_ep1.sh`, `make_holds_jobs.sh`)
  and the per-episode pressure-map summary lines.
- **Not committed** (MANO-derived or large): the WiLoR + HACO output (HF store and scratchpad), pressure-map dumps, pm
  targets, selection grasp poses.
