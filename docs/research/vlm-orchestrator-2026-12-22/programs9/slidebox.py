"""Sliding-lid box on library v7 (PLAN.md, milestone 9): the general step slides the lid open and shut by its knob."""
from lib7 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        box = max(sc.parts, key=lambda p: p.length * p.width)
        knob = sc.find('knob') or sc.find('lid')
        pedestal = min((p for p in sc.all('block', exclude=[box, knob])), key=lambda p: -p.n, default=None)
        if knob is None or pedestal is None or box.box is None:
            return s.fail('perception', knob=knob is not None, pedestal=pedestal is not None)
        at = knob.knob.center if knob.kind == 'lid' else knob.center
        u = box.box.u * np.sign((at - box.box.center) @ box.box.u)          # out over the end the knob is near
    with step(r, 'open') as s:
        res, why = move_along(r, along_track(knob, u, 0.077), enough=0.85)
        if res is None:
            return s.fail(why)
        s.note(moved_mm=round(res.moved * 1000, 1), stopped=res.stopped)
    with step(r, 'block') as s:
        sc = res.scene
        box, pedestal = sc.get(box), sc.get(pedestal) or pedestal
        block = None if box is None else sc.find('block', near=box.inside.center if box.inside is not None else box.center, within=0.03, exclude=[box, pedestal])
        if block is None:
            return s.fail('perception', block=False)
        place = place_on(pedestal, block)
        held, why = pick_for(r, block, place)
        if held is None:
            return s.fail(why)
        why = put(r, held, place)
        if why:
            return s.fail(why)
    with step(r, 'shut') as s:
        res, why = move_along(r, res.back)
        if res is None:
            return s.fail(why)
        s.note(moved_mm=round(res.moved * 1000, 1), stopped=res.stopped)
    return None
