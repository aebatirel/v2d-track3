# Action library v3.2: reference for writing SO-101 task programs

A task program is one Python module with a function `run(r, sk, **options)`. It receives:

- `r`: the robot: an SO-101 arm (5 axes) with joint encoders, a gripper with one fixed and one moving jaw, and a
  fixed, calibrated depth camera looking down at the table;
- `sk`: numbers measured from a video of a person (listed in the task description, when the task gives them).

It returns `None` when it has done the task, or a short failure label (`'perception'`, `'unreachable'`,
`'grasp_miss'`, `'dropped'`, ...). The program knows the scene only from what the library sees and the robot's
sensors.

```python
from lib3 import *        # everything below (and the lower-level v2 names at the end)
```

## The idea

The library does the geometry; the program makes the task's decisions:

1. **See:** `sc = see(r)` gives typed parts. Choose them by kind and relation (`sc.find('cup')`, the tray, the one
   nearest to something).
2. **Say where a part goes:** a `Place` (`place_in(container, part, ...)`, `place_on(base, part, ...)`,
   `place_aside(r, part, dist, ...)`, `place_at(xy, ...)`, `place_in_slot(board, part, ...)`), with an orientation
   goal if the task has one (`orient=('handle', 0.0)`: the handle ends pointing at +x; `orient=('axis', az)`: the
   part's long axis ends along az). Or an action that is not a placing: `pour_plan(source, target, ...)`.
3. **Pick for that place:** `held, why = pick_for(r, part, place)`. The library searches the grasp (side, azimuth,
   height) so that every pose of the place is reachable with it, keeps the jaws clear of handles, and retries from
   the other side after looking again.
4. **Put:** `why = put(r, held, place)`: up, across, check it is still held, down at the place's speed, wait, let
   go, fold the arm away.
5. **Check:** `check_in(r, kind, place)` looks again.

A request that cannot work (an orientation goal the part has no feature for, pouring from something that is not a
cup, a board with no slot seen) raises `ValueError` with a message that says what to use instead: read it in the
traceback.

Every function below lists what it **needs**, what it **does**, when it **ends**, how it is **checked** and its
**failure labels**.

## Conventions

- Metres, radians, seconds. World frame: origin at the arm's base on the table, z up; heights are above the table.
- A held part's **reference point** is the middle of its underside (a lid's: the middle of the plate's underside).
  Places say where that point goes.
- The SO-101 grasps from above. Top-down poses near the table are reachable roughly 12-25 cm from the base axis.
- The camera's calibration is off by a few mm and the depth is noisy: positions are typically 2-6 mm off.
- Time limits: 60 s of simulated time per scene (`TimeoutError` past it), 180 s of computing time.

## Seeing

`see(r, roi=VIEW, z_cut=0.10, show=True)` → `Scene`
- **Needs:** the arm folded out of the camera's view (at the start, or after `put` / `let_go` / `r.home()`).
- **Does:** one look; every object on the table becomes a `Part` of one kind, from its shape only, tested in the
  table's order (the first that fits). Things that do not reach down to within 3 cm of the table (the folded arm)
  are skipped.

| kind | what it is | extra fields |
|---|---|---|
| `board` | a thin board standing on an edge | `board`: `axis`, `normal`, `center`, `top`, `length`, `gap`, `gap_at`, `slot` (or None) |
| `cup` | a round rim (radius 1.2-7.5 cm; at least 60 % of the top band's points within 4 mm of one circle) with a hollow inside: a cup, mug, bowl, pot without its lid | `rim`: `center`, `radius` (wall middle), `outer`, `height`; `handle`: `az` (its direction from the cup's centre), `reach` (beyond the outer wall), or None |
| `lid` | a knob at least 8 mm above a plate more than twice its radius | `knob`: `center`, `radius`, `top`, `base_top` (the plate's top), `base_radius` |
| `tray` | low (top < 4.5 cm) and long (> 9 cm), with no round rim and no knob: a basket, a box | `inside`: `center` (xy, middle of the walls' top band), `size` (xy extent) |
| `block` | anything else | |

- **Every `Part` has every one of these attributes** (None where it does not apply): `kind`, `center` (xy; a cup's
  rim centre, a lid's knob centre, a tray's inside middle), `top` (a cup's rim height), `length`, `width`, `axis`
  (xy unit vector of the long side), `az` (its azimuth, rad, in (-pi/2, pi/2]), `normal` (xy unit vector across
  the long side; a board's face normal), `radius` (cup: outer; lid: plate; else half the width), `n` (points), `P`
  (its points), `rim`, `handle`, `knob`, `board`, `inside` (the records in the table), `slot` (board: xy of the
  slot seen in its top edge), `gap` (board: width of that gap, m). The records read both ways: `cup.rim['outer']`
  and `cup.rim.outer`. The `see` event in the trace prints the same names.
- **Ends:** at once. **Check:** a `see` event in the log lists every part with its measurements.
- `Scene`: `.parts` (largest first), `.all(kind=None)`, `.find(kind=None, near=None, within=None, exclude=())` (the
  largest of that kind, or the nearest to `near` within `within` m; None if none), `.P`, `.rgb`.
- Parts taller than `z_cut` are cut at that height (the folded arm can sit above them). `roi`: (x0, x1, y0, y1).

`turn_to(part, feature='handle', az=0.0)` → the turn (rad, about the vertical, applied while carrying) that points
the part's feature at azimuth `az`: `'handle'` (a cup's handle) or `'axis'` (the part's long axis lies along `az`,
either way round). Raises `ValueError` if the part has no such feature.

`across(part)` → the azimuth square to the part's long axis: `orient=('axis', across(a))` makes the held part cross
`a`.

## Places

`Place`: `xy`, `z` (the reference point's height when set down), `hover` (its height for the carry across),
`clear` (`[(xy, radius, top)]` obstacles the carry passes over), `orient` (`(feature, az)` or None), `footprint`,
`descent_speed`, `name`. `place.turn(part)`, `place.target(part)` (xy for the part's body: with `footprint`, shifted
so that body and feature are centred on `xy` together), `place.poses(part)`.

`place_in(container, part, floor=None, gap=0.002, clear_over=0.02, orient=None, footprint=True, descent_speed=0.02)`
- **Needs:** a `tray` or `cup` part as the container (else `ValueError`), and the part that goes in.
- **Does:** a Place at the container's middle: the part's underside goes to `floor + gap`; it travels with its
  underside `clear_over` above the container's top, over the container as an obstacle.
- `floor`: the height of the container's inside floor. Default 0.004 (a thin floor). The camera does not see points
  below 6 mm, so give the value from the task description when it has one.

`place_on(base, part, depth=0.0, gap=0.0, clear_over=0.01, orient=None, descent_speed=0.02)`
- **Needs:** the part it goes on (`base`), and the part that goes there.
- **Does:** a Place on top of `base`: centred on a cup's rim, else on the part's centre; the reference point
  (underside) goes to `base.top + gap`. `depth`: how far the held part reaches below its reference point (a lid's
  skirt, a peg); the carry keeps its lowest point `clear_over` above the base.

`place_aside(r, part, dist, z=0.0, scene=None, clear_r=0.0, hover=None, gap=0.002, descent_speed=0.02)` → Place or
None
- **Needs:** the part as seen.
- **Does:** finds a free spot `dist` m from the part's centre (sideways from it first, then towards the arm's base)
  in the camera's work area, where the gripper holding this part is reachable at both the set-down and the hover
  height (the tool may tilt there). `z`: the reference point's height when it rests there (0 = on the table; a part
  that stands on a skirt or legs rests higher). `scene` + `clear_r`: no seen point within `clear_r` of the spot.
  `hover` (default 3 cm above where the part's underside is now).
- **Ends:** at once; logs `place_aside` (ok, xy). None if no spot fits.

`place_at(xy, z=0.0, hover=None, clear=(), orient=None, gap=0.002, descent_speed=0.02)`: a Place on a surface of
height `z` (default the table); `hover` default `z + 0.04`.

## Picking and putting

`pick_for(r, part, place, at='auto', retries=2, roi=VIEW, ref_z=None, **grab_options)` → `(held, None)` or `(None, label)`
- **Needs:** the part as seen, and the place it will go to.
- **Does:** plans a top-down grasp:
  - `at='rim'` (or `'top'`, `'high'`): pads near the top, as a person holding a cup at its rim; `'auto'`/`'mid'`:
    mid-height;
  - azimuth: jaws square to a handle; across a long part's short side; otherwise around the direction from the
    arm's base;
  - every pose of the place (with its orientation goal) is checked for reachability with that grasp; the grasp
    with the least wrist roll wins.
  Then grasps (centring close, small lift).
- **Ends:** held, or after `retries` misses. **Check:** the jaw encoder (it stopped on the part) and the tracking
  error. On a miss it puts the part back down, opens, folds away, looks again (the part of the same kind nearest to
  where it was) and tries from the other side.
- **Labels:** `'perception'` (not found again), `'unreachable'` (no grasp reaches all the place's poses),
  `'grasp_miss'`.
- `held.plan.info`: `turn` (the carry's turn for the orientation goal), `target` (xy for the part's body).
- `ref_z`: the height of the part's reference point, if you know it better than the library (by default: 0 for parts
  on the table, the plate's underside for a lid).
- `place` may also be a `SlotPlace` (from `place_in_slot`) or a `PourPlan` (from `pour_plan`): the grasp is then
  chosen for the insertion or the pour (see below).
- grab_options (v2's `pick`): `lift=0.015`, `close_s=0.5`, `check_before_lift=False`, `track_max=0.006` (None:
  do not judge by the tracking error, e.g. a part that hangs), `set_down=0.002`. For a `lid` (held by its knob,
  it hangs) the defaults are `track_max=None`, `check_before_lift=True`, `close_s=0.4`.

`put(r, held, place, wait=0.3, relax=False, compliant=False, search_axis=None)` → `None` or `'dropped'`
- **Needs:** a part held by `pick_for` for this place.
- **Does:** up, across at the place's hover height (over its obstacles), turning to the orientation goal; checks
  the part is still in the jaw; lowers it at the place's descent speed to its set-down height; waits `wait` s;
  opens, rises above the part's top and folds the arm away. `relax=True`: first stop pushing (after an insertion).
  `compliant=True`: the descent gives way sideways and stops if held up (for a fit with play: it slides into a
  lead-in). `search_axis` (a unit xy vector): if held up, back up and retry shifted along it (an insertion into a
  slot you can only see roughly).
- **Ends:** with the arm folded. **Check:** `check_holding` after the carry (logged), the lowering's own log
  (`seated`, offset; `seated` is None for a plain descent). **Label:** `'dropped'`.

### Inserting into a slot

`place_in_slot(board, part, thickness=None, align=None, profile=None, T=None, verify=True)` → `SlotPlace`
- **Needs:** `board`: a `board` part whose slot is seen in its top edge (`board.slot` not None, else `ValueError`);
  `part`: a board standing on the table whose slot opens at its bottom edge.
- **Does:** with `pick_for(r, part, sp)`: grips the part near its top edge, off centre (fingers clear of `board`),
  jaws across its faces, every pose of the insertion reachable. With `put(r, held, sp)`: lifts it straight up,
  carries it above the slot turned across `board` (90 degrees), holds it `align` above its seat, looks again and
  corrects the offset, goes down (`profile` = (s, h_over_h0), its shape; `T` its duration, s) giving way sideways
  and searching along `board`'s axis if held up, until its bottom edge reaches the table; releases; with `verify`,
  checks the crossing with the camera and straightens it if it turned.
- `thickness`: the boards' thickness (give the task's value). `align`: default the board's height.
- **Ends:** with the arm folded. **Check:** `aligned`, `put` (`held_up`, `searches`), `crossing` events.
  **Label** (from `put`): `'dropped'`. The camera check after the release is logged (`crossing`), not judged.

### Pouring

`pour_plan(source, target, peak_deg=None, profile=None, T=None, lip_above=0.025, lip_out=0.6)` → `PourPlan`
- **Needs:** two `cup` parts: `source` (holds what is poured) and `target`.
- **Does:** with `pick_for(r, source, pp)`: grasps the cup at mid-height, jaws closing tangentially, on the side and
  with the largest peak tilt for which the whole pour is reachable. With `pour_into(r, held, pp)`: lifts the cup,
  carries its lip over the target (`lip_above` m above its rim, `lip_out` target radii from its axis, on the arm's
  side), tilts about the lip with `profile` = (s, tilt_over_peak) over `T` s (default: up in the first third, hold,
  back in the last third, 5 s) up to `peak_deg` (default: the largest of 100, 98, ... 92 deg the arm can reach),
  comes back upright and returns to carry height above where the cup stood. Then put it down:
  `put(r, held, place_at(source.center))`.
- **Ends:** `pour_into` returns None with the cup held upright. **Check:** the `poured` event (peak, time, tracking).

`check_in(r, kind, place, within=0.03)` → `dict(ok, offset_mm)`: looks again; is a part of that kind within
`within` m of the place's xy? Logged. (A lid or a cup changes kind when a lid comes off: a pot with its lid is a
`lid`, the open pot a `cup`.)

## Watching what happens

- `with step(r, 'name') as s:` logs a phase (begin, end, sensors); `return s.fail(label, **values)` records and
  returns a failure label; `s.note(**values)`.
- `r.log(event, **values)`: your own events. Together with the library's events (`see`, `pick_for`, `pick`,
  `put`, `check_holding`, `check_in`, move warnings) they are the trace you get back after a test run. It never
  shows the simulator's true positions.
- `check_holding(r, held)` → `dict(ok, gap_mm, ...)`; `sensors(r)`.

## Video numbers and time

- `TIME_SCALE` (2.0): this arm runs a person's phases at half speed; multiply a video duration by it.
- `video_seconds(sk, frame0, frame1)`: seconds between two video frames at this arm's pace.
- `curve(s, v, lo=None, hi=None)`: a video profile as a function of u in [0, 1].

## Lower level (library v2, all available)

Use these only when the parts above cannot say what the task needs.
- Perception: `objects(P)`, `nearest(objs, xy, max_dist)`, `fit_rim(P, r.rng, r_range)`, `top_feature(P, ...)`,
  `find_boards(P)`, `find_open_containers(P, r.rng)`, `rgb, P = r.look(roi)`.
- Grasping: `plan_grasp(r, center, width, top, z=None, floor=0.0, ref=None, az=None, later=(), ...)`, `pose(p,
  turn=0, loose=False, tol=0.003)`, `pick(r, find, retries=2, ...)`, `grab(r, plan)`, `grasp_z(top, floor)`,
  `azimuths(xy, ...)`.
- Moving a held part: `carry(r, held, p, turn=None, height=None, clear=(), margin=0.01)`, `move_object(r, held, p,
  turn=None, T=None, speed=0.08)`, `follow_object(r, held, s, X, T, turn=None)`, `keep_above(X, regions)`,
  `video_path(...)`, `tilt_pose(at, theta, local, side)`, `lower(r, held, p, turn=None, speed=0.02, profile=None,
  compliant=False, search_axis=None)`, `let_go(r, held, relax=False, up=0.03, to=None, home=True)`,
  `free_spot(r, center, dist, z, P=None, clear_r=0.0)`.
- Held part: `held.where(r)` (its reference point now), `held.tcp_for(p, turn)`, `held.plan` (`az`, `R`, ...).
- Robot: `r.t`, `r.q`, `r.tcp()`, `r.gap()`, `r.reach(p, R)`, `r.move_line(p, R, T)`, `r.lift(dz, R, T)`,
  `r.hold(T)`, `r.open(gap)`, `r.home()`, `r.show(rgb, polys, texts)`.
- Geometry: `topdown_R(az)`, `rot(axis, a)`, `wrap(a)`, `radial(xy)`, `tangent(xy)`, `circle_pts(c, r, z)`,
  `min_jerk(s)`. Constants: `PAD_HALF_H` (0.0165), `MAX_GRASP_WIDTH` (0.08), `HOME`, `WORKSPACE`.

Return only `None` or a string label from `run`.

## Example (a part into a tray)

```python
from lib3 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        part, tray = sc.find('block'), sc.find('tray')
        if part is None or tray is None:
            return s.fail('perception')
    dest = place_in(tray, part, floor=0.004)
    with step(r, 'pick') as s:
        held, why = pick_for(r, part, dest)
        if held is None:
            return s.fail(why)
    with step(r, 'put') as s:
        why = put(r, held, dest)
        if why:
            return s.fail(why)
    check_in(r, 'block', dest)
    return None
```
