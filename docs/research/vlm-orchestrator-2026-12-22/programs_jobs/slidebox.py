"""Sliding-lid box as jobs (jobs.py): the block on the pedestal, then the lid shut. Each starts from the scene as it is."""
from lib7 import *
from jobs import Job, work

JOBS_TRIES = True
xy = lambda p: np.asarray(p.center, float)[:2]


def setup(w):
    """What stands where, from the first look that shows it."""
    if getattr(w, 'knob', None) is not None:
        return None
    sc = w.sc
    box = max(sc.parts, key=lambda p: p.length * p.width)
    knob = sc.find('knob') or sc.find('lid')
    ped = min((p for p in sc.all('block', exclude=[box, knob])), key=lambda p: -p.n, default=None)
    if knob is None or ped is None or box.box is None:
        return 'perception'
    at = np.asarray(knob.knob.center if knob.kind == 'lid' else knob.center, float)[:2]
    w.u = box.box.u * np.sign((at - box.box.center) @ box.box.u)          # out over the end the knob is near
    w.box, w.knob, w.ped, w.home, w.back, w.block = box, knob, ped, at, None, None


def knob_now(w):
    return w.sc.find('knob', near=w.home + w.u * 0.04, within=0.07) or w.sc.find('lid', near=w.home + w.u * 0.04, within=0.07)


def out_by(w):
    """How far the lid is open (m), as seen now; None if its knob is not seen."""
    k, b = knob_now(w), w.sc.get(w.box)
    if k is None:
        return None
    same = b is not None and abs(b.length - w.box.length) < 0.004 and abs(b.width - w.box.width) < 0.004        # shut: has the box itself moved?
    return float((xy(k) - w.home - (xy(b) - xy(w.box) if same else 0.0)) @ w.u)


def on_pedestal(w):
    if setup(w):
        return False
    b = w.block and w.sc.get(w.block) or next((p for p in w.sc.all('block', exclude=[w.box, w.ped]) if p.on is not None and p.on == w.ped), None)
    p = w.sc.get(w.ped) or w.ped
    return b is not None and b.top > p.top + 0.02 and np.linalg.norm(xy(b) - xy(p)) < 0.007


def shut(w):
    s = out_by(w)
    return s is not None and s < 0.0045


def slide_lid(w, by):
    k = knob_now(w)
    if k is None:
        return 'perception'
    res, why = move_along(w.r, along_track(k, w.u * np.sign(by), abs(by)))
    w.sc = w.sc if res is None or res.scene is None else res.scene
    w.back = res.back if res is not None else w.back
    return why


def block_out(w):
    why = setup(w)
    if why:
        return why
    ped = w.sc.get(w.ped) or w.ped
    loose = next((p for p in w.sc.all('block', exclude=[w.box, w.ped]) if p.width < 0.030 and p.length < 0.045), None)
    if loose is None:                                              # it is in the box: open that
        s = out_by(w)
        if s is None:
            return 'perception'
        if s < 0.065:
            why = slide_lid(w, 0.077 - s)
            if why:
                return why
        box = w.sc.get(w.box) or w.box
        loose = w.sc.find('block', near=box.inside.center if box.inside is not None else box.center, within=0.05, exclude=[box, ped])
    w.block = loose
    return w.move(loose, None if loose is None else place_on(ped, loose))


def shut_lid(w):
    s = out_by(w)
    if s is None:
        return 'perception'
    if w.back is not None and w.tried == 0 and abs(w.back.s0 - s) < 0.01:
        res, why = move_along(w.r, w.back)
        return why
    return slide_lid(w, -(s + 0.004))


def run(r, sk, tries=1):
    return work(r, [Job('block on the pedestal', on_pedestal, block_out), Job('lid shut', shut, shut_lid)], tries)
