"""Jar on library v6.1, written after the 24 model sessions (PLAN.md, milestone 8). Task decisions only: the wide cup is
the jar, the narrow one holds the beads; pour, cup back where it stood, the lid (skirt 8 mm: task text) on the jar."""
from lib61 import *

SKIRT = 0.008


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        cups = sorted(sc.all('cup'), key=lambda p: p.radius)
        lid = sc.find('lid')
        if len(cups) != 2 or lid is None:
            return s.fail('perception', cups=len(cups), lid=lid is not None)
        cup, jar = cups
    with step(r, 'pour') as s:
        pp = pour_plan(cup, jar)
        held, why = pick_for(r, cup, pp)
        if held is None:
            return s.fail(why)
        why = pour_into(r, held, pp) or put(r, held, place_at(cup.center))
        if why:
            return s.fail(why)
    with step(r, 'lid') as s:
        jar_now = see(r).get(jar) or jar
        on = place_on(jar_now, lid, depth=SKIRT)
        held, why = pick_for(r, lid, on)
        if held is None:
            return s.fail(why)
        why = put(r, held, on, compliant=True)
        if why:
            return s.fail(why)
    return None
