"""Milestone 5 diagnostic (reads the true scene, after inference only): how well lib5's box fit, openings() and
protrusions() measure the tower blocks, the sorter's pieces and holes, and the drawer's knob, from the trials of
probes/m5_see.py. Usage: python probes/m5_calib.py <dir with cal_tower, cal_sorter, cal_drawer>"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import harness4  # noqa: E402

SEALED = os.path.join(HERE, '..', '..', '..', 'sealed', 'm4_tasks')


def fold(a, per):
    return (a + per / 2) % per - per / 2


def trials(d):
    return [json.loads(l) for l in open(os.path.join(d, 'trials.jsonl'))]


def ev(r, name):
    return [e for e in r['log']['events'] if e['ev'] == name]


def stats(x):
    x = np.asarray([v for v in x if v is not None], float)
    if not len(x):
        return 'none'
    return f'median {np.median(x):+.1f}  p10 {np.percentile(x, 10):+.1f}  p90 {np.percentile(x, 90):+.1f}  max|.| {np.abs(x).max():.1f}  n {len(x)}'


def tower(d):
    dw, dh, dy, dc, shapes = [], [], [], [], []
    for r in trials(d):
        parts = [e for e in ev(r, 'probe_part') if e['kind'] == 'block']
        for b in r['log']['scene']['blocks']:
            p = min(parts, key=lambda e: np.hypot(*(np.array(e['center']) - b['xy'])))
            bx = p['box']
            shapes.append(bx['shape'])
            dw += [(bx['size'][0] - b['w']) * 1000, (bx['size'][1] - b['w']) * 1000]
            dh.append((bx['top'] - b['h']) * 1000)
            dc.append(np.hypot(*(np.array(bx['center']) - b['xy'])) * 1000)
            if bx['shape'] == 'square':
                dy.append(np.degrees(fold(bx['yaw'] - b['yaw'], np.pi / 2)))
    print('tower blocks: shapes', {s: shapes.count(s) for s in set(shapes)})
    print('  side - w (mm)     ', stats(dw))
    print('  top - h (mm)      ', stats(dh))
    print('  centre error (mm) ', stats(dc))
    print('  yaw error (deg)   ', stats(dy))


def sorter(d):
    mod = harness4.task_module(os.path.join(SEALED, 'sorter.py'))
    rows = dict(cube_side=[], cube_yaw=[], cyl_d=[], shapes=[], hole_n=[], sq_w=[], sq_yaw=[], rd_d=[], hole_c=[],
                hole_shapes=[])
    for r in trials(d):
        sd = r['log']['scene']
        s = mod.SorterScene(**{k: tuple(v) if isinstance(v, list) else v for k, v in sd.items()})
        parts = [e for e in ev(r, 'probe_part') if e['kind'] == 'block']
        near = lambda xy: min(parts, key=lambda e: np.hypot(*(np.array(e['center']) - xy)))
        cu, cy = near(sd['cube_xy']), near(sd['cyl_xy'])
        rows['shapes'] += [('cube', cu['box']['shape']), ('cyl', cy['box']['shape'])]
        rows['cube_side'] += [(x - sd['cube']) * 1000 for x in cu['box']['size']]
        if cu['box']['shape'] == 'square':
            rows['cube_yaw'].append(np.degrees(fold(cu['box']['yaw'] - sd['cube_yaw'], np.pi / 2)))
        rows['cyl_d'] += [(x - sd['cyl_d']) * 1000 for x in cy['box']['size']]
        ops = ev(r, 'probe_openings')[0]['items']
        rows['hole_n'].append(len(ops))
        xr, xs = s.hole_centres()
        true = dict(round=(np.asarray(s.to_world((xr, 0)))[:2], 2 * s.round_r),
                    square=(np.asarray(s.to_world((xs, 0)))[:2], s.sq_hole))
        for o in ops[:2]:
            rows['hole_shapes'].append(o['shape'])
            kind = min(true, key=lambda k: np.hypot(*(np.array(o['center']) - true[k][0])))
            c, w = true[kind]
            rows['hole_c'].append(np.hypot(*(np.array(o['center']) - c)) * 1000)
            if kind == 'round':
                rows['rd_d'].append((o['width'] - w) * 1000)
            else:
                rows['sq_w'] += [(x - w) * 1000 for x in o['size']]
                rows['sq_yaw'].append(np.degrees(fold(o['yaw'] - sd['box_yaw'], np.pi / 2)))
    print('sorter pieces: shapes', {k: rows['shapes'].count(k) for k in set(rows['shapes'])})
    print('  cube side - true (mm) ', stats(rows['cube_side']))
    print('  cube yaw error (deg)  ', stats(rows['cube_yaw']))
    print('  cyl size - d (mm)     ', stats(rows['cyl_d']))
    print('  openings found        ', {n: rows['hole_n'].count(n) for n in set(rows['hole_n'])},
          'shapes', {k: rows['hole_shapes'].count(k) for k in set(rows['hole_shapes'])})
    print('  hole centre error (mm)', stats(rows['hole_c']))
    print('  round hole d err (mm) ', stats(rows['rd_d']))
    print('  square hole side (mm) ', stats(rows['sq_w']))
    print('  square hole yaw (deg) ', stats(rows['sq_yaw']))


def drawer(d):
    PANEL_T = 0.006
    rows = dict(n=[], reach=[], width=[], z=[], base=[], normal=[], kinds=[])
    for r in trials(d):
        sd = r['log']['scene']
        x = np.array([np.cos(sd['yaw']), np.sin(sd['yaw'])])
        f = np.asarray(sd['front_xy'])
        base_true = f + x * (sd['q0'] + PANEL_T)
        kinds = sorted(e['kind'] for e in ev(r, 'probe_part'))
        rows['kinds'].append(tuple(kinds))
        pr = ev(r, 'probe_protrusions')
        items = pr[0]['items'] if pr else []
        rows['n'].append(len(items))
        if not items:
            continue
        k = items[0]
        rows['reach'].append((k['reach'] - sd['knob_l']) * 1000)
        rows['width'].append((k['width'] - 2 * sd['knob_r']) * 1000)
        rows['z'].append((k['z'] - sd['height'] / 2) * 1000)
        rows['base'].append(float((np.array(k['base']) - base_true) @ x) * 1000)
        rows['normal'].append(np.degrees(np.arccos(np.clip(np.array(k['normal']) @ x, -1, 1))))
    print('drawer: kinds per scene', {k: rows['kinds'].count(k) for k in set(rows['kinds'])})
    print('  protrusions found     ', {n: rows['n'].count(n) for n in set(rows['n'])})
    print('  knob reach - l (mm)   ', stats(rows['reach']))
    print('  knob width - d (mm)   ', stats(rows['width']))
    print('  knob z - h/2 (mm)     ', stats(rows['z']))
    print('  base along x (mm)     ', stats(rows['base']))
    print('  normal error (deg)    ', stats(rows['normal']))


if __name__ == '__main__':
    root = sys.argv[1]
    tower(os.path.join(root, 'cal_tower'))
    sorter(os.path.join(root, 'cal_sorter'))
    drawer(os.path.join(root, 'cal_drawer'))
