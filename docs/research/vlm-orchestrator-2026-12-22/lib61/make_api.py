"""Writes API_v61.md from ../lib6/API_v6.md: shorter, with the v6.1 changes; each replacement is checked to match once. python3 lib61/make_api.py"""
import os
import re
H = os.path.dirname(os.path.abspath(__file__))
s = open(f'{H}/../lib6/API_v6.md').read()


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:100])
    s = s.replace(a, b)


def cut(a, b, new):
    """Replace from the start of `a` up to the start of `b`."""
    global s
    assert s.count(a) == 1, (s.count(a), a[:100])
    i = s.index(a)
    j = s.index(b, i + len(a))
    s = s[:i] + new + s[j:]


rep('from lib6 import', 'from lib61 import', 2)
rep('# Action library v6: reference', '# Action library v6.1: reference')
# ---- the idea: shorter
cut('The library does the geometry; the program', 'The steps of a program:', '''The library does the geometry; the program makes the task's decisions. Two layers:

- **task-level helpers** that do a whole action: place (`place_in`, `place_on`, `place_at`, `place_aside`: a free spot, `place_beside`: a
  set gap between two parts, `place_across`: a plank over two supports), put a piece through a hole it fits (`openings`, `fits`,
  `place_in_opening`), a board into a board's slot (`place_in_slot`), a plate into a rack (`place_in_gap`), pour (`pour_plan`), **push** a
  part over the table (`push`), **turn** a knob (`turn`), **slide** a part by a knob on its side (`slide`: a drawer), say how a part can be
  held (`grips`);
- **generic primitives** for what no helper does (a part turned on its edge, tipped, levered): `outline_circle`, the parts' records, an edge
  pinch (`at='edge'`), `reorient` (turn the held part about a horizontal axis), `look_held`, `lower`, `r.insert`, `let_go`,
  `r.move_line`. Combine them freely.

What it keeps track of:
- a part's **identity** from look to look (`part.id`, `==`, `scene.get(part)`), also after `put` or `push` moved it; parts that touch are told
  apart by the outlines seen before, and a part that slid or fell off its place is found where it lies (event `landed_off`);
- what stands **on** what (`part.on`): a block on a block, a knob and a coloured mark on a flat top;
- the neighbours: `pick_for` keeps the fingers off them, `put` carries over them and refuses a taken place (`'occupied'`).

''')
cut('For a step no helper does (a part turned on its edge', 'A request that cannot work', '')
rep('''A request that cannot work (an orientation goal the part has no feature for, pouring from something that is not a
cup, a board with no slot seen, a list where one part is needed, a vector where an angle is needed) raises
`ValueError` or `TypeError` with a message that says what to use instead: read it in the traceback.
''', '''A request that cannot work (an orientation goal the part has no feature for, a list where one part is needed, a value in cm or degrees)
raises `ValueError` or `TypeError` with a message that says what to use instead: read it in the traceback.
''')
cut('- Number arguments are checked against their range', '## Seeing', '\n')
# ---- seeing
rep('`disc`: `center`, `radius` (outline), `inner_radius` (where its points stop inside: a well\'s floor can be below the camera\'s 6 mm cut), `brim` (`radius - inner_radius`), `top` (the brim\'s height), `profile` (rows `(r, z)`: median height by radius, 1 mm rings), `fit`',
    '`disc`: `center`, `radius` (outline), `inner_radius` (where its points stop inside), `brim` (`radius - inner_radius`), `top` (the brim\'s height), `profile` (rows `(r, z)`), `fit`')
rep('''rim centre, a lid's knob centre, a tray's inside middle), `top` (a cup's rim height), `length`, `width`, `axis`
  (xy unit vector of the long side), `az` (its azimuth, rad, in (-pi/2, pi/2]), `normal` (xy unit vector across
  the long side; a board's face normal), `radius` (cup: outer; lid: plate; else half the width), `n` (points), `P`
  (its points), `rim`, `handle`, `knob`, `board`, `inside`, `disc`, `rack` (the records in the table), `slot`
  (board: xy of the slot seen in its top edge), `gap` (board: width of that gap, m). The records read both ways:
  `cup.rim['outer']` and `cup.rim.outer`. The `see` event in the trace prints the same names. A `Part` is one part:
  `scene.all(kind)` is a list, `scene.find(kind)` one part or None. Also: `xyz`''', '''rim centre, a lid's knob centre, a tray's inside middle), `top` (a cup's rim height), `length`, `width`, `axis`
  (xy unit vector of the long side), `az` (its azimuth, rad), `normal` (xy unit vector across
  the long side; a board's face normal), `radius` (cup: outer; lid: plate; else half the width), `n` (points), `P`
  (its points), `rim`, `handle`, `knob`, `board`, `inside`, `disc`, `rack` (the records in the table), `slot`
  (board: xy of the slot seen in its top edge), `gap` (board: width of that gap, m). The records read both ways:
  `cup.rim['outer']` and `cup.rim.outer`. Also: `xyz`''')
