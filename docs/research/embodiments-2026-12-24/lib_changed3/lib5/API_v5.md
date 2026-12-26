# Action library v5: reference for writing SO-101 task programs

A task program is one Python module with a function `run(r, sk, **options)`. It receives:

- `r`: the robot: an SO-101 arm (5 axes) with joint encoders, a gripper with one fixed and one moving jaw, and a
  fixed, calibrated depth camera looking down at the table;
- `sk`: numbers measured from a video of a person (listed in the task description, when the task gives them).

It returns `None` when it has done the task, or a short failure label (`'perception'`, `'unreachable'`,
`'grasp_miss'`, `'dropped'`, ...): a string, or a `Why` that the library gave (a string with a `.detail`). The program knows the scene only from what the library sees and the robot's
sensors.

```python
from lib5 import *        # everything below (and the lower-level v2 names at the end)
```

## The idea

The library does the geometry; the program makes the task's decisions. v5 has two layers:

- **task-level helpers** that do a whole placing or pouring (`place_in`, `place_on`, `place_in_slot`, `pour_plan`,
  `place_in_gap`, ...), and
- **generic primitives** they are built from, for tasks the helpers do not cover: seeing without the robot,
  geometric queries (`outline_circle`, the `disc` and `rack` records), an edge pinch (`at='edge'`), turning the held
  part about a horizontal axis (`reorient`), looking at the part in the jaws (`look_held`), lowering a part with
  compliance (`lower`, `r.insert`). A program can combine them freely.

New in v5 (each described below):
- a part keeps its **identity** from look to look (`part.id`, `==`, `scene.get(part)`), also after `put` moved it;
  a part standing on another (a **stack**) is seen as two parts (`upper.on` is the lower one);
- a block whose top face has straight sides (or is round) has a **`box`**: its top face's exact sides, yaw and
  symmetry; `orient=('faces', az)` lines its sides up with `az`; `pick_for` closes the jaws square to its faces;
- **holes** in a part's top face: `openings`, `fits`, `place_in_opening` (a piece through the hole it fits);
- things that **stick out of a part's side** (`protrusions`: a knob, a handle) and **sliding** the part by one
  (`slide`: pull a drawer out, push it back in);
- failure labels are **`Why`** strings with a `.detail` (what failed, where, by how much, what to change), and
  number arguments are **range-checked** (a value in cm where metres are wanted, or in degrees where radians are,
  raises `ValueError` saying so).

The steps of a program:

1. **See:** `sc = see(r)` gives typed parts. Choose them by kind and relation (`sc.find('cup')`, the tray, the one
   nearest to something).
