"""Writes API_v6.md from ../lib5/API_v5.md: the v6 changes only, each replacement checked to match once. python3 lib6/make_api.py"""
import os
H = os.path.dirname(os.path.abspath(__file__))
s = open(f'{H}/../lib5/API_v5.md').read()


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:80])
    s = s.replace(a, b)


s = s.replace('from lib5 import', 'from lib6 import').replace('# Action library v5:', '# Action library v6:')
rep('The library does the geometry; the program makes the task\'s decisions. v5 has two layers:',
    'The library does the geometry; the program makes the task\'s decisions. It has two layers:')
rep('- generic primitives' if '- generic primitives' in s else '- **generic primitives**', '- **generic primitives**')
a = s.index('New in v5 (each described below):')
b = s.index('The steps of a program:')
s = s[:a] + '''What it can do beyond placing (each described below):
- **push** a part over the table (`push`: flush against one or two walls, to a point, by a distance), for parts wider than
  the jaws; **turn** a knob (`turn`: until its pointer faces a mark, or by an angle); **slide** a part by a knob on its side
  (`slide`: a drawer);
- lay things out: `place_beside` (a set gap between two parts), `place_across` (a plank over two supports), `place_aside`
  (a free spot: the library checks the part's outline against everything it has seen);
- put a piece through a **hole** it fits (`openings`, `fits`, `place_in_opening`), a board into a board's slot
  (`place_in_slot`), a plate into a rack (`place_in_gap`), pour (`pour_plan`);
- say how a part can be held and how safe that is (`grips`).

What it keeps track of:
- a part's **identity** from look to look (`part.id`, `==`, `scene.get(part)`), also after `put` or `push` moved it; parts that
  touch are told apart by the outlines seen before;
- what stands **on** what (`part.on`): a block on a block, a knob and a coloured mark on a flat top;
- the neighbours: `pick_for` keeps the fingers off them, `put` carries over them and refuses a taken place (`'occupied'`);
- failure labels are **`Why`** strings with a `.detail` (what failed, where, by how much, what to change), and number
  arguments are **range-checked** (a value in cm where metres are wanted, or in degrees where radians are, raises
  `ValueError` saying so).

''' + s[b:]
rep('''   nearest to something).
2. **Say where''', '''   nearest to something, its colour: `sc.find('mark', color='red')`).
2. **Say where''')
rep('''`place_aside(r, part, dist, ...)`, `place_at(xy, ...)`, `place_in_slot(board, part, ...)`), with an orientation''',
    '''`place_aside(r, part)`, `place_beside(r, base, part, gap=...)`, `place_across(a, b, plank)`, `place_at(xy, ...)`,
   `place_in_slot(board, part, ...)`), with an orientation''')
rep('''Or an action that is not a placing: `pour_plan(source, target, ...)`.''',
    '''Or an action that is not a placing: `push(...)`, `turn(...)`, `slide(...)`
   (each does the whole action and looks again), `pour_plan(source, target, ...)`.''')
rep('''| `block` | anything else | `box` (if its top face has straight sides or is round; see below) |
''', '''| `block` | anything else, also a wide flat slab or a big closed box | `box` (if its top face has straight sides or is round; see below) |
| `wall` | one straight thin wall of a low fence of two or three (an L, a U): each wall is a part of its own | `box` |
| `knob` | a small raised grip on a flat top (a stove's, a radio's); `on` is the part it sits on | `pointer`: `az` (rad: where its nose points), `seen` (False: worked out, not seen), or None if it could not be told; `grip`: `az` (of the bar), `length`, `thickness`, `top`, `base` |
| `mark` | a patch of another colour on a flat top (a burner, a painted dot); `on` is the part it is on; `length` is its diameter | - |
''')
rep('''  `on`, `box` (below).
''', '''  `on`, `box` (below), `color` (one of `COLORS`: black, grey, white, red, orange, yellow, green, blue, purple, pink, brown,
  beige: the name nearest to its median colour, and light or shadow can shift it by one name), `rgb`.
''')
rep('''- **Stacks:** a part standing on another is split from it: both are parts (the lower one a `block`), and the upper
  part's `on` is the lower part (None for parts on the table).
''', '''- **Stacks:** a part standing on another is split from it: both are parts (the lower one a `block`), and the upper
  part's `on` is the lower part (None for parts on the table). A knob or a mark on a flat top is a part too (`on`: the
  slab). A place on a mark is a place on the slab there: `place_on(mark, part)`.
- **Touching parts** are seen as one only if they touched from the start. Parts seen apart once stay apart.
- **Hidden parts:** if the arm hides a part seen before, `see` waits and looks again.
- An open box (four walls) is a `tray` whose `box` has its sides; `inside['floor']` is the floor's height seen in it.
''')
rep('''- `Scene`: `.parts` (largest first), `.all(kind=None)`, `.find(kind=None, near=None, within=None, exclude=())` (the
  largest''', '''- `Scene`: `.parts` (largest first), `.all(kind=None, color=None)`, `.find(kind=None, near=None, within=None, exclude=(),
  color=None)` (the
  largest''')
