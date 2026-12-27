"""The goal of the sliding-lid box as the camera sees it (from the task text; written by hand, not by a model). It works on the points over the place
where the pedestal stood at the start: a block on a pedestal looks like a lid with a knob to see()."""
import numpy as np

xy = lambda p: np.asarray(p.center, float)[:2]


def check(r, sc, first):
    box = max(first.parts, key=lambda p: p.length * p.width)
    knob0 = first.find('knob') or first.find('lid')
    ped = max((p for p in first.all('block', exclude=[box, knob0])), key=lambda p: p.n, default=None)
    if ped is not None:
        P = sc.P_all[np.linalg.norm(sc.P_all[:, :2] - xy(ped), axis=1) < 0.045]
        up = P[P[:, 2] > ped.top + 0.022]
        if len(up) < 40:
            return 'block_not_on_pedestal'
        mid = lambda X: (np.percentile(X[:, :2], 3, axis=0) + np.percentile(X[:, :2], 97, axis=0)) / 2
        base = sc.get(ped)
        c = xy(base) if base is not None and base.kind == 'block' and abs(base.top - ped.top) < 0.005 else xy(ped)
        if np.linalg.norm(mid(up) - c) > 0.009:
            b = min(sc.parts, key=lambda p: np.linalg.norm(xy(p) - mid(up)) + abs(p.top - up[:, 2].max()))
            return 'block_off_centre', b
    knob = None if knob0 is None else sc.find('knob', near=knob0, within=0.10) or sc.find('lid', near=knob0, within=0.05)
    now = sc.get(box)
    if knob is None or box.box is None:
        return None
    same = now is not None and now.box is not None and abs(now.length - box.length) < 0.004 and abs(now.width - box.width) < 0.004
    moved = xy(now) - xy(box) if same else 0.0                    # the box itself may have been moved a little
    left = abs(float((xy(knob) - xy(knob0) - moved) @ np.asarray(box.box.u, float)[:2]))
    return ('lid_open', knob) if left > 0.0045 else None
