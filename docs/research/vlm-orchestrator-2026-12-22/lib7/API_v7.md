# Action library v7: reference for writing SO-101 task programs

A task program is one Python module with a function `run(r, sk, **options)`. It receives:

- `r`: the robot: an SO-101 arm (5 axes) with joint encoders, a gripper with one fixed and one moving jaw, and a
  fixed, calibrated depth camera looking down at the table;
- `sk`: numbers measured from a video of a person (listed in the task description, when the task gives them).

It returns `None` when it has done the task, or a short failure label (`'perception'`, `'unreachable'`,
`'grasp_miss'`, `'dropped'`, ...): a string, or a `Why` that the library gave (a string with a `.detail`). The program knows the scene only from what the library sees and the robot's
sensors.

```python
from lib7 import *        # everything below (and the lower-level v2 names at the end)
```

## The idea

The library does the geometry; the program makes the task's decisions. Two layers:

- **task-level helpers** that do a whole action: place (`place_in`, `place_on`, `place_at`, `place_aside`: a free spot, `place_beside`: a
  set gap between two parts, `place_across`: a plank over two supports), put a piece through a hole it fits (`openings`, `fits`,
  `place_in_opening`), a board into a board's slot (`place_in_slot`), a plate into a rack (`place_in_gap`), pour (`pour_plan`), **push** a
  part over the table (`push`), **turn** a knob (`turn`), **slide** a part by a knob on its side (`slide`: a drawer), say how a part can be
  held (`grips`);
- **the general step for a part that is bound to something** (it slides on a track, it turns on a hinge) or has to be stood up on its end: say its
  path, `move_along(r, along_track(...))`, `move_along(r, about_hinge(...))`, `place_upright(...)`: the library searches the grasp, the
  hand's lean and the way out together for the whole path;
- **generic primitives** for what neither does: `outline_circle`, the parts' records, an edge
  pinch (`at='edge'`), `reorient` (turn the held part about a horizontal axis), `look_held`, `lower`, `r.insert`, `let_go`,
  `r.move_line`. Combine them freely.

It keeps track of each part's **identity** from look to look (`part.id`, `scene.get(part)`), also after `put` or `push` moved it, of what stands
**on** what (`part.on`), and of the neighbours: `pick_for` keeps the fingers off them, `put` carries over them and refuses a taken place.

The steps of a program:

1. **See:** `sc = see(r)` gives typed parts. Choose them by kind and relation (`sc.find('cup')`, the tray, the one
   nearest to something, its colour: `sc.find('mark', color='red')`).
2. **Say where a part goes:** a `Place` (`place_in(container, part, ...)`, `place_on(base, part, ...)`, `place_aside(r, part)`, ...), with an
   orientation goal if the task has one (`orient=('handle', 0.0)`: the handle ends pointing at +x; `orient=('axis', az)`: the part's long
   axis ends along az). Or an action that is not a placing: `push(...)`, `turn(...)`, `slide(...)` (each does the whole action and looks
   again), `pour_plan(source, target, ...)`; or a path: `move_along(r, path)`.
3. **Pick for that place:** `held, why = pick_for(r, part, place)`. The library searches the grasp (side, azimuth,
   height) so that every pose of the place is reachable with it, keeps the jaws clear of handles, and retries from
   the other side after looking again. If `held` is None, `why` is the label (`why.detail` says why).
4. **Put:** `why = put(r, held, place)`: up, across, check it is still held, down at the place's speed, wait, let
   go, fold the arm away.
5. **Check:** `check_in(r, kind, place)` looks again.

A request that cannot work (an orientation goal the part has no feature for, a list where one part is needed, a value in cm or degrees)
raises `ValueError` or `TypeError` with a message that says what to use instead: read it in the traceback.

## Conventions

- Metres, radians, seconds. World frame: origin at the arm's base on the table, z up; heights are above the table.
- A held part's **reference point** is the middle of its underside (a lid's: the middle of the plate's underside).
  Places say where that point goes.
- The SO-101 grasps from above. Top-down poses near the table are reachable roughly 12-25 cm from the base axis.
- The camera's calibration is off by a few mm and the depth is noisy: positions are typically 2-6 mm off.
- Time limits: 60 s of simulated time per scene (`TimeoutError` past it), 180 s of computing time.
- Failure labels from the library are `Why` objects: a `str` (`why == 'unreachable'`, `return why`) with `why.detail`, a sentence saying what
  failed, where, by how much, and what to change.
