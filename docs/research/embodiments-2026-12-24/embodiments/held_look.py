"""What look_held sees against the truth (diagnosis only): python3 held_look.py <robot> <lib> <rack|bottle> <seed> [out.npz]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, task, seed = sys.argv[1:5]
run.CFG.update(robot=robot, lib=lib, time_limit=60, task='rack', program=os.path.join(run.PARENT, 'programs5/rack.py'))
if task == 'bottle':
    B = os.path.abspath(os.path.join(run.HERE, '../../unseen-tasks-2026-12-25-a/bottle')); run.CFG.update(task=B + '.py', program=B + '_prog.py')
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import mujoco, numpy as np, lib5
from embodiments import twofinger as T
name = {'rack': 'plate', 'bottle': 'bottle'}[task]
old, look, keep, k = lib5.look_held, None, {}, [0]


def real(r):
    while not isinstance(r, T.SmoothTwoFinger): r = object.__getattribute__(r, '_r')
    return r


def held(r, h, near, axis, before, **kw):
    lib5.SEEN_MIN = -1
    m = old(r, h, near, axis, before, **kw)
    x = real(r); d, mm = x._d, x._arm.m; b = mm.body(name).id
    c, u = np.asarray(near)[:2], np.asarray(axis) / np.linalg.norm(axis); v = np.array([-u[1], u[0]])
    ax = d.xmat[b].reshape(3, 3)[:, 2]; p = d.xpos[b]
    print(f'{task} {seed} look {k[0]}: true centre along {1000 * (p[:2] - c) @ u:.1f} across {1000 * (p[:2] - c) @ v:.1f} mm, z {1000 * p[2]:.0f}, own axis {ax.round(2)} | tcp', r.tcp().round(3),
          '| read', None if m is None else dict(n=m.n, lean=round(float(np.degrees(m.lean)), 1), across=round(m.across * 1000, 1), front=round((m.front + m.slope * p[2]) * 1000, 1), rnd=bool(m.get('round', False))), file=sys.stderr)
    rgb, P = r.look(lib5.VIEW); gs = [g for g in range(mm.ngeom) if mm.geom_bodyid[g] == b]
    if len(sys.argv) > 5:
        ren = mujoco.Renderer(mm, 480, 640); ren.update_scene(d, 'cam'); keep.update({f'im{k[0]}': ren.render()})
        near_ = np.linalg.norm(P[:, :2] - c, axis=1) < 0.1; keep.update({f'P{k[0]}': P[near_], f'pose{k[0]}': np.r_[p, ax], f'c{k[0]}': np.r_[c, u], f'before{k[0]}': np.asarray(before)})
        np.savez(sys.argv[5], **keep)
    k[0] += 1
    return m


lib5.look_held = held
r = run.one(int(seed)); print(seed, r['success'], r.get('failure'), r.get('error', ''), file=sys.stderr)
