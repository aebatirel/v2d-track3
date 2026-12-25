"""Mug into the basket, handle to +x, on library v3: the gate program (PLAN.md). Task decisions only: which part is
which, the orientation goal, the basket's floor (task description) and which video numbers to use."""
from lib61 import *

FLOOR = 0.004                      # the basket's floor is 4 mm thick (task description)


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        mug, basket = sc.find('cup'), sc.find('tray')
        if mug is None or basket is None or mug.handle is None:
            return s.fail('perception', mug=mug is not None, basket=basket is not None)
    k = mug.top / sk['cup_height_m']                                   # robot / video size ratio
    dest = place_in(basket, mug, floor=FLOOR, orient=('handle', 0.0),
                    clear_over=sk['lift_clearance_over_container_rim_over_H'] * mug.top,
                    descent_speed=sk['descent_speed_mps_last_5cm'] * k)
    with step(r, 'pick') as s:
        held, why = pick_for(r, mug, dest, at='rim' if sk['grasp_height_on_cup_over_H'] > 0.6 else 'mid')
        if held is None:
            return s.fail(why)
    with step(r, 'put') as s:
        why = put(r, held, dest, wait=sk['phases_s']['release_wait'] * TIME_SCALE)
        if why:
            return s.fail(why)
    check_in(r, 'cup', dest, within=0.05)
    return None
