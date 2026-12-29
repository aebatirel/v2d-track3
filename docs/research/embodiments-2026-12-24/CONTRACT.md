# Robot contract: what the action library needs from a robot

Read off the calls that lib5, the kit's skills (`actions2/`) and `programs5/` make. SI units: m, s, rad, N. The frame
is the **work frame**: table top at z = 0, z up. Its origin is where the library measures "towards the base" from; the
robot's real base may stand elsewhere (the UR5e's is at x = -0.30 m).

## Hand frame and TCP
- `R` (3x3): x = closing direction, from finger A to finger B; z = away from the fingertips (up when pointing down).
- **TCP** = the inner face of finger A at the pads' mid-height. While a part is held, the part's middle is at
  `TCP + x * in_hand_centre(gap)`. On a gripper with one moving jaw, finger A is the fixed one. If both fingers move,
  the layer keeps this true (latching the TCP to the measured gap).
- A joint vector is opaque except slot 4 (tool roll, 0 = neutral) and slot 5 (jaw value). Extra joints follow.

## Sensing
| call | returns | guarantee |
|---|---|---|
| `look(roi)` | rgb, P (k x 3) | points above the observed table (> 6 mm). The robot may hide or appear in them unless at home |
| `camera_sees(q, pts)` | 0-1 | share of pts not hidden by the robot's body at q |
| `t`, `q` | s, joint vector | commanded state |
| `tcp()`, `tcp_measured()`, `tracking_error()` | m | commanded; from encoders; distance between them |
| `gap()` | m | measured opening between the pads |
| `servo_effort()` | opaque | passed back to `relax`; may be empty if gravity is compensated |

## Kinematics (no motion)
| call | returns | guarantee |
|---|---|---|
| `fk(q)`, `ik(p, R, q0, iters, w_rot)` | (p, R); (q, position error, angle error) | best effort plus honest errors; low `w_rot` lets the tool tilt |
| `reach(p, R, q0, loose)` | ok, q | ok = within 3 mm and 0.05 rad (0.35 if loose) **and no link through the table** |
| `seed(p)` | q | a start for IK near p, on the wrist branch that stays clear when the tool is pitched outwards |
| `jaw(gap)`, `hand_points(q)` | jaw value; k x 3 | points on every part of the hand that can touch the scene |

## Motion (blocks until done; raises TimeoutError past the time budget)
| call | meaning |
|---|---|
| `move_joints(q, T, jaw)`, `move_line(p, R, T, jaw_fn, w_rot)`, `follow(p_fn, R_fn, T, ...)`, `follow_points` | rest-to-rest or given timing; the last three return (ok, worst IK error) |
| `play_joints(t, Q, jaw)`, `play_tool(p_fn, R_fn, T, jaw_fn)` | **new, for library v6:** timed paths that may start and end moving. The UR5e's other moves are built on the same 10 ms tick |
| `hold(T)`, `home(T, settle)` | home = the arm out of the camera's view, hand high enough to swing over parts; leaves without touching what was just set down (hand on its side: up first) |

## Grasp and contact
| call | guarantee |
|---|---|
| `grasp(q_pre, at, closed_at, R, width, gap_open, ...)` | both fingers converge on where the part was seen; force-limited; returns held, closed, gap, track |
| `open(gap, T)` | the hand stays still. A later TCP move along -x ("step the fixed pad off") may use up the room finger A has opened |
| `release`, `back_off`, `lift` | built from the above |
| `relax(R, effort, T)` | the sideways force on parts in contact goes to about zero |
| `descend_compliant(...)` | goes down with a bounded force, gives way sideways up to 4 mm, returns reached = False if held up |
| `insert(...)` | the same, with a search along an axis |

What is *not* a call but the library relies on: a position-controlled hand that lags its command by more than 3 mm
when something blocks it (`slide`'s end-stop test).

## Robot constants (a data file per robot)
`PAD_HALF_H`, `PAD_HALF_W`, `MAX_GRASP_WIDTH`, `HOME`, `ARM_HOME` with the home voxels, the gap -> centre and width
table, `SQUEEZE`, `TRACK_MAX`, reach from the origin (`REACH_R`), `WORKSPACE`, and `TCP_LOCAL` for a 5-joint arm.

## Optional calls (added 2026-12-29 for the handover; the library asks `getattr(r, name, None)` and does without)
| call | meaning | used by change |
|---|---|---|
| `postures(q)` | for an arm with a spare joint: [(joint vector, way)] that keep the hand where it is and move only the elbow, nearest first; [] if there are none | 4, 11, 13 |
| `take_posture(way)` | move the elbow along `way`, the hand stays still | 4, 12 |
| `room(q)` | rad from the nearest joint end | 5 |
| `grip_limit(newton)` | the most each finger presses with from now on; None: the usual | 9 |
| `push_until(p, R, newton, speed, anywhere)` | slowly in a straight line towards p, until `newton` are felt (`anywhere`: in any direction, then back at once); returns (stopped, m moved) | 9, 10 |
| `plan_turn(P, Rs, q0, free)` | a joint path for these hand poses that ends with hand and wrist at least `free` above the table: (elbow way, joint path, height), or None | 12 |
| `play_turn(t, Q)` | drive that joint path as it is, at rest at both ends | 12 |

**Missing above, found late:** `reach` and every move must also keep the arm's own links off each other. The Franka layer does since 774e2711 (`SELF_FREE`, 10 mm): where not everything is possible it gives up the hand's place first, and `reach` says no. The UR5e layer does not check it.
