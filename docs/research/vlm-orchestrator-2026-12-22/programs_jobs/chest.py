"""Chest with a hinged lid as jobs (jobs.py): the cube in the chest, then the lid shut. Each starts from the scene as it is."""
from lib7 import *
from jobs import Job, work

JOBS_TRIES = True


def setup(w):
    if getattr(w, 'lid', None) is not None:
        return None
    lid = w.sc.find('lid')
    cube = w.sc.find('block', exclude=lid)
    if lid is None or cube is None:
        return 'perception'
    w.lid, w.cube, w.back, w.put_in = lid, cube, None, False


def is_open(w):
    lid = w.sc.find('lid')
    return lid is None or lid.open is not None


def loose_cube(w):
    """The cube, if it is seen anywhere but in the chest."""
    box = w.lid.box
    for p in w.sc.all('block', exclude=w.lid):
        d = np.asarray(p.center, float)[:2] - box.center
        if p.length < 0.034 and not (abs(d @ box.u) < box.size[0] / 2 and abs(d @ box.v) < box.size[1] / 2 and p.top < w.lid.knob.base_top + 0.002):
            return p


def cube_in(w):
    return not setup(w) and w.put_in and loose_cube(w) is None


def shut(w):
    return not is_open(w)


def put_cube(w):
    why = setup(w)
    if why:
        return why
    w.put_in = False
    if w.tried and w.sc.find('tray') is None and w.back is not None:      # half open: the chest cannot be seen. Shut it and open it again
        move_along(w.r, w.back, hold='press')
        w.back = None
        w.look()
    if not is_open(w) or w.sc.find('tray') is None:
        res, why = move_along(w.r, about_hinge(w.sc.find('lid') or w.lid, np.radians(70 + 15 * (w.tried % 2)), side='far'))
        if res is None:
            return why
        w.back, w.sc = res.back, res.scene
    chest, cube = w.sc.find('tray'), loose_cube(w) or w.sc.get(w.cube)
    if chest is None or cube is None:
        return 'perception'
    why = w.move(cube, place_in(chest, cube))
    w.put_in = not why
    return why


def shut_lid(w):
    if w.back is None:
        return 'perception'
    res, why = move_along(w.r, w.back, hold=('auto', 'grip')[w.tried % 2])
    if res is not None:
        w.back = res.back if abs(res.path.s0) > np.radians(4) else w.back
    return why


def run(r, sk, tries=1):
    return work(r, [Job('cube in the chest', cube_in, put_cube), Job('lid shut', shut, shut_lid)], tries)
