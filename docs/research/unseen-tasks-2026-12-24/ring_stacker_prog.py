"""Ring stacker on library v5. Task decisions: the stand is the tallest part (a peg on a plate, mostly seen as a
'lid'), the rings are the other two, the wider one goes first; each is centred over the peg by looking at it in the
jaws and lowered, giving way sideways, to what is below it."""
from lib5 import *

PLATE = 0.008          # m: the base plate's thickness (task description: 7-9 mm), if it is not seen


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        if len(sc.parts) != 3:
            return s.fail('perception', parts=len(sc.parts))
        stand = max(sc.parts, key=lambda p: p.top)
        rings = sorted((p for p in sc.parts if p != stand), key=lambda p: -p.width)
        if stand.top < 0.035:
            return s.fail('perception', stand=False)
        if stand.knob is not None:
            peg, z = stand.knob.center, stand.knob.base_top    # the peg, the plate's top
        else:
            peg, z = stand.P[stand.P[:, 2] > stand.top - 0.006, :2].mean(0), PLATE
    for k, ring in enumerate(rings):
        with step(r, f'ring {k + 1}') as s:
            dest = place_at(peg, z=z, hover=stand.top + 0.010, clear=[(peg, 0.012, stand.top)])
            dest.pads_above = 0.005             # the ring's lower edge stays in view below the pads, and
            dest.look = True                    # `put` centres it over the peg by looking
            held, why = pick_for(r, ring, dest)
            if held is None:
                return s.fail(why, detail=why.detail)
            why = put(r, held, dest, compliant=True)       # the peg's round tip leads the hole in
            if why:
                return s.fail(why)
        z += ring.top
    return None
