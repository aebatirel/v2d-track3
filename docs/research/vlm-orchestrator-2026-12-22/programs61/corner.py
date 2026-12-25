"""Big box into the corner of the fence, small box on top, on library v6 (PLAN.md, milestone 7). Task decisions only: which
box is which, both walls, the push before the stacking."""
from lib61 import *


def run(r, sk):
    with step(r, 'push') as s:
        sc = see(r)
        walls = sc.all('wall')
        boxes = sorted(sc.all('block'), key=lambda p: p.length)
        if len(walls) != 2 or len(boxes) != 2:
            return s.fail('perception', walls=len(walls), boxes=len(boxes))
        small, big = boxes
        done, why = push(r, big, against=walls)
        if done is None:
            return s.fail(why)
        s.note(pushes=done.pushes, gaps_mm=[round(g * 1000, 1) for g in done.gaps])
    with step(r, 'stack') as s:
        big = done.part
        small = done.scene.find('block', near=small.center, exclude=[big])
        if small is None:
            return s.fail('perception')
        spot = place_on(big, small)
        held, why = pick_for(r, small, spot)
        if held is None:
            return s.fail(why)
        why = put(r, held, spot, relax=True)
        if why:
            return s.fail(why)
    return None
