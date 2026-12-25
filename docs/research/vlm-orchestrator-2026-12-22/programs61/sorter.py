"""Shape sorter on library v5: the gate program (PLAN.md, milestone 5). Task decisions only: the box is the largest
block, each piece goes through the opening it fits, one piece after the other."""
from lib61 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception', blocks=len(blocks))
        box = max(blocks, key=lambda p: p.length * p.width)
        pieces = [p for p in blocks if p != box]
        if len(openings(box)) < 2:
            return s.fail('perception', openings=len(openings(box)))
    for k, piece in enumerate(pieces[:2]):
        with step(r, f'insert {k + 1}') as s:
            sc = see(r)
            bx, p = sc.get(box), sc.get(piece)
            if bx is None or p is None:
                return s.fail('perception', box=bx is not None, piece=p is not None)
            hole = next((o for o in openings(bx) if fits(p, o)), None)
            if hole is None:
                return s.fail('perception', why='no opening fits this piece')
            dest = place_in_opening(bx, hole, p)
            held, why = pick_for(r, p, dest)
            if held is None:
                return s.fail(why, detail=why.detail)
            why = put(r, held, dest)
            if why:
                return s.fail(why)
    return None
