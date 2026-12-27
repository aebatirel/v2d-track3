"""The goal of the sliding-lid box as the camera sees it (from the task text; written by hand, not by a model)."""
import numpy as np


def check(r, sc, first):
    knob0 = first.find('knob') or first.find('lid')
    knob = sc.find('knob', near=knob0, within=0.10) or sc.find('lid', near=knob0, within=0.10) if knob0 is not None else None
    on = [p for p in sc.all('block') if p.on is not None and p.on.kind == 'block' and p.width < 0.03 and p.on.width < 0.045]
    if not on:
        return 'block_not_on_pedestal'
    if min(np.linalg.norm(np.asarray(p.center)[:2] - np.asarray(p.on.center)[:2]) for p in on) > 0.008:
        return 'block_off_centre'
    if knob is None:
        return None
    return 'lid_open' if np.linalg.norm(np.asarray(knob.center)[:2] - np.asarray(knob0.center)[:2]) > 0.0045 else None
