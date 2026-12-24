"""Milestone 5 diagnostic (reads the true scene, after inference only): for programs5/sorter.py, each piece's true
xy when the final descent starts, against its hole's true centre; and the box's shift per step. Usage:
python probes/m5_sorter_align.py <seed0> <n> [program]"""
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
TASK = os.path.join(HERE, '..', '..', '..', 'sealed', 'm4_tasks', 'sorter.py')


def one(args):
    seed, prog = args
    import harness4
    mod = harness4.task_module(TASK)
    r = harness4.run_trial(TASK, seed, prog, time_limit=60, wall_limit=180, diag_bodies=('cube', 'cyl', 'sorter'))
    sd = r['log']['scene']
    s = mod.SorterScene(**{k: tuple(v) if isinstance(v, list) else v for k, v in sd.items()})
    xr, xs = s.hole_centres()
    out = []
    evs = r['log']['events']
    for i, e in enumerate(evs):
        if e['ev'] != 'lower':
            continue
        prev = [x for x in evs[:i] if 'cube_xyz_mm' in x][-1]               # the last event before the descent
        box = np.array(prev['sorter_xyz_mm'][:2]) / 1000
        b0 = np.asarray(sd['box_xy'])
        piece = 'cube' if prev['cube_xyz_mm'][2] > 20 else 'cyl'
        hx = xs if piece == 'cube' else xr
        u = np.array([np.cos(sd['box_yaw']), np.sin(sd['box_yaw'])])
        hole = box + u * hx                       # the box's yaw assumed unchanged (its shift is logged)
        pxy = np.array(prev[f'{piece}_xyz_mm'][:2]) / 1000
        err = (pxy - hole) * 1000
        looks = [x.get('err_mm') for x in evs[:i] if x['ev'] == 'held_look'][-2:]
        out.append(dict(piece=piece, looks=looks, err_mm=np.round(err, 1).tolist(), err_norm=round(float(np.linalg.norm(err)), 1),
                        target_vs_hole_mm=np.round((np.asarray(e['target'][:2]) - hole) * 1000, 1).tolist(),
                        box_shift_mm=round(float(np.linalg.norm(box - b0) * 1000), 1)))
    return seed, r['failure'], out


if __name__ == '__main__':
    s0, n = int(sys.argv[1]), int(sys.argv[2])
    prog = os.path.abspath(sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, 'programs5', 'sorter.py'))
    with Pool(4) as p:
        for seed, fail, out in p.imap(one, [(s, prog) for s in range(s0, s0 + n)]):
            print(seed, fail, out)
