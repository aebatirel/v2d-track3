# Handover: library changes for other arms, for library v7.1 (2026-12-29)

From the embodiments session (`claude/embodiments-ur5e`) to the library's session (`claude/upbeat-cray-58zfyl`). Simulation only.
The changes were made on library 5 (`lib_changed*/`). The library has moved on to **v7.1**, so they are ported to that: v7.1 as of commit 761033cd, `v71/lib7/core.py`, sha256 055811f42c1e1825...
**Nothing was changed in the main library's folder or branch.** Whether to take the patch is the library session's and the owner's decision.

## In short
- [M] **Safe for the SO-101 and the UR5e: nothing changes.** With and without the patch, every event of every run is the same: SO-101 140 of 140 runs, UR5e 70 of 70 (14 tasks each).
- [M] **It is what the Franka needs.** On v7.1, the 8 tasks with v7 programs, 10 scenes each, realistic force noise: 76/80 with the patch, 65/80 without. Most of it is the rack: 10/10 instead of 1/10.
- [M] **The arm pressing against itself in the mug task is fixed** (774e2711, later on 2026-12-29), in the Franka's robot layer; the patch is unchanged. 0 of 320 fresh scenes, before 18 of 60 mug scenes, up to 448 N. See "Known faults", 1.
- These are checks of the port on 10 scenes per task (5 for the UR5e), not a gate. The gate of the changes themselves was on library 5: 319/320 (`../results/README.md`, "Driverstand").

## What is here
| file | what |
|---|---|
| `onto-v7.1.patch` | the patch, one file (`lib7/core.py`) |
| `lib7/` | v7.1 with the patch, ready to run; `paths.py`, `__init__.py` and the voxel file are v7.1's, unchanged |
| `programs/` | the six unseen tasks' programs with `from lib7 import *` (nothing else changed) |
| `bench/run7.py`, `bench/all7.sh` | run v7.1 on the Franka or the UR5e, with or without the patch; `bench/robot9.py` is a copy of yours |
| `same.py` | compares two sets of runs event for event |
| `../CONTRACT.md` | what a robot must offer; the seven new, optional calls are in the last section |
| `../embodiments/twofinger.py`, `panda.py` | the robot layer the Franka runs on |

## How to take it
v7.1 is frozen, so patch a copy:

    cp -r v71 v72 && patch -d v72 -p1 < ../embodiments-2026-12-24/handover/onto-v7.1.patch

Then run your usual gates on `v72`. Expected: every SO-101 run identical to v7.1. If one is not, the patch met a different version.

## The changes
Changes 1-3 (rack background, farthest gap, hidden side of a held part) are in v7.1 already, in your own form; the patch leaves those alone.

