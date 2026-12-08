# Perception accuracy on the 20 public episodes: start of this work vs now (2026-12-05, CPU, $0)

This is a diagnostic. It reads mocap and the public scans after inference. The public episodes are development data.

## Track sets compared
- **Oct 25 sweep:** the best pipeline before this work. Run `20261025-sweep-a894083`, `base` arm, 20 episodes. The work
  log recorded its mean registered AUC as 0.8677.
  - This run had no track guard.
  - October's track guard already fixed the ep 0 lid: its guard arm scored the lid 0.936.
- **G1 tracks:** run `20261025-g1-022fece`, 16 episodes, plus ep 24's W1 development track as it was tracked. The
  fresh-split references were built on these. `trackdiag-20261204` diagnosed them at the start of this work.
- **Now:**
  - step 3 v2 tracks (`20261204-meshtrack2-3c18f06`, library_v2) for 18 episodes;
  - ep 24: v2 plus the board identity fix;
  - ep 23: N1f (`20261205-n1f-54eb9c4`) plus the identity fix.

## Results
### Registered AUC
This is the kit's official-style scorer, `pipeline/score_registered.py`, with library_v2 meshes. The scans and anchor
are public stand-ins for the hidden ones, and the scorer handles symmetry. It reproduces the recorded October mean
exactly (0.8677).

| | Oct 25 sweep | Now |
|---|---|---|
| Mean, 20 episodes | 0.868 | **0.935** |
| ep 0 (lid) | 0.496 (lid 0.000) | 0.962 (lid 0.933) |
| ep 23 (boards) | 0.041 | 0.918 (0.959 / 0.877) |
| Other 18 episodes | — | each within ±0.005 |

### Path metric
Per-object Kabsch alignment. An object counts as tracked if its ADD-S median is at most 20 mm and its centroid is more
than 20 mm off in at most 10 % of frames.

| | Oct 25 sweep | Now |
|---|---|---|
| Objects tracked, of 33 | 29 | **32** |
| Mean of per-object ADD-S medians | 7.2 mm | **3.8 mm** |
| Median of per-object ADD-S medians | 3.9 mm | 3.4 mm |

**Against the G1 tracks** (17 paired episodes, 27 objects):

| | G1 tracks | Now |
|---|---|---|
| Objects tracked | 20 | 26 |
| Mean ADD-S | 12.9 mm | 3.9 mm |

## Where the gain comes from
- **Ep 23 boards: new this work.**
  - The board identity fix (`idfix-20261205`) corrects board 1: 31.1 → 3.5 mm.
  - Hand-triggered recovery with continuation (N1e → N1f) corrects board 2: 27.3 → 3.3 mm.
  - Registered AUC 0.041 → 0.918, worth **+0.044** on the 20-episode mean.
- **Ep 0 lid: an October fix (TRACK_GUARD), now in the tracks.**
  - It was not new this work: the October sweep's base arm ran without the guard.
  - Lid 61.3 → 2.5 mm; worth +0.023 on the mean.
  - Against October's best configuration (the sweep plus the guard for ep 0, about 0.891), this work adds +0.044.
- **Ep 11 cups and ep 24 boards:** fixed in October (on-table rule, gated re-proposal), as the sweep tracks show. They
  count as gains only against the G1 tracks, which the fresh-split references had been built on.
- **Everything else** is unchanged within run-to-run noise: ±0.005 AUC and about ±0.1 mm.

## Still wrong
- **Ep 11 blue cup:** ADD-S median 8.7 mm, but the centroid is more than 20 mm off in 18 % of frames. The beige cup
  nests inside it from about frame 60, and the track slides along the cup's axis.
  - Registered AUC 0.862.
  - It was wrong in October too.
  - **This corrects the claim, in STATUS at 19:15, that all objects are now tracked.**
- **Pitcher** (eps 21 and 22, AUC 0.69–0.75) and **rack in ep 31** (0.69): they pass the path metric (3.3–3.9 mm), but
  their registered AUC is low. Hypothesis, not tested here: the mesh registers badly to the scan. The pitcher's
  registration is known to be unstable in yaw (`docs/research/work/26/next-steps-2026-10-27/read_perception.md`).

## Caveats
- **Development evidence:** the ep 23 rules were built on ep 23, the only public episode with this failure. The
  held-out, GT-free check on the 20 eval episodes is N1g.
- **Stand-in geometry:** the registered AUC uses public scans and a guessed anchor in place of the confidential ones.
- **Contacts are next:** contact accuracy, not object pose, is now the weaker link for pressure. Contacts within
  10 mm of the true surface are 0.50–0.94 per hold.

## Files
- **Scripts** (`scripts/`; scratchpad paths as run):
  - `before_after.py`: path metric, G1 vs now;
  - `vs_sweep.py`: path metric, the Oct 25 sweep vs now;
  - `kit_auc.py`: plain kit AUC, aligned on object 0 with no symmetry; not the official-style number;
  - `mk_vo.py` and `registered_run.sh`: registered AUC.
- **Outputs:** `before_after.json`, `vs_sweep.json`, `registered_auc.json`.
