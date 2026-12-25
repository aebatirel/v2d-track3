"""Plate into the dish rack on library v4: the gate program (PLAN.md, milestone 4), on the generic primitives (see
a disc and a rack; place_in_gap: edge pinch, reorient to stand it up, look at the held part, lower into the gap).
Task decisions: which part goes where, and the video's numbers (clearances, descent speed, release wait)."""
from lib61 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        plate, rack = sc.find('disc'), sc.find('rack')
        if plate is None or rack is None:
            return s.fail('perception', plate=plate is not None, rack=rack is not None)
        if not rack.rack.free:
            return s.fail('perception', why='no free gap')
    gp = place_in_gap(rack, plate, enter_clear=sk['clearance_at_enter_over_dish_height'],
                      hover_clear=sk['hover_clearance_over_dish_height'],
                      descent_speed=sk['final_descent_speed_mps'] / TIME_SCALE, wait=sk['release_wait_s'] * TIME_SCALE)
    with step(r, 'pick') as s:
        held, why = pick_for(r, plate, gp)
        if held is None:
            return s.fail(why)
    with step(r, 'into the rack') as s:
        why = put(r, held, gp)
        if why:
            return s.fail(why)
    return None
