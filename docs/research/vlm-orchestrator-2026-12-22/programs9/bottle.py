"""Bottle on a coaster on library v7 (PLAN.md, milestone 9): the general step stands the bottle up."""
from lib7 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        bottle = next((p for p in sc.parts if p.rod is not None), None)
        cube = next((p for p in sc.all('block') if p.on is not None), None)
        if bottle is None or cube is None:
            return s.fail('perception', bottle=bottle is not None, cube=cube is not None)
        coaster = cube.on
    with step(r, 'cube') as s:
        aside = place_aside(r, cube, avoid=[bottle])
        if aside is None:
            return s.fail('unreachable')
        held, why = pick_for(r, cube, aside)
        if held is None:
            return s.fail(why)
        why = put(r, held, aside)
        if why:
            return s.fail(why)
    with step(r, 'stand') as s:
        sc = see(r)
        bottle = next((p for p in sc.parts if p.rod is not None), None)
        if bottle is None:
            return s.fail('perception', bottle=False)
        place = place_upright(sc.get(coaster) or coaster, bottle)
        held, why = pick_for(r, bottle, place)
        if held is None:
            return s.fail(why)
        why = put(r, held, place)
        if why:
            return s.fail(why)
    return None
