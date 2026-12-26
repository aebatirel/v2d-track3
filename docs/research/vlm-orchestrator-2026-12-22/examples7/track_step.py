"""The same with the general step: the drawer's path is said once; the grip, the way there and the way out are the library's."""
from lib7 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        parts = sc.all('block') + sc.all('board')
        if len(parts) < 2:
            return s.fail('perception', parts=len(parts))
        cab = max(parts, key=lambda p: p.length * p.width)
        marker = min((p for p in parts if p != cab), key=lambda p: abs(p.width - 0.021))
        knobs = protrusions(cab)
        if not knobs:
            return s.fail('perception', knob=False)
        k = knobs[0]
# [doc
    with step(r, 'open') as s:
        res, why = move_along(r, along_track(cab, k.normal, 0.066, feature=k))
        if res is None:
            return s.fail(why)
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)
# doc]
    with step(r, 'marker in') as s:
        mk = res.scene.get(marker)
        if mk is None:
            return s.fail('perception', marker=False)
        inside = k.base + k.normal * (res.moved / 2 - 0.006)           # the middle of the part of the drawer that is out
        dest = place_at(inside, z=0.010, hover=cab.top + 0.012, clear=[(cab.center, 0.08, cab.top)],
                        orient=('axis', k.az + np.pi / 2), open_to=mk.width + 0.006)
        held, why = pick_for(r, mk, dest)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest)
        if why:
            return s.fail(why)
# [doc
    # ... put something in, then (res.back is the way back) ...
    with step(r, 'close') as s:
        res, why = move_along(r, res.back)
        if res is None:
            return s.fail(why)
    return None
# doc]