2. **Say where a part goes:** a `Place` (`place_in(container, part, ...)`, `place_on(base, part, ...)`,
   `place_aside(r, part, dist, ...)`, `place_at(xy, ...)`, `place_in_slot(board, part, ...)`), with an orientation
   goal if the task has one (`orient=('handle', 0.0)`: the handle ends pointing at +x; `orient=('axis', az)`: the
   part's long axis ends along az). Or an action that is not a placing: `pour_plan(source, target, ...)`.
3. **Pick for that place:** `held, why = pick_for(r, part, place)`. The library searches the grasp (side, azimuth,
   height) so that every pose of the place is reachable with it, keeps the jaws clear of handles, and retries from
   the other side after looking again. If `held` is None, `why` is the label (`why.detail` says why).
4. **Put:** `why = put(r, held, place)`: up, across, check it is still held, down at the place's speed, wait, let
   go, fold the arm away.
5. **Check:** `check_in(r, kind, place)` looks again.

For a step no helper does (a part turned on its edge, tipped, levered), use the primitives: e.g. `pick_for` to a
`place_at`, then `reorient`, `look_held`, `lower` / `r.insert`, `let_go`.

A request that cannot work (an orientation goal the part has no feature for, pouring from something that is not a
cup, a board with no slot seen, a list where one part is needed, a vector where an angle is needed) raises
`ValueError` or `TypeError` with a message that says what to use instead: read it in the traceback.

Every function below lists what it **needs**, what it **does**, when it **ends**, how it is **checked** and its
**failure labels**.

## Conventions

- Metres, radians, seconds. World frame: origin at the arm's base on the table, z up; heights are above the table.
- A held part's **reference point** is the middle of its underside (a lid's: the middle of the plate's underside).
  Places say where that point goes.
- The SO-101 grasps from above. Top-down poses near the table are reachable roughly 12-25 cm from the base axis.
- The camera's calibration is off by a few mm and the depth is noisy: positions are typically 2-6 mm off.
- Time limits: 60 s of simulated time per scene (`TimeoutError` past it), 180 s of computing time.
- Failure labels from the library are `Why` objects: a `str` (`why == 'unreachable'`, `return why`) with
  `why.detail`, a sentence saying what failed (e.g. which pose of the place the arm misses, where, and by how much)
  and what to change. `Why(label, detail)` makes one.
- Number arguments are checked against their range: out of range raises `ValueError` with the unit and a usual
  value (e.g. `hover=4` where metres are wanted: "did you give cm?"; an angle over a full turn: "degrees?").

## Seeing

`see(r, roi=VIEW, z_cut=0.10, show=True)` → `Scene`
- **Needs:** the arm folded out of the camera's view (at the start, or after `put` / `let_go` / `r.home()`).
- **Does:** one look; the folded arm's own points are dropped (`drop_robot`); every object on the table becomes a
  `Part` of one kind, from its shape only, tested in the table's order (the first that fits). Things that do not
  reach down to within 3 cm of the table are skipped.

| kind | what it is | extra fields |
|---|---|---|
| `board` | a thin board standing on an edge, at least 1.8 times as tall as it is thick across | `board`: `axis`, `normal`, `center`, `top`, `length`, `gap`, `gap_at`, `slot` (or None) |
| `rack` | a base (footprint at least 8 cm on its short side, walls above 4 cm) with a row of at least 3 evenly spaced thin walls across it: a dish rack, a slotted holder | `rack`: see below |
| `cup` | a round rim (radius 1.2-7.5 cm; at least 60 % of the top band's points within 4 mm of one circle) with a hollow inside: a cup, mug, bowl, pot without its lid | `rim`: `center`, `radius` (wall middle), `outer`, `height`; `handle`: `az` (its direction from the cup's centre), `reach` (beyond the outer wall), or None |
| `lid` | a knob at least 8 mm above a plate more than twice its radius | `knob`: `center`, `radius`, `top`, `base_top` (the plate's top), `base_radius` |
| `disc` | flat and round: top below 3 cm, 6-17 cm across, at least 70 % of its outline on one circle: a plate, a saucer, a coaster | `disc`: `center`, `radius` (outline), `inner_radius` (where its points stop inside: a well's floor can be below the camera's 6 mm cut), `brim` (`radius - inner_radius`), `top` (the brim's height), `profile` (rows `(r, z)`: median height by radius, 1 mm rings), `fit` |
| `tray` | low (top < 4.5 cm), long (> 9 cm) and wider than 4 cm, with no round rim and no knob: a basket, a box | `inside`: `center` (xy, middle of the walls' top band), `size` (xy extent) |
| `block` | anything else | `box` (if its top face has straight sides or is round; see below) |

- **Every `Part` has every one of these attributes** (None where it does not apply): `kind`, `center` (xy; a cup's
  rim centre, a lid's knob centre, a tray's inside middle), `top` (a cup's rim height), `length`, `width`, `axis`
  (xy unit vector of the long side), `az` (its azimuth, rad, in (-pi/2, pi/2]), `normal` (xy unit vector across
  the long side; a board's face normal), `radius` (cup: outer; lid: plate; else half the width), `n` (points), `P`
  (its points), `rim`, `handle`, `knob`, `board`, `inside`, `disc`, `rack` (the records in the table), `slot`
  (board: xy of the slot seen in its top edge), `gap` (board: width of that gap, m). The records read both ways:
  `cup.rim['outer']` and `cup.rim.outer`. The `see` event in the trace prints the same names. A `Part` is one part:
  `scene.all(kind)` is a list, `scene.find(kind)` one part or None. Also: `xyz` (`np.r_[center, top]`), `id`,
  `on`, `box` (below).
- **Identity (`id`):** the same thing keeps its `id` in every later look while it stays where it was, and after
  `put` set it down elsewhere (the highest part at the place gets it). `a == b` compares ids, also across looks;
  `scene.get(part)` is the same thing in this look (or None: moved by something else, or not seen).
- **Stacks:** a part standing on another is split from it: both are parts (the lower one a `block`), and the upper
  part's `on` is the lower part (None for parts on the table).
- **The `box` record** (blocks): the top face fitted with a rectangle (or a circle): `center` (xy), `top`, `size`
  (`(length, width)` of the top face, length >= width), `shape` (`'square'`, `'rect'` or `'round'`), `yaw` (rad: the
  direction of one side's normal), `sym_deg` (90 square, 180 rect, 0 round: turning by it looks the same), `u`, `v`
  (unit xy along the length and the width), `corners`. A block's `center`, `top`, `length`, `width` and `axis` are
  the box's (more exact than the points' spread).
- **The `rack` record:** `center`; `u` (xy unit vector along the row of walls, pointing away from the arm's base),
  `v` (across it); `length` (along `u`), `width`; `wall_top` (the outer walls' top; also the part's `top`), `floor`,
  `fin_top` (the inner walls' top, estimated 1 cm below `wall_top`), `pitch` (wall spacing), `fins` (xy of each
  inner wall), `slots` (xy of the middle of each gap, index 0 nearest the base along `u`), `occupied` (per gap: a
  part already stands in it), `free` (indices of the free gaps, farthest from the base first), `standing` (parts
  standing in it: `fin`, their position along `u` from `center` at the walls' top, and `lean_deg`), `top` (its
  highest points, with what stands in it).
- **Ends:** at once. **Check:** a `see` event in the log lists every part with its measurements.
- `Scene`: `.parts` (largest first), `.all(kind=None)`, `.find(kind=None, near=None, within=None, exclude=())` (the
  largest of that kind, or the nearest to `near` (xy or a Part) within `within` m; `exclude`: a Part or a list of
  Parts, also from an earlier look; None if none), `.get(part)`, `.P`, `.rgb`. A kind not in `KINDS` raises
  `ValueError` (parts are named by shape only: a cube, a cabinet and a marker are all `block`s).
- Parts taller than `z_cut` are cut at that height (the folded arm can sit above them). `roi`: (x0, x1, y0, y1).
- `sc.P_all`: every point of the look with the robot's dropped (no height cut): the background for `look_held`.

`drop_robot(r, P)` → `(P without the robot's own points, how many were dropped)`. Only with the arm folded at
home (else P unchanged): the arm's points could join a part's and move its centre.

`outline_circle(part_or_points, c0=None)` → `Rec(center, radius, fit)` or None: the circle through the outermost
point of each angular sector around the centre (xy); `fit` is the share of those outline points within 5 mm of the
circle (1.0: round). For a part's footprint seen from above, whatever its shape.

`turn_to(part, feature='handle', az=0.0)` → the turn (rad, about the vertical, applied while carrying) that points
the part's feature at azimuth `az`: `'handle'` (a cup's handle), `'axis'` (the part's long axis lies along `az`,
either way round) or `'faces'` (a block's sides line up with `az`: the smallest turn that puts a side's normal on
`az`, by its `box.sym_deg`; e.g. `az` = another block's `box.yaw`, or a square hole's `yaw`). Raises `ValueError` if
the part has no such feature (`'faces'` on a round top needs no turn: `orient=None`).

`across(part)` → the azimuth square to the part's long axis: `orient=('axis', across(a))` makes the held part cross
`a`.

## Places

`Place`: `xy`, `z` (the reference point's height when set down), `hover` (its height for the carry across),
`clear` (`[(xy, radius, top)]` obstacles the carry passes over), `orient` (`(feature, az)` or None), `footprint`,
`descent_speed`, `name`; v5: `compliant` (the descent gives way sideways), `pads_above` (`pick_for` grips this
high on the part), `look` (`put` looks at the hanging part over the place and centres it), `open_to` (how wide the
jaw opens to let go). `place.turn(part)`, `place.target(part)` (xy for the part's body: with `footprint`, shifted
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

`place_at(xy, z=0.0, hover=None, clear=(), orient=None, gap=0.002, descent_speed=0.02, open_to=None)`: a Place on
a surface of height `z` (default the table); `hover` default `z + 0.04`. `open_to`: how wide the jaw opens to let
go (m; default the approach opening, about the part's width + 2.6 cm); in a narrow place (between walls) give the
part's width + 0.006. `put` opens at least 4 mm wider than the jaws hold the part at that moment.

## Picking and putting

`pick_for(r, part, place, at='auto', retries=2, roi=VIEW, ref_z=None, pads_above=None, **grab_options)` →
`(held, None)` or `(None, Why)`
- **Needs:** the part as seen, and the place it will go to.
- **Does:** plans a top-down grasp:
  - `at='rim'` (or `'top'`, `'high'`): pads near the top, as a person holding a cup at its rim; `'auto'`/`'mid'`:
    mid-height;
  - azimuth: jaws square to a handle; across a long part's short side; a block with a `box`: the jaws close
    across a pair of its faces (square to them, within 10-20 degrees); otherwise around the direction from the
    arm's base;
  - every pose of the place (with its orientation goal) is checked for reachability with that grasp; the grasp
    with the least wrist roll wins.
  Then grasps (centring close, small lift). If the last look saw a part (other than this one) standing taller than
  the grasp's approach, the arm first goes above the grasp at a safe height, so it does not sweep low over it.
- **Ends:** held, or after `retries` misses. **Check:** the jaw encoder (it stopped on the part) and the tracking
  error. On a miss it puts the part back down, opens, folds away, looks again (the part of the same kind nearest to
  where it was) and tries from the other side.
- **Labels:** `'perception'` (not found again), `'unreachable'` (no grasp reaches all the place's poses;
  `.detail` names the pose, where it is and how far the arm misses it), `'too_wide'` (wider than the jaw opens),
  `'grasp_miss'`.
- `pads_above`: the pads' lower edge this far (m) above the part's bottom (default: the place's `pads_above`, else
  the usual mid-height grasp), e.g. to keep the pads above a hole's rim while the part goes in.
- `at='edge'` (a `disc` only, else `ValueError`): an edge pinch across its brim, as a person picks up a plate: the
  gripper points down at the brim's point on the side away from the base, the fixed pad inside the well against its
  wall 2 mm below the brim's top, the moving pad outside the rim. The part then hangs from its edge and can be turned
  with `reorient` (e.g. stood up on its edge). The default grab options become `set_down=0.003`, `track_max=None`.
- `held.plan.info`: `turn` (the carry's turn for the orientation goal), `target` (xy for the part's body),
  `height` (the part's top above its reference point), `tilt` (the hand's pitch now, set by `reorient`).
- `ref_z`: the height of the part's reference point, if you know it better than the library (by default: 0 for parts
  on the table, the plate's underside for a lid).
- `place` may also be a `SlotPlace` (from `place_in_slot`), a `PourPlan` (from `pour_plan`) or a `GapPlace` (from
  `place_in_gap`): the grasp is then chosen for the insertion, the pour or the stand-up (see below).
- grab_options (v2's `pick`): `lift=0.015`, `close_s=0.5`, `check_before_lift=False`, `track_max=0.006` (None:
  do not judge by the tracking error, e.g. a part that hangs), `set_down=0.002`. For a `lid` (held by its knob,
  it hangs) the defaults are `track_max=None`, `check_before_lift=True`, `close_s=0.4`.

`put(r, held, place, wait=0.3, relax=False, compliant=False, search_axis=None)` → `None` or `Why('dropped')`
- **Needs:** a part held by `pick_for` for this place.
- **Does:** up, across at the place's hover height (over its obstacles), turning to the orientation goal; checks
  the part is still in the jaw; lowers it at the place's descent speed to its set-down height; waits `wait` s;
  opens, rises (above the part's top, and at least as high as it came in over the place) and folds the arm away;
  the part keeps its `id` at the place. `relax=True`: first stop pushing (after an insertion). A place with `look`
  (from `place_in_opening`): over the place, first looks at the hanging part and moves it over the place's middle.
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
- `held.plan.info['peak']`: the largest tilt (rad) for which the whole pour was found reachable with this grasp (for
  a pour of your own with `reorient`).

## Turning the held part

The SO-101 has 5 axes: a held part can be tilted only by pitching the wrist, about the horizontal axis square to
the arm's vertical plane (the plane through the base and the hand). `reorient` does that for any held part.

`reorient(r, held, angle, pivot='grip', to=None, profile=None, T=None, arrive=1.0, keep_above=None, clear=(),
tilt0=None)` → `None`, `'unreachable'` or `'dropped'`
- **Needs:** a part held by `pick_for` (lifted clear of what it could hit).
- **Labels** are `Why`s: `.detail` says which pose is off and by how much.
- **Does:** pitches the hand to `angle` (rad, measured from the grasp's top-down pose: 0 = as grasped, pi/2 = the
  hand horizontal, pointing away from the base; > 0 turns the part's top towards the base), about `pivot`, while the
  pivot moves to `to`:
  - `pivot`: `'grip'` (the TCP), `'lip'` (the held part's top-edge point nearest the base: where a cup pours or a
    part tips over when the angle is positive) or a world point (x, y, z) on the part;
  - `to`: where the pivot goes (xyz; default: where it is). It has arrived once the turn has reached `arrive`
    (0-1) of its largest value, and goes back if the profile turns back before that;
  - `profile`: `(s, fraction_of_angle)` over the motion, e.g. `([0, .3, .7, 1], [0, 1, 1, 0])` = turn, hold, turn
    back (default: one smooth turn to `angle`); `T`: its duration (s; default 1.2 s per 45 degrees, at least 1.5 s).
    Where the pivot moves, it moves no faster than `V_CARRY`;
  - `keep_above`: the part's lowest point stays above this height (the turn waits for the lift);
  - `clear`: obstacles `[(xy, radius, top)]` that the part and the hand stay 8 mm above;
  - `tilt0`: the pitch now (default: as held; `reorient` records it in `held.plan.info['tilt']`).
- **Ends:** where the profile ends (with the default profile: turned to `angle`, still held).
- **Check:** the whole motion is solved before it starts: `'unreachable'` if any pose is off by more than 4 mm or
  3.4 degrees, or the turn cannot finish above `keep_above` (nothing has moved then). `'dropped'` if the jaw lost
  the part. Logs `reorient` (angle, end, time, tracking).
- The part's shape in the hand is known from its points as seen before the grasp, shifted by where the jaws
  actually closed.

## Looking at the held part

`look_held(r, held, near, axis, before, box=(0.045, 0.075), z_min=0.0, roi=VIEW)` → `Rec` or None
- **Needs:** the hand still, with the part hanging below the jaws in the camera's view; `before`: an earlier look's
  points with the part elsewhere (e.g. `sc.P_all` from the first `see`), as the background.
- **Does:** one look; keeps the points that are new since `before`, within `box` (half sizes along `axis` and
  across it, m) of `near` (xy), below the jaws and above `z_min`. Fits the face nearest the base along `axis` (a
  unit xy vector) as a line `front + slope * z`.
- **Returns:** `Rec(z_low` (its lowest point's height), `lean` (rad: that face's tilt from vertical, > 0 leaning
  away along `axis`), `front` (along `axis` from `near`, at z = 0), `slope`, `across` (the middle of its bottom
  across `axis`, from `near`), `n` (points), `Q` (the points)`)`, or None if fewer than 40 points or too few heights
  are seen. Logs `look_held`.
- Use it to correct a lean or an offset (`reorient` by `-lean`, a `r.move_line` by the offset) before a tight
  descent.

## A thin part into a gap between walls

`place_in_gap(holder, part, index=None, enter_clear=0.53, hover_clear=0.114, descent_speed=None, wait=None,
look=True)` → `GapPlace`
- **Needs:** `holder`: a `rack` part with a free gap (else `ValueError`); `part`: a `disc` lying flat on the table
  (a board goes into a board's slot with `place_in_slot`).
- **Does:** with `pick_for(r, part, gp)`: an edge pinch (`at='edge'`) at the side for which the standing poses over
  the gap are reachable, trying the free gaps farthest first (the hand then never reaches over a part already
  standing there), and swings out from home inside the holder's near edge. With `put(r, held, gp)`: takes a
  background look, stands the part up on its edge while lifting it (`reorient` about the grip to pi/2, its lowest
  point kept 1.5 cm off the table), carries it on an arc over the holder (its bottom `enter_clear` part diameters
  above the walls), goes down above the gap (bottom `hover_clear` diameters above the inner walls), looks at the
  hanging part twice (`look_held`) and corrects its lean and its offset along and across the row, goes down into the
  gap at `descent_speed` giving way sideways and searching along the row if held up, waits `wait`, stops pushing,
  opens, steps the inner pad off the part, backs out towards the base, rises and folds the arm away.
- `index`: a gap of your choice (`holder.rack.slots[index]`, 0 nearest the base; `ValueError` if occupied).
  Defaults: `descent_speed` 0.067 / `TIME_SCALE` m/s, `wait` 0.55 * `TIME_SCALE` s, the clearances from people
  putting dishes in a rack. Give the task's video numbers when it has them.
- **Ends:** with the arm folded. **Check:** `pick_for` (`gap`), `reorient`, `look_held`, `put` (`gap`, `held_up`,
  `searches`) events. **Labels:** `'unreachable'`, `'dropped'`.

`check_in(r, kind, place, within=0.03)` → `dict(ok, offset_mm)`: looks again; is a part of that kind within
`within` m of the place's xy? Logged. (A lid or a cup changes kind when a lid comes off: a pot with its lid is a
`lid`, the open pot a `cup`.)

## Holes in a top face

`openings(part, min_size=0.008)` → list of `Rec`, largest first (empty if none)
- **Needs:** a part with a top face (a `block`; e.g. a box's lid with holes, a shape sorter, a pegboard).
- **Does:** finds every region inside the top face where the camera sees no top surface. Each: `center` (xy), `xyz`
  (center at the top's height), `shape` (`'round'`, `'square'`, `'rect'` or `'other'`), `size` ((length, width),
  m), `width` (the most that passes: a round hole's diameter, a square's side, a rect's short side), `yaw` (rad, a
  side's direction; 0 for round), `sym_deg`, `area`, `floor` (height seen inside, or None).
- Holes are measured to about 1-2 mm; pieces to about 1-3 mm.

`fits(part, opening, margin=0.001)` → True if the part, standing as it is, passes straight down through the
opening: a round part by its diameter; a square or rect top through a square/rect hole by its sides (turned to line
up), through a round hole by its diagonal.

`place_in_opening(holder, opening, part, depth=0.009, hover=0.008, descent_speed=0.02, look=True)` → `Place`
- **Needs:** `opening` from `openings(holder)`, a part that `fits` it (else `ValueError`).
- **Does:** a Place over the opening: carried over the holder with its bottom `hover` above the holder's top,
  turned to line up with a square or rect hole (`orient=('faces', opening.yaw)`), lowered (giving way sideways at the
  hole's edge) until its bottom is `depth` below the holder's top, then let go (it drops in). `look`: over the
  opening, `put` looks at the hanging part (its side below the pads) and centres it over the opening (twice at
  most). `pick_for(r, part, place)` grips it high enough that the pads stay above the hole's rim.
- Use with `pick_for` and `put` as any Place. **Check:** `held_look` events (the offset measured), `put`.

## Sliding a part by a feature on its side

`protrusions(part, min_reach=0.006)` → list of `Rec`, largest first (empty if none)
- **Needs:** a part with a `box` (else `ValueError`).
- **Does:** finds what sticks out of the part's sides below its top (a drawer's knob, a handle, a tab): `center`
  (xy of its middle), `base` (xy where it leaves the face), `normal` (xy unit vector out of that face), `az`,
  `reach` (how far it sticks out), `width` (along the face), `top`, `bottom`, `z` (its middle's height), `xyz`, `n`.

`slide(r, part, feature, distance, speed=0.03, stop_lag=0.003, look=True, roi=VIEW)` → `(Rec, None)` or `(None, Why)`
- **Needs:** `feature` from `protrusions(part)` (or the `feature` a previous `slide` returned), the arm folded.
- **Does:** looks again and finds the feature near where it was given (it may have moved since); comes in from
  above; grasps it with the jaws closing along the face (pads centred on it, clear of the face); moves it
  `distance` m along its normal (> 0 pulls it out, < 0 pushes it in) at `speed`, in 4 mm steps, straight along
  that normal; stops early at resistance (the hand lags more than `stop_lag` and stops
  advancing: an end stop, or something blocking); steps the fixed pad off, rises clear above the part's top and
  folds the arm away. With `look`, looks again and finds the feature where it ended up (letting go can move a
  drawer by up to a centimetre).
- **Returns:** `Rec(moved` (m along the normal, + = out: where the feature is seen afterwards; without `look`, how
  far the hand moved), `hand_moved`, `stopped` (`'distance'` or `'resistance'`), `direction` (xy), `feature` (where
  it is now: pass it to the next `slide`), `part` (the part in the new look, or None), `part_shift` (how far the
  part's far side moved, m), `scene` (the new look)`)`.
- **Labels:** `'grasp_miss'`, `'unreachable'` (from the grasp of the feature). **Check:** `slide_refind`, `slide`
  (`moved_mm`, `stopped`, per-step lag), `slide_look` events.
- To push it fully back in, give a distance a little beyond how far it is out (`-(out.moved + 0.01)`): it stops at
  the end stop.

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
- Seeing: `drop_robot(r, P)`, `outline_circle(...)` (above); `point(x, name)` (checks an xyz argument).
- Moving a held part: `carry(r, held, p, turn=None, height=None, clear=(), margin=0.01)`, `move_object(r, held, p,
  turn=None, T=None, speed=0.08)`, `follow_object(r, held, s, X, T, turn=None)`, `keep_above(X, regions)`,
  `video_path(...)`, `tilt_pose(at, theta, local, side)`, `lower(r, held, p, turn=None, speed=0.02, profile=None,
  compliant=False, search_axis=None)`, `let_go(r, held, relax=False, open_to=None, step_off=0.0, up=0.03, to=None,
  home=True)` (`step_off`: move the fixed pad this far straight off the part before rising),
  `free_spot(r, center, dist, z, P=None, clear_r=0.0)`.
- Held part: `held.where(r)` (its reference point now), `held.tcp_for(p, turn)`, `held.plan` (`az`, `R`, ...).
- Robot: `r.t`, `r.q`, `r.tcp()`, `r.gap()`, `r.reach(p, R)`, `r.move_line(p, R, T)`, `r.lift(dz, R, T)`,
  `r.hold(T)`, `r.open(gap)`, `r.home()`, `r.show(rgb, polys, texts)`, `r.follow(p_fn, R_fn, T, w_rot=1.0)` (a path
  of TCP positions and orientations over u in [0, 1]), `r.insert(xy, z_from, z_to, T, R, h_fn, search_axis)` (a
  compliant descent: gives way sideways, stops if held up, retries shifted along `search_axis`; returns `(seated,
  offset, worst, searches)`), `r.relax(R, effort)`, `r.servo_effort()`, `r.ik(p, R, q0)`, `r.fk(q)`.
- Geometry: `topdown_R(az)`, `rot(axis, a)`, `wrap(a)`, `radial(xy)`, `tangent(xy)`, `circle_pts(c, r, z)`,
  `min_jerk(s)`. Constants: `PAD_HALF_H` (0.0165), `MAX_GRASP_WIDTH` (0.08), `HOME`, `WORKSPACE`.

Return only `None` or a string label from `run`.

## Example (a part into a tray)

```python
from lib5 import *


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
