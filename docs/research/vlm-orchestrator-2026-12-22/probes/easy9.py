"""Every call of library v7 that is taken as it is meant, or answered: run on a chest scene (development only).
  python3 run_trials9.py --robot smooth --task ../../../sealed/m8_tasks/chest.py --program probes/easy9.py --n 1 --seed0 84119 --workers 1 --out <dir>"""
from lib7 import *
import numpy as np


def run(r, sk):
    sc = see(r)
    lid, cube = sc.find('lid'), sc.find('block')
    n = [0, 0]

    def ok(what, f, want=lambda x: True):
        try:
            x = f()
            good = bool(want(x))
        except Exception as e:
            good, x = False, f'{type(e).__name__}: {e}'
        n[good] += 1
        r.log('easy', what=what, good=good, got=str(x)[:150] if not good else '')

    def says(what, f, *words):
        try:
            f()
            e = 'no error'
        except Exception as e_:
            e = f'{type(e_).__name__}: {e_}'
        good = all(w in e for w in words)
        n[good] += 1
        r.log('easy', what=what, good=good, got='' if good else e[:200])

    ok('all exclude', lambda: sc.all('block', exclude=(lid,)), lambda x: len(x) == 1)
    ok('all kind=None', lambda: sc.all(kind=None, exclude=[lid, cube]), lambda x: x == [])
    ok('protrusions of a lid', lambda: protrusions(lid), lambda x: isinstance(x, list))
    ok('protrusions of a block', lambda: protrusions(cube), lambda x: x == [])
    ok('2-D cross', lambda: np.cross([1.0, 0], [0, 1.0]), lambda x: x == 1)
    ok('2-D cross, many', lambda: np.cross(np.ones((5, 2)), [0, 1.0]), lambda x: x.shape == (5,))
    ok('3-D cross', lambda: np.cross([1.0, 0, 0], [0, 1.0, 0]), lambda x: x[2] == 1)
    ok('box width', lambda: (cube.box.width, cube.box.length), lambda x: 0.01 < x[0] <= x[1] < 0.05)
    ok('part base', lambda: cube.base, lambda x: x == 0)
    ok('hover below z', lambda: place_at(lid.center, z=0.07, hover=0.06), lambda x: x.hover > 0.07)
    says('slide of a knob on top', lambda: slide(r, lid, lid.knob, 0.05), 'sticks out of a SIDE', 'move_along')
    says('NaN place', lambda: place_at([np.nan, 0.1]), 'NaN')
    ok('move_line without R', lambda: r.move_line([0.15, 0.0, 0.14], T=1.0) or True)
    ok('move_line xy', lambda: r.move_line([0.15, 0.03]), lambda x: abs(r.tcp()[1] - 0.03) < 0.003)
    ok('move_line pose', lambda: r.move_line((np.r_[0.15, 0.0, 0.13], topdown_R(0.0)), topdown_R(0.0)))
    ok('lift', lambda: r.lift(0.01))
    ok('lift None', lambda: r.lift(0.01, None, 1.0))
    a = r.tcp()
    ok('move_line out of reach', lambda: r.move_line([0.45, 0.0, 0.05], topdown_R(0.0)), lambda x: x[0] is False or not x[0])
    ok('... stays', lambda: np.linalg.norm(r.tcp() - a), lambda x: x < 0.001)
    ok('fk pose', lambda: r.fk(r.q).p, lambda x: len(x) == 3)
    r.home()
    ok('pick a Part', lambda: globals().__setitem__('H', pick(r, cube, retries=1)), lambda x: H[0] is not None)
    held = H[0]
    ok('res.field', lambda: H.plan.az)
    ok('tcp_for a Place', lambda: held.tcp_for(place_at([0.12, 0.1]), turn=0), lambda x: len(x.p) == 3 and x.R.shape == (3, 3))
    ok('tcp_for unpacks', lambda: held.tcp_for([0.12, 0.1, 0.05]), lambda x: len(x) == 2)
    ok('info az', lambda: held.plan.info['az'])
    ok('carry to a Place', lambda: carry(r, held, place_at([0.13, 0.10])) or True, lambda x: abs(held.where(r)[2] - 0.04) < 0.004)
    ok('carry to xy', lambda: carry(r, held, [0.14, 0.10]) or True, lambda x: abs(held.where(r)[2] - 0.04) < 0.004)
    ok('move_object to a Place', lambda: move_object(r, held, place_at([0.13, 0.11], z=0.02)) or True)
    ok('reorient pivot xy', lambda: reorient(r, held, np.radians(10), pivot=held.where(r)[:2]) or True)
    ok('reorient back, to xy', lambda: reorient(r, held, np.radians(-10), pivot='grip', to=[0.13, 0.10]) or True)
    ok('lower to a Place', lambda: lower(r, held, place_at([0.13, 0.10])) or True)
    ok('r.let_go', lambda: r.let_go(held) or True)
    miss = Two((None, Why('unreachable', 'x')))
    says('field of a failure', lambda: miss.moved, 'unpack', 'unreachable')
    says('held None', lambda: carry(r, None, [0.1, 0.1, 0.1]), 'held is None')
    r.report(easy_ok=n[1], easy_bad=n[0])
    return None if n[0] == 0 else 'easy_failed'
