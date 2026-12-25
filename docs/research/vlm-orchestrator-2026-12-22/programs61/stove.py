"""Pot on the burner, knob to the mark, on library v6 (PLAN.md, milestone 7). Task decisions only: which part is which (the
burner is the black patch, the mark the red one), the pot first, the pointer to the mark; at the start it points roughly
to the front edge, towards the arm (task)."""
from lib61 import *


def run(r, sk):
    with step(r, 'pot') as s:
        sc = see(r)
        pot, burner = sc.find('cup'), sc.find('mark', color='black')
        if pot is None or burner is None:
            return s.fail('perception', pot=pot is not None, burner=burner is not None)
        spot = place_on(burner, pot)
        held, why = pick_for(r, pot, spot)
        if held is None:
            return s.fail(why)
        why = put(r, held, spot, relax=True)
        if why:
            return s.fail(why)
    with step(r, 'knob') as s:
        sc = see(r)
        knob, mark = sc.find('knob'), sc.find('mark', color='red')
        if knob is None or mark is None:
            return s.fail('perception', knob=knob is not None, mark=mark is not None)
        done, why = turn(r, knob, to=mark, pointing=np.arctan2(-knob.center[1], -knob.center[0]))
        if done is None:
            return s.fail(why)
    return None
