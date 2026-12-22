"""Lid off, set aside, lid back on, on library v3.1: the gate program (PLAN.md, milestone 2). Task decisions only:
the lid's skirt depth and the plate's overhang (task description), where the lid rests on the table (on its
skirt), how far aside it goes and the last descent's speed (video), and the required checkpoint."""
from lib3 import *

SKIRT, OVERHANG = 0.008, 0.003     # skirt depth under the plate, plate overhang past the pot's wall (task)


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
    D = 2 * (lid.radius - OVERHANG)                                    # pot diameter
    k = D / sk['pot_diameter_m']                                       # robot / video size ratio
    aside = place_aside(r, lid, sk['aside_distance_over_pot_d'] * D, z=SKIRT, scene=sc)
    if aside is None:
        return 'unreachable'
    with step(r, 'lid off') as s:
        held, why = pick_for(r, lid, aside)
        if held is None:
            return s.fail(why)
        why = put(r, held, aside)
        if why:
            return s.fail(why)
    r.checkpoint('aside', target=aside.xy)
    with step(r, 'look again') as s:
        sc = see(r)
        pot = sc.find('cup', near=lid.center, within=0.04)
        lid2 = sc.find('lid', near=aside.xy, within=0.04)
        if pot is None or lid2 is None:
            return s.fail('not_removed' if pot is None else 'perception')
    seat = place_on(pot, lid2, depth=SKIRT, descent_speed=sk['final_descent_speed_mps'] * k)
    with step(r, 'lid on') as s:
        held, why = pick_for(r, lid2, seat)
        if held is None:
            return s.fail(why)
        why = put(r, held, seat)
        if why:
            return s.fail(why)
    return None