| change | what | works when the robot offers | why |
|---|---|---|---|
| 4 | `reorient`: move the elbow first, or spin once in place, so that a 90 deg turn is possible and ends with the wrist high | `postures`, `take_posture` | bottle, driverstand |
| 5 | `move_object`: turn the other way round if that leaves the joints more room | `room` | bottle, driverstand |
| 6 | pouring cup gripped so that its rim stays clear of a wide palm | (hand's shape) | pour |
| 7 | plate rim hooked 3.5 mm deep with pads under 2 cm tall | (pad height) | rack |
| 8 | short pads: lean the plate on the rack, then grip its flat brim | (pad height) | rack; most of the gain above |
| 9 | plates and cups gripped with 6 N; the plate is set down until it is felt; `pick_for(force=)` | `grip_limit`, `push_until` | gentle grip |
| 10 | the second grip on the plate stops when it touches something and tries another angle | `push_until` | rack |
| 11 | `pick_for`: the whole hand, not only the jaws, stays clear of the part's neighbours | `postures` | toolcaddy |
| 12 | a turn that would end with the wrist low is planned backwards from an end with the wrist high | `plan_turn`, `play_turn` | driverstand |
| 13 | a part gripped askew squares up in the jaws: that turn is not made twice | `postures` | **needed with 11**: without it 11 made the bridge worse (55 of 60 instead of 60) |

Without those calls each change is skipped; that is why the SO-101 and the UR5e do not notice. Do not take 11 without 13.
Two of the guards are makeshift: 11 and 13 ask for `postures` where they mean "a hand much wider than its grip". A robot constant for the hand's width would be cleaner.

## What the merge needed
A three-way merge (base: library 5 with changes 1-3) left three conflicts, all in `pick_for`, where v6 to v7.1 added checks for neighbours and slips. Resolved by hand: your checks stay as they are, changes 11 and 13 are added around them (`_with_room`, `_squared_up`).
One trap a merge tool does not show: both versions have a function `_under` with different meanings. Mine is now `_tops_under`.

## Results of the port
Realistic force noise for the Franka (the other two have no such model). Scenes 7T300-, 78700-. Raw: `../results/handover/`. "Same" = same with and without the patch.

| task | Franka v7.1 | Franka v7.1 + patch | SO-101 (same) | UR5e (same) |
|---|---|---|---|---|
| lid | 10/10 | 10/10 | 9/10 | 4/5 |
| mug | 8/10 | 8/10 | 10/10 | 5/5 |
| slot | 10/10 | 10/10 | 9/10 | 5/5 |
| pour | 8/10 | **10/10** | 10/10 | 5/5 |
| rack | 1/10 | **10/10** | 10/10 | 5/5 |
| tower | 10/10 | 10/10 | 10/10 | 5/5 |
| drawer | 8/10 | 8/10 | 9/10 | 5/5 |
| sorter | 10/10 | 10/10 | 10/10 | 5/5 |
| **the 8 with v7 programs** | **65/80** | **76/80** | 77/80 | 39/40 |
| bridge, old program | 10/10 | 10/10 | 10/10 | 4/5 |
| toolcaddy, old program | 10/10 | 10/10 | 10/10 | 5/5 |
| bottle, old program | 3/10 | 6/10 | 4/10 | 4/5 |
| hob, old program | 5/10 | 5/10 | 6/10 | 2/5 |
| driverstand, old program | 0/10 | 0/10 | 0/10 | 0/5 |
| ring_stacker, old program | 0/10 | 0/10 | 0/10 | 0/5 |

**For the library session: v7.1 does not run every program written for library 5.** The last four fail on all three robots, with or without the patch; on library 5 the Franka does them in 100 of 100 fresh scenes. The labels: driverstand `perception` (always), ring_stacker `occupied` (the ring's place is on a peg), hob `perception` or `occupied`, bottle `not_upright`. Not traced further.

## Known faults
1. **Fixed: the Franka's arm pressed against itself in the mug task** (link 1 on link 5, up to 630 N). The robot layer now keeps its own links 10 mm apart (`../results/README.md`, "The arm no longer presses against itself"). On v7.1 the mug is 20/20 (8/10 in the table above, measured before).
   **All "hardest push" numbers reported before 2026-12-29 left such contacts out.** `push_force.py` now reports them apart (`self_n`, `self_mm`).
2. The SO-101's and the UR5e's layers have no such rule and were not checked for it.
3. The camera correction from the robot's own body can go wrong (1 of 38 hard scenes); the robot is not warned.
4. Drawer on v7.1: `occupied` in 2 of 10 Franka scenes and 1 of 10 SO-101 scenes; the open drawer is seen as a cup or block standing in its own way.
5. The force noise is modelled after a real Franka in size, but its course over time is assumed. The robot's shape and joint angles are exact. Nothing breaks. No real robot was used.
6. Slot: the pushes on the table (96 N in 72348) are fixed in the robot layer (a99e63ff, d369f459): 300 scenes, worst 41 N, before 187 N; detours now come from above (79891 solved).
   Open: in pour 75644 (1 of 300) the wrist presses on the table with 134 N while the cup is turned, with and without these fixes.

## Taken up (2026-12-29, reported by the library session, not re-run here)
The patch is in the main library as **v7.2** (branch claude/upbeat-cray-58zfyl, b51539c3, `v72/CHANGES.md` there) with two corrections. Use v7.2, not this patch. Identical: SO-101 750/750, UR5e 70/70; Franka on 160 new scenes 136 -> 159.
Two faults of ours, corrected there, **still in `lib_changed8` here**: (1) change 11 inside an open box turns the grip 90 deg and a finger pushes the wall (slidebox 33/40 instead of 39); (2) `grip_limit` stays at 6 N after a dish for slide, turn and move_along.
