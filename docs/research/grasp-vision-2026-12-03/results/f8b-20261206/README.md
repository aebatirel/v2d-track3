# F8b: scene consistency of the reference's starting poses; development total 21 → 26 on the 8 affected holds, from the predicted case (2026-12-06, CPU, $0)

- **Pre-registration:** `../../stepF8b_prereg.md`, frozen at 22:25 UTC (14b612f9) before any F8b rollout.
- **Owner:** "go ahead with the tie-break fix and the input fixes" (logged 22:00).
- **Code:**
  - `pipeline/scene_consistency.py`, new, at 14b612f9;
  - runner `scripts/f8_run.sh`;
  - collector `scripts/f8b_collect.py`.
- **Data:** development episodes only. **GT-free:** the fix reads only our reference and our scene export. Scores
  compare against OUR reference, the corrected one.
- **Runs:** 11, 22:26–22:28 UTC, this container (CPU), all exit 0, tag SC8. G5, patch squeeze, human pair,
  `--tiebreak D` (F7's settings, so only the reference changes).

## The problem (diagnostics before the pre-registration, `diag.txt`)
| Kind | Cases (development) | Floor run without the fix |
|---|---|---|
| Tilted rest pose: COM about 32 mm outside the support polygon | ep 11 beige cup, ep 21 pitcher | topples (44°); the pitcher rolls off the table |
| Interpenetration | lids 17–21 mm in their pot (ep 0, ep 2); pot 23 mm in the rack (ep 26) | lid pops out and tilts up to 32°; pot and rack fly apart |
| Floating or slightly tilted | racks about 1 cm up (ep 12, 13, 27); boards and pots tilted 1–3° | drops 1 cm; small rocking |

- Plain settling under gravity would turn a tilt error into a toppled object, so the fix projects first and settles
  second. Its steps, in order:
  1. rest gate: objects that stay put are not touched;
  2. stable-pose snap (≤ 30°);
  3. the smaller clearing move, up or sideways (≤ 30 mm);
  4. drop (≤ 30 mm);
  5. a 1 s settle, kept only if small.
- Each changed object gets a constant body-frame correction on every frame.

## Effect on the scene (all 17 development episodes)
- **Fixed** (floor drift now ≤ 1 mm):
  - ep 0 lid (17 → 0.4 mm);
  - ep 2 lid (30 mm, 32° → 0.1 mm) and pot;
  - racks ep 12, 13, 27 (11 → 0 mm);
  - boards ep 23 / 24 (3° snap).
- **Not fixed by the rule (reported, left as is):**
  - ep 11 beige cup: the nearest stable pose is 44.5° away;
  - ep 21 pitcher: 59.5° away;
  - ep 26 pot in the rack: no move ≤ 30 mm clears it.
  - These are tracking errors (orientation or placement), not small scene inconsistencies. Fixing them needs the
    tracker, not this step.

## Verdicts
| Test | Measured | Verdict |
|---|---|---|
| S2: G5 total on the 8 affected holds > F7 (21) | **26** | not falsified |
| S3: no hold with F7 ≥ 6 / 8 loses ≥ 3 | ep 0 lid 7 → 7, ep 27 pot 8 → 8 | not falsified |
| Mechanism: ep 2's lid gains | 2 → **7** (lift 8 / 8) | as predicted |

- **Decision (pre-registered): `scene_consistency.py` becomes a pipeline step**, before the Franka selection.
- All of the gain is one hold, the one the mechanism predicted. The other six holds are unchanged. Their F7 failures
  (thin grips on pots, ep 13's cup) are not scene problems.
- **Caveat (stated in the pre-registration):** the score target is the corrected reference, which moved by up to 16 mm
  for fixed objects. Part of any gain is by construction. Ground truth could check, on public episodes and after
  inference, whether the corrected poses are closer to the truth; that check was not done here.

## Prior work in this repository (added 2026-12-07; missed when F8b was written)
- October already found this failure class: overlapping collision pieces of stacked objects at frame 0, the ep 2 lid
  "ejected from the pot's hulls" (`docs/work-log.md`, 22–24 Oct). It also built `tools/sim_settle.py`, which
  settles the scene at frame 0, uses the settled pose until the first hold closes, then blends back to the perceived
  path. Its CPU test on ep 2: the lid settles 20 mm / 27.6° and cannot sit flat on the pot's hulls.
- The start audit `docs/research/grasp/audit-starts-ep21-ep2-ep26.md` covers the same three episodes (ep 21, 2, 26).
- What F8b adds: a geometric projection before the settle (stable-pose snap, a vertical lift out of the pot), which
  lets the ep 2 lid sit flat; a correction applied to the whole track instead of a blend; and a Franka test.
  The October settle (`SETTLE=1`) was never compared with it.

## Files
- `diag.txt`: per object not at rest, what the fix did and the floor drift before → after (17 episodes).
- `reports/ep<N>_report.json`: the full per-episode reports (scalars; GT-free).
- `collect.json`, `collect.txt`: verdicts and per-hold rows.
- `scores.json`: the 11 runs' scores (scalars).
- `logs/`: the run logs and `queue.log`.
- `runner/`: `jobs_sc8.txt`, `runq8b.sh`.
