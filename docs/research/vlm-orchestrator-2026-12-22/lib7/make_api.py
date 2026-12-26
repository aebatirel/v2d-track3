"""Writes lib7x/API_v7x.md (v6.1's document with v7's changes and two worked examples of the low level) and lib7/API_v7.md (the same, with the general step
and its example). Each replacement is checked to match once. The examples are the tested files in ../examples7. python3 lib7/make_api.py"""
import os
import re
H = os.path.dirname(os.path.abspath(__file__))


def make(step):
    s = open(f'{H}/../lib61/API_v61.md').read()

    def rep(a, b, n=1):
        nonlocal s
        assert s.count(a) == n, (s.count(a), a[:100])
        s = s.replace(a, b)

    lib = 'lib7' if step else 'lib7x'
    rep('from lib61 import', f'from {lib} import', 2)
    rep('# Action library v6.1: reference', '# Action library v7: reference')
    # ---- the idea
    if step:
        rep("""  part over the table (`push`), **turn** a knob (`turn`), **slide** a part by a knob on its side (`slide`: a drawer), say how a part can be
  held (`grips`);
""", """  part over the table (`push`), **turn** a knob (`turn`), **slide** a part by a knob on its side (`slide`: a drawer), say how a part can be
  held (`grips`);
- **the general step for a part that is bound to something** (it slides on a track, it turns on a hinge) or has to be stood up on its end: say its
  path, `move_along(r, along_track(...))`, `move_along(r, about_hinge(...))`, `place_upright(...)`: the library searches the grasp, the
  hand's lean and the way out together for the whole path;
""")
        rep('- **generic primitives** for what no helper does (a part turned on its edge, tipped, levered)', '- **generic primitives** for what neither does')
        rep("""again), `pour_plan(source, target, ...)`.
3.""", """again), `pour_plan(source, target, ...)`; or a path: `move_along(r, path)`.
3.""")
    else:
        rep('(a part turned on its edge, tipped, levered)', '(a part turned on its edge, tipped, levered, moved along a path; see the worked examples at the end)')
    rep("""  failed, where, by how much, and what to change.
""", """  failed, where, by how much, and what to change.
- **Points:** where a point is asked for you can give (x, y, z), (x, y) (at the height the hand or the part has now), a Place or a Part.
- **Two results:** calls that can fail return a pair: `held, why = pick_for(...)`, `res, why = slide(...)`. Check it before you use the first.
- Arrays: a 2-D direction `u` is `np.r_[u, 0]` in 3-D; `np.r_[p_xy, z]` makes a point from an xy and a height.
""")
    # ---- seeing
    rep("""| `lid` | a knob at least 8 mm above a plate more than twice its radius | `knob`: `center`, `radius`, `top`, `base_top` (the plate's top), `base_radius` |
""", """| `lid` | a knob at least 8 mm above a plate more than twice its radius | `knob`: `center`, `radius`, `top`, `base_top` = `base` (the plate's top), `base_radius`; `open`: 0 when it is shut, else how far it was swung up (rad) |
""")
    rep("""| `tray` | low (top < 4.5 cm), long (> 9 cm) and wider than 4 cm, with no round rim and no knob: a basket, a box | `inside`: `center` (xy, middle of the walls' top band), `size` (xy extent) |
""", """| `tray` | open on top: low and long with no round rim and no knob (a basket), or a box with a large opening | `inside`: `center` (xy, the opening's middle), `size` (its two sides, m), `floor` |
""")
    rep("flat and round: top below 3 cm, 6-17 cm across,", "flat and round: top below 3 cm, 4.5-17 cm across,")
    rep("| `block` | anything else, also a wide flat slab or a big closed box | `box` (if its top face has straight sides or is round; see below) |",
        "| `block` | anything else, also a wide flat slab, a big closed box, a long round part lying on its side | `box` (if its top face has straight sides or is round; see below); `rod` (a long round part lying down: a candle, a can, a pen): `a`, `b` (xy of its two ends; `b` is the thinner one), `u` (unit xy from a to b), `radius`, `length` |")
    rep("(board: xy of the slot seen in its top edge), `gap` (board: width of that gap, m).", "(board: xy of the slot seen in its top edge), `gap` (board: width of that gap, m), `base` (the height of its underside: 0 on the table).")
    rep("- `Scene`: `.parts` (largest first), `.all(kind=None, color=None)`,", "- `Scene`: `.parts` (largest first), `.all(kind=None, color=None, exclude=())` (a list),")
    rep("- An open box (four walls) is a `tray` whose `box` has its sides; `inside['floor']` is the floor's height seen in it.",
        "- An open box (four walls) is a `tray` whose `box` has its sides; `inside['floor']` is the floor's height seen in it. What lies in it is a part of its own.")
    # ---- places and picking
    rep("`place_in(container, part, floor=None, gap=0.002, clear_over=0.02, orient=None, footprint=True, descent_speed=0.02)`",
        "`place_in(container, part, floor=None, gap=0.002, clear_over=0.02, orient=None, footprint=True, descent_speed=0.02, hover=None)`")
    # ---- lower level
    rep("""- Grasping: `plan_grasp(r, center, width, top, z=None, floor=0.0, ref=None, az=None, later=(), ...)`, `pose(p,
  turn=0, loose=False, tol=0.003)`, `pick(r, find, retries=2, ...)`, `grab(r, plan)`, `grasp_z(top, floor)`,
  `azimuths(xy, ...)`.
""", """- **A grasp of your own:** `plan_grasp(r, center, width, top, z=None, floor=0.0, ref=None, az=None, later=(), check=None, clear=0.006,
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
""")
    rep("  `video_path(...)`, `tilt_pose(at, theta, local, side)`, `lower(", """  `video_path(...)`, `tilt_pose(at, theta, local, side)` → `(p, R, psi)`: the hand pose that has the point `local` (seen from the hand) at `at`
  with the hand tilted by `theta` away from pointing down (the example with the cup, at the end), `lower(""")
    rep("""- Held part: `held.where(r)` (its reference point now), `held.tcp_for(p, turn)`, `held.plan` (`az`, `R`, ...).
- Robot: `r.t`, `r.q`, `r.tcp()`, `r.gap()`, `r.reach(p, R)`, `r.move_line(p, R, T)`, `r.lift(dz, R, T)`,
  `r.hold(T)`, `r.open(gap)`, `r.home()`, `r.show(rgb, polys, texts)`, `r.follow(p_fn, R_fn, T, w_rot=1.0)` (a path
  of TCP positions and orientations over u in [0, 1]),""", """- Held part: `held.where(r)` (its reference point now), `held.tcp_for(p, turn)` → `(p, R)` (the hand's pose with the reference point at p),
  `held.ref_local` (the reference point seen from the hand), `held.R()`, `held.plan` (`az`, `R`, `width`, `gap_open`, ...).
- Robot: `r.t`, `r.q`, `r.tcp()` (where the hand is told to be), `r.tcp_measured()` (where it is: it lags behind when something holds it), `r.gap()`,
  `r.reach(p, R)` → `(ok, q)`, `r.move_line(p, R=None, T=None)` → `(ok, off)` (a straight line; it stays where it was and logs a `refusal` if the arm
  cannot do it), `r.lift(dz)`, `r.hold(T)`, `r.open(gap)`, `r.home()`, `r.show(rgb, polys, texts)`, `r.follow(p_fn, R_fn, T, w_rot=1.0)` →
  `(ok, worst off)` (**a motion of your own:** hand positions `p_fn(u)` and orientations `R_fn(u)` for u in [0, 1]),""")
    # ---- shorter: the API admits a Gemma request on its characters (at most about 64,000), and the document goes with every request
    def section(title, new, upto=None):
        """The whole section `title` (up to the next one) becomes `new`."""
        nonlocal s
        assert s.count(title + '\n') == 1, title
        a = s.index(title + '\n')
        b = min(x for x in (s.find('\n## ', a + 5), s.find('\n### ', a + 5)) if x > 0) + 1
        s = s[:a] + title + '\n\n' + new.strip() + '\n\n' + s[b:]

    section('### Inserting into a slot', """
`place_in_slot(board, part, thickness=None, align=None, profile=None, T=None, verify=True)` → a place for `pick_for` and `put`: `part`, a board whose slot
opens at its bottom edge, goes crosswise into the slot in the top edge of `board` (`board.slot` not None, else `ValueError`). It looks again above
the slot, goes down giving way sideways, searches along the slot if held up, and straightens the board after the release. `thickness`: the boards'
thickness (the task's value); `profile` = (s, h_over_h0), `T` (s): the descent's shape and duration.""")
    section('### Pouring', """
`pour_plan(source, target, peak_deg=None, profile=None, T=None, lip_above=0.025, lip_out=0.6)` → a plan for `pick_for(r, source, pp)` (a grasp for which
the whole pour is reachable), then `why = pour_into(r, held, pp)` (lifts, tilts about the lip over `target` with `profile` = (s, tilt_over_peak)
over `T` s, comes back upright), then put it down: `put(r, held, place_at(source.center))`. Both parts are `cup`s. `held.plan.info['peak']`: the
largest tilt (rad) that this grasp allows.""")
    section('## Looking at the held part', """
`look_held(r, held, near, axis, before, box=(0.045, 0.075), z_min=0.0)` → `Rec` or None: one look at the part that hangs in the still hand, at least 4 cm
below the TCP: the points that are new since `before` (e.g. `sc.P_all` of the first look) near `near` (xy). Returns `z_low` (its lowest point),
`lean` (rad, > 0 leaning away along the unit xy vector `axis`), `front` (its near face, m along `axis` from `near`), `across`, `n`. Correct a lean
with `reorient` by `-lean`, an offset with `r.move_line`.""")
    section('## A thin part into a gap between walls', """
`place_in_gap(holder, part, index=None, enter_clear=0.53, hover_clear=0.114, descent_speed=None, wait=None, look=True)` → a place for `pick_for` and `put`:
a `disc` lying flat is pinched at its edge, stood up while it is lifted, looked at over the gap and corrected, and let down into a free gap of a
`rack` (`index`: `holder.rack.slots[index]`, 0 nearest the base; default: the farthest free one that is reachable).""")
    section('## Pushing', """
`push(r, part, against=None, to=None, distance=None, az=None, tries=6)` → `(Rec, None)` or `(None, Why)`
- **Needs:** a part on the table, at most 5.5 cm tall, the arm folded. One goal: `against` (a `wall`, a heavy block, or a list of two walls), `to` (an xy
  for its middle), or `distance` (m) with `az` (rad).
- **Does:** pushes with both fingertips from behind, folds away, looks again, pushes again until it is there. Returns `part` (as seen now: use this
  one), `gaps` (m, one per wall), `left` (m, to the goal), `pushes`, `scene`. Accuracy: 3 mm against walls, 6-12 mm to a free point.
- **Labels:** `'unreachable'` (a push towards the base is rarely possible), `'stuck'`, `'occupied'`, `'perception'`.

`gap_to(part, wall)` → `(gap, direction)`: the gap (m) between the part and the wall, and the unit xy direction to it.""")
    section('## Turning a knob', """
`turn(r, knob, to=None, angle=None, pointing=None, tries=2)` → `(Rec, None)` or `(None, Why)`
- **Needs:** a `knob` from `see(r)`, the arm folded; `to`: a Part or an xy that its pointer shall face (the shorter way round), or `angle` (rad, > 0
  counter-clockwise from above). `pointing`: where it points now, roughly, if `knob.pointer` is None.
- Turns it, looks again and corrects. Returns `turned` (rad), `error`, `knob`, `scene`. **Labels:** `'unreachable'`, `'grasp_miss'`, `'perception'`, `'stuck'`.

`check_in(r, kind, place, within=0.03)` → `dict(ok, offset_mm)`: looks again; is a part of that kind within `within` m of the place?""")
    section('## Holes in a top face', """
- `openings(part, min_size=0.008)` → list of `Rec`, largest first: the holes in a part's top face: `center` (xy), `xyz`, `shape` (`'round'`,
  `'square'`, `'rect'`, `'other'`), `size` (length, width), `width` (the most that passes), `yaw`, `area`, `floor`. Measured to 1-2 mm.
- `fits(part, opening, margin=0.001)` → True if the part, standing as it is, passes straight down through it.
- `place_in_opening(holder, opening, part, depth=0.009, hover=0.008, descent_speed=0.02, look=True)` → a Place over the opening for `pick_for` and `put`:
  turned to line up, centred by a look at the hanging part, lowered until its bottom is `depth` below the holder's top, let go.""")
    section('## Sliding a part by a feature on its side', """
- `protrusions(part, min_reach=0.006)` → list of `Rec`, largest first (empty if none): what sticks out of a block's SIDES (a drawer's knob, a handle):
  `center`, `base` (xy where it leaves the face), `normal` (xy unit vector out of that face), `az`, `reach`, `width`, `top`, `bottom`, `z`, `xyz`.
  A knob on TOP of a lid is no protrusion: it is `lid.knob`.
- `slide(r, part, feature, distance, speed=0.03, stop_lag=0.003, look=True)` → `(Rec, None)` or `(None, Why)`: grasps the feature from above, moves it
  `distance` m along its normal (> 0 pulls it out, < 0 pushes it in), stops early at resistance, lets go, folds away, looks again. Returns `moved`
  (m, + = out), `stopped` (`'distance'` or `'resistance'`), `direction`, `feature` (where it is now: for the next `slide`), `part`, `part_shift`,
  `scene`. To push it fully in again: `-(out.moved + 0.01)`. **Labels:** `'grasp_miss'`, `'unreachable'`.""")
    rep("""- **The `rack` record:** `center`; `u` (xy unit vector along the row of walls, pointing away from the arm's base),
  `v` (across it); `length` (along `u`), `width`; `wall_top` (the outer walls' top; also the part's `top`), `floor`,
  `fin_top` (the inner walls' top, estimated 1 cm below `wall_top`), `pitch` (wall spacing), `fins` (xy of each
  inner wall), `slots` (xy of the middle of each gap, index 0 nearest the base along `u`), `occupied` (per gap: a
  part already stands in it), `free` (indices of the free gaps, farthest from the base first), `top` (its highest points, with what
  stands in it).
""", """- **The `rack` record:** `center`; `u` (xy unit vector along the row of walls, away from the arm's base), `v` (across it), `length`, `width`, `wall_top`,
  `fin_top` (the inner walls' top), `floor`, `pitch`, `fins` (xy), `slots` (xy of each gap's middle, 0 nearest the base), `occupied` (per gap), `free`.
""")
    rep("""- Safe: deep pads on two flat or round sides, over the part's middle. Held off its middle, a part swings about the grip; held by the
  fingertips it can slide out. A plate can only be pinched at its brim: stand it up while lifting, then the brim lies on the lower finger.
""", """- Safe: deep pads on two flat or round sides, over the part's middle. Held off its middle, a part swings about the grip.
""")
    rep("""- `at='edge'` (a `disc` only, else `ValueError`): an edge pinch across its brim, as a person picks up a plate: the
  gripper points down at the brim's point on the side away from the base, the fixed pad inside the well against its
  wall 2 mm below the brim's top, the moving pad outside the rim. The part then hangs from its edge and can be turned
  with `reorient` (e.g. stood up on its edge). The default grab options become `set_down=0.003`, `track_max=None`.
""", """- `at='edge'` (a `disc` only): an edge pinch across its brim on the side away from the base; the part then hangs from its edge and can be turned with
  `reorient` (e.g. stood up on its edge).
""")
    rep("""- `ref_z`: the height of the part's reference point, if you know it better than the library (by default: 0 for parts
  on the table, the plate's underside for a lid).
""", "")
    rep("""- `place` may also be a `SlotPlace` (from `place_in_slot`), a `PourPlan` (from `pour_plan`) or a `GapPlace` (from
  `place_in_gap`): the grasp is then chosen for the insertion, the pour or the stand-up (see below).
""", """- `place` may also come from `place_in_slot`, `pour_plan` or `place_in_gap`: the grasp is then chosen for the whole action.
""")
    i, j = s.index('What it keeps track of:\n'), s.index('The steps of a program:')
    s = s[:i] + """It keeps track of each part's **identity** from look to look (`part.id`, `scene.get(part)`), also after `put` or `push` moved it, of what stands
**on** what (`part.on`), and of the neighbours: `pick_for` keeps the fingers off them, `put` carries over them and refuses a taken place.

""" + s[j:]
    # ---- the step
    if step:
        rep("## Watching what happens\n", """## A part that is bound: along a track, about a hinge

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
""")
    # ---- examples: parts of the tested programs in ../examples7, taken from the files (marked there)
    def example(name):
        t = open(f'{H}/../examples7/{name}.py').read()
        parts = re.findall(r'# \[doc\n(.*?)# doc\]\n', t, re.S)
        assert parts, name
        return ''.join(parts).rstrip()
    s = s.rstrip() + f"""

## Example (a motion of your own: a grasp searched for the whole of it)

From a program that works in 20 of 20 scenes: a full cup `src` is tilted over the cup `dst` and put back. The pattern for any motion that no helper
does: 1. write the motion as a function of u from where the part sits in the hand; 2. let `plan_grasp(check=...)` run through it for every grasp;
3. `pick`; 4. `r.follow` it.

```python
{example('tilt_by_hand')}
```

## Example (a bound part{' by hand' if step else ''}: a drawer pulled out by its knob)

From a program that works in 18 of 20 scenes. What matters: a grasp for the whole way, clear of the face behind the knob; small steps that notice an
end stop; stop pushing before letting go; look again before the way back.

```python
{example('track_by_hand')}
```
"""
    if step:
        s += f"""
## Example (the same with the general step)

From a program that works in 19 of 20 scenes.

```python
{example('track_step')}
```
"""
    assert not re.search(r'\blib6\w*\b|API_v6\d*\.md|\blib7\b' if not step else r'\blib6\w*\b|\blib7x\b', s), 'an old name is left'
    for w in ('chest', 'bottle', 'jar', 'coaster', 'slidebox', 'sliding', 'pedestal', 'move_along', 'about_hinge', 'along_track', 'upright(')[:None if not step else 5]:
        assert not re.search(r'\b' + re.escape(w), s) or w in ('coaster', 'jar'), (w, s[max(0, s.index(w) - 60):s.index(w) + 60])
    out = f'{H}/../{lib}/API_{"v7" if step else "v7x"}.md'
    open(out, 'w').write(s)
    print(os.path.relpath(out, H), len(s), 'characters,', s.count('\n'), 'lines')


make(False)
make(True)