a = s.index('`place_aside(r, part, dist, z=0.0')
b = s.index('`place_at(xy, z=0.0')
s = s[:a] + '''`place_aside(r, part, dist=None, z=0.0, avoid=(), ...)` → Place or None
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

''' + s[b:]
rep('''- **Labels:** `'perception'` (not found again), `'unreachable'` (no grasp reaches all the place's poses;''',
    '''- **Labels:** `'occupied'` (the place is taken: `.detail` names what stands there and the nearest free spot),
  `'perception'` (not found again), `'unreachable'` (no grasp reaches all the place's poses;''')
rep('''- `pads_above`: the pads' lower edge''', '''- A `tight_place` event in the trace: less than 8 mm are free between the place and a neighbour, so the hand or the part may
  push or topple it. Leave 2 cm or more where the task allows it.
- `pads_above`: the pads' lower edge''')
rep('''`put(r, held, place, wait=0.3''', '''`grips(part)` → list of `Rec`, the safest first
- **Does:** the ways to hold this part from above: `at` (what `pick_for`'s `at=` takes; None: not possible), `ok`, `deep` (m of
  the pads' height on the part), `lever` (m from the grip to the part's middle), `risk` (0 safe .. 1 likely to slip or swing),
  `why` (one sentence). `pick_for(at='auto')` takes the first possible one, and the `grip` event in the trace says how the part
  is held and why. From the shape only: weight, friction, cracks and bending are not seen.
- What makes a hold safe: deep pads on two flat or round sides, over the part's middle. Held off its middle, a part swings about
  the grip; held by the fingertips it can slide out downwards. A plate can only be pinched at its brim (no finger fits under
  the brim of a plate on the table), so stand it up while lifting: then the brim lies on the lower finger.

`put(r, held, place, wait=0.3''')
rep('''- **Does:** up, across at the place's hover height (over its obstacles), turning''', '''- **Does:** up, across at the place's hover height (over its obstacles and every part on the way), turning''')
rep('''`check_in(r, kind, place, within=0.03)`''', '''## Pushing

`push(r, part, against=None, to=None, distance=None, az=None, tries=6)` → `(Rec, None)` or `(None, Why)`
- **Needs:** a part standing on the table, at most 5.5 cm tall (a taller one would be knocked over: pick it up), the arm folded.
  Give one goal: `against`: a wall (a `wall`, or a heavy block that stays put) or a list of two walls; or `to`: an xy point
  for the part's middle; or `distance` (m) with `az` (rad, the direction).
- **Does:** comes down behind the part, pushes with both fingers spread on the middle of the face behind (a round part lies in
  their fork) at 3 cm/s, steps back, folds away, **looks again**, and pushes again until it is there. `against` lines a crooked
  square part up with the walls: first the wall straight ahead, then along it to the other.
- **Returns:** `Rec(part` (as seen now: use this one afterwards), `gaps` (m, one per wall; about 2 mm accurate), `left` (m, to the
  goal), `pushes`, `scene` (the last look)`)`.
- Accuracy: flush against walls within about 3 mm (accepted up to 8 mm); to a free point usually within 6 mm (accepted up to
  12 mm: a small crooked block can turn and overshoot). Read `left`. For an exact place, pick the part up instead.
- **Labels:** `'unreachable'` (no room for the fingers behind the part, or the arm does not reach there: `.detail`
  says which; a push towards the base is rarely possible), `'stuck'` (it did not get there), `'occupied'` (another part lies in the way), `'perception'`.

`gap_to(part, wall)` → `(gap, direction)`: the gap (m) between the part and the wall's near side, at the part's farther corner, and
the unit xy direction from the part to the wall.

## Turning a knob

`turn(r, knob, to=None, angle=None, pointing=None, tries=2)` → `(Rec, None)` or `(None, Why)`
- **Needs:** a part of kind `knob` from `see(r)`, the arm folded. Give one of `to`: a Part (e.g. the red `mark`) or an xy point that
  the pointer shall face, the shorter way round; or `angle`: how far to turn (rad, > 0 counter-clockwise from above). If an end stop
  is in the shorter way, use `angle` with the other sign.
- **Does:** grasps the grip bar from above, turns, lets go, folds away, **looks again** and corrects what is left.
- `pointing`: where the pointer points now, roughly (rad): only used when `knob.pointer` is None.
- **Returns:** `Rec(turned` (rad), `error` (rad still left), `knob` (as seen now), `scene)`. Accuracy: within about 3 degrees.
- **Labels:** `'unreachable'`, `'grasp_miss'`, `'perception'` (its pointer is not seen: give `pointing`), `'stuck'` (an end stop).

`check_in(r, kind, place, within=0.03)`''')
rep('''- `r.log(event, **values)`: your own events.''', '''- The robot blends its moves into one smooth motion and folds away while it already looks: you need no waiting moves.
- `r.log(event, **values)`: your own events.''')
s = s.replace('; v5: `compliant`', '; `compliant`').replace('New in v5', 'New')
open(f'{H}/API_v6.md', 'w').write(s)
print(len(s), 'characters,', s.count('\n'), 'lines; v5 mentions left:', s.count('v5'))