rep('''- **Identity (`id`):** the same thing keeps its `id` in every later look while it stays where it was, and after
  `put` set it down elsewhere (the highest part at the place gets it). `a == b` compares ids, also across looks;
  `scene.get(part)` is the same thing in this look (or None: moved by something else, or not seen).
''', '''- **Identity (`id`):** the same thing keeps its `id` in every later look, also where `put` set it down. `a == b` compares ids, also
  across looks; `scene.get(part)` (or `scene.get(part.id)`) is the same thing in this look, or None: moved by something else, or not
  seen. After a lid is lifted, the thing under it is a new part.
''')
rep('''- **Touching parts** are seen as one only if they touched from the start. Parts seen apart once stay apart.
- **Hidden parts:** if the arm hides a part seen before, `see` waits and looks again.
''', '''- **Touching parts** are seen as one only if they touched from the start.
''')
rep('''  color=None)` (the
  largest of that kind, or the nearest to `near` (xy or a Part) within `within` m; `exclude`: a Part or a list of
  Parts, also from an earlier look; None if none), `.get(part)`, `.P`, `.rgb`. A kind not in `KINDS` raises
  `ValueError` (parts are named by shape only: a cube, a cabinet and a marker are all `block`s).
''', '''  color=None)` (one part, the largest of that kind, or the nearest to `near` (xy or a Part) within `within` m; `exclude`: a Part or a list
  of Parts, also from an earlier look; None if none), `.get(part)`, `.P`, `.rgb`. Parts are named by shape only: a cube, a cabinet and a
  marker are all `block`s.
''')
cut('`drop_robot(r, P)` → `(P without', '`outline_circle(part_or_points', '')
# ---- places
rep('''`Place`: `xy`, `z` (the reference point's height when set down), `hover` (its height for the carry across),
''', '''`Place`: `xy`, `z` (the reference point's height when set down), `hover` (its height for the carry across; out of the arm's reach, `pick_for`
lowers it as far as needed, to no less than 5 mm above what it passes over: event `carry_lower`),
''')
# ---- picking
rep('''  Then grasps (centring close, small lift). If the last look saw a part (other than this one) standing taller than
  the grasp's approach, the arm first goes above the grasp at a safe height, so it does not sweep low over it.
''', '''  Then grasps (centring close, small lift).
''')
rep('''- What makes a hold safe: deep pads on two flat or round sides, over the part's middle. Held off its middle, a part swings about
  the grip; held by the fingertips it can slide out downwards. A plate can only be pinched at its brim (no finger fits under
  the brim of a plate on the table), so stand it up while lifting: then the brim lies on the lower finger.
''', '''- Safe: deep pads on two flat or round sides, over the part's middle. Held off its middle, a part swings about the grip; held by the
  fingertips it can slide out. A plate can only be pinched at its brim: stand it up while lifting, then the brim lies on the lower finger.
''')
# ---- looking at the held part, pushing
rep('''  across `axis`, from `near`), `n` (points), `Q` (the points)`)`, or None if fewer than 40 points or too few heights
  are seen. Logs `look_held`.
''', '''  across `axis`, from `near`), `seen_width` (across `axis`; less than the part's width: the hand covers one side, and `across` is off by up
  to half of what is missing), `n` (points), `Q` (the points)`)`, or None if fewer than 40 points or too few heights are seen (it needs a part
  that hangs at least 4 cm below the TCP). Logs `look_held`.
''')
rep('- **Does:** comes down behind the part, pushes', '- **Does:** comes down from above behind the part, pushes')
rep('''- To push it fully back in, give a distance a little beyond how far it is out (`-(out.moved + 0.01)`): it stops at
  the end stop.
''', '''- To push it fully back in: `-(out.moved + 0.01)`: it stops at the end stop.
''')
rep('- Seeing: `drop_robot(r, P)`, `outline_circle(...)` (above); `point(x, name)` (checks an xyz argument).\n', '- Seeing: `drop_robot(r, P)` → `(P without the folded arm\'s own points, how many)`.\n')
# ---- long recipes: what happens, not every number
rep('''Every function below lists what it **needs**, what it **does**, when it **ends**, how it is **checked** and its
**failure labels**.

''', '')
rep('''- Failure labels from the library are `Why` objects: a `str` (`why == 'unreachable'`, `return why`) with
  `why.detail`, a sentence saying what failed (e.g. which pose of the place the arm misses, where, and by how much)
  and what to change. `Why(label, detail)` makes one.
''', '''- Failure labels from the library are `Why` objects: a `str` (`why == 'unreachable'`, `return why`) with `why.detail`, a sentence saying what
  failed, where, by how much, and what to change.
''')
cut('- **Does:** with `pick_for(r, part, gp)`: an edge pinch', '- `index`: a gap of your choice', '''- **Does:** with `pick_for(r, part, gp)`: an edge pinch (`at='edge'`) from which a free gap is reachable, trying the farthest first. With
  `put(r, held, gp)`: stands the part up on its edge while lifting it (`reorient` to pi/2), carries it over the holder (its bottom
  `enter_clear` part diameters above the walls), stops above the gap (`hover_clear` diameters above the inner walls), looks at the hanging
  part twice (`look_held`) and corrects its lean and offset, goes down into the gap at `descent_speed` giving way sideways and searching
  along the row if held up, waits `wait`, lets go and backs out towards the base.
''')
rep('''  inner wall), `slots` (xy of the middle of each gap, index 0 nearest the base along `u`), `occupied` (per gap: a
  part already stands in it), `free` (indices of the free gaps, farthest from the base first), `standing` (parts
  standing in it: `fin`, their position along `u` from `center` at the walls' top, and `lean_deg`), `top` (its
  highest points, with what stands in it).
''', '''  inner wall), `slots` (xy of the middle of each gap, index 0 nearest the base along `u`), `occupied` (per gap: a
  part already stands in it), `free` (indices of the free gaps, farthest from the base first), `top` (its highest points, with what
  stands in it).
''')
cut('- **Does:** with `pick_for(r, part, sp)`: grips the part near its top edge', "- `thickness`: the boards' thickness", '''- **Does:** with `pick_for(r, part, sp)`: grips the part near its top edge, off centre, jaws across its faces. With `put(r, held, sp)`:
  carries it above the slot turned across `board` (90 degrees), looks again and corrects the offset, goes down (`profile` = (s, h_over_h0),
  its shape; `T` its duration, s) giving way sideways and searching along `board`'s axis if held up, until its bottom edge reaches the
  table; releases; with `verify`, checks the crossing with the camera and straightens it if it turned.
''')
cut('- **Does:** looks again and finds the feature near where it was given', '- **Returns:** `Rec(moved`', '''- **Does:** looks again and finds the feature near where it was given; grasps it from above, jaws closing along the face; moves it
  `distance` m along its normal (> 0 pulls it out, < 0 pushes it in) at `speed`; stops early at resistance (an end stop, or something
  blocking); lets go, rises and folds the arm away. With `look`, looks again and finds the feature where it ended up.
''')
rep('''- **Ends:** at once. **Check:** a `see` event in the log lists every part with its measurements.
''', '''- The `see` event in the trace lists every part with its measurements.
''')
cut('2. **Say where a part goes:**', '3. **Pick for that place:**', '''2. **Say where a part goes:** a `Place` (`place_in(container, part, ...)`, `place_on(base, part, ...)`, `place_aside(r, part)`, ...), with an
   orientation goal if the task has one (`orient=('handle', 0.0)`: the handle ends pointing at +x; `orient=('axis', az)`: the part's long
   axis ends along az). Or an action that is not a placing: `push(...)`, `turn(...)`, `slide(...)` (each does the whole action and looks
   again), `pour_plan(source, target, ...)`.
''')
rep('''- Use it to correct a lean or an offset (`reorient` by `-lean`, a `r.move_line` by the offset) before a tight
  descent.
''', '''- Use it to correct a lean (`reorient` by `-lean`) or an offset (`r.move_line`) before a tight descent.
''')
rep('''- The part's shape in the hand is known from its points as seen before the grasp, shifted by where the jaws
  actually closed.
''', '')
assert not re.search(r'\blib6\b|API_v6\.md', s), 'an old name is left'
open(f'{H}/API_v61.md', 'w').write(s)
assert len(s) <= 1.1 * len(open(f'{H}/../lib5/API_v5.md').read())
print(len(s), 'characters,', s.count('\n'), 'lines')
