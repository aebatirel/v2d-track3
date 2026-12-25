"""Drawer on library v5: the gate program (PLAN.md, milestone 5). Task decisions only: the cabinet is the largest
block and the marker the other part; pull the drawer out short of its end stop (it runs out 7.0-8.5 cm); the marker
lies across the drawer in the middle of the part that is out (its floor 1 cm up, the panel 6 mm thick: task
description); push the drawer back in."""
from lib61 import *

PULL = 0.066           # m: 4 mm short of the shortest end stop (7.0 cm); it springs back a little on release
PANEL = 0.006          # the drawer's front panel (task description)
FLOOR = 0.010          # the drawer's floor above the table (task description)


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
    with step(r, 'open') as s:
        out, why = slide(r, cab, knobs[0], PULL)
        if why:
            return s.fail(why, detail=why.detail)
        s.note(moved_mm=round(out.moved * 1000, 1), stopped=out.stopped, shift=out.part_shift)
    with step(r, 'marker in') as s:
        sc = out.scene
        mk = sc.get(marker) if sc is not None else None
        if mk is None:
            return s.fail('perception', marker=False)
        k = out.feature                                       # the knob where it is now (moved with the drawer)
        n = k.normal
        inside = k.base - n * (PANEL + out.moved / 2)          # the middle of the part of the tray that is out
        across = float(np.arctan2(n[0], -n[1]))                # along the panel
        dest = place_at(inside, z=FLOOR, hover=cab.top + 0.012, clear=[(cab.center, 0.08, cab.top)],
                        orient=('axis', across), open_to=mk.width + 0.006)
        held, why = pick_for(r, mk, dest)
        if held is None:
            return s.fail(why, detail=why.detail)
        why = put(r, held, dest)
        if why:
            return s.fail(why)
    with step(r, 'close') as s:
        out2, why = slide(r, cab, out.feature, -(out.moved + 0.012))
        if why:
            return s.fail(why, detail=why.detail)
        s.note(moved_mm=round(out2.moved * 1000, 1), stopped=out2.stopped, shift=out2.part_shift)
    return None