- **Points:** where a point is asked for you can give (x, y, z), (x, y) (at the height the hand or the part has now), a Place or a Part.
- **Two results:** calls that can fail return a pair: `held, why = pick_for(...)`, `res, why = slide(...)`. Check it before you use the first.
- Arrays: a 2-D direction `u` is `np.r_[u, 0]` in 3-D; `np.r_[p_xy, z]` makes a point from an xy and a height.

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
| `lid` | a knob at least 8 mm above a plate more than twice its radius | `knob`: `center`, `radius`, `top`, `base_top` = `base` (the plate's top), `base_radius`; `open`: 0 when it is shut, else how far it was swung up (rad) |
| `disc` | flat and round: top below 3 cm, 4.5-17 cm across, at least 70 % of its outline on one circle: a plate, a saucer, a coaster | `disc`: `center`, `radius` (outline), `inner_radius` (where its points stop inside), `brim` (`radius - inner_radius`), `top` (the brim's height), `profile` (rows `(r, z)`), `fit` |
| `tray` | open on top: low and long with no round rim and no knob (a basket), or a box with a large opening | `inside`: `center` (xy, the opening's middle), `size` (its two sides, m), `floor` |
| `block` | anything else, also a wide flat slab, a big closed box, a long round part lying on its side | `box` (if its top face has straight sides or is round; see below); `rod` (a long round part lying down: a candle, a can, a pen): `a`, `b` (xy of its two ends; `b` is the thinner one), `u` (unit xy from a to b), `radius`, `length` |
| `wall` | one straight thin wall of a low fence of two or three (an L, a U): each wall is a part of its own | `box` |
| `knob` | a small raised grip on a flat top (a stove's, a radio's); `on` is the part it sits on | `pointer`: `az` (rad: where its nose points), `seen` (False: worked out, not seen), or None if it could not be told; `grip`: `az` (of the bar), `length`, `thickness`, `top`, `base` |
| `mark` | a patch of another colour on a flat top (a burner, a painted dot); `on` is the part it is on; `length` is its diameter | - |

- **Every `Part` has every one of these attributes** (None where it does not apply): `kind`, `center` (xy; a cup's
  rim centre, a lid's knob centre, a tray's inside middle), `top` (a cup's rim height), `length`, `width`, `axis`
  (xy unit vector of the long side), `az` (its azimuth, rad), `normal` (xy unit vector across
  the long side; a board's face normal), `radius` (cup: outer; lid: plate; else half the width), `n` (points), `P`
  (its points), `rim`, `handle`, `knob`, `board`, `inside`, `disc`, `rack` (the records in the table), `slot`
  (board: xy of the slot seen in its top edge), `gap` (board: width of that gap, m), `base` (the height of its underside: 0 on the table). The records read both ways:
  `cup.rim['outer']` and `cup.rim.outer`. Also: `xyz` (`np.r_[center, top]`), `id`,
  `on`, `box` (below), `color` (one of `COLORS`: black, grey, white, red, orange, yellow, green, blue, purple, pink, brown,
  beige: the name nearest to its median colour, and light or shadow can shift it by one name), `rgb`.
- **Identity (`id`):** the same thing keeps its `id` in every later look, also where `put` set it down. `a == b` compares ids, also
  across looks; `scene.get(part)` (or `scene.get(part.id)`) is the same thing in this look, or None: moved by something else, or not
  seen. After a lid is lifted, the thing under it is a new part.
- **Stacks:** a part standing on another is split from it: both are parts (the lower one a `block`), and the upper
  part's `on` is the lower part (None for parts on the table). A knob or a mark on a flat top is a part too (`on`: the
  slab). A place on a mark is a place on the slab there: `place_on(mark, part)`.
- **Touching parts** are seen as one only if they touched from the start.
- An open box (four walls) is a `tray` whose `box` has its sides; `inside['floor']` is the floor's height seen in it. What lies in it is a part of its own.
- **The `box` record** (blocks): the top face fitted with a rectangle (or a circle): `center` (xy), `top`, `size`
  (`(length, width)` of the top face, length >= width), `shape` (`'square'`, `'rect'` or `'round'`), `yaw` (rad: the
  direction of one side's normal), `sym_deg` (90 square, 180 rect, 0 round: turning by it looks the same), `u`, `v`
  (unit xy along the length and the width), `corners`. A block's `center`, `top`, `length`, `width` and `axis` are
  the box's (more exact than the points' spread).
- **The `rack` record:** `center`; `u` (xy unit vector along the row of walls, away from the arm's base), `v` (across it), `length`, `width`, `wall_top`,
  `fin_top` (the inner walls' top), `floor`, `pitch`, `fins` (xy), `slots` (xy of each gap's middle, 0 nearest the base), `occupied` (per gap), `free`.
- The `see` event in the trace lists every part with its measurements.
- `Scene`: `.parts` (largest first), `.all(kind=None, color=None, exclude=())` (a list), `.find(kind=None, near=None, within=None, exclude=(),
  color=None)` (one part, the largest of that kind, or the nearest to `near` (xy or a Part) within `within` m; `exclude`: a Part or a list
  of Parts, also from an earlier look; None if none), `.get(part)`, `.P`, `.rgb`. Parts are named by shape only: a cube, a cabinet and a
  marker are all `block`s.
- Parts taller than `z_cut` are cut at that height (the folded arm can sit above them). `roi`: (x0, x1, y0, y1).
- `sc.P_all`: every point of the look with the robot's dropped (no height cut): the background for `look_held`.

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

`Place`: `xy`, `z` (the reference point's height when set down), `hover` (its height for the carry across; out of the arm's reach, `pick_for`
lowers it as far as needed, to no less than 5 mm above what it passes over: event `carry_lower`),
`clear` (`[(xy, radius, top)]` obstacles the carry passes over), `orient` (`(feature, az)` or None), `footprint`,
`descent_speed`, `name`; `compliant` (the descent gives way sideways), `pads_above` (`pick_for` grips this
high on the part), `look` (`put` looks at the hanging part over the place and centres it), `open_to` (how wide the
jaw opens to let go). `place.turn(part)`, `place.target(part)` (xy for the part's body: with `footprint`, shifted
so that body and feature are centred on `xy` together), `place.poses(part)`.

`place_in(container, part, floor=None, gap=0.002, clear_over=0.02, orient=None, footprint=True, descent_speed=0.02, hover=None)`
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

`place_aside(r, part, dist=None, z=0.0, avoid=(), ...)` → Place or None
- **Needs:** the part as seen.
- **Does:** finds a free, reachable spot on the table near the part: its own outline is checked against everything seen in
  the last look or put down since. It ends at least 1.2 cm from its neighbours, 2.5 cm if there is room. `dist`: about how far
  from where it is now (default: as near as there is room). `avoid`: places to keep free for later (xy points, Parts or
  Places). `z`: the height of the part's underside when it rests there (0 = on the table; a lid that stands on its skirt: the
  skirt's depth).
- **Ends:** at once; logs `place_aside`. None if no spot fits.

`place_beside(r, base, part, gap=0.03, az=None, align=True, avoid=())` → Place or None
- **Does:** a Place on the table beside `base` with `gap` m free between the two parts (between their facing sides, not their
  middles). `az`: the direction from `base` to the part (rad; None: the library takes the direction with the most room that the
  arm reaches). `align`: the part's sides end parallel to `base`'s. None if the arm reaches no such free spot.

`place_across(a, b, part, gap=0.001, descent_speed=0.02)` → Place
- **Does:** a long `part` (a plank) laid across the tops of `a` and `b`: along the line between them, its middle over the
  middle. Raises `ValueError` if it is too short to rest on both, saying by how much: move them closer first.
- After moving `a` or `b`, use the parts of a new look (`sc = see(r)`; `sc.get(a)`).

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
  Then grasps (centring close, small lift).
- **Ends:** held, or after `retries` misses. **Check:** the jaw encoder (it stopped on the part) and the tracking
  error. On a miss it puts the part back down, opens, folds away, looks again (the part of the same kind nearest to
  where it was) and tries from the other side.
- **Labels:** `'occupied'` (the place is taken: `.detail` names what stands there and the nearest free spot),
  `'perception'` (not found again), `'unreachable'` (no grasp reaches all the place's poses;
  `.detail` names the pose, where it is and how far the arm misses it), `'too_wide'` (wider than the jaw opens),
  `'grasp_miss'`.
- A `tight_place` event in the trace: less than 8 mm are free between the place and a neighbour, so the hand or the part may
  push or topple it. Leave 2 cm or more where the task allows it.
- `pads_above`: the pads' lower edge this far (m) above the part's bottom (default: the place's `pads_above`, else
  the usual mid-height grasp), e.g. to keep the pads above a hole's rim while the part goes in.
- `at='edge'` (a `disc` only): an edge pinch across its brim on the side away from the base; the part then hangs from its edge and can be turned with
  `reorient` (e.g. stood up on its edge).
- `held.plan.info`: `turn` (the carry's turn for the orientation goal), `target` (xy for the part's body),
  `height` (the part's top above its reference point), `tilt` (the hand's pitch now, set by `reorient`).
- `place` may also come from `place_in_slot`, `pour_plan` or `place_in_gap`: the grasp is then chosen for the whole action.
- grab_options (v2's `pick`): `lift=0.015`, `close_s=0.5`, `check_before_lift=False`, `track_max=0.006` (None:
  do not judge by the tracking error, e.g. a part that hangs), `set_down=0.002`. For a `lid` (held by its knob,
  it hangs) the defaults are `track_max=None`, `check_before_lift=True`, `close_s=0.4`.

`grips(part)` → list of `Rec`, the safest first
- **Does:** the ways to hold this part from above: `at` (what `pick_for`'s `at=` takes; None: not possible), `ok`, `deep` (m of
  the pads' height on the part), `lever` (m from the grip to the part's middle), `risk` (0 safe .. 1 likely to slip or swing),
  `why` (one sentence). `pick_for(at='auto')` takes the first possible one, and the `grip` event in the trace says how the part
  is held and why. From the shape only: weight, friction, cracks and bending are not seen.
- Safe: deep pads on two flat or round sides, over the part's middle. Held off its middle, a part swings about the grip.

`put(r, held, place, wait=0.3, relax=False, compliant=False, search_axis=None)` → `None` or `Why('dropped')`
- **Needs:** a part held by `pick_for` for this place.
- **Does:** up, across at the place's hover height (over its obstacles and every part on the way), turning to the orientation goal; checks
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

`place_in_slot(board, part, thickness=None, align=None, profile=None, T=None, verify=True)` → a place for `pick_for` and `put`: `part`, a board whose slot
opens at its bottom edge, goes crosswise into the slot in the top edge of `board` (`board.slot` not None, else `ValueError`). It looks again above
the slot, goes down giving way sideways, searches along the slot if held up, and straightens the board after the release. `thickness`: the boards'
thickness (the task's value); `profile` = (s, h_over_h0), `T` (s): the descent's shape and duration.

### Pouring

`pour_plan(source, target, peak_deg=None, profile=None, T=None, lip_above=0.025, lip_out=0.6)` → a plan for `pick_for(r, source, pp)` (a grasp for which
the whole pour is reachable), then `why = pour_into(r, held, pp)` (lifts, tilts about the lip over `target` with `profile` = (s, tilt_over_peak)
over `T` s, comes back upright), then put it down: `put(r, held, place_at(source.center))`. Both parts are `cup`s. `held.plan.info['peak']`: the
largest tilt (rad) that this grasp allows.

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

## Looking at the held part

`look_held(r, held, near, axis, before, box=(0.045, 0.075), z_min=0.0)` → `Rec` or None: one look at the part that hangs in the still hand, at least 4 cm
below the TCP: the points that are new since `before` (e.g. `sc.P_all` of the first look) near `near` (xy). Returns `z_low` (its lowest point),
`lean` (rad, > 0 leaning away along the unit xy vector `axis`), `front` (its near face, m along `axis` from `near`), `across`, `n`. Correct a lean
with `reorient` by `-lean`, an offset with `r.move_line`.

## A thin part into a gap between walls

`place_in_gap(holder, part, index=None, enter_clear=0.53, hover_clear=0.114, descent_speed=None, wait=None, look=True)` → a place for `pick_for` and `put`:
a `disc` lying flat is pinched at its edge, stood up while it is lifted, looked at over the gap and corrected, and let down into a free gap of a
`rack` (`index`: `holder.rack.slots[index]`, 0 nearest the base; default: the farthest free one that is reachable).

## Pushing

`push(r, part, against=None, to=None, distance=None, az=None, tries=6)` → `(Rec, None)` or `(None, Why)`
- **Needs:** a part on the table, at most 5.5 cm tall, the arm folded. One goal: `against` (a `wall`, a heavy block, or a list of two walls), `to` (an xy
  for its middle), or `distance` (m) with `az` (rad).
- **Does:** pushes with both fingertips from behind, folds away, looks again, pushes again until it is there. Returns `part` (as seen now: use this
  one), `gaps` (m, one per wall), `left` (m, to the goal), `pushes`, `scene`. Accuracy: 3 mm against walls, 6-12 mm to a free point.
- **Labels:** `'unreachable'` (a push towards the base is rarely possible), `'stuck'`, `'occupied'`, `'perception'`.

`gap_to(part, wall)` → `(gap, direction)`: the gap (m) between the part and the wall, and the unit xy direction to it.

## Turning a knob

`turn(r, knob, to=None, angle=None, pointing=None, tries=2)` → `(Rec, None)` or `(None, Why)`
- **Needs:** a `knob` from `see(r)`, the arm folded; `to`: a Part or an xy that its pointer shall face (the shorter way round), or `angle` (rad, > 0
  counter-clockwise from above). `pointing`: where it points now, roughly, if `knob.pointer` is None.
- Turns it, looks again and corrects. Returns `turned` (rad), `error`, `knob`, `scene`. **Labels:** `'unreachable'`, `'grasp_miss'`, `'perception'`, `'stuck'`.

`check_in(r, kind, place, within=0.03)` → `dict(ok, offset_mm)`: looks again; is a part of that kind within `within` m of the place?

## Holes in a top face

- `openings(part, min_size=0.008)` → list of `Rec`, largest first: the holes in a part's top face: `center` (xy), `xyz`, `shape` (`'round'`,
  `'square'`, `'rect'`, `'other'`), `size` (length, width), `width` (the most that passes), `yaw`, `area`, `floor`. Measured to 1-2 mm.
- `fits(part, opening, margin=0.001)` → True if the part, standing as it is, passes straight down through it.
- `place_in_opening(holder, opening, part, depth=0.009, hover=0.008, descent_speed=0.02, look=True)` → a Place over the opening for `pick_for` and `put`:
  turned to line up, centred by a look at the hanging part, lowered until its bottom is `depth` below the holder's top, let go.

## Sliding a part by a feature on its side

- `protrusions(part, min_reach=0.006)` → list of `Rec`, largest first (empty if none): what sticks out of a block's SIDES (a drawer's knob, a handle):
  `center`, `base` (xy where it leaves the face), `normal` (xy unit vector out of that face), `az`, `reach`, `width`, `top`, `bottom`, `z`, `xyz`.
  A knob on TOP of a lid is no protrusion: it is `lid.knob`.
- `slide(r, part, feature, distance, speed=0.03, stop_lag=0.003, look=True)` → `(Rec, None)` or `(None, Why)`: grasps the feature from above, moves it
  `distance` m along its normal (> 0 pulls it out, < 0 pushes it in), stops early at resistance, lets go, folds away, looks again. Returns `moved`
  (m, + = out), `stopped` (`'distance'` or `'resistance'`), `direction`, `feature` (where it is now: for the next `slide`), `part`, `part_shift`,
  `scene`. To push it fully in again: `-(out.moved + 0.01)`. **Labels:** `'grasp_miss'`, `'unreachable'`.

## A part that is bound: along a track, about a hinge

`move_along(r, path, hold='auto', wrist='free', enough=0.85, retries=2, look=True)` → `(Rec, None)` or `(None, Why)`
- **Does** (the arm folded): takes the part, moves it along the path, lets go gently, leaves without touching it, folds away, looks. The grasp, the
  hand's lean on the way and the way out are searched together for the whole path; if none works, the way is shortened, down to `enough` of it.
- `hold`: `'grip'`, `'press'` (with the closed fingertips: a lid is pressed shut from above) or `'auto'`. `wrist`: `'free'` (the part may turn between the
  jaws: a round knob) or `'with'` (the hand turns with it).
- **Returns:** `Rec(moved` (m, or rad), `stopped` (`'distance'` or `'resistance'`), **`back`** (the path back to where the part came from:
  `move_along(r, res.back)` shuts it again, also after other things were done), `part`, `scene` (the new look: use this one afterwards)`)`.
- **Labels:** `'unreachable'` (`.detail`: where on the way, and how far it would get), `'grasp_miss'`, `'dropped'` (it slipped out of the jaws on the way: an end stop?),
  `'stuck'` (what it sits on came along: the wrong direction?), `'perception'`.

`along_track(part, direction, distance, feature=None)` → `Path`: straight on, for a part that slides (a drawer, a slider, a cover in grooves). `part`:
what the hand takes: a `knob`, a `lid` (by its knob), a `block`; `direction`: a unit xy vector (e.g. `box.box.u` or `-box.box.u` of what it slides
on) or an azimuth; `distance` (m, > 0); `feature`: one of `protrusions(part)` (a drawer's knob).

`about_hinge(part, angle, side='far', hinge=None, axis=None, thickness=None)` → `Path`: a turn, for a part on a hinge (a flap, a lid, a door). `part`: what
the hand takes (a `lid`: by its knob); `angle` (rad, > 0 opens: the free edge goes up); `side`: the edge of the lid along which the hinge runs:
`'far'` (from the robot), `'near'`, `'left'`, `'right'`, or an xy vector from its middle to that edge. Or give the hinge: `hinge=(x, y, z)` a point on
it, `axis=(x, y, z)` its direction (`(0, 0, 1)`: a door).

`place_upright(base, part, foot='wide')` → a Place for `pick_for` and `put`: a long round part that lies on its side (`part.rod`) is stood up on its end
(`'wide'`: its thicker end, or `'narrow'`) on `base` (a Part, (x, y) on the table, or (x, y, z)). The grasp is chosen so that it can be turned
upright on the way and the hand gets out sideways.

## Watching what happens

- `with step(r, 'name') as s:` logs a phase (begin, end, sensors); `return s.fail(label, **values)` records and
  returns a failure label; `s.note(**values)`.
- The robot blends its moves into one smooth motion and folds away while it already looks: you need no waiting moves.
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
- **A grasp of your own:** `plan_grasp(r, center, width, top, z=None, floor=0.0, ref=None, az=None, later=(), check=None, clear=0.006,
  open_extra=0.02, flip=False, first_ok=True)` → plan (`ok`, `reason`, `az`, `R`, `at`, `q_at`, `ref_local`, `cost`, `info`; nothing moves yet):
  - `center` (xy), `width`: what the jaws close on; `top`: the height that the hand has to come in over; `z`: the height of the pads' middle;
    `floor`: the height of what is below the grip; `ref`: the point (xyz) of the part that you will steer (default: `center` at `floor`);
  - `az`: the closing direction, one angle or a list to try; `later=[pose(p, turn), ...]`: where `ref` has to get to with this grasp;
  - `check(plan)` → `(ok, cost)` or `(ok, cost, info)`: **your own test of the grasp**, called for every `az`: run through the motion you intend
    with `r.ik(p, R, q0)` → `(q, off (m), turned (rad))` and say if the arm can do all of it. `first_ok=False`: take the cheapest `az`, not
    the first that works. This arm has 5 axes: most grasps reach only a part of a long motion, so search the grasp for the whole motion.
  - `held, why = pick(r, find, retries=2, lift=0.015, track_max=0.006)`: `find(attempt)` returns the plan (or a failure label); then it grasps.
    For a part that cannot be lifted: `lift=0.0, track_max=None`. Afterwards `put`, `carry`, `reorient` work with `held` as usual.
  - Also `pose(p, turn=0, loose=False, tol=0.003)`, `grab(r, plan)`, `grasp_z(top, floor)`, `azimuths(xy, ...)`.
- Seeing: `drop_robot(r, P)` → `(P without the folded arm's own points, how many)`.
- Moving a held part: `carry(r, held, p, turn=None, height=None, clear=(), margin=0.01)`, `move_object(r, held, p,
  turn=None, T=None, speed=0.08)`, `follow_object(r, held, s, X, T, turn=None)`, `keep_above(X, regions)`,
  `video_path(...)`, `tilt_pose(at, theta, local, side)` → `(p, R, psi)`: the hand pose that has the point `local` (seen from the hand) at `at`
  with the hand tilted by `theta` away from pointing down (the example with the cup, at the end), `lower(r, held, p, turn=None, speed=0.02, profile=None,
  compliant=False, search_axis=None)`, `let_go(r, held, relax=False, open_to=None, step_off=0.0, up=0.03, to=None,
  home=True)` (`step_off`: move the fixed pad this far straight off the part before rising),
  `free_spot(r, center, dist, z, P=None, clear_r=0.0)`.
- Held part: `held.where(r)` (its reference point now), `held.tcp_for(p, turn)` → `(p, R)` (the hand's pose with the reference point at p),
  `held.ref_local` (the reference point seen from the hand), `held.R()`, `held.plan` (`az`, `R`, `width`, `gap_open`, ...).
- Robot: `r.t`, `r.q`, `r.tcp()` (where the hand is told to be), `r.tcp_measured()` (where it is: it lags behind when something holds it), `r.gap()`,
  `r.reach(p, R)` → `(ok, q)`, `r.move_line(p, R=None, T=None)` → `(ok, off)` (a straight line; it stays where it was and logs a `refusal` if the arm
  cannot do it), `r.lift(dz)`, `r.hold(T)`, `r.open(gap)`, `r.home()`, `r.show(rgb, polys, texts)`, `r.follow(p_fn, R_fn, T, w_rot=1.0)` →
  `(ok, worst off)` (**a motion of your own:** hand positions `p_fn(u)` and orientations `R_fn(u)` for u in [0, 1]), `r.insert(xy, z_from, z_to, T, R, h_fn, search_axis)` (a
  compliant descent: gives way sideways, stops if held up, retries shifted along `search_axis`; returns `(seated,
  offset, worst, searches)`), `r.relax(R, effort)`, `r.servo_effort()`, `r.ik(p, R, q0)`, `r.fk(q)`.
- Geometry: `topdown_R(az)`, `rot(axis, a)`, `wrap(a)`, `radial(xy)`, `tangent(xy)`, `circle_pts(c, r, z)`,
  `min_jerk(s)`. Constants: `PAD_HALF_H` (0.0165), `MAX_GRASP_WIDTH` (0.08), `HOME`, `WORKSPACE`.

Return only `None` or a string label from `run`.

## Example (a part into a tray)

```python
from lib7 import *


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

## Example (a motion of your own: a grasp searched for the whole of it)

From a program that works in 20 of 20 scenes: a full cup `src` is tilted over the cup `dst` and put back. The pattern for any motion that no helper
does: 1. write the motion as a function of u from where the part sits in the hand; 2. let `plan_grasp(check=...)` run through it for every grasp;
3. `pick`; 4. `r.follow` it.

```python
    start = src.center - src.radius * radial(src.center)               # xy of the lip while the cup stands: its rim's point nearest the base
    spout = np.r_[dst.center + 0.6 * dst.radius * radial(dst.center), dst.top + 0.025]        # the lip goes here: over the other cup
    phi = np.arctan2(src.center[1], src.center[0])                     # the direction from the base to the cup

    def motion(ref_local, az, peak):
        """u in [0, 1] -> (hand position, hand orientation). ref_local: where the cup's underside is, seen from the hand."""
        side = 1 if wrap(az - phi) > 0 else -1                         # which way the jaws face
        lip = ref_local + [0, side * src.radius, src.top]              # the lip, seen from the hand

        def at(u):
            tilt = peak * min_jerk(min(1.0, u / 0.4, (1 - u) / 0.4))   # up, hold, back: starts and stops softly
            near = min(1.0, tilt / np.radians(45))                     # it arrives tilted by 45 degrees ...
            low = 0.02 + min(1.0, 2 * near) * (dst.top - 0.008)        # ... and its bottom rises over the other cup on the way
            xy, z = start + near * (spout[:2] - start), max(near * spout[2], low + src.top * np.cos(tilt))
            return tilt_pose(np.r_[xy, z], tilt, lip, side)[:2]
        return at

    def find(attempt):
        """The grasp and the free numbers of the motion (its largest tilt) are searched together: the first pair that works."""
        for peak in np.radians([100, 96, 92]):
            for z in (0.5 * src.top, 0.65 * src.top):                  # how high the cup is gripped
                def whole_way(plan):                                   # (is every pose of the motion within reach, cost)
                    at, q, worst = motion(plan.ref_local, plan.az, peak), plan.q_at, 0.0
                    for u in np.linspace(0, 0.5, 12):                  # it goes back the same way
                        q, off, turned = r.ik(*at(u), q, w_rot=0.5)    # joints; m and rad by which they miss the pose
                        worst = max(worst, off + 0.02 * turned)
                    return worst < 0.004, 50 * worst, dict(peak=peak, worst_mm=1000 * worst)
                plan = plan_grasp(r, src.center, 2 * src.radius, src.top, z=z, az=[phi + np.pi / 2, phi - np.pi / 2], check=whole_way)
                r.log('my_plan', ok=plan.ok, reason=plan.reason, peak_deg=np.degrees(peak), **plan.info)
                if plan.ok:
                    return plan
        return plan

    with step(r, 'pick') as s:
        held, why = pick(r, find, retries=1)
        if held is None:
            return s.fail(why)
    with step(r, 'tilt') as s:
        at = motion(held.ref_local, held.plan.az, held.plan.info['peak'])       # with the cup as it really sits in the jaws
        r.move_line(*at(0.0), T=1.0)                                   # to where the motion starts (straight up)
        ok, worst = r.follow(lambda u: at(u)[0], lambda u: at(u)[1], T=8.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
```

## Example (a bound part by hand: a drawer pulled out by its knob)

From a program that works in 18 of 20 scenes. What matters: a grasp for the whole way, clear of the face behind the knob; small steps that notice an
end stop; stop pushing before letting go; look again before the way back.

```python
def along(r, spot, width, top, floor, d, by, az):
    """Grip what stands at `spot` (xyz), move it by `by` m along the unit vector d (xy), let go and leave. Returns the m moved, or a Why."""
    d = np.r_[d, 0.0]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        for u in np.linspace(0, 1, 9):
            p, R = plan.tcp_for(np.asarray(spot) + d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    held, why = pick(r, lambda attempt: plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, az=az, check=whole_way,
                                                   first_ok=False, flip=attempt == 1),
                     retries=1, lift=0.0, back_up=0.05, track_max=None)          # it cannot be lifted
    if held is None:
        return why
    p0, R = r.tcp(), held.R()
    moved = by
    for x in np.arange(0.01, abs(by) + 0.005, 0.01) * np.sign(by):     # 1 cm at a time: does the hand keep up?
        r.move_line(p0 + d * x, R, 0.35)
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:         # something holds it: an end stop
            moved = float((r.tcp_measured() - p0) @ d)
            break
    r.relax(R)                                                         # stop pushing before letting go
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved



# in run(): k = protrusions(cab)[0], cab = the cabinet
    az = np.arctan2(k.normal[0], -k.normal[1])                         # the jaws close along the cabinet's face
    out = k.normal * (k.reach + 0.013) / 2                             # the pads are 16 mm wide: clear of the face, over the knob's tip
    grip = lambda moved: dict(spot=np.r_[k.base + k.normal * moved + out, k.z], width=min(k.width, k.top - k.bottom), top=cab.top + 0.005,
                              floor=k.z - k.width / 2, d=k.normal, az=[az, az + np.pi])
    with step(r, 'open') as s:
        moved = along(r, by=0.066, **grip(0.0))
        if isinstance(moved, str):
            return s.fail(moved)
```

## Example (the same with the general step)

From a program that works in 19 of 20 scenes.

```python
    with step(r, 'open') as s:
        res, why = move_along(r, along_track(cab, k.normal, 0.066, feature=k))
        if res is None:
            return s.fail(why)
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)
    # ... put something in, then (res.back is the way back) ...
    with step(r, 'close') as s:
        res, why = move_along(r, res.back)
        if res is None:
            return s.fail(why)
    return None
```
