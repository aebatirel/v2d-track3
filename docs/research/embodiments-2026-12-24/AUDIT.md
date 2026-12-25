# Where lib5 and the kit skills assume the SO-101

`lib5:N` = `../vlm-orchestrator-2026-12-22/lib5/__init__.py` (v5 as frozen). `kit:` = so101-viz `v2d_demo/`, branch
`claude/sharp-hawking-6an1uy` (52a76ec / 3213962). "UR5e" says what this work did.

## A. Constants to parametrise (set from outside by `ur5e.profile()`, no code change)
| what | where | UR5e |
|---|---|---|
| `PAD_HALF_H` 16.5 mm | kit:actions/robot.py:18; skills.py:25, 153, 188; lib5:755, 763, 858, 946, 1934, 2544 | 18.75 mm |
| `PAD_HALF_W` 8 mm | lib5:2451 | 11 mm |
| `TCP_LOCAL` | kit:actions/robot.py:23; skills.py:387; lib5:48, 1692 | (0, 0, -0.15) |
| gap -> centre, width table | kit:skills.py:34-37, 41 | centre = gap / 2, width = gap |
| `HOME`, `ARM_HOME`, home voxels | kit:sim/pick_place.py, programs/harness.py:125; lib5:1410, `arm_home_voxels.json` | own home, no voxels |
| joint-vector size 5 or 6 | kit:actions2/robot2.py:97 | 7 |
| `MAX_GRASP_WIDTH` 80 mm | kit:skills.py:38; lib5:690, 793, 1328, 2496 | kept (the 2F-85 opens to 85 mm) |
| `REACH_R` 12-25 cm, `WORKSPACE` | kit:skills.py:32, 461-471; robot.py:22 | kept: **a limit the UR5e does not have** |
| `ARM_BASE_CLEAR` 9 cm round the origin | kit:perceive2.py:9, 21 | kept (nothing stands there) |
| `CLEAR`, `OPEN_EXTRA`, `SQUEEZE`, `TRACK_MAX` | kit:skills.py:29-30; sim/pick_place.py; robot.py:24 | kept |
| messages "reaches about 12-30 cm" | lib5:717-718, 1332, 1343 | wrong text for a UR5e, harmless to programs |

## B. Behaviour the robot layer must supply
| what | where | UR5e |
|---|---|---|
| one jaw fixed: approach offset and centring close | kit:robot.py `grasp`; skills.py:187-195 | hand over the part's middle, both fingers close, pads kept level (they travel on a 13 mm arc) |
| "step the fixed pad off" after opening | kit:skills.py:442; lib5:1100, 1128, 2539-2543, `STEP_OFF` in `GapPlace` | taken from the room finger A has opened |
| 5 joints: IK gives way in orientation; a seed | kit:robot.py:150-172 | 6-joint IK; wrist branch chosen so the wrist is above a pitched tool |
| force from servo lag and the integral term | kit:robot.py:267-318; lib5:1116, 2095 | wrist force sensor |
| hand and body geometry by body name | kit:robot.py `HandPoints`, `camera_sees` | bodies beyond wrist 2 |
| slots 4 (roll) and 5 (jaw) of q | kit:skills.py:195; lib5:1236 | same slots, wrist 2 appended |

## C. Real library assumptions (code would have to change)
| what | where | effect on the UR5e |
|---|---|---|
| the arm is thin: a look taken with the hand over the table is used as the empty background | lib5:2029 (`GapPlace.insert`) | rack 4/20 -> **16/20** in gate 1 with the fix (`lib_changed/`, change 1) |
| `look_held` / `_held_xy` need to see the held part past the fingers | lib5:1868 on, `_held_xy` | sorter: no correction in about half the looks (first posture); the layer's search covers it |
| the gap in a rack is chosen by reach, not by whether the hand fits over the rack | lib5:1986 on (`GapPlace.plan`) | knuckle on the rack wall; `lib_changed/` change 2 |
| `look_held` takes the middle of the points it sees as the part's middle | `look_held` / `_fit_front` | bottle 15/20; `lib_changed/` change 3 (circle of the gripped width) |
| no whole-arm clearance: only the hand is checked, and only over the target | lib5:1188, 1798 | wrist 2 hit the table in pour and rack; solved in the layer by the wrist branch |
| turning a part is one pitch in the vertical plane through the origin | lib5:1666-1712, 1751 | works, but a 6-joint arm could do more |
| directions "towards the base" order the grasps and the pour side | lib5:1225, 1932, 2015, 2036-2090; skills.py:55-80 | works, with the origin as a stand-in for the base |
| a grasp is two pads on opposite sides, `width` apart | `plan_grasp`, `Held`, `check_holding` | fine for two fingers; **not** for suction or a hand |
