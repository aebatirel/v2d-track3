"""Tower on library v5: the gate program (PLAN.md, milestone 5). Task decisions only: the blocks by size (widest at
the bottom), the order, each block centred on the one below with its sides lined up with it."""
from lib61 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        blocks = sorted(sc.all('block'), key=lambda p: -p.width)
        if len(blocks) != 3:
            return s.fail('perception', blocks=len(blocks))
    order = [(blocks[1], blocks[0]), (blocks[2], blocks[1])]       # middle onto widest, narrowest onto middle
    for k, (upper, lower) in enumerate(order):
        with step(r, f'stack {k + 1}') as s:
            sc = see(r)
            up, lo = sc.get(upper), sc.get(lower)
            if up is None or lo is None:
                return s.fail('perception', upper=up is not None, lower=lo is not None)
            dest = place_on(lo, up, orient=('faces', lo.box.yaw) if lo.box is not None else None)
            held, why = pick_for(r, up, dest)
            if held is None:
                return s.fail(why, detail=why.detail)
            why = put(r, held, dest)
            if why:
                return s.fail(why)
    return None
