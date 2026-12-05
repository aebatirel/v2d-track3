# Item 2 result: the existing board identity fix on step 1 / step 3 tracks (2026-12-05, CPU, $0)

Pre-registration: `../../step2id_prereg.md` (about 10:03 UTC, before the fix ran on these tracks). Owner, about
09:55 UTC: "okay go ahead".

## What was done
- `pipeline/identity_fix.py`, unchanged (rule R1 of `docs/research/approaches-2026-10-25/`, from 25 Oct). It is
  GT-free: the darkness of each board's marker knobs in camera c, over both name assignments × 4 in-plane flips per
  board, frames 0,2,4,6, library_v3 boards.
- It ran on copies of four tracks; decisions are in `identity_fix_decisions.json`.

| Track | Decision | Before (ADD-S median, tracked) | After |
|---|---|---|---|
| step 1 G1, ep 23 (fresh) | swapped, flip Rx / I | board 1: 31.1 mm, no; board 2: 27.3 mm, no | **board 1: 3.5 mm, yes**; board 2: 40.1 mm, no |
| step 3 v2, ep 23 (fresh) | swapped, Rx / I | board 1: 42.2 mm, no; board 2: 27.3 mm, no | **board 1: 3.5 mm, yes**; board 2: 16.1 mm (centroid > 20 mm in 84 % of frames), no |
| step 3 v2, ep 24 (control) | as tracked, no change | 3.4 / 4.5 mm, yes / yes | unchanged |
| step 1 dev ep 24 (24 Oct track; in-sample, the validation track) | swapped, Rx / I | 46.6 / 47.1 mm, no / no | **3.4 / 5.4 mm, yes / yes** |

Labels: `paths_idfix.json` (`rescore_paths.py`; tracked = ADD-S median ≤ 20 mm and centroid > 20 mm in ≤ 10 % of
frames).

## Verdicts
- **H-id1 (ep 23, fresh): not falsified.** Tracked boards rise from 0 to 1 in both track sets.
  - The other ep 23 board track follows neither board. Step 1 already reported it as misplaced, and renaming cannot
    fix it.
- **H-id2 (control, v2 ep 24): not falsified.** No change.

## Effect on step 1's pressure map (descriptive)
- **Method:**
  - `pressure_map.py --gt_alias` (added in e9eb53e) changes only the diagnostic side: the track named o is compared
    with the true object the fix maps it to. The body offset X absorbs the in-plane flip.
  - The inference side is the step 1 run unchanged: same tracks, references, hands, WiLoR / HACO and meshes. With
    near-identical boards, renaming changes nothing there.
- **ep 23:**
  - Two of its three holds become tracked: the left 208-frame hold and the right 18-frame hold, both at 3.4 mm.
  - On their 186 lifted frames, feasibility agreement with the true object is 1.00 and ρ(Fmin) is 0.59.
- **Fresh split pooled** (`pm_summary.json`):

  | | tracked holds | lifted frames compared | feasibility agreement | ρ(Fmin) |
  |---|---|---|---|---|
  | step 1 as reported | 25 / 33 | 1177 | 0.979 | 0.927 |
  | with the board fix | **27 / 33** | **1363** | 0.982 | 0.917 |

- **Dev ep 24:**
  - All three holds become tracked: physical board 1 at 16.6 mm path error, board 2 at 5.3 mm.
  - But the pressure map on their 299 lifted frames agrees only 0.81, with ρ −0.32.
  - [H] The 24 Oct track is still 16.6 mm off on board 1, which is a lot for a thin board. Contacts then land on the
    wrong face or edge.
  - The test: the same holds on step 3's v2 ep 24 track (3.4 / 4.5 mm). That needs a reference built from that track
    (GPU, see below).

## What this means for the pipeline
- Apply `identity_fix.py` wherever the roster is the board pair. It is cheap (seconds), GT-free, and now confirmed on
  a second episode. `refine.py` (S0) and `ops/jobs/eval_idfix.sh` already call it. The step 1 / step 3 runs did not.
- Still open:
  - the misplaced ep 23 board 2 (a tracking error, not a name error);
  - the ep 11 cup case (G1 swap; the step 3 v2 tracker no longer swaps there, but false-lifts under the stack).
- The tracks step 1 used are older than step 3's. On the 12 fresh episodes:
  - G1 tracks: 13 of 18 objects tracked;
  - step 3 v2 tracks plus this fix: 16 of 18, with only ep 11's blue cup and ep 23's board 2 wrong.
  - The pressure map has not been run on the newer tracks, because it needs references built from them (mkref, GPU).

## Run record
- CPU here, 10:03–10:16 UTC. Code: `identity_fix.py` as in the repo; `pressure_map.py` at e9eb53e (adds
  `--gt_alias`; inference unchanged).
- Videos: camera c of public ep 11 / 23 / 24 from `nvidia/video_to_data_challenge`.
- Commands:
  - `identity_fix.py ep_c.mp4 CALIB DIR library_v3/wooden_piece_{1,2}.glb`;
  - `rescore_paths.py tracks.json GT SCANS paths_idfix.json`;
  - `pressure_map.py --box <WiLoR/HACO 20261204-gcpP1mano2-717e879> --split <fresh_split.json | dev inputs.json>
    --gt … --scans … --lib meshes/library_v2 --scan_fit --eps 23|24 --gt_alias '<ep>:wooden_piece_1=wooden_piece_2;<ep>:wooden_piece_2=wooden_piece_1'`.
- Full outputs (per-frame records, repaired poses, logs): HF store `runs/cpu-20261205-idfix-e9eb53e/` (store commit
  85435aea). Here: summaries only.
- Cost $0.
