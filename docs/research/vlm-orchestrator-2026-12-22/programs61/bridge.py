"""Toy bridge on library v6 (PLAN.md, milestone 7). Task decisions only: which part is the plank (the longest), how far
apart the pillars stand (gap at least 4 cm, the plank must reach both), pillars first, plank last."""
from lib61 import *

GAP = 0.052                # clear gap between the pillars (task: at least 4 cm)


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        parts = sorted(sc.parts, key=lambda p: -p.length)
        if len(parts) < 3:
            return s.fail('perception', parts=len(parts))
        plank, a, b = parts[0], parts[1], parts[2]
    with step(r, 'pillar') as s:
        todo = [(a, b), (b, a)]                       # keep one, bring the other beside it: whichever works
        for base, moved in todo:
            spot = place_beside(r, base, moved, gap=GAP)
            if spot is None:
                why = 'unreachable'
                continue
            held, why = pick_for(r, moved, spot)
            if held is None:
                continue
            why = put(r, held, spot, relax=True)
            break
        if why:
            return s.fail(why)
    with step(r, 'plank') as s:
        sc = see(r)
        plank, a, b = sc.get(plank), sc.get(a), sc.get(b)
        if plank is None or a is None or b is None:
            return s.fail('perception', plank=plank is not None, a=a is not None, b=b is not None)
        top = place_across(a, b, plank)
        held, why = pick_for(r, plank, top)
        if held is None:
            return s.fail(why)
        why = put(r, held, top, relax=True)
        if why:
            return s.fail(why)
    return None
