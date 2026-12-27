"""Bottle on a coaster as jobs (jobs.py): the cube off the coaster, then the bottle standing on it. Each starts from the scene as it is."""
from lib7 import *
from jobs import Job, work

JOBS_TRIES = True


def setup(w):
    if getattr(w, 'coaster', None) is not None:
        return None
    cube = next((p for p in w.sc.all('block') if p.on is not None), None)
    if cube is None:
        return 'perception'
    w.cube, w.coaster = cube, cube.on
    w.at = np.asarray(cube.on.center, float)[:2]


def over_coaster(w, z0, z1):
    P = w.sc.P_all
    return P[(np.linalg.norm(P[:, :2] - w.at, axis=1) < 0.035) & (P[:, 2] > z0) & (P[:, 2] < z1)]


def cleared(w):
    """No small block on the coaster (the bottle standing there does not count)."""
    return not setup(w) and (len(over_coaster(w, 0.075, 0.13)) > 30 or len(over_coaster(w, 0.016, 0.045)) < 40)


def stands(w):
    if setup(w):
        return False
    neck = over_coaster(w, 0.078, 0.13)[:, :2]                      # the camera sees one side only: on the thin neck that shifts the middle least
    if len(neck) <= 30:
        return False
    off = float(np.linalg.norm((np.percentile(neck, 2, axis=0) + np.percentile(neck, 98, axis=0)) / 2 - w.at))
    w.r.log('stands', off_mm=round(1000 * off, 1))
    return off < 0.013


def lying(w):
    return next((p for p in w.sc.parts if p.rod is not None), None)


def clear(w):
    why = setup(w)
    if why:
        return why
    cube = w.sc.get(w.cube) or next((p for p in w.sc.all('block') if np.linalg.norm(np.asarray(p.center)[:2] - w.at) < 0.03), None)
    b = lying(w)
    return w.move(cube, None if cube is None else place_aside(w.r, cube, avoid=[b] if b is not None else []))


def stand(w):
    b = lying(w)
    return w.move(b, None if b is None else place_upright(w.sc.get(w.coaster) or w.coaster, b))


def run(r, sk, tries=1):
    return work(r, [Job('cube off the coaster', cleared, clear), Job('bottle stands', stands, stand)], tries)
