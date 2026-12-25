"""Toy block into the toy box, lid off and on again, on library v6 (PLAN.md, milestone 7). Task decisions only: the
order, the lid's skirt depth (task description), and which part is which (the lid has a knob, the box is open)."""
from lib61 import *

SKIRT = 0.007              # the lid's skirt under its plate (task)


def run(r, sk):
    with step(r, 'lid off') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        aside = place_aside(r, lid, z=SKIRT)
        if aside is None:
            return s.fail('unreachable')
        held, why = pick_for(r, lid, aside)
        if held is None:
            return s.fail(why)
        why = put(r, held, aside)
        if why:
            return s.fail(why)
    with step(r, 'block in') as s:
        sc = see(r)
        box, toy = sc.find('tray'), sc.find('block', exclude=[sc.get(lid)])
        if box is None or toy is None:
            return s.fail('perception')
        inside = place_in(box, toy, floor=0.004)
        held, why = pick_for(r, toy, inside)
        if held is None:
            return s.fail(why)
        why = put(r, held, inside)
        if why:
            return s.fail(why)
    with step(r, 'lid on') as s:
        sc = see(r)
        box, lid = sc.find('tray'), sc.find('lid')
        if box is None or lid is None:
            return s.fail('perception')
        seat = place_on(box, lid, depth=SKIRT, orient=('faces', box.box.yaw))
        held, why = pick_for(r, lid, seat)
        if held is None:
            return s.fail(why)
        why = put(r, held, seat, relax=True)
        if why:
            return s.fail(why)
    return None
