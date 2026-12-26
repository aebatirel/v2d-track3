"""Chest with a hinged lid on library v7 (PLAN.md, milestone 9): the general step swings the lid open and shut."""
from lib7 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block', exclude=lid)
        if lid is None or cube is None:
            return s.fail('perception', lid=lid is not None, cube=cube is not None)
    with step(r, 'open') as s:
        res, why = move_along(r, about_hinge(lid, np.radians(70), side='far'))
        if res is None:
            return s.fail(why)
        s.note(opened_deg=round(float(np.degrees(res.moved)), 1), stopped=res.stopped)
    with step(r, 'cube') as s:
        sc = res.scene
        chest, cube = sc.find('tray'), sc.get(cube) or cube
        if chest is None:
            return s.fail('perception', chest=False)
        place = place_in(chest, cube)
        held, why = pick_for(r, cube, place)
        if held is None:
            return s.fail(why)
        why = put(r, held, place)
        if why:
            return s.fail(why)
    with step(r, 'shut') as s:
        res, why = move_along(r, res.back)
        if res is None:
            return s.fail(why)
        s.note(left_deg=round(float(np.degrees(res.path.s0)), 1))
    return None
